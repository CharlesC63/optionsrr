"""Harvey & Liu (2015) multiple-testing Sharpe haircut.

Implements the Bonferroni "haircut Sharpe ratio" of Harvey & Liu (2015),
"Backtesting", Journal of Portfolio Management. Given an observed Sharpe and
the number of trials searched, the single-test p-value is inflated for
multiple testing, then mapped back to a deflated ("haircut") Sharpe.

This is a SECOND, independent multiple-testing lens alongside the Deflated
Sharpe Ratio (:mod:`.dsr`). Under OptionsRR's Phase-0 gate hardening
(LOCK-025) it is **report-only**: the haircut Sharpe is surfaced next to the
DSR for context, but it never drives an advancement pass/fail decision.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not expose a Harvey-Liu haircut helper. This implementation
follows Harvey & Liu (2015) using the Bonferroni adjustment (the most
conservative of their three; Holm and BHY are less conservative). The
one-sided convention matches the gate's one-sided Sharpe/DSR framing.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt
from scipy.stats import norm

__all__ = ["HaircutResult", "haircut_from_returns", "harvey_liu_haircut"]

# Clamp adjusted p-values away from the open-interval endpoints so the inverse
# normal CDF stays finite.
_P_EPS: float = 1e-12


@dataclass(frozen=True, slots=True)
class HaircutResult:
    """Outcome of a Harvey & Liu (2015) multiple-testing haircut.

    Attributes:
        observed_sharpe: The per-observation Sharpe supplied by the caller.
        haircut_sharpe: The per-observation Sharpe after the multiple-testing
            haircut (``>= 0``; clamped to 0 when the adjusted t-stat is
            non-positive, i.e. the edge does not survive the correction).
        haircut_ratio: ``(observed - haircut) / observed`` in ``[0, 1]`` — the
            fraction of the Sharpe removed by the correction. ``0.0`` when the
            observed Sharpe is non-positive (nothing to haircut).
        single_pvalue: One-sided single-test p-value of the observed Sharpe.
        adjusted_pvalue: Multiple-testing-adjusted p-value (Bonferroni).
        n_trials: Number of trials used for the adjustment.
        method: The adjustment method (currently ``"bonferroni"``).
    """

    observed_sharpe: float
    haircut_sharpe: float
    haircut_ratio: float
    single_pvalue: float
    adjusted_pvalue: float
    n_trials: int
    method: str


def harvey_liu_haircut(
    *,
    observed_sharpe: float,
    n_obs: int,
    n_trials: int,
    method: Literal["bonferroni"] = "bonferroni",
) -> HaircutResult:
    """Harvey & Liu (2015) Bonferroni haircut of a per-observation Sharpe.

    The observed Sharpe is converted to a t-statistic ``t = SR · sqrt(n_obs)``,
    its one-sided p-value is inflated for ``n_trials`` simultaneous tests
    (Bonferroni: ``p_adj = min(1, N · p)``), and the adjusted p-value is mapped
    back to a haircut Sharpe ``SR · (t_adj / t)`` where
    ``t_adj = Φ⁻¹(1 - p_adj)``.

    REPORT-ONLY (LOCK-025): callers surface the result alongside the DSR; it
    must not gate advancement.

    Args:
        observed_sharpe: Per-observation Sharpe (``mean / std`` of the return
            series), the same scale the DSR consumes. A non-positive value
            yields a no-op haircut (ratio 0).
        n_obs: Number of observations in the track record (``>= 2``).
        n_trials: Number of trials searched (``>= 1``). ``N == 1`` applies no
            multiple-testing penalty.
        method: Multiple-testing adjustment; only ``"bonferroni"`` is
            currently supported.

    Returns:
        A :class:`HaircutResult`.

    Raises:
        ValueError: if ``n_obs < 2``, ``n_trials < 1``, or ``method`` is
            unsupported.
    """
    if n_obs < 2:
        raise ValueError(f"n_obs must be >= 2, got {n_obs!r}")
    if n_trials < 1:
        raise ValueError(f"n_trials must be >= 1, got {n_trials!r}")
    if method != "bonferroni":
        raise ValueError(f"unsupported method {method!r} (only 'bonferroni')")

    t_stat = observed_sharpe * math.sqrt(n_obs)
    # One-sided single-test p-value (probability of a t-stat at least this high
    # under the no-skill null).
    single_p = float(norm.sf(t_stat))

    if observed_sharpe <= 0.0:
        # No positive edge to deflate; report a no-op haircut.
        return HaircutResult(
            observed_sharpe=float(observed_sharpe),
            haircut_sharpe=float(observed_sharpe),
            haircut_ratio=0.0,
            single_pvalue=single_p,
            adjusted_pvalue=min(1.0, n_trials * single_p),
            n_trials=n_trials,
            method=method,
        )

    adjusted_p = min(1.0, n_trials * single_p)
    p_clamped = min(max(adjusted_p, _P_EPS), 1.0 - _P_EPS)
    t_adj = float(norm.ppf(1.0 - p_clamped))

    if t_adj <= 0.0:
        # The edge does not survive the correction (adjusted p >= 0.5):
        # the haircut removes the entire Sharpe.
        haircut_sharpe = 0.0
        haircut_ratio = 1.0
    else:
        haircut_sharpe = observed_sharpe * (t_adj / t_stat)
        haircut_ratio = 1.0 - (t_adj / t_stat)

    return HaircutResult(
        observed_sharpe=float(observed_sharpe),
        haircut_sharpe=float(haircut_sharpe),
        haircut_ratio=float(haircut_ratio),
        single_pvalue=single_p,
        adjusted_pvalue=float(adjusted_p),
        n_trials=n_trials,
        method=method,
    )


def haircut_from_returns(
    returns: Sequence[float] | npt.NDArray[np.float64],
    *,
    n_trials: int,
    method: Literal["bonferroni"] = "bonferroni",
) -> HaircutResult | None:
    """Harvey & Liu (2015) haircut of the Sharpe implied by a raw return series.

    Convenience wrapper for callers that hold the per-observation return series
    rather than a pre-computed Sharpe. Derives the per-observation Sharpe
    (``mean / std``, ``ddof=1``) and ``n_obs`` from the finite entries of
    ``returns`` — the SAME per-observation scale the Deflated Sharpe consumes —
    then delegates to :func:`harvey_liu_haircut`.

    Returns ``None`` (nothing to report) when fewer than two finite observations
    exist or the series has zero dispersion (no Sharpe to haircut). REPORT-ONLY
    (LOCK-025): the result is surfaced next to the DSR; it never gates.

    Args:
        returns: Per-observation return series (net-PnL per event). Non-finite
            entries are dropped before the Sharpe is computed.
        n_trials: Number of trials searched (``>= 1``); the multiple-testing
            count passed straight through to :func:`harvey_liu_haircut`.
        method: Multiple-testing adjustment; only ``"bonferroni"`` is supported.
    """
    arr = np.asarray(returns, dtype=np.float64).ravel()
    arr = arr[np.isfinite(arr)]
    if arr.size < 2:
        return None
    std = float(np.std(arr, ddof=1))
    if std <= 0.0:
        return None
    per_obs_sharpe = float(np.mean(arr)) / std
    return harvey_liu_haircut(
        observed_sharpe=per_obs_sharpe,
        n_obs=int(arr.size),
        n_trials=n_trials,
        method=method,
    )
