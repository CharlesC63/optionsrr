"""scripts/backfill_orats.py — ORATS historical backfill driver for the
Phase 9 Sleeve A 34-ticker gap (PR-Q.0.2).

Purpose
-------
Land the LOCK-006 5-vector ORATS sources (``orats``, ``orats_gex_real``,
``vix_slope``) for the 34 LOCK-009 tickers that are not yet present in the
canonical bucket ``s3://optionsrr-orats-569016464204/historical/``
(LOCK-012).  Existing partitions are skipped so the driver is safe to re-run
after a partial failure / transient.

This is the **only** sanctioned writer for the LOCK-012 canonical bucket
during the Phase 9 backfill.  Lead-Infra runs this out-of-band with their
AWS + ORATS credentials; the script itself is wired to fail fast on the same
strict-non-nan gate Phase 8 P.0 used so a partial write can never silently
poison the universe.

Design
------
Single-process driver that, for each (ticker, source) pair:

  1. **Resume check**  — HEAD the expected S3 key.  If the partition exists,
     log "skip" and move on.  No ORATS quota burned on already-landed cells.
  2. **Rate-limited fetch**  — call the existing
     ``optionsr.data.historical`` fetcher (``fetch_orats_cores_summaries`` /
     ``fetch_orats_gex_real`` / ``fetch_vix_slope``) through a top-level
     token-bucket limiter so the driver respects the ``--max-rps`` cap on
     vendor calls.  The fetcher's own 429 / 5xx exponential back-off
     (``_get_with_retry``) continues to handle bursty vendor failures.
  3. **Strict-non-nan verify**  — once the fetcher returns, every column in
     ``STRICT_NON_NAN_COLUMNS`` for that source is asserted to have at least
     one non-NaN value.  100%-NaN ⇒ FAIL.  The bad partition is rolled back
     (S3 DELETE) so the canonical bucket never holds a broken cell.
  4. **Summary**  — per-ticker outcomes are tallied into ``--report``; the
     script's exit code is non-zero if any partition failed.

``--dry-run`` mode short-circuits steps 1-3 against a deterministic local
fixture (no boto3, no httpx, no AWS profile).  CI exercises only this path
so the full driver is covered without vendor credentials.

CLI
---
::

    # Production (out-of-band, with creds; resume-safe)
    python scripts/backfill_orats.py \\
        --manifest config/backfill_orats_phase9.txt \\
        --start 2010-01-01 --end 2026-05-01 \\
        --out s3://optionsrr-orats-569016464204/historical/ \\
        --sources orats,orats_gex_real,vix_slope \\
        --max-rps 5 \\
        --report optionsr_logs/backfill_orats_phase9_report.json

    # CI dry-run (no real ORATS / S3 calls)
    python scripts/backfill_orats.py \\
        --manifest tests/data/historical/fixtures/dry_run_manifest.txt \\
        --start 2023-01-03 --end 2023-01-06 \\
        --out file:///tmp/orats-dry-run/ \\
        --dry-run

LOCK references: LOCK-006, LOCK-007, LOCK-009, LOCK-011, LOCK-012.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger("backfill_orats")


def _utc_now_iso() -> str:
    """Timezone-aware UTC timestamp formatted as ``...Z`` for report JSON."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Bucket + source constants (must match
# src/optionsr/data/historical/cli.py — LOCK-012)
# ---------------------------------------------------------------------------

CANONICAL_BUCKET = "optionsrr-orats-569016464204"
CANONICAL_OUT = f"s3://{CANONICAL_BUCKET}/historical/"

DEFAULT_SOURCES: tuple[str, ...] = ("orats", "orats_gex_real", "vix_slope")

# Required-non-nan columns per source (mirrors cli.STRICT_NON_NAN_COLUMNS).
STRICT_NON_NAN_COLUMNS: dict[str, list[str]] = {
    "orats": ["close", "iv30d", "iv90d", "iv_pctile1y"],
    "orats_gex_real": ["gex_total", "gex_call", "gex_put", "spot_gamma_strike"],
    "vix_slope": ["vix_slope"],
}

