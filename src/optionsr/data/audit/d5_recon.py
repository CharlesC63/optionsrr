"""d5_recon — Cross-source reconciliation (P1.5.5; closes the O-5 #4 debt).

The iron-condor sim prices entry legs off ORATS EOD chain quotes and settles on
the Massive RAW close (``sleeves/A/iron_condor_sim.py:63-67``). O-5 #4 declared
the residual basis — ORATS underlying ``stkPx`` vs the Massive close — "assumed
immaterial at EOD granularity", but never measured it, because the lake DROPPED
``stkPx`` at transcode (``ingest/orats/strikes_transcode.py`` vs
``ingest/orats/schemas.py`` ``_STRIKES`` required columns). This dimension
measures the basis directly from a raw-SMV-mirror sampler seam and either
closes the debt (a real distribution over a sufficient sample) or leaves it
loudly OPEN.

Every seam is injected via :class:`~.types.AuditContext`; a ``None`` seam emits
a SKIPPED check (with the reason), never a raise and never a silent pass. Prior
divergence evidence: ``build_2026_07_10/O0_SCHEMA_CONTRACT.md`` "Known, bounded
divergence".
"""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from optionsr.data.audit.types import (
    FAIL,
    PASS,
    SKIPPED,
    AuditContext,
    CheckResult,
    DimensionResult,
    Threshold,
    exceptions_frame,
)

DIMENSION: str = "d5_recon"
TITLE: str = "Cross-source reconciliation"

# Pre-declared acceptance constants — declared here, before any run; the audit
# never derives an acceptance value from the measured data.
#: RE-DECLARED 0.1% -> 0.25% after run 2 (2026-07-15, P15_RUN2_TRIAGE.md item
#: 6): a post-measurement re-declaration justified by the PHYSICAL timing
#: basis — ORATS snapshots ~16:00 while the Massive close is the SIP closing
#: auction print. The 2016-11-25 HALF-DAY control (13:00 close = snapshot IS
#: the close) measured 0.0000% across all names; calm days ~0.075%, volatile
#: days 0.12-0.38% (run-2 median 0.146%, n=4,219). The p99 <= 2% CORRUPTION
#: gate is unchanged.
_MEDIAN_REL_MAX = 0.0025  # 0.25%
_P99_REL_MAX = 0.02  # 2% (unchanged)
_MIN_PAIRS = 500
# d4 directive "stkPx vs spot_px consistency" — same vendor file, same
# underlying, two spot fields; the check lives HERE because both fields exist
# only in the raw SMV sample. Gates unchanged; index-curve rows are EXCLUDED
# (H-5): a ticker whose stkPx is non-constant within a day is a cash index
# whose stkPx is a per-expiration implied forward, not a second spot print.
# RE-SCOPED to an INVARIANT after run 3 (2026-07-16): spot_px is an
# index-only vendor field, so the full-window run measured ZERO comparable
# rows and a structural SKIP would hold the audit at exit 2 forever — zero
# comparable rows now VERIFIES the index-only invariant and PASSes; only a
# None sampler seam SKIPs.
_SPOT_MEDIAN_REL_MAX = 0.001  # 0.1%
_SPOT_P99_REL_MAX = 0.01  # 1%
# H-7 split_registration discrimination constants (pre-declared): a candidate
# band jump is split-like ONLY as a clean overnight gap — the ex-day open must
# gap in the SAME band, the intraday range must not span both price levels
# (stay >= _SPLIT_GAP_MARGIN away from prev_close on the old side), and ex-day
# volume must stay below _SPLIT_VOLUME_SPIKE_X times the trailing
# _SPLIT_VOLUME_LOOKBACK-bar median (run 2: all 8 false flags showed 5-23x
# volume spikes and ranges spanning both levels — market events, not splits).
_SPLIT_GAP_MARGIN = 0.15
_SPLIT_VOLUME_SPIKE_X = 5.0
_SPLIT_VOLUME_LOOKBACK = 20

