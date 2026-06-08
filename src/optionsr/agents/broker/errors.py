"""Broker adapter exceptions (LOCK-028).

``LiveTradingNotEnabled`` is the load-bearing safety boundary: ``place_order`` and
``cancel_order`` raise it whenever the adapter env is not ``"cert"``. There is no
flag, argument, or environment variable that bypasses it -- enabling a live-order
path is a future code change under a future LOCK-029 live-risk charter.
"""

from __future__ import annotations

__all__ = ["BrokerAuthError", "BrokerError", "LiveTradingNotEnabled"]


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
