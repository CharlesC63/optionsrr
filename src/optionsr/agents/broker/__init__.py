"""Broker integration (LOCK-028; LOCK-029 amendment-1).

Two sibling execution adapters implement the ``BrokerAdapter`` contract:
``TastytradeAdapter`` (cert sandbox; LOCK-028) and ``AlpacaAdapter`` (paper
venue; LOCK-029 amendment-1). Each has a hard order-gate (no live-order path)
and durable activity logging.

The runtime trading ladder's deterministic nodes also live here. L2 Sizing
(``SizingNode``) takes an unsized ``OrderSpec`` and returns a sized one via one
of three rules; it reads account state through the read-only
``SqliteAccountStateReader`` (L5 owns ``state.db`` writes).
"""

from __future__ import annotations

from optionsr.agents.broker.account_state import (
    AccountSnapshot,
    AccountStateReader,
    SqliteAccountStateReader,
)
from optionsr.agents.broker.alpaca_adapter import AlpacaAdapter
from optionsr.agents.broker.config import (
    AlpacaCredentials,
    TastytradeCredentials,
    resolve_alpaca_credentials,
    resolve_credentials,
)
from optionsr.agents.broker.errors import (
    AccountStateError,
    BrokerAuthError,
    BrokerError,
    LiveTradingNotEnabled,
    SizingError,
)
from optionsr.agents.broker.sizing import SizingNode, SizingResult
from optionsr.agents.broker.tastytrade_adapter import TastytradeAdapter

__all__ = [
    "AccountSnapshot",
    "AccountStateError",
    "AccountStateReader",
    "AlpacaAdapter",
    "AlpacaCredentials",
    "BrokerAuthError",
    "BrokerError",
    "LiveTradingNotEnabled",
    "SizingError",
    "SizingNode",
    "SizingResult",
    "SqliteAccountStateReader",
    "TastytradeAdapter",
    "TastytradeCredentials",
    "resolve_alpaca_credentials",
    "resolve_credentials",
]
