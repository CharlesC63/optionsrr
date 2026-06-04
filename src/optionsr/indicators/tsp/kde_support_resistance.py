"""KDE Support & Resistance — clean-room causal rebuild of the Kodexius study.

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 4
(lines ~47-51). Param string copied from the chart legend::

    KDE Support & Resistance
      (8, 8, 220, 120, 4, 0.32, 0.65, 20, Gaussian,
       Auto (Silverman), 1, 0.45, 8, 14, 420, 0.22, yes, small)

Panel mapping (the executable inputs; the last two — "Show Labels ✓ small" — are
cosmetic and not modelled):

==================================  =====================  ====================
Panel field                         :class:`KdeSrParams`   ground-truth value
==================================  =====================  ====================
Pivot Left                          ``pivot_left``         8
Pivot Right                         ``pivot_right``        8
Pivot Sample Size                   ``pivot_sample_size``  220
KDE Grid Bins                       ``kde_grid_bins``      120
Levels Per Side                     ``levels_per_side``    4
Peak Filter (0-1)                   ``peak_filter``        0.32
Min Separation (ATR)                ``min_separation_atr`` 0.65
Min Pivots Per KDE                  ``min_pivots_per_kde`` 20
Kernel                              (Gaussian, fixed)      Gaussian
Bandwidth                           (Auto/Silverman)       Auto (Silverman)
Silverman Multiplier                ``silverman_mult``     1
ATR Bandwidth Multiplier            ``atr_bandwidth_mult`` 0.45
Min Bandwidth (Ticks)              ``min_bandwidth_ticks`` 8
ATR Length                          ``atr_length``         14
Zone Lookback Bars                  ``zone_lookback_bars`` 420
Zone Half Width (ATR)              ``zone_half_width_atr`` 0.22
(implied) tick size                 ``tick_size``          0.01
==================================  =====================  ====================

DOCUMENTED GOLDENS ($SPX 5-min, 2026-06-03 close) — NOT executable here
-----------------------------------------------------------------------
The lake holds only SPY (daily ETF + intraday) — **no $SPX 5-min**. The four
on-chart levels are therefore recorded as DOCUMENTED references (numbers +
strength), never asserted as exact floats:

    R 7595.03  (KDE 96.3%)
    S 7567.22  (KDE 100.0%)
    R 7530.87  (KDE 78.5%)
    S 7501.75  (KDE 84.9%)

The executable test instead plants controlled pivot CLUSTERS in a synthetic
OHLCV frame and asserts the algorithm's *structure* — level count per side,
proximity of the strongest level to the planted cluster, strength ordering,
strengths in (0, 1], resistances above / supports below the close — plus full
truncation-invariance. That is the handoff's stated bar for a feed we cannot
reproduce ("assert level proximity + ordering + count within documented
tolerance, not exact floats").

CAUSALITY (NON-NEGOTIABLE) — event-driven recompute, latch between
------------------------------------------------------------------
A repaint S/R tool recomputes its level set on every bar from the *full* pivot
pool, including pivots that have not yet confirmed — pure look-ahead. This
rebuild keeps the same KDE-over-pivots algorithm but makes it truncation-
invariant exactly the way :mod:`optionsr.indicators.tos.swing_levels` does:

1. Pivots are detected with :func:`optionsr.indicators.tsp._common.causal_pivots`
   (left=``pivot_left``, right=``pivot_right``). A pivot at bar ``k`` becomes
   *known* only at its confirmation bar ``c = k + pivot_right`` — never at ``k``.
   Highs and lows are pooled into one price sample; each carries its confirm bar.
2. The level set is recomputed **only on confirmation bars**. At confirm bar
   ``c`` the KDE uses only the trailing ``pivot_sample_size`` pivots whose
   confirm bar is ``<= c`` (need ``>= min_pivots_per_kde``, else no update). All
   bandwidth inputs (``ATR14[c]``) and the slice anchor (``close[c]``) are read
   at bar ``c`` only.
3. Between confirmation bars every level slot is **latched forward** from the bar
   it was published. ``dist_to_nearest_*`` is recomputed every bar from
   ``close[t]`` and the latched levels — causal, since the levels were fixed at
   or before ``t``.

Consequently appending future bars never changes any sub-part at bar ``t`` (the
truncation-invariance gate proves it).

Bandwidth interpretation (FLAGGED-CANONICAL)
--------------------------------------------
"Auto (Silverman)" with an ATR floor and a tick floor is published in words on
the panel but not as a closed formula. The canonical reading used here — and
recorded in ``params['bandwidth_rule']`` — is::

    silverman_bw = 1.06 * std(sample) * n ** (-1 / 5)      # Silverman's rule
    bw = max(silverman_bw * silverman_mult,                 # Silverman branch
             atr_bandwidth_mult * ATR14[c],                 # volatility floor
             min_bandwidth_ticks * tick_size)               # tick floor

``std`` is the population std of the trailing pivot sample. This is the standard
Silverman bandwidth; the two floors are the panel's ATR-multiplier and
min-bandwidth-ticks fields. Flagged because the vendor's exact blend is not
published — the *shape* (Silverman + max-of-floors) is canonical, the precise
constant could differ. It does not affect causality.

Zone fields (``zone_lookback_bars``, ``zone_half_width_atr``)
-------------------------------------------------------------
The panel's "Zone" fields shade a band around each level. ``zone_lookback_bars``
optionally restricts the KDE grid to the price range of the trailing window
(used here to bound the grid causally: grid spans the intersection of the sample
range and the last ``zone_lookback_bars`` bars' range up to ``c``).
``zone_half_width_atr`` is exposed as a per-level half-width in ATR units
(metadata ``r*_zone_half_width`` / ``s*_zone_half_width``) for downstream zone
drawing; it does not alter level selection.

Sub-parts exposed (every one a named numeric ``pd.Series`` in ``metadata``)
---------------------------------------------------------------------------
* ``r1_price`` .. ``r4_price`` — resistance levels above ``close[c]``, strongest
  first (NaN slot when fewer than 4 found).
* ``r1_strength`` .. ``r4_strength`` — normalised KDE density (0, 1] at each.
* ``s1_price`` .. ``s4_price`` — support levels below ``close[c]``, strongest
  first.
* ``s1_strength`` .. ``s4_strength`` — normalised density at each support.
* ``dist_to_nearest_resistance`` — ``min(r*_price) - close[t]`` (>= 0; NaN when
  no resistance latched). Primary ``values``.
* ``dist_to_nearest_support`` — ``close[t] - max(s*_price)`` (>= 0; NaN when
  none).
* ``r*_zone_half_width`` / ``s*_zone_half_width`` — ``zone_half_width_atr *
  ATR14`` at the publishing bar (zone band, for drawing).
* ``kde_updated`` — 1.0 on bars where the level set was recomputed (a pivot
  confirmation that met ``min_pivots_per_kde``), else 0.0.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tos._primitives import atr
from optionsr.indicators.tsp._common import causal_pivots

_SILVERMAN_CONST = 1.06
_SILVERMAN_EXP = -1.0 / 5.0


@dataclass(frozen=True)
class KdeSrParams:
    """Ground-truth params: ``KDE S&R(8,8,220,120,4,0.32,0.65,20,...,1,0.45,8,14,420,0.22)``."""

    pivot_left: int = 8
    pivot_right: int = 8
    pivot_sample_size: int = 220
    kde_grid_bins: int = 120
    levels_per_side: int = 4
    peak_filter: float = 0.32
    min_separation_atr: float = 0.65
    min_pivots_per_kde: int = 20
    silverman_mult: float = 1.0
    atr_bandwidth_mult: float = 0.45
    min_bandwidth_ticks: int = 8
    atr_length: int = 14
    zone_lookback_bars: int = 420
    zone_half_width_atr: float = 0.22
    tick_size: float = 0.01


@dataclass(frozen=True)
class _LevelSet:
    """One recompute's published level set (resistances above, supports below close)."""

    resistance_prices: np.ndarray  # strongest-first, above close[c]
    resistance_strengths: np.ndarray
    support_prices: np.ndarray  # strongest-first, below close[c]
    support_strengths: np.ndarray
    zone_half_width: float  # zone_half_width_atr * ATR14[c]


