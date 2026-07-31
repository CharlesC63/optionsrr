"""EOD backtester green-light harness for Strategy 005 (VRP / iron-condor).

Runs the strategy_005 AFML pipeline END-TO-END off the **EOD S3 research
lake** (``optionsr.data.orats_lake``) — NOT the ``orats data`` subprocess CLI
the existing ``scripts/strategy_005/run_lock_018_gate.py --live`` runner uses —
and routes the four-metric verdict through the CANONICAL LOCK-027 gate
``optionsr.lib.afml.gates.stage_b_gate``. It ALSO computes the LEGACY
``compute_ship_metrics`` + ``check_promotion_eligibility`` path on the same
matrix/PnL so any DIVERGENCE between the two gates is exposed.

This is a VERIFICATION harness: a FAIL / UNDERPOWERED verdict is a perfectly
acceptable, publishable outcome. It does NOT tune to pass. It reports honest
numbers and writes machine-readable artifacts under ``optionsr_logs/audits/``.

Data wiring (lake → existing pipeline contracts)
------------------------------------------------

* **Feature panel** — a lake-sourced assembler (:func:`build_lake_feature_panel`)
  yields an IDENTICAL-schema panel to ``live_panel.build_live_feature_panel``:
  it pulls ``cores`` / ``summaries`` / ``hvs`` from the lake, maps them to the
  exact extractor column names (``atm_iv_30d``, ``atm_iv_60d``, ``iv_30d_smv``,
  ``hv_30d``, ``dlt25Iv30d``, ``ivRank1y``), reuses the real L1 indicator panel
  (``build_l1_features_panel`` on Massive bars) and the SAME deterministic
  PERMISSIVE stubs for ``gex_net_sign`` (== +1) and ``oscillator_state``
  (== NEUTRAL 0), then calls the unmodified ``build_feature_panel``. The
  bottleneck is therefore the real ORATS bands, not the stubs.
* **Chain adapter** — :func:`make_lake_chain_loader` pivots the lake LONG
  ``strikes`` frame (one row per (strike, option_type)) into the WIDE frame the
  iron-condor sim consumes (``strike, delta(=CALL delta), callBidPrice,
  callAskPrice, putBidPrice, putAskPrice, expirDate, dte``).
* **Underlying close** — :func:`make_lake_underlying_loader` builds the
  ``(ticker, expiry_date) -> close`` lookup from ``load_massive_panel`` exactly
  as ``run_lock_018_gate._run_live`` does.

Everything downstream of the panel + chain adapter is the UNMODIFIED existing
pipeline (``simulate_iron_condor_pnl`` →
``build_training_matrix_from_iron_condor`` → ``walk_forward`` →
``compute_ship_metrics`` / ``stage_b_gate``).

CLI
---

::

    AWS_PROFILE=optionsrr uv run python scripts/eod_backtester_greenlight.py \\
        --start 2016-06-01 --end 2026-05-22

The script always exits 0 — the verdict IS the deliverable.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import tempfile
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.orats_lake import load_chain, load_iv
from optionsr.lib.afml.gates import stage_b_gate
from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.pipeline.walk_forward import walk_forward
from optionsr.promotion import (
    PromotionInputs,
    check_promotion_eligibility,
    load_ship_rule,
)
from optionsr.strategies.strategy_005_vrp_ic_index import (
    apply_primary_rule,
    build_feature_panel,
    build_meta_labeler,
)
from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
    build_training_matrix_from_iron_condor,
)
from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
    simulate_iron_condor_pnl,
)
from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
    build_l1_features_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
    load_massive_panel,
)

LOGGER = logging.getLogger("eod_backtester_greenlight")

# --- determinism -------------------------------------------------------------
# The meta-labeler RNG is the XGBoost random_state, pinned to 42 in
# S_FLOW_meta/config.yaml (model.seed). No other stochastic component exists in
# this harness — the CPCV split, the chain adapter, and the iron-condor sim are
# all deterministic given the data. We record the seed in the results JSON.
META_LABELER_SEED = 42

# Strategy 005's own training universe (richest lake chains). Card-pinned.
TRAINING_UNIVERSE_3: tuple[str, ...] = ("SPY", "QQQ", "IWM")

# L1 indicator warmup buffer (calendar days) — matches live_panel._L1_WARMUP.
_L1_WARMUP_CALENDAR_DAYS = 400

# Integer encoding of the L1 NEUTRAL oscillator state (apply_primary_rule
# default neutral_value=0). Same PERMISSIVE stub as live_panel.py.
_NEUTRAL_VALUE = 0

# Iron-condor expiry/strike DTE window (matches run_lock_018_gate live path).
_DTE_LOW = 25
_DTE_HIGH = 45

_COST_BPS = 5.0

_LAKE_CACHE = Path("data/cache/orats_lake")
_MASSIVE_CACHE = Path("data/cache/massive")


# =============================================================================
# Lake → feature-panel assembler (IDENTICAL schema to build_live_feature_panel)
# =============================================================================


def _lake_summaries_ivrank(
    tickers: Sequence[str],
    start: dt.date,
    end: dt.date,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build the two extractor inputs from the EOD lake.

    Returns ``(orats_summaries, orats_ivrank)`` MultiIndexed (trade_date, ticker):

    * ``orats_summaries`` columns: ``atm_iv_30d, atm_iv_60d, iv_30d_smv,
      hv_30d, dlt25Iv30d`` — the exact set ``extractors._compute_ts_vrp_features``
      and ``build_feature_panel`` require.
    * ``orats_ivrank`` column: ``ivRank1y`` (lake ``cores.iv_pctile_1y`` is a
      0-100 percentile; the card band is ``[0.30, 0.80]`` in decimals, so we
      divide by 100 — same convention as orats_loader's ``ivPctile1y / 100``).

    Lake column provenance:
      * cores:     atm_iv_30d, atm_iv_60d (IV-normalized to decimals),
                   iv_pctile_1y (0-100).
      * summaries: iv_30d_smv, dlt25Iv30d.
      * hvs:       hv_30d.
    """
    summ_pieces: list[pd.DataFrame] = []
    ivr_pieces: list[pd.DataFrame] = []
    for tk in tickers:
        cores = load_iv(tk, "cores", start=start, end=end, cache_dir=_LAKE_CACHE)
        summaries = load_iv(tk, "summaries", start=start, end=end, cache_dir=_LAKE_CACHE)
        hvs = load_iv(tk, "hvs", start=start, end=end, cache_dir=_LAKE_CACHE)

        def _index(df: pd.DataFrame) -> pd.DataFrame:
            if df.empty:
                return df
            out = df.copy()
            out["trade_date"] = pd.to_datetime(out["trade_date"])
            out["ticker"] = out["ticker"].astype(str).str.upper()
            return out.set_index(["trade_date", "ticker"]).sort_index()

        cores_i = _index(cores)
        summ_i = _index(summaries)
        hvs_i = _index(hvs)
        if cores_i.empty or summ_i.empty or hvs_i.empty:
            LOGGER.warning(
                "lake panel: %s has an empty dataset (cores=%d summaries=%d hvs=%d); "
                "rows will surface NaN and be dropped on the primary-feature subset",
                tk,
                len(cores_i),
                len(summ_i),
                len(hvs_i),
            )

        # Join the three datasets on (trade_date, ticker). outer so a gap in one
        # surfaces as NaN at a well-defined seam (extractor NaN-drops them).
        merged = cores_i.join(summ_i, how="outer", rsuffix="_summ").join(
            hvs_i, how="outer", rsuffix="_hv"
        )

        summ_out = pd.DataFrame(index=merged.index)
        summ_out["atm_iv_30d"] = merged.get("atm_iv_30d")
        summ_out["atm_iv_60d"] = merged.get("atm_iv_60d")
        summ_out["iv_30d_smv"] = merged.get("iv_30d_smv")
        summ_out["hv_30d"] = merged.get("hv_30d")
        summ_out["dlt25Iv30d"] = merged.get("dlt25Iv30d")
        summ_pieces.append(summ_out)

        ivr_out = pd.DataFrame(index=merged.index)
        iv_pctile = merged.get("iv_pctile_1y")
        ivr_out["ivRank1y"] = (
            pd.to_numeric(iv_pctile, errors="coerce") / 100.0 if iv_pctile is not None else np.nan
        )
        ivr_pieces.append(ivr_out)

    orats_summaries = pd.concat(summ_pieces).sort_index()
    orats_ivrank = pd.concat(ivr_pieces).sort_index()
    orats_summaries.index.names = ["trade_date", "ticker"]
    orats_ivrank.index.names = ["trade_date", "ticker"]
    return orats_summaries, orats_ivrank


