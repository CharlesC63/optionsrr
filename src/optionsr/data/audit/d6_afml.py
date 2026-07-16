"""d6_afml — AFML fitness (directive P1.5.6).

Six checks that the lake is fit to feed the locked AFML pipeline (triple-barrier
labelling + Purged Combinatorial Cross-Validation). The pipeline reasons about
event time POSITIONALLY: :class:`optionsr.lib.afml.cpcv.PurgedCPCV` slices its
groups and applies its symmetric embargo on row *offsets*
(``cpcv.py:110-124`` — ``embargo = floor(embargo_pct * n_samples)`` then
``train_mask[emb_start:emb_end] = False``), so purging only maps to the intended
*calendar* embargo when the rows are a strictly-sorted, unique, tz-naive
event-time sequence and no interior session run silently collapses a barrier's
horizon. Those are the properties the checks below protect.

Event-time hygiene is asserted per dataset: bars carry one row per session, so
the raw frame must be strictly sorted and unique; chain frames (``strikes``,
``iv_surface``) repeat ``trade_date`` by construction — their primary key
includes expiration/strike/type — so they are FIRST aggregated to the
per-ticker set of distinct session dates, and the hygiene properties are
asserted on those aggregated sessions.

Every seam is injected via :class:`~optionsr.data.audit.types.AuditContext`; a
``None`` seam yields a SKIPPED check carrying its reason in ``detail`` — never a
raise, never a silent pass (types.py contract). Every violating row/day lands in
the exceptions frame so it is addressable, not summarized away. This module
lives in the DATA layer and imports nothing above it: the alias check consumes
``ctx.alias_fold_probe`` (injected by the driver script, which sits outside the
layered import chain) instead of reaching into the agents layer itself.
"""

from __future__ import annotations

from collections import Counter
from datetime import date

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

DIMENSION: str = "d6_afml"
TITLE: str = "AFML fitness"

CHECK_HYGIENE = "event_time_hygiene"
CHECK_GAP = "barrier_gap_inventory"
CHECK_COMPUTABLE = "liquid_priced_computable"
CHECK_TRIAL = "trial_manifest_integrity"
CHECK_CEMETERY = "cemetery_integrity"
CHECK_ALIAS = "alias_registry_honored"

# --- pre-declared constants (declared in code, before any measurement) ------
#: A missing-session run this long or longer is inventoried as a candidate gap.
_GAP_RUN_MIN: int = 3
#: A single interior run this long can silently shorten a 20-bar vertical
#: barrier by half, so it escalates from inventory to the raw-reconciliation
#: probe: only a PROVEN lake loss (raw-present, derived-missing) FAILs —
#: a vendor no-trade run is a market fact the bars themselves encode, not a
#: data hole (run-1 2026-07-15 false-positive class; liquid_priced already
#: excludes non-trading names from tradability).
_GAP_RUN_FAIL: int = 10
#: Raw day files probed per qualifying run: the WHOLE run when it fits, else
#: stratified across it with endpoints pinned (a loss cluster interior to a
#: merged loss+sparsity run must not evade a fixed-point probe).
_GAP_PROBE_DAYS_PER_RUN: int = 25
#: Overall cap on raw day-file probes for this check (longest runs first —
#: the most barrier-dangerous runs are always probed; partially-probed and
#: unprobed runs are disclosed in measured).
_GAP_PROBE_TOTAL: int = 150
#: Fraction of sampled tickers whose bars must carry finite close+volume for the
#: Charter §6.1 ``liquid_priced`` predicate to be computable universe-wide.
_COMPUTABLE_MIN_RATE: float = 0.99
#: Raw SIP day files probed (stratified, endpoints pinned) for a chain-alive
#: sampled ticker with NO bars: sessions are drawn from the intersection of
#: the ticker's chain-alive manifest months and the audit window. Absent from
#: every READABLE probed file => 'vendor_tape_absent' (a vendor-universe
#: boundary, not a lake hole — run 3 2026-07-16: SICP chain-alive
#: 2023-05..2024-09 but never on the SIP tape); present in ANY probed file =>
#: provable ingestion hole, the FAIL stands.
_TAPE_PROBE_SESSIONS: int = 3
#: H-8 pre-declared index-class underlyings excluded from
#: ``liquid_priced_computable``: their bars live in the SEPARATE indices lake
#: (never in massive-stocks by-ticker), so their absence there is vendor
#: layout, not an uncomputable equity (run 2 would reproduce the BPZ/KEYN
#: false FAIL on them). Excluded names are counted in measured.
_INDEX_CLASS_TICKERS: tuple[str, ...] = (
    "SPX",
    "NDX",
    "VIX",
    "RUT",
    "DJX",
    "OEX",
    "XEO",
    "RUI",
    "XSP",
    "MNX",
    "SOX",
)

#: cemetery_entry.v1.json ``required`` list — the columns every death
#: certificate must carry (dedup/moratoria index on these).
_CEMETERY_REQUIRED: tuple[str, ...] = (
    "trace_id",
    "schema_version",
    "emitted_at",
    "signal_id",
    "sleeve_id",
    "retirement_date",
    "retirement_reason",
    "moratorium_until_date",
    "triggering_detector",
    "s3_certificate_path",
)

