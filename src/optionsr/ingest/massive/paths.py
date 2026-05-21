"""S3 + filesystem path helpers for the Massive v2 backfill (LOCK-014).

Partition layout (LOCK-014 carve-out under LOCK-012)::

    s3://optionsrr-data-569016464204/historical/massive/
        indices/{^TICKER}/yyyy=YYYY/mm=MM/{^TICKER}_indices_{YYYY-MM}.parquet
        equities/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_equities_{YYYY-MM}.parquet

The ``^`` prefix is preserved literally for index tickers — S3 accepts
the character in keys and downstream readers match on the original
universe symbol. Vendor-side ticker re-mapping (e.g. Polygon's
``I:VIX`` namespace) is handled in ``pullers.py`` only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

CANONICAL_BUCKET = "optionsrr-data-569016464204"
CANONICAL_OUT = f"s3://{CANONICAL_BUCKET}/historical/massive/"
VENDOR_PREFIX = "historical/massive"


@dataclass(frozen=True)
class MassivePartition:
    """One (asset_class, ticker, year, month) partition."""

    asset_class: str  # "indices" | "equities"
    ticker: str
    year: int
    month: int

    def parquet_filename(self) -> str:
        return (
            f"{self.ticker}_{self.asset_class}_"
            f"{self.year:04d}-{self.month:02d}.parquet"
        )

    def manifest_filename(self) -> str:
        return (
            f"{self.ticker}_{self.asset_class}_"
            f"{self.year:04d}-{self.month:02d}.manifest.json"
        )

    def relative_dir(self) -> str:
        """Path under ``{prefix_base}/`` — no leading slash, no scheme."""
        return (
            f"{self.asset_class}/{self.ticker}/"
            f"yyyy={self.year:04d}/mm={self.month:02d}"
        )

    def s3_key(self, prefix_base: str, *, manifest: bool = False) -> str:
        """Full S3 key under ``{prefix_base}/<relative_dir>/<filename>``."""
        filename = (
            self.manifest_filename() if manifest else self.parquet_filename()
        )
        return f"{prefix_base.rstrip('/')}/{self.relative_dir()}/{filename}"

    def local_path(self, base: Path, *, manifest: bool = False) -> Path:
        filename = (
            self.manifest_filename() if manifest else self.parquet_filename()
        )
        return (
            base
            / "historical"
            / "massive"
            / self.asset_class
            / self.ticker
            / f"yyyy={self.year:04d}"
            / f"mm={self.month:02d}"
            / filename
        )


def iter_months(start: date, end: date) -> list[tuple[int, int]]:
    """Enumerate (year, month) pairs covering [start, end] inclusive."""
    if end < start:
        return []
    months: list[tuple[int, int]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        months.append((y, m))
        m += 1
        if m == 13:
            m = 1
            y += 1
    return months


def asset_prefix(prefix_base: str, asset_class: str, ticker: str) -> str:
    """Top-level prefix for a (asset_class, ticker) pair — dry-run output."""
    return f"{prefix_base.rstrip('/')}/{asset_class}/{ticker}/"


def parse_out_uri(out_uri: str) -> tuple[bool, str, str, Path | None]:
    """Parse ``s3://bucket/prefix/`` or ``file:///abs/path/`` into parts."""
    if out_uri.startswith("s3://"):
        without_scheme = out_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        return True, bucket, prefix.rstrip("/"), None
    return False, "", "", Path(out_uri.removeprefix("file://"))
