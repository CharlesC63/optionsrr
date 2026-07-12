"""P1.5 dimension d1 — completeness vs the NYSE calendar (directive P1.5.1).

Five checks over the injectable :class:`~.types.AuditContext` seams (no S3, no
network anywhere in this module): the Massive bars sha256 manifest reconciled to
a pre-declared per-year partition floor, per-ticker interior session gaps
against the XNYS calendar, the ORATS strikes coverage manifest vs the transcode
month sidecars, the truncated-day inventory vs the disclosed residual, and the
iv_surface DONE-LINE denominator. A ``None`` seam yields a SKIPPED check carrying
its reason — never a raise, never a silent pass (types.py contract).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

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

DIMENSION: str = "d1_completeness"
TITLE: str = "Completeness vs the NYSE calendar"

# --- pre-declared constants (declared in code, before any measurement) ------
_YEARS: tuple[int, ...] = tuple(range(2016, 2026))  # 2016..2025 inclusive
_PARTITION_FLOOR: int = 8000  # smallest observed year 2016=8844
_INTERIOR_GAP_RATE_MAX: float = 0.005  # 0.5% interior missing-session rate / ticker
_SIDECAR_SAMPLE_MONTHS: int = 12
_KNOWN_TRUNCATED_COUNT: int = 83  # 79 in 2022-2026 + 4 deep-window

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id="bars_manifest_reconciliation",
        description="every year 2016..2025 has >0 by-ticker partitions and per-year count >= floor",
        value=str(_PARTITION_FLOOR),
        rationale="smallest observed year 2016=8844, so an 8000 floor is conservative and non-derived",
    ),
    Threshold(
        check_id="bars_session_gaps",
        description="interior missing-session rate per sampled ticker <=",
        value=f"{_INTERIOR_GAP_RATE_MAX:.4f}",
        rationale=(
            "listings are sparse BY DESIGN; only gaps INTERIOR to a ticker's own [first,last] "
            "count, and 0.5% tolerates isolated vendor day-drops without masking a real hole"
        ),
    ),
    Threshold(
        check_id="strikes_manifest_vs_sidecars",
        description="each complete month: manifest tickers (n_rows>0) == sidecar published (rows>0)",
        value="exact set equality",
        rationale=(
            "the manifest is re-merged across resumes and may be a superset; equality (not "
            "containment) catches a partition published with no manifest row and vice versa"
        ),
    ),
    Threshold(
        check_id="truncated_days_inventory",
        description="live failed-day set == disclosed set",
        value=f"{_KNOWN_TRUNCATED_COUNT} days",
        rationale="83 disclosed truncated-zip casualties (79 in 2022-2026 + 4 deep-window); drift is a gap",
    ),
    Threshold(
        check_id="iv_surface_denominator",
        description="iv_surface coverage of strikes (n_rows>0) months within the derivation window ==",
        value="1.0",
        rationale="the DONE-LINE denominator: every derived-window strikes month must carry an iv_surface row",
    ),
)

_BY_ID: dict[str, Threshold] = {t.check_id: t for t in THRESHOLDS}

#: The verifiable column of the bars manifest is the LAKE-RELATIVE KEY
#: ``massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`` (ingest.py:471-491) —
#: basenames collide across tickers, so match the full ticker+year key.
_BY_TICKER_RE = re.compile(r"massive-stocks/by-ticker/(?P<ticker>[^/]+)/(?P<year>\d{4})\.parquet$")


def _criterion(check_id: str) -> str:
    """The pre-declared acceptance criterion, verbatim from the THRESHOLDS constant."""
    t = _BY_ID[check_id]
    return f"{t.description} = {t.value}"


def _exc_row(
    check_id: str,
    *,
    dataset: str = "",
    ticker: str = "",
    date: str = "",
    key: str = "",
    detail: str = "",
) -> dict[str, str]:
    return {
        "dimension": DIMENSION,
        "check_id": check_id,
        "dataset": dataset,
        "ticker": ticker,
        "date": date,
        "key": key,
        "detail": detail,
    }


def _skipped(check_id: str, reason: str) -> tuple[CheckResult, pd.DataFrame]:
    return (
        CheckResult(
            check_id=check_id,
            status=SKIPPED,
            threshold=_criterion(check_id),
            measured="seam unavailable",
            detail=reason,
        ),
        empty_exceptions(),
    )


def _as_int(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _parse_bars_partitions(lines: Sequence[str]) -> list[tuple[str, int]]:
    """(ticker, year) for every by-ticker/{TICKER}/{YYYY}.parquet manifest line.

    Lines are ``"<sha256>␣␣<lake-relative-key>"`` (two-space delimiter); anything
    that is not a by-ticker year partition (e.g. an index or the manifest object
    itself) is ignored.
    """
    out: list[tuple[str, int]] = []
    for line in lines:
        bits = line.split("  ", 1)
        if len(bits) != 2:
            continue
        m = _BY_TICKER_RE.search(bits[1].strip())
        if m:
            out.append((m.group("ticker"), int(m.group("year"))))
    return out


def _ticker_bar_dates(panel: Any, ticker: str) -> set[pd.Timestamp]:
    """Normalized bar dates for ``ticker`` from a load_bars panel (several shapes)."""
    if panel is None or len(panel) == 0:
        return set()
    idx = panel.index
    if isinstance(idx, pd.MultiIndex) and idx.names and "ticker" in idx.names:
        try:
            sub = panel.xs(ticker, level="ticker")
        except KeyError:
            return set()
        dates = pd.DatetimeIndex(sub.index)
    elif "ticker" in getattr(panel, "columns", []) and "trade_date" in panel.columns:
        sub = panel[panel["ticker"].astype(str) == ticker]
        dates = pd.DatetimeIndex(pd.to_datetime(sub["trade_date"]))
    else:
        dates = pd.DatetimeIndex(pd.to_datetime(panel.index))
    return {pd.Timestamp(d).normalize() for d in dates}


def _check_bars_manifest(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    check_id = "bars_manifest_reconciliation"
    if ctx.bars_sha256_lines is None:
        return _skipped(
            check_id, "ctx.bars_sha256_lines is None — bars sha256 manifest seam absent"
        )
    per_year = Counter(y for _, y in _parse_bars_partitions(ctx.bars_sha256_lines))
    rows: list[dict[str, str]] = []
    for year in _YEARS:
        count = per_year.get(year, 0)
        if count < _PARTITION_FLOOR:
            rows.append(
                _exc_row(
                    check_id,
                    dataset="massive-stocks",
                    date=str(year),
                    key=f"massive-stocks/by-ticker/*/{year}.parquet",
                    detail=f"year {year}: {count} by-ticker partitions < floor {_PARTITION_FLOOR}",
                )
            )
    exc = exceptions_frame(rows)
    measured = ", ".join(f"{y}={per_year.get(y, 0)}" for y in _YEARS)
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail=f"{len(rows)} year(s) below the partition floor" if rows else "",
            n_exceptions=len(exc),
        ),
        exc,
    )


def _check_session_gaps(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    check_id = "bars_session_gaps"
    if ctx.load_bars is None:
        return _skipped(check_id, "ctx.load_bars is None — cannot read per-ticker bar dates")
    if ctx.bars_sha256_lines is None:
        return _skipped(
            check_id, "ctx.bars_sha256_lines is None — no manifest to draw the ticker sample from"
        )
    pool = sorted({tk for tk, _ in _parse_bars_partitions(ctx.bars_sha256_lines)})
    if not pool:
        return _skipped(check_id, "bars manifest carries no by-ticker partitions to sample")

    sample = pool[: ctx.sample_tickers]
    sessions = [pd.Timestamp(s).normalize() for s in ctx.trading_sessions(ctx.start, ctx.end)]
    rows: list[dict[str, str]] = []
    worst = 0.0
    n_flagged = 0
    for tk in sample:
        bar_dates = _ticker_bar_dates(ctx.load_bars([tk], start=ctx.start, end=ctx.end), tk)
        if not bar_dates:
            continue  # ticker with no bars in the window carries no interior [first,last]
        first, last = min(bar_dates), max(bar_dates)
        interior = [s for s in sessions if first <= s <= last]
        if not interior:
            continue
        missing = [s for s in interior if s not in bar_dates]
        rate = len(missing) / len(interior)
        worst = max(worst, rate)
        if rate > _INTERIOR_GAP_RATE_MAX:
            n_flagged += 1
            for s in missing:
                rows.append(
                    _exc_row(
                        check_id,
                        dataset="massive-stocks",
                        ticker=tk,
                        date=s.date().isoformat(),
                        detail=f"interior session missing ({len(missing)}/{len(interior)}={rate:.4f})",
                    )
                )
    exc = exceptions_frame(rows)
    measured = (
        f"{len(sample)} ticker(s) sampled; worst interior gap rate {worst:.4f}; "
        f"{n_flagged} over threshold"
    )
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail=f"{n_flagged} ticker(s) exceed the interior gap rate" if rows else "",
            n_exceptions=len(exc),
        ),
        exc,
    )


def _check_strikes_vs_sidecars(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    check_id = "strikes_manifest_vs_sidecars"
    if ctx.strikes_manifest is None:
        return _skipped(check_id, "ctx.strikes_manifest is None — strikes coverage manifest absent")
    if ctx.month_sidecars is None:
        return _skipped(check_id, "ctx.month_sidecars is None — transcode sidecars absent")

    man = ctx.strikes_manifest
    complete = sorted(m for m, sc in ctx.month_sidecars.items() if sc.get("complete"))
    sampled = complete[:_SIDECAR_SAMPLE_MONTHS]
    rows: list[dict[str, str]] = []
    for month in sampled:
        year, mm = (int(x) for x in month.split("-"))
        sel = man[(man["yyyy"] == year) & (man["mm"] == mm) & (man["n_rows"] > 0)]
        man_tickers = {str(t) for t in sel["ticker"]}
        published = ctx.month_sidecars[month].get("published", {}) or {}
        sc_tickers = {str(t) for t, n in published.items() if _as_int(n) > 0}
        key = f"yyyy={year}/mm={mm:02d}"
        for tk in sorted(man_tickers - sc_tickers):
            rows.append(
                _exc_row(
                    check_id,
                    dataset="orats-strikes",
                    ticker=tk,
                    date=month,
                    key=key,
                    detail="in strikes manifest (n_rows>0) but not in the sidecar published set",
                )
            )
        for tk in sorted(sc_tickers - man_tickers):
            rows.append(
                _exc_row(
                    check_id,
                    dataset="orats-strikes",
                    ticker=tk,
                    date=month,
                    key=key,
                    detail="published in the sidecar (rows>0) but absent from the strikes manifest",
                )
            )
    exc = exceptions_frame(rows)
    measured = f"{len(sampled)} complete month(s) sampled; {len(rows)} (month,ticker) mismatch(es)"
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail="manifest/sidecar published sets diverge" if rows else "",
            n_exceptions=len(exc),
        ),
        exc,
    )


def _check_truncated_days(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    check_id = "truncated_days_inventory"
    if ctx.month_sidecars is None:
        return _skipped(
            check_id, "ctx.month_sidecars is None — cannot assemble the live failed-day set"
        )

    live: dict[str, tuple[str, str]] = {}  # day -> (month, reason)
    for month, sc in ctx.month_sidecars.items():
        for day, reason in (sc.get("days_failed", {}) or {}).items():
            live[str(day)] = (month, str(reason))
    disclosed = {str(d) for d in ctx.known_truncated_days}
    live_days = set(live)
    rows: list[dict[str, str]] = []
    for day in sorted(live_days - disclosed):
        month, reason = live[day]
        rows.append(
            _exc_row(
                check_id,
                dataset="orats-strikes",
                date=day,
                key=month,
                detail=f"NEW failed day not in the disclosed set: {reason}",
            )
        )
    for day in sorted(disclosed - live_days):
        rows.append(
            _exc_row(
                check_id,
                dataset="orats-strikes",
                date=day,
                detail="disclosed truncated day no longer present in any sidecar days_failed (healed/removed)",
            )
        )
    exc = exceptions_frame(rows)
    measured = f"{len(live_days)} live failed day(s) vs {len(disclosed)} disclosed"
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail="the live failed-day set drifted from the disclosed set" if rows else "",
            n_exceptions=len(exc),
        ),
        exc,
    )


def _check_iv_surface_denominator(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    check_id = "iv_surface_denominator"
    if ctx.iv_surface_manifest is None:
        return _skipped(
            check_id,
            "ctx.iv_surface_manifest is None — iv_surface derivation in flight (not a FAIL)",
        )
    if ctx.strikes_manifest is None:
        return _skipped(
            check_id, "ctx.strikes_manifest is None — no DONE-LINE denominator to score"
        )

    ivm = ctx.iv_surface_manifest
    iv_triples = {
        (str(t), int(y), int(m))
        for t, y, m in zip(ivm["ticker"], ivm["yyyy"], ivm["mm"], strict=False)
    }
    iv_months = {(y, m) for _, y, m in iv_triples}
    derivation_end = max(y * 12 + (m - 1) for (y, m) in iv_months) if iv_months else None

    man = ctx.strikes_manifest
    covered = man[man["n_rows"] > 0]
    denom: list[tuple[str, int, int]] = []
    if derivation_end is not None:
        for t, y, m in zip(covered["ticker"], covered["yyyy"], covered["mm"], strict=False):
            yy, mm = int(y), int(m)
            if yy * 12 + (mm - 1) <= derivation_end:
                denom.append((str(t), yy, mm))

    rows: list[dict[str, str]] = []
    for tk, yy, mm in denom:
        if (tk, yy, mm) not in iv_triples:
            rows.append(
                _exc_row(
                    check_id,
                    dataset="iv_surface",
                    ticker=tk,
                    date=f"{yy:04d}-{mm:02d}",
                    key=f"yyyy={yy}/mm={mm:02d}",
                    detail="strikes month within the derivation window has no iv_surface manifest row",
                )
            )
    exc = exceptions_frame(rows)
    ratio = (len(denom) - len(rows)) / len(denom) if denom else 1.0
    measured = f"coverage {ratio:.4f} over {len(denom)} in-window strikes month(s)"
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail=f"{len(rows)} in-window strikes month(s) missing an iv_surface row"
            if rows
            else "",
            n_exceptions=len(exc),
        ),
        exc,
    )


def run(ctx: AuditContext) -> DimensionResult:
    """Run all five d1 completeness checks against the context seams."""
    checks: list[CheckResult] = []
    frames: list[pd.DataFrame] = []
    for fn in (
        _check_bars_manifest,
        _check_session_gaps,
        _check_strikes_vs_sidecars,
        _check_truncated_days,
        _check_iv_surface_denominator,
    ):
        result, exc = fn(ctx)
        checks.append(result)
        if len(exc):
            frames.append(exc)
    exceptions = pd.concat(frames, ignore_index=True) if frames else empty_exceptions()
    return DimensionResult(
        dimension=DIMENSION, title=TITLE, checks=tuple(checks), exceptions=exceptions
    )