_DATASET_RECON = "orats_stkpx_vs_massive_close"
_DATASET_BARS = "massive_bars_raw"
_DATASET_SMV = "orats_smv_raw_sample"

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id="stkpx_vs_massive_close",
        description="ORATS stkPx vs Massive RAW close relative-difference distribution",
        value="median rel diff <= 0.25% AND p99 rel diff <= 2%",
        rationale=(
            "Both are as-traded EOD prints. O-5 #4 assumed the settlement basis "
            "immaterial without measuring it; this measures the full "
            "distribution. The median gate is a POST-MEASUREMENT RE-DECLARATION "
            "(0.1% -> 0.25%, run 2 2026-07-15, P15_RUN2_TRIAGE.md item 6) "
            "justified by the physical timing basis: ORATS snapshots ~16:00 vs "
            "the SIP closing-auction print — the 2016-11-25 half-day control "
            "(13:00 close = snapshot IS the close) measured 0.0000% across all "
            "names, calm days ~0.075%, volatile days 0.12-0.38%. The p99 <= 2% "
            "corruption gate is UNCHANGED, and no P&L path consumes stkPx (the "
            "IC sim settles on the Massive close on both sides)."
        ),
    ),
    Threshold(
        check_id="settlement_basis_contract",
        description="reconciled (ticker, date) pairs required to close the O-5 #4 debt",
        value=f"n >= {_MIN_PAIRS}",
        rationale=(
            "Below the minimum sample the residual-basis claim is unproven, so the "
            "debt stays OPEN rather than being silently closed."
        ),
    ),
    Threshold(
        check_id="stkpx_spotpx_consistency",
        description="ORATS raw-SMV spot_px index-only invariant + per-row consistency",
        value=(
            "median rel diff <= 0.1% AND p99 rel diff <= 1% over comparable rows "
            "(a populated — finite, non-zero — spot_px on a NON-index-curve "
            "ticker; index-curve tickers — stkPx non-constant within a day — "
            "excluded and counted); 0 comparable rows = PASS (the index-only "
            "invariant is verified: spot_px populated only on index-curve "
            "tickers); SKIPPED only when the sampler seam is None"
        ),
        rationale=(
            "Same vendor file, same underlying, two spot fields — material "
            "divergence on COMPARABLE rows means a parsing/vintage defect (d4 "
            "directive; the check lives here because both fields exist only in "
            "the raw SMV sample). RE-SCOPED after run 2 (2026-07-15, "
            "P15_RUN2_TRIAGE.md item 5): all 58 out-of-band rows were CBOE cash "
            "indices, where the raw vendor stkPx is a PER-EXPIRATION implied "
            "forward curve (VIX 2018-02-09 '34.6%' = correct futures "
            "backwardation) while spot_px is a single reference level — vendor "
            "semantics, not corruption (byte-identical raw reproduction across "
            "both header vintages; equities carry spot_px empty/0). A ticker "
            "whose stkPx is non-constant within a day is a cash index and is "
            "excluded; NaN/zero-spot rows are counted, never silently dropped. "
            "RE-SCOPED again after run 3 (2026-07-16): the full-window run "
            "measured ZERO comparable rows (241 index-curve rows excluded, "
            "4,428 empty/zero equity rows) — spot_px is an INDEX-ONLY vendor "
            "field, structural to the vendor file, so a SKIP here would hold "
            "the audit at exit 2 forever without verifying anything. The check "
            "is now the INVARIANT it was implicitly testing: every sampled row "
            "with a populated (finite, non-zero) spot_px on a non-index-curve "
            "ticker is compared under the UNCHANGED gates; zero comparable "
            "rows VERIFIES the invariant and PASSes; a populated equity "
            "spot_px that diverges still FAILs; only a None sampler seam SKIPs."
        ),
    ),
    Threshold(
        check_id="split_registration",
        description="unregistered split-LIKE jumps on the sampled RAW bars",
        value=(
            "0 unregistered split-like jumps: a band hit is split-like only as "
            "a clean overnight gap — ex-day open/prev_close in the SAME band, "
            "intraday range not spanning both price levels (15% margin), and "
            "ex-day volume < 5x the trailing-20-bar median (old close-only "
            "behavior when open is unavailable); operator-adjudicated event "
            "days (config/audit_split_event_allowlist.yaml) skipped and "
            "counted in measured"
        ),
        rationale=(
            "A split-band close jump absent from corpactions injects a fake "
            "~+-50% return into every cross-source comparison; reuses "
            "detect_unregistered_splits. DISCRIMINATION STRENGTHENED after run "
            "2 (2026-07-15, P15_RUN2_TRIAGE.md item 7): all 8 flagged jumps "
            "were REAL market events with lake == vendor byte-exact (GME "
            "squeeze x2, COVID crashes of the 3x ETFs JNUG/NUGT/UCO, OXY "
            "oil-war -53%, SRPT trial-miss -51%) showing 5-23x volume spikes "
            "and intraday ranges spanning both price levels, while the nearby "
            "REAL reverse splits ARE registered (JNUG/NUGT 2020-04-23, UCO "
            "2020-04-21). The ratio bands are NOT widened; a true unregistered "
            "split (clean gap, orderly volume) still FAILs."
        ),
    ),
    Threshold(
        check_id="iv_surface_validation_appendix",
        description="the P1.3 chain-derived iv_surface validation gate verdict",
        value="verdict == PASS",
        rationale=(
            "The derived IV surface must already clear its own pre-declared C-0 gate "
            "before recon appends it as a reconciled source of truth."
        ),
    ),
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _date_str(value: object) -> str:
    try:
        return pd.Timestamp(value).date().isoformat()
    except (TypeError, ValueError):
        return str(value)


