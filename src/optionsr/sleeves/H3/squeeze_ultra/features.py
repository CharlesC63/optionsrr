"""Squeeze-Ultra score components (pre-registered; PR-SYS-SQUEEZE-043).

The three components below are the handoff's pre-registered formula —
implemented plainly, NOT tuned against backtest results (the prereg
discipline; the gate decides whether the deck's edge claims survive).
Each component is daily, per ticker, in ``[0, 1]``:

1. ``squeeze_context`` (weight 0.40) — compression state + release recency:
   ``0.25 * (squeeze_type / 3)`` while squeezing, plus a fired-release term
   that is 1.0 on the day ``squeeze_type`` drops to 0 from >= 2 with
   ``histogram > 0`` (a bullish release) and decays linearly to 0 over the
   next 10 trading days. Clipped to [0, 1] where compression and a recent
   release overlap. Uses ``SqueezeUltra`` sub-parts (DAILY params).
2. ``trend_alignment`` (weight 0.30) — from the ``EmaFibStack`` preset
   ``zone_8_13_21``: 1.0 if bullish-aligned AND sloping up (``bull_aligned``
   and ``all_rising``); 0.5 if aligned only; 0 otherwise.
3. ``entry_zone`` (weight 0.30) — pullback proximity to the 8/13/21 zone
   (the deck's GTC ladder zone): ``max(0, 1 - |close - EMA13| /
   (1.5 * ATR14))`` — full credit at the zone mid, zero beyond 1.5 ATR.
   Zero (no credit) wherever ATR14 is undefined (warmup) or zero: a zone
   distance cannot be established there.

Causality: every input series is a sub-part of the truncation-invariant
indicator layer (``SqueezeUltra``, ``EmaFibStack``) or the Wilder ATR
primitive (trailing recursion), and every transform here is a trailing
forward pass (one-bar lags, forward-fills of PAST events, positional
day-counts). The composed ``system_score`` is held to the same layer-wide
truncation-invariance bar by ``tests/sleeves/H3/test_squeeze_ultra_truncation.py``
(planted-look-ahead self-test included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Wilder ATR from the audited clean-room primitives (single source for ATR
# math; the indicator layer itself builds on the same module).
from optionsr.indicators.tos._primitives import atr
from optionsr.indicators.tos.ema_fib_stack import EmaFibStack, EmaFibStackParams
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra

__all__ = [
    "ATR_LENGTH",
    "ENTRY_ZONE_ATR_MULT",
    "FEATURE_COLUMNS",
    "RELEASE_DECAY_DAYS",
    "compute_features",
    "entry_zone",
    "release_decay",
    "squeeze_context",
    "trend_alignment",
]

# Pre-registered constants (the deck's numbers; see the module docstring).
RELEASE_DECAY_DAYS = 10
ENTRY_ZONE_ATR_MULT = 1.5
ATR_LENGTH = 14
_COMPRESSION_WEIGHT = 0.25  # 0.25 * (squeeze_type / 3) while squeezing
_SQUEEZE_TYPE_MAX = 3.0
_RELEASE_FROM_TYPE = 2  # a release counts only from squeeze_type >= 2

# Component + diagnostic columns compute_features returns (besides trade_date).
FEATURE_COLUMNS: tuple[str, ...] = (
    "squeeze_context",
    "trend_alignment",
    "entry_zone",
    "squeeze_type",
    "release_decay",
)


def release_decay(squeeze_type: pd.Series, histogram: pd.Series) -> pd.Series:
    """Fired-release term: 1.0 on a bullish release day, linear to 0 over 10 days.

    A bullish release at bar ``t`` is ``squeeze_type[t] == 0`` with
    ``squeeze_type[t-1] >= 2`` and ``histogram[t] > 0``. The term is
    ``max(0, 1 - d / RELEASE_DECAY_DAYS)`` where ``d`` counts trading days
    since the MOST RECENT release (a new release restarts the decay); 0.0
    before any release. NaN histogram (warmup) never registers a release.
    """
    prev = squeeze_type.shift(1)
    fired = (squeeze_type == 0) & (prev >= _RELEASE_FROM_TYPE) & (histogram > 0)
    pos = np.arange(len(fired), dtype=float)
    last_release_pos = pd.Series(np.where(fired.to_numpy(), pos, np.nan), index=fired.index).ffill()
    days_since = pos - last_release_pos.to_numpy()  # NaN before the first release
    decay = 1.0 - days_since / float(RELEASE_DECAY_DAYS)
    out = pd.Series(np.clip(decay, 0.0, 1.0), index=squeeze_type.index, name="release_decay")
    return out.fillna(0.0)


def squeeze_context(squeeze_type: pd.Series, histogram: pd.Series) -> pd.Series:
    """Component 1 (weight 0.40): compression credit + release recency, in [0, 1]."""
    compression = _COMPRESSION_WEIGHT * (squeeze_type.astype(float) / _SQUEEZE_TYPE_MAX)
    raw = compression + release_decay(squeeze_type, histogram)
    return raw.clip(0.0, 1.0).rename("squeeze_context")


def trend_alignment(bull_aligned: pd.Series, all_rising: pd.Series) -> pd.Series:
    """Component 2 (weight 0.30): 1.0 aligned AND rising; 0.5 aligned only; else 0."""
    aligned = bull_aligned.astype(bool)
    rising = all_rising.astype(bool)
    values = np.where(aligned & rising, 1.0, np.where(aligned, 0.5, 0.0))
    return pd.Series(values, index=bull_aligned.index, name="trend_alignment")


def entry_zone(close: pd.Series, ema13: pd.Series, atr14: pd.Series) -> pd.Series:
    """Component 3 (weight 0.30): ``max(0, 1 - |close - EMA13| / (1.5 * ATR14))``.

    Zero credit wherever ATR14 is NaN (warmup) or non-positive — without a
    defined positive ATR there is no zone scale to measure proximity against.
    """
    denom = ENTRY_ZONE_ATR_MULT * atr14.astype(float)
    proximity = 1.0 - (close.astype(float) - ema13.astype(float)).abs() / denom
    out = proximity.clip(lower=0.0).where(denom > 0, other=0.0)
    return out.fillna(0.0).rename("entry_zone")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The three pre-registered components from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` +
    OHLCV, ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    squeeze = SqueezeUltra().compute(df).metadata  # DAILY params (Length=21)
    zone = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df).metadata
    atr14 = atr(df["high"], df["close"], df["low"], ATR_LENGTH)

    squeeze_type = squeeze["squeeze_type"]
    c1 = squeeze_context(squeeze_type, squeeze["histogram"])
    c2 = trend_alignment(zone["bull_aligned"], zone["all_rising"])
    c3 = entry_zone(df["close"], zone["ema_13"], atr14)

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "squeeze_context": c1.to_numpy(),
            "trend_alignment": c2.to_numpy(),
            "entry_zone": c3.to_numpy(),
            "squeeze_type": squeeze_type.astype(float).to_numpy(),
            "release_decay": release_decay(squeeze_type, squeeze["histogram"]).to_numpy(),
        }
    )
