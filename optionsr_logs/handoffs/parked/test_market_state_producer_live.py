"""Live integration test for build_market_state (PR-P.2.3.b).

SKIPPED by default.  Only runs when the environment variable
``OPTIONSRR_LIVE_TESTS=1`` is set.  Requires live ORATS + UW credentials.

This is a smoke test, NOT a CI gate.  It verifies that the producer
function can round-trip against the real APIs and return a populated
MarketState without raising.  It does NOT assert specific numeric values
(live feed values change every second).

Usage:
    OPTIONSRR_LIVE_TESTS=1 pytest tests/integration/test_market_state_producer_live.py -v

LOCK references: LOCK-007, LOCK-010.
"""

from __future__ import annotations

import math
import os
from datetime import UTC, datetime
from decimal import Decimal

import pytest

pytestmark = pytest.mark.live


def _live_tests_enabled() -> bool:
    return os.environ.get("OPTIONSRR_LIVE_TESTS", "0") == "1"


@pytest.mark.skipif(
    not _live_tests_enabled(),
    reason="Set OPTIONSRR_LIVE_TESTS=1 to run live integration tests",
)
def test_build_market_state_live_smoke() -> None:
    """Smoke: build_market_state returns a valid MarketState from real feeds.

    Does not assert specific numeric values; asserts structural validity only.
    """
    from optionsr.data.market_state_producer import build_market_state

    as_of = datetime.now(UTC)
    state = build_market_state(as_of)

    # as_of preserved
    assert state.as_of == as_of

    # Session is a valid label
    assert state.session in {"pre", "rth", "post", "closed"}

    # Mandatory numeric fields are non-zero Decimals
    assert isinstance(state.spx_last, Decimal)
    assert state.spx_last > 0
    assert isinstance(state.vix_last, Decimal)
    assert state.vix_last > 0

    # realized_vol_5d is finite and positive
    assert math.isfinite(state.realized_vol_5d)
    assert state.realized_vol_5d >= 0.0

    # is_holiday is a bool
    assert isinstance(state.is_holiday, bool)

    # Availability flags are booleans
    assert isinstance(state.vix_slope_available, bool)
    assert isinstance(state.gex_available, bool)

    # If available, the corresponding fields should be non-None
    if state.vix_slope_available:
        assert state.vix_slope is not None
        assert math.isfinite(state.vix_slope)

    if state.gex_available:
        assert state.gex_total is not None
        assert math.isfinite(state.gex_total)
        assert state.gex_cp_ratio is not None
        assert 0.0 <= state.gex_cp_ratio <= 1.0

    # Pydantic frozen model — immutability check
    from pydantic import ValidationError as PydanticValidationError

    with pytest.raises(PydanticValidationError, match="frozen_instance"):
        state.session = "pre"  # type: ignore[misc]