def _stub_gex_panel(index: pd.MultiIndex) -> pd.DataFrame:
    """PERMISSIVE gex_net_sign stub (== +1 everywhere) — same as live_panel."""
    return pd.DataFrame({"gex_net_sign": np.ones(len(index), dtype=np.int64)}, index=index)


def build_lake_feature_panel(
    tickers: Sequence[str],
    start: dt.date,
    end: dt.date,
) -> pd.DataFrame:
    """Lake-sourced parallel of ``live_panel.build_live_feature_panel``.

    Produces an IDENTICAL-schema (trade_date, ticker)-MultiIndexed panel with
    the 5 primary + 10 meta-label feature columns, NaN-dropped on the primary
    subset — but sourced from the EOD S3 research lake rather than the
    ``orats data`` subprocess. ``gex_net_sign`` and ``oscillator_state`` are
    the same PERMISSIVE deterministic stubs live_panel uses; the 9 L1 meta
    features are the real indicator outputs on Massive bars.
    """
    LOGGER.info("lake panel: loading cores/summaries/hvs for %s over %s→%s", tickers, start, end)
    orats_summaries, orats_ivrank = _lake_summaries_ivrank(tickers, start, end)
    if orats_summaries.empty:
        raise RuntimeError("lake feature panel: ORATS datasets returned zero rows")

    gex_panel = _stub_gex_panel(orats_summaries.index)

    ohlcv_start = start - dt.timedelta(days=_L1_WARMUP_CALENDAR_DAYS)
    LOGGER.info("lake panel: loading Massive OHLCV (warmup-padded) %s→%s", ohlcv_start, end)
    ohlcv = load_massive_panel(
        tickers,
        start=ohlcv_start,
        end=end,
        asset_class="equities",
        cache_dir=_MASSIVE_CACHE,
    )
    l1_features_panel = build_l1_features_panel(orats_summaries.index, ohlcv=ohlcv)

    bdates = pd.bdate_range(start=start, end=end).normalize()
    return build_feature_panel(
        trade_dates=bdates,
        universe=tuple(tickers),
        orats_summaries=orats_summaries,
        orats_ivrank=orats_ivrank,
        gex_panel=gex_panel,
        l1_features_panel=l1_features_panel,
    )


