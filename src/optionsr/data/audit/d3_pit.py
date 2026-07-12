"""d3_pit — point-in-time honesty (P1.5.3).

Four checks that a downstream backtest can never look ahead of what the lake
actually knew at as-of time:

1. ``strikes_day_ticker_pit`` — strikes rows must honor the vendor sidecar day.
   A ticker with rows on a trade_date whose sidecar day was never staged
   (absent) or failed at source is post-hoc backfill, not point-in-time data.
2. ``universe_manifest_asof`` — the transcoder coverage manifest must carry no
   (ticker, month) partition dated after ``ctx.end`` (future-dated = look-ahead).
3. ``raw_adjusted_separation`` — RAW Massive bars must JUMP across a registered
   split; a flat series means split-ADJUSTED data leaked into the RAW surface
   (the XOP de-registration bug — see docs/architecture/data_dictionary.md).
4. ``corpactions_spot_check`` — the splits reference table must be internally
   consistent (ratio == split_to/split_from, no duplicate (ticker, ex_date)).

Every seam is injected via :class:`~optionsr.data.audit.types.AuditContext`; a
``None`` seam yields a SKIPPED check (reason in ``detail``), never a raise or a
silent pass.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd

from optionsr.data.audit.types import (
    FAIL,
    PASS,
    SKIPPED,
    AuditContext,
    CheckResult,
    DimensionResult,
    Threshold,
    empty_exceptions,
    exceptions_frame,
)

DIMENSION: str = "d3_pit"
TITLE: str = "Point-in-time honesty"

CHECK_STRIKES_PIT = "strikes_day_ticker_pit"
CHECK_MANIFEST_ASOF = "universe_manifest_asof"
CHECK_RAW_ADJ = "raw_adjusted_separation"
CHECK_CORPACTIONS = "corpactions_spot_check"

#: Tolerance band on the raw close-ratio vs the registered split ratio. A real
#: split moves the raw close by the ratio; the band absorbs one-day drift, but a
#: flat (adjusted-leaked) series lands far outside it.
RAW_ADJ_BAND = 0.15

#: Calendar days either side of an ex_date over which raw bars are loaded to
#: bracket the split (daily bars → a week-plus captures the pre/post closes).
_BRACKET_DAYS = 10

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id=CHECK_STRIKES_PIT,
        description="Strikes rows honor the vendor sidecar day",
        value=(
            "0 (date,ticker) rows on an absent/failed sidecar day; observed "
            "ticker count == sidecar n_tickers on full-universe loads"
        ),
        rationale=(
            "Point-in-time honesty: a vendor day that was never staged (absent) "
            "or failed at source cannot legitimately yield strikes rows — such "
            "rows are post-hoc backfill."
        ),
    ),
    Threshold(
        check_id=CHECK_MANIFEST_ASOF,
        description="No coverage dated after the audit end month",
        value="0 (ticker,month) manifest rows with n_rows>0 for a month after ctx.end",
        rationale=(
            "As-of honesty: coverage for a calendar month later than the audit "
            "end date could not have existed at as-of time (future-dated = look-ahead)."
        ),
    ),
    Threshold(
        check_id=CHECK_RAW_ADJ,
        description="RAW bars jump across a registered split",
        value="|observed_close_ratio - split_ratio| / split_ratio <= 0.15 for every known split",
        rationale=(
            "RAW Massive bars must show splits; a flat series across a real split "
            "means split-ADJUSTED data leaked into the RAW surface (the XOP "
            "de-registration bug). The band tolerates real one-day drift."
        ),
    ),
    Threshold(
        check_id=CHECK_CORPACTIONS,
        description="Splits reference table is internally consistent",
        value="0 violations: ratio == split_to/split_from AND no duplicate (ticker,ex_date)",
        rationale=(
            "The splits table is the sole registered-action source for the "
            "split-jump scan; a wrong ratio or a duplicate ex_date corrupts "
            "back-adjustment."
        ),
    ),
)

_THRESHOLD_BY_ID = {t.check_id: t for t in THRESHOLDS}


def _skip(check_id: str, reason: str) -> tuple[CheckResult, pd.DataFrame]:
    return (
        CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=_THRESHOLD_BY_ID[check_id].value,
            measured="not evaluated",
            detail=reason,
        ),
        empty_exceptions(),
    )


def _result(
    check_id: str,
    *,
    status: str,
    measured: str,
    rows: list[dict[str, object]],
    detail: str = "",
) -> tuple[CheckResult, pd.DataFrame]:
    return (
        CheckResult(
            check_id=check_id,
            status=status,
            threshold=_THRESHOLD_BY_ID[check_id].value,
            measured=measured,
            detail=detail,
            n_exceptions=len(rows),
        ),
        exceptions_frame(rows),
    )


def _coerce_date(value: object) -> date | None:
    try:
        ts = pd.Timestamp(value)  # type: ignore[arg-type]
    except (ValueError, TypeError):
        return None
    if pd.isna(ts):
        return None
    return ts.date()


# ---------------------------------------------------------------------------
# check 1 — strikes_day_ticker_pit
# ---------------------------------------------------------------------------
def _sidecar_universe(month_sidecars: dict[str, dict[str, object]]) -> list[str]:
    """Union of published tickers across every month sidecar (the day-roster)."""
    tickers: set[str] = set()
    for sidecar in month_sidecars.values():
        published = (sidecar or {}).get("published", {})
        if isinstance(published, dict):
            tickers.update(str(tk) for tk in published)
    return sorted(tickers)


def _check_strikes_pit(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_iv is None or ctx.month_sidecars is None:
        return _skip(CHECK_STRIKES_PIT, "load_iv and/or month_sidecars seam is None")

    universe = _sidecar_universe(ctx.month_sidecars)
    if not universe:
        return _skip(
            CHECK_STRIKES_PIT,
            "month sidecars carry no published ticker roster — cannot enumerate presence",
        )

    sampled = universe[: ctx.sample_tickers]
    full_universe = len(sampled) == len(universe)

    observed: dict[date, set[str]] = defaultdict(set)
    for ticker in sampled:
        df = ctx.load_iv(ticker, "strikes", start=ctx.start, end=ctx.end)
        if df is None or len(df) == 0 or "trade_date" not in df.columns:
            continue
        for value in pd.to_datetime(df["trade_date"]).dt.date.unique():
            observed[value].add(ticker)

    rows: list[dict[str, object]] = []
    n_backfill = 0
    n_count_mismatch = 0
    for day in sorted(observed):
        month = f"{day.year:04d}-{day.month:02d}"
        sidecar = ctx.month_sidecars.get(month)
        day_key = day.isoformat()
        staged = (sidecar or {}).get("days_staged", {})
        failed = (sidecar or {}).get("days_failed", {})
        if sidecar is None:
            reason = "month sidecar absent"
        elif day_key in failed:
            reason = "day in days_failed"
        elif day_key not in staged:
            reason = "day not in days_staged"
        else:
            reason = ""
        if reason:
            for ticker in sorted(observed[day]):
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_STRIKES_PIT,
                        "dataset": "strikes",
                        "ticker": ticker,
                        "date": day_key,
                        "key": "backfill",
                        "detail": reason,
                    }
                )
                n_backfill += 1
            continue
        if full_universe:
            expected = int(staged[day_key].get("n_tickers", -1))
            got = len(observed[day])
            if expected >= 0 and got != expected:
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_STRIKES_PIT,
                        "dataset": "strikes",
                        "ticker": "",
                        "date": day_key,
                        "key": "count_mismatch",
                        "detail": f"observed {got} tickers vs sidecar n_tickers {expected}",
                    }
                )
                n_count_mismatch += 1

    status = FAIL if rows else PASS
    measured = (
        f"{n_backfill} backfilled (date,ticker) rows, {n_count_mismatch} count "
        f"mismatches over {len(observed)} observed days "
        f"(sampled {len(sampled)}/{len(universe)} tickers, full_universe={full_universe})"
    )
    return _result(CHECK_STRIKES_PIT, status=status, measured=measured, rows=rows)


# ---------------------------------------------------------------------------
# check 2 — universe_manifest_asof
# ---------------------------------------------------------------------------
def _check_manifest_asof(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    manifest = ctx.strikes_manifest
    if manifest is None:
        return _skip(CHECK_MANIFEST_ASOF, "strikes_manifest seam is None")
    required = {"ticker", "yyyy", "mm", "n_rows"}
    missing = required - set(manifest.columns)
    if missing:
        return _skip(CHECK_MANIFEST_ASOF, f"strikes_manifest missing columns: {sorted(missing)}")

    end_key = (ctx.end.year, ctx.end.month)
    rows: list[dict[str, object]] = []
    for record in manifest.itertuples(index=False):
        yyyy = int(record.yyyy)
        mm = int(record.mm)
        n_rows = int(record.n_rows)
        if n_rows > 0 and (yyyy, mm) > end_key:
            rows.append(
                {
                    "dimension": DIMENSION,
                    "check_id": CHECK_MANIFEST_ASOF,
                    "dataset": "strikes_manifest",
                    "ticker": str(record.ticker),
                    "date": f"{yyyy:04d}-{mm:02d}",
                    "key": "future_dated",
                    "detail": f"n_rows={n_rows} for month after ctx.end {ctx.end:%Y-%m}",
                }
            )

    status = FAIL if rows else PASS
    measured = f"{len(rows)} (ticker,month) rows dated after {ctx.end:%Y-%m}"
    return _result(CHECK_MANIFEST_ASOF, status=status, measured=measured, rows=rows)


# ---------------------------------------------------------------------------
# check 3 — raw_adjusted_separation
# ---------------------------------------------------------------------------
def _bracket_closes(ctx: AuditContext, ticker: str, ex_date: date) -> tuple[float, float] | None:
    """Return (pre_close, post_close) around ``ex_date`` from RAW bars, or None."""
    assert ctx.load_bars is not None  # guarded by caller
    lo = ex_date - timedelta(days=_BRACKET_DAYS)
    hi = ex_date + timedelta(days=_BRACKET_DAYS)
    panel = ctx.load_bars([ticker], start=lo, end=hi)
    if panel is None or len(panel) == 0:
        return None
    df = panel.reset_index()
    if "close" not in df.columns or "trade_date" not in df.columns:
        return None
    df = df.assign(
        _d=pd.to_datetime(df["trade_date"]).dt.date,
        _tk=df["ticker"].astype(str).str.upper(),
    )
    df = df[df["_tk"] == ticker.upper()].sort_values("_d")
    pre = df[df["_d"] < ex_date]
    post = df[df["_d"] >= ex_date]
    if pre.empty or post.empty:
        return None
    pre_close = float(pre["close"].iloc[-1])
    post_close = float(post["close"].iloc[0])
    if post_close == 0 or math.isnan(pre_close) or math.isnan(post_close):
        return None
    return pre_close, post_close


def _check_raw_adjusted(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_bars is None or ctx.corpactions is None:
        return _skip(CHECK_RAW_ADJ, "load_bars and/or corpactions seam is None")
    splits = ctx.corpactions.get("splits")
    if splits is None or len(splits) == 0:
        return _skip(CHECK_RAW_ADJ, "corpactions has no splits table to exercise")
    if "ticker" not in splits.columns or "ex_date" not in splits.columns:
        return _skip(CHECK_RAW_ADJ, "splits frame missing ticker/ex_date columns")

    rows: list[dict[str, object]] = []
    evaluated = 0
    unbracketed = 0
    n_viol = 0
    for record in splits.itertuples(index=False):
        ticker = str(record.ticker)
        ex_date = _coerce_date(record.ex_date)
        ratio = float(getattr(record, "ratio", float("nan")))
        if ex_date is None or not (ratio > 0):
            unbracketed += 1
            continue
        closes = _bracket_closes(ctx, ticker, ex_date)
        if closes is None:
            unbracketed += 1
            continue
        pre_close, post_close = closes
        observed_ratio = pre_close / post_close
        rel = abs(observed_ratio - ratio) / ratio
        evaluated += 1
        if rel > RAW_ADJ_BAND:
            n_viol += 1
            rows.append(
                {
                    "dimension": DIMENSION,
                    "check_id": CHECK_RAW_ADJ,
                    "dataset": "massive_bars",
                    "ticker": ticker,
                    "date": ex_date.isoformat(),
                    "key": "flat_across_split",
                    "detail": (
                        f"observed_close_ratio={observed_ratio:.4f} vs split_ratio={ratio:.4f} "
                        f"(rel={rel:.3f} > {RAW_ADJ_BAND})"
                    ),
                }
            )

    if evaluated == 0:
        return _skip(CHECK_RAW_ADJ, "no split ex_date could be bracketed by RAW bars")

    status = FAIL if n_viol else PASS
    measured = (
        f"{n_viol} of {evaluated} evaluated splits out of band (>{RAW_ADJ_BAND}); "
        f"{unbracketed} unbracketed"
    )
    return _result(CHECK_RAW_ADJ, status=status, measured=measured, rows=rows)


# ---------------------------------------------------------------------------
# check 4 — corpactions_spot_check
# ---------------------------------------------------------------------------
def _check_corpactions(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.corpactions is None:
        return _skip(CHECK_CORPACTIONS, "corpactions seam is None")
    splits = ctx.corpactions.get("splits")
    if splits is None:
        return _skip(CHECK_CORPACTIONS, "corpactions has no splits table")
    if "ticker" not in splits.columns or "ex_date" not in splits.columns:
        return _skip(CHECK_CORPACTIONS, "splits frame missing ticker/ex_date columns")

    has_ratio_cols = {"split_from", "split_to", "ratio"} <= set(splits.columns)
    seen: dict[tuple[str, str], int] = defaultdict(int)
    rows: list[dict[str, object]] = []
    for record in splits.itertuples(index=False):
        ticker = str(record.ticker)
        ex_date = _coerce_date(record.ex_date)
        ex_key = ex_date.isoformat() if ex_date is not None else str(record.ex_date)
        seen[(ticker, ex_key)] += 1
        if seen[(ticker, ex_key)] > 1:
            rows.append(
                {
                    "dimension": DIMENSION,
                    "check_id": CHECK_CORPACTIONS,
                    "dataset": "splits",
                    "ticker": ticker,
                    "date": ex_key,
                    "key": "duplicate",
                    "detail": "duplicate (ticker, ex_date) in splits table",
                }
            )
        if has_ratio_cols:
            split_from = float(record.split_from)
            split_to = float(record.split_to)
            ratio = float(record.ratio)
            if split_from == 0 or not math.isclose(
                ratio, split_to / split_from, rel_tol=1e-6, abs_tol=1e-9
            ):
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_CORPACTIONS,
                        "dataset": "splits",
                        "ticker": ticker,
                        "date": ex_key,
                        "key": "ratio_mismatch",
                        "detail": f"ratio={ratio} != split_to/split_from ({split_to}/{split_from})",
                    }
                )

    status = FAIL if rows else PASS
    measured = f"{len(rows)} violations across {len(splits)} split rows"
    return _result(CHECK_CORPACTIONS, status=status, measured=measured, rows=rows)


# ---------------------------------------------------------------------------
# driver entry point
# ---------------------------------------------------------------------------
def run(ctx: AuditContext) -> DimensionResult:
    checks: list[CheckResult] = []
    frames: list[pd.DataFrame] = []
    for check in (
        _check_strikes_pit,
        _check_manifest_asof,
        _check_raw_adjusted,
        _check_corpactions,
    ):
        result, exceptions = check(ctx)
        checks.append(result)
        if len(exceptions):
            frames.append(exceptions)
    exceptions = pd.concat(frames, ignore_index=True) if frames else empty_exceptions()
    return DimensionResult(
        dimension=DIMENSION,
        title=TITLE,
        checks=tuple(checks),
        exceptions=exceptions,
    )
