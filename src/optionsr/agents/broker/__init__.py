"""Broker integration (LOCK-028; LOCK-029 amendment-1).

Two sibling execution adapters implement the ``BrokerAdapter`` contract:
``TastytradeAdapter`` (cert sandbox; LOCK-028) and ``AlpacaAdapter`` (paper
venue; LOCK-029 amendment-1). Each has a hard order-gate (no live-order path)
and durable activity logging.

The runtime trading ladder's deterministic nodes also live here:

* L1 ``IntentNode`` -- the deterministic entry of the ladder (§A3/§A5/§A7):
  drains HARD-tier exits and live-allowlisted strategy intents into ordered
  ``IntentBatch`` shapes for downstream L2/L3/L4.
* L2 ``SizingNode`` -- takes an unsized ``OrderSpec`` and returns a sized one via
  one of three rules; it reads account state through ``ReconciliationAccountReader``,
  which wraps L5's reader into L2's richer ``AccountSnapshot`` (with a YAML-fixture
  fallback when ``state.db`` is absent).
* L3 ``RiskNode`` -- approve-or-reject over the sized ``OrderSpec`` (§A3, D17):
  evaluates the operator-configured pre-trade checks against the read-only L5
  ledger and never rewrites an order.
* L5 reconciliation ledger ``state.db`` -- ``ReconciliationWriter`` is the sole
  read-write process and ``ReconciliationReader`` is the read-only surface every
  other consumer (L1/L2/L3/L6/Reporting) uses.
* L6 ``HardMonitor`` -- the post-trade kill arm (§A7, D19): deterministic drift
  detectors (CUSUM / Page-Hinkley / SPRT) plus a reconciliation diff, emitting
  HARD-tier exit ``OrderSpec`` files into ``exit_queue/`` for L1 to drain.
"""

from __future__ import annotations

from optionsr.agents.broker.account_state import (
    AccountSnapshot,
    AccountStateReader,
    ReconciliationAccountReader,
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
from optionsr.agents.broker.intent import (
    AttributedIntent,
    CanaryEntry,
    CanaryRejection,
    IntentBatch,
    IntentError,
    IntentNode,
)
from optionsr.agents.broker.intent_strategy_loader import (
    FileStrategyLoader,
    StrategyLoader,
)
from optionsr.agents.broker.monitor import (
    CusumDetector,
    DriftDetector,
    HardMonitor,
    MonitorError,
    PageHinkleyDetector,
    SprtDetector,
)
from optionsr.agents.broker.reconciliation import (
    ReconciliationError,
    ReconciliationWriter,
    init_state_db,
)
from optionsr.agents.broker.reconciliation_reader import ReconciliationReader
from optionsr.agents.broker.risk import RiskDecision, RiskError, RiskNode, RiskRejected
from optionsr.agents.broker.sizing import SizingNode, SizingResult
from optionsr.agents.broker.tastytrade_adapter import TastytradeAdapter

__all__ = [
    "AccountSnapshot",
    "AccountStateError",
    "AccountStateReader",
    "AlpacaAdapter",
    "AlpacaCredentials",
    "AttributedIntent",
    "BrokerAuthError",
    "BrokerError",
    "CanaryEntry",
    "CanaryRejection",
    "CusumDetector",
    "DriftDetector",
    "FileStrategyLoader",
    "HardMonitor",
    "IntentBatch",
    "IntentError",
    "IntentNode",
    "LiveTradingNotEnabled",
    "MonitorError",
    "PageHinkleyDetector",
    "ReconciliationAccountReader",
    "ReconciliationError",
    "ReconciliationReader",
    "ReconciliationWriter",
    "RiskDecision",
    "RiskError",
    "RiskNode",
    "RiskRejected",
    "SizingError",
    "SizingNode",
    "SizingResult",
    "SprtDetector",
    "StrategyLoader",
    "TastytradeAdapter",
    "TastytradeCredentials",
    "init_state_db",
    "resolve_alpaca_credentials",
    "resolve_credentials",
]
