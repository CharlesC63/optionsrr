"""resolve_model / feature flags / cost estimate (PR-FABLE5-FULLAUDIT-037 §4.4).

The ``claude_models`` block of ``models/registry.yaml`` (written ONLY by
``scripts/promote.py --set-claude-models``, LOCK-002) maps each LLM role to a
``(primary, fallback)`` model pair behind a feature flag. These tests pin the
resolution semantics against a registry FIXTURE -- hermetic, no network, no
dependence on the repo's live registry.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.research.auth import (
    CACHED_INPUT_DISCOUNT,
    ModelConfigError,
    active_model,
    estimate_cost_usd,
    feature_flag_enabled,
    resolve_model,
    try_estimate_cost_usd,
)

_FIXTURE = """
current_paper: {}
current_live: {}
cemetery: {}
claude_models:
  hypothesis_agent:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    feature_flag: FABLE5_HYPOTHESIS
    feature_flag_default: false
  board_reviewer:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    feature_flag: FABLE5_BOARD
    feature_flag_default: false
  audit_agent:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    feature_flag: FABLE5_AUDIT
    feature_flag_default: true
  pricing:
    claude-fable-5:
      input_usd_per_mtok: 10.0
      output_usd_per_mtok: 50.0
    claude-opus-4-8:
      input_usd_per_mtok: 5.0
      output_usd_per_mtok: 25.0
"""


@pytest.fixture
def registry(tmp_path: Path) -> Path:
    path = tmp_path / "registry.yaml"
    path.write_text(_FIXTURE, encoding="utf-8")
    return path


def test_resolve_model_audit_agent(registry: Path) -> None:
    """The handoff's acceptance check: audit_agent -> (fable-5, opus-4-8)."""
    assert resolve_model("audit_agent", registry_path=registry) == (
        "claude-fable-5",
        "claude-opus-4-8",
    )


def test_resolve_model_all_roles(registry: Path) -> None:
    for role in ("hypothesis_agent", "board_reviewer", "audit_agent"):
        assert resolve_model(role, registry_path=registry) == (
            "claude-fable-5",
            "claude-opus-4-8",
        )


def test_resolve_model_unknown_role_fails_loud(registry: Path) -> None:
    with pytest.raises(ModelConfigError):
        resolve_model("execution_agent", registry_path=registry)


def test_resolve_model_missing_block_fails_loud(tmp_path: Path) -> None:
    bare = tmp_path / "registry.yaml"
    bare.write_text("current_paper: {}\n", encoding="utf-8")
    with pytest.raises(ModelConfigError):
        resolve_model("audit_agent", registry_path=bare)


def test_feature_flag_defaults(registry: Path) -> None:
    """Loop roles ship OFF; the audit role ships ON (handoff §4.1)."""
    assert feature_flag_enabled("hypothesis_agent", registry_path=registry, environ={}) is False
    assert feature_flag_enabled("board_reviewer", registry_path=registry, environ={}) is False
    assert feature_flag_enabled("audit_agent", registry_path=registry, environ={}) is True


def test_feature_flag_env_override(registry: Path) -> None:
    env_on = {"FABLE5_HYPOTHESIS": "true"}
    env_off = {"FABLE5_AUDIT": "0"}
    assert feature_flag_enabled("hypothesis_agent", registry_path=registry, environ=env_on) is True
    assert feature_flag_enabled("audit_agent", registry_path=registry, environ=env_off) is False


def test_active_model_respects_flag(registry: Path) -> None:
    """Flag off -> fallback (no behavioural swap); flag on -> primary."""
    assert active_model("hypothesis_agent", registry_path=registry, environ={}) == (
        "claude-opus-4-8"
    )
    assert active_model("audit_agent", registry_path=registry, environ={}) == "claude-fable-5"
    assert (
        active_model("hypothesis_agent", registry_path=registry, environ={"FABLE5_HYPOTHESIS": "1"})
        == "claude-fable-5"
    )


def test_estimate_cost_usd_uncached(registry: Path) -> None:
    # 10k in x $10/Mtok + 3k out x $50/Mtok = $0.10 + $0.15 = $0.25
    cost = estimate_cost_usd(
        "claude-fable-5", input_tokens=10_000, output_tokens=3_000, registry_path=registry
    )
    assert cost == pytest.approx(0.25)


def test_estimate_cost_usd_cached_discount(registry: Path) -> None:
    # 8k of the 10k input billed at (1 - 0.9) x rate:
    # (2k x 10 + 8k x 10 x 0.1)/1e6 + 3k x 50/1e6 = 0.020 + 0.008 + 0.150 = 0.178
    assert CACHED_INPUT_DISCOUNT == pytest.approx(0.9)
    cost = estimate_cost_usd(
        "claude-fable-5",
        input_tokens=10_000,
        output_tokens=3_000,
        cached_input_tokens=8_000,
        registry_path=registry,
    )
    assert cost == pytest.approx(0.178)


def test_estimate_cost_usd_unpriced_model_fails_loud(registry: Path) -> None:
    with pytest.raises(ModelConfigError):
        estimate_cost_usd(
            "claude-haiku-4-5", input_tokens=1, output_tokens=1, registry_path=registry
        )


def test_try_estimate_cost_marks_unpriced_unknown(registry: Path) -> None:
    cost, known, reason = try_estimate_cost_usd(
        "claude-haiku-4-5", input_tokens=1, output_tokens=1, registry_path=registry
    )
    assert cost == 0.0
    assert known is False
    assert reason and "pricing" in reason
