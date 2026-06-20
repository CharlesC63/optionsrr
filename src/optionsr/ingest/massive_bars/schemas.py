"""Parquet schemas for the Massive bars lake (bars + corporate actions).

The bar schema's defining choice is **``volume`` is ``float64``, never ``int``**:
the recon (2026-06-17) found the recent-era flat-files report fractional share
volume (e.g. ``3021599.511468``); casting to int silently truncates it.
``date`` is derived from the flat-file's ``YYYY-MM-DD`` key (the DQ guard), with
the raw ``window_start`` epoch kept only as a provenance column.
"""

from __future__ import annotations

import pyarrow as pa

#: One materialised daily bar row (RAW, exactly as delivered).
BARS_SCHEMA = pa.schema(
    [
        ("ticker", pa.string()),
        ("date", pa.date32()),
        ("open", pa.float64()),
        ("high", pa.float64()),
        ("low", pa.float64()),
        ("close", pa.float64()),
        ("volume", pa.float64()),  # FRACTIONAL in the recent era — float, never int
        ("transactions", pa.int64()),
        ("window_start_ns", pa.int64()),  # provenance only; date comes from the key
    ]
)

#: Columns a reader exposes from a bar partition (``date``/``ticker`` are index).
BAR_VALUE_COLUMNS: tuple[str, ...] = (
    "open",
    "high",
    "low",
    "close",
    "volume",
    "transactions",
    "window_start_ns",
)

#: Splits reference table (one row per share split, all tickers).
SPLITS_SCHEMA = pa.schema(
    [
        ("ticker", pa.string()),
        ("ex_date", pa.date32()),
        ("split_from", pa.float64()),
        ("split_to", pa.float64()),
        ("ratio", pa.float64()),  # split_to / split_from (2:1 forward -> 2.0)
        ("id", pa.string()),
    ]
)

#: Dividends reference table (one row per cash dividend, all tickers).
DIVIDENDS_SCHEMA = pa.schema(
    [
        ("ticker", pa.string()),
        ("ex_date", pa.date32()),
        ("cash_amount", pa.float64()),
        ("currency", pa.string()),
        ("dividend_type", pa.string()),
        ("frequency", pa.int64()),
        ("pay_date", pa.date32()),
        ("record_date", pa.date32()),
        ("id", pa.string()),
    ]
)

CORPACTION_SCHEMAS = {"splits": SPLITS_SCHEMA, "dividends": DIVIDENDS_SCHEMA}


class BarSchemaError(ValueError):
    """Raised when a bar frame is missing required columns before a write."""


_REQUIRED_BAR_COLS: tuple[str, ...] = (
    "ticker",
    "date",
    "open",
    "high",
    "low",
    "close",
    "volume",
)


def validate_bars_frame(df: object) -> None:
    """Assert a bars DataFrame carries the required columns (hard error if not).

    Cheap structural guard before a Parquet write — a missing OHLCV column means
    a parse/transpose bug, and a silently-dropped column would corrupt every
    downstream feature.
    """
    cols = set(getattr(df, "columns", []))
    missing = [c for c in _REQUIRED_BAR_COLS if c not in cols]
    if missing:
        raise BarSchemaError(
            f"bars frame missing required column(s) {missing}; present={sorted(cols)}"
        )
