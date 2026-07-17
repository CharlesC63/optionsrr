"""scripts/backfill_massive.py — Massive v2 flat-file backfill driver (LOCK-014 v2).

Sole legal writer to the LOCK-014 carve-out::

    s3://optionsrr-703-research-569016464204/historical/massive/
        indices/{^TICKER}/yyyy=YYYY/mm=MM/{^TICKER}_indices_{YYYY-MM}.parquet
        equities/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_equities_{YYYY-MM}.parquet

Source
------
Massive S3 flat-file bucket (``https://files.massive.com``, bucket ``flatfiles``).
One gzipped CSV per trading day per asset class — no REST rate limits.

Key layout within the Massive bucket::

    us_indices/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz
    us_stocks_sip/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz

Loop pattern
------------
The outer loop iterates ``(asset_class, day)`` cells.  Each downloaded
day-file is filtered to the universe and fanned out into per-ticker monthly
partitions in the LOCK-014 layout.  Rows for the same (ticker, year, month)
accumulate across days; each month partition is written (or skipped if already
clean) at month-rollover or at end-of-run.

Universe
--------
Indices come from ``config/universe_v2.yaml`` ``indices:`` block (via
``optionsr.ingest.orats.universe.load_indices``).  Equities come from the
same yaml's ``tiers:`` block (via ``load_universe``).

ORATS data is unaffected — LOCK-014 is a vendor-prefix carve-out *under*
LOCK-012, not a replacement.

Out of scope
------------
- ORATS work (PR-Q.1 — landed)
- Backfill execution (PR-Q.3, Charles OOB)
- WebSocket / intraday Massive feeds (deferred to v3)

CLI
---
::

    # Dry-run path enumeration for all indices (no S3)
    python scripts/backfill_massive.py --dry-run --asset-class indices

    # Spot-test: one index, one month, idempotent
    python scripts/backfill_massive.py --asset-class indices --ticker '^VIX' \\
        --start 2025-01-01 --end 2025-01-31

    # Full v2 backfill (PR-Q.3 — Charles OOB; ~10-15 min total)
    python scripts/backfill_massive.py --asset-class indices --years 10
    python scripts/backfill_massive.py --asset-class equities --years 10

LOCK references: LOCK-009 v2, LOCK-012, LOCK-014 (v2 amendment).
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import re
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.ingest.massive.manifest import (
    BACKFILL_SCRIPT_VERSION,
    Manifest,
    build_manifest,
    verify_manifest_matches_bytes,
)
from optionsr.ingest.massive.paths import (
    CANONICAL_BUCKET,
    CANONICAL_OUT,
    VENDOR_PREFIX,
    MassivePartition,
    asset_prefix,
    parse_out_uri,
)
from optionsr.ingest.massive.schemas import (
    ASSET_CLASSES,
    SchemaValidationError,
    get_schema,
    validate_dataframe,
)
from optionsr.ingest.orats.universe import load_indices, load_universe

# ---------------------------------------------------------------------------
# Log redaction filter — shared with backfill_orats (PR-Q.2.2)
# Strips secrets from all log records before emission so --verbose mode
# never leaks token=, apiKey=, or aws_secret_access_key= values.
# ---------------------------------------------------------------------------

_REDACT_RE = re.compile(
    r"(token|apiKey|api_key|access[_-]?key|secret[_-]?key|aws[_-]?secret[_-]?access[_-]?key)"
    r"=([^&\s\"']+)",
    re.IGNORECASE,
)


class RedactSecretsFilter(logging.Filter):
    """Logging filter that replaces secret values with ``<redacted>``."""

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


def _install_redaction_filter() -> None:
    """Attach RedactSecretsFilter to all relevant loggers."""
    filt = RedactSecretsFilter()
    for name in ("", "httpx", "httpcore", "botocore", "backfill_orats", "backfill_massive"):
        logging.getLogger(name).addFilter(filt)


logger = logging.getLogger("backfill_massive")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Rate limiter (token bucket — caps S3 GETs/sec, default 10)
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
# S3 helpers — destination bucket (CANONICAL_BUCKET = OPTIONSRR_RESEARCH_BUCKET); lazy boto3 import
# ---------------------------------------------------------------------------


def _get_dest_s3_client() -> Any:
    """Return a boto3 S3 client for the *destination* bucket (CANONICAL_BUCKET)."""
    from boto3 import Session  # type: ignore[import-untyped]

    return Session(profile_name="optionsrr").client("s3", region_name="us-east-1")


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


# ---------------------------------------------------------------------------
# Write back-end abstraction (destination bucket)
# ---------------------------------------------------------------------------


@dataclass
class WriteContext:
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

    def read_bytes(self, part: MassivePartition, *, manifest: bool) -> bytes | None:
        if self.is_s3:
            assert self.s3_client is not None
            key = part.s3_key(self.prefix_base, manifest=manifest)
            return _s3_get_bytes(self.s3_client, self.bucket, key)
        assert self.local_base is not None
        path = part.local_path(self.local_base, manifest=manifest)
        if not path.exists():
            return None
        return path.read_bytes()

    def write_bytes(self, part: MassivePartition, body: bytes, *, manifest: bool) -> None:
        if self.is_s3:
            assert self.s3_client is not None
            key = part.s3_key(self.prefix_base, manifest=manifest)
            _s3_put_bytes(self.s3_client, self.bucket, key, body)
            return
        assert self.local_base is not None
        path = part.local_path(self.local_base, manifest=manifest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    def delete(self, part: MassivePartition, *, manifest: bool) -> None:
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
# Result + report
# ---------------------------------------------------------------------------


@dataclass
class PartitionResult:
    asset_class: str
    ticker: str
    year: int
    month: int
    status: str  # "ok" | "skip" | "fail"
    rows: int = 0
    error: str | None = None
    elapsed_s: float = 0.0


@dataclass
class BackfillReport:
    started_at: str
    finished_at: str = ""
    out: str = ""
    asset_classes: list[str] = field(default_factory=list)
    start: str = ""
    end: str = ""
    n_tickers: int = 0
    n_ok: int = 0
    n_skip: int = 0
    n_fail: int = 0
    results: list[PartitionResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "out": self.out,
            "asset_classes": list(self.asset_classes),
            "start": self.start,
            "end": self.end,
            "n_tickers": self.n_tickers,
            "n_ok": self.n_ok,
            "n_skip": self.n_skip,
            "n_fail": self.n_fail,
            "results": [asdict(r) for r in self.results],
        }


# ---------------------------------------------------------------------------
# Flat-file fetch function type
# ---------------------------------------------------------------------------

# Signature: (asset_class, date) -> DataFrame  [filtered to universe tickers]
DayFetchFn = Callable[[str, date], pd.DataFrame]


# ---------------------------------------------------------------------------
# Per-partition write path (unchanged from PR-Q.2 — only the caller changes)
# ---------------------------------------------------------------------------


def _df_to_parquet_bytes(df: pd.DataFrame, asset_class: str) -> bytes:
    schema = get_schema(asset_class)
    cols = [c for c in schema.dtype_map.keys() if c in df.columns]
    ordered = df[cols] if cols else df
    buf = io.BytesIO()
    ordered.to_parquet(buf, index=False)
    return buf.getvalue()


def _read_existing_manifest(ctx: WriteContext, part: MassivePartition) -> Manifest | None:
    raw = ctx.read_bytes(part, manifest=True)
    if raw is None:
        return None
    try:
        return Manifest.from_json(raw)
    except Exception as exc:
        logger.warning(
            "manifest at %s/%s/%04d-%02d unreadable (%s) — treating as missing",
            part.asset_class,
            part.ticker,
            part.year,
            part.month,
            exc,
        )
        return None


def _is_partition_clean(ctx: WriteContext, part: MassivePartition) -> bool:
    manifest = _read_existing_manifest(ctx, part)
    if manifest is None:
        return False
    parquet_bytes = ctx.read_bytes(part, manifest=False)
    if parquet_bytes is None:
        return False
    return verify_manifest_matches_bytes(manifest, parquet_bytes)


def _write_partition(
    ctx: WriteContext,
    part: MassivePartition,
    df: pd.DataFrame,
    t0: float,
) -> PartitionResult:
    """Validate, serialise, and write one (ticker, year, month) partition."""
    try:
        validate_dataframe(df, part.asset_class)
    except SchemaValidationError as exc:
        logger.error(
            "schema FAIL %s/%s/%04d-%02d: %s",
            part.asset_class,
            part.ticker,
            part.year,
            part.month,
            exc,
        )
        return PartitionResult(
            asset_class=part.asset_class,
            ticker=part.ticker,
            year=part.year,
            month=part.month,
            status="fail",
            error=str(exc),
            rows=len(df),
            elapsed_s=time.monotonic() - t0,
        )

    parquet_bytes = _df_to_parquet_bytes(df, part.asset_class)
    manifest = build_manifest(
        asset_class=part.asset_class,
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
            part.asset_class,
            part.ticker,
            part.year,
            part.month,
            exc,
        )
        ctx.delete(part, manifest=False)
        ctx.delete(part, manifest=True)
        return PartitionResult(
            asset_class=part.asset_class,
            ticker=part.ticker,
            year=part.year,
            month=part.month,
            status="fail",
            error=str(exc),
            rows=len(df),
            elapsed_s=time.monotonic() - t0,
        )

    logger.info(
        "ok %s/%s/%04d-%02d — %d rows",
        part.asset_class,
        part.ticker,
        part.year,
        part.month,
        len(df),
    )
    return PartitionResult(
        asset_class=part.asset_class,
        ticker=part.ticker,
        year=part.year,
        month=part.month,
        status="ok",
        rows=len(df),
        elapsed_s=time.monotonic() - t0,
    )


# ---------------------------------------------------------------------------
# Orchestrator — (asset_class, day) outer loop with monthly fan-out
# ---------------------------------------------------------------------------


def run_backfill(
    tickers: Iterable[str],
    asset_class: str,
    start: date,
    end: date,
    *,
    write_ctx: WriteContext,
    rate_limiter: RateLimiter,
    fetch_fn: DayFetchFn,
    limit_days: int | None = None,
) -> BackfillReport:
    """Iterate (asset_class, day) cells, fan-out to monthly partitions.

    For each trading day in [start, end]:
      1. Check rate limiter (caps S3 GETs/sec against the Massive bucket).
      2. Call ``fetch_fn(asset_class, day)`` — returns a DataFrame filtered
         to the universe (all tickers in one file).
      3. Split by (ticker, year, month) and accumulate into in-memory buffers.
      4. At month-rollover (or end-of-run), flush each (ticker, month) buffer:
         - If the partition already exists and is clean → skip.
         - Otherwise validate, write parquet + manifest, or roll back on error.
    """
    if asset_class not in ASSET_CLASSES:
        raise ValueError(f"unknown asset_class {asset_class!r}; valid: {ASSET_CLASSES}")

    tickers_list = list(tickers)
    tickers_set = set(tickers_list)

    # Enumerate trading days (calendar days; non-trading days yield empty frames)
    all_days: list[date] = []
    cur = start
    while cur <= end:
        all_days.append(cur)
        cur += timedelta(days=1)

    if limit_days is not None and limit_days > 0:
        all_days = all_days[:limit_days]

    report = BackfillReport(
        started_at=_utc_now_iso(),
        out=(
            f"s3://{write_ctx.bucket}/{write_ctx.prefix_base}/"
            if write_ctx.is_s3
            else f"file://{write_ctx.local_base}/"
        ),
        asset_classes=[asset_class],
        start=start.isoformat(),
        end=end.isoformat(),
        n_tickers=len(tickers_list),
    )

    # Accumulator: (ticker, year, month) -> list[DataFrame row slices]
    # We accumulate across days within a month, then flush at month boundary.
    # Key: (ticker, year, month)
    MonthKey = tuple[str, int, int]  # noqa: N806
    monthly_buffers: dict[MonthKey, list[pd.DataFrame]] = defaultdict(list)
    current_month: tuple[int, int] | None = None

    def _flush_month(ym: tuple[int, int], buffers: dict[MonthKey, list[pd.DataFrame]]) -> None:
        """Write all accumulated (ticker) partitions for a given (year, month)."""
        year, month = ym
        # Collect keys for this month
        keys = [(t, y, m) for (t, y, m) in list(buffers.keys()) if y == year and m == month]
        for key in keys:
            ticker, yr, mo = key
            part = MassivePartition(asset_class=asset_class, ticker=ticker, year=yr, month=mo)
            t0 = time.monotonic()

            # Skip if already clean (idempotency)
            if _is_partition_clean(write_ctx, part):
                logger.info(
                    "skip %s/%s/%04d-%02d — manifest+parquet verified",
                    asset_class,
                    ticker,
                    yr,
                    mo,
                )
                report.results.append(
                    PartitionResult(
                        asset_class=asset_class,
                        ticker=ticker,
                        year=yr,
                        month=mo,
                        status="skip",
                        elapsed_s=time.monotonic() - t0,
                    )
                )
                report.n_skip += 1
                del buffers[key]
                continue

            frames = buffers.pop(key)
            if not frames:
                continue
            df = pd.concat(frames, ignore_index=True)
            # Drop duplicate (trade_date, ticker) rows that can occur if a day
            # file was fetched multiple times (shouldn't happen, but defensive).
            df = df.drop_duplicates(subset=["trade_date", "ticker"]).reset_index(drop=True)

            res = _write_partition(write_ctx, part, df, t0)
            report.results.append(res)
            if res.status == "ok":
                report.n_ok += 1
            else:
                report.n_fail += 1

    for day in all_days:
        ym = (day.year, day.month)

        # Flush previous month when month turns over
        if current_month is not None and ym != current_month:
            _flush_month(current_month, monthly_buffers)

        current_month = ym

        # Rate-limit the S3 GET against the Massive flat-files bucket
        rate_limiter.acquire()

        try:
            day_df = fetch_fn(asset_class, day)
        except FileNotFoundError:
            # Non-trading day or data not yet available — silently skip
            logger.debug("no flat file for %s/%s — skipping (non-trading day?)", asset_class, day)
            continue
        except Exception as exc:
            logger.error("fetch FAIL %s/%s: %s", asset_class, day, exc)
            # Record a day-level failure; we cannot attribute to a specific ticker/month yet
            # We log but continue — downstream months are unaffected.
            continue

        if day_df is None or day_df.empty:
            logger.debug("empty frame for %s/%s", asset_class, day)
            continue

        # Filter to requested tickers (fetch_fn may already filter, but be defensive)
        if tickers_set:
            day_df = day_df[day_df["ticker"].isin(tickers_set)]

        if day_df.empty:
            continue

        # Fan out: accumulate each ticker's row(s) into the monthly buffer
        for ticker, ticker_df in day_df.groupby("ticker", sort=False):
            if ticker not in tickers_set:
                continue
            key: MonthKey = (str(ticker), day.year, day.month)
            monthly_buffers[key].append(ticker_df.copy())

    # Flush the final month
    if current_month is not None:
        _flush_month(current_month, monthly_buffers)

    report.finished_at = _utc_now_iso()
    return report


# ---------------------------------------------------------------------------
# Dry-run path enumeration
# ---------------------------------------------------------------------------


def enumerate_prefixes(
    tickers: Iterable[str],
    asset_class: str,
    prefix_base: str,
    *,
    scheme: str = "s3://",
    bucket: str = CANONICAL_BUCKET,
) -> list[str]:
    """Return one prefix per (ticker) for an asset class — used by --dry-run."""
    out: list[str] = []
    full_base = f"{scheme}{bucket}/{prefix_base}" if scheme == "s3://" else prefix_base
    for ticker in tickers:
        out.append(asset_prefix(full_base, asset_class, ticker))
    return out


# ---------------------------------------------------------------------------
# Synthetic fetcher — dry-run / tests (never calls Massive or S3)
# ---------------------------------------------------------------------------


def _synthetic_day_fetch(asset_class: str, d: date) -> pd.DataFrame:
    """Synthetic day-level fetcher for dry-run / tests.

    Returns two rows (two arbitrary tickers) with valid LOCK-014 schema so
    the backfill loop can exercise the full write path without live S3.
    """
    if asset_class not in ASSET_CLASSES:
        raise ValueError(f"_synthetic_day_fetch: unknown asset class {asset_class!r}")
    # Use Monday/Wednesday-only dates to simulate non-trading-day skips
    if d.weekday() >= 5:  # Saturday=5, Sunday=6 — skip weekends
        raise FileNotFoundError(f"weekend non-trading day {d}")

    if asset_class == "indices":
        tickers = ["^VIX", "^SPX"]
        vol = 0
    else:
        tickers = ["SPY", "AAPL"]
        vol = 1_000_000

    return pd.DataFrame(
        {
            "trade_date": [d.isoformat()] * len(tickers),
            "ticker": tickers,
            "open": [100.0] * len(tickers),
            "high": [102.0] * len(tickers),
            "low": [99.0] * len(tickers),
            "close": [101.0] * len(tickers),
            "volume": [vol] * len(tickers),
            "vwap": [float("nan")] * len(tickers),
            "n_trades": [1234] * len(tickers),
        }
    )


def make_synthetic_fetcher() -> DayFetchFn:
    """Public alias for the synthetic day fetcher (used by tests)."""
    return _synthetic_day_fetch


# ---------------------------------------------------------------------------
# Real fetcher factory — wraps pull_day_aggregates with the S3 client
# ---------------------------------------------------------------------------


def _real_fetcher_factory(access_key: str, secret_key: str, tickers_set: set[str]) -> DayFetchFn:
    from optionsr.ingest.massive.pullers import make_massive_s3_client, pull_day_aggregates

    client = make_massive_s3_client(access_key, secret_key)

    def _fetch(asset_class: str, d: date) -> pd.DataFrame:
        return pull_day_aggregates(
            client=client,
            asset_class=asset_class,  # type: ignore[arg-type]
            date=d,
            tickers=tickers_set if tickers_set else None,
        )

    return _fetch


# ---------------------------------------------------------------------------
# Universe resolution
# ---------------------------------------------------------------------------


def _resolve_universe(asset_class: str, universe_path: Path) -> list[str]:
    if asset_class == "indices":
        return load_indices(universe_path)
    return load_universe(universe_path)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_tickers_filter(
    raw: str | None,
    universe: list[str],
) -> list[str]:
    if not raw:
        return universe
    requested = [t.strip() for t in raw.split(",") if t.strip()]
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
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
        datefmt="%H:%M:%S",
    )
    # Install redaction filter AFTER basicConfig so the root handler exists.
    _install_redaction_filter()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python scripts/backfill_massive.py",
        description=(
            "Massive v2 flat-file backfill driver (LOCK-009 v2, LOCK-014 v2). "
            f"Writes to {CANONICAL_OUT}{{indices|equities}}/. "
            "Daily OHLCV only; intraday + WebSocket deferred to v3."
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
        "--asset-class",
        choices=ASSET_CLASSES,
        required=True,
        help="Which Massive block to backfill (indices or equities).",
    )
    parser.add_argument(
        "--ticker",
        default=None,
        metavar="A[,B,...]",
        help="Comma-separated ticker filter (subset of universe).",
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
        help="Cap to first N calendar days (spot testing).",
    )
    parser.add_argument(
        "--out",
        default=CANONICAL_OUT,
        metavar="URI",
        help=f"Output URI. Default: {CANONICAL_OUT} (LOCK-014).",
    )
    parser.add_argument(
        "--max-rps",
        type=float,
        default=10.0,
        metavar="RPS",
        help="Massive S3 GET rate cap (GETs/sec). 0 disables. Default: 10.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print prefixes that would be written and exit — no S3.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        metavar="PATH",
        help="Optional JSON run report path.",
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

    universe = _resolve_universe(args.asset_class, args.universe)
    tickers = _parse_tickers_filter(args.ticker, universe)
    start, end = _resolve_dates(args)

    out_uri = args.out
    if not out_uri.endswith("/"):
        out_uri = out_uri + "/"

    is_s3, bucket, prefix_base, local_base = parse_out_uri(out_uri)

    if args.dry_run:
        if is_s3:
            prefixes = enumerate_prefixes(
                tickers,
                args.asset_class,
                prefix_base,
                scheme="s3://",
                bucket=bucket,
            )
        else:
            assert local_base is not None
            prefixes = [
                f"file://{local_base}/historical/massive/{args.asset_class}/{t}/" for t in tickers
            ]
        for p in prefixes:
            print(p)
        logger.info(
            "dry-run: %d tickers in asset_class=%s = %d prefixes",
            len(tickers),
            args.asset_class,
            len(prefixes),
        )
        return 0

    s3_client = _get_dest_s3_client() if is_s3 else None
    write_ctx = WriteContext(
        is_s3=is_s3,
        bucket=bucket,
        prefix_base=prefix_base,
        local_base=local_base,
        s3_client=s3_client,
    )

    from optionsr.ingest.massive.pullers import resolve_massive_s3_creds

    access_key, secret_key = resolve_massive_s3_creds()
    tickers_set = set(tickers)
    fetch_fn = _real_fetcher_factory(access_key, secret_key, tickers_set)
    limiter = RateLimiter(args.max_rps)

    logger.info(
        "backfill_massive v%s: asset_class=%s tickers=%d range=%s..%s out=%s "
        "rps=%.1f limit_days=%s",
        BACKFILL_SCRIPT_VERSION,
        args.asset_class,
        len(tickers),
        start,
        end,
        out_uri,
        args.max_rps,
        args.limit,
    )

    report = run_backfill(
        tickers=tickers,
        asset_class=args.asset_class,
        start=start,
        end=end,
        write_ctx=write_ctx,
        rate_limiter=limiter,
        fetch_fn=fetch_fn,
        limit_days=args.limit,
    )

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
        logger.info("report written to %s", args.report)

    print(
        f"Backfill complete: ok={report.n_ok} skip={report.n_skip} "
        f"fail={report.n_fail} (tickers={report.n_tickers}, "
        f"asset_class={args.asset_class})"
    )
    return 0 if report.n_fail == 0 else 1


# Re-export so the canonical-bucket guard test can pin the constants.
__all__ = [
    "CANONICAL_BUCKET",
    "CANONICAL_OUT",
    "VENDOR_PREFIX",
    "RateLimiter",
    "WriteContext",
    "main",
    "run_backfill",
    "enumerate_prefixes",
    "make_synthetic_fetcher",
]


if __name__ == "__main__":
    sys.exit(main())
