"""S3 + filesystem path helpers for the Massive indices lake.

Partition layout (consolidated research lake, LOCK-045 §4.1)::

    s3://optionsrr-research-lake/
        massive-indices/by-symbol/{SYM}/{YYYY}.parquet
        _manifests/massive-indices.sha256

The by-symbol shape is flat: one Parquet per ``(symbol, calendar year)`` named
``{YYYY}.parquet`` directly under the symbol directory. There is no
``year=YYYY`` Hive segment, no legacy ``historical/massive`` prefix, and no
``_indices_`` filename infix. Universe index symbols preserve the leading ``^``
literally in S3 keys (for example ``^VIX``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

#: Top-level prefix under the lake bucket (LOCK-045 §4.1). The YAML
#: ``lake.indices_prefix`` default mirrors this constant.
INDICES_PREFIX = "massive-indices/by-symbol"

#: Lake-relative SHA256 manifest key for this substrate (LOCK-045 §4.1/§4.4).
MANIFEST_RELKEY = "_manifests/massive-indices.sha256"

#: Internal run-state markers, if needed by an operator script, live outside the
#: public by-symbol partition prefix so listings stay data-only.
INGEST_STATE_PREFIX = "massive-indices/_ingest_state"

#: Account GET-entitlement floor inherited from the M1.1 Massive recon.
LAKE_FLOOR = date(2016, 6, 20)


def safe_symbol(symbol: str) -> str:
    """Key/filesystem-safe index symbol preserving the leading ``^`` literally."""
    return symbol.strip().upper().replace("/", "-")


@dataclass(frozen=True)
class IndexPartition:
    """One ``(symbol, year)`` index partition."""

    symbol: str
    year: int

    def parquet_filename(self) -> str:
        """Flat ``{YYYY}.parquet`` filename."""
        return f"{self.year:04d}.parquet"

    def relative_dir(self) -> str:
        """Path segment under the lake root, with ``^`` preserved literally."""
        return f"{INDICES_PREFIX}/{safe_symbol(self.symbol)}"

    def s3_key(self, prefix_base: str = "") -> str:
        """Full S3 key: ``massive-indices/by-symbol/{SYM}/{YYYY}.parquet``."""
        rel = f"{self.relative_dir()}/{self.parquet_filename()}"
        base = prefix_base.strip("/")
        return f"{base}/{rel}" if base else rel

    def local_path(self, base: Path) -> Path:
        return base / self.relative_dir() / self.parquet_filename()


def manifest_relkey(prefix_base: str = "") -> str:
    """Manifest key under the lake, optionally nested under ``prefix_base``."""
    base = prefix_base.strip("/")
    return f"{base}/{MANIFEST_RELKEY}" if base else MANIFEST_RELKEY


def iter_years(start: date, end: date) -> list[int]:
    """Enumerate the calendar years covering ``[start, end]`` inclusive."""
    if end < start:
        return []
    return list(range(start.year, end.year + 1))


def iter_days(start: date, end: date) -> list[date]:
    """Enumerate calendar days covering ``[start, end]`` inclusive."""
    if end < start:
        return []
    return [date.fromordinal(o) for o in range(start.toordinal(), end.toordinal() + 1)]


def parse_lake_uri(lake_uri: str) -> tuple[bool, str, str, Path | None]:
    """Parse ``s3://bucket/prefix`` or ``file:///abs/root`` into parts.

    Returns ``(is_s3, bucket, prefix_base, local_base)``. Only one of ``bucket``
    or ``local_base`` is meaningful for any given return value.
    """
    if lake_uri.startswith("s3://"):
        without_scheme = lake_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        return True, bucket, prefix.rstrip("/"), None
    return False, "", "", Path(lake_uri.removeprefix("file://"))
