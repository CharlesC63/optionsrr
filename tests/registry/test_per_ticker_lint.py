"""Tests for ``scripts.per_ticker_lint``.

Mirrors the structure of ``tests/registry/test_feature_card_lint.py``:
unit-tests the Pydantic v2 schema + business-rule cross-checks against
fixtures written into ``tmp_path``.

This module deliberately does NOT depend on the real ``config/universe.yaml``
or ``feature_registry/cards/`` — every test builds the minimum surface it
needs in a temporary directory. The script-under-test is imported, then
its module-level path constants are monkey-patched to point at the temp
tree.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

# Module-under-test imported lazily inside fixtures so monkey-patch is safe.


# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------


def _write_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False)


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Build a minimal repo tree under tmp_path and rebind the linter's paths."""
    per_ticker = tmp_path / "feature_registry" / "per_ticker"
    cards = tmp_path / "feature_registry" / "cards"
    config = tmp_path / "config"
    per_ticker.mkdir(parents=True)
    cards.mkdir(parents=True)
    config.mkdir(parents=True)

    _write_yaml(
        config / "universe.yaml",
        {
            "schema_version": "1.0",
            "version": "v1-test",
            "tickers": ["SPY", "AAPL"],
        },
    )

    # Two cards: one stationary (ineligible for frac_diff), one non_stationary (eligible).
    _write_yaml(
        cards / "f1.yaml",
        {
            "feature_id": "f1",
            "indicator": "S_IV",
            "sub_part": "test_iv",
            "description": "x",
            "lineage": "y",
            "implementation_uri": "z",
            "ticker_scope": ["ALL_40_UNIVERSE"],
            "timeframe": "1d",
            "stationarity": "stationary",
            "trial_count": 0,
        },
    )
    _write_yaml(
        cards / "f8.yaml",
        {
            "feature_id": "f8",
            "indicator": "S_FLOW",
            "sub_part": "aggressive_flow",
            "description": "x",
            "lineage": "y",
            "implementation_uri": "z",
            "ticker_scope": ["ALL_40_UNIVERSE"],
            "timeframe": "1m",
            "stationarity": "non_stationary",
            "trial_count": 0,
        },
    )

    # Import and rebind paths.
    import scripts.per_ticker_lint as lint  # noqa: WPS433  (imported inside fixture)
    importlib.reload(lint)
    monkeypatch.setattr(lint, "PER_TICKER_DIR", per_ticker)
    monkeypatch.setattr(lint, "CARDS_DIR", cards)
    monkeypatch.setattr(lint, "UNIVERSE_PATH", config / "universe.yaml")

    return {
        "lint": lint,
        "per_ticker": per_ticker,
        "cards": cards,
        "universe": config / "universe.yaml",
    }


def _valid_entry() -> dict[str, Any]:
    return {
        "d": 0.42,
        "adf_threshold": 0.01,
        "adf_pvalue": 0.005,
        "series_label": "log_aggressive_flow",
        "fit_window": {
            "start": "2024-01-02",
            "end": "2026-04-30",
            "n_obs": 12345,
        },
        "fit_timestamp": "2026-05-17T08:29:14Z",
        "mlfinpy_thresh": 1e-5,
        "notes": None,
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_empty_file_validates(tree: dict[str, Any]) -> None:
    """A freshly-seeded file with empty frac_diff is valid."""
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {},
            "calibration": {},
            "regime_tags": {},
        },
    )
    assert tree["lint"].main() == 0


def test_full_entry_validates(tree: dict[str, Any]) -> None:
    """A populated frac_diff entry against an eligible card validates."""
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {"f8": _valid_entry()},
            "calibration": {},
            "regime_tags": {},
        },
    )
    assert tree["lint"].main() == 0


def test_filename_mismatch_fails(tree: dict[str, Any]) -> None:
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "AAPL",  # mismatch
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
        },
    )
    assert tree["lint"].main() == 1


def test_ticker_not_in_universe_fails(tree: dict[str, Any]) -> None:
    _write_yaml(
        tree["per_ticker"] / "TSLA.yaml",
        {
            "ticker": "TSLA",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
        },
    )
    assert tree["lint"].main() == 1


def test_universe_version_drift_fails(tree: dict[str, Any]) -> None:
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v0-stale",
            "last_updated": "2026-05-17",
        },
    )
    assert tree["lint"].main() == 1


def test_frac_diff_on_stationary_card_fails(tree: dict[str, Any]) -> None:
    """f1 is stationary — must not appear in frac_diff."""
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {"f1": _valid_entry()},
        },
    )
    assert tree["lint"].main() == 1


def test_unknown_feature_id_fails(tree: dict[str, Any]) -> None:
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {"fXYZ": _valid_entry()},
        },
    )
    assert tree["lint"].main() == 1


def test_adf_pvalue_exceeds_threshold_fails(tree: dict[str, Any]) -> None:
    bad = _valid_entry()
    bad["adf_pvalue"] = 0.5  # > adf_threshold 0.01
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {"f8": bad},
        },
    )
    assert tree["lint"].main() == 1


def test_d_out_of_bounds_fails(tree: dict[str, Any]) -> None:
    bad = _valid_entry()
    bad["d"] = 1.5  # > 1.0
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {"f8": bad},
        },
    )
    assert tree["lint"].main() == 1


def test_extra_key_fails(tree: dict[str, Any]) -> None:
    """extra='forbid' must reject unknown top-level keys."""
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {},
            "rogue_field": "boom",
        },
    )
    assert tree["lint"].main() == 1


def test_extra_key_in_frac_diff_entry_fails(tree: dict[str, Any]) -> None:
    bad = _valid_entry()
    bad["rogue"] = "boom"
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "2026-05-17",
            "frac_diff": {"f8": bad},
        },
    )
    assert tree["lint"].main() == 1


def test_missing_per_ticker_dir_exits_2(tree: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tree["lint"], "PER_TICKER_DIR", tree["per_ticker"].parent / "nope")
    assert tree["lint"].main() == 2


def test_missing_universe_exits_2(tree: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    _write_yaml(tree["per_ticker"] / "SPY.yaml", {
        "ticker": "SPY", "universe_version": "v1-test", "last_updated": "2026-05-17",
    })
    monkeypatch.setattr(tree["lint"], "UNIVERSE_PATH", tree["universe"].parent / "nope.yaml")
    assert tree["lint"].main() == 2


def test_pydantic_invalid_iso_date_fails(tree: dict[str, Any]) -> None:
    _write_yaml(
        tree["per_ticker"] / "SPY.yaml",
        {
            "ticker": "SPY",
            "universe_version": "v1-test",
            "last_updated": "not-a-date",
        },
    )
    assert tree["lint"].main() == 1
