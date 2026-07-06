"""Tests for ``src/optionsr/agents/monitor.py`` (PR-P.2.6.0 + PR-P.2.6).

Verifies the MonitorAgent scaffold class, BarEvent Protocol, and _MinimalBar
stub behave correctly (PR-P.2.6.0 scaffold tests, unmodified), and the
LOCK-006 §3 SOFT-tier regime_agreement_soft_fail emission logic (PR-P.2.6
new tests).

All tests are offline — no S3 / network contact.  Registry reads for the new
emission tests use synthetic fixture YAML files written to ``tmp_path``,
injected via the ``slot`` constructor parameter + ``load_entry``'s ``path``
override.  The fixture-injection pattern mirrors ``tests/lib/test_registry.py``.

References:
    - LOCK-001: three-group invariants (Lead-Runtime allow-list).
    - LOCK-006 §3: three-tier disagreement handling (PASS / SOFT / HARD).
    - LOCK-007: one-way import chain; agents/ imports lib/ only, not sleeves/.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import yaml

from optionsr.agents.monitor import (
    LIVE_REGIME_ARTIFACT_KEY,
    BarEvent,
    MonitorAgent,
    _MinimalBar,
)

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

_NOW = datetime(2026, 5, 20, 14, 30, tzinfo=UTC)


def _make_registry_yaml(
    agreement_pct_by_fold: list[float] | None,
    *,
    slot: str = "current_paper",
    include_per_fold_metrics: bool = True,
) -> str:
    """Build a minimal registry YAML string for fixture use.

    Parameters
    ----------
    agreement_pct_by_fold:
        The per-fold list to embed.  Pass ``None`` to omit the
        ``per_fold_metrics`` key entirely.  Pass ``[]`` for an empty list.
    slot:
        Registry slot name.
    include_per_fold_metrics:
        When False, the ``per_fold_metrics`` key is omitted from the entry.
    """
    entry: dict[str, Any] = {
        "artifact_uri": "s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl",
        "lock_ref": "LOCK-006",
    }
    if include_per_fold_metrics:
        if agreement_pct_by_fold is not None:
            entry["per_fold_metrics"] = {"agreement_pct_by_fold": agreement_pct_by_fold}
        else:
            entry["per_fold_metrics"] = {}
    return yaml.safe_dump({slot: {"regime_v0_1_0": entry}})


def _agent_with_fixture(tmp_path: Path, registry_yaml: str) -> MonitorAgent:
    """Write ``registry_yaml`` to ``tmp_path/registry.yaml`` and return a
    ``MonitorAgent`` whose ``_get_live_regime_last_fold_agreement`` reads it.

    We patch ``optionsr.lib.registry._REGISTRY_PATH`` so ``load_entry``
    (called without an explicit ``path`` arg inside the agent) picks up the
    fixture file.
    """
    fixture = tmp_path / "registry.yaml"
    fixture.write_text(registry_yaml)
    return fixture  # caller patches _REGISTRY_PATH themselves


# ---------------------------------------------------------------------------
# ============================================================
# PR-P.2.6.0 scaffold tests — DO NOT MODIFY
# ============================================================
# ---------------------------------------------------------------------------


def test_monitor_agent_can_be_instantiated() -> None:
    """MonitorAgent() must construct without arguments."""
    agent = MonitorAgent()
    assert agent is not None


def test_on_paper_trade_bar_default_is_noop() -> None:
    """Default on_paper_trade_bar must accept a _MinimalBar without exception and return None."""
    agent = MonitorAgent()
    bar = _MinimalBar(timestamp=_NOW)
    result = agent.on_paper_trade_bar(bar)
    assert result is None


def test_monitor_agent_logger_uses_module_name() -> None:
    """The internal logger name must match the module path."""
    agent = MonitorAgent()
    assert agent._logger.name == "optionsr.agents.monitor"


def test_bar_event_protocol_recognises_minimal_bar() -> None:
    """_MinimalBar must satisfy the runtime_checkable BarEvent Protocol."""
    bar = _MinimalBar(timestamp=_NOW)
    assert isinstance(bar, BarEvent), (
        "_MinimalBar does not satisfy the BarEvent Protocol. "
        "Ensure _MinimalBar has a 'timestamp' property/attribute of type datetime."
    )


def test_monitor_agent_can_be_subclassed() -> None:
    """Subclass overriding on_paper_trade_bar must work; base class default unchanged."""
    calls: list[_MinimalBar] = []

    class RecordingMonitor(MonitorAgent):
        def on_paper_trade_bar(self, bar: BarEvent) -> None:  # type: ignore[override]
            calls.append(bar)  # type: ignore[arg-type]

    agent = RecordingMonitor()
    bar = _MinimalBar(timestamp=_NOW)
    agent.on_paper_trade_bar(bar)
    assert len(calls) == 1
    assert calls[0] is bar

    # Base class default must still be a no-op when called directly.
    base_agent = MonitorAgent()
    assert base_agent.on_paper_trade_bar(bar) is None


# ---------------------------------------------------------------------------
# ============================================================
# PR-P.2.6 new tests — LOCK-006 §3 SOFT-tier emission
# ============================================================
# ---------------------------------------------------------------------------
#
# All new tests inject fixture registry YAMLs via patching
# ``optionsr.lib.registry._REGISTRY_PATH`` to a ``tmp_path`` file.
# MonitorAgent uses slot="current_paper" (the default) throughout.
# ---------------------------------------------------------------------------


class TestGetLiveRegimeAgreementLastFold:
    """Unit tests for MonitorAgent._get_live_regime_last_fold_agreement."""

    def test_returns_correct_value(self, tmp_path: Path) -> None:
        """Helper returns the last element of agreement_pct_by_fold."""
        yaml_text = _make_registry_yaml([0.95, 0.92, 0.65])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            result = agent._get_live_regime_last_fold_agreement()

        assert result is not None
        artifact_version, last_fold, fold_id = result
        assert artifact_version == LIVE_REGIME_ARTIFACT_KEY
        assert last_fold == pytest.approx(0.65)
        assert fold_id == 2

    def test_returns_none_when_per_fold_field_absent(self, tmp_path: Path) -> None:
        """Helper returns None when per_fold_metrics key is missing from the entry."""
        yaml_text = _make_registry_yaml(None, include_per_fold_metrics=False)
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            result = agent._get_live_regime_last_fold_agreement()

        assert result is None

    def test_returns_none_when_per_fold_list_empty(self, tmp_path: Path) -> None:
        """Helper returns None when agreement_pct_by_fold is an empty list."""
        yaml_text = _make_registry_yaml([])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            result = agent._get_live_regime_last_fold_agreement()

        assert result is None

    def test_returns_none_when_slot_missing(self, tmp_path: Path) -> None:
        """Helper returns None when the registry has no current_paper slot."""
        fixture = tmp_path / "registry.yaml"
        fixture.write_text("")  # empty registry

        agent = MonitorAgent()
        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            result = agent._get_live_regime_last_fold_agreement()

        assert result is None


class TestOnPaperTradeBarEmission:
    """Integration tests for MonitorAgent.on_paper_trade_bar LOCK-006 §3 emission."""

    def test_soft_fail_emitted_when_last_fold_in_soft_range(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Last fold = 0.65 (in [0.60, 0.70)): exactly one regime_agreement_soft_fail event."""
        yaml_text = _make_registry_yaml([0.75, 0.80, 0.65])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 1
        fields = records[0].event_fields
        assert fields["artifact_version"] == LIVE_REGIME_ARTIFACT_KEY
        assert fields["agreement_pct"] == pytest.approx(0.65)
        assert fields["fold_id"] == 2

    def test_no_emission_when_last_fold_at_pass_threshold(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Last fold = 0.70 exactly (PASS boundary): no event — boundary is exclusive on SOFT."""
        yaml_text = _make_registry_yaml([0.65, 0.70])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 0

    def test_no_emission_when_last_fold_above_pass_threshold(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Last fold = 0.85 (well above PASS threshold): no event."""
        yaml_text = _make_registry_yaml([0.85])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 0

    def test_no_emission_when_last_fold_at_soft_low_threshold(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Last fold = 0.60 exactly (inclusive SOFT low): event SHOULD emit."""
        yaml_text = _make_registry_yaml([0.60])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 1
        assert records[0].event_fields["agreement_pct"] == pytest.approx(0.60)

    def test_no_emission_when_last_fold_below_hard_threshold(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Last fold = 0.55 (HARD tier): no event at runtime — HARD is promotion-time only."""
        yaml_text = _make_registry_yaml([0.55])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 0

    def test_no_emission_when_registry_entry_missing(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Empty registry: on_paper_trade_bar no-ops cleanly without exception."""
        fixture = tmp_path / "registry.yaml"
        fixture.write_text("")

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)  # must not raise

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 0

    def test_no_emission_when_per_fold_field_absent(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Registry entry exists but no per_fold_metrics: no event, no exception."""
        yaml_text = _make_registry_yaml(None, include_per_fold_metrics=False)
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 0

    def test_no_emission_when_per_fold_list_empty(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """agreement_pct_by_fold: [] — helper returns None, no event, no exception."""
        yaml_text = _make_registry_yaml([])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 0

    def test_soft_fail_uses_last_element_of_per_fold_list(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """[0.95, 0.92, 0.65] — only LAST element is SOFT; event fires with agreement_pct=0.65
        and fold_id=2, proving "last fold" semantics not "any fold"."""
        yaml_text = _make_registry_yaml([0.95, 0.92, 0.65])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 1
        fields = records[0].event_fields
        assert fields["agreement_pct"] == pytest.approx(0.65)
        assert fields["fold_id"] == 2

    def test_soft_fail_emits_on_every_call_in_soft_range(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """10 calls with last_fold = 0.65: 10 events — literal-every-bar per LOCK-006 §3."""
        yaml_text = _make_registry_yaml([0.65])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                for _ in range(10):
                    agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 10

    def test_soft_fail_event_includes_bar_ts(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Emitted event must include bar_ts as ISO-8601 matching bar.timestamp.isoformat()."""
        yaml_text = _make_registry_yaml([0.65])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        bar_ts = datetime(2026, 5, 20, 14, 30, 0, tzinfo=UTC)
        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=bar_ts)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 1
        assert records[0].event_fields["bar_ts"] == bar_ts.isoformat()

    def test_soft_fail_event_includes_artifact_version(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Emitted event must carry artifact_version == 'regime_v0_1_0'."""
        yaml_text = _make_registry_yaml([0.65])
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml_text)

        agent = MonitorAgent()
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        assert len(records) == 1
        assert records[0].event_fields["artifact_version"] == "regime_v0_1_0"

    def test_slot_parameter_routes_correctly(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """MonitorAgent(slot='current_live') reads from current_live, not current_paper."""
        # Fixture: current_live has SOFT-tier value; current_paper has PASS-tier value.
        registry_data = {
            "current_paper": {
                "regime_v0_1_0": {
                    "artifact_uri": "s3://x/paper.pkl",
                    "per_fold_metrics": {"agreement_pct_by_fold": [0.85]},
                }
            },
            "current_live": {
                "regime_v0_1_0": {
                    "artifact_uri": "s3://x/live.pkl",
                    "per_fold_metrics": {"agreement_pct_by_fold": [0.63]},
                }
            },
        }
        fixture = tmp_path / "registry.yaml"
        fixture.write_text(yaml.safe_dump(registry_data))

        agent = MonitorAgent(slot="current_live")
        bar = _MinimalBar(timestamp=_NOW)

        with patch("optionsr.lib.registry._REGISTRY_PATH", fixture):
            with caplog.at_level(logging.INFO, logger="optionsr.agents.monitor"):
                agent.on_paper_trade_bar(bar)

        records = [r for r in caplog.records if r.getMessage() == "regime_agreement_soft_fail"]
        # current_live last fold = 0.63 (SOFT) → event fires
        assert len(records) == 1
        assert records[0].event_fields["agreement_pct"] == pytest.approx(0.63)
