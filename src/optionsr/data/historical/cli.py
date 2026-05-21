"""CLI entry point for historical data backfill (Phase 8 Stage 1 prereq).

Usage:
    # Backfill the LOCK-006 5-vector sources for SPY and VIX (2010-2026)
    # ORATS sources: use optionsrr-orats-569016464204 (LOCK-012)
    python -m optionsr.data.historical backfill SPY VIX \\
        --start 2010-01-01 --end 2026-05-01 \\
        --out s3://optionsrr-orats-569016464204/historical/ \\
        --source orats,orats_gex_real,vix_slope

    # Backfill a single ticker x source
    python -m optionsr.data.historical backfill SPY \\
        --start 2010-01-01 --end 2023-12-31 \\
        --out s3://optionsrr-orats-569016464204/historical/ \\
        --source orats

    # Verify expected parquet files exist and pass basic schema validation
    python -m optionsr.data.historical verify \\
        s3://optionsrr-orats-569016464204/historical/

--source accepts comma-separated values (``orats,orats_gex_real,vix_slope``)
and is repeatable (``--source orats --source orats_gex_real``).
Default when omitted: ``orats,orats_gex_real,vix_slope``.

Deprecated sources (``uw_darkpool``, ``orats_darkpool_proxy``,
``orats_gex_proxy``) are still accepted for backwards compatibility but emit
a DeprecationWarning and a stderr line when invoked.

Progress messages go to stderr.  Final summary (rows fetched, MB written)
goes to stdout.

Bucket conventions (LOCK-012):
  optionsrr-orats-569016464204  — canonical ORATS historical vendor data
  optionsrr-data-569016464204   — other data (IBKR equity bars, non-ORATS)

LOCK references: LOCK-001, LOCK-006, LOCK-007, LOCK-012.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Source definitions
# ---------------------------------------------------------------------------

# Active (non-deprecated) sources — used as the default set for backfill and verify.
DEFAULT_SOURCES = ("orats", "orats_gex_real", "vix_slope")

# Full set including legacy deprecated sources.
ALL_SOURCES = (
    "orats",
    "orats_gex_real",
    "vix_slope",
    "uw_gex",
    "uw_darkpool",
    "orats_darkpool_proxy",
    "orats_gex_proxy",
)

# Sources that are deprecated — emit warning + stderr message when invoked.
DEPRECATED_SOURCES = frozenset(("uw_darkpool", "orats_darkpool_proxy", "orats_gex_proxy"))

EXPECTED_COLUMNS: dict[str, list[str]] = {
    "orats": ["trade_date", "ticker", "close", "iv30d", "iv90d", "iv_pctile1y"],
    "orats_gex_real": [
        "trade_date",
        "ticker",
        "gex_total",
        "gex_call",
        "gex_put",
        "spot_gamma_strike",
    ],
    "vix_slope": ["trade_date", "ticker", "vix_slope", "vx1", "vx2"],
    "uw_gex": ["trade_date", "ticker", "net_gex", "gex_sign", "flip_strike"],
    "uw_darkpool": [
        "trade_date",
        "ticker",
        "dp_volume",
        "dp_buy_volume",
        "dp_sell_volume",
        "dp_imbalance",
        "dp_print_count",
    ],
    "orats_gex_proxy": [
        "trade_date",
        "ticker",
        "gex_total",
        "gex_call",
        "gex_put",
        "spot_gamma_strike",
    ],
    "orats_darkpool_proxy": [
        "trade_date",
        "ticker",
        "block_flow_score",
        "block_call_score",
        "block_put_score",
        "n_unusual_strikes",
    ],
}

# Columns that must not be 100% NaN when --strict-non-nan is passed to verify.
# These are the upstream-data columns whose complete absence indicates a fetch bug
# (e.g. wrong ORATS endpoint, missing API response).
STRICT_NON_NAN_COLUMNS: dict[str, list[str]] = {
    "orats": ["close", "iv30d", "iv90d", "iv_pctile1y"],
    "orats_gex_real": ["gex_total", "gex_call", "gex_put", "spot_gamma_strike"],
    "vix_slope": ["vix_slope"],
}

PARQUET_FILENAME_PATTERN: dict[str, str] = {
    "orats": "orats_cores_summaries_{start}_{end}.parquet",
    "orats_gex_real": "orats_gex_real_{start}_{end}.parquet",
    "vix_slope": "vix_slope_{start}_{end}.parquet",
    "uw_gex": "uw_gex_{start}_{end}.parquet",
    "uw_darkpool": "uw_darkpool_{start}_{end}.parquet",
    "orats_gex_proxy": "orats_gex_proxy_{start}_{end}.parquet",
    "orats_darkpool_proxy": "orats_darkpool_proxy_{start}_{end}.parquet",
}


# ---------------------------------------------------------------------------
# Deprecation helper
# ---------------------------------------------------------------------------


def _warn_deprecated_source(source: str) -> None:
    """Emit DeprecationWarning and a stderr line for a deprecated source."""
    msg = f"--source {source} is deprecated; see docs/handoffs/PR-P_phase8.md PR-P.0.7"
    warnings.warn(msg, DeprecationWarning, stacklevel=4)
    print(f"WARNING: {msg}", file=sys.stderr)


# ---------------------------------------------------------------------------
# --source argument parsing helper (comma-separated or repeatable)
# ---------------------------------------------------------------------------


def _parse_sources(raw: list[str] | None) -> list[str] | None:
    """Expand comma-separated source strings into a flat list.

    ``--source orats,orats_gex_real,vix_slope`` → ["orats", "orats_gex_real", "vix_slope"]
    ``--source orats --source vix_slope`` → ["orats", "vix_slope"]
    None (omitted) → None (caller uses DEFAULT_SOURCES)
    """
    if raw is None:
        return None
    result: list[str] = []
    for item in raw:
        for part in item.split(","):
            part = part.strip()
            if part:
                result.append(part)
    return result or None


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------


def _setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        stream=sys.stderr,
        level=level,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )


# ---------------------------------------------------------------------------
# Backfill subcommand
# ---------------------------------------------------------------------------


def _run_one_fetch(
    source: str,
    ticker: str,
    start: date,
    end: date,
    out_uri: str,
    force_refresh: bool,
) -> dict[str, Any]:
    """Fetch one ticker x source combination.  Returns a result dict."""
    t0 = time.monotonic()
    rows = 0
    error: str | None = None

    # Emit deprecation warning before the import/call for deprecated sources.
    if source in DEPRECATED_SOURCES:
        _warn_deprecated_source(source)

    try:
        if source == "orats":
            from optionsr.data.historical.orats_cores import fetch_orats_cores_summaries

            df = fetch_orats_cores_summaries(
                ticker, start, end, out_uri=out_uri, force_refresh=force_refresh
            )
        elif source == "orats_gex_real":
            from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

            df = fetch_orats_gex_real(
                ticker, start, end, out_uri=out_uri, force_refresh=force_refresh
            )
        elif source == "vix_slope":
            from optionsr.data.historical.vix_slope import fetch_vix_slope

            df = fetch_vix_slope(ticker, start, end, out_uri=out_uri, force_refresh=force_refresh)
        elif source == "uw_gex":
            from optionsr.data.historical.uw_gex import fetch_uw_gex

            df = fetch_uw_gex(ticker, start, end, out_uri=out_uri, force_refresh=force_refresh)
        elif source == "uw_darkpool":
            from optionsr.data.historical.uw_darkpool import fetch_uw_darkpool

            df = fetch_uw_darkpool(ticker, start, end, out_uri=out_uri, force_refresh=force_refresh)
        elif source == "orats_gex_proxy":
            from optionsr.data.historical.orats_gex_proxy import fetch_orats_gex_proxy

            df = fetch_orats_gex_proxy(
                ticker, start, end, out_uri=out_uri, force_refresh=force_refresh
            )
        elif source == "orats_darkpool_proxy":
            from optionsr.data.historical.orats_darkpool_proxy import fetch_orats_darkpool_proxy

            df = fetch_orats_darkpool_proxy(
                ticker, start, end, out_uri=out_uri, force_refresh=force_refresh
            )
        else:
            raise ValueError(f"Unknown source: {source!r}")

        rows = len(df)
        print(
            f"  [OK] {ticker:6s} x {source:22s}: {rows:6d} rows  ({time.monotonic() - t0:.1f}s)",
            file=sys.stderr,
        )
    except Exception as exc:
        error = str(exc)
        print(
            f"  [FAIL] {ticker:6s} x {source:22s}: {exc}",
            file=sys.stderr,
        )

    return {
        "ticker": ticker,
        "source": source,
        "rows": rows,
        "elapsed_s": time.monotonic() - t0,
        "error": error,
    }


def cmd_backfill(args: argparse.Namespace) -> int:
    """Run sources for each ticker, parallel where safe.

    Active default sources (when --source is omitted): orats, orats_gex_real,
    vix_slope.  Deprecated sources (uw_darkpool, orats_darkpool_proxy,
    orats_gex_proxy) are still accepted but emit DeprecationWarning + stderr.
    """
    start = datetime.strptime(args.start, "%Y-%m-%d").date()
    end = datetime.strptime(args.end, "%Y-%m-%d").date()
    out_uri = args.out.rstrip("/") + "/"

    raw_sources = _parse_sources(list(args.source) if args.source else None)
    sources = raw_sources if raw_sources is not None else list(DEFAULT_SOURCES)
    tickers = list(args.tickers)

    print(
        f"Backfill: tickers={tickers} sources={sources} range={start}..{end} out={out_uri}",
        file=sys.stderr,
    )

    tasks: list[tuple[str, str]] = [(ticker, source) for ticker in tickers for source in sources]

    results: list[dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(
                _run_one_fetch,
                source,
                ticker,
                start,
                end,
                out_uri,
                args.force_refresh,
            ): (ticker, source)
            for ticker, source in tasks
        }
        for future in as_completed(futures):
            results.append(future.result())

    # Summary to stdout
    total_rows = sum(r["rows"] for r in results)
    failures = [r for r in results if r["error"] is not None]

    print(f"\nBackfill complete: {total_rows} total rows across {len(tasks)} tasks.")
    if failures:
        print(f"FAILURES ({len(failures)}):")
        for r in failures:
            print(f"  {r['ticker']} x {r['source']}: {r['error']}")
        return 1
    return 0


# ---------------------------------------------------------------------------
# Verify subcommand
# ---------------------------------------------------------------------------


def _verify_s3_prefix(
    prefix: str,
    tickers: list[str],
    start: date,
    end: date,
    sources: list[str],
    *,
    strict_non_nan: bool = False,
) -> list[dict[str, Any]]:
    """Check S3 for each expected parquet file.  Returns per-file results."""
    import io

    import pandas as pd

    try:
        from boto3 import Session  # type: ignore[import-untyped]
    except ImportError:
        print("ERROR: boto3 not installed — cannot verify S3 files.", file=sys.stderr)
        return []

    session = Session(profile_name="optionsrr")
    s3 = session.client("s3", region_name="us-east-1")

    # Parse bucket + prefix_base from s3://bucket/prefix/
    without_scheme = prefix[len("s3://") :]
    bucket, _, prefix_base = without_scheme.partition("/")
    prefix_base = prefix_base.rstrip("/")

    results: list[dict[str, Any]] = []

    for ticker in tickers:
        for source in sources:
            filename = PARQUET_FILENAME_PATTERN[source].format(
                start=start.isoformat(), end=end.isoformat()
            )
            key = f"{prefix_base}/{ticker}/{filename}"

            status: dict[str, Any] = {
                "ticker": ticker,
                "source": source,
                "key": f"s3://{bucket}/{key}",
                "exists": False,
                "rows": 0,
                "columns_ok": False,
                "error": None,
            }

            try:
                resp = s3.get_object(Bucket=bucket, Key=key)
                buf = io.BytesIO(resp["Body"].read())
                df = pd.read_parquet(buf)
                status["exists"] = True
                status["rows"] = len(df)
                expected_cols = set(EXPECTED_COLUMNS[source])
                actual_cols = set(df.columns)
                if expected_cols.issubset(actual_cols):
                    status["columns_ok"] = True
                else:
                    missing = sorted(expected_cols - actual_cols)
                    status["error"] = f"Missing columns: {missing}"
                # --strict-non-nan check
                if strict_non_nan and status["columns_ok"] and source in STRICT_NON_NAN_COLUMNS:
                    for col in STRICT_NON_NAN_COLUMNS[source]:
                        if col in df.columns and df[col].isna().all():
                            uri = f"s3://{bucket}/{key}"
                            msg = (
                                f"strict-non-nan FAIL: column '{col}' is 100% NaN "
                                f"in {uri}"
                            )
                            print(msg, file=sys.stderr)
                            status["error"] = (status["error"] or "") + (
                                f"; strict-non-nan: '{col}' 100% NaN"
                            )
            except Exception as exc:
                status["error"] = str(exc)

            results.append(status)

    return results


def _verify_local_prefix(
    prefix: str,
    tickers: list[str],
    start: date,
    end: date,
    sources: list[str],
    *,
    strict_non_nan: bool = False,
) -> list[dict[str, Any]]:
    """Check local filesystem for each expected parquet file."""
    import pandas as pd

    base = Path(prefix.removeprefix("file://"))
    results: list[dict[str, Any]] = []

    for ticker in tickers:
        for source in sources:
            filename = PARQUET_FILENAME_PATTERN[source].format(
                start=start.isoformat(), end=end.isoformat()
            )
            path = base / "historical" / ticker / filename

            status: dict[str, Any] = {
                "ticker": ticker,
                "source": source,
                "key": str(path),
                "exists": False,
                "rows": 0,
                "columns_ok": False,
                "error": None,
            }

            if path.exists():
                try:
                    df = pd.read_parquet(path)
                    status["exists"] = True
                    status["rows"] = len(df)
                    expected_cols = set(EXPECTED_COLUMNS[source])
                    actual_cols = set(df.columns)
                    if expected_cols.issubset(actual_cols):
                        status["columns_ok"] = True
                    else:
                        missing = sorted(expected_cols - actual_cols)
                        status["error"] = f"Missing columns: {missing}"
                    # --strict-non-nan check
                    if (
                        strict_non_nan
                        and status["columns_ok"]
                        and source in STRICT_NON_NAN_COLUMNS
                    ):
                        for col in STRICT_NON_NAN_COLUMNS[source]:
                            if col in df.columns and df[col].isna().all():
                                msg = (
                                    f"strict-non-nan FAIL: column '{col}' is 100% NaN "
                                    f"in {path}"
                                )
                                print(msg, file=sys.stderr)
                                status["error"] = (status["error"] or "") + (
                                    f"; strict-non-nan: '{col}' 100% NaN"
                                )
                except Exception as exc:
                    status["error"] = str(exc)
            else:
                status["error"] = "File not found"

            results.append(status)

    return results


def cmd_upload(args: argparse.Namespace) -> int:
    """Walk LOCAL_ROOT recursively, upload every *.parquet to S3.

    Skips files already in S3 with a matching Content-Length.
    Fails individual files without aborting the whole run.
    Exit code 0 if no files failed; 1 if any file failed.
    """
    from optionsr.data.historical._orats_base import _get_s3_client

    local_root = Path(args.local_root)
    s3_uri = args.s3_uri.rstrip("/") + "/"

    if not s3_uri.startswith("s3://"):
        print(f"ERROR: S3_URI must start with s3://, got: {s3_uri}", file=sys.stderr)
        return 1

    without_scheme = s3_uri[len("s3://") :]
    bucket, _, prefix = without_scheme.partition("/")
    prefix = prefix.rstrip("/")

    if not local_root.is_dir():
        print(
            f"ERROR: LOCAL_ROOT does not exist or is not a directory: {local_root}", file=sys.stderr
        )
        return 1

    parquet_files = sorted(local_root.rglob("*.parquet"))
    if not parquet_files:
        print(f"No .parquet files found under {local_root}", file=sys.stderr)
        return 0

    print(
        f"Upload: local_root={local_root} → s3://{bucket}/{prefix}/ ({len(parquet_files)} files found)",
        file=sys.stderr,
    )

    try:
        s3 = _get_s3_client()
    except Exception as exc:
        print(f"ERROR: could not create S3 client: {exc}", file=sys.stderr)
        return 1

    n_uploaded = 0
    n_skipped = 0
    n_failed = 0

    for local_file in parquet_files:
        rel = local_file.relative_to(local_root)
        key = f"{prefix}/{rel}" if prefix else str(rel)

        # Check whether S3 already has a matching object by content-length.
        local_size = local_file.stat().st_size
        try:
            head = s3.head_object(Bucket=bucket, Key=key)
            remote_size = head.get("ContentLength", -1)
            if remote_size == local_size:
                print(f"  skipped {key}", file=sys.stderr)
                n_skipped += 1
                continue
            # Size mismatch — re-upload.
        except Exception as exc:
            exc_str = str(exc)
            # botocore wraps 404 as ClientError with code "404" or "NoSuchKey".
            if "404" in exc_str or "NoSuchKey" in exc_str or "Not Found" in exc_str:
                pass  # file does not exist in S3 — proceed to upload
            else:
                print(f"  failed  {key}: head_object error — {exc}", file=sys.stderr)
                n_failed += 1
                continue

        try:
            s3.upload_file(str(local_file), bucket, key)
            print(f"  uploaded {key}", file=sys.stderr)
            n_uploaded += 1
        except Exception as exc:
            print(f"  failed  {key}: {exc}", file=sys.stderr)
            n_failed += 1

    print(
        f"\nUpload complete: {len(parquet_files)} found, "
        f"{n_uploaded} uploaded, {n_skipped} skipped, {n_failed} failed.",
        file=sys.stderr,
    )
    return 0 if n_failed == 0 else 1


def cmd_verify(args: argparse.Namespace) -> int:
    """Verify expected parquet files exist and pass basic schema validation.

    Checks orats, orats_gex_real, vix_slope by default.  Use
    --tickers / --source to narrow the check.

    Exits 0 if all files are present and schema-valid, 1 otherwise.
    """
    prefix = args.s3_prefix.rstrip("/") + "/"
    start = datetime.strptime(args.start, "%Y-%m-%d").date()
    end = datetime.strptime(args.end, "%Y-%m-%d").date()
    tickers = list(args.tickers) if args.tickers else ["SPY", "VIX"]

    raw_sources = _parse_sources(list(args.source) if args.source else None)
    sources = raw_sources if raw_sources is not None else list(DEFAULT_SOURCES)

    is_s3 = prefix.startswith("s3://")

    print(
        f"Verifying {prefix} for tickers={tickers} sources={sources} range={start}..{end}",
        file=sys.stderr,
    )

    strict_non_nan = getattr(args, "strict_non_nan", False)

    if is_s3:
        results = _verify_s3_prefix(
            prefix, tickers, start, end, sources, strict_non_nan=strict_non_nan
        )
    else:
        results = _verify_local_prefix(
            prefix, tickers, start, end, sources, strict_non_nan=strict_non_nan
        )

    all_ok = True
    for r in results:
        ok = r["exists"] and r["columns_ok"] and r["error"] is None
        symbol = "OK  " if ok else "FAIL"
        print(
            f"  [{symbol}] {r['ticker']:6s} x {r['source']:22s}: {r['rows']:6d} rows  {r['key']}",
            file=sys.stderr,
        )
        if r["error"]:
            print(f"         ERROR: {r['error']}", file=sys.stderr)
        if not ok:
            all_ok = False

    total_rows = sum(r["rows"] for r in results)
    n_ok = sum(1 for r in results if r["exists"] and r["columns_ok"])
    print(f"\nVerify: {n_ok}/{len(results)} files OK, {total_rows} total rows.")
    return 0 if all_ok else 1


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m optionsr.data.historical",
        description="Historical data backfill for ORATS + Unusual Whales (Phase 8).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # --- backfill -----------------------------------------------------------
    p_backfill = sub.add_parser(
        "backfill",
        help="Fetch historical data for one or more tickers.",
    )
    p_backfill.add_argument(
        "tickers",
        nargs="+",
        metavar="TICKER",
        help="One or more ticker symbols (e.g. SPY VIX).",
    )
    p_backfill.add_argument(
        "--start",
        required=True,
        metavar="YYYY-MM-DD",
        help="Start date (inclusive).",
    )
    p_backfill.add_argument(
        "--end",
        required=True,
        metavar="YYYY-MM-DD",
        help="End date (inclusive).",
    )
    p_backfill.add_argument(
        "--out",
        default="s3://optionsrr-orats-569016464204/historical/",
        metavar="URI",
        help=(
            "Output URI.  s3://bucket/prefix/ for S3 or file:///path/ for local.  "
            "Default: s3://optionsrr-orats-569016464204/historical/ (LOCK-012)"
        ),
    )
    p_backfill.add_argument(
        "--source",
        choices=list(ALL_SOURCES),
        action="append",
        metavar="SOURCE",
        help=(
            "Source(s) to backfill.  Repeat or use comma-separated values "
            "(e.g. --source orats,orats_gex_real,vix_slope).  "
            f"Default when omitted: {','.join(DEFAULT_SOURCES)}.  "
            "Deprecated sources (uw_darkpool, orats_darkpool_proxy, orats_gex_proxy) "
            "are accepted but emit a DeprecationWarning."
        ),
    )
    p_backfill.add_argument(
        "--force-refresh",
        action="store_true",
        default=False,
        help="Re-fetch from vendor even if a cached parquet exists.",
    )
    p_backfill.add_argument(
        "--workers",
        type=int,
        default=4,
        metavar="N",
        help="Thread pool size (default 4).  Each worker is one ticker x source task.",
    )
    p_backfill.add_argument("--verbose", action="store_true", default=False)

    # --- verify -------------------------------------------------------------
    p_verify = sub.add_parser(
        "verify",
        help="Check that expected parquet files exist and pass schema validation.",
    )
    p_verify.add_argument(
        "s3_prefix",
        metavar="URI",
        help=(
            "Root URI to verify.  E.g. "
            "s3://optionsrr-orats-569016464204/historical/ "
            "or file:///tmp/backfill/"
        ),
    )
    p_verify.add_argument(
        "--start",
        default="2010-01-01",
        metavar="YYYY-MM-DD",
        help="Start date used when building expected filenames (default 2010-01-01).",
    )
    p_verify.add_argument(
        "--end",
        default="2023-12-31",
        metavar="YYYY-MM-DD",
        help="End date used when building expected filenames (default 2023-12-31).",
    )
    p_verify.add_argument(
        "--tickers",
        nargs="+",
        metavar="TICKER",
        help="Tickers to verify (default: SPY VIX).",
    )
    p_verify.add_argument(
        "--source",
        choices=list(ALL_SOURCES),
        action="append",
        metavar="SOURCE",
        help=(
            "Restrict verification to one source.  Repeat or comma-separate.  "
            f"Default when omitted: {','.join(DEFAULT_SOURCES)}."
        ),
    )
    p_verify.add_argument("--verbose", action="store_true", default=False)
    p_verify.add_argument(
        "--strict-non-nan",
        dest="strict_non_nan",
        action="store_true",
        default=False,
        help=(
            "Fail (exit 1) if ANY required column in a parquet is 100%% NaN.  "
            "Required columns per source: "
            "orats -> close, iv30d, iv90d, iv_pctile1y; "
            "orats_gex_real -> gex_total, gex_call, gex_put, spot_gamma_strike; "
            "vix_slope -> vix_slope.  "
            "Default OFF for backwards compatibility."
        ),
    )

    # --- upload -------------------------------------------------------------
    p_upload = sub.add_parser(
        "upload",
        help=(
            "Walk a local directory tree and upload every *.parquet file to S3.  "
            "Skips files already in S3 with matching content-length.  "
            "Use this to recover partial backfills without re-burning API quota."
        ),
    )
    p_upload.add_argument(
        "local_root",
        metavar="LOCAL_ROOT",
        help=(
            "Local directory to walk recursively.  "
            "Typically /tmp/optionsrr-backfill (the staging root used by the "
            "local-first parquet write path)."
        ),
    )
    p_upload.add_argument(
        "s3_uri",
        metavar="S3_URI",
        help=(
            "S3 destination prefix, e.g. s3://optionsrr-data-569016464204/  "
            "Trailing slash is optional and is normalised internally.  "
            "Each file's S3 key is <prefix><rel_path_from_LOCAL_ROOT>."
        ),
    )
    p_upload.add_argument("--verbose", action="store_true", default=False)

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _setup_logging(verbose=getattr(args, "verbose", False))

    if args.command == "backfill":
        return cmd_backfill(args)
    if args.command == "verify":
        return cmd_verify(args)
    if args.command == "upload":
        return cmd_upload(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
