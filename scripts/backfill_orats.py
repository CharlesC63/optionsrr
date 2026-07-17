"""scripts/backfill_orats.py — ORATS v2 backfill driver (Phase 9 PR-Q.1).

Sole legal writer to ``s3://optionsrr-703-research-569016464204/historical/``
(LOCK-012). Extends the v1 3-source driver to the 13 ORATS sources
sanctioned by LOCK-009 v2 (11 raw endpoints + 2 derived path stubs).

Layout
------
::

    s3://optionsrr-703-research-569016464204/historical/
        {ticker}/{source}/yyyy=YYYY/mm=MM/
            {ticker}_{source}_{YYYY-MM}.parquet
            {ticker}_{source}_{YYYY-MM}.manifest.json

One parquet + one sibling JSON manifest per (ticker, source, calendar
month). The manifest holds the parquet's sha256 plus a primary-key
hash so re-runs can short-circuit on a verified match.

Universe
--------
Tickers come from ``config/universe_v2.yaml`` (LOCK-009 v2). Indices
(``^SPX`` etc.) are intentionally NOT consumed here — those flow
through ``scripts/backfill_massive.py`` in PR-Q.2.

Derived sources
---------------
``gex_real`` and ``vix_slope`` are computed downstream by Lead-C from
the raw ``strikes`` and (eventually) Massive ``^VIX`` data. The driver
recognises them so ``--dry-run`` can enumerate the full 13-source
prefix surface, but it never invokes a puller and never writes to those
prefixes — Lead-C ships that machinery in a separate post-Q.3 PR.

CLI
---
::

    # Spot test: one ticker x one source x one day, idempotent
    python scripts/backfill_orats.py \\
        --ticker SPY --source strikes --limit 1

    # Dry-run path enumeration for a single ticker (no API / no S3)
    python scripts/backfill_orats.py --dry-run --ticker SPY

    # Full v2 backfill (PR-Q.3 — Charles OOB; ~15-25 hr wall clock)
    python scripts/backfill_orats.py --years 10

LOCK references: LOCK-009 v2, LOCK-012, LOCK-006, LOCK-011.

PR-Q.2.2 additions
------------------
- Per-partition resilience: transient S3/httpx errors are caught, the
  partition is marked fail, and the loop continues (never crashes).
- botocore S3 client with adaptive retries (max_attempts=8).
- Single shared ``httpx.AsyncClient`` per run (HTTP/2, keepalive).
- Log redaction filter: ``token=``, ``apiKey=``, ``aws_secret_access_key=``
  and similar URL-borne or formatted secrets are replaced with
  ``<redacted>`` in all log records before emission.

PR-Q.2.4 additions
------------------
- ``RedactingFormatter`` wraps every handler's existing formatter and
  redacts the **final formatted string** via the same regex.  This
  catches httpx-internal log lines where the URL (including the token)
  is passed via ``record.args`` and ``record.getMessage()`` is called
  *after* the filter has already run.  The existing ``RedactSecretsFilter``
  is kept as defense-in-depth for early filter-stage interception.
- ORATS HTTP 404 is now classified as ``status="stub"`` (``n_stub++``)
  rather than ``status="fail"`` (``n_fail++``).  A 404 response from
  ORATS is a legitimate signal that no data exists for the requested
  period (e.g., pre-IPO months).  Only non-404 HTTP errors increment
  ``n_fail``.

PR-Q.2.5 additions
------------------
- ``--tier`` CLI flag (action="append") restricts the ticker universe
  to one or more named tiers from ``universe_v2.yaml`` before the
  ``--ticker`` filter is applied.  Pilot runs use tier_1 + tier_2 +
  tier_3 (~23 ETFs) to validate per-source query semantics before
  extending to the full 143-ticker universe in PR-Q.2.6.
- ``follow_redirects=True`` added to the shared ``httpx.Client`` so
  ``/hist/strikes`` 302→presigned-S3 redirects are followed correctly.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import re
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import botocore.exceptions
import httpx
import pandas as pd

from optionsr.data.historical._orats_base import OratsHistAuthError, OratsHistHTTPError

# Re-exported so existing v1 callers and tests that import from the
# script keep working without churn through the rest of the Q-chain.
from optionsr.ingest.orats import RAW_SOURCES  # noqa: F401  (re-export)
from optionsr.ingest.orats.manifest import (
    BACKFILL_SCRIPT_VERSION,
    Manifest,
    build_manifest,
    verify_manifest_matches_bytes,
)
from optionsr.ingest.orats.paths import (
    CANONICAL_BUCKET,
    CANONICAL_OUT,
    MonthPartition,
    iter_months,
    parse_out_uri,
    source_prefix,
)
from optionsr.ingest.orats.schemas import (
    ALL_SOURCES,
    DERIVED_SOURCES,
    SchemaValidationError,
    get_schema,
    validate_dataframe,
)
from optionsr.ingest.orats.universe import load_universe

# ---------------------------------------------------------------------------
# Log redaction filter — strips secrets from all log records (PR-Q.2.2)
# Applied to root + httpx + httpcore + botocore + backfill_orats + backfill_massive
# so that --verbose mode never leaks token= or aws_secret_access_key= values.
# ---------------------------------------------------------------------------

_REDACT_RE = re.compile(
    r"(token|apiKey|api_key|access[_-]?key|secret[_-]?key|aws[_-]?secret[_-]?access[_-]?key)"
    r"=([^&\s\"']+)",
    re.IGNORECASE,
)


class RedactSecretsFilter(logging.Filter):
    """Logging filter that replaces secret values with ``<redacted>``.

    Applied as defense-in-depth: redacts ``record.msg`` and string items
    in ``record.args`` before the handler's formatter is called.

    This filter does NOT catch cases where httpx (or similar libraries)
    passes the URL as a non-string ``record.args`` item whose ``__str__``
    is called only inside the formatter.  Those cases are handled by
    ``RedactingFormatter``.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _REDACT_RE.sub(r"\1=<redacted>", record.msg)
        if record.args:
            new_args: list[Any] = []
            for arg in record.args if isinstance(record.args, tuple) else (record.args,):
                if isinstance(arg, str):
                    new_args.append(_REDACT_RE.sub(r"\1=<redacted>", arg))
                else:
                    new_args.append(arg)
            record.args = tuple(new_args)
        return True


