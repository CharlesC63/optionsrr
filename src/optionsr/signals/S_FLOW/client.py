"""S-FLOW sleeve client.

Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
declares the exact Unusual Whales endpoints this sleeve is allowed to
hit.  Any other endpoint will be rejected at runtime - this is the
hallucination guard from the ``unusual-whales-api`` skill, lifted into
code.

Endpoints (Manual §12 f8, f9 + Appendix E; PR-E redefinition):

  * ``/api/option-trades/flow-alerts`` - rule-based aggregated alerts.
    Each row is one alert (e.g. ``RepeatedHits``, ``FloorTradeSmallCap``,
    ``SweepsFollowedByFloor``), NOT a single trade.  PR-E's f8/f9
    redefinitions key off ``created_at`` (alert publication time) and
    the pre-split ``total_ask_side_prem`` / ``total_bid_side_prem``
    pair, both of which are documented on the OpenAPI spec for this
    endpoint.

  * ``/api/stock/{ticker}/spot-exposures`` - per-minute spot rows.
    Each row carries ``start_time`` (minute-aligned ISO 8601 UTC),
    ``ticker``, ``price`` (decimal string), and the various greek
    exposures.  We use only the ``start_time`` + ``price`` pair for
    f9's 1-min ``dP`` regression; the GEX columns are ignored here.

LOCK-007: this module imports from :mod:`optionsr.data.uw` only.  No
``sleeves.*`` import.  No broker / execution import.
"""

from __future__ import annotations

from typing import Any

from optionsr.data.uw import (
    InMemoryCache,
    NullSnapshotter,
    UwAuthError,
    UwClient,
    UwRateLimitError,
    resolve_uw_token,
)

__all__ = [
    "SFlowClient",
    "ENDPOINTS",
    # Re-exports for test convenience.
    "UwAuthError",
    "UwRateLimitError",
    "resolve_uw_token",
    "InMemoryCache",
    "NullSnapshotter",
]

ENDPOINTS: list[str] = [
    "/api/option-trades/flow-alerts",
    "/api/stock/{ticker}/spot-exposures",
]


class SFlowClient:
    """Allow-list-bounded UW client for the S-FLOW sleeve.

    Example
    -------
    >>> with SFlowClient() as c:
    ...     alerts = c.flow_alerts(ticker="SPY")
    ...     spot = c.spot_exposures("SPY")
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("allowed_endpoints", ENDPOINTS)
        kwargs.setdefault("sleeve", "S_FLOW")
        self._client = UwClient(**kwargs)

    def flow_alerts(
        self,
        *,
        ticker: str,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 60,
    ) -> dict[str, Any]:
        """Fetch flow-alerts filtered to ``ticker``.

        The endpoint takes no ``{ticker}`` path parameter; the filter
        rides on the ``ticker_symbol`` query string, which the caller
        may also override via ``params`` (e.g. to add ``min_premium``
        or ``newer_than``).  A short 60 s cache TTL matches the
        time-sensitivity of alert flow (handoff PR-E pitfall note).
        """
        merged = dict(params or {})
        merged.setdefault("ticker_symbol", ticker)
        return self._client.fetch(
            "/api/option-trades/flow-alerts",
            params=merged,
            cache_ttl=cache_ttl,
        )

    def spot_exposures(
        self,
        ticker: str,
        *,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 60,
    ) -> dict[str, Any]:
        """Fetch the per-minute spot-exposures series for ``ticker``.

        Same 60 s cache TTL as ``flow_alerts`` - keeps the f9 numerator
        and denominator pulls coherent over the cache horizon.
        """
        return self._client.fetch(
            "/api/stock/{ticker}/spot-exposures",
            ticker=ticker,
            params=params,
            cache_ttl=cache_ttl,
        )

    # -- lifecycle --------------------------------------------------------

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SFlowClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
