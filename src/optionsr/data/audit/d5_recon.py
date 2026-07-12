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
_MEDIAN_REL_MAX = 0.001  # 0.1%
_P99_REL_MAX = 0.02  # 2%
_MIN_PAIRS = 500

_DATASET_RECON = "orats_stkpx_vs_massive_close"
_DATASET_BARS = "massive_bars_raw"

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id="stkpx_vs_massive_close",
        description="ORATS stkPx vs Massive RAW close relative-difference distribution",
        value="median rel diff <= 0.1% AND p99 rel diff <= 2%",
        rationale=(
            "Both are as-traded EOD prints. O-5 #4 assumed the settlement basis "
            "immaterial without measuring it; this measures the full distribution."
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
        check_id="split_registration",
        description="unregistered split-band close jumps on the sampled RAW bars",
        value="0 unregistered",
        rationale=(
            "A split-band close jump absent from corpactions injects a fake ~+-50% "
            "return into every cross-source comparison; reuses detect_unregistered_splits."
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
    threshold = "median rel diff <= 0.1% AND p99 rel diff <= 2%"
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
        return {"n": 0}, CheckResult(
            check_id=check_id,
            status=FAIL,
            threshold=threshold,
            measured="n=0 (no overlapping (ticker, trade_date) pairs)",
            detail="No sampled stkPx rows joined a Massive RAW close; basis unmeasurable.",
        )

    smp = sample.copy()
    smp["ticker"] = smp["ticker"].astype(str).str.upper()
    smp["date_key"] = pd.to_datetime(smp["trade_date"]).dt.normalize()

    bars = raw_bars.reset_index()
    bars["ticker"] = bars["ticker"].astype(str).str.upper()
    bars["date_key"] = pd.to_datetime(bars["trade_date"]).dt.normalize()

    joined = smp.merge(bars[["ticker", "date_key", "close"]], on=["ticker", "date_key"], how="left")
    matched = joined.loc[joined["close"].notna()].copy()
    matched["close"] = matched["close"].astype(float)
    matched = matched.loc[matched["close"] != 0.0]
    n = len(matched)
    if n == 0:
        return {"n": 0}, CheckResult(
            check_id=check_id,
            status=FAIL,
            threshold=threshold,
            measured="n=0 (no overlapping (ticker, trade_date) pairs)",
            detail="Sampler rows matched no non-zero Massive RAW close; basis unmeasurable.",
        )

    matched["stk_px"] = matched["stk_px"].astype(float)
    matched["abs_diff"] = (matched["stk_px"] - matched["close"]).abs()
    matched["rel_diff"] = matched["abs_diff"] / matched["close"].abs()
    absd = matched["abs_diff"].to_numpy()
    reld = matched["rel_diff"].to_numpy()

    dist: dict[str, Any] = {
        "n": n,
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
        f"n={n}; rel_diff median={dist['rel_median']:.4%} p95={dist['rel_p95']:.4%} "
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
# check 3
# ---------------------------------------------------------------------------
def _split_registration(
    ctx: AuditContext, raw_bars: pd.DataFrame | None, exc_rows: list[dict[str, Any]]
) -> CheckResult:
    threshold = "0 unregistered split-band jumps"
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
        return CheckResult(
            check_id=check_id,
            status=PASS,
            threshold=threshold,
            measured="0 unregistered (n_bars=0)",
            detail="",
        )

    actions = _splits_to_actions(ctx.corpactions.get("splits"), Split)
    flagged = detect_unregistered_splits(raw_bars, actions, bands=SPLIT_RATIO_BANDS)
    for hit in flagged:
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
    passed = len(flagged) == 0
    detail = "" if passed else f"{len(flagged)} split-band jump(s) absent from corpactions."
    return CheckResult(
        check_id=check_id,
        status=PASS if passed else FAIL,
        threshold=threshold,
        measured=f"{len(flagged)} unregistered across {len(raw_bars)} raw bars",
        detail=detail,
        n_exceptions=int(len(flagged)),
    )


# ---------------------------------------------------------------------------
# check 4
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
        _split_registration(ctx, raw_bars, exc_rows),
        _iv_surface_appendix(ctx),
    )
    return DimensionResult(
        dimension=DIMENSION,
        title=TITLE,
        checks=checks,
        exceptions=exceptions_frame(exc_rows),
    )
