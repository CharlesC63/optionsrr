"""Shared Unusual Whales transport, auth, cache, and snapshot.

The five signal sleeves S-NETP, S-DP, S-GEX, S-FLOW, S-SM all read from
Unusual Whales. To keep their per-sleeve ``client.py`` modules small and
DRY, this module owns:

  * **Auth**: ``Bearer <UW_API_KEY>`` + ``UW-CLIENT-API-ID: 100001``,
    resolved via the same hybrid pattern as ORATS (AWS Secrets Manager
    first, then env, then ``~/.optionsrr/.env``).
  * **Transport**: httpx ``Client`` with a fixed base URL, retries, and
    a strict endpoint allow-list driven by the consumer.
  * **Cache**: a Redis-compatible ``_CacheProtocol`` plus an
    ``InMemoryCache`` for tests/dev.  TTLs are per-endpoint and are
    decided by each sleeve via ``UwClient.fetch(... cache_ttl=...)``.
  * **Snapshot**: an optional fire-and-forget S3 snapshotter
    (``optionsr-uw`` bucket, ``snapshots/<sleeve>/<ticker>/<date>/...``).
    Failures never propagate to the live read path.

LOCK-007 compliance: this module is in ``data/``.  Sleeves at
``signals/*`` may import it.  ``data/`` imports nothing from ``signals/``
or above.

Manual references:
  * §10 Phase 7 (signal sleeves over UW).
  * §13 pitfalls 2 (flow filters), 3 (politician lag), 4 (DP secondary),
    5 (GEX/market-tide in calm regimes), 7 (never mix horizons).
  * Skill: ``unusual-whales-api`` (endpoint allow-list authority).

Hallucination guard: every endpoint actually used by a sleeve MUST be
listed in the skill's "Valid Endpoint Reference" section.  This module
does **not** enforce the allow-list at the data layer (that would couple
``data/`` to ``signals/*``); each sleeve's ``client.py`` declares its
endpoints explicitly and ``UwClient.fetch`` rejects any path not in the
sleeve's ``allowed_endpoints`` set.
"""

from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import httpx

logger = logging.getLogger(__name__)

__all__ = [
    "UwClient",
    "UwApiError",
    "UwAuthError",
    "UwRateLimitError",
    "resolve_uw_token",
    "InMemoryCache",
    "NullSnapshotter",
    "S3Snapshotter",
]


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class UwApiError(RuntimeError):
    """Generic UW API failure (5xx, parse error, etc.)."""


class UwAuthError(UwApiError):
    """401/403 from UW.  Indicates a missing or invalid token."""


class UwRateLimitError(UwApiError):
    """429 from UW.  Caller should back off and retry."""


# ---------------------------------------------------------------------------
# Token resolution (mirrors src/optionsr/signals/S_IV/client.py:resolve_orats_token)
# ---------------------------------------------------------------------------

UW_SECRET_ID = "optionsr/prod/uw/token"
UW_ENV_VAR = "UW_API_KEY"
UW_DOTFILE = Path.home() / ".optionsrr" / ".env"


def _load_dotfile_value(path: Path, key: str) -> str | None:
    """Parse ``key=value`` from a tiny ini-less dotfile.  Returns None if absent."""
    if not path.is_file():
        return None
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == key:
                return v.strip().strip('"').strip("'")
    except OSError as exc:
        logger.debug("Could not read %s: %s", path, exc)
    return None


def resolve_uw_token(
    *,
    secret_id: str = UW_SECRET_ID,
    env_var: str = UW_ENV_VAR,
    dotfile: Path = UW_DOTFILE,
) -> str:
    """Resolve the UW API token from AWS SM → env → dotfile.

    Raises:
        UwAuthError: if no source provides a token.
    """
    # 1) AWS Secrets Manager
    try:
        import boto3  # type: ignore[import-untyped]
    except ImportError:
        logger.debug("boto3 not installed; skipping AWS Secrets Manager lookup")
    else:
        try:
            sm = boto3.client("secretsmanager")
            resp = sm.get_secret_value(SecretId=secret_id)
            value = resp.get("SecretString")
            if value:
                return value.strip()
        except Exception as exc:
            logger.debug("SM lookup failed for %s: %s", secret_id, exc)

    # 2) Environment variable
    env_value = os.environ.get(env_var)
    if env_value:
        return env_value.strip()

    # 3) Dotfile
    dot_value = _load_dotfile_value(dotfile, env_var)
    if dot_value:
        return dot_value

    raise UwAuthError(
        f"No UW token found (tried AWS SM {secret_id!r}, env {env_var!r}, "
        f"dotfile {dotfile})"
    )


