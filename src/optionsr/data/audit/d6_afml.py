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

Every seam is injected via :class:`~optionsr.data.audit.types.AuditContext`; a
``None`` seam yields a SKIPPED check carrying its reason in ``detail`` — never a
raise, never a silent pass (types.py contract). Every violating row/day lands in
the exceptions frame so it is addressable, not summarized away.
"""

from __future__ import annotations

import importlib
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
#: barrier by half, so it escalates the report-only inventory to a FAIL.
_GAP_RUN_FAIL: int = 10
#: Fraction of sampled tickers whose bars must carry finite close+volume for the
#: Charter §6.1 ``liquid_priced`` predicate to be computable universe-wide.
_COMPUTABLE_MIN_RATE: float = 0.99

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

#: The synthetic P1.4 registry row the alias check folds — a raw ``cores`` ATM-IV
#: trigger that MUST resolve to its canonical iv_surface twin (op ">=" -> "gt").
_ALIAS_SYNTHETIC_ROW: dict[str, str] = {
    "dataset": "cores",
    "trigger_column": "atm_iv_30d",
    "trigger_op": ">=",
}
_ALIAS_EXPECTED_KEY: tuple[str, str, str] = ("iv_surface", "atm_iv_30d", "gt")
_ALIAS_FORBIDDEN_RAW_KEY: tuple[str, str, str] = ("cores", "atm_iv_30d", "gt")

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id=CHECK_HYGIENE,
        description="event-time hygiene violations across sampled bars/strikes/iv_surface frames",
        value="0",
        rationale=(
            "triple-barrier labelling and CPCV positional purging (cpcv.py:110-124) assume a "
            "strictly-sorted, unique, tz-naive calendar-date event index; a tz-aware, unsorted, "
            "duplicated or intraday-timestamped key silently corrupts the embargo geometry"
        ),
    ),
    Threshold(
        check_id=CHECK_GAP,
        description="max interior missing-XNYS-session run per sampled ticker (report-only inventory)",
        value=f"< {_GAP_RUN_FAIL} sessions (>= {_GAP_RUN_FAIL} => FAIL)",
        rationale=(
            "an interior run of missing sessions shortens a horizon-counted barrier without "
            "changing the bar count; a run >= 10 can halve a 20-bar vertical barrier, so it "
            "escalates from inventory to FAIL while shorter runs are reported for the record"
        ),
    ),
    Threshold(
        check_id=CHECK_COMPUTABLE,
        description="fraction of sampled tickers whose bars carry finite close+volume",
        value=f">= {_COMPUTABLE_MIN_RATE}",
        rationale=(
            "the Charter §6.1 liquid_priced predicate needs a finite close and volume per name; "
            "a partition with a missing/all-NaN close or volume makes the predicate uncomputable"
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
            "re-admitted as a 'new' trigger"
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
    """Sorted, de-duplicated ticker sample from a manifest frame (empty if absent)."""
    if manifest is None or "ticker" not in getattr(manifest, "columns", []):
        return []
    return sorted({str(t) for t in manifest["ticker"]})[:n]


def _union_sample(ctx: AuditContext) -> list[str]:
    """Union ticker sample across the strikes + iv_surface manifests."""
    pool: set[str] = set()
    for manifest in (ctx.strikes_manifest, ctx.iv_surface_manifest):
        if manifest is not None and "ticker" in getattr(manifest, "columns", []):
            pool.update(str(t) for t in manifest["ticker"])
    return sorted(pool)[: ctx.sample_tickers]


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
                detail="trade_date is not sorted ascending (CPCV group ordering assumes it)",
            )
        )
    if not ts.is_unique:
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
) -> list[tuple[pd.Timestamp, int]]:
    """(run_start, length) for every maximal missing run of length >= _GAP_RUN_MIN."""
    runs: list[tuple[pd.Timestamp, int]] = []
    run = 0
    run_start: pd.Timestamp | None = None
    for s in interior:
        if s not in present:
            if run == 0:
                run_start = s
            run += 1
        else:
            if run >= _GAP_RUN_MIN and run_start is not None:
                runs.append((run_start, run))
            run = 0
    if run >= _GAP_RUN_MIN and run_start is not None:
        runs.append((run_start, run))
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
    for tk in sample:
        present = _ticker_bar_dates(ctx.load_bars([tk], start=ctx.start, end=ctx.end), tk)
        if not present:
            continue  # a ticker with no bars has no interior [first,last] to inventory
        first, last = min(present), max(present)
        interior = [s for s in sessions if first <= s <= last]
        runs = _interior_missing_runs(interior, present)
        if runs:
            tickers_with_gaps += 1
        for run_start, length in runs:
            lengths.append(length)
            max_run = max(max_run, length)
            rows.append(
                _exc_row(
                    CHECK_GAP,
                    dataset="massive-stocks",
                    ticker=tk,
                    date=run_start.date().isoformat(),
                    key="gap_run",
                    detail=f"{length} consecutive missing XNYS session(s) starting {run_start.date()}",
                )
            )

    hist = dict(sorted(Counter(lengths).items()))
    status = FAIL if max_run >= _GAP_RUN_FAIL else PASS
    measured = (
        f"runs>=3 histogram {hist}; max_run={max_run}; "
        f"{tickers_with_gaps} of {len(sample)} sampled ticker(s) have a gap run"
    )
    detail = (
        f"a single interior run of {max_run} sessions can shorten a horizon barrier"
        if (max_run >= _GAP_RUN_FAIL)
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


def _check_liquid_priced_computable(ctx: AuditContext) -> tuple[CheckResult, pd.DataFrame]:
    if ctx.load_bars is None:
        return _skipped(CHECK_COMPUTABLE, "ctx.load_bars is None — cannot read close/volume")
    sample = _union_sample(ctx)
    if not sample:
        return _skipped(CHECK_COMPUTABLE, "no manifest seam to source the ticker sample")

    rows: list[dict[str, str]] = []
    computable = 0
    for tk in sample:
        panel = ctx.load_bars([tk], start=ctx.start, end=ctx.end)
        if panel is None or len(panel) == 0:
            rows.append(
                _exc_row(
                    CHECK_COMPUTABLE,
                    dataset="massive-stocks",
                    ticker=tk,
                    key="not_computable",
                    detail="no bars in window — predicate uncomputable",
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

    total = len(sample)
    rate = computable / total if total else 1.0
    status = PASS if rate >= _COMPUTABLE_MIN_RATE else FAIL
    measured = f"{computable}/{total} computable = {rate:.4f}"
    detail = (
        f"only {rate:.4f} of sampled tickers carry finite close+volume" if status == FAIL else ""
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
    # Reflective, credential-free invariant check — no ctx seam. The producer
    # lives in the agents layer (above data in the layered import contract), so
    # it is reached dynamically to avoid a static cross-layer edge; a failed
    # import is a SKIP, never a raise.
    try:
        gh = importlib.import_module("optionsr.agents.research.generated_hypothesis")
        occupied = gh.occupied_column_keys((), generated_registry=[dict(_ALIAS_SYNTHETIC_ROW)])
    except Exception as exc:
        return _skipped(CHECK_ALIAS, f"alias producer unavailable: {type(exc).__name__}: {exc}")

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
    if _ALIAS_FORBIDDEN_RAW_KEY in occupied:
        rows.append(
            _exc_row(
                CHECK_ALIAS,
                dataset="cores",
                key="raw_key_present",
                detail=f"raw cores key {_ALIAS_FORBIDDEN_RAW_KEY} occupied (alias not applied)",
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
