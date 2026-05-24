"""LOCK-016 enforcement tests."""

from __future__ import annotations

import pytest

from optionsr.features import registry as feature_registry
from optionsr.features.registry import (
    FEATURE_REGISTRY,
    FeatureSpec,
    _lock_016_lint,
    register_feature,
)


@pytest.fixture(autouse=True)
def _clear_registry():
    snapshot = dict(FEATURE_REGISTRY)
    FEATURE_REGISTRY.clear()
    try:
        yield
    finally:
        FEATURE_REGISTRY.clear()
        FEATURE_REGISTRY.update(snapshot)


class TestLock016BannedTools:
    @pytest.mark.parametrize(
        "name",
        [
            "hiloelite_signal",
            "HiLoElite_long",
            "samcloud_state",
            "SAMCLOUD_BREAK",
            "swinglevels_pivot",
            "swing_levels_high",
        ],
    )
    def test_banned_tool_names_rejected(self, name):
        with pytest.raises(ValueError, match="LOCK-016 violation"):
            _lock_016_lint(name)


class TestLock016Prefixes:
    @pytest.mark.parametrize(
        "name",
        [
            "visual_breakout",
            "visual_pivot_state",
        ],
    )
    def test_visual_prefix_rejected(self, name):
        with pytest.raises(ValueError, match="LOCK-016 violation"):
            _lock_016_lint(name)


class TestLock016Allowed:
    @pytest.mark.parametrize(
        "name",
        [
            "s_iv_iv30d",
            "s_flow_persist_score",
            "s_skew_put25_z",
            "s_gex_net_sign",
            "b3_ensemble_score",
            "ts_vrp_ratio",
            "vrp_adj_zscore",
            # Legitimate substrings that must NOT trigger the linter
            "cloud_provider_flag",
            "level_break",
            "revisualise_metric",
        ],
    )
    def test_allowed_names_pass(self, name):
        _lock_016_lint(name)


class TestLock016Integration:
    def test_register_feature_blocks_banned(self):
        with pytest.raises(ValueError, match="LOCK-016 violation"):
            register_feature(
                name="hiloelite_state",
                sleeve="L1",
                dtype="float64",
                source="chart_tool",
                description="should not register",
            )
        assert "hiloelite_state" not in feature_registry.FEATURE_REGISTRY

    def test_register_feature_allows_valid(self):
        spec = register_feature(
            name="test_s_iv_iv30d_zscore",
            sleeve="L2",
            dtype="float64",
            source="orats_summaries",
            description="test feature",
        )
        assert isinstance(spec, FeatureSpec)
        assert feature_registry.FEATURE_REGISTRY["test_s_iv_iv30d_zscore"] is spec

    def test_register_feature_rejects_duplicate(self):
        register_feature(
            name="dup_feature",
            sleeve="L1",
            dtype="float64",
            source="orats_cores",
            description="first",
        )
        with pytest.raises(ValueError, match="already registered"):
            register_feature(
                name="dup_feature",
                sleeve="L1",
                dtype="float64",
                source="orats_cores",
                description="second",
            )