#: The synthetic P1.4 registry row whose fold ``ctx.alias_fold_probe`` reports —
#: a raw ``cores`` ATM-IV trigger that MUST resolve to its canonical iv_surface
#: twin (op ">=" -> "gt"). The producer lives in the agents layer, so the DRIVER
#: folds this row and injects the probe; this module only asserts the result.
_ALIAS_SYNTHETIC_ROW: dict[str, str] = {
    "dataset": "cores",
    "trigger_column": "atm_iv_30d",
    "trigger_op": ">=",
}
_ALIAS_EXPECTED_KEY: tuple[str, str, str] = ("iv_surface", "atm_iv_30d", "gt")
#: No occupied key may keep the raw dataset name — the alias must fold it away.
_ALIAS_RAW_DATASET: str = "cores"

#: Chain-shaped datasets whose primary key includes expiration/strike/type:
#: ``trade_date`` repeats by construction, so event-time hygiene is asserted on
#: the per-ticker set of DISTINCT session dates, never per raw row.
_CHAIN_DATASETS: frozenset[str] = frozenset({"strikes", "iv_surface"})

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id=CHECK_HYGIENE,
        description="event-time hygiene violations across sampled bars/strikes/iv_surface frames",
        value="0",
        rationale=(
            "triple-barrier labelling and CPCV positional purging (cpcv.py:110-124) assume a "
            "strictly-sorted, unique, tz-naive calendar-date event index; a tz-aware, unsorted, "
            "duplicated or intraday-timestamped key silently corrupts the embargo geometry. "
            "Bars are asserted per bar (one row per session); chain frames (strikes/iv_surface, "
            "PK includes expiration/strike/type) are aggregated to distinct session dates first"
        ),
    ),
    Threshold(
        check_id=CHECK_GAP,
        description=(
            "provable lake losses (raw-present, derived-missing) among probed "
            f"interior missing-session runs >= {_GAP_RUN_FAIL} ="
        ),
        value="0 proven losses and 0 absent day files (runs inventoried from >= 3 sessions)",
        rationale=(
            "an interior run of LAKE-DROPPED sessions shortens a horizon-counted barrier "
            f"without changing the bar count (a run >= {_GAP_RUN_FAIL} can halve a 20-bar "
            "vertical barrier) — but the SIP publishes no bar on a zero-trade day, so a "
            "calendar-missing run is vendor sparsity unless the raw mirror day file carries "
            "the ticker (run-1 2026-07-15 proof: AACIU/AAAP). Qualifying runs are probed at "
            f"up to {_GAP_PROBE_DAYS_PER_RUN} raw day files each (the whole run when it "
            "fits, else stratified with endpoints pinned — a loss cluster inside a merged "
            f"loss+sparsity run must not evade fixed points), longest runs first, "
            f"{_GAP_PROBE_TOTAL} probes total; any proven loss FAILs; an absent day file on "
            "a probed in-window session is itself a mirror-level defect and FAILs "
            "(raw_day_file_absent); all runs from >= 3 sessions stay inventoried for the "
            "record; qualifying runs with the raw seam unavailable are SKIPPED (with "
            "reason), never silently passed"
        ),
    ),
    Threshold(
        check_id=CHECK_COMPUTABLE,
        description=(
            "fraction of sampled CHAIN-ALIVE-IN-WINDOW tickers whose bars carry "
            "finite close+volume"
        ),
        value=(
            f">= {_COMPUTABLE_MIN_RATE} (sample restricted to names whose strikes OR "
            "iv_surface manifest shows >= 1 month with n_rows > 0 overlapping "
            "[ctx.start, ctx.end]; out-of-window names and the pre-declared "
            "index-class tuple SPX/NDX/VIX/RUT/DJX/OEX/XEO/RUI/XSP/MNX/SOX are "
            "excluded and counted in measured; a chain-alive name with NO bars "
            f"is probed via the raw SIP day files on up to {_TAPE_PROBE_SESSIONS} "
            "stratified in-window chain-alive sessions — absent from all "
            "readable probed files => reclassified 'vendor_tape_absent' "
            "(disclosed and excluded from the rate, not failed); present in ANY "
            "probed file => FAIL (provable ingestion hole); raw seam None or no "
            "readable probe => the FAIL stands)"
        ),
        rationale=(
            "the Charter §6.1 liquid_priced predicate needs a finite close and "
            "volume per name; a partition with a missing/all-NaN close or volume "
            "makes the predicate uncomputable. RE-SCOPED after run 2 (2026-07-15, "
            "P15_RUN2_TRIAGE.md item 8): the only 2 failures were BPZ (Ch.11 "
            "2015) and KEYN (taken private 2013) — pre-window delisted equities "
            "whose ENTIRE chain life predates the 2016-07-05 bars floor (in-domain "
            "rate 23/23 = 1.0); index-class underlyings live in the separate "
            "indices lake and would reproduce the same false FAIL. An in-window "
            "chain-alive equity with zero/NaN bars still FAILs. RE-SCOPED again "
            "after run 3 (2026-07-16): the only failure was SICP — chain-alive "
            "2023-05..2024-09 in the ORATS manifest but NEVER present in the "
            "Massive SIP raw tape (probed 2023-06-15/2023-11-15/2024-03-15/"
            "2024-08-15: absent) — a vendor-universe boundary, not a lake hole; "
            "a name with no SIP prices could never satisfy liquid_priced anyway, "
            "so a no-bars ticker is probed against the ctx.raw_day_tickers "
            "ground-truth seam: tape-absent names are reclassified "
            "vendor_tape_absent (disclosed, not failed), tape-present names are "
            "provable ingestion holes and FAIL, and absence of the seam or of "
            "readable day files never launders a FAIL"
        ),
    ),
    Threshold(
        check_id=CHECK_TRIAL,
        description="trial-manifest integrity violations (n>=entries, non-negative, keys present, monotonic)",
        value="0",
        rationale=(
            "the DSR multiplicity deflation is only honest if the recorded trial count cannot be "
            "under-stated below the number of logged trials or run backwards"
        ),
    ),
    Threshold(
        check_id=CHECK_CEMETERY,
        description="cemetery integrity violations (schema cols, non-null signal_id, unique key, parseable dates)",
        value="0",
        rationale=(
            "moratoria and dedup index on (signal_id, retirement_date) with a parseable "
            "moratorium_until_date; a missing column, null id, duplicate key or unparseable date "
            "would let a buried signal be re-mined"
        ),
    ),
    Threshold(
        check_id=CHECK_ALIAS,
        description="occupied-key fold of the synthetic cores ATM-IV row",
        value="== {('iv_surface','atm_iv_30d','gt')}  (no raw cores key)",
        rationale=(
            "proves the P1.4 alias table is honored at audit time: a raw cores.atm_iv_30d trigger "
            "must occupy exactly its canonical iv_surface key so a cemetery-blind twin cannot be "
            "re-admitted as a 'new' trigger. The fold is produced by ctx.alias_fold_probe "
            "(driver-injected; the data layer may not import the agents-layer producer, LOCK-007)"
        ),
    ),
)

