"""TrueMomentum score components (deck-literal; TrueMomentum encoding, 2026-08-01).

The components below encode the deck's OWN automated trigger — the
``ST_TrueMomentumScore`` Buy bubble — implemented plainly, NOT tuned against
backtest results (the prereg discipline; the gate decides whether the deck's
edge claims survive). Every constant is the operator's published deck value,
reproduced (LOCK-040 D6.1 discipline — nothing here is LLM-chosen):

* ``total_score`` — the deck's own composite, computed by the clean-room
  ``TrueMomentumScore`` twin (``src/optionsr/indicators/tos/
  true_momentum_score.py``; the verbatim ThinkScript port of the study whose
  inputs slide 85 shows: atr length 14, atr mult10 = 0.33, atr mult20 = 0.45).
  Construction range is [-110, +110] (part maxima 45 + 20 + 35 + 5 + 5); the
  deck labels >= 100 "Max Bull" (slide 92).
* ``score_tier`` — the deck's two Buy-bubble tiers (slides 94, 96):
  tier 2 ("Trend Buy") = ``total_score > 95``; tier 1 (Bull-band buy) =
  ``75 <= total_score < 95`` (the printed reversal code, slide 94:
  ``[1] >= 75 and [1] < 95``; bubble band text "75-94"). DECK-LITERAL QUIRK:
  ``total_score == 95`` falls in NEITHER printed band (the deck prints
  "75-94" and "> 95") — encoded exactly as printed; flagged operator-pending
  in the etching.
* ``zone_credit`` — the tier's entry zone (slides 85, 94, 96): tier 2 pays in
  a 0.33 * ATR(14) zone around the 10 EMA; tier 1 pays in a 0.45 * ATR(14)
  zone around the 20 EMA ("Buy prints in a 0.33-ATR zone near the 10EMA";
  band membership is ``|close - ema| <= mult * atr``, symmetric and
  inclusive). The 10/20 EMAs are the twin's own ``ma_ema10`` / ``ma_ema20``
  sub-parts (the study's TREND-LOGIC MAs, slide 87); ATR(14) is the audited
  Wilder primitive (slide 85 input "atr length 14"). Zero credit wherever
  ATR14 is NaN (warmup) or non-positive — no zone scale exists there — or
  where no tier is active.
* ``buy_bubble`` — tier AND zone: the deck's green Buy bubble (slide 99:
  "green/red bubbles need no extra confirmation").

Composition (see ``primary_model``): ``system_score = total_score`` on
buy-bubble days, 0 otherwise — the deck's trigger is CONJUNCTIVE (the bubble
prints in the zone or not at all), so no LLM-chosen component weights exist;
the score's magnitude is the deck's own printed composite. Long side only in
v1 (the Trend Sell mirror at -75/-95, slide 96, is a future variant).

Causality: ``TrueMomentumScore`` is a sub-part of the truncation-invariant
indicator layer (leak-free WEEK higher-timeframe cadence included), ATR14 is
the trailing Wilder recursion, and every transform here is an elementwise
map. The composed ``system_score`` is held to the layer-wide
truncation-invariance bar by
``tests/sleeves/H3/test_true_momentum_truncation.py`` (planted-look-ahead
self-test included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Wilder ATR from the audited clean-room primitives (single source for ATR
# math; the indicator layer itself builds on the same module).
from optionsr.indicators.tos._primitives import atr
from optionsr.indicators.tos.true_momentum_score import TrueMomentumScore

__all__ = [
    "ATR_LENGTH",
    "BULL_TIER_MAX",
    "BULL_TIER_MIN",
    "FEATURE_COLUMNS",
    "MAX_TIER_MIN",
    "ZONE_ATR_MULT_EMA10",
    "ZONE_ATR_MULT_EMA20",
    "buy_bubble",
    "compute_features",
    "score_tier",
    "zone_credit",
]

# Deck constants, reproduced (slide citations in the module docstring).
BULL_TIER_MIN = 75.0  # Bull-band buy tier lower bound, inclusive (slides 92, 94)
BULL_TIER_MAX = 95.0  # Bull-band upper bound, EXCLUSIVE (slide 94: ">= 75 and < 95")
MAX_TIER_MIN = 95.0  # "Trend Buy" tier bound, EXCLUSIVE (slide 94: "Total Score > 95")
ZONE_ATR_MULT_EMA10 = 0.33  # tier-2 zone half-width, in ATRs (slides 85, 94)
ZONE_ATR_MULT_EMA20 = 0.45  # tier-1 zone half-width, in ATRs (slides 85, 94)
ATR_LENGTH = 14  # the study's "atr length" input (slide 85)

# Component + diagnostic columns compute_features returns (besides trade_date).
FEATURE_COLUMNS: tuple[str, ...] = (
    "buy_bubble",
    "score_tier",
    "zone_credit",
    "total_score",
    "zone_dist_atr",
)


def score_tier(total_score: pd.Series) -> pd.Series:
    """The deck's Buy-bubble tier: 2.0 Trend-Buy, 1.0 Bull-band, 0.0 none.

    Tier 2 = ``total_score > 95`` (slide 94 "Total Score > 95"); tier 1 =
    ``75 <= total_score < 95`` (slide 94 printed code). ``total_score == 95``
    is in NEITHER band — the deck-literal gap (see the module docstring).
    NaN ``total_score`` (warmup) earns no tier.
    """
    ts = total_score.astype(float)
    values = np.where(
        ts > MAX_TIER_MIN,
        2.0,
        np.where((ts >= BULL_TIER_MIN) & (ts < BULL_TIER_MAX), 1.0, 0.0),
    )
    values = np.where(np.isnan(ts.to_numpy()), 0.0, values)
    return pd.Series(values, index=total_score.index, name="score_tier")


def zone_credit(
    close: pd.Series,
    ema10: pd.Series,
    ema20: pd.Series,
    atr14: pd.Series,
    tier: pd.Series,
) -> pd.Series:
    """The tier's entry-zone membership, in {0.0, 1.0}.

    Tier 2: ``|close - ema10| <= 0.33 * ATR14``; tier 1:
    ``|close - ema20| <= 0.45 * ATR14`` (slides 85, 94, 96 — symmetric band,
    boundary inclusive). Zero where no tier is active or where ATR14 is NaN
    (warmup) or non-positive — without a defined positive ATR there is no
    zone scale to measure membership against.
    """
    scale = atr14.astype(float)
    dist10 = (close.astype(float) - ema10.astype(float)).abs()
    dist20 = (close.astype(float) - ema20.astype(float)).abs()
    in10 = dist10 <= ZONE_ATR_MULT_EMA10 * scale
    in20 = dist20 <= ZONE_ATR_MULT_EMA20 * scale
    t = tier.astype(float).to_numpy()
    values = np.where(
        (t == 2.0) & in10.fillna(False).to_numpy(),
        1.0,
        np.where((t == 1.0) & in20.fillna(False).to_numpy(), 1.0, 0.0),
    )
    values = np.where((scale > 0).to_numpy(), values, 0.0)
    return pd.Series(values, index=close.index, name="zone_credit")


def buy_bubble(tier: pd.Series, zone: pd.Series) -> pd.Series:
    """The deck's green Buy bubble: tier active AND in the tier's zone."""
    values = np.where(
        (tier.astype(float).to_numpy() > 0.0) & (zone.astype(float).to_numpy() == 1.0),
        1.0,
        0.0,
    )
    return pd.Series(values, index=tier.index, name="buy_bubble")


def _zone_dist_atr(
    close: pd.Series,
    ema10: pd.Series,
    ema20: pd.Series,
    atr14: pd.Series,
    tier: pd.Series,
) -> pd.Series:
    """Diagnostic: distance to the ACTIVE tier's EMA, in ATRs (NaN when none)."""
    scale = atr14.astype(float)
    dist10 = (close.astype(float) - ema10.astype(float)).abs() / scale
    dist20 = (close.astype(float) - ema20.astype(float)).abs() / scale
    t = tier.astype(float).to_numpy()
    values = np.where(t == 2.0, dist10.to_numpy(), np.where(t == 1.0, dist20.to_numpy(), np.nan))
    values = np.where((scale > 0).to_numpy(), values, np.nan)
    return pd.Series(values, index=close.index, name="zone_dist_atr")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The deck-literal bubble components from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` +
    OHLCV, ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    score = TrueMomentumScore().compute(df).metadata  # DAILY branch (canonical)
    total_score = score["total_score"]
    ema10 = score["ma_ema10"]
    ema20 = score["ma_ema20"]
    atr14 = atr(df["high"], df["close"], df["low"], ATR_LENGTH)

    tier = score_tier(total_score)
    zone = zone_credit(df["close"], ema10, ema20, atr14, tier)
    bubble = buy_bubble(tier, zone)

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "buy_bubble": bubble.to_numpy(),
            "score_tier": tier.to_numpy(),
            "zone_credit": zone.to_numpy(),
            "total_score": total_score.astype(float).to_numpy(),
            "zone_dist_atr": _zone_dist_atr(df["close"], ema10, ema20, atr14, tier).to_numpy(),
        }
    )
