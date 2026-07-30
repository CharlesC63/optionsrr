"""Newey-West (1987) Bartlett-kernel long-run variance — the ONE shared home.

Extracted (STAGED LOCK-027 amendment 003) from the body of
``gates.newey_west_tstat`` so that the DSR leg (``dsr.deflated_sharpe``) can
standardize by literally the SAME long-run-variance estimator the Sharpe leg
annualizes by, without a circular import (``gates`` imports ``dsr``, so the
shared primitive must live below both). The numerics are byte-identical to the
pre-extraction ``newey_west_tstat`` loop: population-normalized ``gamma0``
(divide by ``n``), Bartlett weights ``1 - ell/(bandwidth+1)``, bandwidth
clipped to ``n - 1``, and the finite-sample fallback to ``gamma0`` when the
weighted sum goes non-positive. ``gates.newey_west_tstat`` now calls this
helper; ``tests/afml/test_gates.py`` pins that the refactor moved nothing.

No constant lives here (LOCK-027 §7: gate constants have exactly one home,
``lib/afml/gates.py``; this module holds an estimator, not a threshold).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt

__all__ = ["bartlett_long_run_variance"]

_FloatArray = npt.NDArray[np.float64]


def bartlett_long_run_variance(x: Sequence[float] | _FloatArray, lag: int) -> float:
    """Bartlett-kernel long-run variance of the finite values of ``x`` about
    their mean, population-normalized (``1/n``).

    ``lag = 0`` reduces to the plain population variance ``gamma0``. The
    bandwidth is clipped to ``n - 1``. When the weighted sum goes non-positive
    (possible in finite samples), the estimate falls back to ``gamma0`` — the
    same degradation ``gates.newey_west_tstat`` has always applied. Returns
    ``nan`` for fewer than two finite points or a non-positive ``gamma0``
    (zero-variance input).
    """
    a = np.asarray(x, dtype=np.float64).ravel()
    a = a[np.isfinite(a)]
    n = int(a.size)
    if n < 2:
        return float("nan")
    mean = float(a.mean())
    d = a - mean
    gamma0 = float(d @ d) / n
    if gamma0 <= 0.0:
        return float("nan")
    lrv = gamma0
    bandwidth = int(min(max(0, int(lag)), n - 1))
    for ell in range(1, bandwidth + 1):
        cov = float(d[ell:] @ d[:-ell]) / n
        weight = 1.0 - ell / (bandwidth + 1.0)
        lrv += 2.0 * weight * cov
    if lrv <= 0.0:  # HAC long-run variance can go negative in finite samples
        lrv = gamma0
    return lrv