_BY_ID: dict[str, Threshold] = {t.check_id: t for t in THRESHOLDS}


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


def _result(
    check_id: str,
    *,
    status: str,
    measured: str,
    rows: list[dict[str, str]],
    detail: str = "",
) -> tuple[CheckResult, pd.DataFrame]:
    exc = exceptions_frame(rows)
    return (
        CheckResult(
            check_id=check_id,
            status=status,
            threshold=_criterion(check_id),
            measured=measured,
            detail=detail,
            n_exceptions=len(exc),
        ),
        exc,
    )


def _manifest_tickers(manifest: pd.DataFrame | None, n: int) -> list[str]:
    """Stratified, de-duplicated ticker sample from a manifest frame (empty if absent)."""
    if manifest is None or "ticker" not in getattr(manifest, "columns", []):
        return []
    return stratified_sample(sorted({str(t) for t in manifest["ticker"]}), n)


def _union_sample(ctx: AuditContext) -> list[str]:
    """Stratified union ticker sample across the strikes + iv_surface manifests."""
    pool: set[str] = set()
    for manifest in (ctx.strikes_manifest, ctx.iv_surface_manifest):
        if manifest is not None and "ticker" in getattr(manifest, "columns", []):
            pool.update(str(t) for t in manifest["ticker"])
    return stratified_sample(sorted(pool), ctx.sample_tickers)


# ---------------------------------------------------------------------------
# check 1 — event_time_hygiene
# ---------------------------------------------------------------------------
def _event_key(df: pd.DataFrame) -> pd.Index | None:
    """The event-time key of a frame: the trade_date index level or column."""
    idx = df.index
    if isinstance(idx, pd.MultiIndex) and "trade_date" in (idx.names or []):
        return idx.get_level_values("trade_date")
    if getattr(idx, "name", None) == "trade_date":
        return idx
    if "trade_date" in df.columns:
        return pd.Index(df["trade_date"])
    return None


def _frame_dtypes(df: pd.DataFrame) -> list[object]:
    """Every dtype across the index levels and the columns of ``df``."""
    idx = df.index
    dtypes: list[object] = list(idx.dtypes) if isinstance(idx, pd.MultiIndex) else [idx.dtype]
    dtypes.extend(df.dtypes)
    return dtypes


