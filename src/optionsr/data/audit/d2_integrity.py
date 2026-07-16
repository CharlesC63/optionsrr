"""d2_integrity — keys / schema conformance (P1.5.2).

The integrity dimension asserts that the lake's *keys* and *shapes* hold:
primary-key uniqueness on the strikes chain (the SPXW/SPX collision class),
PK uniqueness on the Massive bars panel, column/dtype conformance of the
sampled frames against the pinned lake contracts (ORATS ``schemas._STRIKES`` /
``schemas._IV_SURFACE``; Massive ``massive_bars.schemas`` ``BARS_SCHEMA`` /
``BAR_VALUE_COLUMNS``), and non-null identity columns on every sampled frame.
Every seam is optional: a ``None`` seam yields a SKIPPED check with the
reason, never a raise and never a silent pass.

The dtype families below are pinned constants (declared before the run) and a
module-load drift guard fails loud if their column sets ever diverge from the
authoritative registry — the same single-source-of-truth doctrine the O-0
schema contract enforces on the transcoder.
"""

from __future__ import annotations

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
    exceptions_frame,
    stratified_sample,
)
from optionsr.ingest.massive_bars.schemas import BAR_VALUE_COLUMNS
from optionsr.ingest.orats.schemas import get_schema

DIMENSION: str = "d2_integrity"
TITLE: str = "Integrity / keys / schema conformance"

# --- pinned lake contract (families, not exact dtypes) ---------------------
# "str" = object/string, "float" = floating, "numeric" = any int/float. The
# families are deliberately looser than schemas.py's exact int64/float64/object
# pins: open_interest/volume are int64 on disk but numeric is the honest gate.
_STRIKES_DTYPE_FAMILIES: dict[str, str] = {
    "trade_date": "str",
    "ticker": "str",
    "expir_date": "str",
    "option_type": "str",
    "strike": "float",
    "bid": "float",
    "ask": "float",
    "mid_iv": "float",
    "delta": "float",
    "gamma": "float",
    "theta": "float",
    "vega": "float",
    "open_interest": "numeric",
    "volume": "numeric",
}

# Presence-only for iv_surface: the derivation is in flight (P1.3), so a
# missing column is a hard gate while dtype conformance is deferred.
_IV_SURFACE_REQUIRED: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "atm_iv_30d",
    "atm_iv_60d",
    "atm_iv_90d",
    "skew_30d",
    "term_slope_30_90",
    "iv_pctile_1y",
    "n_expiries_used_30d",
    "atm_support_30d",
)

# Bars reader surface (massive_bars.schemas BARS_SCHEMA as exposed to readers
# via BAR_VALUE_COLUMNS; trade_date/ticker arrive as the panel index and are
# checked for presence after index promotion). OHLC + volume are the float
# family — volume is float64 BY DESIGN (the recent-era flat files report
# fractional share volume, e.g. 3021599.511468), so an int volume is a FAIL,
# not a family relaxation: it means a different writer produced the partition.
# transactions/window_start_ns are numeric.
_BARS_DTYPE_FAMILIES: dict[str, str] = {
    "open": "float",
    "high": "float",
    "low": "float",
    "close": "float",
    "volume": "float",
    "transactions": "numeric",
    "window_start_ns": "numeric",
}

_STRIKES_PK: tuple[str, ...] = ("trade_date", "ticker", "expir_date", "strike", "option_type")
_BARS_PK: tuple[str, ...] = ("trade_date", "ticker")
_IDENTITY: tuple[str, ...] = ("trade_date", "ticker")

#: Raw day files probed for bars namespace collisions (first / middle / last
#: in-window XNYS session — pre-declared, endpoints pinned).
_NAMESPACE_SAMPLE_DAYS: int = 3


THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        check_id="strikes_pk_uniqueness",
        description="Duplicate (trade_date,ticker,expir_date,strike,option_type) rows "
        "in sampled strikes partitions",
        value="0",
        rationale="PK must be unique; the SPXW/SPX collision produced duplicate "
        "expiry-strike keys — zero tolerance keeps the chain addressable.",
    ),
    Threshold(
        check_id="bars_pk_uniqueness",
        description="Duplicate (trade_date,ticker) rows in the sampled Massive bars panel",
        value="0",
        rationale="One bar per ticker per session; a duplicate signals a "
        "partition-concat or survivorship-merge defect.",
    ),
    Threshold(
        check_id="schema_conformance_bars",
        description="Sampled Massive bars panel vs pinned reader contract "
        "(massive_bars.schemas BARS_SCHEMA / BAR_VALUE_COLUMNS): value columns present, "
        "(trade_date,ticker) identity present after index promotion, dtype family match",
        value="0 column/dtype violations",
        rationale="volume is float64 BY DESIGN — the recent-era flat files report "
        "fractional share volume, so an int volume FAILS: it means a different writer "
        "produced the partition. OHLC are float; transactions/window_start_ns numeric.",
    ),
    Threshold(
        check_id="schema_conformance_strikes",
        description="Sampled strikes frame vs pinned lake contract (schemas._STRIKES): "
        "required columns present and dtype family match",
        value="0 column/dtype violations",
        rationale="Column or dtype drift silently corrupts downstream pricing; the "
        "str/float/numeric families track the O-0 pinned parquet contract.",
    ),
    Threshold(
        check_id="schema_conformance_iv_surface",
        description="Sampled iv_surface frame vs pinned lake contract (schemas._IV_SURFACE): "
        "required columns present",
        value="0 missing required columns",
        rationale="Presence-only — the derivation is in flight (P1.3); a missing "
        "column is a hard gate, dtype conformance is deferred until it stabilises.",
    ),
    Threshold(
        check_id="identity_nonnull",
        description="Null rate of trade_date and ticker across every sampled frame",
        value="0",
        rationale="trade_date+ticker are the join keys for every downstream merge; "
        "a null identity value orphans the row.",
    ),
    Threshold(
        check_id="bars_namespace_collisions",
        description=(
            "distinct INGESTIBLE (all-uppercase) verbatim SIP tickers folding to one "
            f"safe_ticker by-ticker key across {_NAMESPACE_SAMPLE_DAYS} sampled raw day files ="
        ),
        value="0 collisions",
        rationale=(
            "the SIP encodes preferred/rights/sibling share classes with lowercase "
            "marker chars in otherwise-uppercase tickers (CpK = Citigroup pref K, "
            "PLMr = rights); safe_ticker's .upper() used to fold them onto real common "
            "tickers (CPK = Chesapeake Utilities) and the by-ticker ingest's "
            "keep='last' date-dedup silently INTERLEAVED two instruments in one "
            "series — machine-proven 2026-07-15 on the lake's CPK/2023 partition. "
            "Operator decision D-1 (2026-07-15, P15_RUN2_TRIAGE.md) chose "
            "marker-exclusion re-derivation: is_equity_lake_ticker drops marker names "
            "at the ingest seam, so this check now verifies the INGESTED namespace — "
            "marker names are counted in measured as excluded by the D-1 ingest "
            "contract, and only ingestible (all-uppercase) verbatim names participate "
            "in the fold-collision test. Two ingestible names folding together (e.g. "
            "a future slash-mapping collision) is still a zero-tolerance FAIL. Absent "
            "day files on probed sessions FAIL (mirror defect)."
        ),
    ),
)

_TH: dict[str, Threshold] = {t.check_id: t for t in THRESHOLDS}


def _assert_pins_match_registry() -> None:
    """Fail loud at import if a pinned column set drifts from its schema registry.

    ORATS pins check against ``orats.schemas``; the bars pin checks against
    ``massive_bars.schemas.BAR_VALUE_COLUMNS`` (the reader-exposed surface).
    """
    pairs = (
        ("strikes", set(_STRIKES_DTYPE_FAMILIES)),
        ("iv_surface", set(_IV_SURFACE_REQUIRED)),
    )
    for source, pinned in pairs:
        registry = set(get_schema(source).required_columns)
        if pinned != registry:
            raise RuntimeError(
                f"d2_integrity pinned required columns for {source!r} drifted from "
                f"schemas.py (pinned-only={pinned - registry}, registry-only={registry - pinned})"
            )
    bars_pinned = set(_BARS_DTYPE_FAMILIES)
    bars_registry = set(BAR_VALUE_COLUMNS)
    if bars_pinned != bars_registry:
        raise RuntimeError(
            "d2_integrity pinned bars dtype families drifted from "
            "massive_bars.schemas.BAR_VALUE_COLUMNS "
            f"(pinned-only={bars_pinned - bars_registry}, "
            f"registry-only={bars_registry - bars_pinned})"
        )


