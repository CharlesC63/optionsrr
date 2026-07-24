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

from collections.abc import Sequence
from typing import Literal

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.stats import kurtosis as _kurtosis
from scipy.stats import norm, skew

__all__ = [
    "SIGMA_SR_BASIS_NOTE",
    "TRIAL_SHARPE_PERIODS_PER_YEAR",
    "TRIAL_SHARPE_SCALE_RATIO_MAX",
    "TRIAL_SHARPE_UNITS",
    "assert_trial_sharpe_units",
    "deflated_sharpe",
]

_EULER_MASCHERONI = 0.5772156649015329

#: R9(a) UNITS CONTRACT (LOCK-035 amendment 002 D1; source finding:
#: optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md M1 / R9(a)).
#: ``deflated_sharpe`` works ENTIRELY in PER-EVENT Sharpe units:
#: ``observed_sr = mean(returns) / std(returns, ddof=1)``, with NO sqrt(252) and
#: NO sqrt(events/yr) anywhere in this module (four-probe negative recorded in
#: the amendment). ``sigma_SR`` scales the BLdP eq.-17 hurdle in those same units
#: (see ``expected_max_sr`` below) and the ``sr_std`` fallback is likewise
#: per-event, so any ``trial_sharpes`` array MUST be per-event too.
#: ``gates.net_sharpe`` (sqrt(events/yr), LOCK-027 §3, produced by
#: ``lib.afml.gates._annualized_sharpe``) and ``gates.sharpe_legacy252``
#: (sqrt(252)) are BOTH the wrong unit here: passing either multiplies every
#: trial Sharpe by the same sqrt(periods/yr), inflating sigma_SR by ~8.5-15.9x
#: and driving the DSR to ~0 for every candidate — the false-NEGATIVE mirror of
#: the sigma_SR bug LOCK-025 repaired.
TRIAL_SHARPE_UNITS = "per_event"

#: The only ``periods_per_year`` a per-event Sharpe may carry. A caller that
#: annualized by anything at all (252, events/yr, 12, ...) has left the contract.
TRIAL_SHARPE_PERIODS_PER_YEAR = 1.0

#: R9(a) SCALE TRIPWIRE (LOCK-035 amendment 002 D1; operator-set value).
#: Defence-in-depth behind the mandatory unit tags, for a caller that tags
#: "per_event" but converted wrongly. It is a RATIO, deliberately NOT an
#: absolute magnitude ceiling: an absolute ceiling cannot separate the two units
#: at this repo's per-event scale (a ~0.1 per-event Sharpe annualized by
#: sqrt(90) is only 0.95). A units error multiplies EVERY trial by the same
#: sqrt(periods/yr) while leaving the candidate's own ``observed_sr`` untouched,
#: so the tell is median(|trial_sharpes|) blowing up RELATIVE to the candidate's
#: own per-event scale. The reference is max(|observed_sr|, sr_std) — the point
#: estimate, floored by its own estimation error so a candidate whose mean is
#: ~0 cannot divide by ~0. NOT a ship-rule constant: the four LOCK-027 constants
#: remain the sole residents of ``lib/afml/gates.py``. This guards an INPUT,
#: never a verdict threshold.
TRIAL_SHARPE_SCALE_RATIO_MAX = 3.0

#: R9(a) INTERIM DISCLOSURE (LOCK-035 amendment 002 D2). Until the empirical
#: cross-trial path is ACTIVATED (D4 — a further amendment, gated on the DF-6
#: sigma_trial precondition and on ``config/sigma_sr_empirical.yaml``), every
#: DSR this repo publishes uses sigma_SR = sr_std: the candidate's OWN
#: estimation noise, not the dispersion across the N trials actually searched.
#: A heterogeneous (LLM-mined / multi-family) search has cross-trial dispersion
#: strictly larger than estimation noise, so the selection-bias hurdle is a
#: LOWER bound and the published DSR is an UPPER bound (anti-conservative).
#: Every report, Board packet and log that emits a DSR MUST render this string
#: alongside it.
SIGMA_SR_BASIS_NOTE = (
    "DSR basis: estimation-noise sigma_SR (lower-bound hurdle). sigma_SR falls "
    "back to the observed Sharpe's own estimation error because the empirical "
    "cross-trial dispersion, though plumbed through the gate, is unpopulated "
    "(R9(a), LOCK-035 amendment 002; `gates.py` forwards `trial_sharpes` into "
    "`deflated_sharpe`, but the `CampaignResult` arrays default to None so the "
    "`trial_sharpes is not None` branch is never taken). "
    "The selection-bias hurdle is therefore a LOWER bound and this DSR is an "
    "UPPER bound on the true deflated value."
)


