"""d4_validity — value validity (P1.5 directive P1.5.4).

Row-level sanity of the sampled ``strikes`` (option chain) and Massive ``bars``
frames: quotes uncrossed and non-negative, prices/counts non-negative, IV inside
a sane band, greeks inside their definitional ranges, OHLC arithmetically
coherent, and per-day chain row counts not lurching between sessions.

Hermetic: every value comes from ``ctx.load_iv`` / ``ctx.load_bars``; the sampled
ticker set is enumerated from ``ctx.strikes_manifest``. Any of those seams being
``None`` yields SKIPPED checks (never a silent pass). A seam that is present but
returns ZERO rows also yields SKIPPED — n=0 makes every rate vacuously clean, so
a broken/unreadable read path must skip, not PASS. Days are NOT sub-sampled —
``dod_distribution_shift`` needs a contiguous window, so the whole
``[ctx.start, ctx.end]`` span is loaded per sampled ticker.

Known vendor classes (``optionsr_logs/build_2026_07_10/O0_SCHEMA_CONTRACT.md``):
O-0 — zero-bid quotes carry ``bidIv == 0`` averaged into ``mid_iv``; O-0b (run-2
triage, 2026-07-15) — ``mid_iv == 0`` EXACTLY is the vendor no-solution sentinel
(``bidIv == askIv == 0``) at at-intrinsic deep-ITM and min-tick far-OTM strikes,
regardless of bid: consumers MUST treat it as missing, never a 0-vol
observation. ``iv_bounds`` therefore counts the O-0b sentinel and the (5, 10]
event-vol class (characterized, never failed) and hard-FAILs only mid_iv < 0,
mid_iv > 10.0, or an explicit ±inf. ``quote_sanity`` hard-FAILs only negative
bid/ask; crossed (bid > ask) is a characterized RAW-chain class behind a
pre-declared 0.05% rate cap (run 2: 0.011%, event-day stale NBBOs). Delta
convention (data_dictionary.md strikes table): call δ ∈ [0, 1], put δ ∈ [-1, 0]
(signed).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.data.audit.types import (
    EXCEPTION_COLUMNS,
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

DIMENSION: str = "d4_validity"
TITLE: str = "Value validity"

# Pre-declared constants (declared in code, never derived from measured data).
_IV_CHAR_MAX: float = 5.0  # (5, 10] is characterized event vol (run 2: max 9.17), not failed
_IV_HARD_MAX: float = 10.0  # a finite IV above 1000 vol-points is a corrupt cell
#: Crossed-quote (bid > ask) rate cap over finite-quote rows (H-3, pre-declared):
#: run 2 measured 0.011% (1,485/13,500,322) with median cross $0.03 and every
#: >$1 cross on documented event days — a characterized RAW-chain class, not a
#: transcode defect. The cap (~5x the measured rate) trips only if crossing
#: becomes systemic.
_CROSSED_RATE_MAX: float = 0.0005  # 0.05%
_GREEK_TOL_RATE: float = 0.001  # 0.1% per partition; absorbs vendor wing rounding
_OHLC_TOL: float = 1e-9
_DOD_STEP: float = 0.60  # |Δ row count| flagged per day
_DOD_TRIP_RATE: float = 0.05  # systemic trip fraction that FAILS the check

#: Mirrors the ``strikes`` lake schema (ingest/orats/schemas.py); used to give an
#: empty sample a typed shape so column-presence guards behave.
_STRIKES_COLS: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "expir_date",
    "strike",
    "option_type",
    "bid",
    "ask",
    "mid_iv",
    "delta",
    "gamma",
    "theta",
    "vega",
    "open_interest",
    "volume",
)

THRESHOLDS: tuple[Threshold, ...] = (
    Threshold(
        "quote_sanity",
        "negative bid/ask rows == 0 AND crossed (bid>ask) rate",
        "<= 0.05% (crossed rows below the cap are characterized, not failed)",
        "A negative quote is impossible for a real book — hard corruption, 0 "
        "tolerated (run 2, 2026-07-15: 0 negative in 13,500,322 finite-quote "
        "rows). Crossed EOD quotes are a real, characterized RAW-chain class, "
        "not transcode defects — RE-DECLARED after run 2 measured 0.011% "
        "(1,485 rows), median cross $0.03, every >$1 cross on documented event "
        "days (AAOI earnings crash, AAAP acquisition), confined to "
        "|delta|<=0.05 wings with orderly adjacent strikes. Crossed rows below "
        "the pre-declared 0.05% cap are counted in measured and written to "
        "exceptions as key='crossed_quote_characterized' without failing; "
        "consumers must never price off a crossed raw mid.",
    ),
    Threshold(
        "nonneg_prices_oi",
        "negative strike/open_interest/volume (strikes) or OHLC (bars) rows",
        "== 0",
        "Prices, strikes and contract counts are non-negative by construction; a "
        "negative cell is corruption.",
    ),
    Threshold(
        "iv_bounds",
        "mid_iv hard-bound violations (mid_iv < 0, mid_iv > 10.0, or ±inf)",
        "== 0 (mid_iv==0 = O-0b sentinel and (5.0, 10.0] event vol counted, not failed)",
        "RE-DECLARED after run 2 (2026-07-15, P15_RUN2_TRIAGE.md item 4): "
        "376,321 of 376,429 flagged rows were mid_iv == 0 EXACTLY — the vendor "
        "no-solution sentinel (bidIv==askIv==0) at at-intrinsic deep-ITM and "
        "min-tick far-OTM strikes, present continuously 2016->2026 in both "
        "header vintages, REGARDLESS of bid (O-0b, the sibling of the O-0 "
        "zero-bid class; O0_SCHEMA_CONTRACT.md addendum: consumers treat "
        "mid_iv==0 as missing, never a 0-vol observation). The 108 rows in "
        "(5, 10] are genuine 1-DTE earnings-smile event vol (max observed "
        "9.17, continuous with neighbors) — characterized, not failed. 0 "
        "negative observed. A negative, >10.0, or explicit ±inf mid_iv "
        "remains a corrupt cell and hard-FAILs.",
    ),
    Threshold(
        "greek_ranges",
        "call delta in [0,1], put delta in [-1,0], gamma>=0, vega>=0 rate per partition",
        "<= 0.1%",
        "Signed deltas and non-negative gamma/vega are definitional; a thin per-ticker "
        "tolerance absorbs vendor rounding at deep-OTM/ITM wings.",
    ),
    Threshold(
        "bars_ohlc_coherence",
        "low<=min(o,c)<=max(o,c)<=high (tol 1e-9) and volume>=0 violations",
        "== 0",
        "OHLC ordering and non-negative volume are arithmetic invariants of a bar; "
        "a break is a corrupt bar.",
    ),
    Threshold(
        "dod_distribution_shift",
        "fraction of day-over-day |Δ row count| > 60% (trip rate)",
        "<= 5% of days",
        "Per-day chain row counts churn with the expiry cycle, so an isolated >60% "
        "jump is flagged but tolerated; a systemic trip rate signals coverage loss.",
    ),
)

_TH: dict[str, Threshold] = {t.check_id: t for t in THRESHOLDS}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _threshold_str(check_id: str) -> str:
    t = _TH[check_id]
    return f"{t.description} {t.value}"


def _skip(check_id: str, reason: str) -> CheckResult:
    return CheckResult(check_id, SKIPPED, _threshold_str(check_id), "n/a — skipped", detail=reason)


def _fcol(df: pd.DataFrame, name: str) -> np.ndarray:
    return pd.to_numeric(df[name], errors="coerce").to_numpy(dtype="float64")


def _sarr(a: np.ndarray) -> np.ndarray:
    # object-dtype string reprs; numpy `+` on fixed-width str arrays is unreliable,
    # object arrays concatenate element-wise with Python str semantics.
    out = np.empty(len(a), dtype=object)
    for i, x in enumerate(a):
        out[i] = "nan" if not np.isfinite(x) else f"{float(x):g}"
    return out


def _missing(df: pd.DataFrame, cols: tuple[str, ...]) -> list[str]:
    return [c for c in cols if c not in df.columns]


def _dates(series: pd.Series) -> pd.Series:
    conv = pd.to_datetime(series, errors="coerce").dt.strftime("%Y-%m-%d")
    return conv.fillna(series.astype(str))


def _strikes_key(sub: pd.DataFrame) -> pd.Series:
    td = _dates(sub["trade_date"]).astype(str)
    ex = _dates(sub["expir_date"]).astype(str)
    strike = sub["strike"].map(lambda x: f"{float(x):g}" if pd.notna(x) else "nan")
    otype = sub["option_type"].astype(str)
    return td + "|" + ex + "|" + strike.astype(str) + "|" + otype


def _emit_strikes(
    df: pd.DataFrame, mask: np.ndarray, check_id: str, detail: pd.Series
) -> pd.DataFrame:
    idx = df.index[mask]
    if len(idx) == 0:
        return empty_exceptions()
    sub = df.loc[idx]
    key = _strikes_key(sub)
    dates = _dates(sub["trade_date"])
    tickers = sub["ticker"].astype(str)
    det = detail.loc[idx]
    rows = [
        {
            "dimension": DIMENSION,
            "check_id": check_id,
            "dataset": "strikes",
            "ticker": tickers.at[i],
            "date": dates.at[i],
            "key": key.at[i],
            "detail": det.at[i],
        }
        for i in idx
    ]
    return exceptions_frame(rows)


def _emit_bars(
    df: pd.DataFrame, mask: np.ndarray, check_id: str, detail: pd.Series
) -> pd.DataFrame:
    idx = df.index[mask]
    if len(idx) == 0:
        return empty_exceptions()
    sub = df.loc[idx]
    dates = _dates(sub["trade_date"])
    tickers = sub["ticker"].astype(str)
    det = detail.loc[idx]
    rows = [
        {
            "dimension": DIMENSION,
            "check_id": check_id,
            "dataset": "bars",
            "ticker": tickers.at[i],
            "date": dates.at[i],
            "key": dates.at[i],  # bar PK is (trade_date, ticker); ticker has its own col
            "detail": det.at[i],
        }
        for i in idx
    ]
    return exceptions_frame(rows)


def _concat(frames: list[pd.DataFrame]) -> pd.DataFrame:
    nonempty = [f for f in frames if len(f)]
    if not nonempty:
        return empty_exceptions()
    return pd.concat(nonempty, ignore_index=True)[list(EXCEPTION_COLUMNS)]


def _sample_tickers(manifest: pd.DataFrame, n: int) -> list[str]:
    return sorted({str(t) for t in manifest["ticker"].tolist()})[:n]


def _load_strikes(ctx: AuditContext, tickers: list[str]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for tk in tickers:
        df = ctx.load_iv(tk, "strikes", start=ctx.start, end=ctx.end)  # type: ignore[misc]
        if df is not None and len(df):
            frames.append(df)
    if not frames:
        return pd.DataFrame(columns=list(_STRIKES_COLS))
    return pd.concat(frames, ignore_index=True)


def _load_bars(ctx: AuditContext, tickers: list[str]) -> pd.DataFrame:
    panel = ctx.load_bars(list(tickers), start=ctx.start, end=ctx.end)  # type: ignore[misc]
    return panel.reset_index()


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------
def _emit_strikes_fixed_key(
    df: pd.DataFrame, mask: np.ndarray, check_id: str, fixed_key: str, detail: pd.Series
) -> pd.DataFrame:
    """Like ``_emit_strikes`` but with a class label key (the PK moves to detail)."""
    idx = df.index[mask]
    if len(idx) == 0:
        return empty_exceptions()
    sub = df.loc[idx]
    key = _strikes_key(sub)
    dates = _dates(sub["trade_date"])
    tickers = sub["ticker"].astype(str)
    det = detail.loc[idx]
    rows = [
        {
            "dimension": DIMENSION,
            "check_id": check_id,
            "dataset": "strikes",
            "ticker": tickers.at[i],
            "date": dates.at[i],
            "key": fixed_key,
            "detail": f"{det.at[i]} [{key.at[i]}]",
        }
        for i in idx
    ]
    return exceptions_frame(rows)


def _check_quote_sanity(
    df: pd.DataFrame | None, skip: str | None
) -> tuple[CheckResult, pd.DataFrame]:
    cid = "quote_sanity"
    if df is None:
        return _skip(cid, skip or ""), empty_exceptions()
    miss = _missing(df, ("bid", "ask"))
    if miss:
        return _skip(cid, f"strikes frame missing columns {miss}"), empty_exceptions()
    bid = _fcol(df, "bid")
    ask = _fcol(df, "ask")
    both = np.isfinite(bid) & np.isfinite(ask)
    negative = both & ((bid < 0) | (ask < 0))  # hard corruption: 0 tolerated
    crossed = both & (bid > ask) & ~negative  # characterized class behind the rate cap
    n = int(both.sum())
    n_neg = int(negative.sum())
    n_crossed = int(crossed.sum())
    crossed_rate = n_crossed / n if n else 0.0
    bid_s = _sarr(bid)
    ask_s = _sarr(ask)
    neg_detail = np.full(len(df), "", dtype=object)
    neg_detail = np.where(both & (bid < 0), "bid " + bid_s + " < 0", neg_detail)
    neg_detail = np.where(both & (ask < 0), "ask " + ask_s + " < 0", neg_detail)
    exc_neg = _emit_strikes(df, negative, cid, pd.Series(neg_detail, index=df.index))
    crossed_detail = pd.Series(
        np.where(crossed, "crossed quote: bid " + bid_s + " > ask " + ask_s, ""), index=df.index
    )
    exc_crossed = _emit_strikes_fixed_key(
        df, crossed, cid, "crossed_quote_characterized", crossed_detail
    )
    exc = _concat([exc_neg, exc_crossed])
    status = PASS if (n_neg == 0 and crossed_rate <= _CROSSED_RATE_MAX) else FAIL
    measured = (
        f"negatives={n_neg}/{n} finite-quote rows; crossed={n_crossed}/{n} "
        f"({crossed_rate:.4%}) vs pre-declared cap {_CROSSED_RATE_MAX:.2%} "
        "(crossed below the cap characterized, not failed)"
    )
    if status == PASS:
        detail = (
            f"{n_crossed} crossed row(s) characterized (key='crossed_quote_characterized')"
            if n_crossed
            else ""
        )
    elif n_neg:
        detail = f"{n_neg} negative bid/ask row(s) — hard corruption, see exceptions"
    else:
        detail = (
            f"crossed-quote rate {crossed_rate:.4%} exceeds the pre-declared "
            f"{_CROSSED_RATE_MAX:.2%} cap — systemic crossing, see exceptions"
        )
    n_exc = n_neg + n_crossed
    return CheckResult(cid, status, _threshold_str(cid), measured, detail, n_exc), exc


def _check_nonneg(
    strikes: pd.DataFrame | None,
    bars: pd.DataFrame | None,
    strikes_skip: str | None,
    bars_skip: str | None,
) -> tuple[CheckResult, pd.DataFrame]:
    cid = "nonneg_prices_oi"
    if strikes is None:
        return _skip(cid, strikes_skip or ""), empty_exceptions()
    if bars is None:
        return _skip(cid, bars_skip or ""), empty_exceptions()
    miss_s = _missing(strikes, ("strike", "open_interest", "volume"))
    miss_b = _missing(bars, ("open", "high", "low", "close"))
    if miss_s or miss_b:
        return _skip(cid, f"missing columns strikes={miss_s} bars={miss_b}"), empty_exceptions()

    strike = _fcol(strikes, "strike")
    oi = _fcol(strikes, "open_interest")
    svol = _fcol(strikes, "volume")
    s_neg = (
        (np.isfinite(strike) & (strike < 0))
        | (np.isfinite(oi) & (oi < 0))
        | (np.isfinite(svol) & (svol < 0))
    )
    sdet = np.full(len(strikes), "", dtype=object)
    sdet = np.where(np.isfinite(strike) & (strike < 0), "strike " + _sarr(strike) + " < 0", sdet)
    sdet = np.where(np.isfinite(oi) & (oi < 0), "open_interest " + _sarr(oi) + " < 0", sdet)
    sdet = np.where(np.isfinite(svol) & (svol < 0), "volume " + _sarr(svol) + " < 0", sdet)
    exc_s = _emit_strikes(strikes, s_neg, cid, pd.Series(sdet, index=strikes.index))

    o = _fcol(bars, "open")
    h = _fcol(bars, "high")
    lo = _fcol(bars, "low")
    c = _fcol(bars, "close")
    b_neg = (
        (np.isfinite(o) & (o < 0))
        | (np.isfinite(h) & (h < 0))
        | (np.isfinite(lo) & (lo < 0))
        | (np.isfinite(c) & (c < 0))
    )
    bdet = np.full(len(bars), "", dtype=object)
    bdet = np.where(np.isfinite(o) & (o < 0), "open " + _sarr(o) + " < 0", bdet)
    bdet = np.where(np.isfinite(h) & (h < 0), "high " + _sarr(h) + " < 0", bdet)
    bdet = np.where(np.isfinite(lo) & (lo < 0), "low " + _sarr(lo) + " < 0", bdet)
    bdet = np.where(np.isfinite(c) & (c < 0), "close " + _sarr(c) + " < 0", bdet)
    exc_b = _emit_bars(bars, b_neg, cid, pd.Series(bdet, index=bars.index))

    exc = _concat([exc_s, exc_b])
    ns = int(s_neg.sum())
    nb = int(b_neg.sum())
    total = ns + nb
    status = PASS if total == 0 else FAIL
    measured = f"strikes negatives={ns}; bars OHLC negatives={nb}"
    detail = "" if status == PASS else f"{total} negative-value row(s) — see exceptions"
    return CheckResult(cid, status, _threshold_str(cid), measured, detail, total), exc


def _check_iv_bounds(df: pd.DataFrame | None, skip: str | None) -> tuple[CheckResult, pd.DataFrame]:
    cid = "iv_bounds"
    if df is None:
        return _skip(cid, skip or ""), empty_exceptions()
    # H-4: the O-0b sentinel applies REGARDLESS of bid, so mid_iv is the only
    # required column (the old zero-bid split consumed 'bid').
    miss = _missing(df, ("mid_iv",))
    if miss:
        return _skip(cid, f"strikes frame missing columns {miss}"), empty_exceptions()
    iv = _fcol(df, "mid_iv")
    finite = np.isfinite(iv)
    # O-0b: mid_iv == 0 EXACTLY is the vendor no-solution sentinel
    # (bidIv==askIv==0) regardless of bid — counted, never failed; consumers
    # treat it as missing (O0_SCHEMA_CONTRACT.md addendum).
    sentinel = finite & (iv == 0.0)
    # (5, 10]: characterized real event vol (run 2 max 9.17) — counted, not failed.
    event_vol = finite & (iv > _IV_CHAR_MAX) & (iv <= _IV_HARD_MAX)
    # Hard corruption: negative, above the hard bound, or an explicit ±inf
    # (a supplied-but-non-finite value where a finite one is required; a NaN
    # is missing data, not a violation).
    hard = (finite & ((iv < 0) | (iv > _IV_HARD_MAX))) | np.isinf(iv)
    n_sentinel = int(sentinel.sum())
    n_event = int(event_vol.sum())
    n_hard = int(hard.sum())
    n_nan = int(np.isnan(iv).sum())
    iv_s = _sarr(iv)
    detail_arr = np.where(hard, "mid_iv " + iv_s + " outside [0, 10.0] or non-finite", "")
    exc = _emit_strikes(df, hard, cid, pd.Series(detail_arr, index=df.index))
    status = PASS if n_hard == 0 else FAIL
    measured = (
        f"hard violations={n_hard} (mid_iv < 0, > {_IV_HARD_MAX}, or ±inf); "
        f"mid_iv==0 O-0b no-solution sentinel rows={n_sentinel} (counted, not failed); "
        f"({_IV_CHAR_MAX}, {_IV_HARD_MAX}] event-vol rows={n_event} (characterized); "
        f"NaN mid_iv rows={n_nan} (missing)"
    )
    detail = (
        f"{n_sentinel} O-0b sentinel + {n_event} event-vol row(s) characterized (not failed)"
        if status == PASS
        else f"{n_hard} mid_iv row(s) outside the hard bounds — see exceptions"
    )
    return CheckResult(cid, status, _threshold_str(cid), measured, detail, n_hard), exc


def _check_greek_ranges(
    df: pd.DataFrame | None, skip: str | None
) -> tuple[CheckResult, pd.DataFrame]:
    cid = "greek_ranges"
    if df is None:
        return _skip(cid, skip or ""), empty_exceptions()
    miss = _missing(df, ("ticker", "option_type", "delta", "gamma", "vega"))
    if miss:
        return _skip(cid, f"strikes frame missing columns {miss}"), empty_exceptions()
    delta = _fcol(df, "delta")
    gamma = _fcol(df, "gamma")
    vega = _fcol(df, "vega")
    otype = df["option_type"].astype(str).str.upper().to_numpy()
    dfin = np.isfinite(delta)
    call_bad = (otype == "C") & dfin & ((delta < 0) | (delta > 1))
    put_bad = (otype == "P") & dfin & ((delta < -1) | (delta > 0))
    gam_bad = np.isfinite(gamma) & (gamma < 0)
    veg_bad = np.isfinite(vega) & (vega < 0)
    viol = call_bad | put_bad | gam_bad | veg_bad

    tickers = df["ticker"].astype(str).to_numpy()
    grp = (
        pd.DataFrame({"ticker": tickers, "viol": viol})
        .groupby("ticker")["viol"]
        .agg(["sum", "count"])
    )
    if len(grp):
        grp["rate"] = grp["sum"] / grp["count"]
        over = grp.index[grp["rate"] > _GREEK_TOL_RATE].to_numpy()
        max_rate = float(grp["rate"].max())
    else:
        over = np.array([], dtype=object)
        max_rate = 0.0
    n_over = int(len(over))
    over_mask = viol & np.isin(tickers, over)

    ds = _sarr(delta)
    gs = _sarr(gamma)
    vs = _sarr(vega)
    detail_arr = np.full(len(df), "", dtype=object)
    detail_arr = np.where(call_bad, "call delta " + ds + " outside [0,1]", detail_arr)
    detail_arr = np.where(put_bad, "put delta " + ds + " outside [-1,0]", detail_arr)
    detail_arr = np.where(gam_bad, "gamma " + gs + " < 0", detail_arr)
    detail_arr = np.where(veg_bad, "vega " + vs + " < 0", detail_arr)
    exc = _emit_strikes(df, over_mask, cid, pd.Series(detail_arr, index=df.index))
    n_exc = int(over_mask.sum())
    status = PASS if n_over == 0 else FAIL
    measured = f"max partition rate={max_rate:.4%}; {n_over}/{len(grp)} partitions > 0.1%"
    detail = "" if status == PASS else f"{n_over} partition(s) over tolerance — see exceptions"
    return CheckResult(cid, status, _threshold_str(cid), measured, detail, n_exc), exc


def _check_bars_coherence(
    df: pd.DataFrame | None, skip: str | None
) -> tuple[CheckResult, pd.DataFrame]:
    cid = "bars_ohlc_coherence"
    if df is None:
        return _skip(cid, skip or ""), empty_exceptions()
    miss = _missing(df, ("open", "high", "low", "close", "volume"))
    if miss:
        return _skip(cid, f"bars frame missing columns {miss}"), empty_exceptions()
    o = _fcol(df, "open")
    h = _fcol(df, "high")
    lo = _fcol(df, "low")
    c = _fcol(df, "close")
    v = _fcol(df, "volume")
    ohlc_fin = np.isfinite(o) & np.isfinite(h) & np.isfinite(lo) & np.isfinite(c)
    lo_min = np.minimum(o, c)
    hi_max = np.maximum(o, c)
    low_bad = ohlc_fin & ((lo - lo_min) > _OHLC_TOL)
    high_bad = ohlc_fin & ((hi_max - h) > _OHLC_TOL)
    vol_bad = np.isfinite(v) & (v < 0)
    viol = low_bad | high_bad | vol_bad
    l_s = _sarr(lo)
    h_s = _sarr(h)
    lomin_s = _sarr(lo_min)
    himax_s = _sarr(hi_max)
    v_s = _sarr(v)
    detail_arr = np.full(len(df), "", dtype=object)
    detail_arr = np.where(low_bad, "low " + l_s + " > min(open,close) " + lomin_s, detail_arr)
    detail_arr = np.where(high_bad, "max(open,close) " + himax_s + " > high " + h_s, detail_arr)
    detail_arr = np.where(vol_bad, "volume " + v_s + " < 0", detail_arr)
    exc = _emit_bars(df, viol, cid, pd.Series(detail_arr, index=df.index))
    nv = int(viol.sum())
    status = PASS if nv == 0 else FAIL
    measured = f"{nv}/{len(df)} bars incoherent or negative-volume"
    detail = "" if status == PASS else f"{nv} incoherent bar(s) — see exceptions"
    return CheckResult(cid, status, _threshold_str(cid), measured, detail, nv), exc


def _check_dod(df: pd.DataFrame | None, skip: str | None) -> tuple[CheckResult, pd.DataFrame]:
    cid = "dod_distribution_shift"
    if df is None:
        return _skip(cid, skip or ""), empty_exceptions()
    miss = _missing(df, ("ticker", "trade_date"))
    if miss:
        return _skip(cid, f"strikes frame missing columns {miss}"), empty_exceptions()
    sdf = pd.DataFrame({"ticker": df["ticker"].astype(str), "_d": _dates(df["trade_date"])})
    counts = sdf.groupby(["ticker", "_d"]).size()
    rows: list[dict[str, str]] = []
    transitions = 0
    trips = 0
    for tk, sub in counts.groupby(level=0):
        s = sub.droplevel(0).sort_index()
        vals = s.to_numpy(dtype=float)
        days = s.index.to_numpy()
        for i in range(1, len(vals)):
            prev = vals[i - 1]
            cur = vals[i]
            if prev <= 0:
                continue
            change = (cur - prev) / prev
            transitions += 1
            if abs(change) > _DOD_STEP:
                trips += 1
                rows.append(
                    {
                        "dimension": DIMENSION,
                        "check_id": cid,
                        "dataset": "strikes",
                        "ticker": str(tk),
                        "date": str(days[i]),
                        "key": str(days[i]),
                        "detail": f"row count {int(prev)} -> {int(cur)} (Δ={change:+.1%})",
                    }
                )
    trip_rate = trips / transitions if transitions else 0.0
    exc = exceptions_frame(rows)
    status = FAIL if trip_rate > _DOD_TRIP_RATE else PASS
    measured = f"{trips}/{transitions} day-over-day transitions tripped >60% ({trip_rate:.2%})"
    detail = (
        f"{trips} isolated >60% jump(s) flagged but within tolerance"
        if status == PASS
        else f"day-over-day trip rate {trip_rate:.2%} exceeds 5% — see exceptions"
    )
    return CheckResult(cid, status, _threshold_str(cid), measured, detail, trips), exc


def run(ctx: AuditContext) -> DimensionResult:
    manifest_ok = ctx.strikes_manifest is not None and len(ctx.strikes_manifest) > 0

    strikes_skip: str | None = None
    if ctx.load_iv is None:
        strikes_skip = "ctx.load_iv seam is None — strikes frames not sampled"
    elif not manifest_ok:
        strikes_skip = "ctx.strikes_manifest seam is None/empty — cannot enumerate sample tickers"

    bars_skip: str | None = None
    if ctx.load_bars is None:
        bars_skip = "ctx.load_bars seam is None — bars frames not sampled"
    elif not manifest_ok:
        bars_skip = "ctx.strikes_manifest seam is None/empty — cannot enumerate sample tickers"

    tickers = _sample_tickers(ctx.strikes_manifest, ctx.sample_tickers) if manifest_ok else []
    strikes_df = None if strikes_skip else _load_strikes(ctx, tickers)
    bars_df = None if bars_skip else _load_bars(ctx, tickers)

    # Zero-row samples (seam + manifest available, read path returned nothing)
    # are routed through the same skip path as an absent seam: with n=0 every
    # violation count is vacuously zero, so a broken/unreadable read path would
    # otherwise audit GATE-4 clean. Wording mirrors d2_integrity.
    if strikes_df is not None and strikes_df.empty:
        strikes_df = None
        strikes_skip = "sampled strikes partitions returned no rows"
    if bars_df is not None and bars_df.empty:
        bars_df = None
        bars_skip = "sampled bars panel returned no rows"

    c1, e1 = _check_quote_sanity(strikes_df, strikes_skip)
    c2, e2 = _check_nonneg(strikes_df, bars_df, strikes_skip, bars_skip)
    c3, e3 = _check_iv_bounds(strikes_df, strikes_skip)
    c4, e4 = _check_greek_ranges(strikes_df, strikes_skip)
    c5, e5 = _check_bars_coherence(bars_df, bars_skip)
    c6, e6 = _check_dod(strikes_df, strikes_skip)

    return DimensionResult(
        DIMENSION,
        TITLE,
        (c1, c2, c3, c4, c5, c6),
        _concat([e1, e2, e3, e4, e5, e6]),
    )
