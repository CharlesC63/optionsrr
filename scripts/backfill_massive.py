"""scripts/backfill_massive.py — Massive v2 backfill driver (Phase 9 PR-Q.2).

Sole legal writer to the LOCK-014 carve-out::

    s3://optionsrr-data-569016464204/historical/massive/
        indices/{^TICKER}/yyyy=YYYY/mm=MM/{^TICKER}_indices_{YYYY-MM}.parquet
        equities/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_equities_{YYYY-MM}.parquet

Universe
--------
Indices come from ``config/universe_v2.yaml`` ``indices:`` block
(reused via ``optionsr.ingest.orats.universe.load_indices`` — the
yaml is shared between the two ingest packages). Equities come from
the same yaml's ``tiers:`` block (``load_universe``).

ORATS data is unaffected by this driver — LOCK-014 is a vendor-prefix
carve-out *under* LOCK-012, not a replacement.

Out of scope
------------
- ORATS work (PR-Q.1 — landed)
- Backfill execution (PR-Q.3, Charles OOB)
- WebSocket / intraday Massive feeds (deferred to v3)

CLI
---
::

    # Dry-run path enumeration for all indices (no API / no S3)
    python scripts/backfill_massive.py --dry-run --asset-class indices

    # Spot-test: one index, one month, idempotent
    python scripts/backfill_massive.py --asset-class indices --ticker '^VIX' --limit 1

    # Full v2 backfill (PR-Q.3 — Charles OOB; ~5 min indices, longer equities)
    python scripts/backfill_massive.py --asset-class indices --years 10
    python scripts/backfill_massive.py --asset-class equities --years 10

LOCK references: LOCK-009 v2, LOCK-012, LOCK-014.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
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
    iter_months,
    parse_out_uri,
)
from optionsr.ingest.massive.schemas import (
    ASSET_CLASSES,
    SchemaValidationError,
    get_schema,
    validate_dataframe,
)
from optionsr.ingest.orats.universe import load_indices, load_universe

logger = logging.getLogger("backfill_massive")


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Rate limiter (token bucket — same shape as PR-Q.1)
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

    def write_bytes(
        self, part: MassivePartition, body: bytes, *, manifest: bool
    ) -> None:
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
# Fetcher dispatch
# ---------------------------------------------------------------------------

FetchFn = Callable[[str, str, int, int], pd.DataFrame]


def _real_fetcher_factory(token: str) -> FetchFn:
    from optionsr.ingest.massive.pullers import fetch_month

    def _fetch(asset_class: str, ticker: str, year: int, month: int) -> pd.DataFrame:
        return fetch_month(asset_class, ticker, year, month, token=token)

    return _fetch


def _synthetic_fetcher(
    asset_class: str, ticker: str, year: int, month: int
) -> pd.DataFrame:
    """Dry-run / test fetcher — never calls Massive or S3."""
    if asset_class not in ASSET_CLASSES:
        raise ValueError(f"_synthetic_fetcher: unknown asset class {asset_class!r}")

    day_a = date(year, month, 1).isoformat()
    day_b = date(year, month, 15).isoformat()
    volume_a, volume_b = (0, 0) if asset_class == "indices" else (1_000_000, 1_100_000)
    return pd.DataFrame(
        {
            "trade_date": [day_a, day_b],
            "ticker": [ticker, ticker],
            "open": [100.0, 101.0],
            "high": [102.0, 103.0],
            "low": [99.0, 100.5],
            "close": [101.0, 102.0],
            "volume": [volume_a, volume_b],
            "vwap": [100.5, 101.5],
            "n_trades": [1234, 1345],
        }
    )


# ---------------------------------------------------------------------------
# Per-partition write path
# ---------------------------------------------------------------------------


def _df_to_parquet_bytes(df: pd.DataFrame, asset_class: str) -> bytes:
    schema = get_schema(asset_class)
    cols = [c for c in schema.dtype_map.keys() if c in df.columns]
    ordered = df[cols] if cols else df
    buf = io.BytesIO()
    ordered.to_parquet(buf, index=False)
    return buf.getvalue()


def _read_existing_manifest(
    ctx: WriteContext, part: MassivePartition
) -> Manifest | None:
    raw = ctx.read_bytes(part, manifest=True)
    if raw is None:
        return None
    try:
        return Manifest.from_json(raw)
    except Exception as exc:
        logger.warning(
            "manifest at %s/%s/%s/%04d-%02d unreadable (%s) — treating as missing",
            part.asset_class,
            part.ticker,
            "manifest",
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


def _process_partition(
    ctx: WriteContext,
    part: MassivePartition,
    fetch_fn: FetchFn,
    limiter: RateLimiter,
) -> PartitionResult:
    t0 = time.monotonic()

    if _is_partition_clean(ctx, part):
        logger.info(
            "skip %s/%s/%04d-%02d — manifest+parquet verified",
            part.asset_class,
            part.ticker,
            part.year,
            part.month,
        )
        return PartitionResult(
            asset_class=part.asset_class,
            ticker=part.ticker,
            year=part.year,
            month=part.month,
            status="skip",
            elapsed_s=time.monotonic() - t0,
        )

    limiter.acquire()

    try:
        df = fetch_fn(part.asset_class, part.ticker, part.year, part.month)
    except Exception as exc:
        logger.error(
            "fetch FAIL %s/%s/%04d-%02d: %s",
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
            elapsed_s=time.monotonic() - t0,
        )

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
# Orchestrator
# ---------------------------------------------------------------------------


def run_backfill(
    tickers: Iterable[str],
    asset_class: str,
    start: date,
    end: date,
    *,
    write_ctx: WriteContext,
    rate_limiter: RateLimiter,
    fetch_fn: FetchFn,
    limit_days: int | None = None,
) -> BackfillReport:
    """Iterate (ticker, month) for one asset class and delegate per partition."""
    if asset_class not in ASSET_CLASSES:
        raise ValueError(
            f"unknown asset_class {asset_class!r}; valid: {ASSET_CLASSES}"
        )

    tickers_list = list(tickers)
    months = iter_months(start, end)

    if limit_days is not None and limit_days > 0:
        n_months = max(1, (limit_days + 20) // 21)
        months = months[:n_months]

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

    for ticker in tickers_list:
        for year, month in months:
            part = MassivePartition(
                asset_class=asset_class, ticker=ticker, year=year, month=month
            )
            res = _process_partition(write_ctx, part, fetch_fn, rate_limiter)
            report.results.append(res)
            if res.status == "ok":
                report.n_ok += 1
            elif res.status == "skip":
                report.n_skip += 1
            else:
                report.n_fail += 1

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
    full_base = (
        f"{scheme}{bucket}/{prefix_base}" if scheme == "s3://" else prefix_base
    )
    for ticker in tickers:
        out.append(asset_prefix(full_base, asset_class, ticker))
    return out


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
    # Indices use the literal ``^`` prefix and case matters; equities
    # are uppercased universally.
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python scripts/backfill_massive.py",
        description=(
            "Massive v2 backfill driver (LOCK-009 v2, LOCK-014). Writes to "
            f"{CANONICAL_OUT}{{indices|equities}}/. Daily OHLCV only; "
            "intraday + WebSocket deferred to v3."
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
        help="Cap to first N business days per ticker (spot testing).",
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
        default=5.0,
        metavar="RPS",
        help="Massive request rate cap. 0 disables. Default: 5.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print prefixes that would be written and exit — no API / no S3.",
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
                f"file://{local_base}/historical/massive/{args.asset_class}/{t}/"
                for t in tickers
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

    s3_client = _get_s3_client() if is_s3 else None
    write_ctx = WriteContext(
        is_s3=is_s3,
        bucket=bucket,
        prefix_base=prefix_base,
        local_base=local_base,
        s3_client=s3_client,
    )

    from optionsr.ingest.massive.pullers import resolve_massive_token

    token = resolve_massive_token()
    fetch_fn = _real_fetcher_factory(token)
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


def make_synthetic_fetcher() -> FetchFn:
    """Public alias for the synthetic fetcher (used by tests)."""
    return _synthetic_fetcher


# Re-export so the canonical-bucket guard test can pin the constant.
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
