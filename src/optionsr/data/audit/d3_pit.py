"""d3_pit — point-in-time honesty (P1.5.3).

Four checks that a downstream backtest can never look ahead of what the lake
actually knew at as-of time:

1. ``strikes_day_ticker_pit`` — strikes rows must honor the vendor sidecar day.
   A ticker with rows on a trade_date whose sidecar day was never staged
   (absent) or failed at source is post-hoc backfill, not point-in-time data.
   Conversely, a sampled ticker whose strikes manifest claims in-window rows
   but whose load returns none is a FAIL (deleting a ticker's partitions must
   be visible), and a wired ``load_iv`` seam that observes nothing at all is a
   broken read path — FAIL, never a vacuous PASS over 0 observed days.
2. ``universe_manifest_asof`` — the transcoder coverage manifest must carry no
   (ticker, month) partition dated after ``ctx.end`` (future-dated = look-ahead).
3. ``raw_adjusted_separation`` — RAW Massive bars must JUMP across a registered
   split; a flat series means split-ADJUSTED data leaked into the RAW surface
   (the XOP de-registration bug — see docs/architecture/data_dictionary.md).
   Same-day split rows are compounded to a net ratio first; the jump is
   measured pre-close -> ex-day OPEN (post-close fallback) inside a
   log-symmetric band; out-of-band groups are scanned ±21d for a misdated
   ex_date (WARN, not FAIL — run-2/run-3 forensics located the real jumps at
   +14/+16/+18 calendar days). A group still printing the leak FINGERPRINT
   (observed ≈ 1 with no matching jump anywhere in the scan) is verified
   against the raw vendor day files via ``ctx.raw_day_closes``: lake close ==
   raw close (rel tol 1e-9) on BOTH bracket days proves the lake byte-mirrors
   the vendor — an adjustment leak is impossible by construction, so the group
   is reclassified ``vendor_row_anomaly`` (disclosed, not failed); any
   mismatch, absent day file, or absent seam keeps the FAIL. Groups whose net
   ratio sits inside the undetectable band are EXCLUDED from the scan (never
   counted as confirming evidence); if every group is excluded the check is
   SKIPPED, not PASS. (Re-declared per P15_RUN2_TRIAGE.md item 2 + run 3.)
4. ``corpactions_spot_check`` — the splits reference table must be internally
   consistent (ratio == split_to/split_from, unique vendor ``id``, no
   exact-duplicate (ticker, ex_date, split_from, split_to) row). Same-day
   multi-action groups are LEGAL vendor data (run-2 proof), never violations.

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
    stratified_sample,
)

DIMENSION: str = "d3_pit"
TITLE: str = "Point-in-time honesty"

CHECK_STRIKES_PIT = "strikes_day_ticker_pit"
CHECK_MANIFEST_ASOF = "universe_manifest_asof"
CHECK_RAW_ADJ = "raw_adjusted_separation"
CHECK_CORPACTIONS = "corpactions_spot_check"

#: Log-symmetric tolerance band on the observed split jump vs the netted
#: registered ratio: a group is in-band iff
#: ``|log(observed / net_ratio)| <= log(1 + RAW_ADJ_BAND)``. RE-DECLARED
#: 0.15 -> 0.5 after run 2 (2026-07-15, P15_RUN2_TRIAGE.md item 2): the 0.15
#: relative close->close band produced a 91% false-positive class on microcap
#: reverse splits whose ex-day intraday drift folds into the ratio — DRYS
#: 2017-06-22 printed observed 0.3004 vs registered 0.2000 (rel 0.502), DRYS
#: 2017-01-23 0.1870 vs 0.1250 (rel 0.496), OPGN 2023-01-05 0.0618 vs 0.0500
#: (rel 0.236) — all REAL splits that pass measured close->open. The widened
#: band cannot mask a true adjusted-data leak: a leaked (flat) series prints
#: observed ≈ 1, far outside the band for every detectable net ratio.
RAW_ADJ_BAND = 0.5

#: Calendar days either side of an ex_date over which raw bars are loaded to
#: bracket the split (daily bars → a week-plus captures the pre/post closes).
_BRACKET_DAYS = 10

#: Calendar days either side of the registered ex_date scanned for an in-band
#: close->open jump when the ex-date jump is out of band. RE-DECLARED 10 -> 21
#: after run 3 (2026-07-16): the vendor-misdated class sits BEYOND the old
#: ±10d scan — run-2 forensics + the run-3 d3 investigation machine-located
#: the real jumps at +18d (BMI: jump 1.997 on 2016-09-16 vs table ex
#: 2016-08-29; CGNX +18d), +16d (HEI), +14d (BRBS) — so real vendor-misdated
#: splits printed as false leak fingerprints. An offset hit is a WARN
#: (``ex_date_offset``), never a FAIL — the split is real, the date is wrong.
_OFFSET_SCAN_DAYS = 21

#: Relative tolerance for the lake-close vs raw-vendor-day-file-close
#: byte-mirror comparison on a leak-fingerprint group's bracket days: equality
#: at 1e-9 means the lake reproduces the vendor tape exactly, so an adjustment
#: leak is impossible by construction (the registered split row is the
#: anomaly, not the bars).
_RAW_CLOSE_RTOL = 1e-9

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id=CHECK_STRIKES_PIT,
        description="Strikes rows honor the vendor sidecar day",
        value=(
            "0 (date,ticker) rows on an absent/failed sidecar day; observed "
            "ticker count == sidecar n_tickers on full-universe loads; 0 sampled "
            "tickers whose strikes manifest claims in-window rows but whose read "
            "returns none; >=1 observed day when load_iv is wired"
        ),
        rationale=(
            "Point-in-time honesty: a vendor day that was never staged (absent) "
            "or failed at source cannot legitimately yield strikes rows — such "
            "rows are post-hoc backfill. Symmetrically, a manifest that claims "
            "rows the read cannot produce means partitions were deleted, and a "
            "wired seam observing nothing is a broken read path, not evidence."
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
        description="RAW bars jump across a registered split (leak fingerprint only)",
        value=(
            "0 leak-fingerprint groups: same-day split rows compounded to "
            "net_ratio = prod(ratio); jump measured pre_close -> ex-day OPEN "
            "(post_close fallback); in-band iff |log(observed/net_ratio)| <= "
            "log(1.5); out-of-band groups scanned ±21d for an in-band "
            "close->open jump (hit = WARN 'ex_date_offset', not FAIL); a "
            "group with observed within the log-band of 1.0 AND no scan hit "
            "is verified against the raw vendor day files: lake close == raw "
            "close (rel tol 1e-9) on BOTH bracket days => reclassified "
            "'vendor_row_anomaly' (disclosed, not failed — the lake "
            "byte-mirrors the vendor, so an adjustment leak is impossible by "
            "construction); any close mismatch, absent day file, or absent "
            "raw_day_closes seam => FAIL; other out-of-band groups are "
            "counted in measured, not failed; groups with |log(net_ratio)| "
            "<= log(1.5) are excluded as undetectable (SKIPPED if all are "
            "excluded)"
        ),
        rationale=(
            "RAW Massive bars must show splits; a FLAT series across a real "
            "split means split-ADJUSTED data leaked into the RAW surface (the "
            "XOP de-registration bug). RE-DECLARED after run 2 (2026-07-15, "
            "P15_RUN2_TRIAGE.md item 2): the 0.15 relative close->close band "
            "flagged 879 groups with 0 confirmed leaks — 91% were microcap "
            "reverse splits folding ex-day intraday drift into the ratio "
            "(DRYS 2017-06-22 observed 0.3004 vs 0.2000 rel 0.502; OPGN "
            "2023-01-05 0.0618 vs 0.0500 rel 0.236 — both pass close->open), "
            "14 were un-netted same-day compound actions (PMD 5000:1 + 1:5000 "
            "= net 1:1, raw CORRECT), 7 were vendor-misdated ex_dates (BMI "
            "+18d). AAPL 4:1 and TSLA 3:1 pass. RE-DECLARED again after run 3 "
            "(2026-07-16): the ±10d scan was too narrow for the proven "
            "misdated class — the run-3 d3 investigation machine-located the "
            "real jumps at +18d (BMI jump 1.997 on 2016-09-16 vs table ex "
            "2016-08-29; CGNX +18d), +16d (HEI), +14d (BRBS) — so the scan "
            "widens to ±21d; and the remaining fingerprint groups were "
            "price-neutral compound events (GSK 0.8 consolidation "
            "simultaneous with the Haleon demerger; LQ reverse + CorePoint "
            "spin; SPB merger conversion; SWSS/SWSSU SPAC unit records) or "
            "spurious vendor rows (ASPS 2:1 registered on a $0.70 stock, no "
            "jump ±45d) — NOT lake adjustment leaks (the fractional-volume "
            "leak signature was refuted by the AAPL/TSLA 2026 control) — so "
            "each surviving fingerprint is verified against the raw vendor "
            "day files: equal closes on both bracket days prove the lake "
            "byte-mirrors the vendor (leak impossible by construction, "
            "reclassified vendor_row_anomaly for vendor-table follow-up); "
            "any divergence keeps the FAIL. A true leak still FAILs: the "
            "leaked lake series cannot equal the unadjusted vendor closes."
        ),
    ),
    Threshold(
        check_id=CHECK_CORPACTIONS,
        description="Splits reference table is internally consistent",
        value=(
            "0 violations: ratio == split_to/split_from AND no duplicate vendor "
            "`id` AND no exact-duplicate (ticker, ex_date, split_from, split_to) row"
        ),
        rationale=(
            "The splits table is the sole registered-action source for the "
            "split-jump scan; a wrong ratio or a truly duplicated action row "
            "corrupts back-adjustment. Uniqueness is keyed on the vendor `id`, "
            "NOT (ticker, ex_date): run 2 (2026-07-15, P15_RUN2_TRIAGE.md item "
            "1) proved all 185 (ticker, ex_date) 'duplicates' are DISTINCT "
            "legal same-day corporate actions (44 exact-inverse reverse+forward "
            "cash-out pairs, e.g. AINC 10000:1 + 1:10000; 95 dual scrip "
            "factors) with the vendor id distinct on all 27,919 rows and "
            "ratio == split_to/split_from holding to 1e-6 everywhere."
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


def _manifest_claimed_rows(ctx: AuditContext) -> dict[str, int]:
    """Per-ticker n_rows the strikes manifest claims for months inside the window."""
    claimed: dict[str, int] = defaultdict(int)
    manifest = ctx.strikes_manifest
    if manifest is None or not {"ticker", "yyyy", "mm", "n_rows"} <= set(manifest.columns):
        return claimed
    start_key = (ctx.start.year, ctx.start.month)
    end_key = (ctx.end.year, ctx.end.month)
    for record in manifest.itertuples(index=False):
        month_key = (int(record.yyyy), int(record.mm))
        if start_key <= month_key <= end_key:
            claimed[str(record.ticker)] += int(record.n_rows)
    return claimed


def _check_strikes_pit(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_iv is None or ctx.month_sidecars is None:
        return _skip(CHECK_STRIKES_PIT, "load_iv and/or month_sidecars seam is None")

    universe = _sidecar_universe(ctx.month_sidecars)
    if not universe:
        return _skip(
            CHECK_STRIKES_PIT,
            "month sidecars carry no published ticker roster — cannot enumerate presence",
        )

    sampled = stratified_sample(universe, ctx.sample_tickers)
    full_universe = len(sampled) == len(universe)
    claimed = _manifest_claimed_rows(ctx)

    rows: list[dict[str, object]] = []
    n_manifest_empty = 0
    observed: dict[date, set[str]] = defaultdict(set)
    for ticker in sampled:
        df = ctx.load_iv(ticker, "strikes", start=ctx.start, end=ctx.end)
        if df is None or len(df) == 0:
            n_claimed = claimed.get(ticker, 0)
            if n_claimed > 0:
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_STRIKES_PIT,
                        "dataset": "strikes",
                        "ticker": ticker,
                        "date": "",
                        "key": "manifest_claims_rows_but_read_empty",
                        "detail": (
                            f"strikes manifest claims {n_claimed} in-window rows but "
                            "the load returned 0 — deleted partitions must be visible"
                        ),
                    }
                )
                n_manifest_empty += 1
            continue
        if "trade_date" not in df.columns:
            continue
        for value in pd.to_datetime(df["trade_date"]).dt.date.unique():
            observed[value].add(ticker)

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

    detail = ""
    if not observed:
        # A wired load_iv seam that observes nothing has verified nothing: the
        # read path is broken (or every sampled partition was deleted). This is
        # a FAIL, never a vacuous PASS "over 0 observed days"; only a None seam
        # yields SKIPPED (handled above).
        detail = (
            f"0 observed days with a wired load_iv seam over {len(sampled)} sampled "
            "tickers — nothing verifiable, the read path is broken (FAIL, not PASS)"
        )
        rows.append(
            {
                "dimension": DIMENSION,
                "check_id": CHECK_STRIKES_PIT,
                "dataset": "strikes",
                "ticker": "",
                "date": "",
                "key": "zero_observed_days",
                "detail": detail,
            }
        )

    status = FAIL if rows else PASS
    measured = (
        f"{n_backfill} backfilled (date,ticker) rows, {n_count_mismatch} count "
        f"mismatches, {n_manifest_empty} manifest-claims-but-read-empty tickers "
        f"over {len(observed)} observed days "
        f"(sampled {len(sampled)}/{len(universe)} tickers, full_universe={full_universe})"
    )
    return _result(CHECK_STRIKES_PIT, status=status, measured=measured, rows=rows, detail=detail)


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
def _log_in_band(observed: float, target: float) -> bool:
    """Log-symmetric band test: |log(observed/target)| <= log(1 + RAW_ADJ_BAND)."""
    if not (observed > 0) or not (target > 0):
        return False
    return abs(math.log(observed / target)) <= math.log(1.0 + RAW_ADJ_BAND)


def _split_window_frame(ctx: AuditContext, ticker: str, ex_date: date) -> pd.DataFrame | None:
    """Per-ticker RAW bars around ``ex_date`` (bracket + offset-scan window), sorted."""
    assert ctx.load_bars is not None  # guarded by caller
    lo = ex_date - timedelta(days=_BRACKET_DAYS + _OFFSET_SCAN_DAYS)
    hi = ex_date + timedelta(days=_BRACKET_DAYS + _OFFSET_SCAN_DAYS)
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
    df = df[df["_tk"] == ticker.upper()].sort_values("_d").reset_index(drop=True)
    return df if len(df) else None


def _ex_day_price(row: pd.Series, has_open: bool) -> tuple[float, str] | None:
    """The ex-day price leg: the OPEN when available, post-close fallback."""
    if has_open:
        try:
            o = float(row["open"])
        except (TypeError, ValueError):
            o = float("nan")
        if math.isfinite(o) and o > 0:
            return o, "close->open"
    try:
        c = float(row["close"])
    except (TypeError, ValueError):
        return None
    if not math.isfinite(c) or c <= 0:
        return None
    return c, "close->close"


def _measure_ex_jump(df: pd.DataFrame, ex_date: date) -> tuple[float, str] | None:
    """(observed pre/ex ratio, leg used) across ``ex_date``, or None if unbracketed."""
    pre = df[df["_d"] < ex_date]
    post = df[df["_d"] >= ex_date]
    if pre.empty or post.empty:
        return None
    pre_close = float(pre["close"].iloc[-1])
    if not math.isfinite(pre_close) or pre_close <= 0:
        return None
    priced = _ex_day_price(post.iloc[0], "open" in df.columns)
    if priced is None:
        return None
    price, leg = priced
    return pre_close / price, leg


def _vendor_mirror_verdict(
    ctx: AuditContext, ticker: str, df: pd.DataFrame, ex_date: date
) -> tuple[bool, str]:
    """(is_vendor_row_anomaly, note) for a group printing the leak fingerprint.

    True ONLY when the lake close equals the raw vendor day file's close
    (rel tol ``_RAW_CLOSE_RTOL``) on BOTH bracket days actually used by the
    jump measurement (the last pre-ex day and the first ex/post day): the lake
    byte-mirrors the vendor there, so an adjustment leak is IMPOSSIBLE by
    construction and the registered split row itself is the anomaly. An
    absent ``raw_day_closes`` seam, an absent/unreadable day file, a ticker
    the day file does not carry, or any close mismatch keeps the FAIL —
    absence of evidence must never launder a leak fingerprint.
    """
    if ctx.raw_day_closes is None:
        return False, "raw_day_closes seam is None — vendor mirror unverifiable, FAIL stands"
    pre = df[df["_d"] < ex_date]
    post = df[df["_d"] >= ex_date]
    if pre.empty or post.empty:  # unreachable: the caller measured a jump
        return False, "bracket days unavailable — vendor mirror unverifiable, FAIL stands"
    bracket = [
        (pre["_d"].iloc[-1], float(pre["close"].iloc[-1])),
        (post["_d"].iloc[0], float(post["close"].iloc[0])),
    ]
    notes: list[str] = []
    for day, lake_close in bracket:
        closes = ctx.raw_day_closes(day)
        if closes is None:
            return False, (
                f"raw day file {day.isoformat()} absent/unreadable — vendor "
                "mirror unverifiable, FAIL stands"
            )
        raw_close = closes.get(ticker.upper())
        if raw_close is None:
            return False, (
                f"raw day file {day.isoformat()} does not carry {ticker} — "
                "lake-vs-vendor divergence, FAIL stands"
            )
        if not math.isclose(lake_close, float(raw_close), rel_tol=_RAW_CLOSE_RTOL, abs_tol=0.0):
            return False, (
                f"lake close {lake_close:.6g} != raw vendor close {float(raw_close):.6g} "
                f"on {day.isoformat()} — true lake-vs-vendor divergence, FAIL stands"
            )
        notes.append(f"{day.isoformat()} close {lake_close:.6g} == raw")
    return True, "; ".join(notes)


def _offset_jump_scan(df: pd.DataFrame, ex_date: date, net_ratio: float) -> date | None:
    """First day within ±_OFFSET_SCAN_DAYS whose close->open jump is in-band, else None."""
    has_open = "open" in df.columns
    lo = ex_date - timedelta(days=_OFFSET_SCAN_DAYS)
    hi = ex_date + timedelta(days=_OFFSET_SCAN_DAYS)
    for i in range(1, len(df)):
        day = df["_d"].iloc[i]
        if not (lo <= day <= hi):
            continue
        prev_close = float(df["close"].iloc[i - 1])
        if not math.isfinite(prev_close) or prev_close <= 0:
            continue
        priced = _ex_day_price(df.iloc[i], has_open)
        if priced is None:
            continue
        price, _ = priced
        if _log_in_band(prev_close / price, net_ratio):
            return day
    return None


def _check_raw_adjusted(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_bars is None or ctx.corpactions is None:
        return _skip(CHECK_RAW_ADJ, "load_bars and/or corpactions seam is None")
    splits = ctx.corpactions.get("splits")
    if splits is None or len(splits) == 0:
        return _skip(CHECK_RAW_ADJ, "corpactions has no splits table to exercise")
    if "ticker" not in splits.columns or "ex_date" not in splits.columns:
        return _skip(CHECK_RAW_ADJ, "splits frame missing ticker/ex_date columns")

    # Compound all split rows sharing (ticker, ex_date) into a single net
    # ratio: run 2 proved un-netted same-day compound actions (PMD 5000:1 +
    # 1:5000 = net 1:1) flag CORRECT raw data as out of band.
    net: dict[tuple[str, date], float] = {}
    group_sizes: dict[tuple[str, date], int] = defaultdict(int)
    n_invalid = 0
    for record in splits.itertuples(index=False):
        ticker = str(record.ticker)
        ex_date = _coerce_date(record.ex_date)
        ratio = float(getattr(record, "ratio", float("nan")))
        if ex_date is None or not math.isfinite(ratio) or not (ratio > 0):
            n_invalid += 1
            continue
        key = (ticker, ex_date)
        net[key] = net.get(key, 1.0) * ratio
        group_sizes[key] += 1
    n_compound = sum(1 for k, n in group_sizes.items() if n > 1)

    rows: list[dict[str, object]] = []
    evaluated = 0
    in_band = 0
    unbracketed = n_invalid
    excluded = 0
    n_offset = 0
    n_oob_unexplained = 0
    n_leak = 0
    n_vendor_anomaly = 0
    for (ticker, ex_date), net_ratio in sorted(net.items()):
        if abs(math.log(net_ratio)) <= math.log(1.0 + RAW_ADJ_BAND):
            # A near-1 net ratio sits inside the tolerance band: a flat
            # (adjusted-leaked) series would still land in-band, so this group
            # can neither confirm nor deny RAW/adjusted separation. Exclude it
            # entirely rather than let it count as confirming evidence.
            excluded += 1
            continue
        df = _split_window_frame(ctx, ticker, ex_date)
        jump = _measure_ex_jump(df, ex_date) if df is not None else None
        if df is None or jump is None:
            unbracketed += 1
            continue
        observed, leg = jump
        evaluated += 1
        if _log_in_band(observed, net_ratio):
            in_band += 1
            continue
        offset_day = _offset_jump_scan(df, ex_date, net_ratio)
        if offset_day is not None:
            # WARN class: the split is real but the vendor ex_date is off —
            # an in-band jump sits nearby. Recorded, never failed.
            n_offset += 1
            rows.append(
                {
                    "dimension": DIMENSION,
                    "check_id": CHECK_RAW_ADJ,
                    "dataset": "massive_bars",
                    "ticker": ticker,
                    "date": ex_date.isoformat(),
                    "key": "ex_date_offset",
                    "detail": (
                        f"WARN: observed {leg} ratio {observed:.4f} vs net_ratio "
                        f"{net_ratio:.4f} out of band at ex_date, but an in-band jump "
                        f"sits at {offset_day.isoformat()} "
                        f"({(offset_day - ex_date).days:+d}d) — vendor-misdated "
                        "ex_date, not an adjusted-data leak (does not fail)"
                    ),
                }
            )
            continue
        if abs(math.log(observed)) <= math.log(1.0 + RAW_ADJ_BAND):
            # The leak fingerprint: the series is FLAT across a detectable
            # registered net ratio and no matching jump exists anywhere in
            # the ±21d scan. Verify against the raw vendor day files before
            # failing: a lake that byte-mirrors the vendor on both bracket
            # days CANNOT be an adjustment leak — the registered split row
            # itself is the anomaly (vendor-table follow-up, disclosed).
            mirrored, note = _vendor_mirror_verdict(ctx, ticker, df, ex_date)
            if mirrored:
                n_vendor_anomaly += 1
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_RAW_ADJ,
                        "dataset": "massive_bars",
                        "ticker": ticker,
                        "date": ex_date.isoformat(),
                        "key": "vendor_row_anomaly",
                        "detail": (
                            f"VENDOR ROW ANOMALY: observed {leg} ratio {observed:.4f} "
                            f"≈ 1 across registered net_ratio {net_ratio:.4f} with no "
                            f"in-band jump within ±{_OFFSET_SCAN_DAYS}d, but the lake "
                            f"byte-mirrors the raw vendor day file on both bracket "
                            f"days ({note}; rel tol {_RAW_CLOSE_RTOL}) — an "
                            "adjustment leak is impossible by construction; the "
                            "registered split row is the anomaly (vendor-table "
                            "follow-up, does not fail)"
                        ),
                    }
                )
                continue
            n_leak += 1
            rows.append(
                {
                    "dimension": DIMENSION,
                    "check_id": CHECK_RAW_ADJ,
                    "dataset": "massive_bars",
                    "ticker": ticker,
                    "date": ex_date.isoformat(),
                    "key": "flat_across_split",
                    "detail": (
                        f"LEAK FINGERPRINT: observed {leg} ratio {observed:.4f} ≈ 1 "
                        f"across registered net_ratio {net_ratio:.4f} with no in-band "
                        f"jump within ±{_OFFSET_SCAN_DAYS}d; vendor mirror check: {note}"
                    ),
                }
            )
            continue
        # Out of band without the leak fingerprint: disclosed in measured,
        # never failed (run 2: microcap intraday drift the open leg removes).
        n_oob_unexplained += 1

    if evaluated == 0:
        if net and excluded == len(net):
            return _skip(
                CHECK_RAW_ADJ,
                f"all {excluded} in-window split groups excluded: |log(net_ratio)| "
                f"<= log(1 + {RAW_ADJ_BAND}) is undetectable by the jump band",
            )
        reason = "no split ex_date could be bracketed by RAW bars"
        if excluded:
            reason += (
                f" ({excluded} excluded as undetectable: |log(net_ratio)| <= "
                f"log(1 + {RAW_ADJ_BAND}))"
            )
        return _skip(CHECK_RAW_ADJ, reason)

    status = FAIL if n_leak else PASS
    measured = (
        f"{n_leak} leak-fingerprint FAIL(s), {n_vendor_anomaly} vendor_row_anomaly "
        f"group(s) (lake byte-mirrors the raw vendor day files; vendor-table "
        f"follow-up, not failed), {n_offset} ex_date_offset WARN(s), "
        f"{n_oob_unexplained} out-of-band without leak fingerprint (disclosed, not "
        f"failed), {in_band} in-band of {evaluated} evaluated split groups "
        f"({n_compound} compounded same-day group(s)); {excluded} excluded "
        f"(|log(net_ratio)| <= log(1 + {RAW_ADJ_BAND}) undetectable); "
        f"{unbracketed} unbracketed"
    )
    detail = ""
    if n_leak:
        detail = (
            f"{n_leak} group(s) print a flat series across a detectable registered "
            "split with no nearby jump — adjusted-data leak fingerprint"
        )
    return _result(CHECK_RAW_ADJ, status=status, measured=measured, rows=rows, detail=detail)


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

    # Uniqueness is keyed on the VENDOR `id` (distinct on all 27,919 rows in
    # run 2), not (ticker, ex_date): same-day multi-action groups
    # (reverse+forward cash-out pairs, dual scrip factors) are legal data.
    # Exact-duplicate (ticker, ex_date, split_from, split_to) rows are a
    # second violation class — a truly repeated action row.
    has_ratio_cols = {"split_from", "split_to", "ratio"} <= set(splits.columns)
    has_id = "id" in splits.columns
    seen_ids: dict[str, int] = defaultdict(int)
    seen_exact: dict[tuple[str, str, float, float], int] = defaultdict(int)
    group_sizes: dict[tuple[str, str], int] = defaultdict(int)
    rows: list[dict[str, object]] = []
    for record in splits.itertuples(index=False):
        ticker = str(record.ticker)
        ex_date = _coerce_date(record.ex_date)
        ex_key = ex_date.isoformat() if ex_date is not None else str(record.ex_date)
        group_sizes[(ticker, ex_key)] += 1
        if has_id:
            vendor_id = str(record.id)
            seen_ids[vendor_id] += 1
            if seen_ids[vendor_id] > 1:
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_CORPACTIONS,
                        "dataset": "splits",
                        "ticker": ticker,
                        "date": ex_key,
                        "key": "duplicate_id",
                        "detail": f"duplicate vendor id {vendor_id!r} in splits table",
                    }
                )
        if has_ratio_cols:
            split_from = float(record.split_from)
            split_to = float(record.split_to)
            ratio = float(record.ratio)
            exact_key = (ticker, ex_key, split_from, split_to)
            seen_exact[exact_key] += 1
            if seen_exact[exact_key] > 1:
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": CHECK_CORPACTIONS,
                        "dataset": "splits",
                        "ticker": ticker,
                        "date": ex_key,
                        "key": "duplicate_exact_row",
                        "detail": (
                            "exact-duplicate (ticker, ex_date, split_from, split_to) "
                            f"row ({split_from}/{split_to})"
                        ),
                    }
                )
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

    n_same_day_groups = sum(1 for n in group_sizes.values() if n > 1)
    status = FAIL if rows else PASS
    measured = (
        f"{len(rows)} violations across {len(splits)} split rows; "
        f"{n_same_day_groups} same-day multi-action (ticker, ex_date) group(s) "
        "(legal vendor data, not violations)"
    )
    if not has_id:
        measured += "; vendor `id` column absent — id-uniqueness not evaluable this run"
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