# =============================================================================
# Lake → iron-condor-sim chain adapter (LONG strikes → WIDE per-strike frame)
# =============================================================================


def adapt_lake_chain_to_sim(chain_long: pd.DataFrame, trade_date: dt.date) -> pd.DataFrame:
    """Pivot a lake LONG ``strikes`` slice into the WIDE frame the sim consumes.

    Input (lake ``strikes`` schema, LONG — one row per (expir_date, strike,
    option_type)): ``trade_date, ticker, expir_date, strike, option_type('C'/'P'),
    bid, ask, mid_iv, delta, ...``.

    Output (the contract ``simulate_iron_condor_pnl`` / ``_pick_*`` consume):
    one row per (expir_date, strike) with columns
    ``strike, delta(=CALL delta per strike), callBidPrice, callAskPrice,
    putBidPrice, putAskPrice, expirDate, dte``. ``delta`` is the CALL row's
    delta (the sim treats put delta = call delta - 1). ``dte`` =
    ``(expir_date - trade_date).days``.

    Rows where the CALL leg is absent get ``delta`` = NaN; the sim's strike
    pickers are robust to a few NaN deltas (idxmin over an abs-distance series
    skips NaN). Strikes missing the relevant bid/ask surface as NaN and the
    sim's ``_entry_credit`` skips the event with a ``missing_quote`` reason.
    """
    if chain_long.empty:
        return pd.DataFrame()

    df = chain_long.copy()
    df["expir_date"] = pd.to_datetime(df["expir_date"])
    df["option_type"] = df["option_type"].astype(str).str.upper()

    calls = df[df["option_type"] == "C"]
    puts = df[df["option_type"] == "P"]

    call_w = calls[["expir_date", "strike", "delta", "bid", "ask"]].rename(
        columns={"delta": "delta", "bid": "callBidPrice", "ask": "callAskPrice"}
    )
    put_w = puts[["expir_date", "strike", "bid", "ask"]].rename(
        columns={"bid": "putBidPrice", "ask": "putAskPrice"}
    )

    # Collapse any duplicate (expir, strike) rows defensively (last wins).
    call_w = call_w.drop_duplicates(subset=["expir_date", "strike"], keep="last")
    put_w = put_w.drop_duplicates(subset=["expir_date", "strike"], keep="last")

    wide = call_w.merge(put_w, on=["expir_date", "strike"], how="outer")
    wide = wide.rename(columns={"expir_date": "expirDate"})
    wide["dte"] = (wide["expirDate"] - pd.Timestamp(trade_date)).dt.days

    cols = [
        "strike",
        "delta",
        "callBidPrice",
        "callAskPrice",
        "putBidPrice",
        "putAskPrice",
        "expirDate",
        "dte",
    ]
    return wide[cols].sort_values(["expirDate", "strike"]).reset_index(drop=True)


