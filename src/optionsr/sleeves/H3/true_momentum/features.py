"""TrueMomentum Buy-bubble components (operative-source encoding, 2026-08-01).

The components below encode the deck's OWN automated trigger — the
``ST_TrueMomentumScore`` Buy bubble — implemented plainly, NOT tuned against
backtest results (the prereg discipline; the gate decides whether the deck's
edge claims survive). Every constant is the operator's published deck value,
reproduced (LOCK-040 D6.1 discipline — nothing here is LLM-chosen).

OPERATIVE SOURCE (provenance hierarchy): the in-repo verbatim ThinkScript of
the study itself — ``docs/indicators/originals/ORIGINALS_thinkscript.md``
section 11, lines 1339-1366 ("PULLBACK BUY/SELL LOGIC") — OUTRANKS slide
prose wherever they conflict (the extraction's own code-over-slide
precedent). The bull-side predicates are transcribed from it verbatim:

* Inputs (lines 1341-1343, = slide 85): ``ATRLength = 14``,
  ``ATRMult10 = 0.33``, ``ATRMult20 = 0.45``.
* Zone membership (lines 1347-1348) — anchored on the bar's LOW::

      near10_bull = AbsValue(low - EMA10) <= atrVal * ATRMult10
      near20_bull = AbsValue(low - EMA20) <= atrVal * ATRMult20

* Pullback conditions (lines 1351-1352) — OVERLAPPING bands (a score of
  exactly 95 is in BOTH; the slide-prose labels "75-94" / "> 95" are
  marketing shorthand the operative code contradicts)::

      MaxBullPullback = totalScore >= 95 and near10_bull
      BullPullback    = totalScore >= 75 and totalScore < 100 and near20_bull

* Edge trigger (lines 1355-1356) — a bubble prints only on the FIRST bar of
  its condition; continuation days print nothing::

      newMaxBullPB = MaxBullPullback and !MaxBullPullback[1]
      newBullPB    = BullPullback    and !BullPullback[1]

* Buy bubble = ``newMaxBullPB or newBullPB`` (the AddChartBubble calls,
  lines 1368-1374; slide 99: "green/red bubbles need no extra confirmation").

The band bounds are DISTINCT from the white reversal-bubble code (slides
95/97; lines 1360-1361), which describes score COLLAPSES (e.g.
``FromBullToWeak = totalScore[1] >= 75 and totalScore[1] < 95 and
totalScore <= 55``) — that block is not part of the Buy-bubble trigger and
is not encoded here.

``total_score`` and the 10/20 EMAs come from the clean-room
``TrueMomentumScore`` twin (``src/optionsr/indicators/tos/
true_momentum_score.py`` — the CI-verified port of the same study; total
range [-110, +110], part maxima 45 + 20 + 35 + 5 + 5); ATR(14) is the
audited Wilder primitive. NaN handling: a NaN ``total_score`` or NaN ATR
(warmup) satisfies no predicate — ThinkScript's undefined-compares-false,
matched by pandas' NaN-compares-false.

Composition (see ``primary_model``): ``system_score = total_score`` on
NEW-bubble days (the first bar of a pullback condition), 0 otherwise — the
trigger is the deck's own conjunction plus the operative edge gate, so no
LLM-chosen component weights exist. Long side only in v1 (the bear-side
mirror, lines 1349/1353-1354, is a future variant).

Causality: ``TrueMomentumScore`` is a sub-part of the truncation-invariant
indicator layer (leak-free WEEK higher-timeframe cadence included), ATR14 is
the trailing Wilder recursion, the edge gate looks one bar BACK, and every
other transform here is an elementwise map. The composed ``system_score`` is
held to the layer-wide truncation-invariance bar by
``tests/sleeves/H3/test_true_momentum_truncation.py`` (planted-look-ahead
self-test included).
"""

from __future__ import annotations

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
    "bull_pullback",
    "buy_bubble",
    "compute_features",
    "first_bar",
    "max_bull_pullback",
    "near_zone",
]

# Deck constants, reproduced from the operative ThinkScript (docs/indicators/
# originals/ORIGINALS_thinkscript.md; line citations per constant).
BULL_TIER_MIN = 75.0  # BullPullback lower bound, INCLUSIVE (:1352 ">= 75")
BULL_TIER_MAX = 100.0  # BullPullback upper bound, EXCLUSIVE (:1352 "< 100")
MAX_TIER_MIN = 95.0  # MaxBullPullback bound, INCLUSIVE (:1351 ">= 95")
ZONE_ATR_MULT_EMA10 = 0.33  # ATRMult10 (:1342, = slide 85)
ZONE_ATR_MULT_EMA20 = 0.45  # ATRMult20 (:1343, = slide 85)
ATR_LENGTH = 14  # ATRLength (:1341, = slide 85)

