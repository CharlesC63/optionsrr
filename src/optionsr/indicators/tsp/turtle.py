"""Turtle Trading Strategy (Long-Only) — clean-room CAUSAL port of the TrendSpider study.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` —
"Verbatim script 3 — Turtle Trading Strategy (Long-Only)" (lines ~925-1109) and
the Group-A chart golden (line ~135).

The original (verbatim) Turtle study
------------------------------------
Fixed params (TrendSpider script, lines 942-948)::

    entryLen1 = 20   // 20-day high  (System 1 entry channel)
    entryLen2 = 55   // 55-day high  (System 2 entry channel)
    exitLen1  = 10   // 10-day low   (System 1 exit channel)
    exitLen2  = 20   // 20-day low   (System 2 exit channel)
    atrLen    = 20   // ATR length ("N", the Turtle volatility unit)
    pyramidStep = 0.5  // add a unit every 0.5 N of favourable move
    maxUnits    = 4    // 1 base unit + 3 pyramided adds
    atrMult     = 2.0  // protective stop = fill - 2 N

Series (lines 961-965)::

    chan20Hi = highest(high, 20)   chan55Hi = highest(high, 55)
    chan10Lo = lowest(low,  10)    chan20Lo = lowest(low,  20)
    atrN     = atr(20)

The main loop (lines 981-1092) compares the CURRENT bar's high/low to the
PRIOR-bar channel (``chan*[i-1]``) — that comparison is already causal. The
state machine is:

* **Entry** (when flat): a 55-day-high breakout (``high > prevChan55Hi``) opens a
  **System-2** long (always allowed); else a 20-day-high breakout
  (``high > prevChan20Hi``) opens a **System-1** long *unless the previous trade
  was a winner* (then the signal is skipped once and the "winner" flag cleared).
* **Stop / exits** (when long, evaluated BEFORE adds): (1) ATR stop —
  ``low <= stop`` exits; (2) channel exit — System 1 on ``low <= prevChan10Lo``,
  System 2 on ``low <= prevChan20Lo``; the trade is recorded a winner iff
  ``close > entry`` at exit.
* **Pyramid adds** (when long and no exit, ``units < maxUnits`` and
  ``high >= nextAdd``): add a unit, re-anchor the stop to ``fill - 2N`` and set
  the next add trigger to ``fill + 0.5 N``.

CAUSAL-BY-DESIGN DEVIATION (CRITICAL — flagged)
-----------------------------------------------
The original fills every entry and pyramid add at the **NEXT bar's open**
(``open[i + 1]``, lines 1028, 1055, 1071) — a one-bar LOOK-AHEAD: the stop, the
next-add trigger and the entry price at bar ``i`` all read bar ``i + 1``. That is
forbidden here (value at bar ``t`` may depend only on bars ``0..t``).

This port keeps the SAME breakout/exit/pyramid LOGIC but fills at the
**breakout level on the current bar** — never at ``open[i + 1]``:

* System-2 entry fills at ``prevChan55Hi`` (the 55-day high that was just
  exceeded); System-1 entry fills at ``prevChan20Hi``.
* A pyramid add fills at its trigger level ``nextAdd`` (the price that, once
  ``high >= nextAdd``, is known to have traded intrabar).

Both fills use only information available at bar ``i`` (the prior-bar channel
level, or the previously-computed ``nextAdd``), so every published sub-part is a
function of bars ``0..i`` only and is truncation-invariant. The ATR stop, the
re-anchored stop and the next-add trigger are all derived from these causal fills
and from ``atrN[i]`` (a causal Wilder ATR). This is recorded under
``params['causal_deviation']``.

Sub-parts exposed in ``metadata`` (every meaningful internal state)
-------------------------------------------------------------------
Numeric levels (price units):

* ``chan20_hi`` / ``chan55_hi`` — 20- / 55-day highest-high channels.
* ``chan10_lo`` / ``chan20_lo`` — 10- / 20-day lowest-low channels.
* ``atr_n`` — ATR(20), the Turtle "N".
* ``stop_line`` — the live protective stop while in a trade (NaN when flat).

State / counters:

* ``units`` — current unit count (0 when flat, 1..4 when long).
* ``in_trade`` — 1.0 while long, else 0.0.

Per-bar event flags (1.0 on the event bar, else 0.0):

* ``system1_entry_signal`` / ``system2_entry_signal`` — entry by system.
* ``long_breakout_signal`` — 1.0 on ANY entry bar (S1 or S2).
* ``system1_exit_signal`` / ``system2_exit_signal`` — channel exit by system.
* ``atr_stop_exit_signal`` — ATR-stop exit.
* ``pyramid_add_signal`` — a unit was pyramided on this bar.

Primary ``values`` — the long-state series: ``1.0`` while in a long position,
``0.0`` while flat (mirrors ``in_trade``). Entry bars are ``1.0``; exit bars are
``0.0`` (the position is closed on the exit bar).

DOCUMENTED golden (NVDA 15-min — NOT in the local data lake)
------------------------------------------------------------
TrendSpider chart golden (line ~135), params ``(yes, yes, yes, yes, 2)``::

    [chan20Hi, chan10Lo, chan55Hi, chan20Lo, atrStop]
      = 217.550  214.510  232.280  214.510  217.725

NVDA 15-minute data is not available locally, so this is a DOCUMENTED REFERENCE
only. The executable tests below are CONSTRUCTIVE: a hand-built OHLCV fixture
whose channels / ATR / breakout / exit / pyramid bars are known exactly.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos._primitives import atr


@dataclass(frozen=True)
class TurtleParams:
    """Canonical fixed Turtle parameters (ground truth lines 942-948, 934).

    Defaults reproduce the verbatim script exactly. ``atr_mult`` defaults to the
    chart-golden value ``2`` (line 135), matching the script default (line 934).
    """

    entry_len1: int = 20
    entry_len2: int = 55
    exit_len1: int = 10
    exit_len2: int = 20
    atr_len: int = 20
    atr_mult: float = 2.0
    pyramid_step: float = 0.5
    max_units: int = 4


class Turtle(Indicator):
    """Causal long-only Turtle breakout system (clean-room of the TrendSpider study).

    No-arg constructible with ground-truth defaults (``Turtle()``). Computes on a
    generic daily OHLCV frame with a ``DatetimeIndex``. Every entry / add fills at
    the breakout LEVEL on the current bar (not ``open[i+1]``), so all sub-parts
    are functions of bars ``0..t`` only — see the module docstring's
    "CAUSAL-BY-DESIGN DEVIATION" section.
    """

    name = "Turtle Trading Strategy (Long-Only)"

    def __init__(self, params: TurtleParams | None = None) -> None:
        self.params = params or TurtleParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        if min(p.entry_len1, p.entry_len2, p.exit_len1, p.exit_len2, p.atr_len) < 1:
            raise ValueError("all Turtle lengths must be >= 1")
        if p.max_units < 1:
            raise ValueError("max_units must be >= 1")

        idx = df.index
        n = len(df)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # --- causal channels (highest-high / lowest-low) and ATR --------------
        chan20_hi = high.rolling(p.entry_len1, min_periods=p.entry_len1).max()
        chan55_hi = high.rolling(p.entry_len2, min_periods=p.entry_len2).max()
        chan10_lo = low.rolling(p.exit_len1, min_periods=p.exit_len1).min()
        chan20_lo = low.rolling(p.exit_len2, min_periods=p.exit_len2).min()
        atr_n = atr(high, close, low, p.atr_len)

        h = high.to_numpy()
        lo = low.to_numpy()
        c = close.to_numpy()
        c20h = chan20_hi.to_numpy()
        c55h = chan55_hi.to_numpy()
        c10l = chan10_lo.to_numpy()
        c20l = chan20_lo.to_numpy()
        a_n = atr_n.to_numpy()

        # --- output arrays ----------------------------------------------------
        stop_line = np.full(n, np.nan, dtype=float)
        units = np.zeros(n, dtype=float)
        in_trade = np.zeros(n, dtype=float)
        s1_entry = np.zeros(n, dtype=float)
        s2_entry = np.zeros(n, dtype=float)
        long_breakout = np.zeros(n, dtype=float)
        s1_exit = np.zeros(n, dtype=float)
        s2_exit = np.zeros(n, dtype=float)
        atr_stop_exit = np.zeros(n, dtype=float)
        pyramid_add = np.zeros(n, dtype=float)
        values = np.zeros(n, dtype=float)

        # --- state machine ----------------------------------------------------
        # Start the loop only when both entry channels AND the ATR are defined,
        # matching the original's `i = max(entryLen2, atrLen)` warm-up. We use a
        # NaN guard so it holds for any param set.
        st_in = False
        st_system = 0
        st_entry = 0.0
        st_stop = 0.0
        st_units = 0
        st_next_add = 0.0
        st_last_winner = False

        atr_mult = float(p.atr_mult)
        pyr_step = float(p.pyramid_step)
        max_units = int(p.max_units)

        for i in range(n):
            # prior-bar channels (causal breakout reference)
            prev_c55h = c55h[i - 1] if i > 0 else np.nan
            prev_c20h = c20h[i - 1] if i > 0 else np.nan
            prev_c10l = c10l[i - 1] if i > 0 else np.nan
            prev_c20l = c20l[i - 1] if i > 0 else np.nan
            cur_atr = a_n[i]

            exit_triggered = False

            # ---- exit / pyramid logic (only when in a live trade) -----------
            if st_in:
                if lo[i] <= st_stop:
                    # 1) ATR protective stop
                    exit_triggered = True
                    atr_stop_exit[i] = 1.0
                    st_last_winner = c[i] > st_entry
                elif st_system == 1 and not np.isnan(prev_c10l) and lo[i] <= prev_c10l:
                    # 2a) System-1 channel exit (prior 10-day low)
                    exit_triggered = True
                    s1_exit[i] = 1.0
                    st_last_winner = c[i] > st_entry
                elif st_system == 2 and not np.isnan(prev_c20l) and lo[i] <= prev_c20l:
                    # 2b) System-2 channel exit (prior 20-day low)
                    exit_triggered = True
                    s2_exit[i] = 1.0
                    st_last_winner = c[i] > st_entry
                elif st_units < max_units and h[i] >= st_next_add:
                    # 3) Pyramid add. CAUSAL fill at the add trigger level
                    #    (the original used open[i+1]).
                    st_units += 1
                    fill = st_next_add
                    st_stop = fill - atr_mult * cur_atr
                    st_next_add = fill + pyr_step * cur_atr
                    pyramid_add[i] = 1.0

                if not exit_triggered:
                    stop_line[i] = st_stop
                else:
                    # flatten
                    st_in = False
                    st_system = 0
                    st_entry = 0.0
                    st_stop = 0.0
                    st_units = 0
                    st_next_add = 0.0

            # ---- entry logic (only when flat and not just exited this bar) ---
            if (not st_in) and (not exit_triggered):
                if not np.isnan(prev_c55h) and h[i] > prev_c55h and np.isfinite(cur_atr):
                    # System 2 — 55-day breakout, always allowed.
                    fill = prev_c55h  # CAUSAL fill at the broken channel level
                    st_in = True
                    st_system = 2
                    st_entry = fill
                    st_stop = fill - atr_mult * cur_atr
                    st_units = 1
                    st_next_add = fill + pyr_step * cur_atr
                    s2_entry[i] = 1.0
                    long_breakout[i] = 1.0
                    stop_line[i] = st_stop
                elif not np.isnan(prev_c20h) and h[i] > prev_c20h and np.isfinite(cur_atr):
                    # System 1 — 20-day breakout, skipped once after a winner.
                    if not st_last_winner:
                        fill = prev_c20h
                        st_in = True
                        st_system = 1
                        st_entry = fill
                        st_stop = fill - atr_mult * cur_atr
                        st_units = 1
                        st_next_add = fill + pyr_step * cur_atr
                        s1_entry[i] = 1.0
                        long_breakout[i] = 1.0
                        stop_line[i] = st_stop
                    else:
                        st_last_winner = False  # skip once, then re-arm

            # ---- per-bar state snapshot -------------------------------------
            in_trade[i] = 1.0 if st_in else 0.0
            units[i] = float(st_units)
            values[i] = 1.0 if st_in else 0.0

        metadata = {
            "chan20_hi": pd.Series(c20h, index=idx, name="chan20_hi"),
            "chan55_hi": pd.Series(c55h, index=idx, name="chan55_hi"),
            "chan10_lo": pd.Series(c10l, index=idx, name="chan10_lo"),
            "chan20_lo": pd.Series(c20l, index=idx, name="chan20_lo"),
            "atr_n": pd.Series(a_n, index=idx, name="atr_n"),
            "stop_line": pd.Series(stop_line, index=idx, name="stop_line"),
            "units": pd.Series(units, index=idx, name="units"),
            "in_trade": pd.Series(in_trade, index=idx, name="in_trade"),
            "system1_entry_signal": pd.Series(s1_entry, index=idx, name="system1_entry_signal"),
            "system2_entry_signal": pd.Series(s2_entry, index=idx, name="system2_entry_signal"),
            "system1_exit_signal": pd.Series(s1_exit, index=idx, name="system1_exit_signal"),
            "system2_exit_signal": pd.Series(s2_exit, index=idx, name="system2_exit_signal"),
            "atr_stop_exit_signal": pd.Series(
                atr_stop_exit, index=idx, name="atr_stop_exit_signal"
            ),
            "pyramid_add_signal": pd.Series(pyramid_add, index=idx, name="pyramid_add_signal"),
            "long_breakout_signal": pd.Series(
                long_breakout, index=idx, name="long_breakout_signal"
            ),
        }

        return IndicatorResult(
            name=self.name,
            values=pd.Series(values, index=idx, name="turtle_long_state"),
            metadata=metadata,
            params={
                "entry_len1": p.entry_len1,
                "entry_len2": p.entry_len2,
                "exit_len1": p.exit_len1,
                "exit_len2": p.exit_len2,
                "atr_len": p.atr_len,
                "atr_mult": atr_mult,
                "pyramid_step": pyr_step,
                "max_units": max_units,
                "causal_deviation": (
                    "entries/adds fill at the breakout LEVEL on the current bar "
                    "(System 2 -> prevChan55Hi, System 1 -> prevChan20Hi, "
                    "pyramid -> nextAdd trigger); original filled at open[i+1] "
                    "(one-bar look-ahead). All published sub-parts depend only on "
                    "bars 0..t and are truncation-invariant."
                ),
            },
        )
