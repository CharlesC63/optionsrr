"""Tests for `src/optionsr/contracts.py` and `src/optionsr/lib/stable.py`.

Two suites:

1. Golden-file JSON schema snapshots per LOCK-003 contract. On first run the
   golden file is written and the test passes (with a warning); on subsequent
   runs the schema string must equal the golden file exactly. Any drift is a
   contract change and per LOCK-003 requires a new LOCK + version bump in the
   same PR.

2. Decorator-attribute checks: every contract carries
   ``__contract_version__ == "1.0.0"`` and ``__contract_lock__ == "LOCK-003"``.
"""

from __future__ import annotations

import difflib
import json
import warnings
from pathlib import Path

import pytest
from pydantic import BaseModel

from optionsr.contracts import (
    AgentInput,
    AgentOutput,
    HypothesisSpec,
    MarketState,
    RegimeState,
    TradingState,
)

CONTRACTS: list[type[BaseModel]] = [
    AgentInput,
    AgentOutput,
    HypothesisSpec,
    MarketState,
    RegimeState,
    TradingState,
]

GOLDEN_DIR = Path(__file__).parent / "golden"


def _canonical_schema(model: type[BaseModel]) -> str:
    """Deterministic JSON-schema string used for the golden file."""
    schema = model.model_json_schema()
    return json.dumps(schema, sort_keys=True, indent=2) + "\n"


@pytest.mark.parametrize("model", CONTRACTS, ids=lambda m: m.__name__)
def test_schema_matches_golden(model: type[BaseModel]) -> None:
    """Assert each contract's JSON schema is byte-identical to its golden file.

    First-run behaviour: if the golden file does not exist, write it and emit
    a warning. The test passes so the golden can be checked in alongside the
    contract change.
    """
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    golden_path = GOLDEN_DIR / f"{model.__name__}.json"
    actual = _canonical_schema(model)

    if not golden_path.exists():
        golden_path.write_text(actual, encoding="utf-8")
        warnings.warn(
            f"golden created: {golden_path}",
            stacklevel=2,
        )
        return

    expected = golden_path.read_text(encoding="utf-8")
    if actual != expected:
        diff = "".join(
            difflib.unified_diff(
                expected.splitlines(keepends=True),
                actual.splitlines(keepends=True),
                fromfile=f"golden/{model.__name__}.json",
                tofile=f"<live>/{model.__name__}",
            )
        )
        raise AssertionError(
            f"Schema drift for {model.__name__}. "
            "Per LOCK-003, any signature change requires a new LOCK + "
            "version bump in the same PR.\n\n" + diff
        )


@pytest.mark.parametrize("model", CONTRACTS, ids=lambda m: m.__name__)
def test_contract_attributes(model: type[BaseModel]) -> None:
    """Every contract must carry LOCK-003 version + lock metadata."""
    assert getattr(model, "__contract_version__", None) == "1.0.0", (
        f"{model.__name__} is missing __contract_version__ == '1.0.0'"
    )
    assert getattr(model, "__contract_lock__", None) == "LOCK-003", (
        f"{model.__name__} is missing __contract_lock__ == 'LOCK-003'"
    )
