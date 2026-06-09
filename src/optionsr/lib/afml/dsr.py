"""AFML Ch 8 — Deflated Sharpe Ratio (DSR).

Implements Bailey & López de Prado (2014)'s Deflated Sharpe Ratio.

The DSR adjusts an observed Sharpe ratio for:

1. Skewness and excess kurtosis of the underlying returns, and
2. The number of independent trials (``trial_count``) that produced the
   observed Sharpe — the more strategies one has tried, the higher the
   "lucky-winner" hurdle.

DEVIATION (ii) from OptionsRR manual §10: ``trial_count`` is supplied as a
function parameter rather than loaded from
``optionsr_logs/trial_manifest.json``. Math primitives in this package must
not perform disk I/O; the manifest-wiring contract belongs to Phase 8+
(promotion gate). Callers in Phase 8 will read the manifest and pass the
count in.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not currently expose a DSR helper. This implementation
follows AFML §14.2 and Bailey & López de Prado (2014) "The Deflated Sharpe
Ratio: Correcting for Selection Bias, Backtest Overfitting, and
Non-Normality" verbatim.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.stats import kurtosis as _kurtosis
from scipy.stats import norm, skew

__all__ = ["deflated_sharpe"]

_EULER_MASCHERONI = 0.5772156649015329


def deflated_sharpe(
    returns: pd.Series,
    trial_count: int,
    kurtosis_method: Literal["pearson", "kurtosis"] = "pearson",
    *,
    trial_sharpes: pd.Series | npt.NDArray[np.float64] | None = None,
) -> float:
    """Compute the Deflated Sharpe Ratio (AFML §14.2, BLdP 2014).

    Args:
        returns: Per-bar return series. Length ``T`` should be ``>= 30``;
            shorter inputs produce unstable moment estimates.
        trial_count: Number of independent strategy variants tried before
            picking the one whose Sharpe is being deflated. Must be ``>= 1``.
        kurtosis_method: ``"pearson"`` returns the raw 4th-moment kurtosis
            (Pearson convention, normal = 3); ``"kurtosis"`` returns the
            excess kurtosis (Fisher convention, normal = 0) and the formula
            adjusts accordingly. AFML uses Pearson.
        trial_sharpes: Optional array of the estimated Sharpe ratios of the
            ``trial_count`` strategy variants actually searched. When given
            (>= 2 finite values), the selection-bias hurdle is scaled by the
            empirical cross-trial Sharpe dispersion ``std(trial_sharpes)`` —
            the ``sigma_SR`` of Bailey & López de Prado (2014). When omitted,
            ``sigma_SR`` falls back to the observed Sharpe's estimation error
            ``sr_std`` (the standard AFML §14.2 simplification, under which the
            trials are assumed to differ only by estimation noise). Either way
            ``sigma_SR`` MUST scale the hurdle.

    Returns:
        The DSR — the probability (in ``[0, 1]``) that the true Sharpe is
        positive, after deflating the observed Sharpe for skewness,
        kurtosis, and selection bias. Returns ``NaN`` when the input has zero
        variance (degenerate — every observation identical): the question is
        ill-posed, and upstream gates route a non-finite DSR to
        UNDERPOWERED/FAIL via ``np.isfinite`` checks.

    Raises:
        ValueError: on too-short series, invalid ``trial_count``, or
            unrecognised ``kurtosis_method``. A zero-variance input is a data
            degeneracy, not a contract violation — it returns ``NaN`` (above).
    """
    if trial_count < 1:
        raise ValueError(f"trial_count must be >= 1, got {trial_count!r}")
    if kurtosis_method not in {"pearson", "kurtosis"}:
        raise ValueError(
            f"kurtosis_method must be 'pearson' or 'kurtosis', got {kurtosis_method!r}"
        )

    arr = returns.to_numpy(dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    T = arr.size
    if T < 30:
        raise ValueError(f"returns length must be >= 30, got {T!r}")

    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1))
    # Degenerate: every observation is identical, so the variance is zero. Detect
    # this with min == max rather than std == 0.0 — for an identical-but-not-exactly-
    # representable value (e.g. 0.05) the two-pass mean carries ~1 ULP of error, so
    # ``np.std`` returns a tiny non-zero (~1e-17) and an == 0.0 test would miss it.
    if std == 0.0 or arr.min() == arr.max():
        # The "is the true Sharpe positive" question is ill-posed (variance is zero,
        # so any positive mean is infinitely Sharpe and any zero/negative mean is
        # unscored). Return NaN so upstream gate logic routes to UNDERPOWERED / FAIL
        # via ``np.isfinite`` checks (see gates.delta1_oos_verdict and
        # gates.stage_b_verdict) rather than crashing the cycle — matching the
        # sr_var<=0 branch below, which also degrades gracefully rather than raising.
        return float("nan")

    observed_sr = mean / std
    gamma3 = float(skew(arr, bias=False))
    if kurtosis_method == "pearson":
        gamma4 = float(_kurtosis(arr, fisher=False, bias=False))
    else:
        # Fisher: excess kurtosis (normal = 0). The DSR variance formula uses
        # raw kurtosis (normal = 3); convert.
        gamma4 = float(_kurtosis(arr, fisher=True, bias=False)) + 3.0

    # Variance of the SR estimator (BLdP eq. 9):
    # Var[SR_hat] = (1 - γ3 * SR + ((γ4 - 1) / 4) * SR²) / (T - 1)
    sr_var = (1.0 - gamma3 * observed_sr + ((gamma4 - 1.0) / 4.0) * (observed_sr**2)) / float(T - 1)
    if sr_var <= 0.0:
        # Pathological: heavy-skew + heavy-kurt with extreme SR can drive
        # the analytical variance negative. Clip to a tiny positive number
        # so the DSR returns a degenerate ~1 or ~0 rather than NaN.
        sr_var = 1e-12
    sr_std = float(np.sqrt(sr_var))

    # sigma_SR — the standard deviation of estimated Sharpe ratios ACROSS the
    # N trials. Use the empirical trial dispersion when supplied; otherwise
    # fall back to the observed Sharpe's estimation error ``sr_std`` (AFML
    # §14.2 simplification: trials assumed to differ only by estimation noise).
    if trial_sharpes is not None:
        ts = np.asarray(trial_sharpes, dtype=np.float64)
        ts = ts[np.isfinite(ts)]
        sigma_sr = float(np.std(ts, ddof=1)) if ts.size >= 2 else sr_std
    else:
        sigma_sr = sr_std

    # Expected maximum Sharpe under the null over N trials (selection-bias
    # hurdle). BLdP eq. 17:
    #   E[max SR] = sigma_SR * ( (1 - γ) * Φ⁻¹(1 - 1/N) + γ * Φ⁻¹(1 - 1/(N·e)) )
    # CRITICAL: the bracket is dimensionless (it lives in units of sigma_SR);
    # it MUST be scaled by sigma_SR to reach Sharpe units before being
    # compared with the observed Sharpe. A prior version omitted sigma_SR
    # (i.e. used sigma_SR ≡ 1), which made the hurdle ~2.2 in per-bar-Sharpe
    # units and drove DSR → 0 for any N > 1 regardless of true skill.
    N = trial_count
    if N == 1:
        expected_max_sr = 0.0
    else:
        gamma = _EULER_MASCHERONI
        z1 = float(norm.ppf(1.0 - 1.0 / N))
        z2 = float(norm.ppf(1.0 - 1.0 / (N * np.e)))
        expected_max_sr = sigma_sr * ((1.0 - gamma) * z1 + gamma * z2)

    z = (observed_sr - expected_max_sr) / sr_std
    return float(norm.cdf(z))