class RedactingFormatter(logging.Formatter):
    """Formatter wrapper that redacts secrets from the **final formatted string**.

    httpx logs the full request URL (including ``token=`` query params) via
    ``record.args`` as an ``httpx.URL`` object — its ``__str__`` is invoked
    only inside the handler's ``format()`` call, *after* any filters have run.
    This means ``RedactSecretsFilter`` cannot catch those lines.

    ``RedactingFormatter`` wraps the handler's existing formatter and applies
    the same regex to the already-formatted string, closing the gap:

    ::

        raw log line  →  [RedactSecretsFilter]  →  [handler.format()]
                      →  [RedactingFormatter.format() ← wraps handler fmt]
                      →  redacted final string  →  handler.emit()

    Usage: call ``_install_redaction_filter()`` once after ``basicConfig``;
    it wraps every root-logger handler automatically.
    """

    def __init__(self, inner: logging.Formatter) -> None:
        super().__init__()
        self._inner = inner

    def format(self, record: logging.LogRecord) -> str:
        formatted = self._inner.format(record)
        return _REDACT_RE.sub(r"\1=<redacted>", formatted)


def _install_redaction_filter() -> None:
    """Attach redaction to all relevant loggers and their handlers.

    Two-layer defence:
    1. ``RedactSecretsFilter`` on each logger — catches ``record.msg`` /
       string ``record.args`` before formatting.
    2. ``RedactingFormatter`` wrapping every root-handler formatter — catches
       httpx-style lines where the URL is a non-string arg stringified during
       ``format()``.
    """
    filt = RedactSecretsFilter()
    for name in ("", "httpx", "httpcore", "botocore", "backfill_orats", "backfill_massive"):
        logging.getLogger(name).addFilter(filt)

    # Wrap every handler on the root logger with RedactingFormatter.
    # root handlers are the only ones that actually emit to stderr/file;
    # child loggers propagate up to them.
    root = logging.getLogger()
    for handler in root.handlers:
        inner = handler.formatter if handler.formatter is not None else logging.Formatter()
        handler.setFormatter(RedactingFormatter(inner))


# ---------------------------------------------------------------------------
# Transient error classes for per-partition resilience (PR-Q.2.2)
# ---------------------------------------------------------------------------


TRANSIENT_BOTOCORE = (
    botocore.exceptions.EndpointConnectionError,
    botocore.exceptions.ReadTimeoutError,
    botocore.exceptions.ConnectionClosedError,
    botocore.exceptions.ConnectTimeoutError,
    botocore.exceptions.HTTPClientError,
)

TRANSIENT_HTTPX = (
    httpx.ConnectError,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    httpx.RemoteProtocolError,
)

logger = logging.getLogger("backfill_orats")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Rate limiter
# ---------------------------------------------------------------------------


