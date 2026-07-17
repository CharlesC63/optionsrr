#!/usr/bin/env python
"""Independent-replication validator driver (operator / Board-run).

Re-runs a COMPLETED campaign from its durable prereg + artifact and reports
whether the recorded statistics REPRODUCE within a pre-declared tolerance
(institutional GAPs 4/7, Phase E #4). Thin driver over
``optionsr.agents.research.replication`` -- all the logic (and its hermetic
tests) live in the module so the promotion bridge can call it before a Board
PASS later.

Read-only by construction: it reads the completed artifact/prereg (default the
production dirs, opened read-only) and writes ONLY the reproducibility report
(JSON + md) into ``--out-dir`` (a scratch path). It never writes a production
artifact/ledger/registry row. The full lake re-run is OPT-IN (``--rerun``) and
its fresh artifact goes to the scratch dir too; omit it (the default) to run the
artifact-only checks (provenance + BH-selection recompute + per-trial cross-
check), which need no data lake and cannot perturb the armed loop.

Examples::

    # artifact-only reproducibility check on a real gate_fail (no lake):
    python scripts/research/replicate_campaign.py --correlation-id CAMP-58364b4cc19c42c4

    # from a prereg path, with the full lake re-run:
    python scripts/research/replicate_campaign.py \
        --prereg optionsr_logs/research/prereg/PREREG-CAMP-xxxx.md --rerun

Exit code: 0 when the verdict is REPRODUCED or CANNOT_VERIFY (an honest
"cannot assert bit-reproduction" is not a failure); 1 when NOT_REPRODUCED (a
positive disagreement -- a tampered/stale artifact or a re-run divergence).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from optionsr.agents.research.replication import (  # noqa: E402
    PreregParse,
    load_artifact,
    parse_prereg,
    replicate,
    report_to_markdown,
)

_ARTIFACT_DIR = _REPO_ROOT / "optionsr_logs" / "research" / "artifacts"
_PREREG_DIR = _REPO_ROOT / "optionsr_logs" / "research" / "prereg"


def _find_prereg(correlation_id: str, prereg_dir: Path) -> PreregParse | None:
    """Return the prereg matching ``correlation_id`` if one exists (else None).

    The prereg filename encodes the correlation id (PREREG-<cid>.md); a campaign
    whose durable prereg is not co-located (e.g. a system-score smoke campaign
    reconstructed from the artifact alone) simply returns None -- the artifact
    self-describes enough to reconstruct the EdgeSpec.
    """
    direct = prereg_dir / f"PREREG-{correlation_id}.md"
    if direct.exists():
        return parse_prereg(direct)
    for candidate in sorted(prereg_dir.glob("PREREG-*.md")):
        parsed = parse_prereg(candidate)
        if parsed.correlation_id == correlation_id:
            return parsed
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--correlation-id", help="campaign correlation id (CAMP-...)")
    src.add_argument("--prereg", help="path to a PREREG-CAMP-*.md document")
    src.add_argument("--artifact", help="path to a CAMPAIGN-CAMP-*.json artifact")
    ap.add_argument(
        "--artifacts-dir",
        default=str(_ARTIFACT_DIR),
        help="completed-artifact dir (read-only; default the production dir)",
    )
    ap.add_argument(
        "--prereg-dir",
        default=str(_PREREG_DIR),
        help="prereg dir (read-only; default the production dir)",
    )
    ap.add_argument(
        "--out-dir",
        required=True,
        help="scratch dir for the reproducibility report (JSON + md) + any re-run artifact",
    )
    ap.add_argument(
        "--rerun",
        action="store_true",
        help="also perform the full lake re-run (opt-in; needs the data lake mounted)",
    )
    ap.add_argument(
        "--repo-root",
        default=str(_REPO_ROOT),
        help="repo root for provenance (costs.yaml sha + HEAD commit)",
    )
    args = ap.parse_args(argv)

    artifacts_dir = Path(args.artifacts_dir)
    prereg_dir = Path(args.prereg_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    prereg: PreregParse | None = None
    if args.artifact:
        artifact = load_artifact(args.artifact)
        cid = str(artifact.get("correlation_id", ""))
        prereg = _find_prereg(cid, prereg_dir) if cid else None
    elif args.prereg:
        prereg = parse_prereg(args.prereg)
        cid = prereg.correlation_id or ""
        if not cid:
            print("ERROR: could not read correlation id from prereg", file=sys.stderr)
            return 2
        artifact = load_artifact(artifacts_dir / f"CAMPAIGN-{cid}.json")
    else:
        cid = args.correlation_id
        artifact = load_artifact(artifacts_dir / f"CAMPAIGN-{cid}.json")
        prereg = _find_prereg(cid, prereg_dir)

    report = replicate(
        artifact=artifact,
        prereg=prereg,
        repo_root=Path(args.repo_root),
        do_rerun=args.rerun,
        scratch_dir=out_dir,
    )

    json_path = out_dir / f"REPLICATION-{report.correlation_id}.json"
    md_path = out_dir / f"REPLICATION-{report.correlation_id}.md"
    json_path.write_text(json.dumps(asdict(report), indent=2, sort_keys=True), encoding="utf-8")
    md_path.write_text(report_to_markdown(report), encoding="utf-8")

    print(report_to_markdown(report))
    print(f"\n[written] {json_path}")
    print(f"[written] {md_path}")

    return 0 if report.verdict in ("REPRODUCED", "CANNOT_VERIFY") else 1


if __name__ == "__main__":
    raise SystemExit(main())
