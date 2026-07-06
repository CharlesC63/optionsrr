"""Tests for ``src/optionsr/lib/registry.py`` (PR-P.2.6.0).

All tests are offline — no S3 / network contact.  Registry reads are
exercised against fixture YAML files written to ``tmp_path``.

References:
    - LOCK-002: models/registry.yaml read-only; promote.py is sole writer.
    - LOCK-007: lib/ imports nothing from higher layers.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.lib.registry import _REGISTRY_PATH, load_entry, load_registry

# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------

_TWO_SLOT_YAML = """\
current_paper:
  regime_v0_1_0:
    artifact_uri: s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl
    lock_ref: LOCK-006
current_live:
  some_model:
    artifact_uri: s3://optionsrr-703-research-569016464204/_live/v1.0/model.pkl
"""

_SINGLE_SLOT_YAML = """\
current_paper:
  regime_v0_1_0:
    artifact_uri: s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl
    lock_ref: LOCK-006
    metrics:
      lightgbm_auc: 0.72
"""

_EMPTY_YAML = ""


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_load_registry_returns_full_dict(tmp_path: Path) -> None:
    """Fixture yaml with two slots; returned dict must have both top-level keys."""
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(_TWO_SLOT_YAML)
    result = load_registry(fixture)
    assert "current_paper" in result
    assert "current_live" in result


def test_load_registry_empty_returns_empty_dict(tmp_path: Path) -> None:
    """Empty fixture file must return an empty dict (not None or error)."""
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(_EMPTY_YAML)
    result = load_registry(fixture)
    assert result == {}


def test_load_entry_returns_dict(tmp_path: Path) -> None:
    """Fixture with current_paper.regime_v0_1_0; load_entry must return the entry dict."""
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(_SINGLE_SLOT_YAML)
    entry = load_entry("current_paper", "regime_v0_1_0", fixture)
    assert isinstance(entry, dict)
    assert "artifact_uri" in entry
    assert entry["artifact_uri"].startswith("s3://")


def test_load_entry_raises_when_slot_missing(tmp_path: Path) -> None:
    """Empty fixture; load_entry must raise RuntimeError mentioning the missing path."""
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(_EMPTY_YAML)
    with pytest.raises(RuntimeError, match="current_paper.x"):
        load_entry("current_paper", "x", fixture)


def test_load_entry_raises_when_key_missing(tmp_path: Path) -> None:
    """Fixture has current_paper but not the key; RuntimeError must name the path."""
    yaml_content = "current_paper:\n  other_model:\n    artifact_uri: s3://x/y\n"
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(yaml_content)
    with pytest.raises(RuntimeError, match="current_paper.regime_v0_1_0"):
        load_entry("current_paper", "regime_v0_1_0", fixture)


def test_load_entry_raises_when_entry_not_dict(tmp_path: Path) -> None:
    """Fixture has current_paper.x: 'scalar'; RuntimeError must name the type."""
    yaml_content = "current_paper:\n  x: just_a_string\n"
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(yaml_content)
    with pytest.raises(RuntimeError, match="not a dict"):
        load_entry("current_paper", "x", fixture)


def test_default_path_resolves_to_repo_registry() -> None:
    """Without path= arg, _REGISTRY_PATH must point at models/registry.yaml in repo root."""
    assert _REGISTRY_PATH.name == "registry.yaml"
    assert _REGISTRY_PATH.parent.name == "models"
    # Verify it resolves to the same directory as the actual repo registry.
    assert _REGISTRY_PATH.exists(), (
        f"Default registry path {_REGISTRY_PATH} does not exist. "
        "The _REPO_ROOT resolution in lib/registry.py may be incorrect."
    )