def _hygiene_violations(df: pd.DataFrame, dataset: str, ticker: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if df is None or len(df) == 0:
        return rows  # an empty (absent) partition carries no event index to fault

    if any(isinstance(dt, pd.DatetimeTZDtype) for dt in _frame_dtypes(df)):
        rows.append(
            _exc_row(
                CHECK_HYGIENE,
                dataset=dataset,
                ticker=ticker,
                key="tz_aware",
                detail="a tz-aware datetime index level or column is present (must be tz-naive)",
            )
        )

    key = _event_key(df)
    if key is None:
        rows.append(
            _exc_row(
                CHECK_HYGIENE,
                dataset=dataset,
                ticker=ticker,
                key="missing_trade_date_key",
                detail="no trade_date index level or column to key event time on",
            )
        )
        return rows

    ts = pd.DatetimeIndex(pd.to_datetime(key))
    is_chain = dataset in _CHAIN_DATASETS
    if is_chain:
        # Chain frames repeat trade_date by construction (the PK includes
        # expiration/strike/type), so per-row uniqueness would FAIL every
        # healthy run. Aggregate FIRST to the per-ticker set of distinct
        # session dates (first-appearance order preserved), THEN assert the
        # event-time properties on the aggregated sessions.
        ts = ts.drop_duplicates(keep="first")

    if bool((ts != ts.normalize()).any()):
        rows.append(
            _exc_row(
                CHECK_HYGIENE,
                dataset=dataset,
                ticker=ticker,
                key="not_calendar_date",
                detail="trade_date carries an intraday time component (not calendar-date keyed)",
            )
        )
    if not ts.is_monotonic_increasing:
        rows.append(
            _exc_row(
                CHECK_HYGIENE,
                dataset=dataset,
                ticker=ticker,
                key="not_sorted",
                detail=(
                    "distinct session dates (aggregated over the chain) are not sorted "
                    "ascending (CPCV group ordering assumes it)"
                    if is_chain
                    else "trade_date is not sorted ascending (CPCV group ordering assumes it)"
                ),
            )
        )
    if not ts.is_unique:
        # Only reachable for per-bar datasets: chain sessions were de-duplicated above.
        rows.append(
            _exc_row(
                CHECK_HYGIENE,
                dataset=dataset,
                ticker=ticker,
                key="duplicate_dates",
                detail="duplicate trade_date rows (one bar per session is assumed)",
            )
        )
    return rows


def _check_event_time_hygiene(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_iv is None and ctx.load_bars is None:
        return _skipped(CHECK_HYGIENE, "both load_iv and load_bars seams are None")

    n = ctx.sample_tickers
    union = _union_sample(ctx)
    strikes_sample = _manifest_tickers(ctx.strikes_manifest, n) or union
    iv_sample = _manifest_tickers(ctx.iv_surface_manifest, n) or union

    plan: list[tuple[str, list[str]]] = []
    if ctx.load_bars is not None and union:
        plan.append(("bars", union))
    if ctx.load_iv is not None and strikes_sample:
        plan.append(("strikes", strikes_sample))
    if ctx.load_iv is not None and iv_sample:
        plan.append(("iv_surface", iv_sample))
    if not plan:
        return _skipped(CHECK_HYGIENE, "no manifest seam to source a sampled (dataset,ticker) set")

    rows: list[dict[str, str]] = []
    n_cells = 0
    for dataset, sample in plan:
        for tk in sample:
            n_cells += 1
            try:
                if dataset == "bars":
                    assert ctx.load_bars is not None
                    frame = ctx.load_bars([tk], start=ctx.start, end=ctx.end)
                else:
                    assert ctx.load_iv is not None
                    frame = ctx.load_iv(tk, dataset, start=ctx.start, end=ctx.end)
            except Exception as exc:  # a partition that will not load is itself a fault
                rows.append(
                    _exc_row(
                        CHECK_HYGIENE,
                        dataset=dataset,
                        ticker=tk,
                        key="load_error",
                        detail=f"{type(exc).__name__}: {exc}",
                    )
                )
                continue
            rows.extend(_hygiene_violations(frame, dataset, tk))

    status = FAIL if rows else PASS
    measured = f"{len(rows)} violation(s) over {n_cells} (dataset,ticker) cell(s)"
    detail = "event-time index is not AFML-clean" if rows else ""
    return _result(CHECK_HYGIENE, status=status, measured=measured, rows=rows, detail=detail)


# ---------------------------------------------------------------------------
# check 2 — barrier_gap_inventory
# ---------------------------------------------------------------------------
def _ticker_bar_dates(panel: pd.DataFrame, ticker: str) -> set[pd.Timestamp]:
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


def _interior_missing_runs(
    interior: list[pd.Timestamp], present: set[pd.Timestamp]
) -> list[list[pd.Timestamp]]:
    """The missing-day list of every maximal missing run of length >= _GAP_RUN_MIN."""
    runs: list[list[pd.Timestamp]] = []
    current: list[pd.Timestamp] = []
    for s in interior:
        if s not in present:
            current.append(s)
        else:
            if len(current) >= _GAP_RUN_MIN:
                runs.append(current)
            current = []
    if len(current) >= _GAP_RUN_MIN:
        runs.append(current)
    return runs


def _check_barrier_gap_inventory(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_bars is None:
        return _skipped(CHECK_GAP, "ctx.load_bars is None — cannot read per-ticker bar dates")
    sample = _union_sample(ctx)
    if not sample:
        return _skipped(CHECK_GAP, "no manifest seam to source the ticker sample")

    sessions = [pd.Timestamp(s).normalize() for s in ctx.trading_sessions(ctx.start, ctx.end)]
    rows: list[dict[str, str]] = []
    lengths: list[int] = []
    max_run = 0
    tickers_with_gaps = 0
    long_runs: list[tuple[str, list[pd.Timestamp]]] = []
    for tk in sample:
        present = _ticker_bar_dates(ctx.load_bars([tk], start=ctx.start, end=ctx.end), tk)
        if not present:
            continue  # a ticker with no bars has no interior [first,last] to inventory
        first, last = min(present), max(present)
        interior = [s for s in sessions if first <= s <= last]
        runs = _interior_missing_runs(interior, present)
        if runs:
            tickers_with_gaps += 1
        for run_days in runs:
            length = len(run_days)
            lengths.append(length)
            max_run = max(max_run, length)
            rows.append(
                _exc_row(
                    CHECK_GAP,
                    dataset="massive-stocks",
                    ticker=tk,
                    date=run_days[0].date().isoformat(),
                    key="gap_run",
                    detail=(
                        f"{length} consecutive missing XNYS session(s) "
                        f"starting {run_days[0].date()}"
                    ),
                )
            )
            if length >= _GAP_RUN_FAIL:
                long_runs.append((tk, run_days))

    hist = dict(sorted(Counter(lengths).items()))
    inventory = (
        f"runs>=3 histogram {hist}; max_run={max_run}; "
        f"{tickers_with_gaps} of {len(sample)} sampled ticker(s) have a gap run"
    )

    if not long_runs:
        return _result(CHECK_GAP, status=PASS, measured=inventory, rows=rows)

    if ctx.raw_day_tickers is None:
        # Qualifying runs exist but cannot be attributed (lake loss vs vendor
        # no-trade) without the raw seam: SKIPPED with the count, never a
        # silent pass or a sparsity-driven false FAIL.
        return _skipped(
            CHECK_GAP,
            f"{len(long_runs)} run(s) >= {_GAP_RUN_FAIL} sessions found but "
            "ctx.raw_day_tickers is None — cannot attribute lake loss vs vendor no-trade",
        )

    # Probe the longest (most barrier-dangerous) runs first: the WHOLE run
    # when it fits the per-run allotment, else stratified across it with
    # endpoints pinned, within the pre-declared overall probe cap. An absent
    # day file on a probed in-window session is itself a mirror-level defect.
    long_runs.sort(key=lambda item: len(item[1]), reverse=True)
    n_probes = 0
    n_losses = 0
    n_absent_files = 0
    n_full_runs = 0
    n_partial_runs = 0
    for tk, run_days in long_runs:
        room = _GAP_PROBE_TOTAL - n_probes
        if room <= 0:
            break
        probe_days = stratified_sample(run_days, _GAP_PROBE_DAYS_PER_RUN)
        if len(probe_days) > room:
            probe_days = probe_days[:room]
            n_partial_runs += 1
        else:
            n_full_runs += 1
        for day in probe_days:
            n_probes += 1
            raw_names = ctx.raw_day_tickers(day.date())
            if raw_names is None:
                n_absent_files += 1
                rows.append(
                    _exc_row(
                        CHECK_GAP,
                        dataset="massive-stocks",
                        ticker=tk,
                        date=day.date().isoformat(),
                        key="raw_day_file_absent",
                        detail=(
                            "raw mirror day file absent/unreadable on a probed in-window "
                            "XNYS session (mirror chartered gap-free) — mirror-level loss "
                            "is a defect, never an excuse for the derived gap it caused"
                        ),
                    )
                )
                continue
            if tk in raw_names:
                n_losses += 1
                rows.append(
                    _exc_row(
                        CHECK_GAP,
                        dataset="massive-stocks",
                        ticker=tk,
                        date=day.date().isoformat(),
                        key="raw_present_derived_missing",
                        detail=(
                            f"PROVABLE LOSS inside a {len(run_days)}-session missing run: raw "
                            "vendor day file carries this ticker but the derived table has no bar"
                        ),
                    )
                )

    status = FAIL if (n_losses or n_absent_files) else PASS
    measured = (
        f"{inventory}; {n_full_runs} fully + {n_partial_runs} partially probed of "
        f"{len(long_runs)} run(s) >= {_GAP_RUN_FAIL} ({n_probes} raw day file(s)); "
        f"{n_absent_files} absent day file(s); {n_losses} proven loss(es)"
    )
    detail = (
        f"{n_losses} proven lake loss(es) and {n_absent_files} absent day file(s) "
        f"inside missing runs >= {_GAP_RUN_FAIL} sessions"
        if (n_losses or n_absent_files)
        else ""
    )
    return _result(CHECK_GAP, status=status, measured=measured, rows=rows, detail=detail)


# ---------------------------------------------------------------------------
# check 3 — liquid_priced_computable
# ---------------------------------------------------------------------------
def _has_finite(series: pd.Series) -> bool:
    numeric = pd.to_numeric(series, errors="coerce")
    numeric = numeric[~numeric.isin([float("inf"), float("-inf")])]
    return bool(numeric.notna().any())


def _chain_alive_pool(
    ctx: AuditContext,
) -> tuple[list[str], int, int, bool, dict[str, set[tuple[int, int]]]]:
    """(eligible pool, n_excluded_out_of_window, n_excluded_index, restricted,
    per-ticker in-window chain-alive (yyyy, mm) months).

    H-8: the ``liquid_priced_computable`` denominator is restricted to names
    CHAIN-ALIVE in the audit window — >= 1 strikes/iv_surface manifest month
    with ``n_rows > 0`` overlapping ``[ctx.start, ctx.end]`` — and the
    pre-declared index-class names are excluded (their bars live in the
    separate indices lake). Both exclusions are counted by the caller in
    measured. The per-ticker alive months feed the no-bars raw-tape probe
    (run-3 SICP re-scope): probe sessions are drawn only from months the
    chain manifests attest the name alive. A manifest lacking the coverage
    columns cannot attest liveness; when NO manifest carries them the
    restriction is unavailable and the full pool is kept (``restricted=False``,
    disclosed in measured; the alive-month map is then empty, so a no-bars
    ticker keeps its FAIL — unattested liveness must not launder).
    """
    pool: set[str] = set()
    alive_months: dict[str, set[tuple[int, int]]] = {}
    coverage_available = False
    start_key = (ctx.start.year, ctx.start.month)
    end_key = (ctx.end.year, ctx.end.month)
    for manifest in (ctx.strikes_manifest, ctx.iv_surface_manifest):
        if manifest is None or "ticker" not in getattr(manifest, "columns", []):
            continue
        pool.update(str(t) for t in manifest["ticker"])
        if not {"yyyy", "mm", "n_rows"} <= set(manifest.columns):
            continue
        coverage_available = True
        for record in manifest.itertuples(index=False):
            month_key = (int(record.yyyy), int(record.mm))
            if int(record.n_rows) > 0 and start_key <= month_key <= end_key:
                alive_months.setdefault(str(record.ticker), set()).add(month_key)
    index_names = pool & set(_INDEX_CLASS_TICKERS)
    non_index = pool - index_names
    if coverage_available:
        eligible = sorted(non_index & set(alive_months))
        n_out_of_window = len(non_index) - len(eligible)
    else:
        eligible = sorted(non_index)
        n_out_of_window = 0
    return eligible, n_out_of_window, len(index_names), coverage_available, alive_months


def _probe_raw_tape(
    ctx: AuditContext,
    ticker: str,
    alive_months: set[tuple[int, int]],
    sessions: list[date],
) -> tuple[bool, str]:
    """(reclassify_as_vendor_tape_absent, note) for a no-bars chain-alive ticker.

    True ONLY when >= 1 probed raw SIP day file inside the ticker's
    chain-alive months was actually READ and NONE of the readable files
    carries the ticker: the name never printed on the SIP tape there — a
    vendor-universe boundary ``liquid_priced`` could never admit anyway (it
    has no SIP prices). The ticker present in ANY probed file is a provable
    ingestion hole (FAIL stands). Seam None, no probeable session, or every
    probed day file absent/unreadable keeps the FAIL — absence of evidence
    must not launder a missing-bars name.
    """
    if ctx.raw_day_tickers is None:
        return False, "raw_day_tickers seam is None — tape presence unverifiable, FAIL stands"
    if not alive_months:
        return False, (
            "no in-window chain-alive months attested — tape presence " "unverifiable, FAIL stands"
        )
    pool = [s for s in sessions if (s.year, s.month) in alive_months]
    if not pool:
        return False, (
            "no XNYS session inside the chain-alive months — tape presence "
            "unverifiable, FAIL stands"
        )
    probed = stratified_sample(pool, _TAPE_PROBE_SESSIONS)
    n_readable = 0
    for day in probed:
        raw_names = ctx.raw_day_tickers(day)
        if raw_names is None:
            continue  # an absent day file proves nothing either way
        n_readable += 1
        if ticker in raw_names:
            return False, (
                f"raw SIP day file {day.isoformat()} CARRIES {ticker} — provable "
                "ingestion hole (raw-present, derived-missing), FAIL stands"
            )
    if n_readable == 0:
        return False, (
            f"all {len(probed)} probed raw day file(s) absent/unreadable — tape "
            "presence unverifiable, FAIL stands"
        )
    return True, (
        f"absent from all {n_readable} readable of {len(probed)} probed raw SIP "
        f"day file(s) ({', '.join(d.isoformat() for d in probed)}) inside the "
        "chain-alive months — never on the SIP tape (vendor-universe boundary)"
    )


def _check_liquid_priced_computable(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_bars is None:
        return _skipped(CHECK_COMPUTABLE, "ctx.load_bars is None — cannot read close/volume")
    eligible, n_out_of_window, n_index, restricted, alive_months = _chain_alive_pool(ctx)
    if not eligible and not n_out_of_window and not n_index:
        return _skipped(CHECK_COMPUTABLE, "no manifest seam to source the ticker sample")
    if not eligible:
        return _skipped(
            CHECK_COMPUTABLE,
            f"no chain-alive-in-window names to sample ({n_out_of_window} out-of-window, "
            f"{n_index} index-class excluded)",
        )
    sample = stratified_sample(eligible, ctx.sample_tickers)

    rows: list[dict[str, str]] = []
    computable = 0
    n_vendor_absent = 0
    sessions: list[date] | None = None  # lazily fetched once, only if a probe is needed
    for tk in sample:
        panel = ctx.load_bars([tk], start=ctx.start, end=ctx.end)
        if panel is None or len(panel) == 0:
            if sessions is None:
                sessions = [
                    pd.Timestamp(s).date() for s in ctx.trading_sessions(ctx.start, ctx.end)
                ]
            reclassify, note = _probe_raw_tape(ctx, tk, alive_months.get(tk, set()), sessions)
            if reclassify:
                # Disclosed, never failed: the name has no SIP prices, so the
                # liquid_priced predicate could never admit it — a vendor-
                # universe boundary, excluded from the rate and counted.
                n_vendor_absent += 1
                rows.append(
                    _exc_row(
                        CHECK_COMPUTABLE,
                        dataset="massive-stocks",
                        ticker=tk,
                        key="vendor_tape_absent",
                        detail=f"no bars in window; {note}",
                    )
                )
                continue
            rows.append(
                _exc_row(
                    CHECK_COMPUTABLE,
                    dataset="massive-stocks",
                    ticker=tk,
                    key="not_computable",
                    detail=f"no bars in window — predicate uncomputable; {note}",
                )
            )
            continue
        missing = [c for c in ("close", "volume") if c not in panel.columns]
        if missing:
            rows.append(
                _exc_row(
                    CHECK_COMPUTABLE,
                    dataset="massive-stocks",
                    ticker=tk,
                    key="not_computable",
                    detail=f"missing column(s): {missing}",
                )
            )
            continue
        empties = [c for c in ("close", "volume") if not _has_finite(panel[c])]
        if empties:
            rows.append(
                _exc_row(
                    CHECK_COMPUTABLE,
                    dataset="massive-stocks",
                    ticker=tk,
                    key="not_computable",
                    detail=f"all-NaN/non-finite column(s): {empties}",
                )
            )
            continue
        computable += 1

    # Vendor-tape-absent names leave the denominator (they could never
    # satisfy liquid_priced — no SIP prices exist) but stay disclosed in
    # measured and as addressable 'vendor_tape_absent' exception rows.
    total = len(sample) - n_vendor_absent
    rate = computable / total if total else 1.0
    status = PASS if rate >= _COMPUTABLE_MIN_RATE else FAIL
    measured = (
        f"{computable}/{total} computable = {rate:.4f} over the chain-alive-in-window "
        f"sample; {n_out_of_window} out-of-window name(s) excluded; "
        f"{n_index} index-class name(s) excluded (separate indices lake); "
        f"{n_vendor_absent} vendor-tape-absent name(s) reclassified (raw-probed, "
        "never on the SIP tape; vendor-universe boundary, not failed)"
    )
    if not restricted:
        measured += "; window restriction unavailable (manifests lack coverage columns)"
    detail = (
        f"only {rate:.4f} of sampled chain-alive-in-window tickers carry finite close+volume"
        if status == FAIL
        else ""
    )
    return _result(CHECK_COMPUTABLE, status=status, measured=measured, rows=rows, detail=detail)


# ---------------------------------------------------------------------------
# check 4 — trial_manifest_integrity
# ---------------------------------------------------------------------------
def _check_trial_manifest_integrity(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    manifest = ctx.trial_manifest
    if manifest is None:
        return _skipped(CHECK_TRIAL, "ctx.trial_manifest is None — trial counter seam absent")

    rows: list[dict[str, str]] = []
    history = manifest.get("history")
    if "n" not in manifest:
        rows.append(_exc_row(CHECK_TRIAL, key="missing_key", detail="required key 'n' absent"))
    if not isinstance(history, list):
        rows.append(
            _exc_row(
                CHECK_TRIAL, key="missing_key", detail="required key 'history' absent or not a list"
            )
        )
        history = []

    n_raw = manifest.get("n")
    try:
        n = int(n_raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        n = None
        rows.append(
            _exc_row(CHECK_TRIAL, key="n_not_integer", detail=f"'n' is not an integer: {n_raw!r}")
        )

    if n is not None and n < 0:
        rows.append(
            _exc_row(CHECK_TRIAL, key="negative_n", detail=f"trial count n={n} is negative")
        )
    if n is not None and history and n < len(history):
        rows.append(
            _exc_row(
                CHECK_TRIAL,
                key="count_mismatch",
                detail=f"n={n} < {len(history)} recorded history entries",
            )
        )

    prev: int | None = None
    for i, entry in enumerate(history):
        cur = entry.get("n") if isinstance(entry, dict) else None
        if not isinstance(cur, int):
            rows.append(
                _exc_row(CHECK_TRIAL, key="entry_no_n", detail=f"history[{i}] has no integer 'n'")
            )
            continue
        if prev is not None and cur <= prev:
            rows.append(
                _exc_row(
                    CHECK_TRIAL,
                    key="non_monotonic",
                    detail=f"history[{i}] n={cur} not > previous {prev}",
                )
            )
        prev = cur

    status = FAIL if rows else PASS
    measured = f"n={n_raw!r}, entries={len(history)}, {len(rows)} violation(s)"
    return _result(CHECK_TRIAL, status=status, measured=measured, rows=rows)


# ---------------------------------------------------------------------------
# check 5 — cemetery_integrity
# ---------------------------------------------------------------------------
def _parseable_date(value: object) -> bool:
    text = str(value).strip()
    if not text:
        return True  # a BLANK moratorium is the sanctioned fail-safe "still dead" state
    try:
        date.fromisoformat(text[:10])
    except ValueError:
        return False
    return True


def _check_cemetery_integrity(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    cem = ctx.cemetery
    if cem is None:
        return _skipped(CHECK_CEMETERY, "ctx.cemetery is None — cemetery frame seam absent")

    rows: list[dict[str, str]] = []
    missing_cols = [c for c in _CEMETERY_REQUIRED if c not in cem.columns]
    for col in missing_cols:
        rows.append(
            _exc_row(
                CHECK_CEMETERY,
                dataset="cemetery",
                key="missing_column",
                detail=f"required cemetery_entry.v1 column absent: {col}",
            )
        )

    has_signal = "signal_id" in cem.columns
    has_retire = "retirement_date" in cem.columns
    has_moratorium = "moratorium_until_date" in cem.columns

    if has_signal:
        for pos, sig in enumerate(cem["signal_id"]):
            if sig is None or (isinstance(sig, float) and pd.isna(sig)) or str(sig).strip() == "":
                rows.append(
                    _exc_row(
                        CHECK_CEMETERY,
                        dataset="cemetery",
                        key="null_signal_id",
                        detail=f"row {pos} has a null/blank signal_id",
                    )
                )

    if has_signal and has_retire:
        seen: dict[tuple[str, str], int] = {}
        for sig, rdate in zip(cem["signal_id"], cem["retirement_date"], strict=False):
            dkey = (str(sig), str(rdate))
            seen[dkey] = seen.get(dkey, 0) + 1
            if seen[dkey] == 2:
                rows.append(
                    _exc_row(
                        CHECK_CEMETERY,
                        dataset="cemetery",
                        ticker=str(sig),
                        date=str(rdate),
                        key="duplicate",
                        detail="duplicate (signal_id, retirement_date) burial",
                    )
                )

    if has_moratorium:
        pairs = (
            zip(cem["signal_id"], cem["moratorium_until_date"], strict=False)
            if has_signal
            else ((None, v) for v in cem["moratorium_until_date"])
        )
        for sig, mor in pairs:
            if not _parseable_date(mor):
                rows.append(
                    _exc_row(
                        CHECK_CEMETERY,
                        dataset="cemetery",
                        ticker="" if sig is None else str(sig),
                        key="unparseable_moratorium",
                        detail=f"moratorium_until_date not ISO-parseable: {mor!r}",
                    )
                )

    status = FAIL if rows else PASS
    measured = f"{len(cem)} row(s); {len(missing_cols)} missing col(s); {len(rows)} violation(s)"
    return _result(CHECK_CEMETERY, status=status, measured=measured, rows=rows)


# ---------------------------------------------------------------------------
# check 6 — alias_registry_honored
# ---------------------------------------------------------------------------
def _check_alias_registry_honored(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    # The alias producer lives in the agents layer, ABOVE data in the LOCK-007
    # one-way import chain, so this module never reaches for it. The driver —
    # a script, outside the layer contract — folds the synthetic legacy row
    # _ALIAS_SYNTHETIC_ROW through the producer and injects the resulting
    # occupied keys as ctx.alias_fold_probe; this check only asserts the fold.
    probe = ctx.alias_fold_probe
    if probe is None:
        return _skipped(
            CHECK_ALIAS,
            "ctx.alias_fold_probe is None — the driver did not inject the alias fold "
            f"probe for the synthetic row {_ALIAS_SYNTHETIC_ROW}",
        )
    try:
        occupied = {tuple(key) for key in probe()}
    except Exception as exc:  # a probe that will not run is itself a fault
        rows = [
            _exc_row(
                CHECK_ALIAS,
                key="probe_error",
                detail=f"alias_fold_probe raised {type(exc).__name__}: {exc}",
            )
        ]
        return _result(
            CHECK_ALIAS,
            status=FAIL,
            measured="alias_fold_probe raised",
            rows=rows,
            detail="the driver-injected alias fold probe could not produce the occupied keys",
        )

    rows: list[dict[str, str]] = []
    if _ALIAS_EXPECTED_KEY not in occupied:
        rows.append(
            _exc_row(
                CHECK_ALIAS,
                dataset="iv_surface",
                key="missing_canonical",
                detail=f"synthetic cores row did not fold to {_ALIAS_EXPECTED_KEY}",
            )
        )
    raw_keys = sorted(k for k in occupied if k[:1] == (_ALIAS_RAW_DATASET,))
    if raw_keys:
        rows.append(
            _exc_row(
                CHECK_ALIAS,
                dataset=_ALIAS_RAW_DATASET,
                key="raw_key_present",
                detail=f"raw cores key(s) {raw_keys} occupied (alias not applied)",
            )
        )
    extras = sorted(k for k in occupied if k != _ALIAS_EXPECTED_KEY)
    if occupied != {_ALIAS_EXPECTED_KEY}:
        rows.append(
            _exc_row(
                CHECK_ALIAS,
                key="fold_not_exact",
                detail=f"occupied fold {sorted(occupied)} != {{{_ALIAS_EXPECTED_KEY}}} (extras {extras})",
            )
        )

    status = FAIL if rows else PASS
    measured = f"occupied={sorted(occupied)}"
    detail = "the P1.4 alias fold is not honored at audit time" if rows else ""
    return _result(CHECK_ALIAS, status=status, measured=measured, rows=rows, detail=detail)


# ---------------------------------------------------------------------------
# driver entry point
# ---------------------------------------------------------------------------
def run(ctx: AuditContext) -> DimensionResult:
    """Run all six d6 AFML-fitness checks against the context seams."""
    checks: list[CheckResult] = []
    frames: list[pd.DataFrame] = []
    for check in (
        _check_event_time_hygiene,
        _check_barrier_gap_inventory,
        _check_liquid_priced_computable,
        _check_trial_manifest_integrity,
        _check_cemetery_integrity,
        _check_alias_registry_honored,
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
