#!/usr/bin/env python3
"""LOCK-040 — Per-quant charter lint.

Validates a ``quants/<quant_id>/charter.md`` file against the LOCK-040 contract:

- YAML frontmatter with required keys (D3).
- ``authority_class`` in the D2 enumeration.
- ``write_scope`` honouring the D4 invariants for the declared class.
- Presence of all five required prose sections (D3 items 1–5).
- Hybrid namespace rule sanity check (D6.3) — if ``hybrid``, the LLM-notes
  directory glob ``quants/<id>/notes/llm/**`` must appear in ``write_scope``.

Exits 0 on success. Exits non-zero with a precise message on the first
violation found.

Usage:

    python3 scripts/lint_quant_charter.py quants/<quant_id>/charter.md
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

__all__ = ["lint_charter", "main"]

_AUTHORITY_CLASSES = {"deterministic", "hybrid", "llm_advisory", "operator"}

_REQUIRED_KEYS = (
    "quant_id",
    "authority_class",
    "created_at",
    "lock_id",
    "write_scope",
    "read_scope",
    "artifact_kinds",
)

_REQUIRED_SECTIONS = (
    "## Mandate",
    "## Authority boundary",
    "## Termination",
)

# Paths that deterministic/hybrid quants may NEVER include in write_scope.
_FORBIDDEN_FOR_DET_HYB = (
    "src/optionsr/agents/broker/",
    "src/optionsr/contracts.py",
    "lib/optionsr/afml/gates.py",  # tolerated alias
    "src/optionsr/lib/afml/gates.py",
    "models/registry.yaml",
    "optionsr_logs/decisions/",
)

# Allowed write_scope roots for llm_advisory quants.
_ALLOWED_FOR_LLM_ADVISORY_PREFIXES = (
    "quants/",
    "optionsr_logs/memos/",
    "optionsr_logs/soft_signals/",
)

_ARTIFACT_KINDS_ALLOWED = {
    "code",
    "config",
    "memo",
    "audit",
    "board_report",
    "lock_draft",
}


class CharterLintError(Exception):
    """Raised on the first lint violation; carries a precise message."""


def _extract_frontmatter_and_body(text: str) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        raise CharterLintError("frontmatter missing: file must start with '---'")
    # Find closing '---' on its own line after the first.
    end = text.find("\n---\n", 4)
    if end == -1:
        raise CharterLintError("frontmatter missing: no closing '---' line found")
    fm_raw = text[4:end]
    body = text[end + 5:]
    try:
        fm = yaml.safe_load(fm_raw)
    except yaml.YAMLError as exc:
        raise CharterLintError(f"frontmatter YAML parse error: {exc}") from exc
    if not isinstance(fm, dict):
        raise CharterLintError("frontmatter must be a YAML mapping")
    return fm, body


def _validate_required_keys(fm: dict[str, object]) -> None:
    missing = [k for k in _REQUIRED_KEYS if k not in fm]
    if missing:
        raise CharterLintError(
            f"frontmatter missing required keys: {', '.join(missing)}"
        )


def _validate_authority_class(fm: dict[str, object]) -> str:
    ac = fm["authority_class"]
    if not isinstance(ac, str) or ac not in _AUTHORITY_CLASSES:
        raise CharterLintError(
            f"authority_class invalid: {ac!r}; "
            f"must be one of {sorted(_AUTHORITY_CLASSES)}"
        )
    return ac


def _validate_artifact_kinds(fm: dict[str, object]) -> None:
    ak = fm["artifact_kinds"]
    if not isinstance(ak, list) or not all(isinstance(x, str) for x in ak):
        raise CharterLintError("artifact_kinds must be a list of strings")
    bad = [x for x in ak if x not in _ARTIFACT_KINDS_ALLOWED]
    if bad:
        raise CharterLintError(
            f"artifact_kinds contains unknown values: {bad}; "
            f"allowed: {sorted(_ARTIFACT_KINDS_ALLOWED)}"
        )


def _validate_quant_id(fm: dict[str, object], file_path: Path) -> str:
    qid = fm["quant_id"]
    if not isinstance(qid, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", qid):
        raise CharterLintError(
            f"quant_id invalid: {qid!r}; must be snake_case ([a-z][a-z0-9_]*)"
        )
    # Directory containing the charter must match quant_id (unless under tests/).
    parent = file_path.parent.name
    if parent != qid and "fixtures" not in file_path.parts:
        raise CharterLintError(
            f"quant_id {qid!r} does not match parent directory {parent!r}"
        )
    return qid


def _validate_write_scope(
    fm: dict[str, object], authority_class: str, quant_id: str
) -> None:
    ws = fm["write_scope"]
    if not isinstance(ws, list) or not all(isinstance(x, str) for x in ws):
        raise CharterLintError("write_scope must be a list of strings")

    if authority_class == "operator":
        return  # operator has unrestricted write_scope

    if authority_class in ("deterministic", "hybrid"):
        for pattern in ws:
            for forbidden in _FORBIDDEN_FOR_DET_HYB:
                if pattern.startswith(forbidden) or pattern.startswith(
                    "**/" + forbidden
                ):
                    raise CharterLintError(
                        f"write_scope entry {pattern!r} forbidden for "
                        f"{authority_class!r}: includes {forbidden!r}"
                    )

    if authority_class == "llm_advisory":
        for pattern in ws:
            if not any(
                pattern.startswith(p) for p in _ALLOWED_FOR_LLM_ADVISORY_PREFIXES
            ):
                raise CharterLintError(
                    f"write_scope entry {pattern!r} not allowed for "
                    f"llm_advisory; must start with one of "
                    f"{_ALLOWED_FOR_LLM_ADVISORY_PREFIXES}"
                )

    if authority_class == "hybrid":
        # D6.3: LLM-notes namespace must be claimed.
        expected = f"quants/{quant_id}/notes/llm/**"
        if expected not in ws:
            raise CharterLintError(
                f"hybrid quant must include {expected!r} in write_scope "
                f"(LOCK-040 D6.3 hybrid namespace rule)"
            )


def _validate_sections(body: str) -> None:
    for header in _REQUIRED_SECTIONS:
        if header not in body:
            raise CharterLintError(f"required section missing: {header}")
    if not re.search(r"^# Quant Charter — ", body, re.MULTILINE):
        raise CharterLintError(
            "required H1 missing: '# Quant Charter — <quant_id>'"
        )


def lint_charter(file_path: Path) -> None:
    """Validate a charter file. Raise ``CharterLintError`` on first violation."""
    if not file_path.is_file():
        raise CharterLintError(f"file not found: {file_path}")
    text = file_path.read_text(encoding="utf-8")
    fm, body = _extract_frontmatter_and_body(text)
    _validate_required_keys(fm)
    quant_id = _validate_quant_id(fm, file_path)
    ac = _validate_authority_class(fm)
    _validate_artifact_kinds(fm)
    _validate_write_scope(fm, ac, quant_id)
    _validate_sections(body)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(
            "usage: lint_quant_charter.py <quants/<quant_id>/charter.md>",
            file=sys.stderr,
        )
        return 2
    path = Path(argv[1])
    try:
        lint_charter(path)
    except CharterLintError as exc:
        print(f"LOCK-040 charter lint: {exc}", file=sys.stderr)
        return 1
    print(f"LOCK-040 charter lint: OK ({path})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