def assert_trial_sharpe_units(
    trial_sharpes: pd.Series | npt.NDArray[np.float64] | Sequence[float],
    *,
    units: str,
    periods_per_year: float,
    observed_sr: float,
    sr_std: float,
) -> npt.NDArray[np.float64]:
    """BLOCKING units reconciliation for ``deflated_sharpe(trial_sharpes=...)``.

    R9(a) / LOCK-035 amendment 002 D1. Returns the finite per-event array on
    success; raises ``ValueError`` on ANY unit ambiguity, size degeneracy, or
    scale mismatch. There is deliberately no default for ``units`` /
    ``periods_per_year``: a caller that cannot name its unit is a caller that
    has not reconciled it.

    Args:
        trial_sharpes: candidate array of PER-EVENT trial Sharpe ratios.
        units: MUST equal :data:`TRIAL_SHARPE_UNITS`.
        periods_per_year: MUST equal :data:`TRIAL_SHARPE_PERIODS_PER_YEAR`.
        observed_sr: the candidate's own per-event Sharpe (``mean/std``) — the
            scale reference for the ratio tripwire.
        sr_std: the candidate's own SR estimation error, used ONLY as a floor on
            that reference so a near-zero ``observed_sr`` cannot make the ratio
            explode and false-trip.

    Returns:
        The finite subset of ``trial_sharpes`` as a float64 array.

    Raises:
        ValueError: on an absent/wrong unit tag, an annualized
            ``periods_per_year``, fewer than 2 finite values, a degenerate
            reference scale, or a median magnitude more than
            :data:`TRIAL_SHARPE_SCALE_RATIO_MAX` times the reference.
    """
    if units != TRIAL_SHARPE_UNITS:
        raise ValueError(
            f"trial_sharpes must be tagged units={TRIAL_SHARPE_UNITS!r} (mean/std "
            f"with ddof=1, NO annualization); got units={units!r}. Divide a "
            "sqrt(events/yr)-annualized Sharpe by sqrt(events_per_year) before "
            "passing it (LOCK-027 section 3)."
        )
    if float(periods_per_year) != TRIAL_SHARPE_PERIODS_PER_YEAR:
        raise ValueError(
            "trial_sharpes periods_per_year must be "
            f"{TRIAL_SHARPE_PERIODS_PER_YEAR} (un-annualized); got "
            f"{periods_per_year!r}. gates.net_sharpe carries sqrt(events/yr) and "
            "gates.sharpe_legacy252 carries sqrt(252) -- neither may be passed here."
        )
    raw: npt.NDArray[np.float64] = np.asarray(trial_sharpes, dtype=np.float64).ravel()
    ts: npt.NDArray[np.float64] = raw[np.isfinite(raw)]
    if ts.size < 2:
        raise ValueError(
            "trial_sharpes needs >= 2 finite values to estimate sigma_SR; got "
            f"{ts.size}. Refusing to silently fall back to estimation noise on an "
            "explicit empirical-dispersion request."
        )
    reference = max(abs(float(observed_sr)), abs(float(sr_std)))
    if not np.isfinite(reference) or reference <= 0.0:
        raise ValueError(
            "cannot reconcile trial_sharpes units: the candidate's own per-event "
            f"scale is degenerate (observed_sr={observed_sr!r}, sr_std={sr_std!r})."
        )
    median_abs = float(np.median(np.abs(ts)))
    ratio = median_abs / reference
    if ratio > TRIAL_SHARPE_SCALE_RATIO_MAX:
        raise ValueError(
            f"median |trial_sharpe| = {median_abs:.6f} is {ratio:.2f}x the "
            f"candidate's own per-event scale {reference:.6f}, above the ratio "
            f"ceiling {TRIAL_SHARPE_SCALE_RATIO_MAX} -- these look ANNUALIZED, "
            "not per-event. A units error multiplies every trial by the same "
            "sqrt(periods/yr) and drives the DSR to ~0 universally. Refusing to "
            "compute a corrupted sigma_SR. The per-event source is the campaign "
            "artifact's per_trial.<leg>.sharpe_per_event "
            "(src/optionsr/agents/research/campaign_runner.py:121-141), NEVER the "
            "activity ledger's net_sharpe / oos_net_sharpe."
        )
    return ts


def deflated_sharpe(
    returns: pd.Series,
    trial_count: int,
    kurtosis_method: Literal["pearson", "kurtosis"] = "pearson",
    *,
    trial_sharpes: pd.Series | npt.NDArray[np.float64] | Sequence[float] | None = None,
    trial_sharpes_units: str | None = None,
    trial_sharpes_periods_per_year: float | None = None,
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
            ``trial_count`` strategy variants actually searched, in PER-EVENT
            units (``mean/std`` with ``ddof=1``, NO annualization — the same
            statistic this function computes as ``observed_sr``). When given
            (>= 2 finite values), the selection-bias hurdle is scaled by the
            empirical cross-trial Sharpe dispersion ``std(trial_sharpes)`` —
            the ``sigma_SR`` of Bailey & López de Prado (2014). When omitted,
            ``sigma_SR`` falls back to the observed Sharpe's estimation error
            ``sr_std`` (the standard AFML §14.2 simplification, under which the
            trials are assumed to differ only by estimation noise). Either way
            ``sigma_SR`` MUST scale the hurdle. R9(a) / LOCK-035 amendment 002:
            supplying this array now REQUIRES both tags below; the reconciliation
            is BLOCKING (:func:`assert_trial_sharpe_units`) and there is no
            silent degradation to ``sr_std``.
        trial_sharpes_units: Mandatory whenever ``trial_sharpes`` is supplied.
            MUST be :data:`TRIAL_SHARPE_UNITS`.
        trial_sharpes_periods_per_year: Mandatory whenever ``trial_sharpes`` is
            supplied. MUST be :data:`TRIAL_SHARPE_PERIODS_PER_YEAR` (1.0).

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
        # R9(a) BLOCKING units reconciliation (LOCK-035 amendment 002 D1). No
        # silent fallback any more: an explicit ``trial_sharpes`` request that
        # cannot be unit-verified RAISES. Passing sqrt(events/yr)- or
        # sqrt(252)-annualized values inflates the eq.-17 hurdle by
        # ~sqrt(periods/yr) and drives the DSR to 0 for every candidate.
        ts = assert_trial_sharpe_units(
            trial_sharpes,
            units="<untagged>" if trial_sharpes_units is None else trial_sharpes_units,
            periods_per_year=(
                float("nan")
                if trial_sharpes_periods_per_year is None
                else trial_sharpes_periods_per_year
            ),
            observed_sr=observed_sr,
            sr_std=sr_std,
        )
        sigma_sr = float(np.std(ts, ddof=1))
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
