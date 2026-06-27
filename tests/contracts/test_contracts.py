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
    AccountEvent,
    AgentInput,
    AgentOutput,
    BrokerAdapter,
    HypothesisSpec,
    MarketState,
    OrderLeg,
    OrderResult,
    OrderSpec,
    Quote,
    RegimeAxis,
    RegimeCalendar,
    RegimeFeatures,
    RegimeSnapshot,
    RegimeState,
    TradingState,
)

# LOCK-028 broker contract payloads (frozen Pydantic models).
_LOCK_028_CONTRACTS: list[type[BaseModel]] = [
    AccountEvent,
    OrderLeg,
    OrderResult,
    OrderSpec,
    Quote,
]

# LOCK-046 EOD regime feature surface contracts (v1.0.0).
_LOCK_046_CONTRACTS: list[type[BaseModel]] = [
    RegimeAxis,
    RegimeCalendar,
    RegimeFeatures,
    RegimeSnapshot,
]

CONTRACTS: list[type[BaseModel]] = [
    AgentInput,
    AgentOutput,
    HypothesisSpec,
    MarketState,
    RegimeState,
    TradingState,
    *_LOCK_028_CONTRACTS,
    *_LOCK_046_CONTRACTS,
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
    assert (
        getattr(model, "__contract_version__", None) == "1.0.0"
    ), f"{model.__name__} is missing __contract_version__ == '1.0.0'"
    assert (
        getattr(model, "__contract_lock__", None) == "LOCK-003"
    ), f"{model.__name__} is missing __contract_lock__ == 'LOCK-003'"


@pytest.mark.parametrize("model", _LOCK_046_CONTRACTS, ids=lambda m: m.__name__)
def test_lock_046_contract_attributes(model: type[BaseModel]) -> None:
    """Every LOCK-046 regime feature contract carries v1.0.0 / LOCK-046 metadata."""
    assert (
        getattr(model, "__contract_version__", None) == "1.0.0"
    ), f"{model.__name__} is missing __contract_version__ == '1.0.0'"
    assert (
        getattr(model, "__contract_lock__", None) == "LOCK-046"
    ), f"{model.__name__} is missing __contract_lock__ == 'LOCK-046'"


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
    """MarketState.__contract_version__ must be '1.2.0' and lock must be 'LOCK-015'."""
    assert (
        getattr(MarketState, "__contract_version__", None) == "1.2.0"
    ), "MarketState.__contract_version__ must be '1.2.0' after PR-Q.4 (LOCK-015)"
    assert (
        getattr(MarketState, "__contract_lock__", None) == "LOCK-015"
    ), "MarketState.__contract_lock__ must be 'LOCK-015' after PR-Q.4"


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


# ---------------------------------------------------------------------------
# LOCK-028 broker contract tests
# ---------------------------------------------------------------------------

# BrokerAdapter is a Protocol (no model_json_schema), so it is attribute-tested
# rather than golden-snapshotted.
_LOCK_028_DECORATED: list[type] = [*_LOCK_028_CONTRACTS, BrokerAdapter]


@pytest.mark.parametrize("model", _LOCK_028_DECORATED, ids=lambda m: m.__name__)
def test_lock_028_contract_attributes(model: type) -> None:
    """Every LOCK-028 contract carries v1.0.0 / LOCK-028 metadata."""
    assert (
        getattr(model, "__contract_version__", None) == "1.0.0"
    ), f"{model.__name__} is missing __contract_version__ == '1.0.0'"
    assert (
        getattr(model, "__contract_lock__", None) == "LOCK-028"
    ), f"{model.__name__} is missing __contract_lock__ == 'LOCK-028'"


def _valid_leg() -> OrderLeg:
    return OrderLeg(occ_symbol="SPXW  250620P05000000", action="SELL_TO_OPEN", quantity=1)


def test_order_leg_quantity_must_be_positive() -> None:
    """Leg quantity is strictly positive."""
    with pytest.raises(ValidationError):
        OrderLeg(occ_symbol="SPXW  250620P05000000", action="SELL_TO_OPEN", quantity=0)


def test_order_spec_accepts_single_and_multi_leg() -> None:
    """Single-leg and two-leg (vertical) orders both construct."""
    single = OrderSpec(legs=[_valid_leg()], limit_price=Decimal("-0.05"))
    assert len(single.legs) == 1
    vertical = OrderSpec(
        legs=[
            OrderLeg(occ_symbol="SPXW  250620P05000000", action="SELL_TO_OPEN", quantity=1),
            OrderLeg(occ_symbol="SPXW  250620P04900000", action="BUY_TO_OPEN", quantity=1),
        ],
        limit_price=Decimal("0.40"),
    )
    assert len(vertical.legs) == 2


def test_order_spec_rejects_empty_legs() -> None:
    """Leg sanity: an order must carry at least one leg."""
    with pytest.raises(ValidationError):
        OrderSpec(legs=[], limit_price=Decimal("0.10"))


def test_order_spec_is_limit_day_only() -> None:
    """order_type is LIMIT-only and time_in_force is DAY-only in this contract version."""
    with pytest.raises(ValidationError):
        OrderSpec(legs=[_valid_leg()], order_type="MARKET", limit_price=Decimal("0.10"))  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        OrderSpec(legs=[_valid_leg()], time_in_force="GTC", limit_price=Decimal("0.10"))  # type: ignore[arg-type]
    spec = OrderSpec(legs=[_valid_leg()], limit_price=Decimal("0.10"))
    assert spec.order_type == "LIMIT"
    assert spec.time_in_force == "DAY"


def test_order_spec_and_payloads_are_frozen() -> None:
    """The LOCK-028 payload models are immutable."""
    spec = OrderSpec(legs=[_valid_leg()], limit_price=Decimal("0.10"))
    with pytest.raises((ValidationError, TypeError)):
        spec.limit_price = Decimal("0.20")  # type: ignore[misc]
    quote = Quote(
        symbol=".SPXW250620P5000",
        bid=Decimal("1.10"),
        ask=Decimal("1.20"),
        bid_size=Decimal("10"),
        ask_size=Decimal("12"),
        as_of=datetime(2026, 6, 8, 14, 30, tzinfo=UTC),
    )
    with pytest.raises((ValidationError, TypeError)):
        quote.bid = Decimal("1.15")  # type: ignore[misc]


def test_order_result_and_account_event_construct() -> None:
    """OrderResult and AccountEvent round-trip through construction."""
    res = OrderResult(
        order_id="dry_run",
        status="dry_run",
        submitted_at=datetime(2026, 6, 8, 14, 30, tzinfo=UTC),
    )
    assert res.status == "dry_run"
    assert res.message is None
    evt = AccountEvent(
        account="5WX01234",
        event_type="fill",
        as_of=datetime(2026, 6, 8, 14, 30, tzinfo=UTC),
        payload={"order_id": "123", "fill_price": "1.15"},
    )
    assert evt.event_type == "fill"


def test_broker_adapter_is_runtime_checkable_protocol() -> None:
    """BrokerAdapter is a runtime-checkable Protocol with the full method surface."""
    expected = {
        "get_accounts",
        "get_balances",
        "get_positions",
        "get_option_chain",
        "place_order",
        "cancel_order",
        "stream_quotes",
        "stream_account",
    }
    assert expected <= set(dir(BrokerAdapter))
