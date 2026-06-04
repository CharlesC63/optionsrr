"""Massive.com REST client — equities / index / options aggregates (PR-0DTE-Data-Expansion).

Massive is the project's existing market-data vendor (the equities flat-file lake
lives under :mod:`optionsr.ingest.massive`); this module adds a thin client for its
**REST aggregates API** (``https://api.massive.com``, Polygon-style), enabled by
the operator 2026-06-04 to deepen 0DTE intraday history.

Auth mirrors :func:`optionsr.data.uw.resolve_uw_token`: the token is the single
named secret ``MASSIVE_API_KEY``, resolved from the environment then the
``~/.optionsrr/.env`` dotfile, and **never hardcoded** — :func:`resolve_massive_token`
raises :class:`MassiveAuthError` when absent (fail loud). The verified auth scheme
is an ``Authorization: Bearer <token>`` header.

Aggregates response (verified live): top-level ``status`` / ``resultsCount`` /
``next_url`` and a ``results`` list of bars ``{t(ms), o, h, l, c, v, vw, n}``;
pagination follows ``next_url`` until absent. ``limit`` max is 50000.

Vendor-rule note: equities/index bars from Massive are unrestricted (existing
vendor, same asset class as the lake). Massive **options** data is probe-only
until an operator vendor-rule amendment — see the PR decision record.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from optionsr.data.uw import _load_dotfile_value

logger = logging.getLogger(__name__)

MASSIVE_ENV_VAR = "MASSIVE_API_KEY"
MASSIVE_DOTFILE = Path.home() / ".optionsrr" / ".env"
MASSIVE_BASE_URL = "https://api.massive.com"
MAX_LIMIT = 50_000

__all__ = [
    "MassiveApiError",
    "MassiveAuthError",
    "MassiveClient",
    "MassiveRateLimitError",
    "resolve_massive_token",
]


class MassiveAuthError(RuntimeError):
    """No Massive token resolvable, or the API rejected the token (401/403)."""


class MassiveApiError(RuntimeError):
    """Massive returned a non-success, non-auth response (5xx / non-JSON / error body)."""


class MassiveRateLimitError(MassiveApiError):
    """Massive returned 429 and retries were exhausted."""


def resolve_massive_token(
    *,
    env_var: str = MASSIVE_ENV_VAR,
    dotfile: Path = MASSIVE_DOTFILE,
) -> str:
    """Resolve the Massive API token from env → dotfile. Fail loud.

    Reads the single named secret ``env_var`` — first from the process
    environment, then from the ``key=value`` dotfile (the same parser the UW
    resolver uses). It never scans for other keys and never hardcodes a value.

    Raises:
        MassiveAuthError: if neither source provides the token.
    """
    env_value = os.environ.get(env_var)
    if env_value:
        return env_value.strip()
    dot_value = _load_dotfile_value(dotfile, env_var)
    if dot_value:
        return dot_value
    raise MassiveAuthError(
        f"No Massive token found (tried env {env_var!r}, dotfile {dotfile}). "
        "Set MASSIVE_API_KEY in the environment or ~/.optionsrr/.env."
    )


@dataclass(frozen=True)
class _Page:
    results: list[dict[str, Any]]
    next_url: str | None
    status: str | None
    results_count: int | None


class MassiveClient:
    """Thin Massive REST client (aggregates + raw GET) with next_url pagination.

    Construct with an explicit ``token`` (tests) or let it resolve
    ``MASSIVE_API_KEY`` lazily. An ``httpx.Client`` may be injected for hermetic
    testing; otherwise one is created and owned by this object (close it via
    :meth:`close` or a ``with`` block).
    """

    def __init__(
        self,
        *,
        token: str | None = None,
        base_url: str = MASSIVE_BASE_URL,
        timeout: float = 30.0,
        max_retries: int = 4,
        backoff_base: float = 1.5,
        client: httpx.Client | None = None,
        sleep: Any = time.sleep,
    ) -> None:
        self._token = token or resolve_massive_token()
        self._base_url = base_url.rstrip("/")
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        self._sleep = sleep
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=self._base_url, timeout=timeout, follow_redirects=True
        )

    # -- lifecycle -----------------------------------------------------------
    def __enter__(self) -> MassiveClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    # -- transport -----------------------------------------------------------
    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"}

    def get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """GET a path or absolute URL, returning parsed JSON. Fail loud, with retries on 429.

        ``url`` may be a path (``/v2/aggs/...``) or an absolute URL (a ``next_url``);
        absolute URLs are passed through unchanged (their cursor carries the query).
        """
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                resp = self._client.get(url, params=params, headers=self._headers)
            except httpx.HTTPError as exc:  # network / timeout
                last_exc = MassiveApiError(f"Massive transport error for {url!r}: {exc}")
                if attempt < self._max_retries:
                    self._sleep(self._backoff_base**attempt)
                    continue
                raise last_exc from exc
            if resp.status_code == 429:
                if attempt < self._max_retries:
                    retry_after = resp.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else self._backoff_base**attempt
                    logger.warning("Massive 429 for %s; retrying in %.1fs", url, delay)
                    self._sleep(delay)
                    continue
                raise MassiveRateLimitError(f"Massive rate-limited (429) after retries: {url!r}")
            if resp.status_code in (401, 403):
                raise MassiveAuthError(
                    f"Massive auth failed ({resp.status_code}) for {url!r}: {resp.text[:200]}"
                )
            if resp.status_code >= 400:
                raise MassiveApiError(
                    f"Massive error {resp.status_code} for {url!r}: {resp.text[:200]}"
                )
            try:
                return resp.json()
            except ValueError as exc:
                raise MassiveApiError(f"Massive non-JSON response for {url!r}") from exc
        raise last_exc or MassiveApiError(f"Massive request failed: {url!r}")

    # -- aggregates ----------------------------------------------------------
    def _agg_path(self, ticker: str, multiplier: int, timespan: str, start: str, end: str) -> str:
        return f"/v2/aggs/ticker/{ticker}/range/{multiplier}/{timespan}/{start}/{end}"

    def aggregates(
        self,
        ticker: str,
        multiplier: int,
        timespan: str,
        start: str,
        end: str,
        *,
        adjusted: bool = True,
        sort: str = "asc",
        limit: int = MAX_LIMIT,
        max_pages: int | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch OHLC aggregate bars for ``ticker`` over ``[start, end]``, all pages.

        ``ticker`` uses Massive/Polygon conventions: plain (``SPY``), index
        (``I:SPX``), or option (``O:SPXW...``). ``timespan`` ∈ {minute, hour, day,
        ...}. Follows ``next_url`` until exhausted (or ``max_pages``). Returns the
        concatenated raw bar dicts (``t, o, h, l, c, v, vw, n``).
        """
        path = self._agg_path(ticker, multiplier, timespan, start, end)
        params: dict[str, Any] = {
            "adjusted": str(adjusted).lower(),
            "sort": sort,
            "limit": int(limit),
        }
        out: list[dict[str, Any]] = []
        url: str | None = path
        pages = 0
        while url is not None:
            page = self._fetch_page(url, params if pages == 0 else None)
            out.extend(page.results)
            pages += 1
            url = page.next_url
            if max_pages is not None and pages >= max_pages:
                break
        return out

    def _fetch_page(self, url: str, params: dict[str, Any] | None) -> _Page:
        j = self.get(url, params=params)
        return _Page(
            results=list(j.get("results") or []),
            next_url=j.get("next_url"),
            status=j.get("status"),
            results_count=j.get("resultsCount"),
        )

    @staticmethod
    def bars_to_frame(results: list[dict[str, Any]]) -> pd.DataFrame:
        """Normalise raw aggregate bars to a tidy frame (UTC ``timestamp`` column).

        Columns: ``timestamp`` (UTC, from the ``t`` ms epoch), ``open, high, low,
        close, volume, vwap, n_trades``. Empty input yields an empty typed frame.
        """
        cols = ["timestamp", "open", "high", "low", "close", "volume", "vwap", "n_trades"]
        if not results:
            return pd.DataFrame(columns=cols)
        frame = pd.DataFrame(results)
        out = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(frame["t"], unit="ms", utc=True),
                "open": pd.to_numeric(frame.get("o"), errors="coerce"),
                "high": pd.to_numeric(frame.get("h"), errors="coerce"),
                "low": pd.to_numeric(frame.get("l"), errors="coerce"),
                "close": pd.to_numeric(frame.get("c"), errors="coerce"),
                "volume": pd.to_numeric(frame.get("v"), errors="coerce"),
                "vwap": pd.to_numeric(frame.get("vw"), errors="coerce"),
                "n_trades": pd.to_numeric(frame.get("n"), errors="coerce"),
            }
        )
        return out.sort_values("timestamp").reset_index(drop=True)

    def aggregates_frame(
        self, ticker: str, multiplier: int, timespan: str, start: str, end: str, **kw: Any
    ) -> pd.DataFrame:
        """:meth:`aggregates` → :meth:`bars_to_frame` (tidy UTC OHLCV frame)."""
        return self.bars_to_frame(self.aggregates(ticker, multiplier, timespan, start, end, **kw))
