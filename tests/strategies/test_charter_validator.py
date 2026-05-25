"""Tests for the LOCK-023 runtime charter validator."""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.strategies.validator import CharterDriftError, verify_charter_hash

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CHARTER_DIR = _REPO_ROOT / "feature_registry" / "strategy_charter"


def test_verify_passes_for_pinned_charter() -> None:
    """Pinned, unmodified charter YAML passes."""
    yaml = _CHARTER_DIR / "strategy_001_b3_caprev_4stack.yaml"
    verify_charter_hash(yaml)  # must not raise


def test_verify_passes_for_pinned_bucket_summary() -> None:
    """Pinned, unmodified bucket summary passes."""
    md = _CHARTER_DIR / "bucket_A_summary.md"
    verify_charter_hash(md)


def test_verify_noop_for_non_charter_path(tmp_path: Path) -> None:
    """Files outside feature_registry/strategy_charter/ are out of scope."""
    fake = tmp_path / "elsewhere.yaml"
    fake.write_text("strategy_id: not_a_charter\n")
    verify_charter_hash(fake)  # must not raise


def test_verify_raises_on_unpinned_file_in_charter_dir() -> None:
    """A new file under the charter dir that is not pinned raises."""
    fake = _CHARTER_DIR / "strategy_999_unpinned_test.yaml"
    fake.write_text("strategy_id: strategy_999_unpinned_test\n")
    try:
        with pytest.raises(CharterDriftError, match="not pinned"):
            verify_charter_hash(fake)
    finally:
        fake.unlink()


def test_verify_raises_on_hash_drift() -> None:
    """Modifying a pinned charter file without re-pinning raises."""
    yaml = _CHARTER_DIR / "strategy_001_b3_caprev_4stack.yaml"
    original = yaml.read_bytes()
    try:
        yaml.write_bytes(original + b"\n# drift\n")
        with pytest.raises(CharterDriftError, match="hash mismatch"):
            verify_charter_hash(yaml)
    finally:
        yaml.write_bytes(original)
