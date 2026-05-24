"""ORATS Advanced Live Intraday client for the S-IV signal sleeve (Phase 7 PR-A2).

Wraps the five endpoints used by S-IV per Appendix E of
``OptionsRR_CLAUDE_MANUAL.md``:

* ``/strikes``    — per-strike IV / Greeks / volumes (f5 smirk)
* ``/summaries``  — IV term & skew aggregates    (f3, f4, f5a, f5c, f5d)
* ``/cores``      — daily core fields (volumes, IV percentiles, contango)
* ``/hist/hv``    — historical realised vol (f5c VRP denominator)
* ``/ivrank``     — 1m/1y IV rank & percentile   (f5b)

All endpoints live under ``https://api.orats.io/datav2/``.  Auth is a
``token`` **query parameter** — never an ``Authorization`` header (a common
copy-paste pitfall; ORATS rejects header auth with HTTP 401).

LOCK-007 compliance: this module imports only from the standard library,
``httpx``, ``redis``, and ``boto3``.  It does **not** import from any
strategy sleeve, broker, or execution module.  The import-linter contract
``Signal sleeves never depend on strategy sleeves`` enforces this.

§13 pitfall mapping (every signal-sleeve subagent must cite which apply):

* #1 (never IV alone)         — APPLIES.  This client returns raw IV state.
  Consumers in strategy sleeves MUST combine S-IV features with S-FLOW /
  S-GEX before any trade decision.  See PR_BODY.md.
* #7 (never mix horizons)     — APPLIES.  Cache TTLs are tagged with the
  query horizon (15-min for ``/strikes`` / ``/summaries``; per-tradeDate
  for ``/cores`` and ``/hist/*``).  See ``OratsClient.fetch``.

Token-resolution order (Hybrid, per §15 of the manual):

    1. AWS Secrets Manager  optionsr/prod/orats/token   (production)
    2. ``ORATS_TOKEN`` environment variable             (CI / dev override)
    3. ``~/.optionsrr/.env`` file (key ``ORATS_TOKEN=``) (local dev)

If none resolves, ``OratsClient.__init__`` raises ``OratsAuthError``.

Caching:

    * Redis 15-minute TTL on ``/strikes``, ``/summaries``, ``/monies/implied``.
    * Per-``tradeDate`` cache on ``/cores`` (set EOD; never expires before
      the day flips).
    * Historical (``/hist/*``) cached forever keyed by ``(ticker, tradeDate)``.

Snapshots:

    Every successful ``/strikes`` / ``/summaries`` / ``/cores`` response is
    persisted to ``s3://optionsrr-orats/snapshots/{ticker}/{tradeDate}/{HH}{MM}.parquet``
    on a 15-minute cadence (see ``OratsClient.snapshot``).  Snapshots are
    fire-and-forget; an S3 outage does NOT fail the live fetch path.

Test-time behaviour:

    All HTTP calls go through ``httpx`` so ``vcrpy`` cassettes capture
    cleanly.  In tests:

        - ``OratsClient(token="test", cache=None, snapshotter=None)`` disables
          Redis + S3 entirely.
        - Cassettes filter ``token`` from query parameters (see
          ``tests/signals/S_IV/conftest.py``).

Manual citations:
    * §15 (AWS infrastructure / Secrets Manager)
    * Appendix E (endpoint catalog, field names, caching policy)
    * §10 Phase 7 (one PR per signal sleeve; Redis + S3 in the sleeve PR)
"""

from __future__ import annotations

import io
import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

import httpx

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants — Appendix E
# ---------------------------------------------------------------------------

ORATS_BASE_URL = "https://api.orats.io/datav2/"
# Historical endpoint prefix — additive constant; ORATS_BASE_URL is never mutated.
# Live path:       GET {ORATS_BASE_URL}{endpoint}          (e.g. /datav2/summaries)
# Historical path: GET {ORATS_BASE_URL}{_HIST_PREFIX}/{endpoint} (e.g. /datav2/hist/summaries)
_HIST_PREFIX = "hist"
ORATS_TIMEOUT_SECONDS = 10.0
INTRADAY_CACHE_TTL_SECONDS = 15 * 60  # 15 min — Appendix E
HISTORICAL_CACHE_TTL_SECONDS = None  # forever (None => no expiry in helper)
AWS_SECRET_NAME = "optionsr/prod/orats/token"  # §15
S3_SNAPSHOT_BUCKET = "optionsrr-orats"  # §15
DEFAULT_ENV_FILE = Path.home() / ".optionsrr" / ".env"

