"""Chande Breakout Buddy — Adaptive Donchian (clean-room, ``tsp`` layer).

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 8
(lines ~72-75). The original is the Tushar-Chande "Breakout Buddy" adaptive
Donchian channel published on the TrendSpider store; the operator upload gives
only the **param vector and on-screen channel values**, not source. Per the
class policy (section 37-41: "B — rebuild from spec ... interpretation
documented"), this module is a transparent rebuild of the *published adaptive-
Donchian concept*, with the adaptive mapping itself **FLAGGED as a canonical
interpretation** (see ``ADAPTIVE INTERPRETATION`` below and the
``adaptive_interpretation`` note recorded in :attr:`IndicatorResult.params`).

Param string (NVDA, 15-min): ``min_Channel 10 · max_Channel 30 · min_Offset 10
· max_Offset 20 · Paint Long 1 · Paint Short 1``. Plots labelled ``HH_20``,
``CHAD Up``, ``LL_20``, ``CHAD Dn`` (+ fills).

DOCUMENTED goldens (NVDA 15-min, NOT reproducible here — see DATA REALITY)
-------------------------------------------------------------------------
``(10, 30, 10, 20, 1, 1)`` ->  ``223.640  214.580  223.640  223.640  214.580
214.580``.  These are TrendSpider's on-screen HH/LL channel readings at the
2026-06-03 close (NVDA 15-min C 214.85). The local data lake has **only SPY**
(daily + intraday); **NVDA / 15-min-index data are NOT available**, so these six
numbers are a DOCUMENTED REFERENCE only — they are not asserted by any test in
this repo. The interpretation that reproduces them (``HH_20`` = the 223.640
cluster = upper channel; ``LL_20`` = the 214.580 cluster = lower channel; the
repeats are the two paint series echoing the same channel values) is recorded
here for cross-vendor validation if NVDA 15-min is ever ingested. The "20" in
the ``HH_20``/``LL_20`` plot labels is the channel length the adaptive rule had
selected on that bar (it sits inside ``[min_channel, max_channel] = [10, 30]``),
which is consistent with this adaptive mapping but cannot be exact-verified
without the bars.

ADAPTIVE INTERPRETATION (FLAGGED — canonical, not a verbatim clone)
------------------------------------------------------------------
Chande's idea is to **shorten the Donchian channel in high volatility and
lengthen it in low volatility** so the breakout band tracks fast markets and
relaxes in quiet ones. The exact volatility statistic and mapping curve are not
in the ground truth, so this module adopts a single explicit, causal canonical
form (flagged so it is never mistaken for the original):

1. **Volatility measure** ``vol[t]`` — a causal trailing realised-volatility
   proxy: the rolling standard deviation of 1-bar log returns over
   ``min_channel`` bars ending at ``t`` (population ``ddof=0``; uses only bars
   ``0..t``). The first bar has no return; ``vol`` is NaN until ``min_channel``
   returns exist.

2. **Volatility rank** ``vol_rank[t]`` in ``[0, 1]`` — the causal percentile
   rank of ``vol[t]`` within the trailing window ``vol[t-vol_rank_lookback+1
   .. t]`` (fraction of values in that window that are ``<= vol[t]``). This is a
   *trailing* rank, never a full-sample normalisation, so it is
   truncation-invariant. NaN until a full ``vol_rank_lookback`` window of finite
   ``vol`` exists; during warm-up the length defaults to ``max_channel`` (the
   longest, calmest-market channel) so early bars are conservative.

3. **Adaptive length** (the spec's formula, verbatim)::

       length[t] = round( max_channel - vol_rank[t] * (max_channel - min_channel) )

   High volatility (``vol_rank -> 1``) -> ``length -> min_channel`` (short,
   reactive). Low volatility (``vol_rank -> 0``) -> ``length -> max_channel``
   (long, slow). ``length[t]`` is clamped into ``[min_channel, max_channel]``
   and is an integer.

4. **Adaptive Donchian band** — over the **trailing** window of the per-bar
   length ending at ``t`` (causal: only bars ``t-length+1 .. t``)::

       upper_channel[t] = max(high[t-length[t]+1 .. t])
       lower_channel[t] = min(low [t-length[t]+1 .. t])
       mid_channel[t]   = (upper_channel[t] + lower_channel[t]) / 2

   Because the window length varies per bar, this is computed with an explicit
   causal loop (a vectorised rolling op cannot take a per-bar window) — exactly
   as the handoff permits ("a causal loop is fine").

5. **Adaptive offset** ``offset[t]`` in ``[min_offset, max_offset]`` — the same
   volatility-rank mapping applied to the offset band (``offset[t] = round(
   min_offset + vol_rank[t] * (max_offset - min_offset))``). The ground truth
   lists ``min_Offset/max_Offset`` but does not show an offset plot value, so
   ``offset`` is exposed as a documented diagnostic series only and does NOT
   shift the published channel (kept faithful to the visible HH/LL plots). It is
   FLAGGED in params; it is not used to gate the breakout flags.

6. **Breakout flags** (the ``CHAD Up`` / ``CHAD Dn`` markers) — a new breakout
   fires when the bar's high pushes **above the prior bar's** upper channel
   (``chad_up``) or the low pushes **below the prior bar's** lower channel
   (``chad_down``). Comparing against the *prior* bar's band (``shift(1)``)
   keeps the flag causal and avoids the trivial "today's high is inside today's
   own max" tautology::

       chad_up[t]   = 1.0 if high[t] > upper_channel[t-1] else 0.0
       chad_down[t] = 1.0 if low [t] < lower_channel[t-1] else 0.0

   ``paint_long`` / ``paint_short`` (both ``1`` in the ground truth) toggle
   whether the up / down flag is emitted; with the defaults both are on.

CAUSALITY
---------
Every sub-part at bar ``t`` reads only bars ``0..t``: returns and their rolling
stdev are trailing; the percentile rank uses a trailing window; the adaptive
length depends only on ``vol_rank[t]``; the Donchian max/min uses a trailing
window of that length; the breakout flags read the *prior* bar's band. There is
no centred window, no full-sample normalisation, no forward shift, no forward
indexing. The package-wide truncation suite (and this module's own
truncation-invariance test) therefore pass: appending future bars never changes
any value at ``t``.

Sub-parts exposed in ``metadata`` (every meaningful internal state, numeric)::

* ``upper_channel`` — adaptive Donchian upper band (``HH``).
* ``lower_channel`` — adaptive Donchian lower band (``LL``).
* ``mid_channel``  — midpoint (primary ``values``).
* ``channel_length`` — the per-bar adaptive integer length (float-typed series).
* ``vol_rank`` — the causal trailing volatility rank in ``[0, 1]``.
* ``offset`` — the adaptive offset diagnostic in ``[min_offset, max_offset]``.
* ``chad_up`` — 1.0 on a breakout above the prior upper channel, else 0.0.
* ``chad_down`` — 1.0 on a breakout below the prior lower channel, else 0.0.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class ChandeDonchianParams:
    """Ground-truth params for the Chande adaptive Donchian ``(10, 30, 10, 20, 1, 1)``.

    Attributes:
        min_channel: shortest Donchian length (high-volatility limit).
        max_channel: longest Donchian length (low-volatility limit); also the
            default ``vol_rank_lookback``.
        min_offset: shortest adaptive offset (diagnostic band).
        max_offset: longest adaptive offset.
        paint_long: ``1`` emits ``chad_up`` breakout flags, ``0`` suppresses.
        paint_short: ``1`` emits ``chad_down`` breakout flags, ``0`` suppresses.
        vol_rank_lookback: trailing window for the volatility percentile rank;
            defaults to ``max_channel`` (matches the ground-truth panel).
    """

    min_channel: int = 10
    max_channel: int = 30
    min_offset: int = 10
    max_offset: int = 20
    paint_long: int = 1
    paint_short: int = 1
    vol_rank_lookback: int = 30


class ChandeAdaptiveDonchian(Indicator):
    """Causal adaptive Donchian channel (clean-room "Chande Breakout Buddy").

    The Donchian length adapts per bar to a causal trailing volatility rank:
    high volatility shortens the channel toward ``min_channel``, low volatility
    lengthens it toward ``max_channel``. Upper / lower bands are the trailing
    highest-high / lowest-low over that per-bar length; breakout flags fire when
    price clears the **prior** bar's band. See the module docstring for the
    FLAGGED adaptive interpretation and the DOCUMENTED NVDA goldens.
    """

    name = "Chande Adaptive Donchian"

    def __init__(self, params: ChandeDonchianParams | None = None) -> None:
        self.params = params or ChandeDonchianParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)

        p = self.params
        min_ch = int(p.min_channel)
        max_ch = int(p.max_channel)
        min_off = int(p.min_offset)
        max_off = int(p.max_offset)
        lookback = int(p.vol_rank_lookback)
        if min_ch < 1:
            raise ValueError("min_channel must be >= 1")
        if max_ch < min_ch:
            raise ValueError("max_channel must be >= min_channel")
        if max_off < min_off:
            raise ValueError("max_offset must be >= min_offset")
        if lookback < 1:
            raise ValueError("vol_rank_lookback must be >= 1")

        idx = df.index
        n = len(df)
        high = df["high"].to_numpy(dtype=float)
        low = df["low"].to_numpy(dtype=float)
        close = df["close"].astype(float)

        # --- (1) causal trailing realised-vol proxy -------------------------
        # 1-bar log returns; rolling population stdev over min_channel returns.
        log_ret = np.log(close / close.shift(1))
        vol = log_ret.rolling(min_ch, min_periods=min_ch).std(ddof=0).to_numpy(dtype=float)

        # --- (2) causal trailing percentile rank of vol in [0, 1] -----------
        vol_rank = self._trailing_percentile_rank(vol, lookback)

        # --- (3) adaptive integer length, clamped to [min_ch, max_ch] -------
        # Warm-up (vol_rank NaN) -> longest (calmest) channel = max_channel.
        rank_for_len = np.where(np.isnan(vol_rank), 0.0, vol_rank)
        raw_len = np.rint(max_ch - rank_for_len * (max_ch - min_ch))
        length = np.clip(raw_len, min_ch, max_ch).astype(int)

        # --- (5) adaptive offset diagnostic in [min_off, max_off] -----------
        raw_off = np.rint(min_off + rank_for_len * (max_off - min_off))
        offset = np.clip(raw_off, min_off, max_off).astype(float)

        # --- (4) adaptive Donchian band over the per-bar trailing length ----
        upper = np.full(n, np.nan, dtype=float)
        lower = np.full(n, np.nan, dtype=float)
        for t in range(n):
            ln = length[t]
            start = t - ln + 1
            if start < 0:
                # Not enough history for the selected length: use what exists
                # (still strictly trailing — only bars 0..t).
                start = 0
            upper[t] = high[start : t + 1].max()
            lower[t] = low[start : t + 1].min()
        mid = (upper + lower) / 2.0

        # --- (6) breakout flags vs the PRIOR bar's band (causal) ------------
        prev_upper = np.concatenate(([np.nan], upper[:-1]))
        prev_lower = np.concatenate(([np.nan], lower[:-1]))
        chad_up = np.where(high > prev_upper, 1.0, 0.0)
        chad_down = np.where(low < prev_lower, 1.0, 0.0)
        if not p.paint_long:
            chad_up[:] = 0.0
        if not p.paint_short:
            chad_down[:] = 0.0

        upper_s = pd.Series(upper, index=idx, name="upper_channel")
        lower_s = pd.Series(lower, index=idx, name="lower_channel")
        mid_s = pd.Series(mid, index=idx, name="mid_channel")

        metadata = {
            "upper_channel": upper_s,
            "lower_channel": lower_s,
            "mid_channel": mid_s,
            "channel_length": pd.Series(length.astype(float), index=idx, name="channel_length"),
            "vol_rank": pd.Series(vol_rank, index=idx, name="vol_rank"),
            "offset": pd.Series(offset, index=idx, name="offset"),
            "chad_up": pd.Series(chad_up, index=idx, name="chad_up"),
            "chad_down": pd.Series(chad_down, index=idx, name="chad_down"),
        }

        return IndicatorResult(
            name=self.name,
            values=mid_s,
            metadata=metadata,
            params={
                "min_channel": min_ch,
                "max_channel": max_ch,
                "min_offset": min_off,
                "max_offset": max_off,
                "paint_long": int(p.paint_long),
                "paint_short": int(p.paint_short),
                "vol_rank_lookback": lookback,
                "adaptive_interpretation": (
                    "FLAGGED canonical: length = round(max_channel - vol_rank * "
                    "(max_channel - min_channel)); vol_rank = causal trailing "
                    "percentile rank of rolling stdev of log returns; bands are "
                    "trailing HH/LL over the per-bar length; breakout vs prior "
                    "bar's band. Chande source not in ground truth."
                ),
                "documented_goldens_nvda_15m": "223.640 214.580 (NVDA not in lake)",
                "offset_note": ("diagnostic only; does not shift the published HH/LL channel"),
            },
        )

    @staticmethod
    def _trailing_percentile_rank(vol: np.ndarray, lookback: int) -> np.ndarray:
        """Causal trailing percentile rank of ``vol[t]`` in its trailing window.

        ``rank[t] = (# of finite vol[j], t-lookback+1 <= j <= t, with
        vol[j] <= vol[t]) / (# of finite vol[j] in that window)`` — in ``[0, 1]``.
        Requires the full ``lookback`` window of finite ``vol`` values; NaN
        before then (so the adaptive length falls back to ``max_channel`` during
        warm-up). Strictly trailing -> truncation-invariant.
        """
        n = vol.shape[0]
        out = np.full(n, np.nan, dtype=float)
        for t in range(n):
            start = t - lookback + 1
            if start < 0:
                continue
            window = vol[start : t + 1]
            if np.isnan(window).any():
                continue
            vt = vol[t]
            out[t] = float(np.count_nonzero(window <= vt)) / float(window.shape[0])
        return out
