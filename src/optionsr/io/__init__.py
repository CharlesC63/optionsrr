"""I/O helpers shared across signal sleeves.

The per-ticker Parquet writer is the first occupant: signal sleeves
call ``write_per_ticker`` to persist scalar feature observations into a
partitioned Parquet store that the Phase-8 stitching layer reads back.

LOCK-007: this module lives under ``optionsr.io`` (a Devs-Platform
allow-list path).  Signal sleeves at ``optionsr.signals.*`` may import
it; ``io`` imports nothing from ``signals`` or above.
"""

from __future__ import annotations

from optionsr.io.per_ticker_writer import write_per_ticker

__all__ = ["write_per_ticker"]
