"""Derive ``iv_surface`` SCHEMA v2 partitions from LOCAL mirrors (LOCK-048 am-002 A1).

Driver for :mod:`optionsr.ingest.orats.iv_surface_v2`. Estimators, NaN
boundaries and acceptance criteria are pinned by
``optionsr_logs/build_2026_07_10/IV_SURFACE_V2_SPEC.md`` (C-0-style pin,
authored BEFORE any v2 partition write).

Inputs are LOCAL ONLY (ingress doctrine unchanged from v1): the transcoded
strikes lake cache, the raw SMV zip mirror (vendor financing fields, staged
once via ``--stage-financing``), and the local Massive bars mirror (rv_21d +
the dollar-volume normalizer; corpactions tables must be mirrored alongside
for the adjusted closes). Absent inputs degrade columns to NaN and are caught
by the §6 coverage floors (V2-E1/E2) — never fetched. S3 spend is publish
PUTs, charged against an S3Budget capped at the am-002 Condition 2 ceilings
(am-003: 4M requests / 30 GB decimal), enforced in code before anything runs.

Stage the financing tables once (pure local, zero network):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface_v2.py \
        --start-month 2007-01 --end-month 2026-06 --stage-financing

Run the validation harness FIRST (fail = stop, publish nothing):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface_v2.py \
        --start-month 2007-01 --end-month 2026-06 --validate-only

Reconcile orphans from an aborted publish run BEFORE resuming (record repair
only — sidecar-verified coverage rows; no derivation, no partition PUTs):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface_v2.py \
        --start-month 2007-01 --end-month 2026-06 \
        --budget-requests 4000000 --budget-gb 30 --reconcile-orphans

Publish (validation always re-runs in-process first; version bump explicit;
add --no-local-mirror to skip the local-mirror copies — the APFS os.replace
cost dominated the 2026-07-17 run — while --lake-cache keeps serving reads):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface_v2.py \
        --start-month 2007-01 --end-month 2026-06 \
        --budget-requests 4000000 --budget-gb 30 --derivation-version 3
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import sys
from pathlib import Path

import pandas as pd

from optionsr.ingest.orats.iv_surface import STRIKES_READ_COLUMNS, derive_month_frame
from optionsr.ingest.orats.iv_surface_v2 import (
    MIN_DERIVATION_VERSION_V2,
    STRIKES_READ_COLUMNS_V2,
    Am002BudgetCeilingError,
    assemble_financing_month,
    derive_month_frame_v2,
    discover_local_smv_zips,
    enforce_am002_budget_ceiling,
    reconcile_orphans,
    run_derivation_v2,
    stage_financing_month,
)
from optionsr.ingest.orats.iv_surface_v2_validation import run_validation_v2
from optionsr.ingest.orats.paths import MonthPartition, iter_months
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

LOGGER = logging.getLogger("derive_iv_surface_v2")

DEFAULT_STAGING = Path("data/cache/iv_surface_v2_staging")
DEFAULT_LAKE_CACHE = Path("data/cache/orats_lake")
DEFAULT_FINANCING_ROOT = Path("data/cache/iv_surface_v2_financing")
DEFAULT_SMV_MIRROR = Path("data/cache/orats_smv_strikes")
DEFAULT_BARS_MIRROR = Path("data/cache/massive_bars")
DEFAULT_VALIDATION_JSON = Path("optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json")

#: V2-F1 pin (spec §6): a golden trade date counts as "moved" by the O-0b
#: masking when the v2 and unmasked-v1 ``atm_iv_30d`` differ by more than
#: this, with NaN-vs-finite counting as moved and NaN-vs-NaN as not moved.
MASKING_DRIFT_TOLERANCE = 0.005


def _parse_month(s: str) -> tuple[int, int]:
    y, m = s.split("-")
    return int(y), int(m)


def _month_end(ym: tuple[int, int]) -> dt.date:
    y, m = ym
    return (dt.date(y + 1, 1, 1) if m == 12 else dt.date(y, m + 1, 1)) - dt.timedelta(days=1)


def _bars_loader_factory(bars_mirror: Path, end: dt.date):
    """Local-only adjusted-bars loader: (trade_date, close, volume) per ticker.

    Reads the local Massive bars mirror through the ``file://`` lake path —
    :func:`optionsr.data.massive_bars_lake.load_adjusted_bars` never constructs
    an S3 client for a file URI. An absent mirror yields None (bar-dependent
    columns NaN; V2-E2 then fails the run for post-2016 windows).
    """
    from optionsr.data.massive_bars_lake import load_adjusted_bars

    bars_start = dt.date(2016, 1, 1)  # vendor entitlement floor is 2016-07-05

    def _load(ticker: str) -> pd.DataFrame | None:
        panel = load_adjusted_bars(
            [ticker],
            start=bars_start,
            end=end,
            with_returns=False,
            lake_uri=f"file://{bars_mirror}",
            cache_dir=None,
        )
        if panel.empty:
            return None
        df = panel.reset_index()
        return pd.DataFrame(
            {
                "trade_date": pd.to_datetime(df["trade_date"]).dt.strftime("%Y-%m-%d"),
                "close": pd.to_numeric(df["close"], errors="coerce"),
                "volume": pd.to_numeric(df["volume"], errors="coerce"),
            }
        )

    return _load


def _masking_drift_factory(lake_cache: Path, months: list[tuple[int, int]]):
    """V2-F1: share of golden days whose atm_iv_30d moved under O-0b masking."""

    def _drift(ticker: str) -> float | None:
        moved = 0
        total = 0
        for year, month in months:
            path = MonthPartition(
                ticker=ticker, source="strikes", year=year, month=month
            ).local_path(lake_cache)
            if not path.is_file():
                continue
            strikes = pd.read_parquet(path, columns=list(STRIKES_READ_COLUMNS_V2))
            if strikes.empty:
                continue
            v1 = derive_month_frame(strikes[list(STRIKES_READ_COLUMNS)])  # unmasked
            v2, _ = derive_month_frame_v2(strikes)  # O-0b masked
            joined = v1.set_index("trade_date")["atm_iv_30d"].to_frame("v1")
            joined["v2"] = v2.set_index("trade_date")["atm_iv_30d"]
            for _, row in joined.iterrows():
                total += 1
                a, b = float(row["v1"]), float(row["v2"])
                if pd.isna(a) and pd.isna(b):
                    continue
                if pd.isna(a) or pd.isna(b) or abs(a - b) > MASKING_DRIFT_TOLERANCE:
                    moved += 1
        return (moved / total) if total else None

    return _drift


def _stage_financing(
    months: list[tuple[int, int]], smv_root: Path, financing_root: Path, extract_smooth: bool
) -> int:
    """Stage + assemble the per-month financing tables from local raw zips."""
    zip_paths = discover_local_smv_zips(smv_root)
    if not zip_paths:
        LOGGER.error("no local raw SMV zips under %s — nothing to stage", smv_root)
        return 1
    for year, month in months:
        sidecar = stage_financing_month(
            year,
            month,
            zip_paths=zip_paths,
            staging_root=financing_root,
            extract_smooth=extract_smooth,
        )
        out = assemble_financing_month(year, month, staging_root=financing_root)
        LOGGER.info(
            "financing %04d-%02d: %d day(s) staged, %d failed, assembled=%s",
            year,
            month,
            len(sidecar.days_staged),
            len(sidecar.days_failed),
            out,
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-month", required=True, help="range start YYYY-MM")
    parser.add_argument("--end-month", required=True, help="range end YYYY-MM")
    parser.add_argument("--tickers", help="comma-separated allowlist (default: whole local mirror)")
    parser.add_argument(
        "--budget-requests",
        type=int,
        help="R4 request ceiling (required to publish; <= 4000000, LOCK-048 am-003)",
    )
    parser.add_argument(
        "--budget-gb", type=float, help="R4 bytes ceiling, GB (required to publish; <= 10)"
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="run ONLY the §6 validation harness (no publishes); nonzero exit on FAIL",
    )
    parser.add_argument(
        "--stage-financing",
        action="store_true",
        help="stage + assemble the financing tables from the local raw SMV zips, then exit",
    )
    parser.add_argument(
        "--reconcile-orphans",
        action="store_true",
        help="repair-only mode, run BEFORE resuming an aborted publish: adopt coverage-"
        "manifest rows for partitions the abort left orphaned (sidecar-verified; no "
        "derivation, no partition PUTs), then exit",
    )
    parser.add_argument(
        "--no-local-mirror",
        action="store_true",
        help="publish WITHOUT writing local-mirror copies of the partitions; --lake-cache "
        "still serves the strikes READS (default behavior mirrors into --lake-cache)",
    )
    parser.add_argument(
        "--derivation-version",
        type=int,
        default=MIN_DERIVATION_VERSION_V2,
        help=f"R3' version (schema v2 requires >= {MIN_DERIVATION_VERSION_V2}); overwriting an "
        "existing partition with different bytes requires this to EXCEED its recorded version",
    )
    parser.add_argument(
        "--use-smooth-vol-fallback",
        action="store_true",
        help="pinned OPTION (spec §2, default OFF): substitute vendor smoothSmvVol where "
        "mid_iv is degenerate; substitution counts are disclosed in the done records",
    )
    parser.add_argument(
        "--publish-workers",
        type=int,
        default=1,
        help="publish concurrency (ticker-major; the proven underlying_features "
        "mechanism, commit 9bc874a). 1 = serial = byte-identical (default). "
        "Operator dials up via scripts/ingest/resume_iv_surface_v2_parallel.sh; "
        "pool + retries scale automatically.",
    )
    parser.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    parser.add_argument("--lake-cache", type=Path, default=DEFAULT_LAKE_CACHE)
    parser.add_argument("--financing-root", type=Path, default=DEFAULT_FINANCING_ROOT)
    parser.add_argument("--smv-mirror-root", type=Path, default=DEFAULT_SMV_MIRROR)
    parser.add_argument("--bars-mirror", type=Path, default=DEFAULT_BARS_MIRROR)
    args = parser.parse_args(argv)
    if args.publish_workers < 1:
        parser.error("--publish-workers must be >= 1")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    start, end = _parse_month(args.start_month), _parse_month(args.end_month)
    if end < start:
        parser.error("--end-month precedes --start-month")
    start_date, end_date = dt.date(start[0], start[1], 1), _month_end(end)
    months = iter_months(start_date, end_date)

    if args.stage_financing:
        return _stage_financing(
            months, args.smv_mirror_root, args.financing_root, args.use_smooth_vol_fallback
        )

    if args.reconcile_orphans:
        # Record repair only (no derivation, no partition PUTs) — the §6
        # harness gates PUBLISHES; reconciliation adopts rows for bytes that
        # are already in S3. It still spends S3 requests, so R4 binds.
        if args.budget_requests is None or args.budget_gb is None:
            parser.error("--budget-requests and --budget-gb are required to reconcile (rail R4)")
        budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 10**9))
        try:
            enforce_am002_budget_ceiling(budget)  # am-002 Condition 2, also re-checked inside
            summary = reconcile_orphans(staging_root=args.staging, budget=budget)
        except Am002BudgetCeilingError as exc:
            LOGGER.error("REFUSED (am-002 Condition 2): %s", exc)
            return 4
        except S3BudgetExceededError as exc:
            LOGGER.error("HALT (R4): %s", exc)
            return 3
        LOGGER.info(
            "orphan reconciliation done. summary=%s final budget: %s",
            {k: v for k, v in summary.items() if k != "failures"},
            budget.snapshot(),
        )
        return 0

    bars_loader = _bars_loader_factory(args.bars_mirror, end_date)

    # The §6 acceptance criteria GATE the run (fail = stop, not caveat) — the
    # publish path always validates first, in-process, with no bypass flag.
    result = run_validation_v2(
        lake_cache=args.lake_cache,
        financing_root=args.financing_root,
        bars_loader=bars_loader,
        start=start_date,
        end=end_date,
        use_smooth_vol_fallback=args.use_smooth_vol_fallback,
        masking_drift_fn=_masking_drift_factory(args.lake_cache, months),
        out_json=DEFAULT_VALIDATION_JSON,
    )
    if not result.passed:
        LOGGER.error(
            "VALIDATION FAILED (%d criteria) — STOP; nothing may publish. Report: %s",
            len(result.report["failures"]),
            DEFAULT_VALIDATION_JSON,
        )
        return 2
    LOGGER.info("validation PASSED — report: %s", DEFAULT_VALIDATION_JSON)
    if args.validate_only:
        return 0

    if args.budget_requests is None or args.budget_gb is None:
        parser.error("--budget-requests and --budget-gb are required to publish (rail R4)")

    tickers = [t.strip().upper() for t in args.tickers.split(",")] if args.tickers else None
    # Decimal GB (10^9) — matches the AM002_MAX_BYTES ceiling reading, so
    # --budget-gb 10 lands exactly at (not over) the Condition 2 ceiling.
    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 10**9))
    try:
        enforce_am002_budget_ceiling(budget)  # am-002 Condition 2, also re-checked inside
        totals = run_derivation_v2(
            months,
            tickers=tickers,
            lake_cache=args.lake_cache,
            staging_root=args.staging,
            financing_root=args.financing_root,
            bars_loader=bars_loader,
            budget=budget,
            derivation_version=args.derivation_version,
            # Mirror-off publish seam: --no-local-mirror skips the local
            # partition copies (the APFS os.replace tax) while --lake-cache
            # continues to serve the strikes/financing READS unchanged.
            local_mirror=None if args.no_local_mirror else args.lake_cache,
            use_smooth_vol_fallback=args.use_smooth_vol_fallback,
            publish_workers=args.publish_workers,
        )
    except Am002BudgetCeilingError as exc:
        LOGGER.error("REFUSED (am-002 Condition 2): %s", exc)
        return 4
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info("done. totals=%s final budget: %s", totals, budget.snapshot())
    return 0


if __name__ == "__main__":
    sys.exit(main())
