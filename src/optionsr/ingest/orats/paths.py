"""S3 + filesystem path helpers for the v2 ORATS backfill (LOCK-009 v2).

Partition layout (canonical, LOCK-012 bucket)::

    s3://optionsrr-703-research-569016464204/historical/
        {ticker}/{source}/yyyy=YYYY/mm=MM/{ticker}_{source}_{YYYY-MM}.parquet
        {ticker}/{source}/yyyy=YYYY/mm=MM/{ticker}_{source}_{YYYY-MM}.manifest.json

One parquet + one manifest per (ticker, source, calendar month). The
month is the partition granularity for all 13 sources — sparse sources
(divs, earnings, splits) write empty parquets for months without events
so idempotency and dry-run path enumeration stay uniform across sources.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

CANONICAL_BUCKET = OPTIONSRR_RESEARCH_BUCKET
CANONICAL_OUT = f"s3://{CANONICAL_BUCKET}/historical/"


@dataclass(frozen=True)
class MonthPartition:
    """One (ticker, source, year, month) partition."""

    ticker: str
    source: str
    year: int
    month: int

    def parquet_filename(self) -> str:
        return f"{self.ticker}_{self.source}_{self.year:04d}-{self.month:02d}.parquet"

    def manifest_filename(self) -> str:
        return f"{self.ticker}_{self.source}_{self.year:04d}-{self.month:02d}.manifest.json"

    def relative_dir(self) -> str:
        """Path segment under the bucket prefix root (no leading slash)."""
        return f"{self.ticker}/{self.source}/" f"yyyy={self.year:04d}/mm={self.month:02d}"

    def s3_key(self, prefix_base: str, *, manifest: bool = False) -> str:
        """Full S3 key under ``{prefix_base}/<relative_dir>/<filename>``."""
        filename = self.manifest_filename() if manifest else self.parquet_filename()
        return f"{prefix_base.rstrip('/')}/{self.relative_dir()}/{filename}"

    def local_path(self, base: Path, *, manifest: bool = False) -> Path:
        filename = self.manifest_filename() if manifest else self.parquet_filename()
        return (
            base
            / "historical"
            / self.ticker
            / self.source
            / (f"yyyy={self.year:04d}")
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


def source_prefix(prefix_base: str, ticker: str, source: str) -> str:
    """Top-level S3 prefix for a (ticker, source) pair, no month partition.

    Used by ``--dry-run`` to print "would write under here" entries without
    enumerating every month. Trailing slash included to mark it as a prefix.
    """
    return f"{prefix_base.rstrip('/')}/{ticker}/{source}/"


def parse_out_uri(out_uri: str) -> tuple[bool, str, str, Path | None]:
    """Parse ``s3://bucket/prefix/`` or ``file:///abs/path/`` into parts.

    Returns:
        (is_s3, bucket, prefix_base, local_base) — only one of
        ``bucket`` / ``local_base`` is meaningful per the ``is_s3`` flag.
    """
    if out_uri.startswith("s3://"):
        without_scheme = out_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        return True, bucket, prefix.rstrip("/"), None
    return False, "", "", Path(out_uri.removeprefix("file://"))
