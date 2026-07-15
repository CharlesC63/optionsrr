"""P1.5 dimension d1 — completeness vs the NYSE calendar (directive P1.5.1).

Six checks over the injectable :class:`~.types.AuditContext` seams (no S3, no
network anywhere in this module): the Massive bars sha256 manifest reconciled to
a pre-declared per-year partition floor, per-ticker interior missing sessions
RAW-RECONCILED against the vendor day files (the SIP publishes no bar on a
zero-trade day, so calendar-missing is only vendor sparsity unless the raw day
file carries the ticker — that is a provable transcode loss, tolerance zero; a
manifest-claimed in-window partition that loads zero bars is a FAIL, never a
skip), the ORATS strikes coverage manifest vs the
transcode month sidecars (12 in-window complete months, stratified with the
endpoints pinned), a metadata-only recon of EVERY complete in-window month
(sidecar staged-day and published-ticker counts vs the manifest), the
truncated-day inventory vs the disclosed residual (set equality AND the
pre-declared count, both directions), and the iv_surface DONE-LINE denominator.
A ``None`` seam yields a SKIPPED check carrying its reason — never a raise,
never a silent pass (types.py contract).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date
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
    stratified_sample,
)

DIMENSION: str = "d1_completeness"
TITLE: str = "Completeness vs the NYSE calendar"

# --- pre-declared constants (declared in code, before any measurement) ------
_YEARS: tuple[int, ...] = tuple(range(2016, 2026))  # 2016..2025 inclusive
_PARTITION_FLOOR: int = 8000  # smallest observed year 2016=8844
#: Cap on raw vendor day files fetched for the bars_session_gaps
#: raw-reconciliation. Bounds the R4 spend of the check; the reconciled/total
#: split is disclosed in ``measured``.
_RAW_RECON_DAY_CAP: int = 200
#: Of the cap, this many recon days are taken multiplicity-first (the days
#: missing from the MOST sampled tickers, ties broken by date) — a lake-wide
#: single-day transcode drop is a screaming multiplicity anomaly and must be
#: deterministically un-missable; the remainder is stratified (endpoints
#: pinned) across the other missing days.
_RAW_RECON_TOP_DAYS: int = 100
_SIDECAR_SAMPLE_MONTHS: int = 12
_METADATA_RECON_INCONSISTENT_MAX: int = 0  # complete in-window months allowed to disagree
#: Pre-declared disclosed truncated-zip casualty count (79 in 2022-2026 + 4
#: deep-window). Pinned in BOTH directions: the injected disclosure must carry
#: exactly this many days AND equal the live failed-day set — changing the
#: disclosure file without updating this constant in the same PR must FAIL.
DISCLOSED_TRUNCATED_COUNT: int = 83

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id="bars_manifest_reconciliation",
        description="every year 2016..2025 has >0 by-ticker partitions and per-year count >= floor",
        value=str(_PARTITION_FLOOR),
        rationale="smallest observed year 2016=8844, so an 8000 floor is conservative and non-derived",
    ),
    Threshold(
        check_id="bars_session_gaps",
        description=(
            "raw-present-but-derived-missing (ticker,session) rows AND absent raw "
            "day files over the raw-reconciled sample of interior missing sessions ="
        ),
        value="0 provable losses and 0 absent day files",
        rationale=(
            "the SIP publishes NO daily bar on a zero-trade day, so the XNYS calendar is only "
            "a PROXY for vendor presence (run-1 proof 2026-07-15: AACIU absent from the raw "
            "day files on its 'missing' sessions and value-identical on traded ones; AAAP is a "
            "recycled symbol with a 3,056-day vendor-absent epoch gap). A missing interior "
            "session is therefore a defect IFF the raw mirror day file carries the ticker while "
            "the derived by-ticker table does not — provable transcode loss, tolerance ZERO "
            "(stricter on real loss than the retired 0.5%-rate calendar proxy, blind to "
            "vendor no-trade sparsity, which is inventoried in measured instead). The mirror "
            "is chartered gap-free in-window, so an ABSENT raw day file on a reconciled "
            "session is itself a mirror-level completeness defect — an addressable FAIL row "
            "(raw_day_file_absent), never an excuse (upstream loss must not launder the "
            f"derived loss it caused). The reconciliation fetches at most {_RAW_RECON_DAY_CAP} "
            f"raw day files through the R4-budgeted client: the {_RAW_RECON_TOP_DAYS} highest-"
            "multiplicity missing days first (a lake-wide one-day drop cannot hide from a "
            "stratified pick), the rest stratified with endpoints pinned; a sampled ticker "
            "whose manifest claims in-window partitions but whose bars load returns zero rows "
            "is a FAIL (manifest_claims_bars_but_none_readable), never a skip"
        ),
    ),
    Threshold(
        check_id="strikes_manifest_vs_sidecars",
        description=(
            "each sampled in-window complete month: manifest tickers (n_rows>0) "
            "== sidecar published (rows>0)"
        ),
        value="exact set equality",
        rationale=(
            "the manifest is re-merged across resumes and may be a superset; equality (not "
            "containment) catches a partition published with no manifest row and vice versa; "
            "the 12-month sample is restricted to [start,end] and stratified evenly across it, "
            "always including the earliest and latest in-window complete month"
        ),
    ),
    Threshold(
        check_id="strikes_month_metadata_recon",
        description=(
            "complete in-window months with manifest/sidecar metadata inconsistency "
            "(any manifest n_days > sidecar staged-day count, or published-ticker count "
            "(rows>0) != manifest ticker count (n_rows>0)) <="
        ),
        value=str(_METADATA_RECON_INCONSISTENT_MAX),
        rationale=(
            "metadata-only reconciliation of EVERY complete month in [start,end] (no partition "
            "reads) closes the coverage hole beyond the 12-month deep sample: a manifest row "
            "can never claim more days than its mirror staged, and the published/manifest "
            "ticker counts must agree at COUNT level"
        ),
    ),
    Threshold(
        check_id="truncated_days_inventory",
        description=(
            "live failed-day set == disclosed set AND "
            "len(disclosed) == DISCLOSED_TRUNCATED_COUNT"
        ),
        value=f"{DISCLOSED_TRUNCATED_COUNT} days",
        rationale=(
            "83 disclosed truncated-zip casualties (79 in 2022-2026 + 4 deep-window), pinned in "
            "BOTH directions: set equality catches live drift, and the pre-declared count "
            "constant catches a disclosure-file edit that skips updating the code in the same PR"
        ),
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


def _in_window_months(months: Iterable[str], start: date, end: date) -> list[str]:
    """Sorted ``YYYY-MM`` keys whose month overlaps [start, end]."""
    lo, hi = (start.year, start.month), (end.year, end.month)
    out: list[str] = []
    for month in months:
        try:
            y, mm = (int(x) for x in month.split("-"))
        except ValueError:
            continue
        if lo <= (y, mm) <= hi:
            out.append(month)
    return sorted(out)


#: Shared with d3/d6 — the audit's only sanctioned sampler (types.py).
_stratified_sample = stratified_sample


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
    if ctx.raw_day_tickers is None:
        return _skipped(
            check_id,
            "ctx.raw_day_tickers is None — cannot separate provable lake loss from "
            "vendor no-trade sparsity without the raw day-file seam",
        )
    years_by_ticker: dict[str, set[int]] = {}
    for tk, year in _parse_bars_partitions(ctx.bars_sha256_lines):
        years_by_ticker.setdefault(tk, set()).add(year)
    pool = sorted(years_by_ticker)
    if not pool:
        return _skipped(check_id, "bars manifest carries no by-ticker partitions to sample")

    sample = _stratified_sample(pool, ctx.sample_tickers)
    sessions = [pd.Timestamp(s).normalize() for s in ctx.trading_sessions(ctx.start, ctx.end)]
    rows: list[dict[str, str]] = []
    worst = 0.0
    n_missing_total = 0
    n_unreadable = 0
    missing_by_day: dict[pd.Timestamp, list[str]] = {}
    for tk in sample:
        bar_dates = _ticker_bar_dates(ctx.load_bars([tk], start=ctx.start, end=ctx.end), tk)
        if not bar_dates:
            # The sha256 manifest is a positive claim: partitions overlapping the
            # audit window whose load yields zero rows are a FAIL, not a skip.
            claimed = sorted(y for y in years_by_ticker[tk] if ctx.start.year <= y <= ctx.end.year)
            if claimed:
                n_unreadable += 1
                rows.append(
                    _exc_row(
                        check_id,
                        dataset="massive-stocks",
                        ticker=tk,
                        key=", ".join(
                            f"massive-stocks/by-ticker/{tk}/{y}.parquet" for y in claimed
                        ),
                        detail=(
                            "manifest_claims_bars_but_none_readable: manifest carries "
                            f"{len(claimed)} in-window partition(s) but the bars load "
                            "returned 0 rows"
                        ),
                    )
                )
            continue  # no in-window manifest claim -> legitimately bar-less in the window
        first, last = min(bar_dates), max(bar_dates)
        interior = [s for s in sessions if first <= s <= last]
        if not interior:
            continue
        missing = [s for s in interior if s not in bar_dates]
        n_missing_total += len(missing)
        worst = max(worst, len(missing) / len(interior))
        for s in missing:
            missing_by_day.setdefault(s, []).append(tk)

    # Raw reconciliation: vendor no-trade sparsity is NOT a lake defect; a
    # session where the raw mirror day file carries the ticker but the derived
    # table does not is a PROVABLE transcode loss, and an ABSENT day file on a
    # reconciled in-window session is a mirror-level completeness defect
    # (tolerance zero for both — upstream loss must not launder derived loss).
    # Bounded by _RAW_RECON_DAY_CAP: highest-multiplicity days first, the rest
    # stratified with endpoints pinned; one memoized fetch per day.
    by_multiplicity = sorted(missing_by_day, key=lambda d: (-len(missing_by_day[d]), d))
    top_days = by_multiplicity[:_RAW_RECON_TOP_DAYS]
    remainder = sorted(set(missing_by_day) - set(top_days))
    recon_days = sorted(
        set(top_days) | set(_stratified_sample(remainder, _RAW_RECON_DAY_CAP - len(top_days)))
    )
    n_losses = 0
    n_absent_files = 0
    n_recon_pairs = 0
    for day in recon_days:
        raw_names = ctx.raw_day_tickers(day.date())
        if raw_names is None:
            n_absent_files += 1
            rows.append(
                _exc_row(
                    check_id,
                    dataset="massive-stocks",
                    date=day.date().isoformat(),
                    key="raw_day_file_absent",
                    detail=(
                        "raw mirror day file absent/unreadable on an in-window XNYS "
                        "session (mirror chartered gap-free) — mirror-level loss is a "
                        "defect, never an excuse for the derived gap it caused"
                    ),
                )
            )
            continue
        for tk in missing_by_day[day]:
            n_recon_pairs += 1
            if tk in raw_names:
                n_losses += 1
                rows.append(
                    _exc_row(
                        check_id,
                        dataset="massive-stocks",
                        ticker=tk,
                        date=day.date().isoformat(),
                        key="raw_present_derived_missing",
                        detail=(
                            "PROVABLE LOSS: raw vendor day file carries this ticker but "
                            "the derived by-ticker table has no bar for the session"
                        ),
                    )
                )
    exc = exceptions_frame(rows)
    measured = (
        f"{len(sample)} ticker(s) sampled (stratified); {n_missing_total} interior "
        f"calendar-missing session(s) inventoried (worst per-ticker rate {worst:.4f}); "
        f"{n_recon_pairs} (ticker,session) pair(s) raw-reconciled over "
        f"{len(recon_days)} of {len(missing_by_day)} missing day(s) "
        f"({len(top_days)} multiplicity-first); {n_absent_files} absent day file(s); "
        f"{n_losses} provable loss(es); {n_unreadable} unreadable manifest claim(s)"
    )
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail=(
                f"{n_losses} provable raw-present-but-derived-missing loss(es); "
                f"{n_absent_files} absent raw day file(s); "
                f"{n_unreadable} manifest-claimed ticker(s) loaded zero bars"
            )
            if rows
            else "",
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
    in_window = _in_window_months(complete, ctx.start, ctx.end)
    sampled = _stratified_sample(in_window, _SIDECAR_SAMPLE_MONTHS)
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
    measured = (
        f"{len(sampled)} of {len(in_window)} in-window complete month(s) sampled "
        f"(stratified, endpoints pinned); {len(rows)} (month,ticker) mismatch(es)"
    )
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


def _check_strikes_month_metadata_recon(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    """Metadata-only recon of EVERY complete in-window month (no partition reads).

    Two per-month invariants against the strikes manifest: every manifest row's
    ``n_days`` <= the sidecar's staged-day count, and the sidecar's published
    tickers with rows>0 must equal the manifest's tickers with n_rows>0 at
    COUNT level. Closes the coverage hole beyond the 12-month deep sample.
    """
    check_id = "strikes_month_metadata_recon"
    if ctx.strikes_manifest is None:
        return _skipped(check_id, "ctx.strikes_manifest is None — strikes coverage manifest absent")
    if ctx.month_sidecars is None:
        return _skipped(check_id, "ctx.month_sidecars is None — transcode sidecars absent")

    man = ctx.strikes_manifest
    complete = sorted(m for m, sc in ctx.month_sidecars.items() if sc.get("complete"))
    months = _in_window_months(complete, ctx.start, ctx.end)
    rows: list[dict[str, str]] = []
    n_inconsistent = 0
    for month in months:
        year, mm = (int(x) for x in month.split("-"))
        key = f"yyyy={year}/mm={mm:02d}"
        sc = ctx.month_sidecars[month]
        staged = len(sc.get("days_staged", {}) or {})
        published = sc.get("published", {}) or {}
        n_published = sum(1 for n in published.values() if _as_int(n) > 0)
        sel = man[(man["yyyy"] == year) & (man["mm"] == mm)]
        month_rows: list[dict[str, str]] = []
        for tk, nd in zip(sel["ticker"], sel["n_days"], strict=False):
            if _as_int(nd) > staged:
                month_rows.append(
                    _exc_row(
                        check_id,
                        dataset="orats-strikes",
                        ticker=str(tk),
                        date=month,
                        key=key,
                        detail=(
                            f"manifest n_days {_as_int(nd)} > sidecar staged-day count {staged}"
                        ),
                    )
                )
        n_manifest = int((sel["n_rows"] > 0).sum())
        if n_manifest != n_published:
            month_rows.append(
                _exc_row(
                    check_id,
                    dataset="orats-strikes",
                    date=month,
                    key=key,
                    detail=(
                        f"sidecar published-ticker count {n_published} (rows>0) != "
                        f"manifest ticker count {n_manifest} (n_rows>0)"
                    ),
                )
            )
        if month_rows:
            n_inconsistent += 1
            rows.extend(month_rows)
    exc = exceptions_frame(rows)
    measured = (
        f"{len(months)} complete in-window month(s) reconciled; {n_inconsistent} inconsistent"
    )
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if n_inconsistent > _METADATA_RECON_INCONSISTENT_MAX else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail=f"{n_inconsistent} month(s) with manifest/sidecar metadata inconsistency"
            if rows
            else "",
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
    if len(ctx.known_truncated_days) != DISCLOSED_TRUNCATED_COUNT:
        rows.append(
            _exc_row(
                check_id,
                dataset="orats-strikes",
                detail=(
                    f"disclosed inventory carries {len(ctx.known_truncated_days)} day(s) != "
                    f"pre-declared DISCLOSED_TRUNCATED_COUNT {DISCLOSED_TRUNCATED_COUNT} — "
                    "a disclosure edit must update the constant in the same PR"
                ),
            )
        )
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
    measured = (
        f"{len(live_days)} live failed day(s) vs {len(disclosed)} disclosed "
        f"(pre-declared {DISCLOSED_TRUNCATED_COUNT})"
    )
    if rows:
        detail = "the live failed-day set drifted from the disclosed set / pre-declared count"
    else:
        # PASS carries the blast radius: per-year histogram of the disclosed
        # days + the affected sidecar months, so a green check is auditable.
        hist = Counter(day[:4] for day in disclosed)
        months_affected = sorted({month for month, _ in live.values()})
        detail = (
            "blast radius: per-year "
            + ", ".join(f"{y}={n}" for y, n in sorted(hist.items()))
            + "; affected months: "
            + (", ".join(months_affected) if months_affected else "none")
        )
    return (
        CheckResult(
            check_id=check_id,
            status=FAIL if rows else PASS,
            threshold=_criterion(check_id),
            measured=measured,
            detail=detail,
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
    """Run all six d1 completeness checks against the context seams."""
    checks: list[CheckResult] = []
    frames: list[pd.DataFrame] = []
    for fn in (
        _check_bars_manifest,
        _check_session_gaps,
        _check_strikes_vs_sidecars,
        _check_strikes_month_metadata_recon,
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