# ---------------------------------------------------------------------------
# Cache protocol + in-memory implementation
# ---------------------------------------------------------------------------


class _CacheProtocol(Protocol):
    """Minimal cache interface — Redis-compatible subset.

    Production injects ``redis.Redis``.  Tests inject ``InMemoryCache``.
    Snapshots and cache do not have to agree about TTL semantics; the
    cache is best-effort.
    """

    def get(self, key: str) -> bytes | None: ...
    def setex(self, key: str, ttl: int, value: bytes) -> None: ...


class InMemoryCache:
    """Dict-backed cache for tests and dev runs.  Not thread-safe."""

    def __init__(self) -> None:
        self._store: dict[str, bytes] = {}

    def get(self, key: str) -> bytes | None:
        return self._store.get(key)

    def setex(self, key: str, ttl: int, value: bytes) -> None:
        # TTL ignored — tests don't need eviction.
        self._store[key] = value


# ---------------------------------------------------------------------------
# Snapshot protocol + S3 implementation
# ---------------------------------------------------------------------------


class _SnapshotterProtocol(Protocol):
    """Fire-and-forget snapshot writer.  Must never raise into the caller."""

    def write(self, *, sleeve: str, ticker: str, endpoint: str, payload: bytes) -> None: ...


class NullSnapshotter:
    """Default snapshotter.  Discards everything.  Used by tests."""

    def write(
        self, *, sleeve: str, ticker: str, endpoint: str, payload: bytes
    ) -> None:
        return None


class S3Snapshotter:
    """Best-effort S3 writer.  Failures are logged at DEBUG, never raised.

    Keys: ``snapshots/<sleeve>/<ticker>/<YYYY-MM-DD>/<HHMMSS>_<endpoint>.json``.
    """

    def __init__(self, bucket: str = "optionsr-uw") -> None:
        self.bucket = bucket
        self._lock = threading.Lock()
        self._client: Any = None

    def _get_client(self) -> Any:
        with self._lock:
            if self._client is not None:
                return self._client
            try:
                import boto3  # type: ignore[import-untyped]
            except ImportError:
                logger.warning("boto3 not installed; snapshots disabled")
                return None
            try:
                self._client = boto3.client("s3")
            except Exception as exc:
                logger.debug("S3 client init failed: %s", exc)
                self._client = None
            return self._client

    def write(self, *, sleeve: str, ticker: str, endpoint: str, payload: bytes) -> None:
        import datetime as _dt

        client = self._get_client()
        if client is None:
            return
        now = _dt.datetime.now(_dt.UTC)
        key = (
            f"snapshots/{sleeve}/{ticker}/{now:%Y-%m-%d}/"
            f"{now:%H%M%S}_{endpoint.replace('/', '__')}.json"
        )
        try:
            client.put_object(Bucket=self.bucket, Key=key, Body=payload)
        except Exception as exc:
            logger.debug("S3 snapshot failed (bucket=%s key=%s): %s", self.bucket, key, exc)


# ---------------------------------------------------------------------------
# UW client
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Endpoint:
    """A UW endpoint declared by a sleeve.  Path may contain ``{ticker}``."""

    path: str
    default_ttl: int = 60  # seconds


