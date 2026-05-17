"""Unit tests for ``scripts/feature_card_lint.py``.

These cover the schema itself (Pydantic validation) and the business rules
the linter layers on top — independent of whether any real cards exist.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "feature_card_lint.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("feature_card_lint", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


fcl = _load_module()


def _valid_card(**overrides):
    base = {
        "feature_id": "squeeze_ultra_state",
        "indicator": "squeeze_ultra",
        "sub_part": "state",
        "description": "Composite squeeze regime state in {0,1,2,3}.",
        "lineage": "OptionsR carry-forward; src/optionsr/indicators/squeeze_ultra.py",
        "implementation_uri": "src/optionsr/indicators/squeeze_ultra.py::compute",
        "ticker_scope": ["SPY", "QQQ"],
        "timeframe": "5m",
        "stationarity": "categorical",
        "trial_count": 0,
        "production_strategies": [],
        "importance": {},
        "performance": {},
        "notes": None,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


def test_valid_card_parses():
    card = fcl.FeatureCard.model_validate(_valid_card())
    assert card.feature_id == "squeeze_ultra_state"
    assert card.production_strategies == []
    assert card.performance.auc is None


def test_extra_fields_forbidden():
    bad = _valid_card()
    bad["unexpected"] = "nope"
    with pytest.raises(Exception):
        fcl.FeatureCard.model_validate(bad)


def test_missing_required_field_rejected():
    bad = _valid_card()
    del bad["lineage"]
    with pytest.raises(Exception):
        fcl.FeatureCard.model_validate(bad)


def test_trial_count_non_negative():
    with pytest.raises(Exception):
        fcl.FeatureCard.model_validate(_valid_card(trial_count=-1))


def test_stationarity_must_be_enum():
    with pytest.raises(Exception):
        fcl.FeatureCard.model_validate(_valid_card(stationarity="weird"))


def test_ticker_scope_must_not_be_empty():
    with pytest.raises(Exception):
        fcl.FeatureCard.model_validate(_valid_card(ticker_scope=[]))


# ---------------------------------------------------------------------------
# Business rules (lint_card)
# ---------------------------------------------------------------------------


def test_lint_card_clean(tmp_path):
    import yaml

    path = tmp_path / "squeeze_ultra_state.yaml"
    path.write_text(yaml.safe_dump(_valid_card()))
    assert fcl.lint_card(path) == []


def test_lint_card_filename_mismatch(tmp_path):
    import yaml

    path = tmp_path / "wrong_name.yaml"
    path.write_text(yaml.safe_dump(_valid_card()))
    errs = fcl.lint_card(path)
    assert any("must match filename stem" in e for e in errs)


def test_lint_card_promotion_at_seed_rejected(tmp_path):
    import yaml

    bad = _valid_card(trial_count=0, production_strategies=["A"])
    path = tmp_path / "squeeze_ultra_state.yaml"
    path.write_text(yaml.safe_dump(bad))
    errs = fcl.lint_card(path)
    assert any("production_strategies must be empty" in e for e in errs)


def test_lint_card_yaml_parse_error(tmp_path):
    path = tmp_path / "broken.yaml"
    path.write_text("::: not valid yaml :::\n  - [")
    errs = fcl.lint_card(path)
    assert errs and "YAML parse error" in errs[0]