_assert_pins_match_registry()


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _sample_partitions(
    manifest: pd.DataFrame | None, n_tickers: int
) -> list[tuple[str, date, date]]:
    """One (ticker, month-window) partition per sampled ticker, deterministically.

    Takes the first ``n_tickers`` distinct tickers (sorted) from the coverage
    manifest and, for each, its earliest ``yyyy/mm`` month as the load window.
    """
    if manifest is None or manifest.empty:
        return []
    if not {"ticker", "yyyy", "mm"} <= set(manifest.columns):
        return []
    out: list[tuple[str, date, date]] = []
    ordered = manifest.sort_values(["ticker", "yyyy", "mm"])
    for ticker, grp in ordered.groupby("ticker", sort=True):
        if len(out) >= n_tickers:
            break
        first = grp.iloc[0]
        period = pd.Period(year=int(first["yyyy"]), month=int(first["mm"]), freq="M")
        out.append((str(ticker), period.start_time.date(), period.end_time.date()))
    return out


def _with_identity(df: pd.DataFrame) -> pd.DataFrame:
    """Promote trade_date/ticker index levels to columns (bars arrive as a panel)."""
    names = [n for n in (df.index.names or []) if n is not None]
    to_reset = [n for n in names if n in _IDENTITY and n not in df.columns]
    if to_reset:
        return df.reset_index(level=to_reset)
    return df


def _dtype_ok(series: pd.Series, family: str) -> bool:
    dt = series.dtype
    if family == "str":
        return pd.api.types.is_object_dtype(dt) or isinstance(dt, pd.StringDtype)
    if family == "float":
        return pd.api.types.is_float_dtype(dt)
    if family == "numeric":
        return pd.api.types.is_numeric_dtype(dt)
    return False


def _pk_exceptions(
    df: pd.DataFrame, pk_cols: tuple[str, ...], dataset: str, check_id: str
) -> tuple[int, list[dict[str, object]]]:
    """Return (n_duplicate_rows, one-exception-row-per-duplicate-key)."""
    if not set(pk_cols) <= set(df.columns):
        return 0, []
    cols = list(pk_cols)
    dup_mask = df.duplicated(subset=cols, keep=False)
    if not dup_mask.any():
        return 0, []
    dup = df.loc[dup_mask, cols]
    rows: list[dict[str, object]] = []
    for key_vals, grp in dup.groupby(cols, sort=True):
        values = key_vals if isinstance(key_vals, tuple) else (key_vals,)
        keyed = dict(zip(cols, values, strict=False))
        rows.append(
            {
                "dimension": DIMENSION,
                "check_id": check_id,
                "dataset": dataset,
                "ticker": keyed.get("ticker", ""),
                "date": keyed.get("trade_date", ""),
                "key": " | ".join(f"{k}={v}" for k, v in keyed.items()),
                "detail": f"{len(grp)} rows share this primary key",
            }
        )
    return int(dup_mask.sum()), rows