def make_lake_chain_loader(start: dt.date, end: dt.date):
    """Return a ``(ticker, trade_date) -> wide_chain_df_or_None`` callable.

    Loads each ticker's full-window ``strikes`` once (cached in-process), then
    slices the requested trade_date and adapts it to the sim's wide schema.
    Returns None when the lake has no chain for that (ticker, date) — the sim
    treats None as a ``missing_chain`` skip.
    """
    cache: dict[str, pd.DataFrame] = {}

    def _loader(ticker: str, trade_date: dt.date) -> pd.DataFrame | None:
        tk = ticker.upper()
        if tk not in cache:
            try:
                full = load_chain(tk, start=start, end=end, cache_dir=_LAKE_CACHE)
            except Exception as exc:  # NonChainTicker etc. → no chain
                LOGGER.warning("chain load failed for %s: %s", tk, exc)
                cache[tk] = pd.DataFrame()
                full = cache[tk]
            else:
                if not full.empty:
                    full = full.copy()
                    full["trade_date"] = pd.to_datetime(full["trade_date"]).dt.normalize()
                cache[tk] = full
        full = cache[tk]
        if full.empty:
            return None
        day = full[full["trade_date"] == pd.Timestamp(trade_date).normalize()]
        if day.empty:
            return None
        wide = adapt_lake_chain_to_sim(day, trade_date)
        return wide if not wide.empty else None

    return _loader


def make_lake_underlying_loader(tickers: Sequence[str], start: dt.date, last_expiry: dt.date):
    """Return a ``(ticker, expiry_date) -> close|None`` callable.

    Built from ``load_massive_panel`` exactly as
    ``run_lock_018_gate._run_live`` does (lines ~637-650): one panel load
    covering the entry window plus the latest plausible expiry, then a
    ``close`` lookup keyed by ``(trade_date, ticker)``.
    """
    ohlcv = load_massive_panel(
        list(tickers),
        start=start,
        end=last_expiry,
        asset_class="equities",
        cache_dir=_MASSIVE_CACHE,
    )
    close_lookup = ohlcv["close"].dropna()

    def _underlying_loader(ticker: str, expiry_date: dt.date) -> float | None:
        key = (pd.Timestamp(expiry_date), ticker.upper())
        try:
            return float(close_lookup.loc[key])
        except (KeyError, TypeError):
            return None

    return _underlying_loader


# =============================================================================
# Per-event PnL convention (mirrors run_lock_018_gate._per_event_pnl)
# =============================================================================


def per_event_pnl(
    *,
    oos_proba: pd.Series,
    meta_ret: np.ndarray,
    cost_bps: float = _COST_BPS,
) -> pd.Series:
    """Per-event post-cost PnL (identical to run_lock_018_gate._per_event_pnl
    and ship_metrics._realised_pnl).

    ``pos = sign(proba - 0.5) * (|proba - 0.5| > 0.05)``;
    ``pnl = pos * meta_ret - cost_bps * 1e-4 * (pos != 0)``.
    """
    delta = oos_proba.to_numpy(dtype=np.float64) - 0.5
    pos = np.sign(delta) * (np.abs(delta) > 0.05).astype(np.float64)
    cost_arr = cost_bps * 1e-4 * (pos != 0).astype(np.float64)
    pnl = pos * meta_ret - cost_arr
    return pd.Series(pnl, name="pnl", dtype=np.float64)


# =============================================================================
# Main run
# =============================================================================


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=str, default="2016-06-01", help="ISO start date.")
    p.add_argument("--end", type=str, default="2026-05-22", help="ISO end date.")
    p.add_argument(
        "--out-dir",
        type=Path,
        default=Path("optionsr_logs/audits"),
        help="Output directory for results JSON + per-event parquet.",
    )
    p.add_argument(
        "--date-tag",
        type=str,
        default="2026-06-08",
        help="Date tag for the results filename.",
    )
    return p.parse_args(argv)


