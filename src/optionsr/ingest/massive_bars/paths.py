"""S3 + filesystem path helpers for the Massive bars-only lake.

Partition layout (consolidated research lake, LOCK-045 §4.1)::

    s3://optionsrr-research-lake/
        massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet
        massive-stocks/corpactions/splits.parquet
        massive-stocks/corpactions/dividends.parquet
        _manifests/massive-stocks.sha256

The by-ticker shape is **flat** per LOCK-045 §4.1/§4.4: one Parquet **per
(ticker, calendar year)** named ``{YYYY}.parquet`` directly under the ticker
directory — NO ``year=YYYY`` Hive segment and NO ``{TICKER}_bars_`` filename
prefix (M1.1 PR-MASSIVE-TOPUP-001 migrated off the legacy
``bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet`` form). Year is the
partition granularity so a single-symbol multi-year time-series read touches few
objects. The corporate-actions reference is two flat tables (all tickers) the
reader joins at read time.

The account GET-entitlement floor on the Massive flat-files is **2016-06-20**
(recon 2026-06-17: pre-floor keys exist but GET returns HTTP 403). The lake's
floor is this date; ingest never requests pre-floor days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

#: Top-level prefixes under the lake bucket (LOCK-045 §4.1). These constants are
#: the source of truth for key construction; the YAML ``lake.bars_prefix`` /
#: ``lake.corpactions_prefix`` defaults mirror them for documentation.
BARS_PREFIX = "massive-stocks/by-ticker"
CORPACTIONS_PREFIX = "massive-stocks/corpactions"

#: Lake-relative SHA256 manifest key for this substrate (LOCK-045 §4.1/§4.4).
MANIFEST_RELKEY = "_manifests/massive-stocks.sha256"

#: Internal idempotency markers live OUTSIDE ``by-ticker/`` so a listing of the
#: bars prefix returns only ticker directories (never a fake ``_ingest_state``
#: pseudo-ticker) and never reintroduces a ``year=YYYY`` token under by-ticker.
INGEST_STATE_PREFIX = "massive-stocks/_ingest_state"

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


def is_equity_lake_ticker(verbatim: str) -> bool:
    """True iff a verbatim SIP ticker is ingestible into the equities by-ticker lake.

    A verbatim ticker is ingestible iff it contains no lowercase character
    (i.e. ``verbatim == verbatim.upper()``).

    Contract: the SIP encodes preferred ('p'), rights ('r'), and sibling
    share-class markers as lowercase marker chars inside otherwise-uppercase
    tickers (``CpK`` = Citigroup pref K, ``PLMr`` = rights). Such instruments
    are EXCLUDED from the equities by-ticker lake by operator decision D-1
    (2026-07-15, ``optionsr_logs/build_2026_07_10/P15_RUN2_TRIAGE.md``)
    because (a) folding them through :func:`safe_ticker`'s ``.upper()``
    corrupts real common-ticker series (``CpK`` -> ``CPK`` = Chesapeake
    Utilities, whose by-ticker file then interleaves two instruments under
    the ingest's ``keep='last'`` date-dedup), and (b) the ORATS chain
    namespace contains zero marker names, so a marker instrument can never
    be research-tradable.
    """
    return verbatim == verbatim.upper()


@dataclass(frozen=True)
class BarPartition:
    """One ``(ticker, year)`` bar partition."""

    ticker: str
    year: int

    def parquet_filename(self) -> str:
        """Flat ``{YYYY}.parquet`` filename (LOCK-045 §4.4 — no ticker prefix)."""
        return f"{self.year:04d}.parquet"

    def relative_dir(self) -> str:
        """Path segment under the lake root (no leading slash, no scheme).

        ``massive-stocks/by-ticker/{TICKER}`` — flat, no ``year=YYYY`` Hive
        segment (LOCK-045 §4.1).
        """
        return f"{BARS_PREFIX}/{safe_ticker(self.ticker)}"

    def s3_key(self, prefix_base: str) -> str:
        """Full S3 key — ``massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet``.

        ``prefix_base`` is usually empty (the bars prefix is part of the
        relative dir); a non-empty base is honoured for nested buckets /
        ``file://`` roots.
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


def manifest_relkey(prefix_base: str = "") -> str:
    """Manifest key under the lake — ``_manifests/massive-stocks.sha256``.

    Mirrors :func:`corpactions_relkey`'s ``prefix_base`` handling so a nested
    bucket / ``file://`` root lands the manifest at the same relative position
    (LOCK-045 §4.1/§4.4).
    """
    base = prefix_base.strip("/")
    return f"{base}/{MANIFEST_RELKEY}" if base else MANIFEST_RELKEY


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