def _schema_exceptions(
    ticker: str, df: pd.DataFrame, families: dict[str, str], check_id: str, dataset: str
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for col, family in families.items():
        if col not in df.columns:
            rows.append(_schema_row(ticker, col, "required column absent", check_id, dataset))
        elif not _dtype_ok(df[col], family):
            rows.append(
                _schema_row(
                    ticker, col, f"dtype {df[col].dtype} not in {family} family", check_id, dataset
                )
            )
    return rows


def _presence_exceptions(
    ticker: str, df: pd.DataFrame, required: tuple[str, ...], check_id: str, dataset: str
) -> list[dict[str, object]]:
    return [
        _schema_row(ticker, col, "required column absent", check_id, dataset)
        for col in required
        if col not in df.columns
    ]


def _schema_row(
    ticker: str, col: str, detail: str, check_id: str, dataset: str
) -> dict[str, object]:
    return {
        "dimension": DIMENSION,
        "check_id": check_id,
        "dataset": dataset,
        "ticker": ticker,
        "date": "",
        "key": col,
        "detail": detail,
    }


def _identity_exceptions(
    dataset: str, ticker: str, df: pd.DataFrame
) -> tuple[float, dict[str, object] | None]:
    """Return (max identity null rate for this frame, one exception row or None)."""
    n = len(df)
    detail_bits: list[str] = []
    max_rate = 0.0
    for col in _IDENTITY:
        if col not in df.columns:
            detail_bits.append(f"{col}: absent")
            max_rate = 1.0
            continue
        n_null = int(df[col].isna().sum())
        if n_null:
            detail_bits.append(f"{col}: {n_null}/{n} null")
            max_rate = max(max_rate, (n_null / n) if n else 1.0)
    if not detail_bits:
        return 0.0, None
    return max_rate, {
        "dimension": DIMENSION,
        "check_id": "identity_nonnull",
        "dataset": dataset,
        "ticker": ticker,
        "date": "",
        "key": "trade_date,ticker",
        "detail": "; ".join(detail_bits),
    }


def _namespace_collision_check(ctx: AuditContext) -> tuple[CheckResult, list[dict[str, object]]]:
    """Distinct INGESTIBLE verbatim SIP names folding onto one by-ticker key.

    D-1 re-scope (operator decision 2026-07-15, P15_RUN2_TRIAGE.md): lowercase
    marker names are excluded from the by-ticker lake at the ingest seam
    (``paths.is_equity_lake_ticker``), so they no longer participate in the
    fold-collision test — they are counted in measured as excluded by the D-1
    ingest contract. Two ingestible (all-uppercase) verbatim names folding to
    one key (e.g. a future slash-mapping collision) is still a FAIL.
    """
    check_id = "bars_namespace_collisions"
    if ctx.raw_day_verbatim_tickers is None:
        return _skip(check_id, "ctx.raw_day_verbatim_tickers seam is None"), []
    sessions = list(ctx.trading_sessions(ctx.start, ctx.end))
    if not sessions:
        return _skip(check_id, "no in-window trading sessions to sample"), []
    sampled_days = stratified_sample(sessions, _NAMESPACE_SAMPLE_DAYS)

    from optionsr.ingest.massive_bars.paths import is_equity_lake_ticker, safe_ticker

    rows: list[dict[str, object]] = []
    n_collisions = 0
    n_absent = 0
    n_marker_excluded = 0
    for day in sampled_days:
        verbatim = ctx.raw_day_verbatim_tickers(day)
        if verbatim is None:
            n_absent += 1
            rows.append(
                {
                    "dimension": DIMENSION,
                    "check_id": check_id,
                    "dataset": "massive-stocks",
                    "date": day.isoformat(),
                    "key": "raw_day_file_absent",
                    "detail": (
                        "raw mirror day file absent/unreadable on a probed in-window "
                        "XNYS session (mirror chartered gap-free)"
                    ),
                }
            )
            continue
        ingestible = [name for name in verbatim if is_equity_lake_ticker(name)]
        n_marker_excluded += len(verbatim) - len(ingestible)
        folds: dict[str, list[str]] = {}
        for name in ingestible:
            folds.setdefault(safe_ticker(name), []).append(name)
        for folded, names in sorted(folds.items()):
            if len(names) > 1:
                n_collisions += 1
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": check_id,
                        "dataset": "massive-stocks",
                        "ticker": folded,
                        "date": day.isoformat(),
                        "key": "namespace_collision",
                        "detail": (
                            f"distinct INGESTIBLE SIP instruments {sorted(names)} fold to "
                            f"one by-ticker key {folded!r} — the ingest's keep='last' dedup "
                            "interleaves their bars in a single series (not repairable by "
                            "the D-1 marker exclusion)"
                        ),
                    }
                )
    return (
        CheckResult(
            check_id=check_id,
            status=PASS if not rows else FAIL,
            threshold=_TH[check_id].value,
            measured=(
                f"{n_collisions} ingestible-namespace collision(s), {n_marker_excluded} "
                "marker name(s) excluded by the D-1 ingest contract, and "
                f"{n_absent} absent day file(s) across {len(sampled_days)} sampled "
                "raw day file(s)"
            ),
            detail=""
            if not rows
            else f"{n_collisions} merged-instrument key(s); {n_absent} absent day file(s)",
            n_exceptions=len(rows),
        ),
        rows,
    )