# Component columns compute_features returns (besides trade_date) — one per
# operative ThinkScript def on the bull side, plus the twin's total_score.
FEATURE_COLUMNS: tuple[str, ...] = (
    "buy_bubble",
    "max_bull_pullback",
    "bull_pullback",
    "near10_bull",
    "near20_bull",
    "total_score",
)


def near_zone(low: pd.Series, ema: pd.Series, atr_val: pd.Series, mult: float) -> pd.Series:
    """Zone membership per the original (:1347-1348), in {0.0, 1.0}.

    ``AbsValue(low - ema) <= atr_val * mult`` — anchored on the bar's LOW,
    boundary inclusive. NaN ``ema`` or NaN ``atr_val`` (warmup) compares
    false, exactly like ThinkScript's undefined values.
    """
    dist = (low.astype(float) - ema.astype(float)).abs()
    member = dist <= mult * atr_val.astype(float)
    return pd.Series(
        member.fillna(False).to_numpy().astype(float), index=low.index, name="near_zone"
    )


def max_bull_pullback(total_score: pd.Series, near10: pd.Series) -> pd.Series:
    """``MaxBullPullback = totalScore >= 95 and near10_bull`` (:1351), in {0, 1}.

    The bound is INCLUSIVE — the slide-prose label "> 95" is contradicted by
    the operative code. NaN ``total_score`` (warmup) satisfies nothing.
    """
    ts = total_score.astype(float)
    cond = (ts >= MAX_TIER_MIN) & (near10.astype(float) == 1.0)
    return pd.Series(
        cond.to_numpy().astype(float), index=total_score.index, name="max_bull_pullback"
    )


def bull_pullback(total_score: pd.Series, near20: pd.Series) -> pd.Series:
    """``BullPullback = totalScore >= 75 and totalScore < 100 and near20_bull`` (:1352).

    In {0.0, 1.0}. The bands OVERLAP: a score of exactly 95 (in the 0.45-ATR
    EMA20 zone) is a valid BullPullback AND (in the 0.33-ATR EMA10 zone) a
    valid MaxBullPullback — the slide-prose "75-94" label is contradicted by
    the operative code's ``< 100``. NaN ``total_score`` satisfies nothing.
    """
    ts = total_score.astype(float)
    cond = (ts >= BULL_TIER_MIN) & (ts < BULL_TIER_MAX) & (near20.astype(float) == 1.0)
    return pd.Series(cond.to_numpy().astype(float), index=total_score.index, name="bull_pullback")


def first_bar(cond: pd.Series) -> pd.Series:
    """The operative edge gate ``cond and !cond[1]`` (:1355-1356), in {0, 1}.

    True only on the FIRST bar of each contiguous run of ``cond``; the prior
    bar's value is 0 before the series starts (ThinkScript's undefined
    history). Looks one bar BACK only — causal by construction.
    """
    c = cond.astype(float) == 1.0
    edge = c & ~c.shift(1, fill_value=False)
    return pd.Series(edge.to_numpy().astype(float), index=cond.index, name="first_bar")


def buy_bubble(new_max_bull: pd.Series, new_bull: pd.Series) -> pd.Series:
    """The green Buy bubble: ``newMaxBullPB or newBullPB`` (:1355-1356, 1368-1374)."""
    fired = (new_max_bull.astype(float) == 1.0) | (new_bull.astype(float) == 1.0)
    return pd.Series(fired.to_numpy().astype(float), index=new_max_bull.index, name="buy_bubble")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The operative bubble components from one ticker's daily bars.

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

    near10 = near_zone(df["low"], ema10, atr14, ZONE_ATR_MULT_EMA10)
    near20 = near_zone(df["low"], ema20, atr14, ZONE_ATR_MULT_EMA20)
    max_bull = max_bull_pullback(total_score, near10)
    bull = bull_pullback(total_score, near20)
    bubble = buy_bubble(first_bar(max_bull), first_bar(bull))

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "buy_bubble": bubble.to_numpy(),
            "max_bull_pullback": max_bull.to_numpy(),
            "bull_pullback": bull.to_numpy(),
            "near10_bull": near10.to_numpy(),
            "near20_bull": near20.to_numpy(),
            "total_score": total_score.astype(float).to_numpy(),
        }
    )