# Parquet filename pattern per source (mirrors cli.PARQUET_FILENAME_PATTERN).
PARQUET_FILENAME_PATTERN: dict[str, str] = {
    "orats": "orats_cores_summaries_{start}_{end}.parquet",
    "orats_gex_real": "orats_gex_real_{start}_{end}.parquet",
    "vix_slope": "vix_slope_{start}_{end}.parquet",
}


# ---------------------------------------------------------------------------
# Manifest loader
# ---------------------------------------------------------------------------


def load_manifest(path: Path) -> list[str]:
    """Read a ticker manifest.  One ticker per line; ``#`` and blank lines ignored.

    Tickers are uppercased and de-duplicated while preserving first-seen
    order so the backfill log is deterministic.
    """
    if not path.exists():
        raise FileNotFoundError(f"Manifest not found: {path}")
    seen: set[str] = set()
    out: list[str] = []
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        ticker = line.upper()
        if ticker in seen:
            continue
        seen.add(ticker)
        out.append(ticker)
    if not out:
        raise ValueError(f"Manifest {path} contains no tickers")
    return out


# ---------------------------------------------------------------------------
# Token-bucket rate-limiter
# ---------------------------------------------------------------------------


class RateLimiter:
    """Simple monotonic-clock token bucket.

    ``acquire()`` blocks the caller until at least ``1/rps`` seconds have
    elapsed since the previous successful acquire.  ``rps <= 0`` disables the
    limiter (acquire is a no-op).

    The limiter is intentionally single-threaded — the driver runs tickers
    serially, so contention is not a concern and a lock would only add
    overhead.  ``sleep_fn`` and ``time_fn`` are injectable for tests.
    """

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
# Strict-non-nan verifier
# ---------------------------------------------------------------------------


class StrictNonNanError(RuntimeError):
    """Raised when a partition fails the LOCK-006 strict-non-nan gate."""


def verify_strict_non_nan(df: pd.DataFrame, source: str) -> None:
    """Assert that every required column for ``source`` has ≥1 non-NaN value.

    Mirrors the Phase 8 P.0 verify gate (cli.cmd_verify --strict-non-nan)
    but raises rather than returning an exit code so the driver can roll the
    partition back before the caller observes a written-but-broken cell.
    """
    required = STRICT_NON_NAN_COLUMNS.get(source)
    if not required:
        return
    if df.empty:
        raise StrictNonNanError(f"strict-non-nan FAIL ({source}): DataFrame is empty (zero rows)")
    fails: list[str] = []
    for col in required:
        if col not in df.columns:
            fails.append(f"missing column '{col}'")
            continue
        if df[col].isna().all():
            fails.append(f"column '{col}' is 100% NaN")
    if fails:
        raise StrictNonNanError(f"strict-non-nan FAIL ({source}): " + "; ".join(fails))


# ---------------------------------------------------------------------------
# Partition-key helpers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Partition:
    ticker: str
    source: str
    start: date
    end: date

    def filename(self) -> str:
        return PARQUET_FILENAME_PATTERN[self.source].format(
            start=self.start.isoformat(),
            end=self.end.isoformat(),
        )

    def s3_key(self, prefix_base: str) -> str:
        """S3 key under ``s3://<bucket>/<prefix_base>/{ticker}/<filename>``."""
        return f"{prefix_base.rstrip('/')}/{self.ticker}/{self.filename()}"

    def local_path(self, base: Path) -> Path:
        return base / "historical" / self.ticker / self.filename()


def parse_out_uri(out_uri: str) -> tuple[bool, str, str, Path | None]:
    """Re-implementation of optionsr.data.historical._orats_base.parse_out_uri.

    Duplicated here so the driver does not depend on internal module APIs
    (``_orats_base`` is a private module name).
    """
    if out_uri.startswith("s3://"):
        without_scheme = out_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        return True, bucket, prefix.rstrip("/"), None
    return False, "", "", Path(out_uri.removeprefix("file://"))


