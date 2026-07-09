"""Parity guard: forbidden_imports.yaml mirrors pyproject Contract 1 (LOCK-007).

The enforcement source of truth is pyproject.toml [tool.importlinter] contract
"Three-groups isolation", run in CI by .github/workflows/import_linter.yml. The
repo-root forbidden_imports.yaml is the declarative doctrine artifact named by
docs/HANDOFF_STATE.md TECH DEBT #3 (operator decision 2026-07-08: mirror +
parity test, no second rule system). This test fails on ANY drift between the
two so neither can be edited alone.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[1]
_YAML_PATH = _REPO_ROOT / "forbidden_imports.yaml"
_PYPROJECT_PATH = _REPO_ROOT / "pyproject.toml"
_CONTRACT_NAME = "Three-groups isolation"


def _load_mirror() -> dict[str, Any]:
    assert _YAML_PATH.is_file(), f"forbidden_imports.yaml missing at {_YAML_PATH}"
    doc = yaml.safe_load(_YAML_PATH.read_text(encoding="utf-8"))
    assert isinstance(doc, dict), "forbidden_imports.yaml must be a mapping"
    return doc


def _contract_layers() -> list[str]:
    doc = tomllib.loads(_PYPROJECT_PATH.read_text(encoding="utf-8"))
    contracts = doc["tool"]["importlinter"]["contracts"]
    matches = [c for c in contracts if c.get("name") == _CONTRACT_NAME]
    assert len(matches) == 1, (
        f"expected exactly one [tool.importlinter] contract named {_CONTRACT_NAME!r}, "
        f"found {len(matches)}"
    )
    contract = matches[0]
    assert (
        contract["type"] == "layers"
    ), f"contract {_CONTRACT_NAME!r} must be type='layers', got {contract['type']!r}"
    return list(contract["layers"])


def test_mirror_layers_match_contract_1_exactly() -> None:
    """The YAML layer list is byte-identical to Contract 1's — order included."""
    assert _load_mirror()["layers"] == _contract_layers()


def test_mirror_declares_the_enforcement_source_of_truth() -> None:
    enforcement = _load_mirror()["enforcement"]
    assert enforcement["tool"] == "import-linter"
    assert enforcement["config"] == "pyproject.toml"
    assert enforcement["contract"] == _CONTRACT_NAME
    assert enforcement["ci"] == ".github/workflows/import_linter.yml"
    assert (_REPO_ROOT / enforcement["ci"]).is_file(), "CI workflow moved or deleted"


def test_mirror_schema_and_lock_citation() -> None:
    doc = _load_mirror()
    assert doc["schema_version"] == 1
    assert doc["lock"] == "LOCK-007"
    assert (_REPO_ROOT / "optionsr_logs" / "decisions" / "LOCK-007.md").is_file()