def run(
    *,
    start: dt.date,
    end: dt.date,
    out_dir: Path,
    date_tag: str,
) -> dict:
    coverage_notes: list[str] = []
    blockers: list[str] = []

    # --- 1. Feature panel from the lake -------------------------------------
    panel = build_lake_feature_panel(TRAINING_UNIVERSE_3, start, end)
    panel = panel[panel.index.get_level_values("ticker").isin(TRAINING_UNIVERSE_3)]
    if panel.empty:
        blockers.append("lake feature panel empty after primary-NaN-drop")
        raise RuntimeError("lake feature panel is empty after restricting to training universe")
    panel_dates = pd.to_datetime(panel.index.get_level_values("trade_date"))
    actual_start = panel_dates.min().date()
    actual_end = panel_dates.max().date()
    coverage_notes.append(
        f"feature panel: {len(panel)} rows, {actual_start}→{actual_end} after primary-NaN-drop"
    )
    LOGGER.info("panel rows=%d window=%s→%s", len(panel), actual_start, actual_end)

    # --- 2. Primary rule ----------------------------------------------------
    trigger = apply_primary_rule(panel, neutral_value=_NEUTRAL_VALUE)
    n_triggered = int(trigger.sum())
    LOGGER.info("primary rule fired on %d / %d rows", n_triggered, len(panel))
    coverage_notes.append(f"primary rule: {n_triggered} fires of {len(panel)} panel rows")

    triggered_idx = trigger[trigger].index
    insufficient = n_triggered < 30

    if n_triggered == 0:
        blockers.append("INSUFFICIENT_TRIGGERS: primary rule never fired")
        return _assemble_results(
            start=start,
            end=end,
            actual_start=actual_start,
            actual_end=actual_end,
            n_panel=len(panel),
            n_triggered=n_triggered,
            stage_b=None,
            legacy=None,
            skip_pct=float("nan"),
            n_priced=0,
            n_skipped=0,
            skip_reasons={},
            coverage_notes=coverage_notes,
            blockers=blockers,
            insufficient=True,
            per_event_df=None,
            out_dir=out_dir,
            date_tag=date_tag,
        )

    # --- 3. Iron-condor sim (lake chain adapter + Massive settlement) -------
    triggers_df = pd.DataFrame(index=triggered_idx)
    last_trigger = pd.Timestamp(triggered_idx.get_level_values("trade_date").max()).date()
    last_expiry = last_trigger + dt.timedelta(days=_DTE_HIGH + 15)

    chain_loader = make_lake_chain_loader(actual_start, end)
    underlying_loader = make_lake_underlying_loader(TRAINING_UNIVERSE_3, actual_start, last_expiry)

    # Entry costs are charged per leg INSIDE the sim by the shared CostModel
    # (default: the ratified config/costs.yaml via CostModel.from_yaml()) —
    # the old credit-proportional cost_bps knob is gone. _COST_BPS below is
    # the SEPARATE ship-rule bps-on-returns convention only.
    pnl_df, skips_df = simulate_iron_condor_pnl(
        triggers_df,
        orats_chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        target_dte_low=_DTE_LOW,
        target_dte_high=_DTE_HIGH,
    )
    n_priced = len(pnl_df)
    n_skipped = len(skips_df)
    skip_pct = 100.0 * n_skipped / max(1, n_priced + n_skipped)
    skip_reasons = skips_df["reason"].value_counts().to_dict() if not skips_df.empty else {}
    LOGGER.info("iron-condor sim: %d priced / %d skipped (%.1f%%)", n_priced, n_skipped, skip_pct)
    coverage_notes.append(
        f"iron-condor sim: {n_priced} priced / {n_skipped} skipped ({skip_pct:.1f}%); "
        f"reasons={skip_reasons}"
    )
    if skip_pct > 15.0:
        blockers.append(f"iron-condor skip rate {skip_pct:.1f}% > 15% threshold")

    if n_priced == 0:
        blockers.append("iron-condor sim priced zero events")
        return _assemble_results(
            start=start,
            end=end,
            actual_start=actual_start,
            actual_end=actual_end,
            n_panel=len(panel),
            n_triggered=n_triggered,
            stage_b=None,
            legacy=None,
            skip_pct=skip_pct,
            n_priced=n_priced,
            n_skipped=n_skipped,
            skip_reasons=skip_reasons,
            coverage_notes=coverage_notes,
            blockers=blockers,
            insufficient=insufficient,
            per_event_df=None,
            out_dir=out_dir,
            date_tag=date_tag,
        )

    # --- 4. Training matrix + CPCV walk-forward -----------------------------
    matrix = build_training_matrix_from_iron_condor(panel, trigger, pnl_df)
    LOGGER.info(
        "training matrix: X=%s y_unique=%s n_events=%d",
        matrix.X.shape,
        sorted(matrix.y.unique().tolist()),
        len(matrix.X),
    )
    coverage_notes.append(f"training matrix: {len(matrix.X)} events used after join + NaN-drop")

    ship_rule = load_ship_rule()
    wf_report = walk_forward(
        matrix=matrix,
        model_factory=build_meta_labeler,
        n_groups=ship_rule.cpcv_splits,
        n_test_groups=2,
        embargo_pct=ship_rule.cpcv_embargo_pct,
    )

    # Per-event net PnL (the SAME convention the legacy runner uses).
    meta_ret = matrix.events["meta_ret"].to_numpy(dtype=np.float64)
    pnl = per_event_pnl(oos_proba=wf_report.oos_predictions, meta_ret=meta_ret, cost_bps=_COST_BPS)
    event_times = pd.to_datetime(matrix.events["as_of"])
    oos_edge = wf_report.oos_predictions.to_numpy(dtype=np.float64)

    # --- 5a. CANONICAL gate: stage_b_gate -----------------------------------
    stage_b = stage_b_gate(
        net_pnls=pnl.to_numpy(dtype=np.float64),
        edges=oos_edge,
        event_times=event_times,
        n_study=1,
    )
    LOGGER.info(
        "STAGE-B: verdict=%s n=%d minBTL=%.1f net_sharpe=%.4f dsr=%.4f auc=%s path_ic=%s",
        stage_b.verdict,
        stage_b.n_events,
        stage_b.min_btl_events,
        stage_b.net_sharpe,
        stage_b.dsr,
        stage_b.auc,
        stage_b.path_ic,
    )

    # --- 5b. LEGACY gate: compute_ship_metrics + promotion ------------------
    legacy = _run_legacy_gate(
        matrix=matrix,
        wf_report=wf_report,
        pnl=pnl,
        ship_rule=ship_rule,
    )
    LOGGER.info(
        "LEGACY: verdict=%s auc=%.4f path_ic=%.4f dsr=%.4f sharpe=%.4f",
        legacy["verdict"],
        legacy["metrics"]["auc"],
        legacy["metrics"]["path_ic"],
        legacy["metrics"]["dsr"],
        legacy["metrics"]["sharpe_post_cost"],
    )

    # --- 6. Per-event artifact ----------------------------------------------
    per_event_df = pd.DataFrame(
        {
            "ticker": matrix.events["ticker"].to_numpy(),
            "as_of": event_times.dt.tz_convert(None).to_numpy(),
            "expiry": pd.to_datetime(matrix.events["t1"]).dt.tz_convert(None).to_numpy(),
            "net_pnl": pnl.to_numpy(dtype=np.float64),
            "oos_proba": oos_edge,
            "meta_ret": meta_ret,
        }
    )

    return _assemble_results(
        start=start,
        end=end,
        actual_start=actual_start,
        actual_end=actual_end,
        n_panel=len(panel),
        n_triggered=n_triggered,
        stage_b=stage_b,
        legacy=legacy,
        skip_pct=skip_pct,
        n_priced=n_priced,
        n_skipped=n_skipped,
        skip_reasons=skip_reasons,
        coverage_notes=coverage_notes,
        blockers=blockers,
        insufficient=insufficient,
        per_event_df=per_event_df,
        out_dir=out_dir,
        date_tag=date_tag,
    )