# ---------------------------------------------------------------------------
# S3 client (lazy)
# ---------------------------------------------------------------------------


def _get_s3_client() -> Any:
    """Return a boto3 S3 client built from the ``optionsrr`` profile.

    Imported lazily so unit tests don't drag boto3 into the import graph.
    """
    from boto3 import Session  # type: ignore[import-untyped]

    return Session(profile_name="optionsrr").client("s3", region_name="us-east-1")


def partition_exists_s3(s3: Any, bucket: str, key: str) -> bool:
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except Exception as exc:
        if "404" in str(exc) or "NoSuchKey" in str(exc) or "Not Found" in str(exc):
            return False
        raise


def delete_partition_s3(s3: Any, bucket: str, key: str) -> None:
    s3.delete_object(Bucket=bucket, Key=key)


# ---------------------------------------------------------------------------
# Fetcher dispatch
# ---------------------------------------------------------------------------


def _real_fetch(
    source: str,
    ticker: str,
    start: date,
    end: date,
    out_uri: str,
) -> pd.DataFrame:
    """Dispatch to the existing production fetcher for ``source``.

    The fetcher is responsible for writing the parquet to ``out_uri``; we
    re-verify the returned DataFrame after the write and roll back on
    strict-non-nan failure.
    """
    if source == "orats":
        from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

        return fetch_orats_cores_summaries(ticker, start, end, out_uri=out_uri)
    if source == "orats_gex_real":
        from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

        return fetch_orats_gex_real(ticker, start, end, out_uri=out_uri)
    if source == "vix_slope":
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        return fetch_vix_slope(ticker, start, end, out_uri=out_uri)
    raise ValueError(f"Unknown source: {source!r}")


def _synthetic_fetch(
    source: str,
    ticker: str,
    start: date,
    end: date,
    out_uri: str,
) -> pd.DataFrame:
    """Dry-run fetcher.  Synthesises a tiny non-NaN DataFrame and writes
    a parquet at the local out_uri so the rest of the driver (verify gate,
    skip-if-present check on re-run) sees realistic inputs.

    Must NEVER call ORATS or S3.  Used by the integration test in CI.
    """
    is_s3, _, _, local_base = parse_out_uri(out_uri)
    if is_s3:
        raise RuntimeError("Dry-run cannot target s3://; pass file:///tmp/... or similar")
    assert local_base is not None
    days = max((end - start).days + 1, 1)
    n = min(days, 4)
    base_idx = list(range(n))
    if source == "orats":
        df = pd.DataFrame(
            {
                "trade_date": [(start.toordinal() + i) for i in base_idx],
                "ticker": [ticker] * n,
                "close": [380.0 + i for i in base_idx],
                "iv30d": [0.21 + 0.001 * i for i in base_idx],
                "iv90d": [0.23 + 0.001 * i for i in base_idx],
                "iv_pctile1y": [0.72 - 0.01 * i for i in base_idx],
            }
        )
    elif source == "orats_gex_real":
        df = pd.DataFrame(
            {
                "trade_date": [(start.toordinal() + i) for i in base_idx],
                "ticker": [ticker] * n,
                "gex_total": [1e9 + i * 1e7 for i in base_idx],
                "gex_call": [6e8 + i * 1e7 for i in base_idx],
                "gex_put": [-4e8 + i * 1e6 for i in base_idx],
                "spot_gamma_strike": [380.0 + i for i in base_idx],
            }
        )
    elif source == "vix_slope":
        df = pd.DataFrame(
            {
                "trade_date": [(start.toordinal() + i) for i in base_idx],
                "ticker": [ticker] * n,
                "vix_slope": [0.11 + 0.01 * i for i in base_idx],
                "vx1": [0.21] * n,
                "vx2": [0.23] * n,
            }
        )
    else:
        raise ValueError(f"Unknown source: {source!r}")

    df["trade_date"] = df["trade_date"].apply(lambda o: date.fromordinal(int(o)).isoformat())
    part = Partition(ticker=ticker, source=source, start=start, end=end)
    path = part.local_path(local_base)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return df


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