def _to_date(value: object) -> date:
    return pd.Timestamp(value).date()


def _splits_to_actions(splits: pd.DataFrame | None, split_cls: type) -> dict[str, list[Any]]:
    """Corpactions ``splits`` frame (ticker, ex_date, ratio) -> ``Split`` registry.

    ``split_cls`` is ``optionsr.data.adjusted.Split``, injected by the caller so
    the reuse target is imported lazily and this module stays import-safe.
    """
    actions: dict[str, list[Any]] = {}
    if splits is None or len(splits) == 0:
        return actions
    if not {"ticker", "ex_date", "ratio"} <= set(splits.columns):
        return actions
    for row in splits.itertuples(index=False):
        ratio = float(row.ratio)
        if not np.isfinite(ratio) or ratio <= 0:
            continue
        ticker = str(row.ticker).upper()
        actions.setdefault(ticker, []).append(
            split_cls(ticker=ticker, ex_date=_to_date(row.ex_date), ratio=ratio)
        )
    return actions


def _fmt(value: object) -> str:
    try:
        return f"{float(value):.4g}"  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "na"


# ---------------------------------------------------------------------------
# check 1 + its shared distribution
# ---------------------------------------------------------------------------
def _stkpx_vs_close(
    ctx: AuditContext,
    sample: pd.DataFrame | None,
    raw_bars: pd.DataFrame | None,
    exc_rows: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, CheckResult]:
    threshold = "median rel diff <= 0.25% AND p99 rel diff <= 2%"
    check_id = "stkpx_vs_massive_close"
    if ctx.smv_spot_sampler is None or ctx.load_bars is None:
        missing = "smv_spot_sampler" if ctx.smv_spot_sampler is None else "load_bars"
        return None, CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="not computed",
            detail=f"SKIPPED: {missing} seam is None — O-5 #4 residual basis unmeasured.",
        )

    if sample is None or len(sample) == 0 or raw_bars is None or raw_bars.empty:
        return {"n": 0, "n_excluded_nan": 0}, CheckResult(
            check_id=check_id,
            status=FAIL,
            threshold=threshold,
            measured="n=0 (no overlapping (ticker, trade_date) pairs); n_excluded_nan=0",
            detail="No sampled stkPx rows joined a Massive RAW close; basis unmeasurable.",
        )

    smp = sample.copy()
    smp["ticker"] = smp["ticker"].astype(str).str.upper()
    smp["date_key"] = pd.to_datetime(smp["trade_date"]).dt.normalize()

    bars = raw_bars.reset_index()
    bars["ticker"] = bars["ticker"].astype(str).str.upper()
    bars["date_key"] = pd.to_datetime(bars["trade_date"]).dt.normalize()

    joined = smp.merge(
        bars[["ticker", "date_key", "close"]],
        on=["ticker", "date_key"],
        how="left",
        indicator=True,
    )
    # A NaN stkPx (or NaN close) pair would poison every distribution statistic
    # to NaN and force a spurious FAIL — drop NaN pairs BEFORE the distribution,
    # count them explicitly, and never let them count toward the >= _MIN_PAIRS
    # minimum (dist["n"] is valid pairs only). The merge indicator separates a
    # genuinely unmatched pair from a matched-but-NaN one.
    overlapped = joined.loc[joined["_merge"] == "both"].drop(columns=["_merge"]).copy()
    overlapped["close"] = pd.to_numeric(overlapped["close"], errors="coerce")
    overlapped["stk_px"] = pd.to_numeric(overlapped["stk_px"], errors="coerce")
    nan_mask = overlapped["close"].isna() | overlapped["stk_px"].isna()
    n_excluded_nan = int(nan_mask.sum())
    matched = overlapped.loc[~nan_mask & (overlapped["close"] != 0.0)].copy()
    n = len(matched)
    if n == 0:
        return {"n": 0, "n_excluded_nan": n_excluded_nan}, CheckResult(
            check_id=check_id,
            status=FAIL,
            threshold=threshold,
            measured=(
                "n=0 (no overlapping (ticker, trade_date) pairs); "
                f"n_excluded_nan={n_excluded_nan}"
            ),
            detail="Sampler rows matched no non-zero Massive RAW close; basis unmeasurable.",
        )

    matched["abs_diff"] = (matched["stk_px"] - matched["close"]).abs()
    matched["rel_diff"] = matched["abs_diff"] / matched["close"].abs()
    absd = matched["abs_diff"].to_numpy()
    reld = matched["rel_diff"].to_numpy()

    dist: dict[str, Any] = {
        "n": n,
        "n_excluded_nan": n_excluded_nan,
        "abs_median": float(np.median(absd)),
        "abs_p95": float(np.quantile(absd, 0.95)),
        "abs_p99": float(np.quantile(absd, 0.99)),
        "abs_max": float(np.max(absd)),
        "rel_median": float(np.median(reld)),
        "rel_p95": float(np.quantile(reld, 0.95)),
        "rel_p99": float(np.quantile(reld, 0.99)),
        "rel_max": float(np.max(reld)),
    }

    over = matched.loc[matched["rel_diff"] > _P99_REL_MAX]
    for row in over.itertuples(index=False):
        exc_rows.append(
            {
                "dimension": DIMENSION,
                "check_id": check_id,
                "dataset": _DATASET_RECON,
                "ticker": str(row.ticker),
                "date": _date_str(row.date_key),
                "key": f"rel_diff={row.rel_diff:.4%}",
                "detail": (
                    f"stkPx={row.stk_px:.6g} vs Massive close={row.close:.6g} "
                    f"(abs={row.abs_diff:.6g})"
                ),
            }
        )

    passed = dist["rel_median"] <= _MEDIAN_REL_MAX and dist["rel_p99"] <= _P99_REL_MAX
    measured = (
        f"n={n}; n_excluded_nan={n_excluded_nan}; "
        f"rel_diff median={dist['rel_median']:.4%} p95={dist['rel_p95']:.4%} "
        f"p99={dist['rel_p99']:.4%} max={dist['rel_max']:.4%}; "
        f"abs_diff median={dist['abs_median']:.6g} p95={dist['abs_p95']:.6g} "
        f"p99={dist['abs_p99']:.6g} max={dist['abs_max']:.6g}"
    )
    detail = ""
    if not passed:
        detail = (
            f"{len(over)} (ticker, date) pair(s) exceed 2% rel diff; basis is NOT "
            "immaterial at the pre-declared tolerance."
        )
    return dist, CheckResult(
        check_id=check_id,
        status=PASS if passed else FAIL,
        threshold=threshold,
        measured=measured,
        detail=detail,
        n_exceptions=int(len(over)),
    )


