"""S-GEX sleeve client.

Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
declares the exact Unusual Whales endpoint(s) this sleeve is allowed to
hit. Any other endpoint will be rejected at runtime - this is the
hallucination guard from the ``unusual-whales-api`` skill, lifted into
code.

Endpoints (Manual §12 f6, f7 + Appendix E):

  * ``/api/stock/{ticker}/spot-exposures/strike`` - per-strike spot
    gamma exposure (GEX) derived from current option open-interest
    and dealer-side assumptions.  This is the "Spot GEX" endpoint
    listed in the unusual-whales-api skill's "Valid Endpoint Reference"
    under *Options, Greeks & IV*.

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
    "SGexClient",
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
# Spot Gamma Exposure (GEX) by Strike.
ENDPOINTS: list[str] = [
    "/api/stock/{ticker}/spot-exposures/strike",
]


class SGexClient:
    """Allow-list-bounded UW client for the S-GEX sleeve.

    Example
    -------
    >>> with SGexClient() as c:
    ...     payload = c.spot_exposures("SPY")
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("allowed_endpoints", ENDPOINTS)
        kwargs.setdefault("sleeve", "S_GEX")
        self._client = UwClient(**kwargs)

    def spot_exposures(
        self,
        ticker: str,
        *,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 60,
    ) -> dict[str, Any]:
        """Fetch per-strike spot GEX for ``ticker``.

        ``cache_ttl`` defaults to 60 s - GEX moves on every OI update
        and 60 s is well below the f6 / f7 card timeframe of 15m,
        satisfying §13 pitfall 7 ("never mix horizons").
        """
        return self._client.fetch(
            "/api/stock/{ticker}/spot-exposures/strike",
            ticker=ticker,
            params=params,
            cache_ttl=cache_ttl,
        )

    # -- lifecycle --------------------------------------------------------

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SGexClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
