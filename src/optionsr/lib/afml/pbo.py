"""AFML Ch 11 — Probability of Backtest Overfitting (PBO) via CSCV.

Implements Bailey, Borwein, López de Prado & Zhu (2014)'s Combinatorially
Symmetric Cross-Validation (CSCV) procedure for estimating the probability
that the strategy whose in-sample Sharpe is the best of ``N`` candidates
underperforms out-of-sample.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not currently expose a PBO helper. This implementation
follows the AFML §11.3 reference algorithm verbatim.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import numpy.typing as npt
import pandas as pd

__all__ = ["compute_pbo"]


def _sharpe(rets: npt.NDArray[np.float64]) -> float:
    """Annualisation-free Sharpe — mean / std with ``ddof=1``."""
    if rets.size < 2:
        return 0.0
    std = float(np.std(rets, ddof=1))
    if std == 0.0 or not np.isfinite(std):
        return 0.0
    return float(np.mean(rets)) / std


def compute_pbo(folds: list[pd.Series]) -> float:
    """Probability of Backtest Overfitting via CSCV (AFML §11.3).

    Args:
        folds: List of per-strategy return series. All series must share the
            same index (same time grid) and be of identical length ``T``. Each
            series is one candidate strategy's bar-level returns.

    Returns:
        Probability in ``[0, 1]`` that the in-sample winner has a negative
        out-of-sample relative rank — i.e. it loses to the median when
        evaluated on the complementary slice.

    Raises:
        ValueError: if fewer than 2 strategies are supplied, series lengths
            differ, or the series length is below 4 (CSCV needs at least 2
            even-sized slices).
    """
    n_strategies = len(folds)
    if n_strategies < 2:
        raise ValueError(f"need at least 2 strategies for CSCV, got {n_strategies!r}")

    lengths = {len(s) for s in folds}
    if len(lengths) != 1:
        raise ValueError(f"all return series must have identical length, got {lengths!r}")
    T = lengths.pop()
    # Even number of equal-sized slices S; we use S=10 (AFML's default
    # worked example) clipped to fit T.
    S = max(2, min(10, T // 2))
    if S % 2 == 1:
        S -= 1
    if S < 2 or T // S < 2:
        raise ValueError(f"series length T={T} too short for CSCV (need T >= 4)")

    # Stack into matrix M of shape (T_trim, n_strategies).
    T_trim = (T // S) * S
    M = np.column_stack([s.to_numpy(dtype=np.float64)[:T_trim] for s in folds])
    slice_size = T_trim // S
    slices = [M[i * slice_size : (i + 1) * slice_size, :] for i in range(S)]

    half = S // 2
    losses = 0
    total = 0
    for J in combinations(range(S), half):
        J_set = set(J)
        J_bar = [i for i in range(S) if i not in J_set]
        in_sample = np.vstack([slices[i] for i in J])
        out_sample = np.vstack([slices[i] for i in J_bar])

        is_sharpes = np.array(
            [_sharpe(in_sample[:, k]) for k in range(n_strategies)],
            dtype=np.float64,
        )
        oos_sharpes = np.array(
            [_sharpe(out_sample[:, k]) for k in range(n_strategies)],
            dtype=np.float64,
        )
        winner = int(np.argmax(is_sharpes))
        # Relative rank of winner's OOS Sharpe across all strategies, in
        # (0, 1]. ``argsort`` ties broken by stable sort which is fine.
        oos_rank = (np.argsort(np.argsort(oos_sharpes))[winner] + 1) / n_strategies
        # Logit of relative rank; "loss" = logit <= 0 i.e. winner is at or
        # below the median.
        if oos_rank <= 0.5:
            losses += 1
        total += 1

    if total == 0:  # pragma: no cover -- guarded above
        return 0.0
    return float(losses) / float(total)