def _run_legacy_gate(*, matrix, wf_report, pnl: pd.Series, ship_rule) -> dict:
    """Run compute_ship_metrics + check_promotion_eligibility on the SAME matrix.

    Mirrors run_lock_018_gate.main lines ~790-848. Writes the in-memory labels
    to a temp parquet (compute_ship_metrics re-reads meta_ret from there).
    """
    from optionsr.io.labels_writer import write_labels_partition

    with tempfile.TemporaryDirectory(prefix="eod_greenlight_") as tmpdir:
        labels_root = Path(tmpdir) / "labels_root"
        label_name = "strategy_005_eod_greenlight_iron_condor"

        rows = matrix.events.copy()
        rows["label"] = matrix.y.to_numpy(dtype=np.int8)
        rows["pt_touch"] = np.nan
        rows["sl_touch"] = np.nan
        rows["sigma_t"] = 0.01
        rows["h_seconds"] = int(pd.Timedelta(days=30).total_seconds())
        rows["label_name"] = label_name
        rows["as_of"] = pd.to_datetime(rows["as_of"]).dt.tz_convert("UTC")
        rows["t1"] = pd.to_datetime(rows["t1"]).dt.tz_convert("UTC")
        rows = rows.assign(asof_date=rows["as_of"].dt.date)
        for (ticker, asof_date), grp in rows.groupby(["ticker", "asof_date"]):
            write_labels_partition(
                label_name=label_name,
                ticker=str(ticker),
                asof_date=asof_date,
                rows=grp.drop(columns=["asof_date"]),
                root=labels_root,
            )

        ship_report = compute_ship_metrics(
            wf_report=wf_report,
            matrix=matrix,
            sleeve="strategy_005_vrp_ic_index",
            git_sha="0" * 40,
            labels_root=labels_root,
            n_trials=1,
            cost_bps=_COST_BPS,
            mode="hard",
        )

    history_days = int((matrix.events["as_of"].max() - matrix.events["as_of"].min()).days)
    # Card grade for strategy_005 is triple-stack (triple_stack in card).
    promo_inputs = PromotionInputs(
        auc=ship_report.metrics.auc,
        path_ic=ship_report.metrics.path_ic,
        returns=pnl,
        post_cost_sharpe=ship_report.metrics.sharpe_post_cost,
        trial_count=ship_report.n_trials,
        confluence_grade="triple-stack",  # type: ignore[arg-type]
        history_days=history_days,
    )
    promo_result = check_promotion_eligibility(
        promo_inputs, target_status="current_paper", ship_rule=ship_rule
    )

    verdict = "PASS" if (ship_report.ship_rule.passed and promo_result.eligible) else "FAIL"
    return {
        "verdict": verdict,
        "ship_rule_passed": bool(ship_report.ship_rule.passed),
        "promotion_eligible": bool(promo_result.eligible),
        "ship_blocking_failures": list(ship_report.ship_rule.blocking_failures),
        "promotion_failures": list(promo_result.failures),
        "metrics": {
            "auc": float(ship_report.metrics.auc),
            "path_ic": float(ship_report.metrics.path_ic),
            "dsr": float(ship_report.metrics.dsr),
            "sharpe_post_cost": float(ship_report.metrics.sharpe_post_cost),
        },
        "thresholds": {
            "auc": ship_report.ship_rule.auc_threshold,
            "path_ic": ship_report.ship_rule.path_ic_threshold,
            "dsr": ship_report.ship_rule.dsr_threshold,
            "sharpe": ship_report.ship_rule.sharpe_threshold,
        },
        "history_days": history_days,
    }


