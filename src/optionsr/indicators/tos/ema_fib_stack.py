"""EMA Fib Stack — CANONICAL SPEC (no TOS original; presets per operator decision 2026-06-09).

There is **no ThinkScript original** for this indicator in
``docs/indicators/originals/ORIGINALS_thinkscript.md`` (lines 10-11 explicitly
note ``ema_fib_stack``'s source ``StackedEMAs`` is NOT among the 12 uploaded
scripts and was flagged to the operator). This module therefore implements the
**canonical, unambiguous Fibonacci-EMA stack** described in the build brief.
Do not treat this as a verbatim port.

The open "awaiting operator confirmation" flag was resolved by the operator on
2026-06-09 (recorded in ``optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md``,
"Operator decisions recorded" item 3; chartered by LOCK-034 D9; shipped by
PR-IND-GAPS-040): the ribbon is **parameterized**, with two named presets —

* ``EmaFibStackParams.fib_full()`` — 8/13/21/34/55/89, the **DEFAULT**,
  regression-pinned byte-identical at generation (1e-12 CI tolerance) to the
  pre-preset implementation (``tests/indicators/tos/test_ema_fib_stack.py``).
* ``EmaFibStackParams.zone_8_13_21()`` — the Squeeze Ultra **entry-zone
  ribbon** (EMA 8/13/21), with the same alignment/slope/onset states computed
  over those three EMAs.

plus the defined-but-INACTIVE candidate constant ``RAF_8_21_34_55_89`` (see
its comment). If the operator ever supplies the real ``StackedEMAs`` source,
rebuild from it.

Canonical specification (DAILY branch, EXPONENTIAL averaging)
-------------------------------------------------------------
Six exponential moving averages on ``close`` with Fibonacci lookbacks
``8, 13, 21, 34, 55, 89``. From the ladder we derive alignment / momentum /
regime state, all strictly causal (value at bar ``t`` uses only bars ``0..t``):

* ``ema_8 … ema_89`` — the six EMAs (``P.ema``, recursive EMA seeded by the
  first close, ``adjust=False`` — TOS ``ExpAverage`` semantics).
* ``bull_aligned`` — strict descending ladder ``close > ema8 > ema13 > ema21 >
  ema34 > ema55 > ema89`` (fast above slow; price leads).
* ``bear_aligned`` — strict ascending ladder ``close < ema8 < ema13 < … <
  ema89`` (the exact inverse).
* ``all_rising`` — every adjacent EMA strictly higher than the prior bar
  (``ema_k[t] > ema_k[t-1]`` for all six), i.e. the whole ladder is sloping up.
* ``all_falling`` — every EMA strictly lower than the prior bar.
* ``bull_onset`` — ``bull_aligned`` transitioning False→True on this bar.
* ``bear_onset`` — ``bear_aligned`` transitioning False→True on this bar.
* ``state`` — regime: ``+1`` when ``bull_aligned``, ``-1`` when ``bear_aligned``,
  ``0`` otherwise (mixed). Mutually exclusive by construction, so unambiguous.

Ambiguities resolved (no original to defer to):
* **Strictness of the ladder** — strict ``>`` / ``<`` (a flat tie is "mixed",
  not aligned). This is the standard stacked-EMA reading and keeps
  ``bull``/``bear``/``mixed`` mutually exclusive.
* **Price inclusion** — the canonical stacked-EMA condition includes ``close``
  at the top of the bull ladder (and bottom of the bear ladder), per the brief.
* **``all_rising`` reference** — slope is measured bar-over-bar on each EMA
  (``> ema_k.shift(1)``), the only causal reading; it is independent of the
  alignment test (a ladder can be aligned but flattening).
* **Warmup** — ``P.ema`` is defined from bar 0 (TOS back-fills the seed), so the
  EMAs have no NaN. Boolean sub-parts are therefore valid from bar 0, except
  ``all_rising``/``all_falling`` and the ``*_onset`` flags, which need a prior
  bar and are ``False`` on bar 0 (no look-back available).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos import _primitives as P

# Defined-but-INACTIVE candidate preset (operator decision 2026-06-09): the RAF
# Pro deck (slide ~p.585 of the extract) states John's stack as 8/21/34/55/89 —
# no 13. Recorded so the ribbon is on file, but NOT exposed as a preset
# constructor and not used by any default until the operator confirms it
# matters. Activation = a new preset classmethod + tests + catalog row.
RAF_8_21_34_55_89: tuple[int, ...] = (8, 21, 34, 55, 89)


@dataclass(frozen=True)
class EmaFibStackParams:
    """Canonical DAILY parameters: Fibonacci EMA lookbacks, EXPONENTIAL.

    Named presets (operator decision 2026-06-09, PR-IND-GAPS-040):
    ``fib_full()`` (the default ribbon, unchanged) and ``zone_8_13_21()``
    (the Squeeze Ultra entry-zone ribbon).
    """

    lookbacks: tuple[int, ...] = (8, 13, 21, 34, 55, 89)

    @classmethod
    def fib_full(cls) -> EmaFibStackParams:
        """The full Fibonacci ribbon 8/13/21/34/55/89 — the DEFAULT.

        Identical to ``EmaFibStackParams()``; regression-pinned byte-identical
        to the pre-preset implementation.
        """
        return cls()

    @classmethod
    def zone_8_13_21(cls) -> EmaFibStackParams:
        """The Squeeze Ultra entry-zone ribbon: EMA 8/13/21.

        Alignment / slope / onset states are computed over those three EMAs
        (same formulas, shorter ladder — additive parameterization, no
        formula change).
        """
        return cls(lookbacks=(8, 13, 21))


class EmaFibStack(Indicator):
    """Fibonacci-EMA stack: alignment, ladder-slope, regime onset/state.

    CANONICAL SPEC — no TOS original; see module docstring (presets per the
    recorded operator decision 2026-06-09).
    """

    name = "EMA Fib Stack"

    def __init__(self, params: EmaFibStackParams | None = None) -> None:
        self.params = params or EmaFibStackParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        close = df["close"].astype(float)
        lbs = self.params.lookbacks

        # --- the six Fibonacci EMAs (EXPONENTIAL, recursive, causal) ---------
        emas: list[pd.Series] = [P.ema(close, lb) for lb in lbs]
        ema_map = {f"ema_{lb}": e for lb, e in zip(lbs, emas, strict=False)}

        # --- strict ladders --------------------------------------------------
        # bull: close > ema8 > ema13 > ... > ema89 (descending lookback order)
        bull = close > emas[0]
        for fast, slow in zip(emas[:-1], emas[1:], strict=False):
            bull = bull & (fast > slow)

        # bear: close < ema8 < ema13 < ... < ema89 (exact inverse)
        bear = close < emas[0]
        for fast, slow in zip(emas[:-1], emas[1:], strict=False):
            bear = bear & (fast < slow)

        # --- ladder slope (bar-over-bar, the only causal reading) -----------
        rising = pd.Series(True, index=close.index)
        falling = pd.Series(True, index=close.index)
        for e in emas:
            prev = e.shift(1)
            rising = rising & (e > prev)
            falling = falling & (e < prev)
        # bar 0 has no prior bar -> no slope is defined -> False.
        if len(close):
            rising.iloc[0] = False
            falling.iloc[0] = False

        # --- onset (False -> True transitions) ------------------------------
        bull_onset = bull & (~bull.shift(1, fill_value=False))
        bear_onset = bear & (~bear.shift(1, fill_value=False))

        # --- regime state {-1, 0, +1} ---------------------------------------
        state = pd.Series(0, index=close.index, dtype="int64")
        state = state.mask(bull, 1).mask(bear, -1)

        metadata: dict[str, pd.Series] = {}
        metadata.update(ema_map)
        metadata["bull_aligned"] = bull.astype("int64")
        metadata["bear_aligned"] = bear.astype("int64")
        metadata["all_rising"] = rising.astype("int64")
        metadata["all_falling"] = falling.astype("int64")
        metadata["bull_onset"] = bull_onset.astype("int64")
        metadata["bear_onset"] = bear_onset.astype("int64")
        metadata["state"] = state

        return IndicatorResult(
            name=self.name,
            values=state,
            metadata=metadata,
            params={"lookbacks": lbs},
        )
