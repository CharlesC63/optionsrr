"""Lint quants/_registry.yaml under LOCK-041 §D6.

Validates:
- YAML well-formed.
- Top-level shape: { version: 1, quants: [...] }.
- Each quant entry: required keys {id, authority_class, created_at,
  lock_ref, status, retired_at, retired_lock_ref}.
- `id` matches ^[a-z][a-z0-9_-]{1,30}$.
- No duplicate `id` in the file.
- `authority_class` is one of {llm_advisory, hybrid, deterministic, operator}.
  (operator is reserved for the operator charter, never appears in
  _registry.yaml — flagged as error.)
- `status` is one of {active, retired}.
- When status==retired, retired_at and retired_lock_ref must be set.
- When status==active, retired_at and retired_lock_ref must be null.

Optional --base flag enables immutability check: compares against an
older copy of the registry (e.g. `git show origin/main:quants/_registry.yaml`)
and verifies that immutable fields {id, authority_class, created_at,
lock_ref} on existing entries are unchanged.

Exit codes:
  0 — clean
  1 — lint failure
  2 — bad invocation
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - dependency missing
    print(f"lint_quant_registry: PyYAML required ({exc})", file=sys.stderr)
    sys.exit(2)


ID_REGEX = re.compile(r"^[a-z][a-z0-9_-]{1,30}$")
VALID_AUTHORITY_CLASSES = {"llm_advisory", "hybrid", "deterministic"}
VALID_STATUSES = {"active", "retired"}
IMMUTABLE_FIELDS = ("id", "authority_class", "created_at", "lock_ref")
REQUIRED_FIELDS = (
    "id",
    "authority_class",
    "created_at",
    "lock_ref",
    "status",
    "retired_at",
    "retired_lock_ref",
)


class LintError(Exception):
    """Raised when the registry fails a lint check."""


def _load_yaml(text: str, label: str) -> Any:
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise LintError(f"{label}: YAML parse error: {exc}") from exc


def _validate_shape(data: Any, label: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise LintError(f"{label}: top-level must be a mapping, got {type(data).__name__}")
    if data.get("version") != 1:
        raise LintError(f"{label}: version must be 1, got {data.get('version')!r}")
    quants = data.get("quants")
    if not isinstance(quants, list):
        raise LintError(f"{label}: 'quants' must be a list, got {type(quants).__name__}")
    return data


def _validate_entry(entry: Any, index: int, label: str) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise LintError(f"{label}: quants[{index}] must be a mapping")
    missing = [k for k in REQUIRED_FIELDS if k not in entry]
    if missing:
        raise LintError(
            f"{label}: quants[{index}] missing required keys: {', '.join(missing)}"
        )
    qid = entry["id"]
    if not isinstance(qid, str) or not ID_REGEX.match(qid):
        raise LintError(
            f"{label}: quants[{index}].id={qid!r} fails regex {ID_REGEX.pattern}"
        )
    auth = entry["authority_class"]
    if auth not in VALID_AUTHORITY_CLASSES:
        raise LintError(
            f"{label}: quants[{index}].authority_class={auth!r} not in {sorted(VALID_AUTHORITY_CLASSES)}"
        )
    status = entry["status"]
    if status not in VALID_STATUSES:
        raise LintError(
            f"{label}: quants[{index}].status={status!r} not in {sorted(VALID_STATUSES)}"
        )
    retired_at = entry["retired_at"]
    retired_lock = entry["retired_lock_ref"]
    if status == "retired":
        if retired_at is None or retired_lock is None:
            raise LintError(
                f"{label}: quants[{index}] status=retired requires retired_at AND retired_lock_ref"
            )
    else:  # active
        if retired_at is not None or retired_lock is not None:
            raise LintError(
                f"{label}: quants[{index}] status=active must have null retired_at and retired_lock_ref"
            )
    return entry


def _check_no_duplicates(quants: list[dict[str, Any]], label: str) -> None:
    seen: set[str] = set()
    for i, q in enumerate(quants):
        qid = q["id"]
        if qid in seen:
            raise LintError(f"{label}: duplicate quant id {qid!r} at index {i}")
        seen.add(qid)


def _check_immutability(
    current: dict[str, Any], base: dict[str, Any], label: str
) -> None:
    base_by_id = {q["id"]: q for q in base.get("quants", []) if isinstance(q, dict) and "id" in q}
    for i, q in enumerate(current["quants"]):
        qid = q["id"]
        if qid not in base_by_id:
            continue  # new entry; immutability does not apply yet
        prior = base_by_id[qid]
        for field in IMMUTABLE_FIELDS:
            if q.get(field) != prior.get(field):
                raise LintError(
                    f"{label}: quants[{i}] (id={qid!r}) immutable field "
                    f"{field!r} changed: {prior.get(field)!r} -> {q.get(field)!r}"
                )


def lint(current_text: str, base_text: str | None = None) -> None:
    """Run all checks. Raises LintError on failure."""
    current = _validate_shape(_load_yaml(current_text, "current"), "current")
    for i, e in enumerate(current["quants"]):
        _validate_entry(e, i, "current")
    _check_no_duplicates(current["quants"], "current")
    if base_text is not None:
        base = _validate_shape(_load_yaml(base_text, "base"), "base")
        _check_immutability(current, base, "current")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint quants/_registry.yaml under LOCK-041.")
    parser.add_argument(
        "--registry",
        type=Path,
        default=Path("quants/_registry.yaml"),
        help="Path to the current registry file.",
    )
    parser.add_argument(
        "--base",
        type=Path,
        default=None,
        help="Optional path to base/prior registry for immutability check.",
    )
    args = parser.parse_args(argv)
    if not args.registry.is_file():
        print(f"lint_quant_registry: {args.registry} not found", file=sys.stderr)
        return 2
    current_text = args.registry.read_text(encoding="utf-8")
    base_text = args.base.read_text(encoding="utf-8") if args.base else None
    try:
        lint(current_text, base_text)
    except LintError as exc:
        print(f"lint_quant_registry: FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"lint_quant_registry: OK ({args.registry})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
