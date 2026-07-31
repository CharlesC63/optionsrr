"""MovAvgExponential — clean-room of the TOS built-in study (Monster-MOMO EMA8).

Ground truth
------------
The thinkorswim **built-in** ``MovAvgExponential`` study: ``plot AvgExp =
ExpAverage(price, length)`` with ``price = close``. There is no script block in
``docs/indicators/originals/ORIGINALS_thinkscript.md`` for this study because it
is a TOS built-in, not an operator upload; its semantics are the layer's audited
``ExpAverage`` primitive — :func:`optionsr.indicators.tos._primitives.ema`
(``src/optionsr/indicators/tos/_primitives.py:53``): the recursive
``adjust=False`` EMA seeded by the first observation (bar 0), so the average is
defined from the very first bar, matching TOS which back-fills the seed.

Provenance / why this module exists
-----------------------------------
Operator clarification 2026-07-31: the Monster MOMO deck's chart carries an EMA
component beyond the two captured studies (§4 Momentum Continuation / §5
Momentum Reversal) — "like in TOS", i.e. the built-in MovAvgExponential — and
the catalog thesis for the ``Monster-MOMO`` H1 system is confirmed as
"volume-driven momentum continuation above rising EMA8"
(``docs/sleeves/catalog.md:47``). The deck's mechanical entry filter is:
**Momentum Continuation buy AND close above a rising EMA8** — exposed here as
the ``above_rising`` sub-part.

The default ``length = 8`` is therefore the **MONSTER-MOMO DECK constant**
(operator-confirmed catalog thesis), NOT the TOS study's generic default
(the built-in ships with ``input length = 9``); the deck pins 8.

Slope / position state (the TOS chart coloring)
-----------------------------------------------
TOS charts color the ExpAverage plot by slope: up-color where
``AvgExp > AvgExp[1]`` (rising), down-color where ``AvgExp < AvgExp[1]``
(falling). On bar 0 ``AvgExp[1]`` does not exist, so both flags are False
(a comparison against NaN is False — same convention TOS uses). An exactly
flat average (``AvgExp == AvgExp[1]``) is neither rising nor falling.

Causality
---------
Every sub-part is causal: the EMA is the recursive ``adjust=False`` seeded
average (bar ``t`` depends only on bars ``0..t``) and the slope flags compare
against a one-bar **lag** (``shift(1)``). No centered windows, no full-sample
normalization, no forward indexing. Enforced forever by
``tests/indicators/tos/test_truncation_invariance.py`` via ``ALL_INDICATORS``.

Primary value
-------------
``values`` is the EMA series itself (float).

Metadata (named numeric feature surface)
----------------------------------------
``ema``          — ``ExpAverage(close, length)`` (float; same series as ``values``).
``rising``       — int64 0/1: ``ema > ema[1]`` (bar 0 = 0).
``falling``      — int64 0/1: ``ema < ema[1]`` (bar 0 = 0).
``above``        — int64 0/1: ``close > ema``.
``above_rising`` — int64 0/1: ``above & rising`` — THE Monster-MOMO deck entry
                   filter component ("above rising EMA8").

Documented property (same-bar algebra, pinned in the tests)
-----------------------------------------------------------
For the recursive EMA of close evaluated on the same bar,
``ema[t] - ema[t-1] = alpha * (close[t] - ema[t-1])`` and
``close[t] - ema[t] = (1 - alpha) * (close[t] - ema[t-1])`` carry the SAME
sign, so ``rising <=> above`` (and hence ``above_rising == above == rising``) at
``price = close``: a bar cannot close above a falling same-bar EMA of close.
The three flags are still exposed separately because they are the deck's/TOS's
named semantics ("above a RISING EMA8") and the equivalence would break under
any price-input or displacement variant; consumers should not rely on the
redundancy.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P


@dataclass(frozen=True)
class MovAvgExponentialParams:
    """Parameters for the MovAvgExponential clean-room.

    Attributes:
        length: EMA length. Default ``8`` — the **Monster-MOMO deck constant**
            from the operator-confirmed catalog thesis
            (``docs/sleeves/catalog.md:47``, "volume-driven momentum
            continuation above rising EMA8"), NOT the TOS study's generic
            default (the built-in ships with ``input length = 9``). Price is
            ``close`` (the TOS study default).
    """

    length: int = 8


class MovAvgExponential(Indicator):
    """TOS built-in MovAvgExponential: EMA of close + slope/position state.

    Primary ``values`` is the EMA series (defined from bar 0 — the recursive
    seeded ``ExpAverage``). The slope flags ``rising``/``falling`` and the
    position flags ``above``/``above_rising`` are int64 0/1 sub-parts; see the
    module docstring for the Monster-MOMO deck filter (``above_rising``).
    """

    name = "MovAvgExponential"

    def __init__(self, params: MovAvgExponentialParams | None = None) -> None:
        self.params = params or MovAvgExponentialParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        length = int(self.params.length)
        if length < 1:
            raise ValueError(f"length must be >= 1, got {length}")

        close = df["close"].astype("float64")

        # TOS ExpAverage: recursive adjust=False EMA seeded at bar 0
        # (_primitives.ema — src/optionsr/indicators/tos/_primitives.py:53).
        ema = P.ema(close, length).rename("ema")

        # Slope state (the TOS chart coloring): avg > avg[1] / avg < avg[1].
        # Bar 0 has no avg[1] (shift produces NaN); a comparison against NaN is
        # False, so both flags are 0 on bar 0 — per the layer convention.
        prev = ema.shift(1)
        rising_b = ema > prev
        falling_b = ema < prev

        # Position state: close above the average, and the deck entry filter
        # "close above a RISING EMA8" (above & rising).
        above_b = close > ema
        above_rising_b = above_b & rising_b

        rising = rising_b.astype("int64").rename("rising")
        falling = falling_b.astype("int64").rename("falling")
        above = above_b.astype("int64").rename("above")
        above_rising = above_rising_b.astype("int64").rename("above_rising")

        metadata: dict[str, pd.Series] = {
            "ema": ema,
            "rising": rising,
            "falling": falling,
            "above": above,
            "above_rising": above_rising,
        }

        return IndicatorResult(
            name=self.name,
            values=ema,
            metadata=metadata,
            params={"length": length, "price": "close"},
        )
