"""Structured-event helper for stdlib logging.

Wraps ``logger.info("event_name", extra={"event_fields": {...}})`` in a
kwargs-style API that mirrors what ``structlog`` would offer, without adding
the dependency. Chosen per Charles's two-PR decision after PR-P.2.6 pre-flight
(stdlib ``logging`` only; no new top-level dep).

Downstream log aggregators that understand the ``event_fields`` key in ``extra``
get structured access; humans tailing logs see the event name as the message.

LOCK-007: this module is in ``lib/`` and imports NOTHING from higher layers
(agents, sleeves, signals, indicators, validation, data).
"""

from __future__ import annotations

import logging
from typing import Any


def emit_event(logger: logging.Logger, event_name: str, **fields: Any) -> None:
    """Emit a structured log event with the given name and keyword fields.

    All values in ``fields`` should be JSON-serializable scalars (or
    pre-serialized strings). Caller's responsibility — this helper does not
    introspect or validate field values.

    Parameters
    ----------
    logger:
        The stdlib ``logging.Logger`` to emit on. Typically
        ``logging.getLogger(__name__)`` from the calling module.
    event_name:
        Short, dot-separated event identifier, e.g.
        ``"monitor.bar_processed"`` or ``"regime.prediction_complete"``.
    **fields:
        Arbitrary keyword arguments that become the ``event_fields`` dict
        in the log record's ``extra``. Downstream formatters can read these
        from ``record.event_fields``.
    """
    logger.info(event_name, extra={"event_fields": fields})
