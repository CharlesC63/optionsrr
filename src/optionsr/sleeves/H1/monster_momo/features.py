"""Monster-MOMO swing-lane components (operative-source encoding, 2026-08-02).

The components below encode the deck's OWN daily swing-lane trigger — the
``ST_MomentumContinuation`` scan — implemented plainly, NOT tuned against
backtest results (the prereg discipline; the gate decides whether the deck's
edge claims survive). Every constant traces to an operative source, the deck,
the extraction memo, or a cited existing repo value — nothing is LLM-chosen
(LOCK-040 D6.1).

OPERATIVE SOURCE (provenance hierarchy): the in-repo verbatim ThinkScript —
``docs/indicators/originals/ORIGINALS_thinkscript.md`` §4 ("Momentum
Continuation", lines 340-376) and §5 ("Momentum Reversal", lines 378-408) —
OUTRANKS slide prose wherever they conflict (the true_momentum precedent).
Deck: "Monster MOMO June 7 Class Slides-2.pdf" (sha256
``ca6aa71a92996143347baf05c24d399651c463d21a57ddc171cbf79e0b3011fc``, class
2025-06-07, 119 slides); extraction memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` §2.6.

The trigger column ``mc_buy`` is the operative scan boolean itself
(§4:374 ``plot BuyScan = buy`` with ``buy = PH <= signalWindow and volume >
VA and Diff >= 0``, §4:361) at the deck's configuration
``ST_MomentumContinuation(both, yes, yes, 5)`` — the clean-room twin's
canonical DAILY defaults (``signalWindow=5``, ``useVolume=yes``; the first
two inputs are chart-display-only). The deck runs this scan DAILY for the
swing lane ("rare — pay attention", slides 20/23/27) and intersects Weeklys
(slides 28/37) — universe filters are superseded by ``universe_policy``
doctrine (see spec.yaml).

Confirmation-feature columns (LOCK-034 D2: meta-labeler features only, NEVER
standalone triggers):

* ``grey`` — the MC twin's no-signal candle state (operative bar coloring
  §4:371): the GBTS pullback phase, degraded to DAILY (the taught 30M GBTS
  timing is not lake-feasible — memo §2.6 LAKE FEASIBILITY).
* ``in_pocket_bull`` / ``close_in_pocket_bull`` — the FibPocket twin's
  50-61.8% retracement pocket membership (deck slides 83-85; anchor
  parameterization OPERATOR-PENDING in the twin).
* ``squeeze_type`` — the SqueezeUltra compression ladder (0-3), raw: the
  deck's favorite setup is "a squeeze that turns into MOMO" (slide 91).
* ``ema8_above_rising`` — close above a RISING EMA8 (the operator-confirmed
  mechanical entry-filter component, ``MovAvgExponential`` length=8 —
  b7c2499 / docs/sleeves/catalog.md:47).
* ``close_above_ema21`` / ``ema8_gt_ema21`` — the 21 EMA trail side and the
  8/21 alignment ("trail the 21 EMA" — slides 18-19, 67; "reversal can be a
  pause while the 8/21 EMAs stay aligned" — slides 18/22: the pause language
  is slide 18, the 8/21-alignment condition slide 22; slide 80 shows the
  arrow-amid-blue + grey-first form).

MomentumReversal wiring (deck slide 70 — SETTLED as BOTH roles, memo §2.6):

* ``mr_signal`` — the twin's gated ReversalBuy/Sell arrows in {-1, 0, +1}
  (§5:396-407, incl. the scan plots). Role 1: THE exit signal ("the REVERSAL
  arrow is the exit" — slides 18-19, 67, 70, 80; see spec.yaml exit_policy).
  Role 2: the standalone reversal-entry raw trigger (own SellScan, slide
  101) — chartering that lane as its own campaign family is an operator act
  (future variant; the true_momentum bear-side precedent).
* ``bars_since_mc_buy`` — bars since the most recent daily ``mc_buy`` (0.0
  on a trigger day; NaN before the first): the "requires prior monster
  momentum" ingredient of the reversal entry (slide 68). The deck publishes
  NO window for that conjunction, so the counter is exposed raw and the
  window is OPERATOR-PENDING (spec.yaml header) — encoding a cutoff here
  would be an invented number.

Causality: every input series is a sub-part of the truncation-invariant
indicator layer; ``bars_since_mc_buy`` is a forward-fill over PAST trigger
bars; every other transform is elementwise. The composed ``system_score`` is
held to the layer-wide truncation-invariance bar by
``tests/sleeves/H1/test_monster_momo_truncation.py`` (planted-look-ahead
self-test included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos.fib_pocket import FibPocket
from optionsr.indicators.tos.momentum_continuation import MomentumContinuation
from optionsr.indicators.tos.momentum_reversal import MomentumReversal
from optionsr.indicators.tos.mov_avg_exponential import (
    MovAvgExponential,
    MovAvgExponentialParams,
)
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra

__all__ = [
    "EMA_ENTRY_LENGTH",
    "EMA_TRAIL_LENGTH",
    "FEATURE_COLUMNS",
    "bars_since_last",
    "compute_features",
]

# Deck constants, reproduced (citations per constant; nothing LLM-chosen):
EMA_ENTRY_LENGTH = 8  # the Monster-MOMO EMA8 entry-filter length (operator-
#   confirmed deck constant, b7c2499; docs/sleeves/catalog.md:47 — already the
#   MovAvgExponential twin's documented default).
EMA_TRAIL_LENGTH = 21  # the deck's trailing/exit EMA ("trail the 21 EMA",
#   slides 18-19, 67, 80; memo §2.6 exit).

# Component columns compute_features returns (besides trade_date). mc_buy is
# the PRIMARY trigger column; everything after it is confirmation/exit-side
# surface per the D2 roles documented in the module docstring.
FEATURE_COLUMNS: tuple[str, ...] = (
    "mc_buy",
    "mc_sell",
    "mc_both_fired",
    "grey",
    "in_pocket_bull",
    "close_in_pocket_bull",
    "squeeze_type",
    "ema8_above_rising",
    "close_above_ema21",
    "ema8_gt_ema21",
    "mr_signal",
    "bars_since_mc_buy",
)


def bars_since_last(flag: pd.Series) -> pd.Series:
    """Bars since ``flag`` was last 1.0 (0.0 on a flag bar; NaN before the first).

    Causal: a forward-fill of PAST flag positions only — the value at bar
    ``t`` depends on bars ``0..t``. No window constant involved (the deck
    publishes none for the slide-68 "prior monster momentum" requirement;
    the cutoff is OPERATOR-PENDING and applied downstream, never here).
    """
    n = len(flag)
    positions = pd.Series(
        np.where(flag.astype(float).to_numpy() == 1.0, np.arange(n, dtype=float), np.nan),
        index=flag.index,
    ).ffill()
    out = np.arange(n, dtype=float) - positions.to_numpy()
    return pd.Series(out, index=flag.index, name="bars_since_last")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The swing-lane component columns from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` + OHLCV,
    ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    mc = MomentumContinuation().compute(df).metadata  # canonical DAILY defaults
    mr = MomentumReversal().compute(df)  # canonical DAILY defaults
    squeeze = SqueezeUltra().compute(df).metadata
    pocket = FibPocket().compute(df).metadata  # deck ratios; anchor OP-PENDING
    ema8 = MovAvgExponential(MovAvgExponentialParams(length=EMA_ENTRY_LENGTH)).compute(df).metadata
    ema21 = MovAvgExponential(MovAvgExponentialParams(length=EMA_TRAIL_LENGTH)).compute(df).metadata

    mc_buy = mc["buy"].astype(float)
    ema8_gt_ema21 = (ema8["ema"] > ema21["ema"]).astype(float)

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "mc_buy": mc_buy.to_numpy(),
            "mc_sell": mc["sell"].astype(float).to_numpy(),
            "mc_both_fired": mc["both_fired"].astype(float).to_numpy(),
            "grey": mc["grey"].astype(float).to_numpy(),
            "in_pocket_bull": pocket["in_pocket_bull"].astype(float).to_numpy(),
            "close_in_pocket_bull": pocket["close_in_pocket_bull"].astype(float).to_numpy(),
            "squeeze_type": squeeze["squeeze_type"].astype(float).to_numpy(),
            "ema8_above_rising": ema8["above_rising"].astype(float).to_numpy(),
            "close_above_ema21": ema21["above"].astype(float).to_numpy(),
            "ema8_gt_ema21": ema8_gt_ema21.to_numpy(),
            "mr_signal": mr.values.astype(float).to_numpy(),
            "bars_since_mc_buy": bars_since_last(mc_buy).to_numpy(),
        }
    )
