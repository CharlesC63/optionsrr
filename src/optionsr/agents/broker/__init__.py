"""Broker integration (LOCK-028).

tastytrade execution adapter implementing the ``BrokerAdapter`` contract, with a
hard cert-sandbox boundary (no live-order path) and durable activity logging.
"""

from __future__ import annotations

from optionsr.agents.broker.config import TastytradeCredentials, resolve_credentials
from optionsr.agents.broker.errors import BrokerAuthError, BrokerError, LiveTradingNotEnabled
from optionsr.agents.broker.tastytrade_adapter import TastytradeAdapter

__all__ = [
    "BrokerAuthError",
    "BrokerError",
    "LiveTradingNotEnabled",
    "TastytradeAdapter",
    "TastytradeCredentials",
    "resolve_credentials",
]
