"""Build the 9 L1 meta-label features from the indicators sleeve.

PR #87 produced the first real four-metric verdict on Strategy 005 and
identified the root cause of the AUC<0.5 FAIL: 9 of 10 meta-labeler
features were stubbed at 0.0 in :mod:`live_panel`. This module
replaces those stubs with real indicator outputs.

Wire table (target column → source)::

    ema_fib_stack__bull_aligned     EmaFibStack            (boolean → float)
    b3_ensemble__ensemble_score     B3Ensemble             (float score)
    squeeze_on                      SqueezeUltra           (squeeze_type > 0)
    hi_lo_pro__stoch_full_14        HiLoPro.metadata       (stoch_full_14)
    momentum_continuation__score    MomentumContinuation   (int8 score)
    quant_pivots__pivot_state       QuantPivots            (close vs h1/h2/l1/l2)
    ready_aim_fire__signal          ReadyAimFire           (int8 state)
    reversal_signals__score         ReversalSignals        (int8 score)
    ten_x_bars__signal              TenXBars               (int8 signal)

``oscillator_state`` and ``gex_net_sign`` remain stubbed — they are
primary-rule gates, not meta features, and changing them would alter
the entry-rule conjunction (out of scope for this PR; see
PR-VolSell-L1-Indicators-Wire handoff).
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from optionsr.indicators.b3_ensemble import B3Ensemble
from optionsr.indicators.ema_fib_stack import EmaFibStack
from optionsr.indicators.hi_lo_pro import HiLoPro
from optionsr.indicators.momentum_continuation import MomentumContinuation
from optionsr.indicators.quant_pivots import QuantPivots
from optionsr.indicators.ready_aim_fire import ReadyAimFire
from optionsr.indicators.reversal_signals import ReversalSignals
from optionsr.indicators.squeeze_ultra import SqueezeUltra
from optionsr.indicators.ten_x_bars import TenXBars

__all__ = ["build_l1_features_panel", "L1_FEATURE_COLUMNS"]

LOGGER = logging.getLogger("strategy_005.l1_features")

# Order matches META_LABEL_FEATURE_NAMES in extractors.py minus dlt25Iv30d
# (which is already real ORATS data).
L1_FEATURE_COLUMNS: tuple[str, ...] = (
    "ema_fib_stack__bull_aligned",
    "b3_ensemble__ensemble_score",
    "squeeze_on",
    "hi_lo_pro__stoch_full_14",
    "momentum_continuation__score",
    "quant_pivots__pivot_state",
    "ready_aim_fire__signal",
    "reversal_signals__score",
    "ten_x_bars__signal",
)

# Integer encoding of L1 NEUTRAL — kept stub per handoff §scope.
_NEUTRAL_VALUE = 0


def _pivot_state_from_quant_pivots(
    close: pd.Series,
    metadata: dict[str, pd.Series],
) -> pd.Series:
    """Encode ``close`` relative to the Quant-Pivots H1/H2/L1/L2 levels.

    Returns an int8 series:
      +2 = close >= h2
      +1 = h1 <= close < h2
       0 = l1 < close < h1   (neutral, between inner pivots)
      -1 = l2 < close <= l1
      -2 = close <= l2

    QuantPivots's ``.values`` is ``period_open`` — useful as a debug
    series but not a state. The real signal lives in ``metadata`` per
    its module docstring; we derive a single ordinal feature so the
    meta-labeler sees a continuous-ish input rather than five separate
    overlapping levels.
    """
    h1 = metadata["h1"]
    h2 = metadata["h2"]
    l1 = metadata["l1"]
    l2 = metadata["l2"]
    state = pd.Series(0, index=close.index, dtype="int8")
    state = state.where(~(close >= h2), 2)
    state = state.where(~((close >= h1) & (close < h2)), 1)
    state = state.where(~((close > l1) & (close <= l1)), 0)
    state = state.where(~((close > l2) & (close <= l1)), -1)
    state = state.where(~(close <= l2), -2)
    # Where any pivot level is NaN (warmup), state defaults to 0; mark NaN
    # so the meta-labeler's NaN-drop excludes warmup rows rather than
    # learning from a fake "neutral" reading.
    warmup = h1.isna() | h2.isna() | l1.isna() | l2.isna()
    return state.astype("float64").where(~warmup, np.nan)


def _empty_l1_frame(index: pd.Index) -> pd.DataFrame:
    """All-NaN L1 frame for tickers whose OHLCV slice is empty."""
    return pd.DataFrame(
        {col: pd.Series(np.nan, index=index, dtype="float64") for col in L1_FEATURE_COLUMNS}
    )


def _compute_for_ticker(bars: pd.DataFrame) -> pd.DataFrame:
    """Run the 9 indicators on one ticker's OHLCV; return a (date × 9) frame.

    Args:
        bars: OHLCV DataFrame indexed by ``trade_date`` (DatetimeIndex);
            columns include ``open, high, low, close, volume``.

    Returns:
        DataFrame indexed by ``trade_date`` with columns
        :data:`L1_FEATURE_COLUMNS`. Warmup bars are NaN.
    """
    if bars.empty:
        return _empty_l1_frame(bars.index)

    bars = bars.sort_index()
    close = bars["close"]
    out = pd.DataFrame(index=bars.index, dtype="float64")

    # 1. EmaFibStack — boolean bull_aligned per bar
    fib_stacks = EmaFibStack().compute(bars[["close"]])
    out["ema_fib_stack__bull_aligned"] = pd.Series(
        {ts: float(s.bull_aligned) for ts, s in fib_stacks.items()}, dtype="float64"
    )

    # 2. B3Ensemble — ensemble_score per bar (sector_close + iv_atm omitted)
    b3_scores = B3Ensemble().compute(bars[["close", "volume"]])
    out["b3_ensemble__ensemble_score"] = pd.Series(
        {ts: float(s.ensemble_score) for ts, s in b3_scores.items()}, dtype="float64"
    )

    # 3. SqueezeUltra — squeeze_on := (squeeze_type > 0)
    squeeze = SqueezeUltra().compute(bars)
    out["squeeze_on"] = (squeeze.values.astype("int8") > 0).astype("float64")

    # 4. HiLoPro — stoch_full_14 from metadata
    hi_lo = HiLoPro().compute(bars)
    out["hi_lo_pro__stoch_full_14"] = hi_lo.metadata["stoch_full_14"].astype("float64")

    # 5. MomentumContinuation — int8 score from values
    mom = MomentumContinuation().compute(bars)
    out["momentum_continuation__score"] = mom.values.astype("float64")

    # 6. QuantPivots — derived pivot_state from H1/H2/L1/L2 levels
    qp = QuantPivots().compute(bars)
    out["quant_pivots__pivot_state"] = _pivot_state_from_quant_pivots(close, qp.metadata)

    # 7. ReadyAimFire — int8 state from values
    raf = ReadyAimFire().compute(bars)
    out["ready_aim_fire__signal"] = raf.values.astype("float64")

    # 8. ReversalSignals — int8 score from values
    rev = ReversalSignals().compute(bars)
    out["reversal_signals__score"] = rev.values.astype("float64")

    # 9. TenXBars — int8 signal from values
    txb = TenXBars().compute(bars)
    out["ten_x_bars__signal"] = txb.values.astype("float64")

    return out[list(L1_FEATURE_COLUMNS)]


def build_l1_features_panel(
    index: pd.MultiIndex,
    *,
    ohlcv: pd.DataFrame,
    lag_features: bool = False,
) -> pd.DataFrame:
    """Compute the 9 real L1 meta features + stubbed oscillator_state.

    Args:
        index: ``(trade_date, ticker)`` MultiIndex from the live panel
            (the canonical row set the extractors operate on).
        ohlcv: ``(trade_date, ticker)``-MultiIndexed DataFrame from
            :func:`load_massive_panel`. Must span ``index``'s date range
            plus a warmup buffer (≥250 bars per ticker for the longest
            indicator lookback). Required columns: ``open, high, low,
            close, volume``.
        lag_features: Diagnostic-only knob (PR-VolSell-Feature-Lag-Audit).
            When ``True``, every OHLCV column is shifted forward one
            trading day per ticker BEFORE indicator computation — the
            indicator at trade_date T sees the bar that closed at T-1.
            Default ``False`` (no behavior change for production
            callers). The hypothesis being tested: if AUC < 0.5 on the
            wired L1 features is look-ahead bias (features at T-0
            aligned with labels that already incorporate the T-0 move),
            then lagging by 1 day should restore discrimination.

    Returns:
        DataFrame indexed by ``index`` with columns ``oscillator_state``
        (still stubbed at 0) + the 9 L1 indicator columns. Warmup rows
        and rows for tickers missing from ``ohlcv`` surface as NaN so
        the extractor's NaN-drop on the primary subset excludes them at
        a well-defined seam.

    Raises:
        ValueError: ``ohlcv`` is missing required OHLCV columns or is
            not (trade_date, ticker)-MultiIndexed.
    """
    if not isinstance(index, pd.MultiIndex) or tuple(index.names) != ("trade_date", "ticker"):
        raise ValueError(f"index must be MultiIndex(trade_date, ticker); got names={index.names!r}")
    required = {"open", "high", "low", "close", "volume"}
    missing = required - set(ohlcv.columns)
    if missing:
        raise ValueError(f"ohlcv missing required OHLCV columns: {sorted(missing)}")
    if not isinstance(ohlcv.index, pd.MultiIndex) or tuple(ohlcv.index.names) != (
        "trade_date",
        "ticker",
    ):
        raise ValueError(
            f"ohlcv must be MultiIndex(trade_date, ticker); got names={ohlcv.index.names!r}"
        )

    tickers = index.get_level_values("ticker").unique()
    pieces: list[pd.DataFrame] = []
    for ticker in tickers:
        try:
            bars = ohlcv.xs(ticker, level="ticker", drop_level=True)
        except KeyError:
            LOGGER.warning("l1_features: ticker %s missing from OHLCV panel", ticker)
            continue
        bars = bars.dropna(subset=["close"])  # warmup-fill NaN rows are useless to indicators
        if bars.empty:
            LOGGER.warning("l1_features: ticker %s has zero non-NaN close bars", ticker)
            continue
        if lag_features:
            # Shift OHLCV by one trading day so indicators at trade_date T
            # are computed from the bar that closed at T-1. Drops the
            # first row (NaN after shift) so downstream NaN-handling is
            # clean. Diagnostic-only — see docstring.
            bars = bars.sort_index()
            bars = (
                bars[["open", "high", "low", "close", "volume"]].shift(1).dropna(subset=["close"])
            )
            if bars.empty:
                LOGGER.warning("l1_features: ticker %s has zero bars after lag-shift", ticker)
                continue
        try:
            feats = _compute_for_ticker(bars)
        except Exception as exc:
            LOGGER.warning("l1_features: indicator failure on %s: %s", ticker, exc)
            continue
        feats["ticker"] = ticker
        feats = feats.set_index("ticker", append=True)
        feats.index.names = ["trade_date", "ticker"]
        pieces.append(feats)

    if not pieces:
        # Nothing computed — emit an all-NaN frame so downstream sees the gap.
        LOGGER.warning("l1_features: no tickers produced features; returning all-NaN frame")
        out = pd.DataFrame(
            {col: np.nan for col in L1_FEATURE_COLUMNS},
            index=index,
            dtype="float64",
        )
        out["oscillator_state"] = _NEUTRAL_VALUE
        return out

    feats_all = pd.concat(pieces).sort_index()
    out = feats_all.reindex(index)
    # oscillator_state stays stubbed (primary-rule gate; out of scope).
    out["oscillator_state"] = _NEUTRAL_VALUE
    return out
