"""Gann Swing — clean-room causal rebuild of the Kodexius "Gann Swing" study.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 5
(lines ~53-56). Param string on the chart legend::

    Swing Type 2-Bar · Outside Bar Logic Continuation

DOCUMENTED golden (not reproducible from the local lake — see DATA REALITY
below): the on-chart **swing-line value 7553.650** (``$SPX`` 5-minute,
2026-06-03 close, capture A; a second earlier-crosshair capture B reads
7573.385). Those are intraday ``$SPX`` 5-minute values; the local data lake holds
ONLY SPY daily / intraday, so the 7553.650 figure is preserved here purely as a
documented reference. The executable tests are CONSTRUCTIVE: a hand-built zig-zag
whose turns are known by construction, asserting the swing direction flips on the
correct bars, the swing line equals the tracked extreme, ``bars_since_turn``
counts correctly, and an outside bar behaves as a CONTINUATION.

What a classic 2-bar Gann swing is
----------------------------------
A Gann swing chart tracks the prevailing *swing direction* (``+1`` up / ``-1``
down) and the *swing line* — the latched extreme of the current swing (the
running swing high while up, the running swing low while down). The direction
flips only on a confirmed reversal:

* In a **DOWN** swing, a turn **UP** is confirmed at bar ``i`` when price makes
  ``swing_bars`` consecutive higher highs ending at ``i``. With the canonical
  ``swing_bars = 2`` that is::

      high[i] > high[i-1]  AND  high[i-1] > high[i-2]

* In an **UP** swing, a turn **DOWN** is confirmed at bar ``i`` when price makes
  ``swing_bars`` consecutive lower lows ending at ``i``::

      low[i] < low[i-1]  AND  low[i-1] < low[i-2]

(For a general ``swing_bars = m`` the rule is ``m`` strictly-monotone higher
highs / lower lows over bars ``i-m .. i``; the default ``m = 2`` needs the two
comparisons above, i.e. it inspects bars ``i-2, i-1, i``.)

Outside-bar logic (``'continuation'`` — the ground-truth setting)
-----------------------------------------------------------------
An **outside bar** engulfs its predecessor::

    high[i] > high[i-1]  AND  low[i] < low[i-1]

It simultaneously satisfies the "higher high" leg of an up-turn *and* the
"lower low" leg of a down-turn, so its directional meaning is genuinely
ambiguous. With ``outside_bar_logic = 'continuation'`` (the captured setting) an
outside bar is treated as a **continuation of the current swing** — it never, on
its own, causes a flip. Concretely: an outside bar's *contrary* leg is ignored
for turn confirmation, while its *with-trend* leg simply extends the swing
extreme. The documented alternative ``'reversal'`` would instead let the outside
bar's contrary leg count toward (and potentially complete) a reversal; we keep
the ground-truth ``'continuation'`` as the default and record the deviation note
in ``params``.

CAUSALITY (truncation-invariant)
--------------------------------
Every sub-part at bar ``t`` depends only on bars ``0..t`` — in fact only on the
trailing ``swing_bars + 1`` bars ``t-swing_bars .. t`` and the running swing
state carried forward from the past. Unlike the repaint pivot tools (KDE S/R,
Swing Levels), a 2-bar Gann turn confirms on the *current* bar using current +
prior bars only, with **no forward window and no deferred publication** — so the
output is causal as written and is exercised by the package truncation suite.
The reference for a deferred-confirmation causal rebuild is
:mod:`optionsr.indicators.tos.swing_levels`; here no deferral is needed because
the turn rule is already backward-only.

Sub-parts exposed in ``metadata``
---------------------------------
* ``swing_line`` — latched extreme of the current swing (swing high level while
  up, swing low level while down); the primary ``values`` mirrors this.
* ``swing_direction`` — ``+1.0`` up / ``-1.0`` down (the prevailing swing).
* ``bars_since_turn`` — bars since the most recent confirmed turn (``0`` on a
  turn bar; grows by 1 each bar).
* ``swing_high_level`` — running swing high of the *current* up-leg structure
  (the highest high since the last down-to-up turn; carried through down swings
  so the most recent up-swing extreme stays readable).
* ``swing_low_level`` — running swing low (the lowest low since the last
  up-to-down turn; carried through up swings).
* ``swing_turn_up`` — ``1.0`` on the bar a turn UP confirms, else ``0.0``.
* ``swing_turn_down`` — ``1.0`` on the bar a turn DOWN confirms, else ``0.0``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult

OutsideBarLogic = Literal["continuation", "reversal"]


@dataclass(frozen=True)
class GannSwingParams:
    """Ground-truth Gann Swing parameters: ``2-Bar`` / ``Continuation``.

    Attributes:
        swing_bars: consecutive higher highs (for an up-turn) / lower lows (for a
            down-turn) required to confirm a reversal. Ground truth ``2``.
        outside_bar_logic: ``'continuation'`` (ground truth) treats an engulfing
            outside bar as a continuation of the current swing (never flips on
            it). ``'reversal'`` is the documented alternative.
    """

    swing_bars: int = 2
    outside_bar_logic: OutsideBarLogic = "continuation"


class GannSwing(Indicator):
    """Causal classic 2-bar Gann swing (clean-room of Kodexius "Gann Swing").

    Direction flips only on ``swing_bars`` consecutive higher highs (down->up)
    or lower lows (up->down), evaluated on the current bar using current + prior
    bars only. An outside bar is a continuation under the ground-truth setting.
    The swing line latches the running extreme of the prevailing swing.
    """

    name = "Gann Swing"

    def __init__(self, params: GannSwingParams | None = None) -> None:
        self.params = params or GannSwingParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        m = int(self.params.swing_bars)
        if m < 1:
            raise ValueError("swing_bars must be >= 1")
        obl = self.params.outside_bar_logic
        if obl not in ("continuation", "reversal"):
            raise ValueError("outside_bar_logic must be 'continuation' or 'reversal'")

        high = df["high"].to_numpy(dtype=float)
        low = df["low"].to_numpy(dtype=float)
        idx = df.index
        n = len(df)

        swing_line = np.full(n, np.nan, dtype=float)
        direction = np.full(n, np.nan, dtype=float)
        bars_since_turn = np.full(n, np.nan, dtype=float)
        swing_high_level = np.full(n, np.nan, dtype=float)
        swing_low_level = np.full(n, np.nan, dtype=float)
        turn_up = np.zeros(n, dtype=float)
        turn_down = np.zeros(n, dtype=float)

        if n == 0:
            return self._result(
                idx=idx,
                swing_line=swing_line,
                direction=direction,
                bars_since_turn=bars_since_turn,
                swing_high_level=swing_high_level,
                swing_low_level=swing_low_level,
                turn_up=turn_up,
                turn_down=turn_down,
                m=m,
                obl=obl,
            )

        # --- running state (all backward-only) --------------------------------
        # cur_dir: prevailing swing direction. Seed at +1 (up) until the first
        # confirmed turn; the seed never injects look-ahead because every flip is
        # decided from bars at or before the current one.
        cur_dir = 1
        # Running extremes of the active legs. swing_hi tracks the highest high
        # of the developing up-structure; swing_lo the lowest low of the down-
        # structure. Both seed from bar 0.
        swing_hi = high[0]
        swing_lo = low[0]
        last_turn_bar = 0  # bar index of the most recent confirmed turn (seed 0)

        for i in range(n):
            hi_i = high[i]
            lo_i = low[i]

            # Detect an outside bar relative to the immediately prior bar.
            is_outside = i >= 1 and hi_i > high[i - 1] and lo_i < low[i - 1]

            turned = False
            if i >= m:
                # m consecutive strictly higher highs ending at i (an up-turn
                # candidate) and m consecutive strictly lower lows ending at i
                # (a down-turn candidate), inspecting bars i-m .. i.
                higher_run = all(high[j] > high[j - 1] for j in range(i - m + 1, i + 1))
                lower_run = all(low[j] < low[j - 1] for j in range(i - m + 1, i + 1))

                if obl == "continuation" and is_outside:
                    # An outside bar continues the current swing: ignore its
                    # contrary leg for turn confirmation.
                    if cur_dir < 0:
                        higher_run = False  # would flip up against a down swing
                    else:
                        lower_run = False  # would flip down against an up swing

                if cur_dir < 0 and higher_run:
                    cur_dir = 1
                    turn_up[i] = 1.0
                    turned = True
                    # New up-leg structure starts tracking its high from here.
                    swing_hi = hi_i
                elif cur_dir > 0 and lower_run:
                    cur_dir = -1
                    turn_down[i] = 1.0
                    turned = True
                    swing_lo = lo_i

            if turned:
                last_turn_bar = i

            # Update the running extreme of the prevailing swing (causal: only
            # current bar). Carry the opposite extreme forward unchanged.
            if cur_dir > 0:
                swing_hi = max(swing_hi, hi_i)
            else:
                swing_lo = min(swing_lo, lo_i)

            direction[i] = float(cur_dir)
            swing_high_level[i] = swing_hi
            swing_low_level[i] = swing_lo
            swing_line[i] = swing_hi if cur_dir > 0 else swing_lo
            bars_since_turn[i] = float(i - last_turn_bar)

        return self._result(
            idx=idx,
            swing_line=swing_line,
            direction=direction,
            bars_since_turn=bars_since_turn,
            swing_high_level=swing_high_level,
            swing_low_level=swing_low_level,
            turn_up=turn_up,
            turn_down=turn_down,
            m=m,
            obl=obl,
        )

    def _result(
        self,
        *,
        idx: pd.Index,
        swing_line: np.ndarray,
        direction: np.ndarray,
        bars_since_turn: np.ndarray,
        swing_high_level: np.ndarray,
        swing_low_level: np.ndarray,
        turn_up: np.ndarray,
        turn_down: np.ndarray,
        m: int,
        obl: OutsideBarLogic,
    ) -> IndicatorResult:
        swing_line_s = pd.Series(swing_line, index=idx, name="swing_line")
        metadata = {
            "swing_line": swing_line_s,
            "swing_direction": pd.Series(direction, index=idx, name="swing_direction"),
            "bars_since_turn": pd.Series(bars_since_turn, index=idx, name="bars_since_turn"),
            "swing_high_level": pd.Series(swing_high_level, index=idx, name="swing_high_level"),
            "swing_low_level": pd.Series(swing_low_level, index=idx, name="swing_low_level"),
            "swing_turn_up": pd.Series(turn_up, index=idx, name="swing_turn_up"),
            "swing_turn_down": pd.Series(turn_down, index=idx, name="swing_turn_down"),
        }
        return IndicatorResult(
            name=self.name,
            values=swing_line_s,
            metadata=metadata,
            params={
                "swing_bars": m,
                "outside_bar_logic": obl,
                "causal_deviation": (
                    "none — a 2-bar Gann turn confirms on the current bar from "
                    "bars i-swing_bars..i (backward-only); no forward window, no "
                    "deferred publication. Direction seeded +1 until the first "
                    "confirmed turn (no look-ahead)."
                ),
            },
        )
