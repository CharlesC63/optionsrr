"""S-DP sleeve client.

Thin wrapper over the shared :mod:`optionsr.data.uw` transport that
declares the exact Unusual Whales endpoint(s) this sleeve is allowed to
hit. Any other endpoint will be rejected at runtime - this is the
hallucination guard from the ``unusual-whales-api`` skill, lifted into
code.

Endpoints (Manual §12 f12 + Appendix E):

  * ``/api/darkpool/{ticker}`` - dark-pool print stream for a single
    ticker.  Each print carries price, size, premium, and the prevailing
    NBBO bid/ask at the time of execution.  UW does NOT classify side
    (buy vs sell) - the sleeve infers it from price-vs-NBBO comparison
    in :mod:`optionsr.signals.S_DP._common`.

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
    "SDpClient",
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
# Dark Pool (Ticker).
ENDPOINTS: list[str] = [
    "/api/darkpool/{ticker}",
]


class SDpClient:
    """Allow-list-bounded UW client for the S-DP sleeve.

    Example
    -------
    >>> with SDpClient() as c:
    ...     payload = c.darkpool("SPY")
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("allowed_endpoints", ENDPOINTS)
        kwargs.setdefault("sleeve", "S_DP")
        self._client = UwClient(**kwargs)

    def darkpool(
        self,
        ticker: str,
        *,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 60,
    ) -> dict[str, Any]:
        """Fetch dark-pool prints for ``ticker``.

        ``cache_ttl`` defaults to 60 s.  f12 is a 1-day feature (per the
        card), so a 60 s cache is well below the feature horizon and
        satisfies §13 pitfall 7 (never mix horizons).
        """
        return self._client.fetch(
            "/api/darkpool/{ticker}",
            ticker=ticker,
            params=params,
            cache_ttl=cache_ttl,
        )

    # -- lifecycle --------------------------------------------------------

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SDpClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