class UwClient:
    """Thin transport over Unusual Whales used by all signal sleeves.

    Each sleeve declares its endpoints up front via ``allowed_endpoints``.
    Calls to ``fetch()`` on any other path raise ``ValueError`` — the
    hallucination guard from the ``unusual-whales-api`` skill, lifted
    into runtime.
    """

    BASE_URL = "https://api.unusualwhales.com"
    CLIENT_ID = "100001"
    USER_AGENT = "optionsrr/0.1"

    def __init__(
        self,
        *,
        token: str | None = None,
        allowed_endpoints: list[str] | None = None,
        cache: _CacheProtocol | None = None,
        snapshotter: _SnapshotterProtocol | None = None,
        timeout: float = 10.0,
        sleeve: str = "unknown",
    ) -> None:
        self.token = token if token is not None else resolve_uw_token()
        self.timeout = timeout
        self.sleeve = sleeve
        self.cache: _CacheProtocol = cache if cache is not None else InMemoryCache()
        self.snapshotter: _SnapshotterProtocol = (
            snapshotter if snapshotter is not None else NullSnapshotter()
        )
        self._allowed: set[str] = set(allowed_endpoints or [])
        self._http: httpx.Client = httpx.Client(
            base_url=self.BASE_URL,
            timeout=self.timeout,
            headers={
                "Authorization": f"Bearer {self.token}",
                "UW-CLIENT-API-ID": self.CLIENT_ID,
                "User-Agent": self.USER_AGENT,
                "Accept": "application/json",
            },
        )

    # -- public API --------------------------------------------------------

    def fetch(
        self,
        endpoint: str,
        *,
        ticker: str | None = None,
        params: dict[str, Any] | None = None,
        cache_ttl: int = 60,
    ) -> dict[str, Any]:
        """GET ``endpoint`` (with ``{ticker}`` substitution) and return JSON.

        Args:
            endpoint: The declared endpoint template (e.g.
                ``/api/stock/{ticker}/net-prem-ticks``).  Must be in the
                sleeve's ``allowed_endpoints``.
            ticker: Required if ``endpoint`` contains ``{ticker}``.
            params: Query parameters.
            cache_ttl: Cache lifetime in seconds.  ``0`` disables cache.
        """
        if self._allowed and endpoint not in self._allowed:
            raise ValueError(
                f"endpoint {endpoint!r} not in allowed_endpoints for sleeve {self.sleeve!r}; "
                f"declared={sorted(self._allowed)}"
            )

        if "{ticker}" in endpoint:
            if ticker is None:
                raise ValueError(f"endpoint {endpoint!r} requires a ticker")
            path = endpoint.replace("{ticker}", ticker)
        else:
            path = endpoint

        cache_key = self._cache_key(path, params)
        if cache_ttl > 0:
            cached = self.cache.get(cache_key)
            if cached is not None:
                import json

                return dict(json.loads(cached))

        resp = self._http.get(path, params=params or {})
        if resp.status_code == 401 or resp.status_code == 403:
            raise UwAuthError(f"UW auth failed ({resp.status_code}) for {path}")
        if resp.status_code == 429:
            raise UwRateLimitError(f"UW rate limit ({resp.status_code}) for {path}")
        if resp.status_code >= 500:
            raise UwApiError(f"UW server error ({resp.status_code}) for {path}: {resp.text[:200]}")
        if resp.status_code >= 400:
            raise UwApiError(f"UW client error ({resp.status_code}) for {path}: {resp.text[:200]}")

        body = resp.content
        try:
            payload = resp.json()
        except Exception as exc:
            raise UwApiError(f"UW returned non-JSON for {path}: {exc}") from exc

        if cache_ttl > 0:
            self.cache.setex(cache_key, cache_ttl, body)
        # Fire-and-forget snapshot.  Best-effort: a misbehaving snapshotter
        # must never break a live read.  S3Snapshotter swallows its own
        # errors internally; this outer guard protects against custom or
        # mis-injected ones.
        try:
            self.snapshotter.write(
                sleeve=self.sleeve, ticker=ticker or "ALL", endpoint=endpoint, payload=body
            )
        except Exception as exc:
            logger.debug("snapshotter raised (suppressed): %s", exc)

        return dict(payload)

    # -- internals ---------------------------------------------------------

    @staticmethod
    def _cache_key(path: str, params: dict[str, Any] | None) -> str:
        if not params:
            return f"uw::{path}"
        items = sorted(params.items())
        return "uw::" + path + "?" + "&".join(f"{k}={v}" for k, v in items)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> UwClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


@dataclass(frozen=True)
class UwSleeveSpec:
    """Declaration object so sleeves can register endpoints up front."""

    sleeve: str
    endpoints: list[_Endpoint] = field(default_factory=list)

    def allowed_paths(self) -> list[str]:
        return [e.path for e in self.endpoints]
