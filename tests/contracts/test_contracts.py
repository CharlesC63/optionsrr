"""Tests for `src/optionsr/contracts.py` and `src/optionsr/lib/stable.py`.

Two suites:

1. Golden-file JSON schema snapshots per LOCK-003 contract. On first run the
   golden file is written and the test passes (with a warning); on subsequent
   runs the schema string must equal the golden file exactly. Any drift is a
   contract change and per LOCK-003 requires a new LOCK + version bump in the
   same PR.

2. Decorator-attribute checks: every contract carries the expected
   ``__contract_version__`` and ``__contract_lock__`` attributes.
   MarketState was bumped to v1.1.0 (LOCK-010) in PR-P.2.3; all other
   contracts remain at v1.0.0 (LOCK-003).
"""

from __future__ import annotations

import difflib
import json
import warnings
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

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

# Contracts still at v1.0.0 / LOCK-003 (all except MarketState).
_V1_0_0_CONTRACTS: list[type[BaseModel]] = [
    AgentInput,
    AgentOutput,
    HypothesisSpec,
    RegimeState,
    TradingState,
]

GOLDEN_DIR = Path(__file__).parent / "golden"


def _canonical_schema(model: type[BaseModel]) -> str:
    """Deterministic JSON-schema string used for the golden file."""
    schema = model.model_json_schema()
    return json.dumps(schema, sort_keys=True, indent=2) + "\n"


# ---------------------------------------------------------------------------
# Helper — minimal valid MarketState (original 6 fields only).
# ---------------------------------------------------------------------------
_BASE_MARKET_STATE_KWARGS: dict = {
    "as_of": datetime(2026, 5, 20, 14, 30, tzinfo=UTC),
    "session": "rth",
    "spx_last": Decimal("5100.00"),
    "vix_last": Decimal("18.50"),
    "realized_vol_5d": 0.012,
    "is_holiday": False,
}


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


@pytest.mark.parametrize("model", _V1_0_0_CONTRACTS, ids=lambda m: m.__name__)
def test_contract_attributes(model: type[BaseModel]) -> None:
    """Contracts not yet bumped must carry LOCK-003 / v1.0.0 metadata."""
    assert getattr(model, "__contract_version__", None) == "1.0.0", (
        f"{model.__name__} is missing __contract_version__ == '1.0.0'"
    )
    assert getattr(model, "__contract_lock__", None) == "LOCK-003", (
        f"{model.__name__} is missing __contract_lock__ == 'LOCK-003'"
    )


# ---------------------------------------------------------------------------
# MarketState v1.1.0 tests (PR-P.2.3, LOCK-010)
# ---------------------------------------------------------------------------

def test_market_state_v1_1_0_construct_with_defaults() -> None:
    """Backward compat: MarketState constructed with only the original 6 fields must work.

    All 6 new v1.1.0 fields carry safe defaults and must not be required.
    """
    ms = MarketState(**_BASE_MARKET_STATE_KWARGS)
    assert ms.session == "rth"
    assert ms.spx_last == Decimal("5100.00")
    assert ms.vix_last == Decimal("18.50")
    assert ms.realized_vol_5d == 0.012
    assert ms.is_holiday is False


def test_market_state_v1_1_0_construct_with_all_fields() -> None:
    """All 12 fields must round-trip correctly through construction."""
    ms = MarketState(
        **_BASE_MARKET_STATE_KWARGS,
        spy_logret_lag1=0.005,
        vix_slope=2.3,
        gex_total=4.5e9,
        gex_cp_ratio=0.62,
        vix_slope_available=True,
        gex_available=True,
    )
    assert ms.spy_logret_lag1 == pytest.approx(0.005)
    assert ms.vix_slope == pytest.approx(2.3)
    assert ms.gex_total == pytest.approx(4.5e9)
    assert ms.gex_cp_ratio == pytest.approx(0.62)
    assert ms.vix_slope_available is True
    assert ms.gex_available is True


def test_market_state_version_bumped_to_v1_1_0() -> None:
    """MarketState.__contract_version__ must be '1.1.0' and lock must be 'LOCK-010'."""
    assert getattr(MarketState, "__contract_version__", None) == "1.1.0", (
        "MarketState.__contract_version__ must be '1.1.0' after PR-P.2.3 (LOCK-010)"
    )
    assert getattr(MarketState, "__contract_lock__", None) == "LOCK-010", (
        "MarketState.__contract_lock__ must be 'LOCK-010' after PR-P.2.3"
    )


def test_market_state_new_fields_default_none_and_false() -> None:
    """Bare construction must yield None for optional floats and False for availability flags."""
    ms = MarketState(**_BASE_MARKET_STATE_KWARGS)
    assert ms.spy_logret_lag1 is None
    assert ms.vix_slope is None
    assert ms.gex_total is None
    assert ms.gex_cp_ratio is None
    assert ms.vix_slope_available is False
    assert ms.gex_available is False


def test_market_state_frozen_after_extension() -> None:
    """MarketState must remain frozen (immutable) after the v1.1.0 extension."""
    ms = MarketState(**_BASE_MARKET_STATE_KWARGS)
    with pytest.raises((ValidationError, TypeError)):
        ms.is_holiday = True  # type: ignore[misc]
