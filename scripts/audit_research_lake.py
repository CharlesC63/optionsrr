#!/usr/bin/env python
"""Run the research-lake integrity audit against the live S3 lake.

Wires the real ``optionsr.data.orats_lake`` (ORATS datasets) and
``optionsr.data.adjusted``/``massive_loader`` (raw underlying bars) loaders into the
hermetic logic in ``optionsr.data.lake_audit`` and writes:

  * optionsr_logs/audits/RESEARCH_LAKE_INTEGRITY_<as_of>.md
  * optionsr_logs/audits/RESEARCH_LAKE_INTEGRITY_<as_of>.coverage.json

Requires S3 credentials (boto3 ``optionsrr`` profile / Devs-Infra lane). Import is
credential-free; only ``main()`` touches the network. Example::

    PYTHONPATH=src python scripts/audit_research_lake.py \
        --start 2016-01-01 --end 2026-05-31
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

# A representative single-name sample for spot checks, and the index set for
# the volume==0 check. (Single names DO carry chains since the LOCK-048 D2
# strikes transcode — the old dailies-only doctrine is falsified; the audit's
# chain sample below is the legacy 22-ETF partition set, not the universe.)
_SINGLE_NAME_SAMPLE = ("AAPL", "TSLA", "NVDA", "AMZN", "META")
_INDEX_SAMPLE = ("^SPX", "^VIX", "^NDX")


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the ORATS research lake.")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2016, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 5, 31))
    parser.add_argument(
        "--split-scan-start",
        type=date.fromisoformat,
        default=date(2016, 1, 1),
        help="full-history start for the raw-bars split-jump scan (independent of coverage)",
    )
    parser.add_argument(
        "--split-scan-end",
        type=date.fromisoformat,
        default=date(2026, 5, 31),
        help="full-history end for the raw-bars split-jump scan (independent of coverage)",
    )
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--out-dir", type=Path, default=Path("optionsr_logs/audits"))
    args = parser.parse_args()

    # Imported lazily so --help and unit tests never construct an S3 client.
    from optionsr.data import lake_audit, orats_lake
    from optionsr.data.adjusted import load_corporate_actions
    from optionsr.data.historical._orats_base import _get_s3_client
    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
        load_massive_panel,
    )

    def load_bars(tickers: list[str], *, start: date, end: date):
        asset_class = "indices" if any(t.startswith("^") for t in tickers) else "equities"
        # massive_loader defaults to the no-profile credential chain; the lake lives
        # under the boto3 'optionsrr' profile, so inject that client (same as orats_lake).
        return load_massive_panel(
            tickers,
            start=start,
            end=end,
            asset_class=asset_class,
            client_factory=_get_s3_client,
        )

    result = lake_audit.audit_lake(
        # Audit SAMPLE over the legacy REST-built ETF partitions (the
        # write-protection list) — NOT the research universe, which is
        # predicate-derived per LOCK-048 D2 (8,000+ manifest tickers). The
        # P1.5 harness extends coverage to the full manifest denominator.
        chain_tickers=sorted(orats_lake.CHAIN_UNIVERSE),
        single_names=_SINGLE_NAME_SAMPLE,
        index_tickers=_INDEX_SAMPLE,
        datasets=sorted(orats_lake.DATASETS),
        start=args.start,
        end=args.end,
        load_iv=orats_lake.load_iv,
        load_bars=load_bars,
        actions=load_corporate_actions(),
        as_of=args.as_of,
        # Split detection runs on the RAW bars over FULL history (cheap; bars are one
        # row/day) regardless of the coverage window — splits predate any bounded window.
        split_scan_start=args.split_scan_start,
        split_scan_end=args.split_scan_end,
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"RESEARCH_LAKE_INTEGRITY_{args.as_of}"
    (args.out_dir / f"{stem}.md").write_text(lake_audit.render_markdown(result))
    (args.out_dir / f"{stem}.coverage.json").write_text(
        json.dumps(lake_audit.coverage_manifest(result), indent=2)
    )
    print(f"[audit] verdict={result.verdict} -> {args.out_dir / stem}.md")
    return 0 if result.verdict != "RED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