def _skip(check_id: str, reason: str) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        status=SKIPPED,
        threshold=_TH[check_id].value,
        measured="not evaluated",
        detail=reason,
    )


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------
def run(ctx: AuditContext) -> DimensionResult:
    checks: list[CheckResult] = []
    all_exceptions: list[dict[str, object]] = []
    # (dataset, ticker, frame) collected for the cross-dataset identity check.
    identity_frames: list[tuple[str, str, pd.DataFrame]] = []

    sampled = _sample_partitions(ctx.strikes_manifest, ctx.sample_tickers)

    # --- load strikes partitions once (shared by pk + schema + identity) -----
    strikes_frames: list[tuple[str, pd.DataFrame]] = []
    if ctx.load_iv is not None:
        for ticker, w_start, w_end in sampled:
            df = ctx.load_iv(ticker, "strikes", start=w_start, end=w_end)
            if df is not None and not df.empty:
                frame = _with_identity(df)
                strikes_frames.append((ticker, frame))
                identity_frames.append(("strikes", ticker, frame))

    # --- check 1: strikes PK uniqueness --------------------------------------
    if ctx.load_iv is None:
        checks.append(_skip("strikes_pk_uniqueness", "ctx.load_iv seam is None"))
    elif not sampled:
        checks.append(_skip("strikes_pk_uniqueness", "no strikes_manifest to sample partitions"))
    elif not strikes_frames:
        checks.append(_skip("strikes_pk_uniqueness", "sampled strikes partitions returned no rows"))
    else:
        n_dups = 0
        exc: list[dict[str, object]] = []
        for _, frame in strikes_frames:
            d, rows = _pk_exceptions(frame, _STRIKES_PK, "strikes", "strikes_pk_uniqueness")
            n_dups += d
            exc.extend(rows)
        all_exceptions.extend(exc)
        checks.append(
            CheckResult(
                check_id="strikes_pk_uniqueness",
                status=PASS if n_dups == 0 else FAIL,
                threshold=_TH["strikes_pk_uniqueness"].value,
                measured=f"{n_dups} duplicate PK rows across {len(strikes_frames)} "
                f"sampled strikes partition(s)",
                detail="" if n_dups == 0 else f"{len(exc)} duplicate key(s) in exceptions",
                n_exceptions=len(exc),
            )
        )

    # --- check 2: bars PK uniqueness -----------------------------------------
    bars_tickers = [t for t, _, _ in sampled]
    bars_panel: pd.DataFrame | None = None
    if ctx.load_bars is not None and bars_tickers:
        bars_panel = ctx.load_bars(bars_tickers, start=ctx.start, end=ctx.end)
        if bars_panel is not None and not bars_panel.empty:
            bars_panel = _with_identity(bars_panel)
            identity_frames.append(("bars", "*", bars_panel))

    if ctx.load_bars is None:
        checks.append(_skip("bars_pk_uniqueness", "ctx.load_bars seam is None"))
    elif not bars_tickers:
        checks.append(
            _skip("bars_pk_uniqueness", "no manifest-derived tickers to sample the bars panel")
        )
    elif bars_panel is None or bars_panel.empty:
        checks.append(_skip("bars_pk_uniqueness", "sampled bars panel returned no rows"))
    else:
        n_dups, exc = _pk_exceptions(bars_panel, _BARS_PK, "bars", "bars_pk_uniqueness")
        all_exceptions.extend(exc)
        checks.append(
            CheckResult(
                check_id="bars_pk_uniqueness",
                status=PASS if n_dups == 0 else FAIL,
                threshold=_TH["bars_pk_uniqueness"].value,
                measured=f"{n_dups} duplicate (trade_date,ticker) rows across "
                f"{len(bars_tickers)} sampled ticker(s)",
                detail="" if n_dups == 0 else f"{len(exc)} duplicate key(s) in exceptions",
                n_exceptions=len(exc),
            )
        )

    # --- check 3: bars schema conformance -------------------------------------
    if ctx.load_bars is None:
        checks.append(_skip("schema_conformance_bars", "ctx.load_bars seam is None"))
    elif not bars_tickers:
        checks.append(
            _skip(
                "schema_conformance_bars",
                "no manifest-derived tickers to sample the bars panel",
            )
        )
    elif bars_panel is None or bars_panel.empty:
        checks.append(_skip("schema_conformance_bars", "sampled bars panel returned no rows"))
    else:
        exc = _presence_exceptions("*", bars_panel, _IDENTITY, "schema_conformance_bars", "bars")
        exc.extend(
            _schema_exceptions(
                "*", bars_panel, _BARS_DTYPE_FAMILIES, "schema_conformance_bars", "bars"
            )
        )
        all_exceptions.extend(exc)
        checks.append(
            CheckResult(
                check_id="schema_conformance_bars",
                status=PASS if not exc else FAIL,
                threshold=_TH["schema_conformance_bars"].value,
                measured=f"{len(exc)} column/dtype violation(s) across "
                f"{len(bars_tickers)} sampled ticker(s)",
                detail="" if not exc else f"{len(exc)} (ticker,column) violation(s) in exceptions",
                n_exceptions=len(exc),
            )
        )

    # --- check 4: strikes schema conformance ---------------------------------
    if ctx.load_iv is None:
        checks.append(_skip("schema_conformance_strikes", "ctx.load_iv seam is None"))
    elif not sampled:
        checks.append(
            _skip("schema_conformance_strikes", "no strikes_manifest to sample partitions")
        )
    elif not strikes_frames:
        checks.append(
            _skip("schema_conformance_strikes", "sampled strikes partitions returned no rows")
        )
    else:
        exc = []
        for ticker, frame in strikes_frames:
            exc.extend(
                _schema_exceptions(
                    ticker,
                    frame,
                    _STRIKES_DTYPE_FAMILIES,
                    "schema_conformance_strikes",
                    "strikes",
                )
            )
        all_exceptions.extend(exc)
        checks.append(
            CheckResult(
                check_id="schema_conformance_strikes",
                status=PASS if not exc else FAIL,
                threshold=_TH["schema_conformance_strikes"].value,
                measured=f"{len(exc)} column/dtype violation(s) across "
                f"{len(strikes_frames)} sampled partition(s)",
                detail="" if not exc else f"{len(exc)} (ticker,column) violation(s) in exceptions",
                n_exceptions=len(exc),
            )
        )

    # --- check 5: iv_surface schema conformance (presence-only) --------------
    iv_source = (
        ctx.iv_surface_manifest if ctx.iv_surface_manifest is not None else ctx.strikes_manifest
    )
    iv_sampled = _sample_partitions(iv_source, ctx.sample_tickers)
    iv_frames: list[tuple[str, pd.DataFrame]] = []
    if ctx.load_iv is not None:
        for ticker, w_start, w_end in iv_sampled:
            df = ctx.load_iv(ticker, "iv_surface", start=w_start, end=w_end)
            if df is not None and not df.empty:
                frame = _with_identity(df)
                iv_frames.append((ticker, frame))
                identity_frames.append(("iv_surface", ticker, frame))

    if ctx.load_iv is None:
        checks.append(_skip("schema_conformance_iv_surface", "ctx.load_iv seam is None"))
    elif not iv_frames:
        checks.append(
            _skip(
                "schema_conformance_iv_surface",
                "iv_surface load returned nothing (derivation in flight)",
            )
        )
    else:
        exc = []
        for ticker, frame in iv_frames:
            exc.extend(
                _presence_exceptions(
                    ticker,
                    frame,
                    _IV_SURFACE_REQUIRED,
                    "schema_conformance_iv_surface",
                    "iv_surface",
                )
            )
        all_exceptions.extend(exc)
        checks.append(
            CheckResult(
                check_id="schema_conformance_iv_surface",
                status=PASS if not exc else FAIL,
                threshold=_TH["schema_conformance_iv_surface"].value,
                measured=f"{len(exc)} missing required column(s) across "
                f"{len(iv_frames)} sampled partition(s)",
                detail="" if not exc else f"{len(exc)} (ticker,column) violation(s) in exceptions",
                n_exceptions=len(exc),
            )
        )

    # --- check 6: identity non-null across every sampled frame ---------------
    if not identity_frames:
        checks.append(_skip("identity_nonnull", "no sampled frames available on any seam"))
    else:
        max_rate = 0.0
        exc = []
        for dataset, ticker, frame in identity_frames:
            rate, row = _identity_exceptions(dataset, ticker, frame)
            max_rate = max(max_rate, rate)
            if row is not None:
                exc.append(row)
        all_exceptions.extend(exc)
        checks.append(
            CheckResult(
                check_id="identity_nonnull",
                status=PASS if max_rate == 0.0 else FAIL,
                threshold=_TH["identity_nonnull"].value,
                measured=f"max identity null rate {max_rate:.4f} across "
                f"{len(identity_frames)} sampled frame(s)",
                detail=""
                if max_rate == 0.0
                else f"{len(exc)} (dataset,ticker) frame(s) with nulls",
                n_exceptions=len(exc),
            )
        )

    # --- check 7: bars namespace collisions (the SPXW-collision class) -------
    collision_check, collision_rows = _namespace_collision_check(ctx)
    checks.append(collision_check)
    all_exceptions.extend(collision_rows)

    return DimensionResult(
        dimension=DIMENSION,
        title=TITLE,
        checks=tuple(checks),
        exceptions=exceptions_frame(all_exceptions),
    )
