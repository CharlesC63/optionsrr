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

__all__ = ["false_strategy_min_backtest_length", "min_backtest_length"]

_ALPHA: float = 0.05  # one-sided significance level used throughout AFML §8.
_EULER_MASCHERONI: float = 0.5772156649015329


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


def false_strategy_min_backtest_length(
    *,
    n_trials: int,
    target_annual_sharpe: float,
    periods_per_year: float = 252.0,
) -> float:
    """Minimum backtest length (in PERIODS) under the False-Strategy Theorem.

    Bailey, Borwein, López de Prado & Zhu (2014), "Pseudo-Mathematics and
    Financial Charlatanism" (AFML Ch 12). Unlike :func:`min_backtest_length`
    (a single-strategy power calculation), this is the *selection-bias* minimum
    backtest length: it is a function of the number of trials ``N`` searched.

    The expected MAXIMUM annualised Sharpe over ``N`` independent strategies,
    each with TRUE Sharpe 0, observed over ``y`` years is approximately::

        E[max SR_N] ≈ sqrt(1 / y) * ( (1-γ)·Φ⁻¹(1 - 1/N) + γ·Φ⁻¹(1 - 1/(N·e)) )

    Requiring this selection hurdle to stay below the Sharpe one wishes to
    claim, ``SR*`` (``target_annual_sharpe``), and solving for the minimum
    ``y``::

        minBTL_years = ( (1-γ)·Φ⁻¹(1 - 1/N) + γ·Φ⁻¹(1 - 1/(N·e)) )² / SR*²

    so that an observed annualised Sharpe of ``SR*`` selected from ``N`` trials
    is not attributable to selection luck alone. The result is returned in
    PERIODS (``minBTL_years × periods_per_year``) so it can be compared
    directly against a track record measured in trading days
    (``periods_per_year = 252``, the default).

    Args:
        n_trials: Number of independent strategy variants searched (``N >= 1``).
            ``N == 1`` means no selection bias and returns ``0.0``.
        target_annual_sharpe: The annualised Sharpe the strategy claims / the
            gate requires (``SR*``). Must be ``> 0``.
        periods_per_year: Observations per year used to convert the result from
            years to periods (default 252 trading days).

    Returns:
        The minimum backtest length in PERIODS (a float; the caller decides
        whether to ceil). ``0.0`` when ``n_trials == 1``.

    Raises:
        ValueError: if ``n_trials < 1``, ``target_annual_sharpe <= 0``, or
            ``periods_per_year <= 0``.
    """
    if n_trials < 1:
        raise ValueError(f"n_trials must be >= 1, got {n_trials!r}")
    if target_annual_sharpe <= 0.0:
        raise ValueError(
            f"target_annual_sharpe must be > 0, got {target_annual_sharpe!r} "
            "(a non-positive target Sharpe has no finite minimum backtest length)"
        )
    if periods_per_year <= 0.0:
        raise ValueError(f"periods_per_year must be > 0, got {periods_per_year!r}")

    if n_trials == 1:
        # No selection bias over a single trial → no selection-driven floor.
        return 0.0

    gamma = _EULER_MASCHERONI
    z1 = float(norm.ppf(1.0 - 1.0 / n_trials))
    z2 = float(norm.ppf(1.0 - 1.0 / (n_trials * math.e)))
    expected_max_sr = (1.0 - gamma) * z1 + gamma * z2  # per unit of σ_SR (dimensionless)

    min_btl_years = (expected_max_sr / target_annual_sharpe) ** 2
    return float(min_btl_years * periods_per_year)
