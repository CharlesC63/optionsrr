"""Strategy 005 LOCK-018 advancement gate runner.

End-to-end CLI wiring: feature panel + primary trigger → AFML
TrainingMatrix → CPCV walk-forward → ship-rule metrics → LOCK-018
promotion gate → decision record on disk.

This is the **first real AFML verdict on disk** for OptionsRR. The
synthetic mode is what CI exercises; the live mode is reserved for a
manual run by the human operator before merge (real ORATS data
auto-load wiring is deferred — see PR-005-build-1 extractor stubs in
``extractors.py``).

CLI
---

::

    python scripts/strategy_005/run_lock_018_gate.py --synthetic
    python scripts/strategy_005/run_lock_018_gate.py --live \\
        --start 2024-01-01 --end 2025-12-31

The runner always exits 0 (PASS *or* FAIL) — the verdict IS the
deliverable. Use ``--decision-record-dir`` to override where the
``STRATEGY_005_LOCK_018_GATE_<DATE>.md`` lands (defaults to
``optionsr_logs/decisions/``).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from optionsr.io.labels_writer import write_labels_partition
from optionsr.pipeline.models import TrainingMatrix
from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.pipeline.walk_forward import walk_forward
from optionsr.promotion import (
    PromotionInputs,
    check_promotion_eligibility,
    load_ship_rule,
)
from optionsr.strategies.strategy_005_vrp_ic_index import (
    build_meta_labeler,
    build_training_matrix,
    synthesize_straddle_paths,
)
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
    PRIMARY_FEATURE_NAMES,
)

LOGGER = logging.getLogger("strategy_005.lock_018_gate")

_CARD_PATH = (
    Path(__file__).resolve().parents[2]
    / "feature_registry"
    / "feature_cards"
    / "strategy_005_vrp_ic_index.yaml"
)
_DEFAULT_RECORD_DIR = Path(__file__).resolve().parents[2] / "optionsr_logs" / "decisions"


# --- CLI ---------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Strategy 005's LOCK-018 advancement gate.",
    )
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--synthetic",
        action="store_true",
        help="Use deterministic synthetic data (no ORATS, no UW).",
    )
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Use live ORATS panels (requires PR-005-build-2 auto-load wiring).",
    )
    parser.add_argument("--start", type=str, default=None, help="Live mode: ISO start date.")
    parser.add_argument("--end", type=str, default=None, help="Live mode: ISO end date.")
    parser.add_argument(
        "--pilot",
        action="store_true",
        help=(
            "Live mode: load the full PILOT_UNIVERSE_23 (slower; for "
            "cross-sectional features in future PRs). Default loads only "
            "TRAINING_UNIVERSE_3 (SPY/QQQ/IWM) since gex_net_sign and L1 "
            "meta features are currently stubs in live_panel.py."
        ),
    )
    parser.add_argument(
        "--n-events",
        type=int,
        default=180,
        help="Synthetic mode: number of trigger events to generate (>= 30 for DSR).",
    )
    parser.add_argument(
        "--decision-record-dir",
        type=Path,
        default=_DEFAULT_RECORD_DIR,
        help="Output directory for the decision record.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Synthetic mode: RNG seed.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Log per-fold breakdown.",
    )
    parser.add_argument(
        "--lag-features",
        action="store_true",
        help=(
            "Diagnostic 1/4 (PR-VolSell-Feature-Lag-Audit): per-ticker shift "
            "OHLCV by one trading day before L1 indicator computation. Output "
            "record gets the `_LAG1` suffix; baseline (no flag) gets `_LAG0` "
            "when --record-tag is set. Does not affect ORATS or trigger bands."
        ),
    )
    parser.add_argument(
        "--record-tag",
        type=str,
        default=None,
        help=(
            "Optional suffix tag appended to the decision-record filename "
            "(e.g. LAG0, LAG1). Use to keep back-to-back diagnostic runs "
            "from overwriting each other."
        ),
    )
    parser.add_argument(
        "--label-source",
        type=str,
        default="iron_condor",
        choices=("straddle_proxy", "iron_condor"),
        help=(
            "Per-event label source. ``iron_condor`` (default) prices a "
            "16Δ-wing / 30Δ-short condor off ORATS ``hist-eod-strikes`` at T, "
            "holds to expiry, settles against the Massive close, and uses "
            "tercile PnL labels (no flat-path injection) — the only credible "
            "source for an advancement verdict. ``straddle_proxy`` is a "
            "DEPRECATED synthetic 5-day proxy that injects ~30% flat paths to "
            "satisfy num_class=3; it must not be used for advancement verdicts."
        ),
    )
    parser.add_argument(
        "--iron-condor-skips-out",
        type=str,
        default=None,
        help=(
            "Optional path to write the iron-condor skips parquet "
            "(only used when --label-source=iron_condor)."
        ),
    )
    parser.add_argument(
        "--iron-condor-pnl-out",
        type=str,
        default=None,
        help=(
            "Optional path to write the iron-condor per-event PnL parquet "
            "(only used when --label-source=iron_condor)."
        ),
    )
    return parser.parse_args(argv)


# --- Helpers -----------------------------------------------------------------


def _git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[2],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if len(out) == 40:
            return out
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return "0" * 40


def _load_card() -> dict:
    with _CARD_PATH.open() as fh:
        return yaml.safe_load(fh)


def _normalize_grade(card_grade: str) -> str:
    """Card uses ``triple_stack`` (underscore); gate expects ``triple-stack``."""
    return card_grade.replace("_", "-")


def _build_synthetic_inputs(
    *,
    n_events: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Deterministic synthetic panel + trigger + straddle paths.

    Generates ``n_events`` triggered rows across SPY/QQQ/IWM on a
    business-day grid; meta features carry a small signal so the
    walk-forward driver has something to learn (otherwise AUC ≈ 0.5
    by construction and the gate has nothing to evaluate).
    """
    if n_events < 30:
        raise ValueError(f"--n-events must be >= 30 for DSR stability (got {n_events})")

    rng = np.random.default_rng(seed)
    tickers = ("SPY", "QQQ", "IWM")
    # Need enough business days that triggered rows >= n_events across 3 tickers.
    n_dates = max(120, (n_events // len(tickers)) + 40)
    dates = pd.date_range("2024-01-02", periods=n_dates, freq="B")
    full_index = pd.MultiIndex.from_product([dates, tickers], names=["trade_date", "ticker"])
    n_rows = len(full_index)

    feature_cols: list[str] = list(PRIMARY_FEATURE_NAMES) + list(META_LABEL_FEATURE_NAMES)
    panel_arr = rng.normal(size=(n_rows, len(feature_cols))).astype(np.float64)
    panel = pd.DataFrame(panel_arr, index=full_index, columns=feature_cols)

    # Mostly-true trigger (random subset reaching n_events).
    trigger_arr = rng.random(n_rows) < (n_events * 1.5 / n_rows)
    trigger = pd.Series(trigger_arr, index=full_index, name="trigger")
    triggered_idx = trigger[trigger].index[:n_events]
    # Re-tighten trigger so exactly n_events fire.
    trigger = pd.Series(False, index=full_index, name="trigger")
    trigger.loc[triggered_idx] = True

    # Calmer synthetic so triple-barrier produces a mix of all three classes
    # (pt, sl, vert). The b3_ensemble feature carries a directional bias
    # so the meta-labeler has something to learn — but XGBoost with
    # num_class=3 also requires class-0 (vertical-barrier or flat) events
    # in every CPCV training fold, so a deterministic ~30% slice of
    # events is forced to flat paths (label = 0 via the lib's sigma<=0
    # short-circuit, applied by the per-event sigma floor in the
    # training-matrix builder).
    paths = synthesize_straddle_paths(
        triggered_idx, k_ahead=5, seed=seed, noise_scale=0.015, decay_rate=0.0
    )
    bias = panel.loc[triggered_idx, "b3_ensemble__ensemble_score"].to_numpy()
    direction = np.sign(bias)
    bias_arr = (direction.reshape(-1, 1) * 0.004 * np.arange(6)).astype(np.float64)
    paths.iloc[:, :] = (paths.to_numpy() * np.exp(bias_arr)).astype(np.float64)

    # Force ~30% of events to a flat path so the AFML triple-barrier emits
    # label=0 for them (vert-touch with zero cum log-return).
    flat_mask = rng.random(len(triggered_idx)) < 0.30
    if flat_mask.any():
        # Constant price (==1.0) across all 6 bars → log returns all zero
        # → cum-log-return std == 0 → lib's sigma<=0 guard → label=0.
        flat_values = np.ones((int(flat_mask.sum()), paths.shape[1]), dtype=np.float64)
        paths.iloc[flat_mask, :] = flat_values

    return panel, trigger, paths


def _write_labels_parquet(
    *,
    matrix: TrainingMatrix,
    labels_root: Path,
    label_name: str,
    k_ahead: int,
) -> None:
    """Persist the in-memory labels to a hive-partitioned parquet.

    ``compute_ship_metrics`` re-reads ``meta_ret`` from this store
    (PR-L's labels-root contract).  One partition per (ticker, asof_date).
    """
    events = matrix.events
    rows = events.copy()
    rows["label"] = matrix.y.to_numpy(dtype=np.int8)
    rows["pt_touch"] = np.nan
    rows["sl_touch"] = np.nan
    rows["sigma_t"] = 0.01
    rows["h_seconds"] = int(pd.Timedelta(days=k_ahead).total_seconds())
    rows["label_name"] = label_name

    # Coerce as_of/t1 to ns-precision UTC timestamps (write_labels_partition
    # asserts datetime64[ns, UTC]).
    rows["as_of"] = pd.to_datetime(rows["as_of"]).dt.tz_convert("UTC")
    rows["t1"] = pd.to_datetime(rows["t1"]).dt.tz_convert("UTC")

    # Partition: one (ticker, asof_date) file per event group.
    rows = rows.assign(asof_date=rows["as_of"].dt.date)
    for (ticker, asof_date), grp in rows.groupby(["ticker", "asof_date"]):
        write_labels_partition(
            label_name=label_name,
            ticker=str(ticker),
            asof_date=asof_date,
            rows=grp.drop(columns=["asof_date"]),
            root=labels_root,
        )


def _per_event_pnl(
    *,
    oos_proba: pd.Series,
    meta_ret: np.ndarray,
    cost_bps: float,
) -> pd.Series:
    """Per-event post-cost PnL series (mirrors ship_metrics._realised_pnl)."""
    delta = oos_proba.to_numpy(dtype=np.float64) - 0.5
    pos = np.sign(delta) * (np.abs(delta) > 0.05).astype(np.float64)
    cost_arr = cost_bps * 1e-4 * (pos != 0).astype(np.float64)
    pnl = pos * meta_ret - cost_arr
    return pd.Series(pnl, name="pnl", dtype=np.float64)


def _summarize_paths(
    fold_sharpes: Iterable[float],
) -> str:
    rows = [f"  path[{i}] sharpe = {s:+.4f}" for i, s in enumerate(fold_sharpes)]
    return "\n".join(rows)


def _write_insufficient_triggers_record(
    *,
    record_path: Path,
    err: InsufficientTriggers,
    card_grade: str,
    target_status: str,
    git_sha: str,
) -> None:
    """Write a 'insufficient triggers' verdict record (real --live)."""
    record_path.parent.mkdir(parents=True, exist_ok=True)
    as_of = dt.datetime.now(tz=dt.UTC).isoformat(timespec="seconds")
    body = [
        "# Strategy 005 — LOCK-018 advancement gate verdict (live)",
        "",
        f"**Date (UTC):** {as_of}",
        "**Mode:** live (real ORATS)",
        "**Sleeve:** strategy_005_vrp_ic_index",
        f"**Confluence grade:** {card_grade}",
        f"**Target status:** {target_status}",
        f"**Git SHA:** `{git_sha}`",
        f"**Window:** {err.window_start} → {err.window_end}",
        f"**Panel rows evaluated:** {err.n_rows}",
        f"**Primary-rule triggers:** {err.n_triggered}",
        "",
        "## Verdict: **INSUFFICIENT_TRIGGERS**",
        "",
        "The Strategy 005 primary rule fired fewer than 30 times in the "
        "specified window, so the AFML walk-forward / DSR pipeline cannot "
        "produce a stable four-metric verdict (DSR requires T >= 30 events "
        "for stable skew / kurtosis; CPCV requires len(X) >= n_groups).",
        "",
        "## What this means",
        "",
        "- This is **not a meta-labeler failure**; the meta-labeler was never "
        "  invoked. The primary-rule entry filter (vrp_adj >= 1.10, ivRank1y "
        "  in [0.30, 0.80], ts_vrp_ratio in [0.95, 1.10], gex_net_sign == 1, "
        "  oscillator_state == NEUTRAL) is more selective than the lookback "
        "  window provided.",
        "- The synthetic verdict on disk (`STRATEGY_005_LOCK_018_GATE_*.md` "
        "  without the `_LIVE` suffix) remains the wiring-correctness proof.",
        "- The ORATS-backed columns (`vrp_adj`, `ts_vrp_ratio`, `ivRank1y`, "
        "  `dlt25Iv30d`) are real; `gex_net_sign` and `oscillator_state` are "
        "  stubs (see `src/optionsr/strategies/strategy_005_vrp_ic_index/"
        "live_panel.py` module docstring) — the stubs are PERMISSIVE here "
        "  (always == required value) so the bottleneck is the real ORATS "
        "  conditions, not the stubs.",
        "",
        "## Diagnostics",
        "",
        "- Widen the date window (multi-year lookback) and re-run. Strategy "
        "  005's VRP-IC regime is historically thin; a 1-year window may "
        "  legitimately contain zero firings on SPY/QQQ/IWM.",
        "- Inspect the panel via `build_live_feature_panel(...)` and "
        "  `panel['vrp_adj'].quantile([0.5, 0.9])` to confirm the IV/HV ratio "
        "  rarely exceeds 1.10 in the window — this is real-market truth, "
        "  not a wiring bug.",
        "- A real PASS verdict (or even a real four-metric FAIL) requires "
        "  either (a) a multi-year window that includes vol-rich regimes, "
        "  or (b) the real S_GEX + L1 panels (currently stubbed) which may "
        "  add discriminative power the primary rule was tuned against.",
        "",
        "## Cross-references",
        "",
        "- LOCK-018 — advancement gate (DSR / path-IC / AUC / post-cost Sharpe).",
        "- UNIVERSE_LOCK_001 — pilot 23-ETF universe (data loaded, not trained).",
        "- `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-25.md` — "
        "  prior synthetic verdict (FAIL).",
    ]
    record_path.write_text("\n".join(body) + "\n")


def _write_decision_record(
    *,
    record_path: Path,
    ship_report,
    promo_result,
    card_grade: str,
    target_status: str,
    mode_str: str,
    n_events: int,
    fold_sharpes: list[float],
    git_sha: str,
) -> None:
    record_path.parent.mkdir(parents=True, exist_ok=True)
    as_of = dt.datetime.now(tz=dt.UTC).isoformat(timespec="seconds")
    metrics = ship_report.metrics
    decision = ship_report.ship_rule

    verdict = "PASS" if (decision.passed and promo_result.eligible) else "FAIL"
    blocking = ", ".join(decision.blocking_failures) if decision.blocking_failures else "(none)"
    gate_failures = ", ".join(promo_result.failures) if promo_result.failures else "(none)"

    body_lines = [
        "# Strategy 005 — LOCK-018 advancement gate verdict",
        "",
        f"**Date (UTC):** {as_of}",
        f"**Mode:** {mode_str}",
        "**Sleeve:** strategy_005_vrp_ic_index",
        f"**Confluence grade:** {card_grade}",
        f"**Target status:** {target_status}",
        f"**Git SHA:** `{git_sha}`",
        f"**Events evaluated:** {n_events}",
        "",
        f"## Verdict: **{verdict}**",
        "",
        "## Four-metric breakdown",
        "",
        "| Metric | Value | Threshold | Pass? |",
        "|---|---:|---:|:---:|",
        f"| AUC | {metrics.auc:.4f} | {decision.auc_threshold} | "
        f"{'✓' if metrics.auc >= decision.auc_threshold else '✗'} |",
        f"| path-IC | {metrics.path_ic:.4f} | {decision.path_ic_threshold} | "
        f"{'✓' if metrics.path_ic >= decision.path_ic_threshold else '✗'} |",
        f"| DSR | {metrics.dsr:.4f} | > {decision.dsr_threshold} | "
        f"{'✓' if metrics.dsr > decision.dsr_threshold else '✗'} |",
        f"| post-cost Sharpe | {metrics.sharpe_post_cost:.4f} | {decision.sharpe_threshold} | "
        f"{'✓' if metrics.sharpe_post_cost >= decision.sharpe_threshold else '✗'} |",
        "",
        f"**Ship-rule blocking failures:** {blocking}",
        f"**Promotion-gate failures:** {gate_failures}",
        "",
        "## CPCV configuration",
        "",
        f"- splits (n_groups): {ship_report.cpcv_n_groups}",
        f"- test groups: {ship_report.cpcv_n_test_groups}",
        f"- embargo: {ship_report.embargo_pct}",
        f"- n_trials: {ship_report.n_trials}",
        f"- n_train_events (sum across folds): {ship_report.n_train_events}",
        f"- n_test_events (OOS): {ship_report.n_test_events}",
        f"- cost_bps: {decision.cost_bps}",
        "",
        "## Per-path Sharpe",
        "",
        _summarize_paths(fold_sharpes),
        "",
        "## Diagnostics",
    ]
    diagnostics: list[str] = []
    if metrics.auc < decision.auc_threshold:
        diagnostics.append(
            f"- AUC {metrics.auc:.4f} below {decision.auc_threshold}: meta-labeler "
            "under-fit; try more meta features or extend the training window."
        )
    if metrics.path_ic < decision.path_ic_threshold:
        diagnostics.append(
            f"- path-IC {metrics.path_ic:.4f} below {decision.path_ic_threshold}: "
            "OOS proba ranking has weak Spearman vs realised label; consider a "
            "richer feature stack."
        )
    if metrics.dsr <= decision.dsr_threshold:
        diagnostics.append(
            f"- DSR {metrics.dsr:.4f} ≤ {decision.dsr_threshold} (strict-greater "
            "required): consider a longer history (T < 30 inflates DSR variance)."
        )
    if metrics.sharpe_post_cost < decision.sharpe_threshold:
        diagnostics.append(
            f"- Sharpe {metrics.sharpe_post_cost:.4f} below {decision.sharpe_threshold}: "
            "before re-tuning, try the proper iron-condor PnL simulator — the current "
            "5-day straddle proxy understates condor's positive theta in stable regimes."
        )
    if not diagnostics:
        diagnostics.append("- All four metrics clear; advancement to current_paper recommended.")
    body_lines.extend(diagnostics)

    body_lines.extend(
        [
            "",
            "## Raw `ShipMetricsReport` JSON",
            "",
            "```json",
            ship_report.model_dump_json(indent=2),
            "```",
        ]
    )
    record_path.write_text("\n".join(body_lines) + "\n")


# --- Mode entry points -------------------------------------------------------


def _run_synthetic(
    args: argparse.Namespace,
    *,
    card: dict,
) -> TrainingMatrix:
    panel, trigger, paths = _build_synthetic_inputs(n_events=args.n_events, seed=args.seed)
    # Wider barriers on the synthetic so triple-barrier produces a balanced
    # mix of +1/0/-1 classes. With (pt=1.0, sl=1.0) most events touch a
    # horizontal barrier before the vertical (terminal-window std ~ √k_ahead
    # × per-bar σ exceeds 1σ), which leaves the XGBoost wrapper with two
    # classes per CPCV fold and breaks fit() under multi:softprob. Real
    # ORATS straddle paths will use the AFML default (1.0, 1.0) since
    # historical IV moves are larger and span more events.
    matrix = build_training_matrix(panel, trigger, paths, k_ahead=5, pt_sl=(2.5, 2.5))
    return matrix


def _default_live_window() -> tuple[dt.date, dt.date]:
    """Default --live window: last 252 weekdays ending today (~1y lookback)."""
    end = dt.date.today()
    # 252 weekdays ≈ 366 calendar days; pad slightly to ensure coverage.
    start = (pd.bdate_range(end=end, periods=252).date)[0]
    return start, end


def _run_live(args: argparse.Namespace, *, card: dict) -> TrainingMatrix:
    """Build the live (real-ORATS) training matrix.

    Loads the pilot 23-ETF universe via the ORATS subprocess loader (with
    parquet cache at ``data/cache/orats/``), assembles the feature panel
    via :func:`build_live_feature_panel` (GEX + L1 columns are
    deterministic stubs — see that module's docstring), applies the
    Strategy 005 primary rule on the **3-ticker training universe only**
    (SPY/QQQ/IWM per card), and runs the resulting trigger through
    :func:`build_training_matrix` with a deterministic straddle path
    proxy (the live ORATS-strike-by-strike chain replay is a separate
    follow-on PR).
    """
    from optionsr.strategies.strategy_005_vrp_ic_index import (
        apply_primary_rule,
        synthesize_straddle_paths,
    )
    from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
        build_live_feature_panel,
    )
    from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
        PILOT_UNIVERSE_23,
        TRAINING_UNIVERSE_3,
    )

    start = dt.date.fromisoformat(args.start) if args.start else _default_live_window()[0]
    end = dt.date.fromisoformat(args.end) if args.end else _default_live_window()[1]
    if start > end:
        raise SystemExit(f"--start ({start}) must be <= --end ({end})")

    cache_dir = Path("data/cache/orats")
    load_universe = PILOT_UNIVERSE_23 if args.pilot else TRAINING_UNIVERSE_3
    LOGGER.info(
        "live: load=%d tickers (%s), training=%s, window=%s → %s, cache=%s",
        len(load_universe),
        "pilot" if args.pilot else "training-only",
        TRAINING_UNIVERSE_3,
        start,
        end,
        cache_dir,
    )

    panel = build_live_feature_panel(
        load_universe,
        start=start,
        end=end,
        cache_dir=cache_dir,
        lag_features=getattr(args, "lag_features", False),
    )
    # Restrict to the card's training universe before applying the primary
    # rule — pilot data was loaded for cross-sectional context only.
    panel = panel[panel.index.get_level_values("ticker").isin(TRAINING_UNIVERSE_3)]
    if panel.empty:
        raise RuntimeError(
            f"live feature panel is empty after restricting to "
            f"{TRAINING_UNIVERSE_3}; ORATS returned no data or "
            "the NaN-drop on primary features removed every row"
        )
    LOGGER.info("live: panel rows (training universe only) = %d", len(panel))

    trigger = apply_primary_rule(panel)
    n_triggered = int(trigger.sum())
    LOGGER.info("live: primary rule fired on %d / %d rows", n_triggered, len(panel))
    if n_triggered < 30:
        # Raise InsufficientTriggers so the main loop catches it and writes
        # an "insufficient-triggers" decision record instead of a four-metric
        # verdict. The verdict IS the deliverable — and "zero / very few
        # triggers in the lookback" is itself a meaningful real-data finding.
        raise InsufficientTriggers(
            n_triggered=n_triggered,
            n_rows=len(panel),
            window_start=start,
            window_end=end,
        )

    triggered_idx = trigger[trigger].index

    if getattr(args, "label_source", "straddle_proxy") == "iron_condor":
        # PR-VolSell-IronCondor-Sim (diagnostic 3): replace synthetic
        # straddle proxy + 30% flat-path injection with real iron-condor
        # PnL priced off ORATS hist-eod-strikes and Massive OHLCV.
        from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import (
            make_cached_chain_loader,
        )
        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_label import (
            build_training_matrix_from_iron_condor,
        )
        from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
            simulate_iron_condor_pnl,
        )
        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
            load_massive_panel,
        )

        triggers_df = pd.DataFrame(index=triggered_idx)
        # Build an underlying-close lookup table covering the union of
        # entry dates and the latest plausible expiry (~45 calendar days
        # past the latest trigger).
        last_trigger = pd.Timestamp(triggered_idx.get_level_values("trade_date").max()).date()
        ohlcv = load_massive_panel(
            TRAINING_UNIVERSE_3,
            start=start,
            end=last_trigger + dt.timedelta(days=60),
            asset_class="equities",
        )
        close_lookup = ohlcv["close"].dropna()

        def _underlying_loader(ticker, expiry_date):
            key = (pd.Timestamp(expiry_date), ticker.upper())
            try:
                return float(close_lookup.loc[key])
            except (KeyError, TypeError):
                return None

        chain_loader = make_cached_chain_loader(dte_low=25, dte_high=45, cache_dir=cache_dir)

        pnl_df, skips_df = simulate_iron_condor_pnl(
            triggers_df,
            orats_chain_loader=chain_loader,
            underlying_loader=_underlying_loader,
        )
        skip_pct = 100.0 * len(skips_df) / max(1, len(triggers_df))
        LOGGER.info(
            "iron-condor sim: %d priced / %d skipped (%.1f%% skip rate)",
            len(pnl_df),
            len(skips_df),
            skip_pct,
        )
        if skip_pct > 15.0:
            LOGGER.warning(
                "iron-condor skip rate %.1f%% > 15%% — chain coverage may "
                "warrant a separate PR per the handoff §skip-rate guidance",
                skip_pct,
            )
        if getattr(args, "iron_condor_skips_out", None):
            Path(args.iron_condor_skips_out).parent.mkdir(parents=True, exist_ok=True)
            skips_df.to_parquet(args.iron_condor_skips_out, index=False)
            LOGGER.info("wrote skips → %s", args.iron_condor_skips_out)
        if getattr(args, "iron_condor_pnl_out", None):
            Path(args.iron_condor_pnl_out).parent.mkdir(parents=True, exist_ok=True)
            pnl_df.to_parquet(args.iron_condor_pnl_out, index=False)
            LOGGER.info("wrote pnl → %s", args.iron_condor_pnl_out)

        return build_training_matrix_from_iron_condor(panel, trigger, pnl_df)

    LOGGER.warning(
        "label-source=straddle_proxy injects ~30%% synthetic flat paths to "
        "satisfy num_class=3; its metrics are NOT a valid advancement verdict "
        "(this is the artifact behind the historical DSR=1.0 / Sharpe=12.58 "
        "LIVE reports). Use --label-source=iron_condor for any real verdict.",
    )
    paths = synthesize_straddle_paths(triggered_idx, k_ahead=5, seed=args.seed)
    # XGBoost num_class=3 requires all three label classes per CPCV fold; the
    # straddle-path proxy only emits {-1, +1} from the AFML triple-barrier
    # (sigma is always positive for synthesized paths). Inject ~30% flat paths
    # (constant price across the 5-bar window) so triple_barrier_labels'
    # sigma<=0 short-circuit produces label=0 events. Same deterministic
    # workaround the synthetic mode applies — see _build_synthetic_inputs.
    # The iron-condor PnL simulator (--label-source=iron_condor) replaces
    # this proxy with real PnL that naturally produces tercile-split events.
    rng = np.random.default_rng(args.seed)
    flat_mask = rng.random(len(triggered_idx)) < 0.30
    if flat_mask.any():
        flat_values = np.ones((int(flat_mask.sum()), paths.shape[1]), dtype=np.float64)
        paths.iloc[flat_mask, :] = flat_values
    return build_training_matrix(panel, trigger, paths, k_ahead=5, pt_sl=(2.5, 2.5))


