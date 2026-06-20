"""S3 + filesystem path helpers for the Massive bars-only lake.

Partition layout (new dedicated bucket — operator confirms the exact name)::

    s3://<bucket>/
        bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet
        corpactions/splits.parquet
        corpactions/dividends.parquet

One Parquet **per (ticker, calendar year)** — year is the partition granularity
so a single-symbol multi-year time-series read touches few objects. The
corporate-actions reference is two flat tables (all tickers) the reader joins at
read time.

The account GET-entitlement floor on the Massive flat-files is **2016-06-20**
(recon 2026-06-17: pre-floor keys exist but GET returns HTTP 403). The lake's
floor is this date; ingest never requests pre-floor days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

#: Top-level prefixes under the lake bucket.
BARS_PREFIX = "bars"
CORPACTIONS_PREFIX = "corpactions"

#: Account GET-entitlement floor (recon 2026-06-17). Pre-floor keys 403 on GET.
LAKE_FLOOR = date(2016, 6, 20)

#: Corporate-action kinds materialised under ``corpactions/``.
CORPACTION_KINDS: tuple[str, ...] = ("splits", "dividends")


def safe_ticker(ticker: str) -> str:
    """Key/filesystem-safe ticker — only guards against the path separator.

    SIP symbols use ``.`` (class shares, ``BRK.B``) which is valid in both S3
    keys and POSIX filenames, so it is preserved; a stray ``/`` (never seen in
    the SIP tape) would split the key and is mapped to ``-``.
    """
    return ticker.upper().replace("/", "-")


@dataclass(frozen=True)
class BarPartition:
    """One ``(ticker, year)`` bar partition."""

    ticker: str
    year: int

    def parquet_filename(self) -> str:
        return f"{safe_ticker(self.ticker)}_bars_{self.year:04d}.parquet"

    def relative_dir(self) -> str:
        """Path segment under the lake root (no leading slash, no scheme)."""
        return f"{BARS_PREFIX}/{safe_ticker(self.ticker)}/year={self.year:04d}"

    def s3_key(self, prefix_base: str) -> str:
        """Full S3 key under ``{prefix_base}/<relative_dir>/<filename>``.

        ``prefix_base`` is usually empty (the bars prefix is part of the
        relative dir); a non-empty base is honoured for nested buckets.
        """
        rel = f"{self.relative_dir()}/{self.parquet_filename()}"
        base = prefix_base.strip("/")
        return f"{base}/{rel}" if base else rel

    def local_path(self, base: Path) -> Path:
        return base / self.relative_dir() / self.parquet_filename()


def corpactions_relkey(kind: str, prefix_base: str = "") -> str:
    """Relative key for a corporate-actions table (``splits`` | ``dividends``)."""
    if kind not in CORPACTION_KINDS:
        raise ValueError(f"unknown corp-action kind {kind!r}; expected one of {CORPACTION_KINDS}")
    rel = f"{CORPACTIONS_PREFIX}/{kind}.parquet"
    base = prefix_base.strip("/")
    return f"{base}/{rel}" if base else rel


def iter_years(start: date, end: date) -> list[int]:
    """Enumerate the calendar years covering ``[start, end]`` inclusive."""
    if end < start:
        return []
    return list(range(start.year, end.year + 1))


def parse_lake_uri(lake_uri: str) -> tuple[bool, str, str, Path | None]:
    """Parse ``s3://bucket/prefix`` or ``file:///abs/root`` into parts.

    Returns ``(is_s3, bucket, prefix_base, local_base)`` — only one of
    ``bucket`` / ``local_base`` is meaningful per the ``is_s3`` flag.
    """
    if lake_uri.startswith("s3://"):
        without_scheme = lake_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        return True, bucket, prefix.rstrip("/"), None
    return False, "", "", Path(lake_uri.removeprefix("file://"))