class KdeSupportResistance(Indicator):
    """Causal KDE support/resistance (clean-room of Kodexius "KDE Support & Resistance").

    The level set is recomputed only on pivot confirmation bars from the trailing
    ``pivot_sample_size`` confirmed pivots, then latched forward. Resistances are
    the strongest KDE peaks above ``close[c]``; supports the strongest below.
    Strengths are the normalised KDE density (0, 1] at each level. Every sub-part
    is truncation-invariant.
    """

    name = "KDE Support & Resistance"

    def __init__(self, params: KdeSrParams | None = None) -> None:
        self.params = params or KdeSrParams()

    # ----------------------------------------------------------------- compute
    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        self._validate_params(p)

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)
        close_np = close.to_numpy(dtype=float)
        idx = df.index
        n = len(df)

        atr14 = atr(high, close, low, p.atr_length).to_numpy(dtype=float)

        ev = causal_pivots(high, low, p.pivot_left, p.pivot_right)

        # Pool highs + lows into one (confirm_bar, price) stream, sorted by the bar
        # the pivot becomes KNOWN. Ties keep insertion order (stable sort).
        confirm_bars = np.concatenate([ev.high_confirm_bar, ev.low_confirm_bar])
        pivot_prices = np.concatenate([ev.high_value, ev.low_value])
        order = np.argsort(confirm_bars, kind="stable")
        confirm_bars = confirm_bars[order]
        pivot_prices = pivot_prices[order]

        ng = p.levels_per_side
        r_price = np.full((ng, n), np.nan)
        r_strength = np.full((ng, n), np.nan)
        s_price = np.full((ng, n), np.nan)
        s_strength = np.full((ng, n), np.nan)
        r_zone = np.full((ng, n), np.nan)
        s_zone = np.full((ng, n), np.nan)
        kde_updated = np.zeros(n, dtype=float)

        # Unique, sorted confirmation bars that fall inside the frame.
        update_bars = np.unique(confirm_bars[(confirm_bars >= 0) & (confirm_bars < n)])

        last_set: _LevelSet | None = None
        bi = 0  # index into the running publish loop
        for c in update_bars.tolist():
            # Trailing pivots whose confirm bar <= c.
            mask = confirm_bars <= c
            sample = pivot_prices[mask]
            if sample.shape[0] >= p.min_pivots_per_kde:
                sample = sample[-p.pivot_sample_size :]
                ls = self._compute_level_set(
                    sample=sample,
                    close_c=close_np[c],
                    atr_c=atr14[c],
                    grid_lo=self._grid_low(low, c),
                    grid_hi=self._grid_high(high, c),
                )
                if ls is not None:
                    # Latch the PREVIOUS set up to (not incl.) this confirm bar.
                    self._write_range(
                        bi,
                        c,
                        last_set,
                        r_price,
                        r_strength,
                        s_price,
                        s_strength,
                        r_zone,
                        s_zone,
                    )
                    bi = c
                    last_set = ls
                    kde_updated[c] = 1.0
        # Latch the final set to the end of the frame.
        self._write_range(bi, n, last_set, r_price, r_strength, s_price, s_strength, r_zone, s_zone)

        # --- distance-to-nearest (per bar, causal) --------------------------
        dist_res = np.full(n, np.nan)
        dist_sup = np.full(n, np.nan)
        # Nearest resistance = smallest latched r*_price (all are above close[c]
        # at publish; close[t] may drift, so clamp at >= 0). Only columns with at
        # least one latched level are defined — avoid an all-NaN nanmin/nanmax.
        valid_r = (~np.isnan(r_price)).any(axis=0)
        valid_s = (~np.isnan(s_price)).any(axis=0)
        if valid_r.any():
            r_min = np.nanmin(r_price[:, valid_r], axis=0)
            dist_res[valid_r] = np.maximum(r_min - close_np[valid_r], 0.0)
        if valid_s.any():
            s_max = np.nanmax(s_price[:, valid_s], axis=0)
            dist_sup[valid_s] = np.maximum(close_np[valid_s] - s_max, 0.0)

        metadata: dict[str, pd.Series] = {}
        for j in range(ng):
            metadata[f"r{j + 1}_price"] = pd.Series(r_price[j], index=idx, name=f"r{j + 1}_price")
            metadata[f"r{j + 1}_strength"] = pd.Series(
                r_strength[j], index=idx, name=f"r{j + 1}_strength"
            )
            metadata[f"s{j + 1}_price"] = pd.Series(s_price[j], index=idx, name=f"s{j + 1}_price")
            metadata[f"s{j + 1}_strength"] = pd.Series(
                s_strength[j], index=idx, name=f"s{j + 1}_strength"
            )
            metadata[f"r{j + 1}_zone_half_width"] = pd.Series(
                r_zone[j], index=idx, name=f"r{j + 1}_zone_half_width"
            )
            metadata[f"s{j + 1}_zone_half_width"] = pd.Series(
                s_zone[j], index=idx, name=f"s{j + 1}_zone_half_width"
            )
        dist_res_s = pd.Series(dist_res, index=idx, name="dist_to_nearest_resistance")
        metadata["dist_to_nearest_resistance"] = dist_res_s
        metadata["dist_to_nearest_support"] = pd.Series(
            dist_sup, index=idx, name="dist_to_nearest_support"
        )
        metadata["kde_updated"] = pd.Series(kde_updated, index=idx, name="kde_updated")

        return IndicatorResult(
            name=self.name,
            values=dist_res_s,
            metadata=metadata,
            params={
                "pivot_left": p.pivot_left,
                "pivot_right": p.pivot_right,
                "pivot_sample_size": p.pivot_sample_size,
                "kde_grid_bins": p.kde_grid_bins,
                "levels_per_side": p.levels_per_side,
                "peak_filter": p.peak_filter,
                "min_separation_atr": p.min_separation_atr,
                "min_pivots_per_kde": p.min_pivots_per_kde,
                "silverman_mult": p.silverman_mult,
                "atr_bandwidth_mult": p.atr_bandwidth_mult,
                "min_bandwidth_ticks": p.min_bandwidth_ticks,
                "atr_length": p.atr_length,
                "zone_lookback_bars": p.zone_lookback_bars,
                "zone_half_width_atr": p.zone_half_width_atr,
                "tick_size": p.tick_size,
                "bandwidth_rule": (
                    "FLAGGED-CANONICAL: bw = max(1.06*std(sample)*n**(-1/5)*silverman_mult, "
                    "atr_bandwidth_mult*ATR14[c], min_bandwidth_ticks*tick_size)"
                ),
                "causal_deviation": (
                    "level set recomputed ONLY on pivot confirmation bars "
                    "(c = k + pivot_right) from pivots confirmed <= c, then latched "
                    "forward; original recomputes every bar from unconfirmed pivots"
                ),
            },
        )

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _validate_params(p: KdeSrParams) -> None:
        if p.pivot_left < 1 or p.pivot_right < 1:
            raise ValueError("pivot_left and pivot_right must be >= 1")
        if p.kde_grid_bins < 2:
            raise ValueError("kde_grid_bins must be >= 2")
        if p.levels_per_side < 1:
            raise ValueError("levels_per_side must be >= 1")
        if not (0.0 <= p.peak_filter <= 1.0):
            raise ValueError("peak_filter must be in [0, 1]")
        if p.min_pivots_per_kde < 2:
            raise ValueError("min_pivots_per_kde must be >= 2")
        if p.pivot_sample_size < p.min_pivots_per_kde:
            raise ValueError("pivot_sample_size must be >= min_pivots_per_kde")
        if p.tick_size <= 0:
            raise ValueError("tick_size must be > 0")

    def _grid_low(self, low: pd.Series, c: int) -> float:
        lb = max(0, c - self.params.zone_lookback_bars + 1)
        return float(low.iloc[lb : c + 1].min())

    def _grid_high(self, high: pd.Series, c: int) -> float:
        lb = max(0, c - self.params.zone_lookback_bars + 1)
        return float(high.iloc[lb : c + 1].max())

    def _bandwidth(self, sample: np.ndarray, atr_c: float) -> float:
        """FLAGGED-CANONICAL bandwidth: max(Silverman, ATR floor, tick floor)."""
        p = self.params
        n = sample.shape[0]
        std = float(np.std(sample))  # population std
        silverman = _SILVERMAN_CONST * std * (n**_SILVERMAN_EXP)
        atr_floor = p.atr_bandwidth_mult * (atr_c if np.isfinite(atr_c) else 0.0)
        tick_floor = p.min_bandwidth_ticks * p.tick_size
        bw = max(silverman * p.silverman_mult, atr_floor, tick_floor)
        # Guard against a degenerate all-equal sample (std=0, atr nan): fall back
        # to the tick floor, which is always > 0.
        return bw if bw > 0.0 else tick_floor

    def _compute_level_set(
        self,
        *,
        sample: np.ndarray,
        close_c: float,
        atr_c: float,
        grid_lo: float,
        grid_hi: float,
    ) -> _LevelSet | None:
        """Build one normalised KDE, extract peaks, split into R (above) / S (below)."""
        p = self.params
        bw = self._bandwidth(sample, atr_c)

        # Grid over the lookback price range (causal: only bars <= c contribute).
        lo = min(grid_lo, float(sample.min()))
        hi = max(grid_hi, float(sample.max()))
        if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
            return None
        grid = np.linspace(lo, hi, p.kde_grid_bins)

        # Gaussian KDE density on the grid: sum of N(grid; mu=pivot, sigma=bw).
        # (grid[:, None] - sample[None, :]) / bw  ->  (bins, n_pivots)
        z = (grid[:, None] - sample[None, :]) / bw
        dens = np.exp(-0.5 * z * z).sum(axis=1)
        dmax = float(dens.max())
        if dmax <= 0.0:
            return None
        dens = dens / dmax  # normalise to (0, 1]

        peak_idx = self._local_maxima(dens)
        peak_idx = peak_idx[dens[peak_idx] >= p.peak_filter]
        if peak_idx.size == 0:
            return None

        peak_prices = grid[peak_idx]
        peak_strengths = dens[peak_idx]

        min_sep = p.min_separation_atr * (atr_c if np.isfinite(atr_c) else 0.0)
        # Enforce min separation per side after splitting, keeping strongest first.
        res_mask = peak_prices > close_c
        sup_mask = peak_prices < close_c
        r_prices, r_str = self._select_side(
            peak_prices[res_mask], peak_strengths[res_mask], min_sep, p.levels_per_side
        )
        s_prices, s_str = self._select_side(
            peak_prices[sup_mask], peak_strengths[sup_mask], min_sep, p.levels_per_side
        )
        zone_hw = p.zone_half_width_atr * (atr_c if np.isfinite(atr_c) else 0.0)
        return _LevelSet(
            resistance_prices=r_prices,
            resistance_strengths=r_str,
            support_prices=s_prices,
            support_strengths=s_str,
            zone_half_width=zone_hw,
        )

    @staticmethod
    def _local_maxima(dens: np.ndarray) -> np.ndarray:
        """Indices of strict-or-plateau-edge local maxima of a 1-D density.

        A point is a peak if it is >= both neighbours and strictly > at least one
        (the interior test); the two endpoints qualify when they beat their single
        neighbour. Plateaus collapse to a single representative (the left edge).
        """
        m = dens.shape[0]
        if m == 1:
            return np.array([0], dtype=int)
        peaks: list[int] = []
        for i in range(m):
            left = dens[i - 1] if i > 0 else -np.inf
            right = dens[i + 1] if i < m - 1 else -np.inf
            if dens[i] >= left and dens[i] >= right and (dens[i] > left or dens[i] > right):
                # Collapse plateaus: skip if the previous bin is an equal-value peak.
                if peaks and dens[peaks[-1]] == dens[i] and i - peaks[-1] == 1:
                    continue
                peaks.append(i)
        return np.asarray(peaks, dtype=int)

    @staticmethod
    def _select_side(
        prices: np.ndarray, strengths: np.ndarray, min_sep: float, k: int
    ) -> tuple[np.ndarray, np.ndarray]:
        """Greedy strongest-first selection enforcing a minimum price separation."""
        if prices.size == 0:
            return np.empty(0), np.empty(0)
        order = np.argsort(strengths)[::-1]  # strongest first
        chosen_p: list[float] = []
        chosen_s: list[float] = []
        for j in order.tolist():
            pr = float(prices[j])
            if all(abs(pr - cp) >= min_sep for cp in chosen_p):
                chosen_p.append(pr)
                chosen_s.append(float(strengths[j]))
                if len(chosen_p) >= k:
                    break
        return np.asarray(chosen_p), np.asarray(chosen_s)

    @staticmethod
    def _write_range(
        start: int,
        stop: int,
        ls: _LevelSet | None,
        r_price: np.ndarray,
        r_strength: np.ndarray,
        s_price: np.ndarray,
        s_strength: np.ndarray,
        r_zone: np.ndarray,
        s_zone: np.ndarray,
    ) -> None:
        """Latch a level set into columns ``[start, stop)`` (NaN when ``ls`` is None)."""
        if ls is None or stop <= start:
            return
        ng = r_price.shape[0]
        for j in range(ng):
            if j < ls.resistance_prices.shape[0]:
                r_price[j, start:stop] = ls.resistance_prices[j]
                r_strength[j, start:stop] = ls.resistance_strengths[j]
                r_zone[j, start:stop] = ls.zone_half_width
            if j < ls.support_prices.shape[0]:
                s_price[j, start:stop] = ls.support_prices[j]
                s_strength[j, start:stop] = ls.support_strengths[j]
                s_zone[j, start:stop] = ls.zone_half_width
