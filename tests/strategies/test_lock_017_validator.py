"""LOCK-017 enforcement tests (memo §LOCK-014)."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from optionsr.strategies.validator import validate_strategy_spec


def _write_spec(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "feature_slots.yml"
    p.write_text(textwrap.dedent(body).lstrip("\n"))
    return p


class TestLock017Pass:
    def test_minimal_compliant_spec(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              test_strat:
                sleeve: D
                grade: triple_stack
                priority: 99
                status: planned
                primary_features: [a, b, c]
                slot_count: 3
                at_cap: false
            """,
        )
        validate_strategy_spec(spec)

    def test_at_cap_compliant(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              cap_strat:
                primary_features: [a, b, c, d, e]
                slot_count: 5
                at_cap: true
            """,
        )
        validate_strategy_spec(spec)

    def test_empty_strategies_section_ok(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies: {}
            """,
        )
        validate_strategy_spec(spec)


class TestLock017Fail:
    def test_six_features_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              bloated:
                primary_features: [a, b, c, d, e, f]
                slot_count: 6
                at_cap: true
            """,
        )
        with pytest.raises(ValueError, match="6 primary features"):
            validate_strategy_spec(spec)

    def test_slot_count_mismatch_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              wrong_count:
                primary_features: [a, b, c]
                slot_count: 4
                at_cap: false
            """,
        )
        with pytest.raises(ValueError, match="slot_count=4"):
            validate_strategy_spec(spec)

    def test_confluence_as_primary_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              illegal:
                primary_features: [a, b, stack_count]
                slot_count: 3
                at_cap: false
            """,
        )
        with pytest.raises(ValueError, match="meta-labeler input only"):
            validate_strategy_spec(spec)

    def test_l2_score_as_primary_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              illegal:
                primary_features: [a, L2_score]
                slot_count: 2
                at_cap: false
            """,
        )
        with pytest.raises(ValueError, match="meta-labeler input only"):
            validate_strategy_spec(spec)

    def test_confluence_score_mixed_case_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              illegal:
                primary_features: [a, Confluence_Score]
                slot_count: 2
                at_cap: false
            """,
        )
        with pytest.raises(ValueError, match="meta-labeler input only"):
            validate_strategy_spec(spec)

    def test_at_cap_flag_missing_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              capped_no_flag:
                primary_features: [a, b, c, d, e]
                slot_count: 5
                at_cap: false
            """,
        )
        with pytest.raises(ValueError, match="at_cap flag is false"):
            validate_strategy_spec(spec)

    def test_at_cap_flag_true_below_cap_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-017
            strategies:
              spuriously_capped:
                primary_features: [a, b, c]
                slot_count: 3
                at_cap: true
            """,
        )
        with pytest.raises(ValueError, match="at_cap flag is true"):
            validate_strategy_spec(spec)

    def test_missing_governance_header_rejected(self, tmp_path):
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            strategies: {}
            """,
        )
        with pytest.raises(ValueError, match="governance header"):
            validate_strategy_spec(spec)

    def test_wrong_governance_header_rejected(self, tmp_path):
        # Catch accidental "LOCK-014" instead of "LOCK-017"
        spec = _write_spec(
            tmp_path,
            """
            version: 1
            governance: LOCK-014
            strategies: {}
            """,
        )
        with pytest.raises(ValueError, match="governance header"):
            validate_strategy_spec(spec)


class TestLock017RealConfig:
    def test_committed_config_passes(self):
        """The actual config/feature_slots.yml committed to the repo must pass."""
        validate_strategy_spec()