class InsufficientTriggers(RuntimeError):
    """Raised when --live's primary rule fires < 30 times in the window."""

    def __init__(
        self,
        *,
        n_triggered: int,
        n_rows: int,
        window_start: dt.date,
        window_end: dt.date,
    ) -> None:
        self.n_triggered = n_triggered
        self.n_rows = n_rows
        self.window_start = window_start
        self.window_end = window_end
        super().__init__(
            f"live primary rule fired on {n_triggered} / {n_rows} rows "
            f"({window_start} → {window_end}); < 30 minimum for DSR stability"
        )


# --- Main --------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    args = _parse_args(argv)
    card = _load_card()
    card_grade = _normalize_grade(str(card.get("confluence_grade", "triple-stack")))

    ship_rule = load_ship_rule()
    target_status = "current_paper"

    LOGGER.info(
        "strategy_005 LOCK-018 gate: mode=%s grade=%s n_groups=%d embargo=%g",
        "synthetic" if args.synthetic else "live",
        card_grade,
        ship_rule.cpcv_splits,
        ship_rule.cpcv_embargo_pct,
    )

    if args.synthetic:
        matrix = _run_synthetic(args, card=card)
    else:
        try:
            matrix = _run_live(args, card=card)
        except InsufficientTriggers as e:
            today_str = dt.datetime.now(tz=dt.UTC).strftime("%Y-%m-%d")
            record_path = (
                Path(args.decision_record_dir) / f"STRATEGY_005_LOCK_018_GATE_{today_str}_LIVE.md"
            )
            _write_insufficient_triggers_record(
                record_path=record_path,
                err=e,
                card_grade=card_grade,
                target_status=target_status,
                git_sha=_git_sha(),
            )
            LOGGER.info(
                "VERDICT: INSUFFICIENT_TRIGGERS | %d events (< 30) → %s",
                e.n_triggered,
                record_path,
            )
            print(
                json.dumps(
                    {
                        "verdict": "INSUFFICIENT_TRIGGERS",
                        "n_triggered": e.n_triggered,
                        "record": str(record_path),
                    }
                )
            )
            return 0

    LOGGER.info(
        "training matrix: X=%s y_unique=%s w_sum=%.4f",
        matrix.X.shape,
        sorted(matrix.y.unique().tolist()),
        float(matrix.w.sum()),
    )

    with tempfile.TemporaryDirectory(prefix="strategy_005_gate_") as tmpdir:
        labels_root = Path(tmpdir) / "labels_root"
        label_name = "strategy_005_tb_h5d_pt1.0sigma_sl1.0sigma"
        _write_labels_parquet(
            matrix=matrix,
            labels_root=labels_root,
            label_name=label_name,
            k_ahead=5,
        )
        wf_report = walk_forward(
            matrix=matrix,
            model_factory=build_meta_labeler,
            n_groups=ship_rule.cpcv_splits,
            n_test_groups=2,
            embargo_pct=ship_rule.cpcv_embargo_pct,
        )
        ship_report = compute_ship_metrics(
            wf_report=wf_report,
            matrix=matrix,
            sleeve="strategy_005_vrp_ic_index",
            git_sha=_git_sha(),
            labels_root=labels_root,
            n_trials=1,
            cost_bps=5.0,
            mode="hard",
        )

    if args.verbose:
        for i, fr in enumerate(wf_report.fold_results):
            LOGGER.info(
                "  fold[%d] n_train=%d n_test=%d auc=%.4f",
                i,
                fr.n_train,
                fr.n_test,
                fr.auc,
            )

    # PromotionInputs needs a per-event PnL series for the DSR call inside the
    # gate. Reconstruct it from the OOS proba + matrix.events.meta_ret using
    # the same convention as ship_metrics._realised_pnl, so the gate's DSR
    # agrees with the ship-rule DSR.
    pnl = _per_event_pnl(
        oos_proba=wf_report.oos_predictions,
        meta_ret=matrix.events["meta_ret"].to_numpy(dtype=np.float64),
        cost_bps=ship_report.ship_rule.cost_bps,
    )
    history_days = int((matrix.events["as_of"].max() - matrix.events["as_of"].min()).days)
    promo_inputs = PromotionInputs(
        auc=ship_report.metrics.auc,
        path_ic=ship_report.metrics.path_ic,
        returns=pnl,
        post_cost_sharpe=ship_report.metrics.sharpe_post_cost,
        trial_count=ship_report.n_trials,
        confluence_grade=card_grade,  # type: ignore[arg-type]
        history_days=history_days,
    )
    promo_result = check_promotion_eligibility(
        promo_inputs, target_status=target_status, ship_rule=ship_rule
    )

    today_str = dt.datetime.now(tz=dt.UTC).strftime("%Y-%m-%d")
    suffix = "_LIVE" if args.live else ""
    tag = f"_{args.record_tag}" if getattr(args, "record_tag", None) else ""
    record_path = (
        Path(args.decision_record_dir) / f"STRATEGY_005_LOCK_018_GATE_{today_str}{suffix}{tag}.md"
    )
    _write_decision_record(
        record_path=record_path,
        ship_report=ship_report,
        promo_result=promo_result,
        card_grade=card_grade,
        target_status=target_status,
        mode_str="synthetic" if args.synthetic else "live",
        n_events=len(matrix.X),
        fold_sharpes=wf_report.fold_sharpes,
        git_sha=ship_report.git_sha,
    )

    verdict = "PASS" if (ship_report.ship_rule.passed and promo_result.eligible) else "FAIL"
    LOGGER.info(
        "VERDICT: %s | AUC=%.4f path_ic=%.4f DSR=%.4f Sharpe=%.4f → %s",
        verdict,
        ship_report.metrics.auc,
        ship_report.metrics.path_ic,
        ship_report.metrics.dsr,
        ship_report.metrics.sharpe_post_cost,
        record_path,
    )
    if verdict == "FAIL":
        LOGGER.info("Ship-rule failures: %s", ship_report.ship_rule.blocking_failures)
        LOGGER.info("Promotion-gate failures: %s", list(promo_result.failures))
    else:
        LOGGER.info(
            "PASS path: caller may patch %s status -> current_paper (manual, separate commit)",
            _CARD_PATH.name,
        )

    # Always exit 0 — the verdict IS the deliverable.
    print(json.dumps({"verdict": verdict, "record": str(record_path)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
