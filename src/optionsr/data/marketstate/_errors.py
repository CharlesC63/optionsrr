"""Historical MarketState error taxonomy (PR-Q.4).

Four-class hierarchy so callers can handle categories independently
without matching on message strings.

    HistoricalDataError          (base — catch-all for this module)
    ├── HistoricalDataMissing    parquet absent despite manifest expecting it
    ├── HistoricalDataPreIPO     ticker did not trade yet; caller may skip
    └── HistoricalDataStub       source marked stub (e.g. divs 401); caller decides
"""

from __future__ import annotations

__all__ = [
    "HistoricalDataError",
    "HistoricalDataMissing",
    "HistoricalDataPreIPO",
    "HistoricalDataStub",
]


class HistoricalDataError(Exception):
    """Base class for all historical MarketState data errors."""


class HistoricalDataMissing(HistoricalDataError):
    """Raised when a parquet is absent for a (ticker, source, month) tuple
    that the manifest expected to exist.

    This is a real data gap — the backfill should have written the file.
    Callers should treat this as an error, not a normal skip.
    """


class HistoricalDataPreIPO(HistoricalDataError):
    """Raised when the requested trade_date precedes the ticker's IPO date.

    The absence of data is expected; callers may skip the date range
    without treating it as an error.
    """


class HistoricalDataStub(HistoricalDataError):
    """Raised when a source is marked as stub for this ticker/month.

    Stub sources (e.g. ``divs`` on the current ORATS token plan) have no
    parquet on S3.  Callers decide whether to skip or default.
    """
