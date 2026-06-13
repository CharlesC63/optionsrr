"""Weekly-Wires score components (pre-registered; PR-SYS-WIRES-046).

The three components below are the handoff's pre-registered formula —
implemented plainly, NOT tuned against backtest results (the prereg
discipline; the gate decides whether the deck's edge claims survive).
Each component is daily, per ticker, in ``[0, 1]``:

1. ``trend_qual`` (weight 0.30) — close above the WEEKLY 21 EMA -> 1.0,
   else 0. The weekly EMA is the cadence-correct committed/developing
   recursion (``indicators.tos._primitives.weekly_ema``): the committed
   state steps once per completed ISO week and the running week contributes
   one developing step — never a per-daily-bar recursion (the documented
   ~5x over-smoothing cadence bug the TM port fixed).
2. ``level_proximity`` (weight 0.45) — distance of the session LOW to the
   NEAREST support level among {weekly L1, weekly L2, monthly L1,
   monthly L2} (``QuantPivots`` WEEK + the PR-IND-GAPS-040 MONTH period;
   deck params: averaging 30, ``H2L2_SD = 1.0``):
   ``max(0, 1 - dist / ATR14)``. Days whose low undercuts the level by more
   than 0.25 * ATR14 score 0 — a broken level is not a test. Zero credit
   where ATR14 is undefined/non-positive or no level is published yet
   (the QuantPivots 30-completed-periods warmup).
3. ``first_test`` (weight 0.25) — today's TOUCH ordinal for that nearest
   level within its own period: 1.0 when today's low is within 0.5 * ATR14
   of the level and no prior session low this week/month came within
   0.5 * ATR14 of it (the FIRST touch); 0.5 for the second touch; 0 beyond —
   and 0 when today does not touch at all (the deck: "initial tests" —
   strong trends hold L1; flushes reach L2).

Reachability (the #154/#156 lessons, by construction): a textbook deck
setup — above the weekly 21 EMA, first touch of an untested weekly L2
within 0.3 * ATR — scores at least ``30 + 45*0.7 + 25 = 86.5``, above every
cell of the pre-registered ``[50..70]`` grid; the three components are
simultaneously satisfiable on the same bar because trend, level test and
first touch co-occur in the deck's own examples. A perfect level test
WITHOUT the trend qualifier sums to exactly 70 and does not cross ``>``.
Both properties are pinned by ``tests/sleeves/H2/test_weekly_wires_components.py``.

Causality: levels and the weekly EMA come from the truncation-invariant
indicator layer / cadence primitives (completed prior periods + the current
period's own open/close), ATR14 is the trailing Wilder recursion, and the
touch ordinals count only PRIOR sessions of the same period (a per-period
cumulative sum of past touch flags). The composed ``system_score`` is held
to the layer-wide truncation-invariance bar by
``tests/sleeves/H2/test_weekly_wires_truncation.py`` (planted-look-ahead
self-test included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Wilder ATR + the weekly-cadence EMA from the audited clean-room primitives
# (single source for ATR math and the weekly-EMA cadence convention; the
# indicator layer itself builds on the same module).
from optionsr.indicators.tos._primitives import atr, iso_week_id, weekly_ema
from optionsr.indicators.tos.quant_pivots import QuantPivots, QuantPivotsParams

__all__ = [
    "ATR_LENGTH",
    "BROKEN_LEVEL_ATR_MULT",
    "FEATURE_COLUMNS",
    "TOUCH_ATR_MULT",
    "WEEKLY_EMA_LENGTH",
    "compute_features",
    "first_test",
    "level_proximity",
    "level_touch",
    "prior_period_tests",
    "trend_qual",
]

# Pre-registered constants (the deck's numbers; see the module docstring).
WEEKLY_EMA_LENGTH = 21
ATR_LENGTH = 14
BROKEN_LEVEL_ATR_MULT = 0.25  # low under the level by > 0.25*ATR = broken, not a test
TOUCH_ATR_MULT = 0.5  # a touch = session low within 0.5*ATR of the level
_SECOND_TEST_CREDIT = 0.5

# Component + diagnostic columns compute_features returns (besides trade_date).
FEATURE_COLUMNS: tuple[str, ...] = (
    "trend_qual",
    "level_proximity",
    "first_test",
    "weekly_ema_21",
    "nearest_level",
    "prior_tests",
)


def trend_qual(close: pd.Series, weekly_ema21: pd.Series) -> pd.Series:
    """Component 1 (weight 0.30): close above the weekly 21 EMA -> 1.0, else 0."""
    above = close.astype(float) > weekly_ema21.astype(float)
    return above.astype(float).rename("trend_qual")


def level_proximity(low: pd.Series, level: pd.Series, atr14: pd.Series) -> pd.Series:
    """Component 2 (weight 0.45): ``max(0, 1 - |low - level| / ATR14)``.

    Zero credit where the low undercuts the level by more than
    ``BROKEN_LEVEL_ATR_MULT * ATR14`` (a broken level is not a test), where
    ATR14 is NaN (warmup) or non-positive — without a defined positive ATR
    there is no scale to measure proximity against — and where no level is
    published (NaN level, the QuantPivots warmup).
    """
    low_f = low.astype(float)
    lvl = level.astype(float)
    denom = atr14.astype(float)
    proximity = (1.0 - (low_f - lvl).abs() / denom).clip(lower=0.0)
    broken = (lvl - low_f) > BROKEN_LEVEL_ATR_MULT * denom
    out = proximity.where(~broken, other=0.0).where(denom > 0, other=0.0)
    return out.fillna(0.0).rename("level_proximity")


def level_touch(low: pd.Series, level: pd.Series, atr14: pd.Series) -> pd.Series:
    """Touch flag: the session low is within ``0.5 * ATR14`` of the level.

    False where the level is unpublished (NaN) or ATR14 is NaN/non-positive —
    a touch needs both a level to touch and a scale to judge "within" by.
    """
    dist = (low.astype(float) - level.astype(float)).abs()
    touched = (dist <= TOUCH_ATR_MULT * atr14.astype(float)) & (atr14 > 0) & level.notna()
    return touched.rename("level_touch")


def prior_period_tests(touched: pd.Series, period_key: np.ndarray) -> pd.Series:
    """Count of PRIOR sessions in the same period whose low touched the level.

    A per-period cumulative sum of past touch flags: the value at bar ``t``
    counts touches strictly before ``t`` within ``t``'s own period (week or
    month), so it is causal and resets at every period boundary.
    """
    touched_f = touched.astype(float)
    cumulative = touched_f.groupby(np.asarray(period_key)).cumsum()
    return (cumulative - touched_f).rename("prior_tests")


def first_test(touched: pd.Series, prior_tests: pd.Series) -> pd.Series:
    """Component 3 (weight 0.25): today's touch ordinal — 1.0 / 0.5 / 0.

    1.0 when today touches an UNTESTED level (zero prior touches this
    period), ``0.5`` on the second touch, 0 beyond — and 0 when today does
    not touch at all (no-level/NaN days resolve to 0 through both paths).
    """
    prior = prior_tests.astype(float).to_numpy()
    ordinal = np.where(prior == 0, 1.0, np.where(prior == 1, _SECOND_TEST_CREDIT, 0.0))
    values = np.where(touched.astype(bool).to_numpy(), ordinal, 0.0)
    return pd.Series(values, index=touched.index, name="first_test")


def _month_key(index: pd.DatetimeIndex) -> np.ndarray:
    """Calendar-month grouping key (``year*100 + month``) — QuantPivots' MONTH key."""
    return index.year.to_numpy() * 100 + index.month.to_numpy()


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The three pre-registered components from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` +
    OHLCV, ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.

    The nearest-level selection is deterministic: candidate distances are
    ``|low - level|`` over {weekly L1, weekly L2, monthly L1, monthly L2}
    in that priority order (ties go to the earlier stream: weekly before
    monthly, L1 before L2). Days where no level is published yet (both
    QuantPivots periods still inside their 30-completed-periods warmup)
    carry NaN ``nearest_level`` / ``prior_tests`` diagnostics and earn zero
    component credit.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    # Deck params: weekly + monthly Quant Pivots (averaging 30, k = 1.0 — the
    # QuantPivotsParams defaults the import audit verified for Weekly Wires).
    weekly = QuantPivots().compute(df).metadata
    monthly = QuantPivots(QuantPivotsParams(analysis_period="MONTH")).compute(df).metadata
    atr14 = atr(df["high"], df["close"], df["low"], ATR_LENGTH)

    week_key = iso_week_id(df.index)
    month_key = _month_key(df.index)
    ema_w = pd.Series(
        weekly_ema(df["close"].to_numpy(dtype=float), week_key, WEEKLY_EMA_LENGTH),
        index=df.index,
    )

    c1 = trend_qual(df["close"], ema_w)

    low = df["low"]
    streams: tuple[tuple[pd.Series, np.ndarray], ...] = (
        (weekly["l1"], week_key),
        (weekly["l2"], week_key),
        (monthly["l1"], month_key),
        (monthly["l2"], month_key),
    )
    touches = [level_touch(low, lvl, atr14) for lvl, _ in streams]
    level_arr = np.column_stack([lvl.to_numpy(dtype=float) for lvl, _ in streams])
    touch_arr = np.column_stack([t.to_numpy(dtype=bool) for t in touches])
    prior_arr = np.column_stack(
        [
            prior_period_tests(t, key).to_numpy(dtype=float)
            for t, (_, key) in zip(touches, streams, strict=True)
        ]
    )

    dist = np.abs(low.to_numpy(dtype=float)[:, None] - level_arr)
    no_level = np.isnan(dist).all(axis=1)
    choice = np.where(np.isnan(dist), np.inf, dist).argmin(axis=1)
    rows = np.arange(len(df))
    nearest = level_arr[rows, choice]
    chosen_touch = touch_arr[rows, choice]
    chosen_prior = prior_arr[rows, choice]
    nearest[no_level] = np.nan
    chosen_touch[no_level] = False
    chosen_prior[no_level] = np.nan

    nearest_s = pd.Series(nearest, index=df.index)
    touch_s = pd.Series(chosen_touch, index=df.index)
    prior_s = pd.Series(chosen_prior, index=df.index)

    c2 = level_proximity(low, nearest_s, atr14)
    c3 = first_test(touch_s, prior_s)

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "trend_qual": c1.to_numpy(),
            "level_proximity": c2.to_numpy(),
            "first_test": c3.to_numpy(),
            "weekly_ema_21": ema_w.to_numpy(),
            "nearest_level": nearest_s.to_numpy(),
            "prior_tests": prior_s.to_numpy(),
        }
    )
