"""Spread-crossing cost model for the 0DTE study (pre-reg §8) — all Stage-B NET.

Per-leg cost = the **crossed half-spread**, calibrated by moneyness bucket from the
captured ORATS/UW 0DTE chain snapshots (`data/capture/zero_dte/chain`), with a
**slippage floor** of one tick ($0.05) per leg per side. Applied at BOTH entry and
exit of every leg, so a 2-leg vertical incurs 4 half-spread crossings round-trip.

Capture history is thin (the store started 2026-06-04), so half-spreads are pooled
across time-of-day (only ~1 snapshot/day available) and bucketed by moneyness; the
thinness is reported, not hidden. The frozen-smile pricer's documented error band
(pre-reg §8) is carried separately as `PRICER_ERROR_PTS` for PnL CIs.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

TICK = 0.05  # one SPX option tick ($0.05) — the per-leg-per-side slippage floor
# Frozen-smile pricer day-1 calibration error band (SPX pts), pre-reg §8.
PRICER_ERROR_PTS = 5.98
PRICER_ERROR_ATM_PTS = 7.57
# Moneyness bin edges: ±3% of spot in 0.5% steps (SPX 0DTE strikes cluster here).
_DEFAULT_BINS = np.round(np.arange(-0.030, 0.0301, 0.005), 4)


@dataclass(frozen=True)
class CostModel:
    """Moneyness-bucketed crossed-half-spread cost model (option-price points)."""

    bin_edges: np.ndarray
    half_spread_by_bin: np.ndarray  # median half-spread per bin (NaN where empty)
    floor: float = TICK
    n_calibration_rows: int = 0

    def leg_half_spread(self, strike: float, spot: float) -> float:
        """Crossed half-spread (points) to fill one leg at ``strike`` given ``spot``."""
        m = strike / spot - 1.0
        idx = int(np.clip(np.digitize(m, self.bin_edges) - 1, 0, len(self.half_spread_by_bin) - 1))
        hs = self.half_spread_by_bin[idx]
        if not np.isfinite(hs):
            hs = self.floor
        return float(max(hs, self.floor))

    def round_trip_cost(self, strikes: list[float], spot: float) -> float:
        """Total round-trip cost (entry+exit) for a multi-leg structure, in points."""
        return 2.0 * sum(self.leg_half_spread(k, spot) for k in strikes)


def calibrate_cost_model(
    chain: pd.DataFrame, spot: float, *, bin_edges: np.ndarray | None = None
) -> CostModel:
    """Calibrate a :class:`CostModel` from a captured 0DTE chain snapshot.

    ``chain`` needs ``strike``, ``bid``, ``ask`` columns; rows with a valid
    two-sided quote (``ask >= bid >= 0``, ``ask > 0``) contribute. Half-spread =
    ``(ask - bid) / 2``; the per-bin statistic is the median.
    """
    edges = _DEFAULT_BINS if bin_edges is None else np.asarray(bin_edges, dtype=float)
    if spot <= 0:
        raise ValueError("spot must be positive")
    bid = pd.to_numeric(chain["bid"], errors="coerce")
    ask = pd.to_numeric(chain["ask"], errors="coerce")
    strike = pd.to_numeric(chain["strike"], errors="coerce")
    valid = (ask > 0) & (bid >= 0) & (ask >= bid) & strike.notna()
    hs = ((ask - bid) / 2.0)[valid]
    m = (strike[valid] / spot - 1.0).to_numpy()
    n_bins = len(edges) - 1
    by_bin = np.full(n_bins, np.nan, dtype=float)
    if hs.size:
        bin_idx = np.clip(np.digitize(m, edges) - 1, 0, n_bins - 1)
        hs_arr = hs.to_numpy()
        for b in range(n_bins):
            sel = hs_arr[bin_idx == b]
            if sel.size:
                by_bin[b] = float(np.median(sel))
    return CostModel(
        bin_edges=edges,
        half_spread_by_bin=by_bin,
        floor=TICK,
        n_calibration_rows=int(valid.sum()),
    )
