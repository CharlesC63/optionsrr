#!/usr/bin/env python3
"""LLM parametric-look-ahead probe CLI (institutional GAP 6).

Runs the two complementary look-ahead controls from
``optionsr.agents.research.lookahead`` against ONE persisted campaign artifact,
READ-ONLY, and emits a combined JSON + Markdown report:

  1. POST-CUTOFF SUBSAMPLE — split the campaign's events (discovery + OOS pooled)
     at the GENERATING model's knowledge cutoff into PRE- vs POST-cutoff and
     recompute {mean net-PnL, net Sharpe, DSR, hit-rate} on each; flag a
     memorization signature (strong PRE that materially decays POST). Small-n is
     reported UNDERPOWERED, never a false all-clear.
  2. PARAMETRIZATION ROBUSTNESS — read the grid's threshold sweep and flag an edge
     that works at exactly one hand-picked setting (BRITTLE) vs one that degrades
     gracefully across the neighbourhood (ROBUST).

The knowledge cutoff is resolved from ``config/model_knowledge_cutoffs.yaml``
(NOT the operator-only registry) or an explicit ``--cutoff``; an unsourced /
unconfirmed cutoff with no override is a FAIL-LOUD error — the probe never
invents a date.

This CLI is READ-ONLY with respect to all governed state: it reads the campaign
artifact + the cutoff config and writes ONLY the report files it is told to
(default: a scratch/build dir). It never writes into the production artifact
dir, the registry, any trial ledger/manifest, or a LOCK/decision file.

Scope: this is a DETECTION / REPORTING control, not proof of the ABSENCE of
look-ahead. A clean result narrows, it does not close, the gap.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from optionsr.agents.research.lookahead import (
    DEFAULT_CUTOFF_CONFIG,
    CutoffUnavailableError,
    LookaheadReport,
    load_campaign_artifact,
    run_lookahead_harness,
)

_REPO = Path(__file__).resolve().parents[2]
_DEFAULT_ARTIFACT_DIR = _REPO / "optionsr_logs" / "research" / "artifacts"


def _resolve_artifact_path(args: argparse.Namespace) -> Path:
    if args.artifact_path:
        return Path(args.artifact_path)
    campaign = args.campaign
    if not campaign:
        raise SystemExit("one of --campaign or --artifact-path is required")
    stem = campaign if campaign.startswith("CAMPAIGN-") else f"CAMPAIGN-{campaign}"
    return _DEFAULT_ARTIFACT_DIR / f"{stem}.json"


def build_report(args: argparse.Namespace) -> LookaheadReport:
    path = _resolve_artifact_path(args)
    if not path.exists():
        raise SystemExit(f"campaign artifact not found: {path}")
    artifact = load_campaign_artifact(path)
    cli_cutoff: dt.date | None = None
    if args.cutoff:
        try:
            cli_cutoff = dt.date.fromisoformat(args.cutoff)
        except ValueError as exc:
            raise SystemExit(f"--cutoff {args.cutoff!r} is not an ISO date: {exc}") from exc
    return run_lookahead_harness(
        artifact,
        model_id=args.model_id,
        config_path=args.config,
        cli_cutoff=cli_cutoff,
        threshold=args.threshold,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--campaign", help="correlation id, e.g. CAMP-6b6a0dc05fcd4eca")
    src.add_argument("--artifact-path", help="explicit path to a CAMPAIGN-*.json artifact")
    parser.add_argument(
        "--model-id",
        default="claude-fable-5",
        help="generating model id (registry claude_models.hypothesis_agent.primary)",
    )
    parser.add_argument(
        "--cutoff",
        default=None,
        help="explicit knowledge cutoff YYYY-MM-DD (overrides config; required when unsourced)",
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CUTOFF_CONFIG),
        help="path to config/model_knowledge_cutoffs.yaml",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="grid cell threshold to feed the post-cutoff probe (default: the gate cell)",
    )
    parser.add_argument("--out-json", default=None, help="write the JSON report here")
    parser.add_argument("--out-md", default=None, help="write the Markdown report here")
    args = parser.parse_args(argv)

    try:
        report = build_report(args)
    except CutoffUnavailableError as exc:
        print(f"FAIL-LOUD: {exc}", file=sys.stderr)
        return 2

    payload = report.to_dict()
    md = report.to_markdown()

    if args.out_json:
        out = Path(args.out_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    if args.out_md:
        out = Path(args.out_md)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")

    print(md)
    print()
    print("=== JSON ===")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