@dataclass
class PartitionResult:
    ticker: str
    source: str
    status: str  # "ok" | "skip" | "fail"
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
            "results": [
                {
                    "ticker": r.ticker,
                    "source": r.source,
                    "status": r.status,
                    "rows": r.rows,
                    "error": r.error,
                    "elapsed_s": round(r.elapsed_s, 3),
                }
                for r in self.results
            ],
        }


def _local_partition_exists(out_uri: str, part: Partition) -> bool:
    _, _, _, local_base = parse_out_uri(out_uri)
    assert local_base is not None
    return part.local_path(local_base).exists()


def run_backfill(
    tickers: Iterable[str],
    sources: Iterable[str],
    start: date,
    end: date,
    out_uri: str,
    *,
    rate_limiter: RateLimiter,
    dry_run: bool = False,
    s3_client: Any | None = None,
    fetch_fn: Callable[..., pd.DataFrame] | None = None,
) -> BackfillReport:
    """Run the backfill orchestration.

    ``fetch_fn`` overrides the dispatcher.  Tests inject a stub; production
    leaves it None so the script picks ``_real_fetch`` (or ``_synthetic_fetch``
    under --dry-run).
    """
    is_s3, bucket, prefix_base, _ = parse_out_uri(out_uri)
    if dry_run and is_s3:
        raise RuntimeError("--dry-run requires a file:// out URI, got " + out_uri)

    if fetch_fn is None:
        fetch_fn = _synthetic_fetch if dry_run else _real_fetch

    s3 = s3_client
    if is_s3 and not dry_run and s3 is None:
        s3 = _get_s3_client()

    sources_list = list(sources)
    tickers_list = list(tickers)
    report = BackfillReport(
        started_at=_utc_now_iso(),
        out=out_uri,
        sources=sources_list,
        start=start.isoformat(),
        end=end.isoformat(),
        n_tickers=len(tickers_list),
    )

    for ticker in tickers_list:
        for source in sources_list:
            part = Partition(ticker=ticker, source=source, start=start, end=end)
            t0 = time.monotonic()

            # Resume / skip-if-present
            already = False
            if is_s3 and s3 is not None:
                already = partition_exists_s3(s3, bucket, part.s3_key(prefix_base))
            elif not is_s3:
                already = _local_partition_exists(out_uri, part)

            if already:
                logger.info("skip %s x %s — partition already present", ticker, source)
                report.results.append(
                    PartitionResult(
                        ticker=ticker,
                        source=source,
                        status="skip",
                        elapsed_s=time.monotonic() - t0,
                    )
                )
                report.n_skip += 1
                continue

            # Rate-limited fetch
            rate_limiter.acquire()
            try:
                df = fetch_fn(source, ticker, start, end, out_uri)
            except Exception as exc:
                logger.error("FAIL %s x %s: %s", ticker, source, exc)
                report.results.append(
                    PartitionResult(
                        ticker=ticker,
                        source=source,
                        status="fail",
                        error=str(exc),
                        elapsed_s=time.monotonic() - t0,
                    )
                )
                report.n_fail += 1
                continue

            # Strict-non-nan gate
            try:
                verify_strict_non_nan(df, source)
            except StrictNonNanError as exc:
                logger.error("rollback %s x %s — %s", ticker, source, exc)
                # Roll back the just-written partition so the canonical
                # bucket never holds a broken cell.
                if is_s3 and s3 is not None:
                    try:
                        delete_partition_s3(s3, bucket, part.s3_key(prefix_base))
                    except Exception as del_exc:
                        logger.error(
                            "rollback DELETE failed for %s x %s: %s",
                            ticker,
                            source,
                            del_exc,
                        )
                report.results.append(
                    PartitionResult(
                        ticker=ticker,
                        source=source,
                        status="fail",
                        error=str(exc),
                        rows=len(df),
                        elapsed_s=time.monotonic() - t0,
                    )
                )
                report.n_fail += 1
                continue

            logger.info("ok %s x %s — %d rows", ticker, source, len(df))
            report.results.append(
                PartitionResult(
                    ticker=ticker,
                    source=source,
                    status="ok",
                    rows=len(df),
                    elapsed_s=time.monotonic() - t0,
                )
            )
            report.n_ok += 1

    report.finished_at = _utc_now_iso()
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_sources(raw: str | None) -> list[str]:
    if not raw:
        return list(DEFAULT_SOURCES)
    out: list[str] = []
    for item in raw.split(","):
        s = item.strip()
        if not s:
            continue
        if s not in PARQUET_FILENAME_PATTERN:
            raise SystemExit(f"unknown source {s!r}; valid: {sorted(PARQUET_FILENAME_PATTERN)}")
        out.append(s)
    return out or list(DEFAULT_SOURCES)


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python scripts/backfill_orats.py",
        description=(
            "Resume-safe ORATS historical backfill driver for the Phase 9 "
            "34-ticker gap.  Writes to the LOCK-012 canonical bucket "
            f"({CANONICAL_OUT})."
        ),
    )
    parser.add_argument(
        "--manifest",
        required=True,
        type=Path,
        metavar="PATH",
        help="Ticker manifest (one ticker per line; # comments allowed).",
    )
    parser.add_argument(
        "--start",
        required=True,
        metavar="YYYY-MM-DD",
        help="Start date (inclusive).",
    )
    parser.add_argument(
        "--end",
        required=True,
        metavar="YYYY-MM-DD",
        help="End date (inclusive).",
    )
    parser.add_argument(
        "--out",
        default=CANONICAL_OUT,
        metavar="URI",
        help=(
            "Output URI (s3://bucket/prefix/ or file:///path/).  "
            f"Default: {CANONICAL_OUT} (LOCK-012)."
        ),
    )
    parser.add_argument(
        "--sources",
        default=",".join(DEFAULT_SOURCES),
        metavar="A,B,C",
        help=(
            "Comma-separated sources to backfill.  "
            f"Default: {','.join(DEFAULT_SOURCES)}.  "
            f"Valid: {','.join(sorted(PARQUET_FILENAME_PATTERN))}."
        ),
    )
    parser.add_argument(
        "--max-rps",
        type=float,
        default=5.0,
        metavar="RPS",
        help=(
            "Top-level ORATS request rate cap.  Tokens are consumed once per "
            "(ticker, source) fetch.  Set to 0 to disable.  Default: 5."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help=(
            "Do not call ORATS or S3.  Use synthetic local fixtures and a "
            "file:// out URI.  Required for CI."
        ),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        metavar="PATH",
        help="Optional JSON report path.",
    )
    parser.add_argument("--verbose", action="store_true", default=False)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(args.verbose)

    tickers = load_manifest(args.manifest)
    sources = _parse_sources(args.sources)
    start = datetime.strptime(args.start, "%Y-%m-%d").date()
    end = datetime.strptime(args.end, "%Y-%m-%d").date()
    if end < start:
        raise SystemExit(f"--end ({end}) must be >= --start ({start})")

    out_uri = args.out.rstrip("/") + "/"
    is_s3, _, _, _ = parse_out_uri(out_uri)
    if args.dry_run and is_s3:
        raise SystemExit("--dry-run requires a file:// out URI")

    limiter = RateLimiter(args.max_rps)
    logger.info(
        "backfill_orats: tickers=%d sources=%s range=%s..%s out=%s rps=%.1f dry_run=%s",
        len(tickers),
        sources,
        start,
        end,
        out_uri,
        args.max_rps,
        args.dry_run,
    )

    report = run_backfill(
        tickers=tickers,
        sources=sources,
        start=start,
        end=end,
        out_uri=out_uri,
        rate_limiter=limiter,
        dry_run=args.dry_run,
    )

    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report.to_dict(), indent=2) + "\n")
        logger.info("report written to %s", args.report)

    print(
        f"Backfill complete: ok={report.n_ok} skip={report.n_skip} fail={report.n_fail} "
        f"(tickers={report.n_tickers}, sources={','.join(sources)})"
    )
    return 0 if report.n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