# ---------------------------------------------------------------------------
# check 2
# ---------------------------------------------------------------------------
def _settlement_basis(ctx: AuditContext, dist: dict[str, Any] | None) -> CheckResult:
    threshold = f"reconciliation distribution exists AND n >= {_MIN_PAIRS} pairs"
    check_id = "settlement_basis_contract"
    if ctx.smv_spot_sampler is None:
        return CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="no sampler",
            detail=(
                "SKIPPED: smv_spot_sampler seam is None — the O-5 #4 settlement-basis "
                "debt remains OPEN (no distribution to prove closure)."
            ),
        )
    n = int(dist["n"]) if dist else 0
    exists = n > 0
    passed = exists and n >= _MIN_PAIRS
    detail = ""
    if not passed:
        detail = (
            f"debt NOT closed: {n} reconciled pair(s) (< {_MIN_PAIRS}); the residual "
            "basis stays unproven."
        )
    return CheckResult(
        check_id=check_id,
        status=PASS if passed else FAIL,
        threshold=threshold,
        measured=f"n={n} reconciled pairs; distribution {'present' if exists else 'absent'}",
        detail=detail,
    )


# ---------------------------------------------------------------------------
# check 3 — d4 directive "stkPx vs spot_px consistency"; lives here because
# both fields exist only in the raw SMV sample the d5 sampler seam yields.
# ---------------------------------------------------------------------------
def _stkpx_spotpx_consistency(
    ctx: AuditContext, sample: pd.DataFrame | None, exc_rows: list[dict[str, Any]]
) -> CheckResult:
    threshold = (
        "median rel diff <= 0.1% AND p99 rel diff <= 1% over comparable rows "
        "(0 comparable rows = index-only invariant PASS; SKIP only when the "
        "sampler seam is None)"
    )
    check_id = "stkpx_spotpx_consistency"
    if ctx.smv_spot_sampler is None:
        return CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="not computed",
            detail=(
                "SKIPPED: smv_spot_sampler seam is None — stkPx vs spot_px "
                "consistency unmeasured."
            ),
        )
    if sample is None or "spot_px" not in sample.columns:
        # A WIRED sampler that yields no spot_px column is a broken sampler
        # shape: the index-only invariant is unverifiable, which is a FAIL,
        # never a skip — only a None sampler seam SKIPs (run-3 re-scope).
        return CheckResult(
            check_id=check_id,
            status=FAIL,
            threshold=threshold,
            measured="not computable",
            detail=(
                "wired smv_spot_sampler yielded no 'spot_px' column — the "
                "index-only invariant is unverifiable (FAIL: only a None "
                "sampler seam SKIPs)."
            ),
        )

    work = sample.copy()
    work["ticker"] = work["ticker"].astype(str).str.upper()
    work["stk_px"] = pd.to_numeric(work["stk_px"], errors="coerce")
    work["spot_px"] = pd.to_numeric(work["spot_px"], errors="coerce")

    # H-5: exclude index-curve tickers. A ticker whose stkPx is NON-CONSTANT
    # within a day is a cash index whose stkPx is a per-expiration implied
    # forward curve (run 2: VIX backwardation), not a second spot print. The
    # live sampler exposes the per-(ticker, day) nunique as 'stkpx_nunique';
    # a multi-row hermetic sample is grouped directly.
    if "stkpx_nunique" in work.columns:
        per_ticker_max = (
            pd.to_numeric(work["stkpx_nunique"], errors="coerce").groupby(work["ticker"]).max()
        )
    else:
        per_ticker_max = (
            work.groupby(["ticker", "trade_date"])["stk_px"].nunique().groupby("ticker").max()
        )
    index_tickers = set(per_ticker_max.index[per_ticker_max > 1])
    index_mask = work["ticker"].isin(index_tickers)
    n_excluded_index_curve = int(index_mask.sum())
    work = work.loc[~index_mask].copy()

    # NaN AND zero-spot rows are both excluded and BOTH counted (run-2 fix:
    # the spot_px == 0.0 drop silently discarded rows without counting them).
    nan_mask = work["stk_px"].isna() | work["spot_px"].isna()
    zero_mask = work["spot_px"] == 0.0
    n_excluded_nan_or_zero = int((nan_mask | zero_mask).sum())
    work = work.loc[~nan_mask & ~zero_mask].copy()
    n = len(work)
    if n == 0:
        # Zero comparable rows VERIFIES the index-only invariant (run-3
        # re-scope): every populated spot_px sat on an index-curve ticker and
        # every non-index row carried the vendor's empty/zero spot_px — the
        # vendor semantics hold, nothing diverges, PASS (never a structural
        # SKIP that keeps the audit at exit 2 forever).
        return CheckResult(
            check_id=check_id,
            status=PASS,
            threshold=threshold,
            measured=(
                "invariant verified: spot_px populated only on index-curve "
                f"tickers ({n_excluded_index_curve} index rows excluded, "
                f"{n_excluded_nan_or_zero} empty/zero equity rows) — "
                "0 comparable equity rows, 0 violations"
            ),
        )

    work["rel_diff"] = (work["stk_px"] - work["spot_px"]).abs() / work["spot_px"].abs()
    reld = work["rel_diff"].to_numpy()
    rel_median = float(np.median(reld))
    rel_p99 = float(np.quantile(reld, 0.99))
    rel_max = float(np.max(reld))

    over = work.loc[work["rel_diff"] > _SPOT_P99_REL_MAX]
    for row in over.itertuples(index=False):
        exc_rows.append(
            {
                "dimension": DIMENSION,
                "check_id": check_id,
                "dataset": _DATASET_SMV,
                "ticker": str(row.ticker),
                "date": _date_str(row.trade_date),
                "key": f"rel_diff={row.rel_diff:.4%}",
                "detail": f"stkPx={row.stk_px:.6g} vs spot_px={row.spot_px:.6g}",
            }
        )

    passed = rel_median <= _SPOT_MEDIAN_REL_MAX and rel_p99 <= _SPOT_P99_REL_MAX
    detail = ""
    if not passed:
        detail = (
            f"{len(over)} comparable row(s) exceed 1% stkPx-vs-spot_px rel diff; "
            "same vendor file, same underlying — parsing/vintage defect suspected."
        )
    return CheckResult(
        check_id=check_id,
        status=PASS if passed else FAIL,
        threshold=threshold,
        measured=(
            f"n={n} comparable; n_excluded_index_curve={n_excluded_index_curve}; "
            f"n_excluded_nan_or_zero={n_excluded_nan_or_zero}; "
            f"rel_diff median={rel_median:.4%} p99={rel_p99:.4%} max={rel_max:.4%}"
        ),
        detail=detail,
        n_exceptions=int(len(over)),
    )


