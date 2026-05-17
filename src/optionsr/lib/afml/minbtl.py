"""AFML Ch 8 — Minimum Backtest Length (minBTL).

Implements Bailey, Borwein, López de Prado & Zhu (2014) eq. 11 — the minimum
number of observations needed to reject the null hypothesis ``H0: SR* <= 0``
in favour of ``H1: SR* > target_sharpe`` given an observed Sharpe and the
sampling distribution's kurtosis, at the standard 5% one-sided level.

Math (AFML §8, BLdP 2014 eq. 11):

    minBTL ≈ 1 + (1 - γ) * (z_{1-α})^2 / (observed - target)^2 * (1 - γ3 * observed
            + (γ4 - 1)/4 * observed^2)

In the simplified form used in AFML's worked examples (and matched here),
skewness ``γ3 = 0`` is assumed and the formula reduces to

    minBTL ≈ 1 + ((z_{1-α})^2 * (1 + (kurtosis - 1)/4 * observed^2))
                   / (observed - target)^2

where ``kurtosis`` is Pearson kurtosis (normal = 3, default 3.0).

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not currently expose a minBTL helper. This implementation
follows AFML §8 and Bailey-López de Prado (2014) verbatim.
"""

from __future__ import annotations

import math

from scipy.stats import norm

__all__ = ["min_backtest_length"]

_ALPHA: float = 0.05  # one-sided significance level used throughout AFML §8.


def min_backtest_length(
    target_sharpe: float,
    observed_sharpe: float,
    kurtosis: float = 3.0,
) -> int:
    """Minimum number of observations to reject SR\\* <= target_sharpe.

    Args:
        target_sharpe: The Sharpe value under the null hypothesis. Typically
            ``0.0`` (null = no skill) but can be set to e.g. a benchmark
            Sharpe.
        observed_sharpe: The observed sample Sharpe ratio. Must be strictly
            greater than ``target_sharpe`` for the test to be informative; if
            it is not, the function raises ``ValueError`` (the required
            sample length is mathematically unbounded).
        kurtosis: Pearson kurtosis of the underlying return distribution
            (normal = 3.0). Defaults to 3.0 (Gaussian assumption).

    Returns:
        The minimum number of observations ``T`` (ceiling) such that the
        observed Sharpe is statistically distinguishable from ``target_sharpe``
        at the 5% one-sided level under the BLdP (2014) variance formula
        with zero skewness.

    Raises:
        ValueError: if ``observed_sharpe <= target_sharpe`` or
            ``kurtosis <= 0``.
    """
    if kurtosis <= 0.0:
        raise ValueError(f"kurtosis must be > 0, got {kurtosis!r}")
    if observed_sharpe <= target_sharpe:
        raise ValueError(
            "observed_sharpe must be strictly greater than target_sharpe; "
            f"got observed={observed_sharpe!r}, target={target_sharpe!r}. "
            "When the observed SR does not exceed the null, no finite "
            "sample length suffices to reject the null."
        )

    z = float(norm.ppf(1.0 - _ALPHA))
    gap = observed_sharpe - target_sharpe
    sr_var_factor = 1.0 + ((kurtosis - 1.0) / 4.0) * (observed_sharpe**2)
    min_t = 1.0 + (z**2) * sr_var_factor / (gap**2)
    return int(math.ceil(min_t))