class RateLimiter:
    """Monotonic-clock token bucket. ``rps <= 0`` disables the limiter."""

    def __init__(
        self,
        rps: float,
        *,
        time_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._rps = float(rps)
        self._time = time_fn
        self._sleep = sleep_fn
        self._last_call: float | None = None

    @property
    def rps(self) -> float:
        return self._rps

    def acquire(self) -> None:
        if self._rps <= 0:
            return
        interval = 1.0 / self._rps
        now = self._time()
        if self._last_call is None:
            self._last_call = now
            return
        elapsed = now - self._last_call
        if elapsed < interval:
            self._sleep(interval - elapsed)
        self._last_call = self._time()


# ---------------------------------------------------------------------------
# S3 helpers (lazy boto3 import)
# ---------------------------------------------------------------------------


def _get_s3_client() -> Any:
    from boto3 import Session  # type: ignore[import-untyped]
    from botocore.config import Config  # type: ignore[import-untyped]

    return Session(profile_name="optionsrr").client(
        "s3",
        region_name="us-east-1",
        config=Config(
            retries={"max_attempts": 8, "mode": "adaptive"},
            connect_timeout=15,
            read_timeout=60,
            max_pool_connections=50,
        ),
    )


def _s3_get_bytes(s3: Any, bucket: str, key: str) -> bytes | None:
    try:
        resp = s3.get_object(Bucket=bucket, Key=key)
        return bytes(resp["Body"].read())
    except Exception as exc:
        msg = str(exc)
        if "404" in msg or "NoSuchKey" in msg or "Not Found" in msg:
            return None
        raise


def _s3_put_bytes(s3: Any, bucket: str, key: str, body: bytes) -> None:
    s3.put_object(Bucket=bucket, Key=key, Body=body)


def _s3_head_exists(s3: Any, bucket: str, key: str) -> bool:
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except Exception as exc:
        msg = str(exc)
        if "404" in msg or "NoSuchKey" in msg or "Not Found" in msg:
            return False
        raise


# ---------------------------------------------------------------------------
# Write back-end abstraction
# ---------------------------------------------------------------------------


@dataclass
class WriteContext:
    """Per-run write backend (S3 or local filesystem)."""

    is_s3: bool
    bucket: str
    prefix_base: str
    local_base: Path | None
    s3_client: Any | None = None

    @classmethod
    def from_uri(cls, out_uri: str, s3_client: Any | None = None) -> WriteContext:
        is_s3, bucket, prefix_base, local_base = parse_out_uri(out_uri)
        return cls(
            is_s3=is_s3,
            bucket=bucket,
            prefix_base=prefix_base,
            local_base=local_base,
            s3_client=s3_client,
        )

    def read_bytes(self, part: MonthPartition, *, manifest: bool) -> bytes | None:
        if self.is_s3:
            assert self.s3_client is not None
            key = part.s3_key(self.prefix_base, manifest=manifest)
            return _s3_get_bytes(self.s3_client, self.bucket, key)
        assert self.local_base is not None
        path = part.local_path(self.local_base, manifest=manifest)
        if not path.exists():
            return None
        return path.read_bytes()

    def head(self, part: MonthPartition, *, manifest: bool) -> bool:
        if self.is_s3:
            assert self.s3_client is not None
            key = part.s3_key(self.prefix_base, manifest=manifest)
            return _s3_head_exists(self.s3_client, self.bucket, key)
        assert self.local_base is not None
        return part.local_path(self.local_base, manifest=manifest).exists()

    def write_bytes(self, part: MonthPartition, body: bytes, *, manifest: bool) -> None:
        if self.is_s3:
            assert self.s3_client is not None
            key = part.s3_key(self.prefix_base, manifest=manifest)
            _s3_put_bytes(self.s3_client, self.bucket, key, body)
            return
        assert self.local_base is not None
        path = part.local_path(self.local_base, manifest=manifest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    def delete(self, part: MonthPartition, *, manifest: bool) -> None:
        if self.is_s3:
            assert self.s3_client is not None
            key = part.s3_key(self.prefix_base, manifest=manifest)
            try:
                self.s3_client.delete_object(Bucket=self.bucket, Key=key)
            except Exception as exc:
                logger.warning(
                    "rollback delete failed for s3://%s/%s: %s",
                    self.bucket,
                    key,
                    exc,
                )
            return
        assert self.local_base is not None
        path = part.local_path(self.local_base, manifest=manifest)
        if path.exists():
            path.unlink()


# ---------------------------------------------------------------------------
# Partition result + report
# ---------------------------------------------------------------------------


@dataclass
class PartitionResult:
    ticker: str
    source: str
    year: int
    month: int
    status: str  # "ok" | "skip" | "fail" | "stub"
    rows: int = 0
    error: str | None = None
    elapsed_s: float = 0.0


@dataclass
class BackfillReport:
    started_at: str
    finished_at: str = ""
    out: str = ""
    sources: list[str] = field(default_factory=list)
    start: str = ""
    end: str = ""
    n_tickers: int = 0
    n_ok: int = 0
    n_skip: int = 0
    n_fail: int = 0
    n_stub: int = 0
    results: list[PartitionResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "out": self.out,
            "sources": list(self.sources),
            "start": self.start,
            "end": self.end,
            "n_tickers": self.n_tickers,
            "n_ok": self.n_ok,
            "n_skip": self.n_skip,
            "n_fail": self.n_fail,
            "n_stub": self.n_stub,
            "results": [asdict(r) for r in self.results],
        }


# ---------------------------------------------------------------------------
# Fetcher dispatch
# ---------------------------------------------------------------------------

FetchFn = Callable[[str, str, int, int], pd.DataFrame]


def _real_fetcher_factory(token: str, http_client: Any | None = None) -> FetchFn:
    """Return a real ORATS fetcher closed over the resolved token.

    ``http_client`` is a shared ``httpx.Client`` (HTTP/2, connection
    pooling) constructed once per run in ``main()`` so every partition
    reuses the same TCP+TLS session.  When ``None`` the puller falls
    back to opening a short-lived client per call (the pre-PR-Q.2.2
    behaviour, retained for tests that don't supply a client).
    """
    from optionsr.ingest.orats.pullers import fetch_month

    def _fetch(source: str, ticker: str, year: int, month: int) -> pd.DataFrame:
        return fetch_month(source, ticker, year, month, token=token, http_client=http_client)

    return _fetch


def _synthetic_fetcher(source: str, ticker: str, year: int, month: int) -> pd.DataFrame:
    """Dry-run / test fetcher — never calls ORATS or S3.

    Produces a tiny but schema-valid frame per source. Sparse sources
    return an empty frame on half of months so the sparse-write path is
    exercised end-to-end.
    """
    schema = get_schema(source)
    if schema.derived:
        return pd.DataFrame()
    if schema.sparse and (month % 2 == 0):
        return pd.DataFrame(columns=list(schema.required_columns))

    base_day = date(year, month, 1).isoformat()
    base_day_b = date(year, month, 15).isoformat()
    if source == "cores":
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day_b],
                "ticker": [ticker, ticker],
                "atm_iv_30d": [21.5, 22.1],
                "atm_iv_60d": [22.0, 22.5],
                "atm_iv_90d": [22.5, 22.8],
                "iv_pctile_1y": [55.0, 57.0],
                "skew_30d": [-0.05, -0.06],
            }
        )
    if source == "strikes":
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day],
                "ticker": [ticker, ticker],
                "expir_date": ["2099-01-15", "2099-01-15"],
                "strike": [400.0, 400.0],
                "option_type": ["C", "P"],
                "bid": [5.10, 4.80],
                "ask": [5.20, 4.90],
                "mid_iv": [0.215, 0.218],
                "delta": [0.50, -0.50],
                "gamma": [0.012, 0.012],
                "theta": [-0.05, -0.05],
                "vega": [0.20, 0.20],
                "open_interest": [1234, 2345],
                "volume": [56, 78],
            }
        )
    if source == "dailies":
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day_b],
                "ticker": [ticker, ticker],
                "open": [380.0, 381.0],
                "high": [382.0, 383.0],
                "low": [379.0, 380.5],
                "close": [381.0, 382.0],
                "volume": [10000000, 11000000],
            }
        )
    if source == "monies_implied":
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day],
                "ticker": [ticker, ticker],
                "tenor_days": [30, 60],
                "moneyness": [1.00, 1.00],
                "iv": [0.21, 0.22],
            }
        )
    if source == "monies_forecast":
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day],
                "ticker": [ticker, ticker],
                "tenor_days": [30, 60],
                "moneyness": [1.00, 1.00],
                "iv_forecast": [0.215, 0.225],
            }
        )
    if source == "summaries":
        # PR-Q.2.7: term_slope removed from schema (not in ORATS summaries endpoint).
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day_b],
                "ticker": [ticker, ticker],
                "iv_30d_smv": [0.214, 0.218],
                "iv_60d_smv": [0.220, 0.222],
                "iv_90d_smv": [0.225, 0.227],
            }
        )
    if source == "hvs":
        return pd.DataFrame(
            {
                "trade_date": [base_day],
                "ticker": [ticker],
                "hv_5d": [0.18],
                "hv_10d": [0.19],
                "hv_20d": [0.20],
                "hv_30d": [0.21],
                "hv_60d": [0.22],
                "hv_90d": [0.23],
                "hv_180d": [0.24],
                "hv_360d": [0.25],
            }
        )
    if source == "ivrank":
        return pd.DataFrame(
            {
                "trade_date": [base_day, base_day_b],
                "ticker": [ticker, ticker],
                "iv_rank": [55.0, 58.0],
                "iv_pct": [60.0, 63.0],
            }
        )
    if source == "divs":
        return pd.DataFrame(
            {
                "ex_date": [base_day],
                "ticker": [ticker],
                "dividend": [0.55],
            }
        )
    if source == "earnings":
        return pd.DataFrame(
            {
                "report_date": [base_day],
                "ticker": [ticker],
                "am_pm": ["AM"],
            }
        )
    if source == "splits":
        return pd.DataFrame(
            {
                "ex_date": [base_day],
                "ticker": [ticker],
                "ratio_num": [2.0],
                "ratio_den": [1.0],
            }
        )
    raise ValueError(f"_synthetic_fetcher: unknown source {source!r}")