def _stage_b_to_dict(s) -> dict | None:
    if s is None:
        return None

    def _f(x) -> float | None:
        return None if (x is None or (isinstance(x, float) and not np.isfinite(x))) else float(x)

    return {
        "n_events": int(s.n_events),
        "n_study": int(s.n_study),
        "mean_pnl": _f(s.mean_pnl),
        "net_sharpe": _f(s.net_sharpe),
        "sharpe_legacy252": _f(s.sharpe_legacy252),
        "auc": _f(s.auc),
        "path_ic": _f(s.path_ic),
        "dsr": _f(s.dsr),
        "events_per_year": _f(s.events_per_year),
        "min_btl_events": _f(s.min_btl_events),
        "auc_na_by_design": bool(s.auc_na_by_design),
        "path_ic_na_by_design": bool(s.path_ic_na_by_design),
        "pnl_ci_halfwidth": _f(s.pnl_ci_halfwidth),
        "underpowered": bool(s.underpowered),
        "advanced": bool(s.advanced),
        "verdict": str(s.verdict),
    }


def _agreement(stage_b, legacy) -> dict:
    """Compare canonical vs legacy verdicts and the shared four metrics."""
    if stage_b is None or legacy is None:
        return {"comparable": False, "note": "one or both gates did not run"}
    canon_advance = stage_b.verdict == "ADVANCE"
    legacy_pass = legacy["verdict"] == "PASS"
    return {
        "comparable": True,
        "canonical_verdict": stage_b.verdict,
        "legacy_verdict": legacy["verdict"],
        "canonical_advance": canon_advance,
        "legacy_pass": legacy_pass,
        "verdicts_agree": canon_advance == legacy_pass,
        "metric_deltas": {
            "auc": (
                None
                if stage_b.auc_na_by_design or not np.isfinite(stage_b.auc)
                else float(stage_b.auc - legacy["metrics"]["auc"])
            ),
            "path_ic": (
                None
                if stage_b.path_ic_na_by_design or not np.isfinite(stage_b.path_ic)
                else float(stage_b.path_ic - legacy["metrics"]["path_ic"])
            ),
            "dsr": (
                None
                if not np.isfinite(stage_b.dsr)
                else float(stage_b.dsr - legacy["metrics"]["dsr"])
            ),
            "net_sharpe_vs_sharpe_post_cost": (
                None
                if not np.isfinite(stage_b.net_sharpe)
                else float(stage_b.net_sharpe - legacy["metrics"]["sharpe_post_cost"])
            ),
        },
        "note": (
            "stage_b auc/path_ic use OOS edge vs win-indicator (LOCK-027); "
            "legacy auc/path_ic use the 3-class y label (LOCK-025). They are "
            "DIFFERENT statistics by construction — deltas are informational."
        ),
    }


