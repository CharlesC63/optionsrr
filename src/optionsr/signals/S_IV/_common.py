"""Shared helpers for S-IV feature compute functions (f1..f5e).

Every ``f<N>.py::compute`` function:

  * Accepts an ORATS payload (dict from ``OratsClient.<endpoint>()``) plus,
    for time-series features, an optional history DataFrame.
  * Returns a Python ``float`` for point-in-time scalars (most features)
    OR a ``pandas.Series`` indexed by tradeDate for rolling features (f1,
    f2, f4).
  * Is **pure** — no I/O, no global state, no module-level mutation.

The split keeps each feature in its own file (one ``f<N>.py`` per the
``implementation_uri`` field of every card under
``feature_registry/cards/f<N>.yaml``), while sharing the small set of
validation + reshape helpers below.

§13 pitfall mapping for the compute layer:

  * #1 (never IV alone)   — APPLIES at the *strategy* layer.  These
    functions deliberately return raw state — combining with S-FLOW /
    S-GEX is a strategy-sleeve responsibility.
  * #7 (never mix horizons) — APPLIES.  Every function operates on a
    single horizon (1d, 30d, 90d, 1y).  Mixing across calls is the
    caller's bug.

Manual citations:
    * §12 (the 18 OptionsRR Signal Features)
    * Appendix E (ORATS field-name → feature mapping)
"""

from __future__ import annotations

from typing import Any

import pandas as pd

__all__ = [
    "extract_rows",
    "first_row",
    "field_or_raise",
    "zscore_last",
]


def extract_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the list of row dicts under the ORATS ``data`` key.

    ORATS responses are uniformly shaped ``{"data": [...], ...}`` per
    Appendix E.  We tolerate an empty list but raise if ``data`` is
    missing entirely — that signals an upstream client bug, not an
    empty result set.

    Raises:
        ValueError: if ``payload`` lacks a ``data`` key.
    """
    if "data" not in payload:
        raise ValueError(
            f"ORATS payload missing 'data' key; got keys={sorted(payload)}"
        )
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError(
            f"ORATS payload['data'] must be a list, got {type(rows).__name__}"
        )
    return rows


def first_row(payload: dict[str, Any]) -> dict[str, Any]:
    """Return the first row of ``payload['data']`` or raise ValueError."""
    rows = extract_rows(payload)
    if not rows:
        raise ValueError("ORATS payload['data'] is empty — no row to read")
    row = rows[0]
    if not isinstance(row, dict):
        raise ValueError(
            f"ORATS row must be a mapping, got {type(row).__name__}"
        )
    return row


def field_or_raise(row: dict[str, Any], field: str) -> float:
    """Return ``row[field]`` cast to float; raise if missing or None.

    ORATS occasionally returns ``None`` for fields that are undefined for
    a given ticker / day (e.g., ``impliedEarningsMove`` outside an earnings
    window).  Compute functions decide whether None is acceptable on a
    per-feature basis — this helper raises so feature-level handling is
    explicit (vs silently coercing to NaN).
    """
    if field not in row:
        raise KeyError(
            f"ORATS row missing required field {field!r}; "
            f"available={sorted(row)[:20]}{'...' if len(row) > 20 else ''}"
        )
    value = row[field]
    if value is None:
        raise ValueError(
            f"ORATS row field {field!r} is None — not safe to coerce"
        )
    return float(value)


def zscore_last(series: pd.Series, *, window: int) -> float:
    """Rolling-window z-score of the **last** value.

    Vectorised; no Python loop.  Returns NaN when the window is shorter
    than ``window`` or when the rolling std is zero.

    Args:
        series: A 1-D numeric pandas Series ordered chronologically.
        window: Lookback length (e.g., 60 for f1/f2 per Appendix E).

    Returns:
        The z-score at the last index: ``(x_T - mean) / std``.
    """
    if len(series) < window:
        return float("nan")
    tail = series.iloc[-window:]
    mean = float(tail.mean())
    std = float(tail.std(ddof=1))
    if std == 0.0 or pd.isna(std):
        return float("nan")
    return (float(series.iloc[-1]) - mean) / std