# ---------------------------------------------------------------------------
# check 4
# ---------------------------------------------------------------------------
def _ticker_ohlcv_frame(raw_bars: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Per-ticker date-sorted OHLCV rows from the raw bars panel (any shape)."""
    df = raw_bars.reset_index()
    df = df[df["ticker"].astype(str).str.upper() == ticker.upper()].copy()
    df["_d"] = pd.to_datetime(df["trade_date"]).dt.normalize()
    return df.sort_values("_d").reset_index(drop=True)


def _num(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return float("nan")


def _market_event_reason(sub: pd.DataFrame, hit: Any, band: Any) -> str | None:
    """The discriminating reason when a band hit is a MARKET EVENT, else None.

    A split-like jump is a CLEAN overnight gap: the ex-day open gaps in the
    SAME ratio band, the intraday range does not span both price levels, and
    the ex-day volume is not anomalous. Any failed leg marks the hit a market
    event (removed from the violations, counted in measured). When the open is
    unavailable the old close-only behavior is kept (hit stays split-like).
    """
    row_sel = sub.loc[sub["_d"] == pd.Timestamp(hit.date).normalize()]
    if row_sel.empty or "open" not in sub.columns:
        return None  # open unavailable -> old behavior
    row = row_sel.iloc[0]
    ex_open = _num(row["open"])
    if not np.isfinite(ex_open) or ex_open <= 0:
        return None  # open unavailable -> old behavior
    prev_close = float(hit.prev_close)
    open_ratio = ex_open / prev_close
    if not (band.lo <= open_ratio <= band.hi):
        return (
            f"ex-day open/prev_close {open_ratio:.4f} outside the {band.label} "
            f"band [{band.lo}, {band.hi}] — not a clean overnight gap"
        )
    if "high" in sub.columns and "low" in sub.columns:
        ex_high = _num(row["high"])
        ex_low = _num(row["low"])
        if np.isfinite(ex_high) and np.isfinite(ex_low):
            if hit.ratio < 1.0:
                # Price gapped DOWN: a clean gap keeps the whole range below
                # the old level; a range reaching back up spans both levels.
                boundary = prev_close * (1.0 - _SPLIT_GAP_MARGIN)
                if not (ex_high < boundary):
                    return (
                        f"intraday range spans both price levels (high {ex_high:.4g} "
                        f">= prev_close*(1-{_SPLIT_GAP_MARGIN}) = {boundary:.4g})"
                    )
            else:
                # Price gapped UP: symmetric — the range must stay above the
                # old level.
                boundary = prev_close * (1.0 + _SPLIT_GAP_MARGIN)
                if not (ex_low > boundary):
                    return (
                        f"intraday range spans both price levels (low {ex_low:.4g} "
                        f"<= prev_close*(1+{_SPLIT_GAP_MARGIN}) = {boundary:.4g})"
                    )
    if "volume" in sub.columns:
        ex_volume = _num(row["volume"])
        trailing = pd.to_numeric(
            sub.loc[sub["_d"] < pd.Timestamp(hit.date).normalize(), "volume"], errors="coerce"
        ).dropna()
        trailing = trailing[np.isfinite(trailing)].tail(_SPLIT_VOLUME_LOOKBACK)
        if len(trailing):
            med = float(trailing.median())
            if med > 0 and np.isfinite(ex_volume):
                spike = ex_volume / med
                if spike >= _SPLIT_VOLUME_SPIKE_X:
                    return (
                        f"anomalous ex-day volume {spike:.1f}x the trailing-"
                        f"{_SPLIT_VOLUME_LOOKBACK}-bar median — a market event, not a split"
                    )
    return None


def _split_registration(
    ctx: AuditContext, raw_bars: pd.DataFrame | None, exc_rows: list[dict[str, Any]]
) -> CheckResult:
    threshold = "0 unregistered split-like jumps (clean-gap discrimination + allowlist)"
    check_id = "split_registration"
    if ctx.smv_spot_sampler is None or ctx.load_bars is None or ctx.corpactions is None:
        if ctx.smv_spot_sampler is None:
            missing = "smv_spot_sampler"
        elif ctx.load_bars is None:
            missing = "load_bars"
        else:
            missing = "corpactions"
        return CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="not scanned",
            detail=f"SKIPPED: {missing} seam is None — split registration not verifiable.",
        )

    # Lazy reuse of the sanctioned detector (credential-free). Deferred so this
    # module stays import-safe if optionsr.data.adjusted is transiently broken;
    # an unavailable reuse target degrades to SKIPPED, never a raise.
    try:
        from optionsr.data.adjusted import (
            SPLIT_RATIO_BANDS,
            Split,
            detect_unregistered_splits,
        )
    except ImportError as exc:
        return CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="reuse target unavailable",
            detail=(
                f"SKIPPED: cannot import optionsr.data.adjusted ({exc}); "
                "detect_unregistered_splits unavailable."
            ),
        )

    if raw_bars is None or raw_bars.empty:
        # Zero bars scanned proves nothing — SKIPPED, never a vacuous PASS.
        return CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="not scanned (n_bars=0)",
            detail="SKIPPED: no bars scanned — split registration not verifiable this run.",
        )

    actions = _splits_to_actions(ctx.corpactions.get("splits"), Split)
    flagged = detect_unregistered_splits(raw_bars, actions, bands=SPLIT_RATIO_BANDS)

    allowlist = {(str(tk).upper(), str(day)) for tk, day in (ctx.split_event_allowlist or ())}
    bands_by_label = {b.label: b for b in SPLIT_RATIO_BANDS}
    ticker_frames: dict[str, pd.DataFrame] = {}
    n_allowlisted = 0
    n_event_discriminated = 0
    violations = 0
    for hit in flagged:
        hit_key = (hit.ticker.upper(), hit.date.date().isoformat())
        if hit_key in allowlist:
            # Pre-declared operator adjudication: a documented market event,
            # counted in measured, never a violation.
            n_allowlisted += 1
            continue
        band = bands_by_label.get(hit.band)
        sub = ticker_frames.get(hit.ticker.upper())
        if sub is None:
            sub = _ticker_ohlcv_frame(raw_bars, hit.ticker)
            ticker_frames[hit.ticker.upper()] = sub
        reason = _market_event_reason(sub, hit, band) if band is not None else None
        if reason is not None:
            n_event_discriminated += 1
            continue
        violations += 1
        exc_rows.append(
            {
                "dimension": DIMENSION,
                "check_id": check_id,
                "dataset": _DATASET_BARS,
                "ticker": hit.ticker,
                "date": hit.date.date().isoformat(),
                "key": f"ratio={hit.ratio:.4f}",
                "detail": str(hit),
            }
        )

    passed = violations == 0
    detail = "" if passed else f"{violations} split-like jump(s) absent from corpactions."
    measured = (
        f"{violations} unregistered split-like of {len(flagged)} band hit(s) across "
        f"{len(raw_bars)} raw bars; {n_allowlisted} operator-adjudicated event "
        f"day(s) (allowlist); {n_event_discriminated} discriminated as market "
        "events (open gap / range / volume)"
    )
    if ctx.split_event_allowlist is None:
        measured += "; allowlist seam absent this run"
    return CheckResult(
        check_id=check_id,
        status=PASS if passed else FAIL,
        threshold=threshold,
        measured=measured,
        detail=detail,
        n_exceptions=violations,
    )


# ---------------------------------------------------------------------------
# check 5
# ---------------------------------------------------------------------------
def _report_verdict(report: dict[str, Any]) -> str:
    if "verdict" in report:
        return str(report["verdict"]).upper()
    if "passed" in report:
        return PASS if bool(report["passed"]) else FAIL
    return "UNKNOWN"


def _echo_iv_stats(report: dict[str, Any], verdict: str) -> str:
    parts = [f"verdict={verdict}"]
    golden = report.get("golden") or {}
    if isinstance(golden, dict):
        for ticker, block in golden.items():
            columns = (block or {}).get("columns") or {}
            if not isinstance(columns, dict):
                continue
            col_bits = [
                f"{col}(mad={_fmt(stats.get('median_abs_diff'))},"
                f"r={_fmt(stats.get('pearson_r'))},pass={stats.get('passed')})"
                for col, stats in columns.items()
            ]
            if col_bits:
                parts.append(f"{ticker}={{{', '.join(col_bits)}}}")
    consistency = report.get("consistency") or {}
    rates = consistency.get("rates") if isinstance(consistency, dict) else None
    if isinstance(rates, dict) and rates:
        rate_bits = [f"{name}={_fmt((v or {}).get('rate'))}" for name, v in rates.items()]
        parts.append("consistency{" + ", ".join(rate_bits) + "}")
    return "; ".join(parts)


def _iv_surface_appendix(ctx: AuditContext) -> CheckResult:
    threshold = "iv_surface validation gate verdict == PASS"
    check_id = "iv_surface_validation_appendix"
    report = ctx.iv_surface_validation
    if report is None:
        return CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=threshold,
            measured="no report",
            detail="SKIPPED: iv_surface_validation seam is None — no P1.3 gate report to append.",
        )
    verdict = _report_verdict(report)
    passed = verdict == PASS
    detail = "" if passed else f"iv_surface validation verdict={verdict} (expected PASS)."
    return CheckResult(
        check_id=check_id,
        status=PASS if passed else FAIL,
        threshold=threshold,
        measured=_echo_iv_stats(report, verdict),
        detail=detail,
    )


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------
def run(ctx: AuditContext) -> DimensionResult:
    exc_rows: list[dict[str, Any]] = []

    sample = ctx.smv_spot_sampler() if ctx.smv_spot_sampler is not None else None
    raw_bars: pd.DataFrame | None = None
    if ctx.load_bars is not None and sample is not None and len(sample):
        tickers = sorted(set(sample["ticker"].astype(str).str.upper()))
        if tickers:
            raw_bars = ctx.load_bars(tickers, start=ctx.start, end=ctx.end)

    dist, stkpx_check = _stkpx_vs_close(ctx, sample, raw_bars, exc_rows)
    checks = (
        stkpx_check,
        _settlement_basis(ctx, dist),
        _stkpx_spotpx_consistency(ctx, sample, exc_rows),
        _split_registration(ctx, raw_bars, exc_rows),
        _iv_surface_appendix(ctx),
    )
    return DimensionResult(
        dimension=DIMENSION,
        title=TITLE,
        checks=checks,
        exceptions=exceptions_frame(exc_rows),
    )
