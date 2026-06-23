"""Broker integration (LOCK-028; LOCK-029 amendment-1).

Two sibling execution adapters implement the ``BrokerAdapter`` contract:
``TastytradeAdapter`` (cert sandbox; LOCK-028) and ``AlpacaAdapter`` (paper
venue; LOCK-029 amendment-1). Each has a hard order-gate (no live-order path)
and durable activity logging.
"""

from __future__ import annotations

from optionsr.agents.broker.alpaca_adapter import AlpacaAdapter
from optionsr.agents.broker.config import (
    AlpacaCredentials,
    TastytradeCredentials,
    resolve_alpaca_credentials,
    resolve_credentials,
)
from optionsr.agents.broker.errors import BrokerAuthError, BrokerError, LiveTradingNotEnabled
from optionsr.agents.broker.reconciliation import (
    ReconciliationError,
    ReconciliationWriter,
    init_state_db,
)
from optionsr.agents.broker.reconciliation_reader import ReconciliationReader
from optionsr.agents.broker.tastytrade_adapter import TastytradeAdapter

__all__ = [
    "AlpacaAdapter",
    "AlpacaCredentials",
    "BrokerAuthError",
    "BrokerError",
    "LiveTradingNotEnabled",
    "ReconciliationError",
    "ReconciliationReader",
    "ReconciliationWriter",
    "TastytradeAdapter",
    "TastytradeCredentials",
    "init_state_db",
    "resolve_alpaca_credentials",
    "resolve_credentials",
]
