"""LOCK-018 advancement-gate AFML hygiene hurdles for Strategy 005.

Four hurdles, evaluated independently against a per-event PnL series:

1. **Deflated Sharpe Ratio (DSR)** — Bailey & López de Prado (2014).
   Adjusts the sample Sharpe for skewness / kurtosis and for the number
   of campaign trials, then computes the p-value of rejecting the null
   of zero skill.

2. **Probability of Backtest Overfitting (PBO)** — single-strategy
   combinatorial-CV proxy. Splits the event series into M contiguous
   sub-periods, takes every (M/2)-train / (M/2)-test partition, computes
   train + test Sharpe per partition. PBO is the fraction of partitions
   where the strategy ranks above the median of its own train-Sharpe
   distribution yet ranks below the median of its own test-Sharpe
   distribution. With a single strategy and a tight CV, this collapses
   to "fraction of train-OK partitions whose test Sharpe is below the
   per-partition median test Sharpe" — a self-consistency proxy.

3. **Bootstrap Sharpe 95% CI** — 5000 resamples with replacement;
   reports point + lower + upper.

4. **Cross-validated information content** — purged & embargoed 5-fold
   on time-ordered events. Each fold's PnL Sharpe is reported alongside
   a consistency count (folds with Sharpe > 0) and the mean fold Sharpe.

Notes:
- All four operate on an already-priced per-event PnL series (no model
  is trained here). The LOCK-018 advancement gate has historically used
  a meta-labeller; this rerun is a hygiene check on the labels produced
  by the LOCK-024 locked variant, not a re-fit.
- `events_per_year` is required so we can annualise per-event Sharpes
  consistently with PR #94 / #95 / #96 outputs (avoiding the
  4.4 vs 4.5 year scalar drift documented in PR #95).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd
from scipy import stats

from optionsr.lib.afml.dsr import deflated_sharpe as _lib_deflated_sharpe

__all__ = [
    "DSRResult",
    "PBOResult",
    "BootstrapCIResult",
    "CVConsistencyResult",
    "deflated_sharpe_pvalue",
    "pbo_combinatorial",
    "bootstrap_sharpe_ci",
    "cv_purged_embargoed",
]


# Annualisation scalars matching PR #94 / #95 conventions.
DEFAULT_TRADING_DAYS_PER_YEAR: Final[int] = 252


@dataclass(frozen=True)
class DSRResult:
    sample_sharpe: float
    annualised_sharpe: float
    expected_max_sharpe: float
    dsr_zscore: float
    dsr_pvalue: float
    n_observations: int
    n_trials: int


@dataclass(frozen=True)
class PBOResult:
    pbo: float
    n_partitions: int
    n_sub_periods: int
    train_sharpes_mean: float
    test_sharpes_mean: float


@dataclass(frozen=True)
class BootstrapCIResult:
    point_sharpe: float
    lower: float
    upper: float
    n_iters: int
    ci_level: float


@dataclass(frozen=True)
class CVConsistencyResult:
    n_folds: int
    embargo_events: int
    per_fold_sharpe: tuple[float, ...]
    mean_fold_sharpe: float
    consistent_folds: int  # count of folds with Sharpe > 0


def _annualisation_factor(n_events: int, span_years: float) -> float:
    if n_events == 0 or span_years <= 0:
        return 1.0
    epy = max(1.0, n_events / span_years)
    return math.sqrt(epy)


def _safe_sharpe(pnl: np.ndarray) -> float:
    if pnl.size == 0:
        return 0.0
    std = float(pnl.std(ddof=1)) if pnl.size > 1 else 0.0
    if std <= 0:
        return 0.0
    return float(pnl.mean()) / std


def deflated_sharpe_pvalue(
    pnl: pd.Series | np.ndarray,
    *,
    span_years: float,
    n_trials: int,
) -> DSRResult:
    """Bailey & López de Prado (2014) deflated-Sharpe p-value.

    Args:
        pnl: per-event PnL series (dollars or any consistent unit).
        span_years: actual calendar span of the events (max_date − min_date,
            in years). Used only to annualise.
        n_trials: campaign trial count to deflate for. Conservative floor
            for Strategy 005 = 40 (PR #93's 27 + PR #94's 10 + 3 wing-delta
            considered earlier).

    Returns:
        :class:`DSRResult`. ``dsr_pvalue`` < 0.05 ⇒ PASS.
    """
    arr = np.asarray(pnl, dtype=np.float64)
    n = arr.size
    if n < 4:
        return DSRResult(
            sample_sharpe=0.0,
            annualised_sharpe=0.0,
            expected_max_sharpe=0.0,
            dsr_zscore=0.0,
            dsr_pvalue=1.0,
            n_observations=n,
            n_trials=n_trials,
        )
    sr = _safe_sharpe(arr)
    ann_sr = sr * _annualisation_factor(n, span_years)

    # SR-estimator std under the AFML / Bailey-LdP form: RAW (Pearson) kurtosis
    # with the (gamma4 - 1)/4 term (NOT excess/4 — the prior form here dropped
    # the +2 offset and was slightly anti-conservative).
    skew = float(stats.skew(arr, bias=False))
    kurt_raw = float(stats.kurtosis(arr, bias=False, fisher=False))
    sr_var = (1.0 - skew * sr + ((kurt_raw - 1.0) / 4.0) * sr * sr) / max(1, n - 1)
    sr_std = math.sqrt(max(sr_var, 1e-12))

    # DSR is computed by the CANONICAL implementation in lib/afml/dsr.py — the
    # single source of truth, with the sigma_SR-scaled selection hurdle. It
    # returns a probability Phi(z); this gate reports the one-sided
    # p-value = 1 - DSR (PASS when < 0.05). The lib requires T >= 30 for stable
    # moments; for shorter series we fall back to the identical hurdle locally
    # so the gate never raises. n_trials == 1 ⇒ no deflation (hurdle 0); the old
    # max(2, n_trials) floor over-deflated single-trial runs and is removed.
    n_eff_trials = max(1, n_trials)
    if n >= 30:
        dsr_prob = float(_lib_deflated_sharpe(pd.Series(arr), trial_count=n_eff_trials))
        zscore = float(stats.norm.ppf(min(max(dsr_prob, 1e-12), 1.0 - 1e-12)))
        expected_max_sr = sr - zscore * sr_std
    else:
        if n_eff_trials == 1:
            expected_max_sr = 0.0
        else:
            gamma = 0.5772156649015329  # Euler-Mascheroni
            z_upper = stats.norm.ppf(1.0 - 1.0 / n_eff_trials)
            z_e = stats.norm.ppf(1.0 - 1.0 / (n_eff_trials * math.e))
            expected_max_sr = sr_std * ((1.0 - gamma) * z_upper + gamma * z_e)
        zscore = (sr - expected_max_sr) / sr_std if sr_std > 0 else 0.0
        dsr_prob = float(stats.norm.cdf(zscore))

    pvalue = float(1.0 - dsr_prob)
    return DSRResult(
        sample_sharpe=float(sr),
        annualised_sharpe=float(ann_sr),
        expected_max_sharpe=float(expected_max_sr),
        dsr_zscore=float(zscore),
        dsr_pvalue=pvalue,
        n_observations=int(n),
        n_trials=int(n_trials),
    )


def pbo_combinatorial(
    pnl: pd.Series | np.ndarray,
    *,
    n_sub_periods: int = 10,
) -> PBOResult:
    """Single-strategy combinatorial PBO proxy.

    Splits the event series into ``n_sub_periods`` contiguous sub-periods.
    For every ``C(M, M//2)`` train/test partition, computes train and
    test Sharpe of the strategy on that partition. PBO is the fraction
    of partitions where the strategy ranks above the median of its
    train-Sharpe distribution AND below the median of its test-Sharpe
    distribution (i.e. "looks good in-sample, looks bad out-of-sample"
    relative to its own partition-by-partition spread).

    Interpretation: PBO < 0.5 ⇒ PASS. PBO ≈ 0.5 ⇒ no signal beyond
    random partition assignment.

    For a single strategy this is a self-consistency proxy rather than the
    multi-strategy López de Prado formulation; in particular it cannot
    answer "did this strategy beat its peers OOS" because there are no
    peers to compare against. It does answer "are this strategy's
    train and test Sharpes co-monotone across partitions" — a weaker
    but still useful overfitting signal.

    DEMOTED TO INFORMATIONAL (LOCK-025). Because the single-strategy PBO sits
    at ~0.5 by construction (no peers to rank against), it is REPORTED but no
    longer drives the advancement verdict — see
    ``scripts/strategy_005/run_lock_018_gate_rerun.py::_hurdle_set_verdict``.
    Selection-bias / overfitting control is carried by the sigma_SR-scaled DSR
    (``lib/afml/dsr``) and the minBTL guard (``lib/afml/minbtl``); the genuine
    multi-strategy PBO lives in ``lib/afml/pbo.compute_pbo`` for when a real
    cross-sectional cohort of strategies is available.
    """
    arr = np.asarray(pnl, dtype=np.float64)
    n = arr.size
    if n < 2 * n_sub_periods:
        # Not enough events to subdivide cleanly.
        return PBOResult(
            pbo=float("nan"),
            n_partitions=0,
            n_sub_periods=n_sub_periods,
            train_sharpes_mean=float("nan"),
            test_sharpes_mean=float("nan"),
        )
    bins = np.array_split(arr, n_sub_periods)
    half = n_sub_periods // 2

    # Enumerate train/test partitions: every way to choose half of the bins.
    from itertools import combinations

    train_combos = list(combinations(range(n_sub_periods), half))
    train_sharpes: list[float] = []
    test_sharpes: list[float] = []
    for train_idx in train_combos:
        train_set = set(train_idx)
        train_pnl = np.concatenate([bins[i] for i in train_idx])
        test_pnl = np.concatenate([bins[i] for i in range(n_sub_periods) if i not in train_set])
        train_sharpes.append(_safe_sharpe(train_pnl))
        test_sharpes.append(_safe_sharpe(test_pnl))

    train_arr = np.asarray(train_sharpes)
    test_arr = np.asarray(test_sharpes)
    train_median = float(np.median(train_arr))
    test_median = float(np.median(test_arr))

    looks_good_train = train_arr > train_median
    looks_bad_test = test_arr <= test_median
    overfit_partitions = int(np.sum(looks_good_train & looks_bad_test))
    pbo = overfit_partitions / len(train_combos)

    return PBOResult(
        pbo=float(pbo),
        n_partitions=int(len(train_combos)),
        n_sub_periods=int(n_sub_periods),
        train_sharpes_mean=float(train_arr.mean()),
        test_sharpes_mean=float(test_arr.mean()),
    )


def bootstrap_sharpe_ci(
    pnl: pd.Series | np.ndarray,
    *,
    span_years: float,
    n_iters: int = 5000,
    ci_level: float = 0.95,
    seed: int = 20260526,
) -> BootstrapCIResult:
    """Bootstrap 95% CI on annualised per-event Sharpe (5000 resamples)."""
    arr = np.asarray(pnl, dtype=np.float64)
    n = arr.size
    if n == 0:
        return BootstrapCIResult(
            point_sharpe=float("nan"),
            lower=float("nan"),
            upper=float("nan"),
            n_iters=n_iters,
            ci_level=ci_level,
        )
    ann_factor = _annualisation_factor(n, span_years)
    point = _safe_sharpe(arr) * ann_factor

    rng = np.random.default_rng(seed)
    sharpes = np.empty(n_iters, dtype=np.float64)
    for i in range(n_iters):
        sample = rng.choice(arr, size=n, replace=True)
        sharpes[i] = _safe_sharpe(sample) * ann_factor

    alpha = (1.0 - ci_level) / 2.0
    lo = float(np.quantile(sharpes, alpha))
    hi = float(np.quantile(sharpes, 1.0 - alpha))
    return BootstrapCIResult(
        point_sharpe=float(point),
        lower=lo,
        upper=hi,
        n_iters=int(n_iters),
        ci_level=float(ci_level),
    )


def cv_purged_embargoed(
    pnl: pd.Series | np.ndarray,
    *,
    span_years: float,
    n_folds: int = 5,
    embargo_events: int = 5,
) -> CVConsistencyResult:
    """Purged & embargoed k-fold CV consistency on time-ordered events.

    For each fold:
    - Hold out a contiguous block of events as the test slice.
    - Purge a ``embargo_events`` window before and after the fold from
      the implicit training set (we do not train here, but we report
      the test slice Sharpe net of the purged events for symmetry with
      the AFML CV convention).
    - Annualise per-fold Sharpe using the fold's own span.

    Returns the per-fold Sharpe tuple, mean fold Sharpe, and consistency
    count (folds with Sharpe > 0). PASS = consistent_folds ≥ ⌈4/5⌉ AND
    mean_fold_sharpe > 0.5.
    """
    arr = np.asarray(pnl, dtype=np.float64)
    n = arr.size
    if n < n_folds:
        return CVConsistencyResult(
            n_folds=n_folds,
            embargo_events=embargo_events,
            per_fold_sharpe=tuple(),
            mean_fold_sharpe=float("nan"),
            consistent_folds=0,
        )
    bins = np.array_split(np.arange(n), n_folds)
    per_fold: list[float] = []
    for k, idx in enumerate(bins):
        # Test = the fold's own events. Embargo is honored by trimming
        # the leading + trailing ``embargo_events`` from the test slice
        # (purges the fold boundary, AFML §7.4 style).
        start = int(idx[0])
        end = int(idx[-1])
        trim_lo = embargo_events if k > 0 else 0
        trim_hi = embargo_events if k < n_folds - 1 else 0
        s = start + trim_lo
        e = end - trim_hi + 1
        slice_arr = arr[s:e]
        if slice_arr.size < 2:
            per_fold.append(0.0)
            continue
        # Per-fold annualisation: assume each fold covers span_years / n_folds.
        per_fold_span = max(span_years / n_folds, 1e-6)
        ann_factor = _annualisation_factor(slice_arr.size, per_fold_span)
        per_fold.append(_safe_sharpe(slice_arr) * ann_factor)
    arr_per_fold = np.asarray(per_fold)
    return CVConsistencyResult(
        n_folds=int(n_folds),
        embargo_events=int(embargo_events),
        per_fold_sharpe=tuple(float(x) for x in per_fold),
        mean_fold_sharpe=float(arr_per_fold.mean()),
        consistent_folds=int((arr_per_fold > 0.0).sum()),
    )
