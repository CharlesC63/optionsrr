"""Promo-branch packet allowlist — CI guard for ``promo/<key>`` PRs.

LOCK-030 amendment 001, Decision A1(c): a promotion PR on ``promo/<key>``
may carry ONLY the allowlisted decision-document paths. ``quant_write_scope``
skips every non-``quant/*`` branch, so without this guard a ``promo/*`` PR
could smuggle changes to ``scripts/promote.py``, ``lib/afml/gates.py``, or
the workflows themselves past an operator squash-merge. This script closes
that hole; ``.github/workflows/promo_branch_guard.yml`` invokes it.

Checks (all fail-closed, all offenders listed):

1. Every changed file (added / modified / deleted) is under one of
   ``ALLOWLIST_PREFIXES`` (prefix match on the repo-relative POSIX path).
2. Exactly ONE ``promotion_manifest.yaml`` appears in the diff, and it lives
   under ``optionsr_logs/research/promotions/`` (the ``MANIFEST_RELDIR``
   content contract of ``src/optionsr/agents/research/promotion_manifest.py``).
3. Defense in depth: ``models/registry.yaml``, ``scripts/**``, ``src/**``,
   and ``.github/**`` are forbidden EXPLICITLY and named in the error, even
   though (1) already excludes them — a future allowlist edit cannot silently
   reopen them (amendment condition 2: allowlist changes need a further
   amendment).

Usage:
    python scripts/ci/check_promo_branch.py <base-ref> [<head-ref>] [--repo DIR]

Diff basis: ``git diff --name-only <base>...<head>`` (triple-dot — changes on
the promo branch since its merge-base with the base ref).

Exit codes:
  0 — clean promo packet
  1 — guard failure (offending paths / manifest-count violation)
  2 — invocation error (bad refs, git failure)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

#: The ONLY path prefixes a promo/<key> PR may touch (LOCK-030 amendment 001
#: A1(c)). Changing this tuple requires a further LOCK amendment (condition 2).
ALLOWLIST_PREFIXES: tuple[str, ...] = (
    "optionsr_logs/research/promotions/",
    "optionsr_logs/reports/promotion/",
    "optionsr_logs/research/memos/",
    "optionsr_logs/research/held_promotions/",
    "optionsr_logs/research/auto_promo/",
)

#: Defense-in-depth denials, named explicitly in errors. label -> matcher.
FORBIDDEN_EXACT: tuple[str, ...] = ("models/registry.yaml",)
FORBIDDEN_PREFIXES: tuple[tuple[str, str], ...] = (
    ("scripts/**", "scripts/"),
    ("src/**", "src/"),
    (".github/**", ".github/"),
)

#: Exactly one file with this basename must appear in the promo diff …
MANIFEST_BASENAME = "promotion_manifest.yaml"
#: … and it must live under MANIFEST_RELDIR (promotion_manifest.py contract).
MANIFEST_DIR_PREFIX = "optionsr_logs/research/promotions/"


def check_files(files: Sequence[str]) -> list[str]:
    """Pure check — return every violation for the given diff paths.

    Empty return means the packet is clean. Order: forbidden (named), then
    outside-allowlist offenders, then the manifest-count contract.
    """
    errors: list[str] = []
    flagged_forbidden: set[str] = set()

    for f in files:
        if f in FORBIDDEN_EXACT:
            errors.append(
                f"FORBIDDEN: {f} — models/registry.yaml is writable only by "
                "scripts/promote.py (LOCK-002); a promo/* PR may never carry it."
            )
            flagged_forbidden.add(f)
            continue
        for label, prefix in FORBIDDEN_PREFIXES:
            if f.startswith(prefix):
                errors.append(
                    f"FORBIDDEN: {f} — matches denied pattern {label} "
                    "(promo/* PRs carry decision documents only; "
                    "LOCK-030 amendment 001 A1(c))."
                )
                flagged_forbidden.add(f)
                break

    offenders = [
        f
        for f in files
        if f not in flagged_forbidden and not any(f.startswith(p) for p in ALLOWLIST_PREFIXES)
    ]
    for f in offenders:
        errors.append(
            f"OUTSIDE ALLOWLIST: {f} — promo/* PRs may only touch: " + ", ".join(ALLOWLIST_PREFIXES)
        )

    manifests = [f for f in files if f.rsplit("/", 1)[-1] == MANIFEST_BASENAME]
    if len(manifests) != 1:
        errors.append(
            f"MANIFEST COUNT: expected exactly one {MANIFEST_BASENAME} in the "
            f"diff, found {len(manifests)}"
            + (f" ({', '.join(manifests)})" if manifests else "")
            + " — one promo PR promotes exactly one survivor."
        )
    elif not manifests[0].startswith(MANIFEST_DIR_PREFIX):
        errors.append(
            f"MANIFEST LOCATION: {manifests[0]} — the manifest must live under "
            f"{MANIFEST_DIR_PREFIX}<key>/{MANIFEST_BASENAME} "
            "(promotion_manifest.py MANIFEST_RELDIR contract)."
        )

    return errors


def changed_files(base: str, head: str, repo: Path) -> list[str]:
    """``git diff --name-only <base>...<head>`` in *repo* (raises on git error)."""
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...{head}"],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git diff failed (rc={proc.returncode}): {proc.stderr.strip()}")
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_promo_branch",
        description="Enforce the promo/<key> packet allowlist " "(LOCK-030 amendment 001 A1(c)).",
    )
    parser.add_argument("base", help="base ref (e.g. origin/main)")
    parser.add_argument("head", nargs="?", default="HEAD", help="head ref (default: HEAD)")
    parser.add_argument(
        "--repo", type=Path, default=Path("."), help="repo root to run git in (default: .)"
    )
    args = parser.parse_args(argv)

    try:
        files = changed_files(args.base, args.head, args.repo)
    except (RuntimeError, OSError) as exc:
        print(f"check_promo_branch: invocation error: {exc}", file=sys.stderr)
        return 2

    errors = check_files(files)
    if errors:
        for err in errors:
            print(f"check_promo_branch: {err}", file=sys.stderr)
        print(
            f"check_promo_branch: FAIL — {len(errors)} violation(s) in "
            f"{args.base}...{args.head}.",
            file=sys.stderr,
        )
        return 1

    print(
        f"check_promo_branch: PASS — {len(files)} file(s) in {args.base}...{args.head}, "
        "all allowlisted; exactly one promotion_manifest.yaml."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
