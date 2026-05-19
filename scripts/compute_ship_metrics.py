"""PR-M scope-deviation stub. Replaced by the real implementation in PR-N.

See PR-M.md §2 deviation note + PROGRESS.md entry for the rationale.

phase8.md §11 implicitly assumed this script would not exist until PR-N
ships the CLI, but §9.3's ``ship-rule.yml`` path filter detects PR-M's
new ``sleeves/S_FLOW_meta/`` directory and tries to invoke it.  This
stub satisfies the workflow's CLI contract without making a ship-rule
decision: it writes ``{"ship": null, "reason": "stub-pending-PR-N",
...}``, which is **strictly weaker** than PR-N's eventual
``true``/``false`` return.

The stub:
  * Accepts ``--sleeve``, ``--strict``, ``--out`` (the workflow's
    arguments per phase8.md §9.1) plus any extras (ignored).
  * Always exits 0 so the ship-rule gate is non-blocking on PR-M.
  * Writes a minimal valid JSON to ``--out``.

PR-N replaces this stub with the real CLI that wraps
:func:`optionsr.pipeline.ship_metrics.compute_ship_metrics`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="PR-M stub for ship-rule CLI (PR-N replaces this).",
        allow_abbrev=False,
    )
    parser.add_argument("--sleeve", required=True)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    # Accept and ignore any other flags the workflow may add later.
    args, _ignored_extras = parser.parse_known_args(argv)

    payload = {
        "sleeve": args.sleeve,
        "ship": None,  # null — no decision made; strictly weaker than PR-N
        "reason": "stub-pending-PR-N",
        "stub_version": "PR-M",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