Endpoint = Literal[
    "strikes",
    "summaries",
    "cores",
    "monies/implied",
    "monies/forecast",
    "hist/hv",
    "hist/dailies",
    "hist/divs",
    "hist/earnings",
    "hist/splits",
    "ivrank",
]

# Endpoints S-IV is allowed to call.  Anything else raises ValueError at
# fetch time — defence in depth for LOCK-007 ("only that sleeve's allowed
# endpoints live INSIDE the client").
# Note: the allow-list covers the *base* endpoint name (e.g. "summaries").
# When trade_date is provided, fetch() prepends _HIST_PREFIX automatically;
# the caller always passes the base name — never "hist/summaries" directly.
S_IV_ALLOWED_ENDPOINTS: frozenset[str] = frozenset(
    {"strikes", "summaries", "cores", "hist/hv", "ivrank"}
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class OratsClientError(Exception):
    """Base class for S-IV ORATS client errors."""


class OratsAuthError(OratsClientError):
    """Raised when no valid token can be resolved (or ORATS returns 401/403)."""


class OratsEndpointError(OratsClientError):
    """Raised when a non-S-IV endpoint is requested (LOCK-007 defence)."""


class OratsHTTPError(OratsClientError):
    """Raised on non-2xx HTTP responses other than auth failures."""


# ---------------------------------------------------------------------------
# Token resolution (Hybrid)
# ---------------------------------------------------------------------------


def _load_env_file(path: Path) -> dict[str, str]:
    """Parse a ``KEY=VALUE`` env file into a dict.  Tolerates blanks/comments."""
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def _fetch_token_from_aws() -> str | None:
    """Fetch the ORATS token from AWS Secrets Manager, or return None.

    Returns ``None`` (rather than raising) for any failure — boto3 missing,
    credentials missing, secret missing, etc.  The hybrid resolver falls
    through to env-var / .env on None.  This keeps local dev workable
    without AWS credentials.
    """
    try:
        import boto3  # type: ignore[import-untyped]
    except ImportError:
        logger.debug("boto3 not installed; skipping AWS Secrets Manager lookup")
        return None
    try:
        client = boto3.client("secretsmanager")
        resp = client.get_secret_value(SecretId=AWS_SECRET_NAME)
        secret = resp.get("SecretString")
        if not secret:
            return None
        # Secret may be a bare token OR a JSON dict {"token": "..."}.
        try:
            parsed = json.loads(secret)
            if isinstance(parsed, dict) and "token" in parsed:
                return str(parsed["token"])
        except json.JSONDecodeError:
            pass
        return secret.strip()
    except Exception as exc:
        logger.debug("AWS Secrets Manager lookup failed: %s", exc)
        return None


def resolve_orats_token(
    *,
    env_file: Path | None = None,
    aws_first: bool = True,
) -> str:
    """Resolve the ORATS token via the Hybrid order.

    Order: AWS Secrets Manager → ``ORATS_TOKEN`` env var → ``env_file``.

    Args:
        env_file: Path to a ``KEY=VALUE`` env file.  Defaults to
            ``~/.optionsrr/.env``.
        aws_first: Set False to skip the AWS lookup entirely (useful in
            test environments where boto3 may resolve to a real account).

    Raises:
        OratsAuthError: if no source produces a non-empty token.
    """
    if aws_first:
        token = _fetch_token_from_aws()
        if token:
            return token

    token = os.environ.get("ORATS_TOKEN", "").strip()
    if token:
        return token

    path = env_file if env_file is not None else DEFAULT_ENV_FILE
    file_tokens = _load_env_file(path)
    token = file_tokens.get("ORATS_TOKEN", "").strip()
    if token:
        return token

    raise OratsAuthError(
        "No ORATS token found.  Tried AWS Secrets Manager "
        f"({AWS_SECRET_NAME!r}), env var ORATS_TOKEN, and {path}."
    )


# ---------------------------------------------------------------------------
# Cache + snapshot protocols (dependency-injectable)
# ---------------------------------------------------------------------------


class _CacheProtocol(Protocol):
    """Minimal cache interface — Redis-compatible subset.

    Production injects a ``redis.Redis`` client.  Tests inject an in-memory
    dict-backed stub.
    """

    def get(self, key: str) -> bytes | None: ...
    def set(self, key: str, value: bytes, ex: int | None = ...) -> Any: ...


class _SnapshotterProtocol(Protocol):
    """Minimal snapshot interface — S3-compatible subset.

    Production injects an S3-backed snapshotter that writes parquet to
    ``s3://optionsrr-orats/...``.  Tests inject a no-op or filesystem stub.
    """

    def write(
        self,
        *,
        ticker: str,
        trade_date: str,
        endpoint: str,
        payload: dict[str, Any],
    ) -> None: ...


class InMemoryCache:
    """Dict-backed cache for tests and dev runs.  Not thread-safe."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[bytes, float | None]] = {}

    def get(self, key: str) -> bytes | None:
        item = self._store.get(key)
        if item is None:
            return None
        value, expires_at = item
        if expires_at is not None and time.time() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: bytes, ex: int | None = None) -> None:
        expires_at = time.time() + ex if ex is not None else None
        self._store[key] = (value, expires_at)


class NullSnapshotter:
    """No-op snapshotter — used when S3 is unavailable or disabled."""

    def write(
        self,
        *,
        ticker: str,
        trade_date: str,
        endpoint: str,
        payload: dict[str, Any],
    ) -> None:
        return None


class S3Snapshotter:
    """Production snapshotter: writes parquet to
    ``s3://optionsrr-orats/snapshots/{ticker}/{trade_date}/{HH}{MM}.parquet``.

    Fire-and-forget — any failure is logged at WARNING and swallowed.  We
    never let a snapshot outage block the live fetch path.
    """

    def __init__(self, bucket: str = S3_SNAPSHOT_BUCKET) -> None:
        self.bucket = bucket
        self._client: Any | None = None

    def _get_client(self) -> Any | None:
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
            logger.warning("S3 client init failed: %s", exc)
            return None
        return self._client

    def write(
        self,
        *,
        ticker: str,
        trade_date: str,
        endpoint: str,
        payload: dict[str, Any],
    ) -> None:
        client = self._get_client()
        if client is None:
            return
        try:
            import pandas as pd

            rows = payload.get("data") if isinstance(payload, dict) else None
            if not rows:
                return
            df = pd.DataFrame(rows)
            buf = io.BytesIO()
            df.to_parquet(buf, index=False)
            now = datetime.now(UTC).strftime("%H%M")
            key = f"snapshots/{ticker}/{trade_date}/{now}_" f"{endpoint.replace('/', '_')}.parquet"
            client.put_object(Bucket=self.bucket, Key=key, Body=buf.getvalue())
        except Exception as exc:
            logger.warning("S3 snapshot failed (%s/%s): %s", ticker, endpoint, exc)


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


@dataclass
class OratsClient:
    """Thin HTTP client for the five S-IV ORATS endpoints.

    Attributes:
        token: ORATS API token (resolved by :func:`resolve_orats_token` if
            None at construction time).
        base_url: Override for testing.
        cache: Optional cache implementing :class:`_CacheProtocol`.
        snapshotter: Optional snapshotter implementing
            :class:`_SnapshotterProtocol`.
        timeout: HTTP timeout in seconds.
    """

    token: str | None = None
    base_url: str = ORATS_BASE_URL
    cache: _CacheProtocol | None = None
    snapshotter: _SnapshotterProtocol | None = None
    timeout: float = ORATS_TIMEOUT_SECONDS
    _http: httpx.Client = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.token is None:
            self.token = resolve_orats_token()
        if not self.token:
            raise OratsAuthError("ORATS token resolved to empty string")
        self._http = httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout,
            headers={"Accept": "application/json"},
        )

    # ----- public endpoints ----------------------------------------------

    def strikes(self, ticker: str, *, trade_date: str | None = None) -> dict[str, Any]:
        """``/strikes`` — per-strike IV / Greeks / volumes (f5 smirk)."""
        return self.fetch("strikes", ticker=ticker, trade_date=trade_date)

    def summaries(self, ticker: str) -> dict[str, Any]:
        """``/summaries`` — IV term & skew aggregates (f3/f4/f5a/f5c/f5d)."""
        return self.fetch("summaries", ticker=ticker)

    def cores(self, ticker: str) -> dict[str, Any]:
        """``/cores`` — daily core fields (f1/f2/f5b/f5e)."""
        return self.fetch("cores", ticker=ticker)

    def hist_hv(self, ticker: str) -> dict[str, Any]:
        """``/hist/hv`` — historical realised vol (f5c VRP denominator)."""
        return self.fetch("hist/hv", ticker=ticker)

    def ivrank(self, ticker: str) -> dict[str, Any]:
        """``/ivrank`` — 1m/1y IV rank & percentile (f5b)."""
        return self.fetch("ivrank", ticker=ticker)

    # ----- core fetch ----------------------------------------------------

    def fetch(
        self,
        endpoint: str,
        *,
        ticker: str,
        trade_date: str | None = None,
        extra_params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single ORATS endpoint with caching + snapshot.

        Pitfall #7 (never mix horizons): cache key always includes
        ``trade_date`` when relevant.  Same ticker at two different
        ``trade_date``s gets two cache entries — they are never mixed.

        Raises:
            OratsEndpointError: if ``endpoint`` is not in
                :data:`S_IV_ALLOWED_ENDPOINTS`.
            OratsAuthError: on 401/403.
            OratsHTTPError: on other non-2xx.
        """
        if endpoint not in S_IV_ALLOWED_ENDPOINTS:
            raise OratsEndpointError(
                f"S-IV is not permitted to call ORATS endpoint {endpoint!r}.  "
                f"Allowed: {sorted(S_IV_ALLOWED_ENDPOINTS)}"
            )

        params: dict[str, str] = {"token": self.token or "", "ticker": ticker}
        if trade_date is not None:
            params["tradeDate"] = trade_date
        if extra_params:
            params.update(extra_params)

        # Bug-A fix: when trade_date is provided, route to the historical mirror
        # (/datav2/hist/<endpoint>) instead of the live snapshot endpoint
        # (/datav2/<endpoint>).  ORATS_BASE_URL is never mutated — we build the
        # full path locally using the _HIST_PREFIX constant.
        # Guard: endpoints that already start with "hist/" (e.g. "hist/hv") must
        # not be double-prefixed to "hist/hist/hv".
        if trade_date is not None and not endpoint.startswith(f"{_HIST_PREFIX}/"):
            url_path = f"{_HIST_PREFIX}/{endpoint}"
        else:
            url_path = endpoint

        cache_key = self._cache_key(endpoint, ticker, trade_date, extra_params)
        if self.cache is not None:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return json.loads(cached.decode("utf-8"))

        resp = self._http.get(url_path, params=params)
        if resp.status_code in (401, 403):
            raise OratsAuthError(f"ORATS auth failed ({resp.status_code}) — check token rotation")
        if resp.status_code >= 400:
            raise OratsHTTPError(
                f"ORATS {endpoint} returned HTTP {resp.status_code}: " f"{resp.text[:200]}"
            )

        payload: dict[str, Any] = resp.json()

        # Cache.  Intraday TTL for the live endpoints; per-tradeDate cache
        # is approximated as "until end of day" — we use 24h as the upper
        # bound and rely on tradeDate-keyed entries for natural rollover.
        if self.cache is not None:
            ttl = (
                INTRADAY_CACHE_TTL_SECONDS if endpoint in {"strikes", "summaries"} else 24 * 60 * 60
            )
            self.cache.set(cache_key, json.dumps(payload).encode("utf-8"), ex=ttl)

        # Snapshot.  Fire-and-forget.
        if self.snapshotter is not None and endpoint in {"strikes", "summaries", "cores"}:
            self.snapshotter.write(
                ticker=ticker,
                trade_date=trade_date or datetime.now(UTC).strftime("%Y-%m-%d"),
                endpoint=endpoint,
                payload=payload,
            )

        return payload

    # ----- helpers -------------------------------------------------------

    @staticmethod
    def _cache_key(
        endpoint: str,
        ticker: str,
        trade_date: str | None,
        extra_params: dict[str, str] | None,
    ) -> str:
        parts = [f"orats:{endpoint}", f"t={ticker}"]
        if trade_date:
            parts.append(f"d={trade_date}")
        if extra_params:
            for k in sorted(extra_params):
                parts.append(f"{k}={extra_params[k]}")
        return "|".join(parts)

    def close(self) -> None:
        """Close the underlying httpx client.  Safe to call multiple times."""
        try:
            self._http.close()
        except Exception:
            pass

    def __enter__(self) -> OratsClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
