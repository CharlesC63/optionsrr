"""Lint a quant branch's diff against their charter's write_scope.

LOCK-041 §D4 — write-scope enforcement (point 1: local hook; point 2: CI).

Given:
- Quant id (extracted from branch ref or passed explicitly)
- Base ref (default: origin/main)
- Head ref (default: HEAD)

Verifies every file in the diff is inside the quant's `write_scope`
declared in `quants/<id>/charter.yaml`. Also enforces LOCK-040 §D4
forbidden paths regardless of write_scope (deterministic / hybrid /
llm_advisory cannot touch broker code, contracts.py, gates.py, model
registry, or decisions).

Glob semantics: Python fnmatch on POSIX-style paths. `**` is NOT
glob-recursive in fnmatch — instead, a pattern ending in `/**` is
expanded to a prefix match (anything starting with the prefix).
A pattern ending in `/*` matches one level only. Bare patterns use
fnmatch directly.

Exit codes:
  0 — clean
  1 — lint failure (out-of-scope or forbidden file in diff)
  2 — invocation error (charter missing, malformed, bad id)
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    print(f"lint_quant_write_scope: PyYAML required ({exc})", file=sys.stderr)
    sys.exit(2)


ID_REGEX = re.compile(r"^[a-z][a-z0-9_-]{1,30}$")

# LOCK-040 §D4 forbidden paths — blocked for all non-operator authority classes.
# Every entry must match a real repo path, except entries explicitly annotated
# as intentional shadow-path guards (tests/quants/test_lint_quant_write_scope.py
# enforces this).
FORBIDDEN_PATTERNS = (
    "src/optionsr/agents/broker/**",
    "src/optionsr/contracts.py",
    "src/optionsr/lib/afml/gates.py",
    # LOCK-040 §D4 writes the gate path as "lib/afml/gates.py" (repo-root
    # shorthand; no file exists at that literal path today). Kept as an
    # intentional shadow-path guard so a diff can never smuggle a copy of
    # gates.py at the shorthand location.
    "lib/afml/gates.py",
    "models/registry.yaml",
    "optionsr_logs/decisions/**",
)


class LintError(Exception):
    """Raised when the diff fails a lint check."""


def _match_pattern(path: str, pattern: str) -> bool:
    """Match `path` against `pattern` with simple `**` recursive semantics."""
    if pattern.endswith("/**"):
        prefix = pattern[:-3]
        # prefix match: path equals prefix OR path starts with prefix + '/'
        return path == prefix or path.startswith(prefix + "/")
    if pattern == "**":
        return True
    return fnmatch.fnmatchcase(path, pattern)


def _matches_any(path: str, patterns: list[str]) -> bool:
    return any(_match_pattern(path, p) for p in patterns)


def _load_charter(repo_root: Path, quant_id: str) -> dict[str, Any]:
    if not ID_REGEX.match(quant_id):
        raise LintError(f"quant_id={quant_id!r} fails regex {ID_REGEX.pattern}")
    charter_path = repo_root / "quants" / quant_id / "charter.yaml"
    if not charter_path.is_file():
        raise LintError(f"charter not found at {charter_path}")
    try:
        data = yaml.safe_load(charter_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise LintError(f"charter YAML parse error: {exc}") from exc
    if not isinstance(data, dict):
        raise LintError("charter must be a mapping")
    if "write_scope" not in data:
        raise LintError("charter missing 'write_scope'")
    scope = data["write_scope"]
    if not isinstance(scope, list) or not all(isinstance(p, str) for p in scope):
        raise LintError("charter 'write_scope' must be a list of strings")
    if "authority_class" not in data:
        raise LintError("charter missing 'authority_class'")
    return data


def _diff_files(repo_root: Path, base: str, head: str) -> list[str]:
    cmd = ["git", "diff", "--name-only", f"{base}...{head}"]
    proc = subprocess.run(
        cmd,
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise LintError(f"git diff failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return [line for line in proc.stdout.splitlines() if line]


def check_files(
    files: list[str],
    write_scope: list[str],
    authority_class: str,
) -> list[str]:
    """Return the list of violations. Empty list means clean."""
    violations: list[str] = []
    for f in files:
        # Forbidden paths (LOCK-040 §D4) — block for all non-operator classes.
        if authority_class != "operator" and _matches_any(f, list(FORBIDDEN_PATTERNS)):
            violations.append(f"FORBIDDEN: {f} (LOCK-040 §D4 immutable path)")
            continue
        if not _matches_any(f, write_scope):
            violations.append(f"OUT-OF-SCOPE: {f} (not in write_scope)")
    return violations


def lint(
    repo_root: Path,
    quant_id: str,
    base: str,
    head: str,
) -> None:
    charter = _load_charter(repo_root, quant_id)
    files = _diff_files(repo_root, base, head)
    violations = check_files(files, charter["write_scope"], charter["authority_class"])
    if violations:
        raise LintError("diff violates write_scope:\n  " + "\n  ".join(violations))


def _extract_quant_id_from_ref(ref: str) -> str | None:
    m = re.match(r"^(?:refs/heads/)?quant/([a-z][a-z0-9_-]{1,30})$", ref)
    return m.group(1) if m else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint a quant branch's diff against charter write_scope."
    )
    parser.add_argument("--quant-id", default=None, help="Quant id (overrides --branch).")
    parser.add_argument(
        "--branch",
        default=None,
        help="Branch ref of the form quant/<id> (used if --quant-id not given).",
    )
    parser.add_argument("--base", default="origin/main", help="Base ref for diff.")
    parser.add_argument("--head", default="HEAD", help="Head ref for diff.")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path.cwd(),
        help="Repo root (default: cwd).",
    )
    args = parser.parse_args(argv)

    quant_id = args.quant_id
    if quant_id is None and args.branch is not None:
        quant_id = _extract_quant_id_from_ref(args.branch)
    if quant_id is None:
        print(
            "lint_quant_write_scope: --quant-id or --branch=quant/<id> required",
            file=sys.stderr,
        )
        return 2

    try:
        lint(args.repo_root, quant_id, args.base, args.head)
    except LintError as exc:
        print(f"lint_quant_write_scope: FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"lint_quant_write_scope: OK (quant={quant_id}, {args.base}...{args.head})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
