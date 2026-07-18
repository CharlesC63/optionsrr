"""Lo (2002) serial-correlation-adjusted Sharpe ratio (REPORTED, not a gate).

Implements the ``eta(q)`` correction of Lo, A. W. (2002), "The Statistics of
Sharpe Ratios," *Financial Analysts Journal* 58(4), 36-52.

A per-period Sharpe ``SR = mu / sigma`` is conventionally annualized by
multiplying by ``sqrt(q)`` (``q`` periods per year). That ``sqrt(q)`` rule
assumes returns are IID. When returns are serially correlated the rule is
biased, and Lo (2002, eq. 9) shows the correctly-scaled ``q``-period Sharpe is

    SR(q) = eta(q) * SR,
    eta(q) = q / sqrt( q + 2 * sum_{k=1}^{q-1} (q - k) * rho_k )

where ``rho_k`` is the lag-``k`` autocorrelation of the return series. Under
IID (``rho_k = 0`` for all ``k``) the denominator is ``sqrt(q)`` and
``eta(q) = sqrt(q)``, recovering the naive rule. POSITIVE serial correlation
inflates the denominator, so ``eta(q) < sqrt(q)`` and the correctly-annualized
Sharpe is SMALLER than the IID estimate (a persistent edge looks less
impressive once its returns' persistence is accounted for). Negative serial
correlation does the reverse.

The reported ``correction_factor`` is ``eta(q) / sqrt(q)`` — the multiplicative
adjustment to the naive ``sqrt(q)`` scaling:

* independent returns              -> factor ~ 1.0
* positively autocorrelated returns -> factor < 1.0
* negatively autocorrelated returns -> factor > 1.0

REPORT-ONLY. Like the Harvey-Liu haircut (:mod:`.haircut`), this statistic is
surfaced next to the naive Sharpe and the bootstrap CI for context; it never
drives an advancement pass/fail decision. The four-metric ship rule (LOCK-027)
and its DSR / Sharpe constants live in :mod:`.gates` and are untouched by this
module.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not expose a Lo serial-correlation Sharpe helper. This
implementation follows Lo (2002) eq. 9 verbatim, using the conventional
(biased, ``1/n``-normalised) sample autocorrelation estimator — the same
estimator ``statsmodels.tsa.acf`` returns by default (``adjusted=False``) and
the one Lo's derivation assumes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import numpy.typing as npt

if TYPE_CHECKING:
    import pandas as pd

__all__ = ["DEFAULT_Q", "LoSharpeResult", "lo_serial_correlation_sharpe"]

#: Default annualization horizon (periods aggregated). ``q = 12`` is Lo's
#: canonical monthly-to-annual reference horizon — the worked example carried
#: throughout Lo (2002) — and is a conventional, interpretable reference for the
#: serial-correlation correction. The correction factor ``eta(q) / sqrt(q)`` is
#: horizon-dependent, so ``q`` is a reported convention, not a measured cadence;
#: callers with a known aggregation cadence should pass their own ``q``.
DEFAULT_Q: int = 12


@dataclass(frozen=True, slots=True)
class LoSharpeResult:
    """Outcome of a Lo (2002) serial-correlation Sharpe adjustment.

    Attributes:
        naive_sharpe: Per-period Sharpe ``mean / std`` (``ddof=1``) of the
            supplied series — the same per-event scale the bootstrap CI reports.
            ``NaN`` when the series has zero variance (degenerate).
        q: The annualization horizon used (periods aggregated).
        autocorrelations: ``(rho_1, ..., rho_{q-1})`` — the conventional
            (biased) sample autocorrelations that feed ``eta(q)``. Empty when
            the series is degenerate (zero variance).
        eta: Lo's ``eta(q)`` scaling factor. Equals ``sqrt(q)`` under IID;
            ``NaN`` on a degenerate series or when the estimated ``q``-period
            variance goes non-positive (Lo's known small-sample degeneracy under
            strong negative autocorrelation).
        correction_factor: ``eta(q) / sqrt(q)`` — the multiplicative adjustment
            to the naive ``sqrt(q)`` annualization. ``~1`` for independent
            returns, ``< 1`` for positive serial correlation, ``> 1`` for
            negative. ``NaN`` mirrors ``eta``.
        naive_annualized_sharpe: ``sqrt(q) * naive_sharpe`` — the IID-assumption
            annualized Sharpe.
        lo_annualized_sharpe: ``eta(q) * naive_sharpe`` — the serial-correlation
            -adjusted annualized Sharpe (``== correction_factor *
            naive_annualized_sharpe``).
    """

    naive_sharpe: float
    q: int
    autocorrelations: tuple[float, ...]
    eta: float
    correction_factor: float
    naive_annualized_sharpe: float
    lo_annualized_sharpe: float


def _sample_autocorrelations(dev: npt.NDArray[np.float64], max_lag: int) -> list[float] | None:
    """Biased (``1/n``-normalised) sample autocorrelations ``rho_1..rho_{max_lag}``.

    ``dev`` is the mean-centred series. The ``1/n`` normalisation cancels in the
    ratio ``rho_k = c_k / c_0``, so it is computed as raw sums of cross-products.
    Returns ``None`` when the series has zero variance (``c_0 == 0``), for which
    autocorrelation is undefined.
    """
    c0 = float(np.dot(dev, dev))
    if c0 == 0.0:
        return None
    rhos: list[float] = []
    for k in range(1, max_lag + 1):
        c_k = float(np.dot(dev[k:], dev[:-k]))
        rhos.append(c_k / c0)
    return rhos


def lo_serial_correlation_sharpe(
    returns: pd.Series | Sequence[float] | npt.NDArray[np.float64],
    *,
    q: int = DEFAULT_Q,
) -> LoSharpeResult:
    """Compute Lo (2002)'s ``eta(q)`` serial-correlation-adjusted Sharpe.

    REPORT-ONLY (see the module docstring): callers surface the result next to
    the naive Sharpe and the bootstrap CI; it MUST NOT gate advancement.

    Args:
        returns: Per-period return / PnL series (any array-like). Non-finite
            entries are dropped before estimation.
        q: Annualization horizon — the number of periods aggregated. Must be
            ``>= 2`` (at least the lag-1 autocorrelation is needed). Defaults to
            :data:`DEFAULT_Q`.

    Returns:
        A :class:`LoSharpeResult`. On a zero-variance series (degenerate) or a
        non-positive estimated ``q``-period variance (Lo's small-sample
        degeneracy), ``eta`` / ``correction_factor`` / the annualized Sharpes are
        ``NaN`` — surfaced honestly as ``n/a`` rather than a fabricated value.

    Raises:
        ValueError: if ``q < 2``, or the finite-series length is ``< q + 1``
            (too short to estimate every lag ``1..q-1`` at horizon ``q`` with at
            least two cross-products).
    """
    if q < 2:
        raise ValueError(f"q must be >= 2, got {q!r}")

    arr = np.asarray(returns, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    n = arr.size
    if n < q + 1:
        raise ValueError(
            f"returns length must be >= q+1 (= {q + 1}) to estimate the {q - 1} "
            f"autocorrelation lags at horizon q={q}, got {n}"
        )

    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1))
    naive_sharpe = mean / std if std > 0.0 else float("nan")

    dev = arr - mean
    rhos = _sample_autocorrelations(dev, q - 1)
    if rhos is None:
        # Zero variance: autocorrelation (and the Sharpe) are undefined. Report
        # NaN so upstream renderers show n/a rather than a fabricated factor.
        nan = float("nan")
        return LoSharpeResult(nan, q, (), nan, nan, nan, nan)

    # eta(q) = q / sqrt( q + 2 * sum_{k=1}^{q-1} (q - k) * rho_k )  (Lo 2002 eq. 9)
    weighted = sum((q - k) * rho for k, rho in enumerate(rhos, start=1))
    denom = q + 2.0 * weighted
    naive_annualized = math.sqrt(q) * naive_sharpe
    if denom <= 0.0:
        # Lo's estimator of the q-period variance can go non-positive under
        # strong negative autocorrelation in small samples: eta is then
        # undefined. Report NaN honestly (report-only diagnostic).
        nan = float("nan")
        return LoSharpeResult(naive_sharpe, q, tuple(rhos), nan, nan, naive_annualized, nan)

    eta = q / math.sqrt(denom)
    correction_factor = eta / math.sqrt(q)
    lo_annualized = eta * naive_sharpe
    return LoSharpeResult(
        naive_sharpe=naive_sharpe,
        q=q,
        autocorrelations=tuple(rhos),
        eta=eta,
        correction_factor=correction_factor,
        naive_annualized_sharpe=naive_annualized,
        lo_annualized_sharpe=lo_annualized,
    )
