"""test_marketstate_v120_back_compat.py

Verify that a v1.1.x JSON snapshot (no provider_mode / as_of_source fields)
still parses correctly after the v1.2.0 additive bump (LOCK-015).

Back-compat is preserved because both new fields have safe defaults:
  provider_mode = "live"
  as_of_source  = {}
"""

from __future__ import annotations

import json

import pytest

from optionsr.contracts import MarketState

# A v1.1.x snapshot — deliberately omits provider_mode and as_of_source.
_V1_1_X_DICT = {
    "as_of": "2024-07-15T21:00:00Z",
    "session": "closed",
    "spx_last": "5631.22",
    "vix_last": "13.04",
    "realized_vol_5d": 0.098,
    "is_holiday": False,
    "spy_logret_lag1": 0.0012,
    "vix_slope": 1.8,
    "gex_total": 4.2e9,
    "gex_cp_ratio": 0.58,
    "vix_slope_available": True,
    "gex_available": True,
}


def test_v1_1x_snapshot_parses_without_error() -> None:
    """v1.1.x dict (no provider_mode / as_of_source) must parse as v1.2.0."""
    ms = MarketState.model_validate(_V1_1_X_DICT)
    assert ms.session == "closed"
    assert float(ms.spx_last) == pytest.approx(5631.22)


def test_v1_1x_provider_mode_defaults_to_live() -> None:
    """When provider_mode is absent, it defaults to 'live' (back-compat)."""
    ms = MarketState.model_validate(_V1_1_X_DICT)
    assert ms.provider_mode == "live"


def test_v1_1x_as_of_source_defaults_to_empty_dict() -> None:
    """When as_of_source is absent, it defaults to {} (back-compat)."""
    ms = MarketState.model_validate(_V1_1_X_DICT)
    assert ms.as_of_source == {}


def test_v1_1x_json_roundtrip() -> None:
    """model_validate(json.loads(json_str)) must work for a v1.1.x JSON string."""
    json_str = json.dumps(_V1_1_X_DICT)
    ms = MarketState.model_validate(json.loads(json_str))
    assert ms.provider_mode == "live"
    assert ms.as_of_source == {}
    assert ms.vix_slope_available is True


def test_v1_1x_all_original_fields_preserved() -> None:
    """All v1.1.x fields must round-trip without any change in value or type."""
    ms = MarketState.model_validate(_V1_1_X_DICT)
    assert ms.spy_logret_lag1 == pytest.approx(0.0012)
    assert ms.vix_slope == pytest.approx(1.8)
    assert ms.gex_total == pytest.approx(4.2e9)
    assert ms.gex_cp_ratio == pytest.approx(0.58)
    assert ms.gex_available is True
    assert ms.is_holiday is False