# ---------------------------------------------------------------------------
# Per-partition write path
# ---------------------------------------------------------------------------


def _df_to_parquet_bytes(df: pd.DataFrame, source: str) -> bytes:
    """Serialise a DataFrame to parquet bytes with schema column ordering."""
    schema = get_schema(source)
    cols = [c for c in schema.dtype_map.keys() if c in df.columns]
    ordered = df[cols] if cols else df
    buf = io.BytesIO()
    ordered.to_parquet(buf, index=False)
    return buf.getvalue()


def _read_existing_manifest(ctx: WriteContext, part: MonthPartition) -> Manifest | None:
    raw = ctx.read_bytes(part, manifest=True)
    if raw is None:
        return None
    try:
        return Manifest.from_json(raw)
    except Exception as exc:
        logger.warning(
            "manifest at %s/%s/%04d-%02d unreadable (%s) — treating as missing",
            part.ticker,
            part.source,
            part.year,
            part.month,
            exc,
        )
        return None


def _is_partition_clean(ctx: WriteContext, part: MonthPartition) -> bool:
    """True iff manifest + parquet both exist AND the sha matches."""
    manifest = _read_existing_manifest(ctx, part)
    if manifest is None:
        return False
    parquet_bytes = ctx.read_bytes(part, manifest=False)
    if parquet_bytes is None:
        return False
    return verify_manifest_matches_bytes(manifest, parquet_bytes)