def _assemble_results(
    *,
    start: dt.date,
    end: dt.date,
    actual_start: dt.date,
    actual_end: dt.date,
    n_panel: int,
    n_triggered: int,
    stage_b,
    legacy,
    skip_pct: float,
    n_priced: int,
    n_skipped: int,
    skip_reasons: dict,
    coverage_notes: list[str],
    blockers: list[str],
    insufficient: bool,
    per_event_df: pd.DataFrame | None,
    out_dir: Path,
    date_tag: str,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)

    headline_verdict = (
        "INSUFFICIENT_TRIGGERS"
        if (stage_b is None and per_event_df is None and n_priced == 0)
        else (stage_b.verdict if stage_b is not None else "NO_VERDICT")
    )

    results = {
        "harness": "scripts/eod_backtester_greenlight.py",
        "data_source": "EOD S3 research lake (optionsr.data.orats_lake) — NOT orats CLI",
        "as_of_utc": dt.datetime.now(tz=dt.UTC).isoformat(timespec="seconds"),
        "seeds": {"meta_labeler_random_state": META_LABELER_SEED},
        "window": {
            "requested_start": start.isoformat(),
            "requested_end": end.isoformat(),
            "actual_start": actual_start.isoformat(),
            "actual_end": actual_end.isoformat(),
        },
        "universe": list(TRAINING_UNIVERSE_3),
        "n_panel_rows": n_panel,
        "n_primary_triggers": n_triggered,
        "insufficient_triggers": bool(insufficient or n_triggered < 30),
        "iron_condor_sim": {
            "n_priced": n_priced,
            "n_skipped": n_skipped,
            "skip_pct": (None if not np.isfinite(skip_pct) else round(skip_pct, 2)),
            "skip_reasons": skip_reasons,
        },
        "headline_verdict_canonical": headline_verdict,
        "stage_b_gate": _stage_b_to_dict(stage_b),
        "legacy_gate": legacy,
        "agreement": _agreement(stage_b, legacy),
        "per_event_pnl_provenance": (
            "net_pnl = per_event_pnl(oos_proba, meta_ret): "
            "pos = sign(oos_proba-0.5)*(|oos_proba-0.5|>0.05); "
            "net_pnl = pos*meta_ret - 5bps*1e-4*(pos!=0). "
            "meta_ret = iron-condor expiry net PnL (dollars). "
            "oos_proba = CPCV-averaged P(y=+1) from the meta-labeler. "
            "Identical to run_lock_018_gate._per_event_pnl and ship_metrics._realised_pnl."
        ),
        "coverage_notes": coverage_notes,
        "blockers": blockers,
    }

    results_path = out_dir / f"EOD_BACKTESTER_GREENLIGHT_{date_tag}.results.json"
    results_path.write_text(json.dumps(results, indent=2, sort_keys=False) + "\n")
    LOGGER.info("wrote results → %s", results_path)
    results["_results_path"] = str(results_path)

    if per_event_df is not None and not per_event_df.empty:
        pe_path = out_dir / "eod_greenlight_per_event_pnl.parquet"
        per_event_df.to_parquet(pe_path, index=False)
        LOGGER.info("wrote per-event PnL → %s", pe_path)
        results["_per_event_path"] = str(pe_path)

    return results


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    args = _parse_args(argv)
    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end)
    if start > end:
        raise SystemExit(f"--start ({start}) must be <= --end ({end})")

    results = run(start=start, end=end, out_dir=args.out_dir, date_tag=args.date_tag)

    # One-line machine-parseable summary to stdout.
    print(
        json.dumps(
            {
                "headline_verdict": results["headline_verdict_canonical"],
                "n_events": (results["stage_b_gate"] or {}).get("n_events"),
                "min_btl_events": (results["stage_b_gate"] or {}).get("min_btl_events"),
                "legacy_verdict": (results["legacy_gate"] or {}).get("verdict"),
                "verdicts_agree": results["agreement"].get("verdicts_agree"),
                "skip_pct": results["iron_condor_sim"]["skip_pct"],
                "results_path": results.get("_results_path"),
                "per_event_path": results.get("_per_event_path"),
                "blockers": results["blockers"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
