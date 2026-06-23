"""Broker adapter exceptions (LOCK-028).

``LiveTradingNotEnabled`` is the load-bearing safety boundary: ``place_order`` and
``cancel_order`` raise it whenever the adapter env is not ``"cert"``. There is no
flag, argument, or environment variable that bypasses it -- enabling a live-order
path is a future code change under a future LOCK-029 live-risk charter.
"""

from __future__ import annotations

__all__ = [
    "AccountStateError",
    "BrokerAuthError",
    "BrokerError",
    "LiveTradingNotEnabled",
    "SizingError",
]


class BrokerError(RuntimeError):
    """Base class for broker adapter errors."""


class BrokerAuthError(BrokerError):
    """Raised when broker credentials cannot be resolved from the environment."""


class LiveTradingNotEnabled(BrokerError):
    """Raised when an order op is attempted outside the cert sandbox (LOCK-028).

    There is no live-order path in OptionsRR. ``place_order``/``cancel_order``
    hard-assert ``env == "cert"`` and raise this otherwise; enabling live order
    entry requires a future LOCK-029 live-risk charter, not a config change.
    """


class SizingError(BrokerError):
    """Raised by the L2 Sizing node when an order cannot be sized (LOCK-040 D2).

    Covers every deterministic rejection path: an unknown rule, missing/invalid
    rule parameters, a missing pre-registered ``edge_stats.json`` for
    ``kelly_capped`` sizing, and any math-domain violation (non-positive target
    notional, zero price). The node NEVER silently substitutes a default size --
    a sizing input it cannot honour is an error, not a fallback.
    """


class AccountStateError(BrokerError):
    """Raised when an account-state snapshot cannot be produced (LOCK-029 §A6).

    The read-only ``SqliteAccountStateReader`` raises this when neither L5's
    ``state.db`` nor the YAML fixture is available, or when ``state.db`` carries
    an unexpected schema version. It is never raised to hide a write attempt --
    L2 is a pure reader.
    """