def _process_partition(
    ctx: WriteContext,
    part: MonthPartition,
    fetch_fn: FetchFn,
    limiter: RateLimiter,
) -> PartitionResult:
    """Fetch and write one (ticker, source, year, month) partition.

    Any transient S3 or httpx error is caught and returned as
    ``status="fail"`` so the outer loop continues.  Fatal errors
    (programming bugs, schema violations) are also caught and logged at
    ERROR level — the loop still continues so a single bad partition
    never kills a multi-hour run.
    """
    t0 = time.monotonic()

    try:
        return _process_partition_inner(ctx, part, fetch_fn, limiter, t0)
    except (*TRANSIENT_BOTOCORE, *TRANSIENT_HTTPX) as exc:  # type: ignore[misc]
        logger.warning(
            "transient error on %s/%s/%04d-%02d: %s: %s — marking fail, continuing",
            part.ticker,
            part.source,
            part.year,
            part.month,
            type(exc).__name__,
            exc,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="fail",
            error=repr(exc),
            elapsed_s=time.monotonic() - t0,
        )
    except Exception as exc:
        logger.error(
            "fatal error on %s/%s/%04d-%02d: %s: %s — marking fail, continuing",
            part.ticker,
            part.source,
            part.year,
            part.month,
            type(exc).__name__,
            exc,
            exc_info=True,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="fail",
            error=repr(exc),
            elapsed_s=time.monotonic() - t0,
        )


def _process_partition_inner(
    ctx: WriteContext,
    part: MonthPartition,
    fetch_fn: FetchFn,
    limiter: RateLimiter,
    t0: float,
) -> PartitionResult:
    """Core per-partition logic — callers must wrap in try/except."""
    schema = get_schema(part.source)
    if schema.derived:
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="stub",
            elapsed_s=time.monotonic() - t0,
        )

    if _is_partition_clean(ctx, part):
        logger.info(
            "skip %s/%s/%04d-%02d — manifest+parquet verified",
            part.ticker,
            part.source,
            part.year,
            part.month,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="skip",
            elapsed_s=time.monotonic() - t0,
        )

    limiter.acquire()

    try:
        df = fetch_fn(part.source, part.ticker, part.year, part.month)
    except OratsHistAuthError as exc:
        # 401/403 = this token plan does not include the endpoint.  Classify
        # as "stub" (not "fail") — the data gap is a known plan limitation,
        # not a code bug.  PR-Q.2.7: divs returns 401 on the current plan;
        # the parser + URL override are implemented ready for plan upgrade.
        logger.info(
            "stub %s/%s/%04d-%02d — ORATS returned auth error (token plan "
            "does not include endpoint): %s",
            part.ticker,
            part.source,
            part.year,
            part.month,
            exc,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="stub",
            error=str(exc),
            elapsed_s=time.monotonic() - t0,
        )
    except OratsHistHTTPError as exc:
        # HTTP 404 = ORATS has no data for this period (e.g. pre-IPO months).
        # Classify as "stub" so post-run integrity checks can distinguish
        # "real failures" from "data legitimately doesn't exist".
        # All other HTTP errors (429 exhausted, 5xx, etc.) remain "fail".
        if "HTTP 404" in str(exc):
            logger.info(
                "stub %s/%s/%04d-%02d — ORATS returned 404 (no data for period)",
                part.ticker,
                part.source,
                part.year,
                part.month,
            )
            return PartitionResult(
                ticker=part.ticker,
                source=part.source,
                year=part.year,
                month=part.month,
                status="stub",
                elapsed_s=time.monotonic() - t0,
            )
        logger.error(
            "fetch FAIL %s/%s/%04d-%02d: %s",
            part.ticker,
            part.source,
            part.year,
            part.month,
            exc,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="fail",
            error=str(exc),
            elapsed_s=time.monotonic() - t0,
        )
    except Exception as exc:
        logger.error(
            "fetch FAIL %s/%s/%04d-%02d: %s",
            part.ticker,
            part.source,
            part.year,
            part.month,
            exc,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="fail",
            error=str(exc),
            elapsed_s=time.monotonic() - t0,
        )

    # PR-Q.2.7: empty-response reclassification.
    # ORATS returns HTTP 200 with an empty ``data`` list for pre-IPO months,
    # out-of-coverage tickers, or sparse sources with no events in the month.
    # The schema validator would reject an empty non-sparse DataFrame with
    # status="fail". We reclassify to "stub" here so post-run integrity counts
    # distinguish "genuine fetch/parse failures" from "legitimately no data".
    # Sparse sources (divs, earnings, splits) already tolerate empty frames
    # via the schema ``sparse=True`` flag, but this guard also fires for them
    # to keep the logic uniform and the stub reason message consistent.
    if df.empty or len(df) == 0:
        logger.info(
            "stub %s/%s/%04d-%02d — empty response (no rows): pre-IPO, "
            "out-of-coverage, or sparse source with no events this month",
            part.ticker,
            part.source,
            part.year,
            part.month,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="stub",
            rows=0,
            error=(
                "empty response from ORATS (no rows) — likely pre-IPO, "
                "out-of-coverage, or sparse-source no-event month"
            ),
            elapsed_s=time.monotonic() - t0,
        )

    try:
        validate_dataframe(df, part.source)
    except SchemaValidationError as exc:
        logger.error(
            "schema FAIL %s/%s/%04d-%02d: %s",
            part.ticker,
            part.source,
            part.year,
            part.month,
            exc,
        )
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="fail",
            error=str(exc),
            rows=len(df),
            elapsed_s=time.monotonic() - t0,
        )

    parquet_bytes = _df_to_parquet_bytes(df, part.source)
    manifest = build_manifest(
        source=part.source,
        ticker=part.ticker,
        year=part.year,
        month=part.month,
        df=df,
        parquet_bytes=parquet_bytes,
    )

    try:
        ctx.write_bytes(part, parquet_bytes, manifest=False)
        ctx.write_bytes(part, manifest.to_json().encode("utf-8"), manifest=True)
    except Exception as exc:
        logger.error(
            "write FAIL %s/%s/%04d-%02d: %s — rolling back",
            part.ticker,
            part.source,
            part.year,
            part.month,
            exc,
        )
        ctx.delete(part, manifest=False)
        ctx.delete(part, manifest=True)
        return PartitionResult(
            ticker=part.ticker,
            source=part.source,
            year=part.year,
            month=part.month,
            status="fail",
            error=str(exc),
            rows=len(df),
            elapsed_s=time.monotonic() - t0,
        )

    logger.info(
        "ok %s/%s/%04d-%02d — %d rows",
        part.ticker,
        part.source,
        part.year,
        part.month,
        len(df),
    )
    return PartitionResult(
        ticker=part.ticker,
        source=part.source,
        year=part.year,
        month=part.month,
        status="ok",
        rows=len(df),
        elapsed_s=time.monotonic() - t0,
    )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


