"""S-NETP sleeve client.

Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
declares the exact Unusual Whales endpoint(s) this sleeve is allowed to
hit. Any other endpoint will be rejected at runtime — this is the
hallucination guard from the ``unusual-whales-api`` skill, lifted into
code.

Endpoints (Manual §12 f10, f11 + Appendix E):

  * ``/api/stock/{ticker}/net-prem-ticks`` — tick-level net premium and
    volume for the requested ticker.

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
    "SNetpClient",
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
# Net Premium Ticks.
ENDPOINTS: list[str] = [
    "/api/stock/{ticker}/net-prem-ticks",
]


class SNetpClient:
    """Allow-list-bounded UW client for the S-NETP sleeve.

    Example
    -------
    >>> with SNetpClient() as c:
    ...     payload = c.net_prem_ticks("SPY")
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("allowed_endpoints", ENDPOINTS)
        kwargs.setdefault("sleeve", "S_NETP")
        self._client = UwClient(**kwargs)

    def net_prem_ticks(
        self,
        ticker: str,
        *,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 60,
    ) -> dict[str, Any]:
        """Fetch tick-level net call/put premium for ``ticker``.

        ``cache_ttl`` defaults to 60 s — net-prem ticks update intraday,
        and 60 s aligns with the §12 f10/f11 5-minute timeframe (i.e.
        cache lifetime is well below the feature horizon, satisfying
        §13 pitfall 7 "never mix horizons").
        """
        return self._client.fetch(
            "/api/stock/{ticker}/net-prem-ticks",
            ticker=ticker,
            params=params,
            cache_ttl=cache_ttl,
        )

    # -- lifecycle --------------------------------------------------------

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SNetpClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
