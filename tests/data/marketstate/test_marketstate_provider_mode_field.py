"""test_marketstate_provider_mode_field.py

Verify the provider_mode field behaviour (LOCK-015 / PR-Q.4):
  - default is "live"
  - explicit "historical" works
  - any other value raises ValidationError
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from optionsr.contracts import MarketState

_BASE = {
    "as_of": datetime(2024, 7, 15, 21, 0, 0, tzinfo=UTC),
    "session": "closed",
    "spx_last": Decimal("5631.22"),
    "vix_last": Decimal("13.04"),
    "realized_vol_5d": 0.098,
    "is_holiday": False,
}


def test_provider_mode_default_is_live() -> None:
    """Constructing MarketState without provider_mode gives 'live'."""
    ms = MarketState(**_BASE)
    assert ms.provider_mode == "live"


def test_provider_mode_explicit_live() -> None:
    """Explicit provider_mode='live' is accepted."""
    ms = MarketState(**_BASE, provider_mode="live")
    assert ms.provider_mode == "live"


def test_provider_mode_historical_accepted() -> None:
    """provider_mode='historical' is accepted and round-trips."""
    ms = MarketState(**_BASE, provider_mode="historical")
    assert ms.provider_mode == "historical"


def test_provider_mode_invalid_raises() -> None:
    """Any value other than 'live' or 'historical' raises ValidationError."""
    with pytest.raises(ValidationError):
        MarketState(**_BASE, provider_mode="backtest")  # type: ignore[arg-type]


def test_provider_mode_none_raises() -> None:
    """provider_mode=None raises ValidationError (field is not Optional)."""
    with pytest.raises(ValidationError):
        MarketState(**_BASE, provider_mode=None)  # type: ignore[arg-type]


def test_as_of_source_default_is_empty_dict() -> None:
    """as_of_source defaults to {} when not provided."""
    ms = MarketState(**_BASE)
    assert ms.as_of_source == {}


def test_as_of_source_accepts_string_dict() -> None:
    """as_of_source accepts a dict[str, str] mapping source_name -> manifest_uri."""
    audit = {
        "cores": "s3://optionsrr-703-research-569016464204/historical/SPY/cores/yyyy=2024/mm=07/SPY_cores_2024-07.parquet.manifest.json",
        "hvs": "s3://optionsrr-703-research-569016464204/historical/SPY/hvs/yyyy=2024/mm=07/SPY_hvs_2024-07.parquet.manifest.json",
    }
    ms = MarketState(**_BASE, provider_mode="historical", as_of_source=audit)
    assert ms.as_of_source["cores"] == audit["cores"]
    assert ms.as_of_source["hvs"] == audit["hvs"]


def test_market_state_still_frozen_v120() -> None:
    """MarketState must remain frozen (immutable) after the v1.2.0 extension."""
    ms = MarketState(**_BASE, provider_mode="historical")
    with pytest.raises((ValidationError, TypeError)):
        ms.provider_mode = "live"  # type: ignore[misc]
