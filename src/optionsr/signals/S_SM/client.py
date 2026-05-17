"""S-SM sleeve client.

Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
declares the exact Unusual Whales endpoint(s) this sleeve is allowed to
hit. Any other endpoint will be rejected at runtime - this is the
hallucination guard from the ``unusual-whales-api`` skill, lifted into
code.

Endpoints (Manual §12 f13 + Appendix E):

  * ``/api/congress/recent-trades`` - politician / congressional
    member trade disclosures.  Each row carries the member,
    transaction date, reporting date, ticker, side, and a notional
    range (UW typically returns a midpoint dollar value).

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
    "SSmClient",
    "ENDPOINTS",
    # Re-exports for test convenience.
    "UwAuthError",
    "UwRateLimitError",
    "resolve_uw_token",
    "InMemoryCache",
    "NullSnapshotter",
]

# The full allow-list this sleeve will accept.  Mirrors the
# unusual-whales-api skill's "Valid Endpoint Reference" entry for
# Politician Trades.
ENDPOINTS: list[str] = [
    "/api/congress/recent-trades",
]


class SSmClient:
    """Allow-list-bounded UW client for the S-SM sleeve.

    Example
    -------
    >>> with SSmClient() as c:
    ...     payload = c.recent_trades()
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("allowed_endpoints", ENDPOINTS)
        kwargs.setdefault("sleeve", "S_SM")
        self._client = UwClient(**kwargs)

    def recent_trades(
        self,
        *,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 3600,
    ) -> dict[str, Any]:
        """Fetch recent congressional trade disclosures.

        ``cache_ttl`` defaults to **3600 s** - politician filings
        update on a slow cadence (days-to-weeks of STOCK Act lag),
        and the feature horizon is 1d (per the f13 card), so a 1-hour
        cache is well below the feature horizon and well above the
        underlying update rate.  This satisfies §13 pitfall 7
        ("never mix horizons").

        This endpoint takes no ``{ticker}`` template parameter -
        filtering by ticker happens in the feature compute layer.
        """
        return self._client.fetch(
            "/api/congress/recent-trades",
            params=params,
            cache_ttl=cache_ttl,
        )

    # -- lifecycle --------------------------------------------------------

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SSmClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
