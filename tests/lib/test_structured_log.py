"""Tests for ``src/optionsr/lib/structured_log.py`` (PR-P.2.6.0).

Verifies that ``emit_event`` passes the event name as the log message and
attaches keyword fields via ``extra={"event_fields": ...}`` on the LogRecord.

References:
    - LOCK-007: lib/ imports nothing from higher layers.
"""

from __future__ import annotations

import logging

import pytest

from optionsr.lib.structured_log import emit_event

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_emit_event_passes_event_name_as_message(caplog: pytest.LogCaptureFixture) -> None:
    """The log record message must equal the event_name string."""
    test_logger = logging.getLogger("test.structured_log.message")
    with caplog.at_level(logging.INFO, logger="test.structured_log.message"):
        emit_event(test_logger, "my.test.event")
    assert len(caplog.records) == 1
    assert caplog.records[0].getMessage() == "my.test.event"


def test_emit_event_passes_fields_via_extra(caplog: pytest.LogCaptureFixture) -> None:
    """event_fields must be present on the LogRecord as a dict of the kwargs."""
    test_logger = logging.getLogger("test.structured_log.extra")
    with caplog.at_level(logging.INFO, logger="test.structured_log.extra"):
        emit_event(test_logger, "bar.processed", sleeve="S-IV", score=0.72)
    record = caplog.records[-1]
    assert hasattr(record, "event_fields"), (
        "LogRecord missing 'event_fields' attribute; "
        "emit_event must pass extra={'event_fields': ...}"
    )
    assert record.event_fields == {"sleeve": "S-IV", "score": 0.72}


def test_emit_event_supports_arbitrary_kwargs(caplog: pytest.LogCaptureFixture) -> None:
    """Arbitrary scalar types (str, int, float, bool, None) must be preserved in event_fields."""
    test_logger = logging.getLogger("test.structured_log.kwargs")
    with caplog.at_level(logging.INFO, logger="test.structured_log.kwargs"):
        emit_event(
            test_logger,
            "mixed.types",
            name="spy",
            count=42,
            ratio=0.5,
            active=True,
            missing=None,
        )
    record = caplog.records[-1]
    fields = record.event_fields
    assert fields["name"] == "spy"
    assert fields["count"] == 42
    assert fields["ratio"] == pytest.approx(0.5)
    assert fields["active"] is True
    assert fields["missing"] is None


def test_emit_event_empty_kwargs_yields_empty_dict(caplog: pytest.LogCaptureFixture) -> None:
    """Calling emit_event with no kwargs must produce event_fields={}."""
    test_logger = logging.getLogger("test.structured_log.empty")
    with caplog.at_level(logging.INFO, logger="test.structured_log.empty"):
        emit_event(test_logger, "bare.event")
    record = caplog.records[-1]
    assert hasattr(record, "event_fields")
    assert record.event_fields == {}
