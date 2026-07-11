"""Sleeve-A (Strategy 006) meta-labeler feature builders.

Two feature blocks consumed by the meta-labeler (RAF + all indicator
sub-parts are FEATURES under the v2 corrected primary, not the trigger):

* **Indicator sub-parts** — every numeric output of the 9 hand-engineered
  indicators (``build_indicator_features``). The 7 ``Indicator`` subclasses
  expose ``.values`` + numeric ``.metadata`` Series; ``EmaFibStack`` /
  ``B3Ensemble`` return per-bar dataclasses whose numeric/bool leaves are
  flattened. Bools → float, strings dropped. This is the "full 73 sub-parts"
  the campaign pours in (feature richness is free, not multiple testing).
* **S-IV features** — the 7 of the 10 S-IV features computable from the
  LOCAL ORATS cache for the legacy 23-ticker cores cache (``build_siv_features``,
  frozen dead-campaign scope — not the LOCK-048 predicate universe): f1 d_cvol_z,
  f2 d_pvol_z, f3 volspread, f4 volspread_chg, f5a term_slope_30_90,
  f5b iv_rank_1y, f5e contango_signed. These CALL the real
  ``optionsr.signals.S_IV.features`` functions (no reimplementation). The 3
  omitted: f5 smirk (cache strikes lack IV/delta), f5c vrp_30d (orHv30d
  absent — would need rVol30 substitution), f5d earn_effect_norm
  (structurally NaN for index ETFs).

Tree-model note: XGBoost is scale-invariant, so cores %-point vs summaries
decimal scales need only be *consistent across rows* — they are (each
feature reads one fixed field set), so no rescaling is applied here.
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.indicators import (
    B3Ensemble,
    EmaFibStack,
    HiLoPro,
    MomentumContinuation,
    QuantPivots,
    ReadyAimFire,
    ReversalSignals,
    SqueezeUltra,
    TenXBars,
)
from optionsr.signals.S_IV import features as siv

__all__ = [
    "SIV_FEATURE_NAMES",
    "build_feature_matrix",
    "build_indicator_features",
    "build_siv_features",
]

LOGGER = logging.getLogger("sleeve_A.features")

_OHLCV = ["open", "high", "low", "close", "volume"]
_STATE_CODE = {"bull": 1.0, "bear": -1.0, "mixed": 0.0, "none": 0.0}

SIV_FEATURE_NAMES = (
    "siv_f1_d_cvol_z",
    "siv_f2_d_pvol_z",
    "siv_f3_volspread",
    "siv_f4_volspread_chg",
    "siv_f5a_term_slope_30_90",
    "siv_f5b_iv_rank_1y",
    "siv_f5e_contango_signed",
)

# The 7 Indicator-subclass indicators (return IndicatorResult).
_RESULT_INDICATORS = {
    "squeeze_ultra": SqueezeUltra,
    "ready_aim_fire": ReadyAimFire,
    "hi_lo_pro": HiLoPro,
    "momentum_continuation": MomentumContinuation,
    "quant_pivots": QuantPivots,
    "ten_x_bars": TenXBars,
    "reversal_signals": ReversalSignals,
}


# --- Indicator features ------------------------------------------------------


def _numeric_cols_from_result(name: str, result: object) -> dict[str, pd.Series]:
    out: dict[str, pd.Series] = {}
    values = getattr(result, "values", None)
    if isinstance(values, pd.Series) and _is_numeric_like(values):
        out[f"{name}__signal"] = values.astype(float)
    meta = getattr(result, "metadata", {}) or {}
    for key, series in meta.items():
        if isinstance(series, pd.Series) and _is_numeric_like(series):
            out[f"{name}__{key}"] = series.astype(float)
    return out


def _is_numeric_like(s: pd.Series) -> bool:
    return bool(pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s))


def _flatten_numeric(prefix: str, obj: object, out: dict[str, float]) -> None:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            _flatten_numeric(f"{prefix}_{f.name}", getattr(obj, f.name), out)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _flatten_numeric(f"{prefix}_{k}", v, out)
    elif isinstance(obj, bool):
        out[prefix] = float(obj)
    elif isinstance(obj, (int, float, np.integer, np.floating)):
        val = float(obj)
        out[prefix] = val if np.isfinite(val) else np.nan
    # strings / None / other → skipped


def _dict_indicator_frame(name: str, per_ts: dict, index: pd.Index) -> pd.DataFrame:
    rows: dict = {}
    for ts, obj in per_ts.items():
        flat: dict[str, float] = {}
        if name == "ema_fib_stack":
            _flatten_numeric(name, obj, flat)
            flat[f"{name}_state_code"] = _STATE_CODE.get(getattr(obj, "state", "none"), 0.0)
        else:
            _flatten_numeric(name, obj, flat)
        rows[ts] = flat
    return pd.DataFrame.from_dict(rows, orient="index").reindex(index)


def build_indicator_features(bars: pd.DataFrame) -> pd.DataFrame:
    """Return all numeric indicator sub-parts for one ticker, indexed by bar.

    Tolerant: an indicator that raises is logged and skipped (its columns are
    simply absent) rather than aborting the whole matrix.
    """
    bars = bars.sort_index()
    frames: list[pd.DataFrame] = []
    for name, cls in _RESULT_INDICATORS.items():
        try:
            result = cls().compute(bars)
            cols = _numeric_cols_from_result(name, result)
            if cols:
                frames.append(pd.DataFrame(cols))
        except Exception as exc:
            LOGGER.warning("indicator %s failed: %s", name, exc)
    try:
        stacks = EmaFibStack().compute(bars[["close"]])
        frames.append(_dict_indicator_frame("ema_fib_stack", stacks, bars.index))
    except Exception as exc:
        LOGGER.warning("ema_fib_stack failed: %s", exc)
    try:
        b3 = B3Ensemble().compute(bars)
        frames.append(_dict_indicator_frame("b3_ensemble", b3, bars.index))
    except Exception as exc:
        LOGGER.warning("b3_ensemble failed: %s", exc)

    if not frames:
        return pd.DataFrame(index=bars.index)
    out = pd.concat(frames, axis=1)
    return out.reindex(bars.index)


# --- S-IV features (call the real S_IV.features functions) -------------------


def _load_orats_panel(ticker: str, endpoint: str, cache_root: Path) -> pd.DataFrame:
    """Load all cached daily rows for ``ticker`` from one ORATS endpoint."""
    d = Path(cache_root) / endpoint / ticker.upper()
    files = sorted(d.glob("*.parquet"))
    if not files:
        return pd.DataFrame()
    rows = [pd.read_parquet(f) for f in files]
    df = pd.concat(rows, ignore_index=True)
    df["tradeDate"] = pd.to_datetime(df["tradeDate"]).dt.normalize()
    return df.drop_duplicates("tradeDate").set_index("tradeDate").sort_index()


def build_siv_features(
    ticker: str,
    event_dates: Sequence[pd.Timestamp],
    *,
    cache_root: Path = Path("data/cache/orats"),
) -> pd.DataFrame:
    """Compute the 7 cache-available S-IV features at each event date.

    Returns a DataFrame indexed by the event dates with columns
    :data:`SIV_FEATURE_NAMES`. Missing history → NaN (handled downstream).
    """
    cores = _load_orats_panel(ticker, "hist-eod-cores", cache_root)
    summ = _load_orats_panel(ticker, "hist-eod-summaries", cache_root)
    idx = pd.DatetimeIndex([pd.Timestamp(d).normalize() for d in event_dates])
    out = pd.DataFrame(index=idx, columns=list(SIV_FEATURE_NAMES), dtype=float)
    if cores.empty or summ.empty:
        return out

    cvol = cores["cVolu"].astype(float) if "cVolu" in cores else pd.Series(dtype=float)
    pvol = cores["pVolu"].astype(float) if "pVolu" in cores else pd.Series(dtype=float)
    # f3 (volspread) over the full summaries history, for f4's diff.
    vs_hist = pd.Series(
        {d: siv.volspread({"data": [row.to_dict()]}) for d, row in summ.iterrows()}
    ).sort_index()

    for d in idx:
        if d not in summ.index or d not in cores.index:
            continue
        s_payload = {"data": [summ.loc[d].to_dict()]}
        c_payload = {"data": [cores.loc[d].to_dict()]}
        out.at[d, "siv_f1_d_cvol_z"] = siv.d_cvol_z(cvol.loc[:d]) if len(cvol) else np.nan
        out.at[d, "siv_f2_d_pvol_z"] = siv.d_pvol_z(pvol.loc[:d]) if len(pvol) else np.nan
        out.at[d, "siv_f3_volspread"] = siv.volspread(s_payload)
        out.at[d, "siv_f4_volspread_chg"] = siv.volspread_chg(vs_hist.loc[:d])
        out.at[d, "siv_f5a_term_slope_30_90"] = siv.term_slope_30_90(s_payload)
        out.at[d, "siv_f5b_iv_rank_1y"] = siv.iv_rank_1y(cores_payload=c_payload)
        out.at[d, "siv_f5e_contango_signed"] = siv.contango_signed(c_payload)
    return out


# --- Combined per-event feature matrix ---------------------------------------


def build_feature_matrix(
    events: pd.DataFrame,
    panel: pd.DataFrame,
    *,
    with_siv: bool = True,
    cache_root: Path = Path("data/cache/orats"),
) -> pd.DataFrame:
    """Build the per-event feature matrix aligned 1:1 to ``events`` rows.

    Args:
        events: must have ``ticker`` + ``trade_date`` (the entry/onset date).
        panel: ``(trade_date, ticker)`` OHLCV panel for indicator computation.
        with_siv: append the 7 S-IV features.
        cache_root: ORATS cache root for S-IV.

    Returns:
        DataFrame with the same index as ``events`` (reset), one feature row
        per event. Indicator + S-IV columns; NaN where unavailable.
    """
    ev = events.reset_index(drop=True).copy()
    ev["trade_date"] = pd.to_datetime(ev["trade_date"]).dt.normalize()
    parts: list[pd.DataFrame] = []
    for tk, grp in ev.groupby("ticker"):
        bars = panel.xs(tk, level="ticker").dropna(subset=_OHLCV).sort_index()
        bars.index = pd.DatetimeIndex(bars.index).normalize()
        ind = build_indicator_features(bars)
        dates = grp["trade_date"].to_numpy()
        feat = ind.reindex(pd.DatetimeIndex(dates))
        feat.index = grp.index  # align to event rows
        if with_siv:
            sivf = build_siv_features(tk, grp["trade_date"].tolist(), cache_root=cache_root)
            sivf = sivf.reset_index(drop=True)
            sivf.index = grp.index
            feat = pd.concat([feat, sivf], axis=1)
        parts.append(feat)
    matrix = pd.concat(parts, axis=0).sort_index()
    return matrix.reindex(ev.index)