def run_backfill(
    tickers: Iterable[str],
    sources: Iterable[str],
    start: date,
    end: date,
    *,
    write_ctx: WriteContext,
    rate_limiter: RateLimiter,
    fetch_fn: FetchFn,
    limit_days: int | None = None,
) -> BackfillReport:
    """Iterate (ticker, source, month) and delegate to ``_process_partition``.

    ``limit_days`` caps the run to the first N business-day-equivalent
    months — ``--limit 1`` keeps a single month per (ticker, source).
    Pass ``None`` for full range.
    """
    tickers_list = [t.upper() for t in tickers]
    sources_list = list(sources)
    months = iter_months(start, end)

    if limit_days is not None and limit_days > 0:
        # 21 business days ≈ 1 month; round up so --limit 1 keeps a single month.
        n_months = max(1, (limit_days + 20) // 21)
        months = months[:n_months]

    report = BackfillReport(
        started_at=_utc_now_iso(),
        out=(
            f"s3://{write_ctx.bucket}/{write_ctx.prefix_base}/"
            if write_ctx.is_s3
            else f"file://{write_ctx.local_base}/"
        ),
        sources=sources_list,
        start=start.isoformat(),
        end=end.isoformat(),
        n_tickers=len(tickers_list),
    )

    for ticker in tickers_list:
        for source in sources_list:
            for year, month in months:
                part = MonthPartition(ticker=ticker, source=source, year=year, month=month)
                res = _process_partition(write_ctx, part, fetch_fn, rate_limiter)
                report.results.append(res)
                if res.status == "ok":
                    report.n_ok += 1
                elif res.status == "skip":
                    report.n_skip += 1
                elif res.status == "stub":
                    report.n_stub += 1
                else:
                    report.n_fail += 1

    report.finished_at = _utc_now_iso()
    return report


# ---------------------------------------------------------------------------
# Dry-run path enumeration
# ---------------------------------------------------------------------------


def enumerate_prefixes(
    tickers: Iterable[str],
    sources: Iterable[str],
    prefix_base: str,
    *,
    scheme: str = "s3://",
    bucket: str = CANONICAL_BUCKET,
) -> list[str]:
    """Return one prefix per (ticker, source) pair — used by ``--dry-run``."""
    out: list[str] = []
    for ticker in tickers:
        for source in sources:
            full_base = f"{scheme}{bucket}/{prefix_base}" if scheme == "s3://" else prefix_base
            out.append(source_prefix(full_base, ticker.upper(), source))
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_sources(raw: str | None) -> list[str]:
    if not raw:
        return list(ALL_SOURCES)
    out: list[str] = []
    for item in raw.split(","):
        s = item.strip()
        if not s:
            continue
        if s not in ALL_SOURCES:
            raise SystemExit(f"unknown source {s!r}; valid: {sorted(ALL_SOURCES)}")
        out.append(s)
    return out or list(ALL_SOURCES)


def _apply_tier_filter(tier_names: list[str] | None, universe_path: Path) -> list[str] | None:
    """Return the union of ticker lists for the requested tier names, or None if no filter.

    When ``tier_names`` is provided, the universe yaml is re-read to extract
    the per-tier ticker lists and return only the tickers that belong to at
    least one selected tier (preserving yaml order, deduplicating).
    """
    if not tier_names:
        return None
    import yaml  # type: ignore[import-untyped]

    raw = yaml.safe_load(universe_path.read_text())
    tiers = (raw or {}).get("tiers", {})
    seen: set[str] = set()
    out: list[str] = []
    for tier_name in tier_names:
        tier = tiers.get(tier_name, {})
        for t in tier.get("tickers", []) or []:
            tk = str(t).strip().upper()
            if tk and tk not in seen:
                seen.add(tk)
                out.append(tk)
    return out


def _parse_tickers_filter(raw: str | None, universe: list[str]) -> list[str]:
    if not raw:
        return universe
    requested = [t.strip().upper() for t in raw.split(",") if t.strip()]
    universe_set = set(universe)
    unknown = [t for t in requested if t not in universe_set]
    if unknown:
        logger.warning(
            "--ticker filter contains %d names not in universe_v2.yaml: %s "
            "(proceeding for spot test; production runs should match the universe)",
            len(unknown),
            unknown,
        )
    return requested or universe


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )
    # Install redaction filter AFTER basicConfig so the root handler exists.
    _install_redaction_filter()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python scripts/backfill_orats.py",
        description=(
            "ORATS v2 backfill driver (LOCK-009 v2, LOCK-012). Writes to "
            f"{CANONICAL_OUT} by default. 13 sources (11 raw + 2 derived "
            "stubs). Idempotent via per-partition sha256 manifests."
        ),
    )
    parser.add_argument(
        "--universe",
        type=Path,
        default=Path("config/universe_v2.yaml"),
        metavar="PATH",
        help="Universe yaml (LOCK-009 v2). Default: config/universe_v2.yaml.",
    )
    parser.add_argument(
        "--ticker",
        default=None,
        metavar="A[,B,…]",
        help="Comma-separated ticker filter (subset of universe).",
    )
    parser.add_argument(
        "--source",
        default=None,
        metavar="A[,B,…]",
        help=(
            "Comma-separated source filter. Default: all 13 LOCK-009 v2 "
            f"sources ({','.join(ALL_SOURCES)}). Derived sources "
            f"({','.join(DERIVED_SOURCES)}) are path-stubs only."
        ),
    )
    parser.add_argument(
        "--years",
        type=int,
        default=10,
        metavar="N",
        help="Backfill horizon in years from --end (default: 10).",
    )
    parser.add_argument(
        "--start",
        default=None,
        metavar="YYYY-MM-DD",
        help="Start date (overrides --years).",
    )
    parser.add_argument(
        "--end",
        default=None,
        metavar="YYYY-MM-DD",
        help="End date (default: today UTC).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Cap to first N business days per (ticker, source) — spot testing.",
    )
    parser.add_argument(
        "--out",
        default=CANONICAL_OUT,
        metavar="URI",
        help=f"Output URI. Default: {CANONICAL_OUT} (LOCK-012).",
    )
    parser.add_argument(
        "--max-rps",
        type=float,
        default=5.0,
        metavar="RPS",
        help="ORATS request rate cap. 0 disables. Default: 5.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print the S3 prefixes that would be written and exit — no API / no S3 calls.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        metavar="PATH",
        help="Optional JSON run report path.",
    )
    parser.add_argument(
        "--tier",
        action="append",
        dest="tier",
        choices=[
            "tier_1_broad_etfs",
            "tier_2_spdr_sectors",
            "tier_3_industry_etfs",
            "tier_4_vol_proxies",
            "tier_5_mag7",
            "tier_6_oex_spine",
            "tier_7_high_vol_singles",
            "tier_i1_core_vol",
            "tier_i2_sector_rates",
            "tier_i3_specialty",
        ],
        default=None,
        metavar="TIER",
        help=(
            "Restrict ticker universe to one or more tiers (repeatable). "
            "Choices match the tier keys in universe_v2.yaml. "
            "If omitted, all tiers are used. "
            "Example: --tier tier_1_broad_etfs --tier tier_2_spdr_sectors"
        ),
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        default=False,
    )
    return parser


