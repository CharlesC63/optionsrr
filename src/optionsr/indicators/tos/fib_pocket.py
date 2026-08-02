"""FibPocket — the 50-61.8% retracement pocket (Monster-MOMO deck component).

Provenance
----------
Deck component, NOT a ThinkScript port: the Monster MOMO deck (class
2025-06-07, 119 slides, sha256
``ca6aa71a92996143347baf05c24d399651c463d21a57ddc171cbf79e0b3011fc``; memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` §2.6) teaches
entering on a "grey" (no-signal) retracement into the **50-61.8% fib pocket**
of the prior swing (slides 83-85) — the GBTS pullback zone. There is no script
block for it in ``docs/indicators/originals/ORIGINALS_thinkscript.md`` (the
platform draws fib retracements as a manual tool), and the 2026-08-01
extraction memo's missing-component list item 1 records the absence of any fib
engine in the layer (four-probe verified there).

Deck-pinned constants — the ONLY numbers the deck publishes for this tool:
the two pocket ratios ``0.50`` and ``0.618`` (slides 83-85).

OPERATOR-PENDING anchor parameterization
----------------------------------------
The deck never defines the swing-detection algorithm that anchors the pocket
(the slides draw the prior swing by hand). Two consequences, per the
zero-invented-numbers discipline (LOCK-040 D6.1):

* The anchor is **injectable**: the pure :func:`compute_pocket` seam takes any
  pair of causal anchor series (plus their recency counters), so a sleeve or
  the operator can wire a different swing definition without touching this
  module.
* The **default** anchor is the ``SwingLevels`` clean-room twin — the repo's
  only operative swing-detection port (originals §10, the operator platform's
  own study) — at its canonical ``(look_forward=100, look_backward=100)``
  parameters. Whether the Monster-MOMO pocket should anchor to THIS swing
  definition (and at what lookback) is an **operator call**, flagged
  OPERATOR-PENDING in the monster_momo etching; nothing here resolves it.

Semantics
---------
Anchors are the causal latched levels ``swing_high`` / ``swing_low`` (a pivot
enters the latch only at its confirmation bar ``k + look_forward``; see
``swing_levels.py`` — no repaint). With ``rng = anchor_high - anchor_low``:

* ``bull_leg`` — the swing HIGH is the more recently confirmed pivot
  (``bars_since_swing_high < bars_since_swing_low``) and ``rng > 0``: the last
  structural leg was an UP-leg; its retracement pocket lies below the high::

      pocket_upper_bull = anchor_high - 0.50  * rng   (the 50% level)
      pocket_lower_bull = anchor_high - 0.618 * rng   (the 61.8% level)

* ``bear_leg`` — mirror (swing LOW more recent): the retracement pocket lies
  above the low::

      pocket_lower_bear = anchor_low + 0.50  * rng
      pocket_upper_bear = anchor_low + 0.618 * rng

* Membership is exposed in TWO geometric flavors, neither privileged (which
  flavor arms GBTS is an operator call, not encodable from the deck):

  - ``in_pocket_*`` — the bar's [low, high] range OVERLAPS the pocket;
  - ``close_in_pocket_*`` — the CLOSE lies inside the pocket (inclusive).

  Both are gated by their leg flag. ``rng > 0`` and the strict ``<`` recency
  comparisons are geometric validity conditions, not invented thresholds; an
  equal-recency tie (both pivots confirmed on the same bar) is direction-
  undecidable and yields no leg.

Pocket LEVEL series are pure functions of the two anchors and are exposed
wherever the anchors are defined (independent of leg direction); NaN anchors
(before the first confirmations) propagate NaN levels, and every comparison
against NaN is False — the layer's ThinkScript-matching convention.

Causality
---------
The anchors are the truncation-invariant SwingLevels latched levels; every
transform here is elementwise. Enforced forever via ``ALL_INDICATORS`` by
``tests/indicators/tos/test_truncation_invariance.py`` (dense multi-frame +
planted-look-ahead self-test) and the intraday-branch suite.

Primary value
-------------
``values`` — int8 signal: ``+1`` where ``in_pocket_bull``, ``-1`` where
``in_pocket_bear``, else ``0`` (the leg flags are mutually exclusive by the
strict recency comparisons, so no tie rule is needed).

Metadata (named numeric feature surface)
----------------------------------------
``anchor_high`` / ``anchor_low`` — the latched anchor levels used.
``bull_leg`` / ``bear_leg``      — 0/1 leg-direction validity flags.
``pocket_upper_bull`` / ``pocket_lower_bull`` — up-leg retracement pocket.
``pocket_upper_bear`` / ``pocket_lower_bear`` — down-leg retracement pocket.
``in_pocket_bull`` / ``close_in_pocket_bull`` — 0/1 membership (overlap/close).
``in_pocket_bear`` / ``close_in_pocket_bear`` — mirrors.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos.swing_levels import SwingLevels, SwingLevelsParams

# Deck-pinned pocket ratios (Monster MOMO slides 83-85) — the only numbers the
# deck publishes for this tool.
RATIO_NEAR = 0.50
RATIO_FAR = 0.618


@dataclass(frozen=True)
class FibPocketParams:
    """Parameters for the FibPocket retracement engine.

    Attributes:
        look_forward: SwingLevels confirmation lookahead for the DEFAULT
            anchor (pivot latched at ``k + look_forward``). Default 100 — the
            SwingLevels twin's canonical operative parameter (originals §10),
            an existing repo value; the anchor parameterization itself is
            OPERATOR-PENDING (see module docstring).
        look_backward: SwingLevels backward window for the default anchor.
            Default 100 (same provenance and pending status).
        ratio_near: The shallow pocket ratio. Default 0.50 — DECK-PINNED
            (Monster MOMO slides 83-85).
        ratio_far: The deep pocket ratio. Default 0.618 — DECK-PINNED
            (Monster MOMO slides 83-85).
    """

    look_forward: int = 100
    look_backward: int = 100
    ratio_near: float = RATIO_NEAR
    ratio_far: float = RATIO_FAR


def compute_pocket(
    *,
    anchor_high: pd.Series,
    anchor_low: pd.Series,
    bars_since_high: pd.Series,
    bars_since_low: pd.Series,
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    ratio_near: float = RATIO_NEAR,
    ratio_far: float = RATIO_FAR,
) -> dict[str, pd.Series]:
    """The pocket series from ANY causal anchor pair (the injectable seam).

    ``anchor_high``/``anchor_low`` are latched swing levels;
    ``bars_since_high``/``bars_since_low`` count bars since each anchor's
    confirmation (NaN before the first). All inputs share one index. Returns
    every metadata series of the module docstring plus ``signal``. Causal iff
    the inputs are (elementwise transforms only).
    """
    if not (0.0 < ratio_near < ratio_far):
        raise ValueError(
            f"pocket ratios must satisfy 0 < ratio_near < ratio_far, "
            f"got ({ratio_near}, {ratio_far})"
        )
    idx = close.index
    ah = anchor_high.astype(float)
    al = anchor_low.astype(float)
    rng = ah - al

    # Leg direction: which pivot is the more recently confirmed (strict <;
    # NaN compares False), with valid geometry (rng > 0; NaN compares False).
    valid = rng > 0.0
    bull_leg_b = (bars_since_high < bars_since_low) & valid
    bear_leg_b = (bars_since_low < bars_since_high) & valid

    # Pocket levels (pure functions of the anchors; NaN anchors -> NaN).
    pocket_upper_bull = ah - ratio_near * rng
    pocket_lower_bull = ah - ratio_far * rng
    pocket_lower_bear = al + ratio_near * rng
    pocket_upper_bear = al + ratio_far * rng

    lo = low.astype(float)
    hi = high.astype(float)
    cl = close.astype(float)

    # Membership, two geometric flavors (see module docstring); comparisons
    # against NaN levels are False.
    in_bull_b = bull_leg_b & (lo <= pocket_upper_bull) & (hi >= pocket_lower_bull)
    close_in_bull_b = bull_leg_b & (cl >= pocket_lower_bull) & (cl <= pocket_upper_bull)
    in_bear_b = bear_leg_b & (hi >= pocket_lower_bear) & (lo <= pocket_upper_bear)
    close_in_bear_b = bear_leg_b & (cl >= pocket_lower_bear) & (cl <= pocket_upper_bear)

    signal = pd.Series(
        np.select([in_bull_b, in_bear_b], [1, -1], default=0),
        index=idx,
        dtype="int8",
        name="signal",
    )

    def _flag(s: pd.Series, name: str) -> pd.Series:
        return s.astype(float).rename(name)

    return {
        "anchor_high": ah.rename("anchor_high"),
        "anchor_low": al.rename("anchor_low"),
        "bull_leg": _flag(bull_leg_b, "bull_leg"),
        "bear_leg": _flag(bear_leg_b, "bear_leg"),
        "pocket_upper_bull": pocket_upper_bull.rename("pocket_upper_bull"),
        "pocket_lower_bull": pocket_lower_bull.rename("pocket_lower_bull"),
        "pocket_upper_bear": pocket_upper_bear.rename("pocket_upper_bear"),
        "pocket_lower_bear": pocket_lower_bear.rename("pocket_lower_bear"),
        "in_pocket_bull": _flag(in_bull_b, "in_pocket_bull"),
        "close_in_pocket_bull": _flag(close_in_bull_b, "close_in_pocket_bull"),
        "in_pocket_bear": _flag(in_bear_b, "in_pocket_bear"),
        "close_in_pocket_bear": _flag(close_in_bear_b, "close_in_pocket_bear"),
        "signal": signal,
    }


class FibPocket(Indicator):
    """50-61.8% retracement pocket of the prior swing (Monster-MOMO GBTS zone).

    Default anchor = the causal ``SwingLevels`` twin (OPERATOR-PENDING
    parameterization — see the module docstring); ratios are deck-pinned.
    Primary ``values`` is the int8 pocket signal in ``{-1, 0, +1}``.
    """

    name = "Fib Pocket"

    def __init__(self, params: FibPocketParams | None = None) -> None:
        self.params = params or FibPocketParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params

        swings = SwingLevels(
            SwingLevelsParams(look_forward=p.look_forward, look_backward=p.look_backward)
        ).compute(df)

        out = compute_pocket(
            anchor_high=swings.metadata["swing_high"],
            anchor_low=swings.metadata["swing_low"],
            bars_since_high=swings.metadata["bars_since_swing_high"],
            bars_since_low=swings.metadata["bars_since_swing_low"],
            high=df["high"].astype(float),
            low=df["low"].astype(float),
            close=df["close"].astype(float),
            ratio_near=p.ratio_near,
            ratio_far=p.ratio_far,
        )
        signal = out.pop("signal")

        return IndicatorResult(
            name=self.name,
            values=signal,
            metadata=out,
            params={
                "look_forward": p.look_forward,
                "look_backward": p.look_backward,
                "ratio_near": p.ratio_near,
                "ratio_far": p.ratio_far,
                "anchor": (
                    "swing_levels (default; OPERATOR-PENDING parameterization — "
                    "the deck pins only the two ratios)"
                ),
            },
        )
