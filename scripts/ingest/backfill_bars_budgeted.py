"""R4-budgeted driver for the Massive bars by-ticker backfill (O-1b).

Thin wrapper over :func:`optionsr.ingest.massive_bars.ingest.ingest_bars` that
injects budget-counting S3 client proxies (rail R4: hard, code-enforced ceiling
on request count + bytes per transcode run; overrun raises
``S3BudgetExceededError`` and HALTS). The underlying tool is unchanged — it is
already resume-safe (year done-markers, 403 entitlement skips, byte-identical
no-op writes).

Example (working window; the O-1b run):
    PYTHONPATH=src uv run --no-sync python scripts/ingest/backfill_bars_budgeted.py \
        --start 2022-01-01 --budget-requests 300000 --budget-gb 200 --yes
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, date, datetime
from typing import Any

from optionsr.ingest.massive_bars import source as src
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import ingest_bars, write_manifest
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

LOGGER = logging.getLogger("backfill_bars_budgeted")


class BudgetedS3Client:
    """Counting proxy: charges the budget BEFORE each S3 call it forwards."""

    def __init__(self, inner: Any, budget: S3Budget) -> None:
        self._inner = inner
        self._budget = budget

    def get_object(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        resp = self._inner.get_object(**kw)
        self._budget.charge(requests=0, nbytes=int(resp.get("ContentLength", 0)))
        return resp

    def put_object(self, **kw: Any) -> Any:
        body = kw.get("Body", b"")
        self._budget.charge(
            requests=1, nbytes=len(body) if isinstance(body, bytes | bytearray) else 0
        )
        return self._inner.put_object(**kw)

    def head_object(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        return self._inner.head_object(**kw)

    def list_objects_v2(self, **kw: Any) -> Any:
        self._budget.charge(requests=1)
        return self._inner.list_objects_v2(**kw)

    def get_paginator(self, *a: Any, **kw: Any) -> Any:
        # Pagination pages are LIST requests; charge one per page lazily.
        inner_paginator = self._inner.get_paginator(*a, **kw)
        budget = self._budget

        class _P:
            def paginate(self, **pkw: Any) -> Any:
                for page in inner_paginator.paginate(**pkw):
                    budget.charge(requests=1)
                    yield page

        return _P()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, default=None)
    ap.add_argument("--tickers", default=None, help="comma-separated; default ALL")
    ap.add_argument("--budget-requests", type=int, required=True)
    ap.add_argument("--budget-gb", type=float, required=True)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--yes", action="store_true", help="confirm a full (all-ticker) S3 write")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.tickers is None and not args.yes:
        ap.error("an all-ticker S3 write requires --yes (mirrors backfill_massive_bars.py)")

    cfg = load_config()
    budget = S3Budget(max_requests=args.budget_requests, max_bytes=int(args.budget_gb * 1024**3))
    source_client = BudgetedS3Client(
        src.make_source_s3_client(endpoint=cfg.source_endpoint), budget
    )
    dest_client = BudgetedS3Client(src.make_dest_s3_client(region_name=cfg.region), budget)

    end = args.end or datetime.now(UTC).date()
    universe = {t.strip().upper() for t in args.tickers.split(",")} if args.tickers else None

    try:
        report = ingest_bars(
            cfg=cfg,
            start=args.start,
            end=end,
            source_client=source_client,
            dest_client=dest_client,
            universe=universe,
            force=args.force,
        )
        n = write_manifest(cfg.lake_uri, dest_client, manifest_key=cfg.manifest_key)
    except S3BudgetExceededError as exc:
        LOGGER.error("HALT (R4): %s", exc)
        return 3
    LOGGER.info(
        "bars backfill done: years=%s skipped=%s written=%s unchanged=%s rows=%s | manifest=%s | budget=%s",
        getattr(report, "years", None) or "-",
        report.years_skipped,
        report.partitions_written,
        report.partitions_unchanged,
        report.rows,
        n,
        budget.snapshot(),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