def _resolve_dates(args: argparse.Namespace) -> tuple[date, date]:
    if args.end is not None:
        end = datetime.strptime(args.end, "%Y-%m-%d").date()
    else:
        end = datetime.now(UTC).date()
    if args.start is not None:
        start = datetime.strptime(args.start, "%Y-%m-%d").date()
    else:
        start = date(end.year - args.years, end.month, 1)
    if end < start:
        raise SystemExit(f"--end ({end}) must be >= --start ({start})")
    return start, end


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(args.verbose)

    universe = load_universe(args.universe)
    # Tier filter narrows the universe before the --ticker override is applied.
    tier_tickers = _apply_tier_filter(args.tier, args.universe)
    if tier_tickers is not None:
        universe = tier_tickers
    tickers = _parse_tickers_filter(args.ticker, universe)
    sources = _parse_sources(args.source)
    start, end = _resolve_dates(args)

    out_uri = args.out
    if not out_uri.endswith("/"):
        out_uri = out_uri + "/"

    is_s3, bucket, prefix_base, local_base = parse_out_uri(out_uri)

    # ---- dry-run: enumerate prefixes and exit -----------------------------
    if args.dry_run:
        if is_s3:
            prefixes = enumerate_prefixes(
                tickers,
                sources,
                prefix_base,
                scheme="s3://",
                bucket=bucket,
            )
        else:
            assert local_base is not None
            prefixes = [
                f"file://{local_base}/historical/{t.upper()}/{s}/" for t in tickers for s in sources
            ]
        for p in prefixes:
            print(p)
        logger.info(
            "dry-run: %d tickers x %d sources = %d prefixes "
            "(11 raw written + 2 derived stubs reserved)",
            len(tickers),
            len(sources),
            len(prefixes),
        )
        return 0

    # ---- live run ---------------------------------------------------------
    s3_client = _get_s3_client() if is_s3 else None
    write_ctx = WriteContext(
        is_s3=is_s3,
        bucket=bucket,
        prefix_base=prefix_base,
        local_base=local_base,
        s3_client=s3_client,
    )

    fetch_fn: FetchFn
    real_sources = [s for s in sources if not get_schema(s).derived]
    if real_sources:
        from optionsr.data.historical._orats_base import resolve_orats_token

        token = resolve_orats_token()

        # Single shared httpx.Client per run — connection pooling eliminates
        # per-partition TCP+TLS handshake overhead (PR-Q.2.2).
        # base_url is required so that _get_with_retry can pass relative
        # endpoint paths (e.g. "hist/cores") without a scheme — omitting it
        # causes httpx.InvalidURL ("missing http:// or https://") (PR-Q.2.3).
        # HTTP/2 is enabled only when the optional h2 package is installed.
        from optionsr.data.historical._orats_base import ORATS_BASE_URL

        try:
            import h2  # noqa: F401  # type: ignore[import-untyped]

            _use_http2 = True
        except ImportError:
            _use_http2 = False
        _http_limits = httpx.Limits(
            max_connections=20,
            max_keepalive_connections=20,
            keepalive_expiry=300.0,
        )
        _http_timeout = httpx.Timeout(connect=30.0, read=60.0, write=30.0, pool=30.0)
        shared_http_client = httpx.Client(
            base_url=ORATS_BASE_URL,
            http2=_use_http2,
            follow_redirects=True,
            limits=_http_limits,
            timeout=_http_timeout,
        )
        fetch_fn = _real_fetcher_factory(token, http_client=shared_http_client)
    else:
        shared_http_client = None

        def _no_fetch(source: str, ticker: str, year: int, month: int) -> pd.DataFrame:
            raise RuntimeError(
                f"unreachable: fetcher called for derived-only run (source={source})"
            )

        fetch_fn = _no_fetch

    limiter = RateLimiter(args.max_rps)

    logger.info(
        "backfill_orats v%s: tickers=%d sources=%d range=%s..%s out=%s " "rps=%.1f limit_days=%s",
        BACKFILL_SCRIPT_VERSION,
        len(tickers),
        len(sources),
        start,
        end,
        out_uri,
        args.max_rps,
        args.limit,
    )

    try:
        report = run_backfill(
            tickers=tickers,
            sources=sources,
            start=start,
            end=end,
            write_ctx=write_ctx,
            rate_limiter=limiter,
            fetch_fn=fetch_fn,
            limit_days=args.limit,
        )
    finally:
        # Close the shared HTTP client so keep-alive connections are released.
        if shared_http_client is not None:
            shared_http_client.close()

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
        logger.info("report written to %s", args.report)

    print(
        f"Backfill complete: ok={report.n_ok} skip={report.n_skip} "
        f"fail={report.n_fail} stub={report.n_stub} "
        f"(tickers={report.n_tickers}, sources={len(sources)})"
    )
    return 0 if report.n_fail == 0 else 1


def make_synthetic_fetcher() -> FetchFn:
    """Public alias for the synthetic fetcher (used by tests)."""
    return _synthetic_fetcher


if __name__ == "__main__":
    sys.exit(main())
