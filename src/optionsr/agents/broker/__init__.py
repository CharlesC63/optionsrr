"""Broker integration (LOCK-028; LOCK-029 amendment-1).

Two sibling execution adapters implement the ``BrokerAdapter`` contract:
``TastytradeAdapter`` (cert sandbox; LOCK-028) and ``AlpacaAdapter`` (paper
venue; LOCK-029 amendment-1). Each has a hard order-gate (no live-order path)
and durable activity logging.

The L1 ``IntentNode`` is the deterministic entry of the execution ladder
(LOCK-029 amendment-1 §A3/§A5/§A7): it drains HARD-tier exits and live-allowlisted
strategy intents into ordered ``IntentBatch`` shapes for downstream L2/L3/L4.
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
from optionsr.agents.broker.intent import IntentBatch, IntentError, IntentNode
from optionsr.agents.broker.intent_strategy_loader import (
    FileStrategyLoader,
    StrategyLoader,
)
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
    "FileStrategyLoader",
    "IntentBatch",
    "IntentError",
    "IntentNode",
    "LiveTradingNotEnabled",
    "ReconciliationError",
    "ReconciliationReader",
    "ReconciliationWriter",
    "StrategyLoader",
    "TastytradeAdapter",
    "TastytradeCredentials",
    "init_state_db",
    "resolve_alpaca_credentials",
    "resolve_credentials",
]
