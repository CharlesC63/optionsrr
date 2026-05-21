"""Tests for ``src/optionsr/agents/monitor.py`` (PR-P.2.6.0).

Verifies the MonitorAgent scaffold class, BarEvent Protocol, and _MinimalBar
stub behave correctly. All tests are offline — no S3 / network contact.

References:
    - LOCK-001: three-group invariants (Lead-Runtime allow-list).
    - LOCK-007: one-way import chain; agents/ imports lib/ only, not sleeves/.
"""

from __future__ import annotations

from datetime import UTC, datetime

from optionsr.agents.monitor import BarEvent, MonitorAgent, _MinimalBar

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

_NOW = datetime(2026, 5, 20, 14, 30, tzinfo=UTC)


# ---------------------------------------------------------------------------
# Tests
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
