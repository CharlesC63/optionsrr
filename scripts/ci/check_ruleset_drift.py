"""Governance-state drift guard (ARCH-9) — branch-protection ruleset.

The live GitHub ruleset ``main-protection`` (id ``16496621``) is the actual
enforcement of the promotion flow (PR-only, linear history, no force-push/delete,
the strict required-status-check set). Until now it was described only as prose
in ``docs/architecture/promotion_flow.md`` — which drifted one edit stale (it
said "8 contexts" while the live set is 9). This commits a canonical, normalized
JSON export of the ruleset's enforceable state and a verifier that diffs the
in-repo export against the live API, so governance drift is caught the same way
allowlist drift already is (``tests/swarm/test_allowlists_match_claude_md.py``).

Run it at session start or on a schedule (NOT as a required PR check: reading a
ruleset needs an admin-scoped token the default CI ``GITHUB_TOKEN`` lacks, so a
blocking check would fail closed on every PR for lack of scope — see ARCH-1).

The export is a *projection*: volatile fields (``_links``, ``created_at``,
``updated_at``, ``node_id``, ``current_user_can_bypass``, ``source*``) are
dropped and lists are sorted, so incidental API churn is not drift while any
change to the enforced rules, the required-check set, the merge methods, or the
bypass actors IS.

Usage:
    python scripts/ci/check_ruleset_drift.py            # verify (default)
    python scripts/ci/check_ruleset_drift.py --write     # regenerate the export
    python scripts/ci/check_ruleset_drift.py --repo OWNER/NAME --ruleset-id N

Exit codes:
  0 — in-repo export matches the live ruleset (no drift)
  1 — DRIFT: the live ruleset differs from the committed export
  2 — cannot verify (gh missing/unauthenticated, or API/parse error) — NOT drift
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

#: The ACTIVE branch-protection ruleset guarding ``main`` (gh-api id).
DEFAULT_REPO = "CharlesC63/optionsrr"
DEFAULT_RULESET_ID = 16496621

#: Canonical in-repo export, relative to the repo root.
EXPORT_RELPATH = "docs/architecture/rulesets/main-protection.json"

_REPO_ROOT = Path(__file__).resolve().parents[2]


def project(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize a raw GitHub ruleset payload to its enforceable state.

    Deterministic: lists are sorted, volatile/audit fields are dropped. Two
    payloads that enforce the same policy project to byte-identical JSON.
    """
    rules_by_type: dict[str, dict[str, Any]] = {
        r["type"]: (r.get("parameters") or {}) for r in raw.get("rules", [])
    }

    pr = rules_by_type.get("pull_request", {})
    rsc = rules_by_type.get("required_status_checks", {})
    contexts = sorted(c["context"] for c in rsc.get("required_status_checks", []) if "context" in c)

    bypass = sorted(
        (
            {
                "actor_id": b.get("actor_id"),
                "actor_type": b.get("actor_type"),
                "bypass_mode": b.get("bypass_mode"),
            }
            for b in raw.get("bypass_actors", [])
        ),
        key=lambda b: (str(b["actor_type"]), str(b["actor_id"])),
    )

    cond_ref = (raw.get("conditions") or {}).get("ref_name", {})

    return {
        "id": raw.get("id"),
        "name": raw.get("name"),
        "target": raw.get("target"),
        "enforcement": raw.get("enforcement"),
        "conditions": {
            "ref_name": {
                "include": sorted(cond_ref.get("include", [])),
                "exclude": sorted(cond_ref.get("exclude", [])),
            }
        },
        "rules": {
            "deletion": "deletion" in rules_by_type,
            "non_fast_forward": "non_fast_forward" in rules_by_type,
            "required_linear_history": "required_linear_history" in rules_by_type,
            "pull_request": {
                "required_approving_review_count": pr.get("required_approving_review_count"),
                "dismiss_stale_reviews_on_push": pr.get("dismiss_stale_reviews_on_push"),
                "require_code_owner_review": pr.get("require_code_owner_review"),
                "require_last_push_approval": pr.get("require_last_push_approval"),
                "required_review_thread_resolution": pr.get("required_review_thread_resolution"),
                "allowed_merge_methods": sorted(pr.get("allowed_merge_methods", [])),
            },
            "required_status_checks": {
                "strict_required_status_checks_policy": rsc.get(
                    "strict_required_status_checks_policy"
                ),
                "do_not_enforce_on_create": rsc.get("do_not_enforce_on_create"),
                "contexts": contexts,
            },
        },
        "bypass_actors": bypass,
    }


def _dumps(obj: dict[str, Any]) -> str:
    """Stable serialization (sorted keys, trailing newline) for byte-comparison."""
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def fetch_live(repo: str, ruleset_id: int) -> dict[str, Any]:
    """Fetch the live ruleset via ``gh api``. Raises RuntimeError if unavailable."""
    try:
        out = subprocess.run(
            ["gh", "api", f"repos/{repo}/rulesets/{ruleset_id}"],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError as exc:  # gh not installed
        raise RuntimeError("`gh` CLI not found on PATH") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"`gh api` failed (unauthenticated or missing ruleset-read scope?):\n"
            f"{exc.stderr.strip()}"
        ) from exc
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"could not parse `gh api` output: {exc}") from exc


def diff_projections(committed: dict[str, Any], live: dict[str, Any]) -> list[str]:
    """Human-readable drift lines between two projections (empty == identical)."""
    c_lines = _dumps(project_or_identity(committed)).splitlines()
    l_lines = _dumps(project_or_identity(live)).splitlines()
    if c_lines == l_lines:
        return []
    import difflib

    return [
        line
        for line in difflib.unified_diff(
            c_lines, l_lines, fromfile="in-repo export", tofile="live ruleset", lineterm=""
        )
    ]


def project_or_identity(obj: dict[str, Any]) -> dict[str, Any]:
    """Project a raw API payload; pass an already-projected export through.

    A raw payload carries a top-level ``rules`` LIST; a projection carries a
    ``rules`` DICT. This lets the verifier compare a committed projection against
    either a freshly-fetched raw payload or another projection.
    """
    if isinstance(obj.get("rules"), list):
        return project(obj)
    return obj


def load_committed(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify branch-protection ruleset drift.")
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--ruleset-id", type=int, default=DEFAULT_RULESET_ID)
    ap.add_argument("--file", default=str(_REPO_ROOT / EXPORT_RELPATH))
    ap.add_argument(
        "--write",
        action="store_true",
        help="regenerate the in-repo export from the live ruleset (no drift check)",
    )
    args = ap.parse_args(argv)
    export_path = Path(args.file)

    try:
        live_raw = fetch_live(args.repo, args.ruleset_id)
    except RuntimeError as exc:
        print(f"CANNOT VERIFY ruleset drift: {exc}", file=sys.stderr)
        return 2

    live_proj = project(live_raw)

    if args.write:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        export_path.write_text(_dumps(live_proj), encoding="utf-8")
        print(f"wrote canonical ruleset export -> {export_path}")
        return 0

    if not export_path.is_file():
        print(f"MISSING in-repo export: {export_path}", file=sys.stderr)
        return 1

    committed = load_committed(export_path)
    drift = diff_projections(committed, live_proj)
    if drift:
        print("RULESET DRIFT — live differs from the committed export:", file=sys.stderr)
        print("\n".join(drift), file=sys.stderr)
        print(
            "\nReconcile intentionally: re-run with --write, review the diff, and "
            "land it with the LOCK/PR that changed the ruleset.",
            file=sys.stderr,
        )
        return 1

    print(f"OK — {EXPORT_RELPATH} matches live ruleset {args.ruleset_id}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
