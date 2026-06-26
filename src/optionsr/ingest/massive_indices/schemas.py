"""Parquet schema for the Massive indices lake.

Index flat-files carry calculated/cash-settled levels rather than traded share
volume. ``volume`` and ``n_trades`` are therefore allowed to be zero for every
row (``zero_volume_ok=True`` semantics inherited from the LOCK-014 indices
schema), while OHLC levels remain required.
"""

from __future__ import annotations

import pyarrow as pa

INDICES_SCHEMA = pa.schema(
    [
        ("trade_date", pa.date32()),
        ("ticker", pa.string()),
        ("open", pa.float64()),
        ("high", pa.float64()),
        ("low", pa.float64()),
        ("close", pa.float64()),
        ("volume", pa.int64()),
        ("vwap", pa.float64()),
        ("n_trades", pa.int64()),
    ]
)

INDEX_VALUE_COLUMNS: tuple[str, ...] = (
    "open",
    "high",
    "low",
    "close",
    "volume",
    "vwap",
    "n_trades",
)


class IndexSchemaError(ValueError):
    """Raised when an index frame is structurally invalid before a write."""


_REQUIRED_INDEX_COLS: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "vwap",
    "n_trades",
)


def validate_indices_frame(df: object) -> None:
    """Assert an indices DataFrame carries the required columns.

    All-zero ``volume`` is valid for calculated-level indices such as ``^VIX``;
    this guard checks schema shape, not equity-style volume presence.
    """
    cols = set(getattr(df, "columns", []))
    missing = [c for c in _REQUIRED_INDEX_COLS if c not in cols]
    if missing:
        raise IndexSchemaError(
            f"indices frame missing required column(s) {missing}; present={sorted(cols)}"
        )
