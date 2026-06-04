"""MA Lines — clean-room moving-average stack from two TrendSpider tools.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md``

* **Section 9** (lines 77-80): *TSLA Macro Swing & Ride + Exits* (BlueMoonTrades,
  15-min). Params: **Fast EMA 10 · Mid EMA 21 · Exit EMA 50 · Macro EMA 200 ·
  ATR Stop Buffer 1.8**. "Paints LONG/EXIT labels + 50 EMA (yellow) + 200 EMA
  (magenta)." Goldens: TSLA 15m ``(10, 21, 50, 200, 1.8)`` -> **423.736,
  427.009** · NVDA 15m -> **218.330, 218.712**.
* **Section 15** (lines 105-108): *ZoneCast-Base* (TrendPulse, SPY 5-min). The
  one rebuildable piece of an otherwise black-box tool is its **MA band set:
  SMAs 32 / 64 / 128 / 200** ("MA Bands ✓ ... SMAs 32/64/128/200"). Everything
  else in ZoneCast (zone shading, entry/stop logic, BUY/SELL labels) is not
  spec-able and is **excluded** — this component contributes only the four SMA
  band lines, nothing of the proprietary zone/entry engine.

This component is the union of the two tools' *moving-average lines* — the part
that is a deterministic, exact-checkable function of OHLCV — plus a small,
clearly-flagged canonical interpretation of the LONG / EXIT trigger labels.

EXACT lines (deterministic functions of OHLCV)
----------------------------------------------
All EMAs/SMAs are computed with the already-trusted, causal primitives in
:mod:`optionsr.indicators.tos._primitives` (``ema`` = TOS ``ExpAverage``,
``adjust=False``; ``sma`` = TOS ``Average``, NaN until ``length`` bars):

* ``ema_10``, ``ema_21``, ``ema_50``, ``ema_200`` — the Macro-Swing stack.
* ``sma_32``, ``sma_64``, ``sma_128``, ``sma_200`` — the ZoneCast band set.
* ``atr_stop_line = close - atr_stop_buffer * ATR(atr_length)`` — see flag below.

CANONICAL / FLAGGED interpretations (NOT vendor-verified)
---------------------------------------------------------
The ground truth gives the *parameters* of the Macro-Swing tool but states the
**LONG/EXIT trigger logic is proprietary**. The following are this repo's
canonical, documented guesses, marked NOT-vendor-verified in code and in
``params['canonical_deviation']``; do not treat them as a faithful reproduction
of the vendor's signal:

* ``atr_stop_line`` — the spec names an *"ATR Stop Buffer 1.8"* but not the line
  it builds. The canonical interpretation is a long-side Chandelier/buffer stop
  trailing ``atr_stop_buffer`` ATRs *below the current close*:
  ``close - 1.8 * ATR(14)``. (It is per-bar from the close, **not** a ratcheting
  trail — a deliberately simple, defensible reading. FLAGGED.)
* ``long_trigger`` (0/1) — canonical: ``ema_10 > ema_21 > ema_200`` **and**
  ``close > ema_10`` (fast above mid above macro, price leading the fast EMA).
  FLAGGED.
* ``exit_trigger`` (0/1) — canonical: ``close < ema_50`` (close back below the
  "exit" EMA, the 50). FLAGGED.

Causality
---------
Every sub-part here is a trailing EMA/SMA/ATR or a per-bar comparison of such
lines — each depends only on bars ``0..t`` (the TOS primitives are recursive
trailing averages; ATR is Wilder-smoothed True Range; the triggers compare
contemporaneous line values). There is **no** look-ahead, no centered window, no
full-sample normalisation, no forward shift. Appending future bars never changes
any value at bar ``t`` (asserted by the truncation-invariance test). Hence MA
Lines needs none of the confirmation-bar deferral machinery the pivot tools use.

Primary ``values`` series — the **stack alignment state**
---------------------------------------------------------
``values`` is an integer-coded per-bar *alignment state* of the Macro-Swing EMA
stack (documented; NaN during the 200-bar EMA warm-in only where ``ema_200`` is
itself undefined — in practice ``ema`` is defined from bar 0, so the state is
defined from bar 0):

* ``+1`` (bullish): ``ema_10 > ema_21 > ema_200`` (fast-mid-macro fully stacked
  up).
* ``-1`` (bearish): ``ema_10 < ema_21 < ema_200`` (fully stacked down).
* ``0`` (neutral): any other (mixed / crossing) ordering.

Sub-parts exposed in ``metadata`` (all named numeric ``pd.Series``)
-------------------------------------------------------------------
``ema_10``, ``ema_21``, ``ema_50``, ``ema_200``, ``atr_stop_line``, ``sma_32``,
``sma_64``, ``sma_128``, ``sma_200`` (price-unit lines); ``long_trigger`` (0/1),
``exit_trigger`` (0/1), ``above_macro`` (0/1, ``close > ema_200``), and
``stack_state`` (the -1/0/+1 primary, mirrored into metadata for convenience).

DOCUMENTED GOLDENS (data NOT in the local lake — reference only)
----------------------------------------------------------------
The vendor goldens are TSLA / NVDA 15-min, which are **not** in the local data
lake (only SPY daily + SPY intraday are available). They are recorded here as
documented references and are **not** asserted by an executable test:

* TSLA 15m ``(10, 21, 50, 200, 1.8)`` -> ``ema_10 ≈ 423.736``, ``ema_21 ≈ 427.009``
  (TSLA 15-min close at capture was 423.76 per the originals header).
* NVDA 15m -> ``ema_10 ≈ 218.330``, ``ema_21 ≈ 218.712`` (NVDA 15-min close 214.85).

The executable tests are CONSTRUCTIVE: on synthetic series they assert
``ema_*``/``sma_*`` equal :func:`tos._primitives.ema`/``sma`` exactly (those
primitives are independently trusted and unit-tested), assert ``atr_stop_line``
matches its formula exactly, and assert the flagged triggers fire on a
hand-constructed EMA stack — plus full truncation-invariance.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos._primitives import atr, ema, sma


@dataclass(frozen=True)
class MaLinesParams:
    """Ground-truth parameters for the MA Lines stack.

    Macro-Swing EMAs and ATR buffer are from originals section 9; the SMA band
    set is from section 15 (ZoneCast). Defaults reproduce both tools' lines so
    ``MaLines()`` is no-arg constructible with the vendor parameters.

    Attributes:
        fast_ema: Macro-Swing Fast EMA length (10).
        mid_ema: Macro-Swing Mid EMA length (21).
        exit_ema: Macro-Swing Exit EMA length (50) — drives ``exit_trigger``.
        macro_ema: Macro-Swing Macro EMA length (200) — drives ``above_macro``.
        atr_stop_buffer: ATR multiple for the canonical buffer stop (1.8).
        atr_length: ATR length for the buffer stop (14, the standard default;
            the vendor names a "Stop Buffer 1.8" but not an ATR length, so 14 is
            the canonical choice — FLAGGED).
        sma_band: ZoneCast SMA band lengths ``(32, 64, 128, 200)``.
    """

    fast_ema: int = 10
    mid_ema: int = 21
    exit_ema: int = 50
    macro_ema: int = 200
    atr_stop_buffer: float = 1.8
    atr_length: int = 14
    sma_band: tuple[int, int, int, int] = field(default=(32, 64, 128, 200))


class MaLines(Indicator):
    """Causal MA-line stack from TrendSpider sections 9 (EMAs) and 15 (SMAs).

    Lines (``ema_10/21/50/200``, ``sma_32/64/128/200``, ``atr_stop_line``) are
    exact deterministic functions of OHLCV. The LONG/EXIT trigger logic is a
    **canonical, FLAGGED** interpretation (the vendor logic is proprietary); see
    the module docstring and ``params['canonical_deviation']``.

    Primary ``values`` = the EMA stack alignment state (-1 bearish / 0 neutral /
    +1 bullish).
    """

    name = "MA Lines"

    def __init__(self, params: MaLinesParams | None = None) -> None:
        self.params = params or MaLinesParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        if min(p.fast_ema, p.mid_ema, p.exit_ema, p.macro_ema, p.atr_length) < 1:
            raise ValueError("all EMA/ATR lengths must be >= 1")
        if min(p.sma_band) < 1:
            raise ValueError("all SMA band lengths must be >= 1")
        if p.atr_stop_buffer < 0:
            raise ValueError("atr_stop_buffer must be >= 0")

        idx = df.index
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # --- EXACT lines (trusted causal primitives) --------------------------
        ema_10 = ema(close, p.fast_ema).rename("ema_10")
        ema_21 = ema(close, p.mid_ema).rename("ema_21")
        ema_50 = ema(close, p.exit_ema).rename("ema_50")
        ema_200 = ema(close, p.macro_ema).rename("ema_200")

        s_lens = p.sma_band
        sma_32 = sma(close, s_lens[0]).rename("sma_32")
        sma_64 = sma(close, s_lens[1]).rename("sma_64")
        sma_128 = sma(close, s_lens[2]).rename("sma_128")
        sma_200 = sma(close, s_lens[3]).rename("sma_200")

        # Canonical (FLAGGED) ATR buffer stop: long-side stop atr_stop_buffer
        # ATRs below the current close. Per-bar (not a ratcheting trail).
        atr_line = atr(high, close, low, p.atr_length)
        atr_stop_line = (close - p.atr_stop_buffer * atr_line).rename("atr_stop_line")

        # --- CANONICAL / FLAGGED triggers (NOT vendor-verified) ---------------
        long_trigger = (
            ((ema_10 > ema_21) & (ema_21 > ema_200) & (close > ema_10))
            .astype(float)
            .rename("long_trigger")
        )
        exit_trigger = (close < ema_50).astype(float).rename("exit_trigger")
        above_macro = (close > ema_200).astype(float).rename("above_macro")

        # --- primary: EMA stack alignment state (-1 / 0 / +1) -----------------
        bullish = (ema_10 > ema_21) & (ema_21 > ema_200)
        bearish = (ema_10 < ema_21) & (ema_21 < ema_200)
        stack_state = pd.Series(
            np.where(bullish.to_numpy(), 1.0, np.where(bearish.to_numpy(), -1.0, 0.0)),
            index=idx,
            name="stack_state",
        )

        metadata: dict[str, pd.Series] = {
            "ema_10": ema_10,
            "ema_21": ema_21,
            "ema_50": ema_50,
            "ema_200": ema_200,
            "atr_stop_line": atr_stop_line,
            "sma_32": sma_32,
            "sma_64": sma_64,
            "sma_128": sma_128,
            "sma_200": sma_200,
            "long_trigger": long_trigger,
            "exit_trigger": exit_trigger,
            "above_macro": above_macro,
            "stack_state": stack_state,
        }

        return IndicatorResult(
            name=self.name,
            values=stack_state,
            metadata=metadata,
            params={
                "fast_ema": p.fast_ema,
                "mid_ema": p.mid_ema,
                "exit_ema": p.exit_ema,
                "macro_ema": p.macro_ema,
                "atr_stop_buffer": p.atr_stop_buffer,
                "atr_length": p.atr_length,
                "sma_band": list(p.sma_band),
                "exact_lines": (
                    "ema_10/21/50/200 (section 9) and sma_32/64/128/200 "
                    "(section 15) are exact deterministic functions of OHLCV "
                    "via tos._primitives.ema/sma"
                ),
                "canonical_deviation": (
                    "FLAGGED / NOT-vendor-verified: atr_stop_line = close - "
                    "atr_stop_buffer*ATR(atr_length) (per-bar buffer stop); "
                    "long_trigger = ema_10>ema_21>ema_200 and close>ema_10; "
                    "exit_trigger = close<ema_50. Vendor LONG/EXIT logic is "
                    "proprietary (originals section 9) — these are canonical "
                    "interpretations, not a faithful vendor reproduction."
                ),
                "causal_deviation": "none — all sub-parts are trailing/contemporaneous",
            },
        )
