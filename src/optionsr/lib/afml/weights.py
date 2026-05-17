"""AFML Ch 4 — sample weighting.

Two public entry points:

* :func:`uniqueness_x_return` — AFML §4.4 sample weights. Each event's
  weight equals its average uniqueness (inverse of co-occurring concurrent
  events) multiplied by the absolute log-return realised over the event's
  span. This is the "attribution" form, not the equal-weighted form.
* :func:`time_decay` — AFML §4.10. Linearly decays a sample-weight series so
  that the oldest weight is scaled by ``c`` (default 0.5) and the newest is
  scaled by 1.0. ``c == 1.0`` is a no-op; ``c == 0.0`` zeroes the oldest
  weight; ``c < 0`` discards the oldest fraction entirely.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy`` does not currently expose these exact helpers under the public
API; they live in scratch notebooks in the upstream repo. We implement them
in pure NumPy / pandas with deterministic indexing.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pandas as pd

__all__ = ["time_decay", "uniqueness_x_return"]


def _coerce_labels(
    labels: pd.DataFrame,
) -> tuple[pd.DataFrame, npt.NDArray[np.int64]]:
    """Validate ``labels`` schema and return positional ``t_exit`` array.

    ``t_exit`` is interpreted as an offset (in bars) from the event row to
    the bar at which the event terminated. ``-1`` means "never terminated"
    in which case the event is treated as spanning a single bar (its own).
    """
    for col in ("ret", "t_exit"):
        if col not in labels.columns:
            raise ValueError(f"labels DataFrame must contain '{col}' column")
    t_exit = labels["t_exit"].to_numpy(dtype=np.int64)
    if t_exit.size and t_exit.min() < -1:
        raise ValueError("labels['t_exit'] must be >= -1 (use -1 for 'no touch')")
    return labels, t_exit


def uniqueness_x_return(labels: pd.DataFrame) -> pd.Series:
    """Average-uniqueness × return sample weights (AFML §4.4).

    Args:
        labels: DataFrame as produced by
            :func:`optionsr.lib.afml.labels.triple_barrier_labels`. Must
            contain ``ret`` and ``t_exit`` columns. The index defines event
            order; one row per event.

    Returns:
        Series indexed identically to ``labels`` with the per-event sample
        weight ``avg_uniqueness_i * |ret_i|``. The series is **not**
        normalised: downstream learners typically rescale.

    Raises:
        ValueError: on missing columns or invalid ``t_exit`` entries.
    """
    labels, t_exit_arr = _coerce_labels(labels)
    n = len(labels)
    if n == 0:
        return pd.Series([], dtype=np.float64, index=labels.index, name="weight")

    # Concurrency count c_t: number of events spanning each bar position t.
    # An event i with t_exit_i spans positions [i, i + max(t_exit_i, 0)].
    spans = np.where(t_exit_arr < 0, 0, t_exit_arr)
    max_position = int(np.max(np.arange(n) + spans))
    concurrency = np.zeros(max_position + 1, dtype=np.float64)
    for i in range(n):
        end = i + int(spans[i])
        concurrency[i : end + 1] += 1.0

    # Average uniqueness u_i = mean(1 / c_t for t in span_i).
    avg_uniqueness = np.zeros(n, dtype=np.float64)
    for i in range(n):
        end = i + int(spans[i])
        bar_c = concurrency[i : end + 1]
        # Defensive: concurrency was incremented for every event, so it's
        # always >= 1 within an event's own span.
        avg_uniqueness[i] = float(np.mean(1.0 / bar_c))

    rets = np.abs(labels["ret"].to_numpy(dtype=np.float64))
    return pd.Series(avg_uniqueness * rets, index=labels.index, name="weight")


def time_decay(weights: pd.Series, c: float = 0.5) -> pd.Series:
    """Linear time decay (AFML §4.10).

    Multiplies ``weights`` by a piecewise-linear factor such that:

    * The newest entry's factor is ``1.0``.
    * The oldest entry's factor is ``c`` if ``c >= 0``, else ``0`` (with the
      first fraction ``|c|`` of the series having factor ``0``).

    The series is sorted by index ascending before decay is applied; the
    output is returned with the original index order.

    Args:
        weights: Per-event raw weight series.
        c: Decay parameter as described above. ``c = 1.0`` is a no-op.

    Returns:
        New ``pd.Series`` with the same index as ``weights``.

    Raises:
        ValueError: if ``c > 1``.
    """
    if c > 1.0:
        raise ValueError(f"c must be <= 1, got {c!r}")
    n = len(weights)
    if n == 0:
        return weights.copy()
    if n == 1:
        return weights * 1.0

    # Cumulative-time domain: x in [0, 1] from oldest to newest.
    sorted_w = weights.sort_index()
    x = np.linspace(0.0, 1.0, n)

    if c >= 0.0:
        # Linear from c (at x=0) to 1 (at x=1).
        decay = c + (1.0 - c) * x
    else:
        # First |c| fraction zeroed; linear from 0 to 1 over the rest.
        cutoff = -c  # fraction of the series with zero weight
        slope = 1.0 / max(1e-12, 1.0 - cutoff)
        decay = np.maximum(0.0, slope * (x - cutoff))

    out = pd.Series(sorted_w.to_numpy() * decay, index=sorted_w.index, name=weights.name)
    return out.reindex(weights.index)
