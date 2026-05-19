"""Shared helpers for ORATS historical data clients (Phase 8).

Extracted from ``orats_cores.py`` to avoid duplication across the three
ORATS historical clients:

  - ``orats_cores.py``         — /hist/dailies (IV percentile, iv90d, iv30d)
  - ``orats_gex_proxy.py``     — /hist/strikes (GEX from gamma x OI)
  - ``orats_darkpool_proxy.py``— /hist/strikes (block-flow proxy)

All three share:
  - Auth resolution (AWS SM → env var → .env file)
  - HTTP retry helper (exponential back-off on 429/5xx)
  - Date chunking
  - Parquet read/write for S3 and local filesystem

LOCK references: LOCK-001, LOCK-006, LOCK-007.
"""

from __future__ import annotations

import io
import json
import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pandas as pd

if TYPE_CHECKING:
    pass  # boto3 types are dynamically imported at runtime

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level cached boto3 Session + S3 client
#
# A single Session is created on first call and reused for all subsequent
# writes.  This dodges the botocore `endpoints.json` lazy-load race that
# occurs when a long-running backfill loop creates thousands of short-lived
# Sessions (each triggers a fresh botocore config scan).
# ---------------------------------------------------------------------------

_S3_CLIENT: Any | None = None  # boto3 S3 client, cached at module level


def _get_s3_client(
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> Any:
    """Return the module-level cached S3 client, constructing it on first call."""
    global _S3_CLIENT
    if _S3_CLIENT is None:
        from boto3 import Session  # type: ignore[import-untyped]

        session = Session(profile_name=profile_name)
        _S3_CLIENT = session.client("s3", region_name=region_name)
        logger.debug(
            "boto3 Session created (profile=%s, region=%s) — cached for module lifetime",
            profile_name,
            region_name,
        )
    return _S3_CLIENT


# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

ORATS_BASE_URL = "https://api.orats.io/datav2/"
AWS_SECRET_NAME = "optionsr/prod/orats/token"
DEFAULT_ENV_FILE = Path.home() / ".optionsrr" / ".env"

# Chunk size for date-range requests.  Empirically safe at 365 days.
CHUNK_DAYS = 365

# Retry settings
MAX_RETRIES = 3
RETRY_BASE_SECONDS = 2.0


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class OratsHistError(Exception):
    """Base class for historical ORATS client errors."""


class OratsHistAuthError(OratsHistError):
    """Raised when no valid token resolves or ORATS returns 401/403."""


class OratsHistHTTPError(OratsHistError):
    """Raised on non-2xx responses that are not auth failures."""


# ---------------------------------------------------------------------------
# Token resolution (mirrors src/optionsr/signals/S_IV/client.py §15)
# ---------------------------------------------------------------------------


def _load_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE env file into a dict."""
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
    try:
        from boto3 import Session  # type: ignore[import-untyped]
    except ImportError:
        logger.debug("boto3 not installed; skipping AWS Secrets Manager lookup")
        return None
    try:
        session = Session(profile_name="optionsrr")
        client = session.client("secretsmanager", region_name="us-east-1")
        resp = client.get_secret_value(SecretId=AWS_SECRET_NAME)
        secret = resp.get("SecretString")
        if not secret:
            return None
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


def resolve_orats_token(*, env_file: Path | None = None, aws_first: bool = True) -> str:
    """Resolve ORATS token: AWS SM -> ORATS_TOKEN env var -> .env file.

    Raises:
        OratsHistAuthError: if no source produces a non-empty token.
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

    raise OratsHistAuthError(
        f"No ORATS token found. Tried AWS SM ({AWS_SECRET_NAME!r}), "
        f"env var ORATS_TOKEN, and {path}."
    )


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------


def _get_with_retry(
    client: httpx.Client,
    endpoint: str,
    params: dict[str, str],
    *,
    max_retries: int = MAX_RETRIES,
    base_seconds: float = RETRY_BASE_SECONDS,
) -> dict[str, Any]:
    """GET endpoint with exponential back-off on 429/5xx.

    Args:
        client: Configured httpx.Client with base_url set.
        endpoint: Path relative to base_url.
        params: Query parameters (token must be included).
        max_retries: Total attempts including the first.
        base_seconds: Initial sleep before first retry.

    Returns:
        Parsed JSON response dict.

    Raises:
        OratsHistAuthError: on 401/403.
        OratsHistHTTPError: on persistent 429/5xx after max_retries.
    """
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        try:
            resp = client.get(endpoint, params=params)
        except httpx.TransportError as exc:
            last_exc = exc
            wait = base_seconds * (2**attempt)
            logger.warning(
                "Transport error (attempt %d/%d): %s — retrying in %.1fs",
                attempt + 1,
                max_retries,
                exc,
                wait,
            )
            time.sleep(wait)
            continue

        if resp.status_code in (401, 403):
            raise OratsHistAuthError(
                f"ORATS auth failed ({resp.status_code}) — check token rotation"
            )

        if resp.status_code == 429 or resp.status_code >= 500:
            wait = base_seconds * (2**attempt)
            logger.warning(
                "ORATS %s returned HTTP %d (attempt %d/%d) — retrying in %.1fs",
                endpoint,
                resp.status_code,
                attempt + 1,
                max_retries,
                wait,
            )
            time.sleep(wait)
            last_exc = OratsHistHTTPError(
                f"ORATS {endpoint} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
            continue

        if resp.status_code >= 400:
            raise OratsHistHTTPError(
                f"ORATS {endpoint} returned HTTP {resp.status_code}: {resp.text[:200]}"
            )

        return dict(resp.json())

    raise OratsHistHTTPError(f"ORATS {endpoint} failed after {max_retries} attempts") from last_exc


# ---------------------------------------------------------------------------
# Date chunking
# ---------------------------------------------------------------------------


def _date_chunks(start: date, end: date, chunk_days: int = CHUNK_DAYS) -> list[tuple[date, date]]:
    """Split [start, end] into chunks of at most chunk_days days each."""
    chunks: list[tuple[date, date]] = []
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=chunk_days - 1), end)
        chunks.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)
    return chunks


# ---------------------------------------------------------------------------
# Local staging root for two-phase S3 write
# ---------------------------------------------------------------------------

_LOCAL_STAGING_ROOT = Path("/tmp/optionsrr-backfill")

# Retry sequence for the S3 upload phase (seconds between attempts).
_S3_UPLOAD_RETRY_WAITS = [2, 4, 8]

# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------


def _write_parquet_s3(
    df: pd.DataFrame,
    bucket: str,
    key: str,
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> None:
    """Write DataFrame to S3 as parquet using a local-first two-phase write.

    Phase A — write the parquet to ``/tmp/optionsrr-backfill/<key>`` first.
    Phase B — upload to S3 with up to 3 retries (2s, 4s, 8s backoff).

    On final upload failure the local file is **kept** (free recovery cache)
    and an ERROR is logged with the recovery command.  The function returns
    rather than raising so that sibling tasks in the same backfill session
    can still attempt their own writes.

    The boto3 Session + S3 client are obtained from the module-level cache
    (``_get_s3_client``), avoiding the botocore ``endpoints.json`` lazy-load
    race that occurs when a new Session is created per write after many hours
    of HTTP activity.
    """
    # --- Phase A: write local staging copy -----------------------------------
    local_path = _LOCAL_STAGING_ROOT / key
    local_path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    buf.seek(0)
    local_path.write_bytes(buf.read())
    logger.info(
        "Phase A: local staging write complete — %s (%d rows, %.1f KB)",
        local_path,
        len(df),
        local_path.stat().st_size / 1024,
    )

    # --- Phase B: upload to S3 with retry ------------------------------------
    s3_uri = f"s3://{bucket}/{key}"
    buf.seek(0)
    data = buf.read()
    last_exc: Exception | None = None

    try:
        s3 = _get_s3_client(profile_name=profile_name, region_name=region_name)
    except Exception as exc:
        logger.error(
            "S3 client construction failed for %s: %s — local copy preserved at %s. "
            "Recover with: python -m optionsr.data.historical upload %s s3://%s/",
            s3_uri,
            exc,
            local_path,
            _LOCAL_STAGING_ROOT,
            bucket,
        )
        return

    for attempt, wait in enumerate(_S3_UPLOAD_RETRY_WAITS, start=1):
        try:
            s3.put_object(Bucket=bucket, Key=key, Body=data)
            logger.info(
                "Phase B: S3 upload complete — %s (%d rows, %.1f KB)",
                s3_uri,
                len(df),
                len(data) / 1024,
            )
            # Local staging copy is intentionally kept as a free local cache.
            return
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "S3 upload attempt %d/%d failed for %s: %s — retrying in %ds",
                attempt,
                len(_S3_UPLOAD_RETRY_WAITS),
                s3_uri,
                exc,
                wait,
            )
            time.sleep(wait)

    # All retries exhausted — log recovery path and return without raising.
    logger.error(
        "S3 upload failed after %d attempts for %s: %s. "
        "Local copy preserved at %s. "
        "Recover with: python -m optionsr.data.historical upload %s s3://%s/",
        len(_S3_UPLOAD_RETRY_WAITS),
        s3_uri,
        last_exc,
        local_path,
        _LOCAL_STAGING_ROOT,
        bucket,
    )


def _read_parquet_s3(
    bucket: str,
    key: str,
    *,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> pd.DataFrame | None:
    """Read parquet from S3; return None if not found.

    Uses a fresh per-call client for reads (failures are non-fatal misses,
    so the session-cache race is not a concern here).
    """
    try:
        from boto3 import Session  # type: ignore[import-untyped]

        session = Session(profile_name=profile_name)
        s3 = session.client("s3", region_name=region_name)
        resp = s3.get_object(Bucket=bucket, Key=key)
        buf = io.BytesIO(resp["Body"].read())
        return pd.read_parquet(buf)
    except Exception as exc:
        logger.debug("S3 read miss (s3://%s/%s): %s", bucket, key, exc)
        return None


def _write_parquet_local(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    logger.info("Wrote %s (%d rows)", path, len(df))


def _read_parquet_local(path: Path) -> pd.DataFrame | None:
    if path.exists():
        return pd.read_parquet(path)
    return None


# ---------------------------------------------------------------------------
# URI parsing helpers (used by all three clients)
# ---------------------------------------------------------------------------


def parse_out_uri(out_uri: str) -> tuple[bool, str, str, Path | None]:
    """Parse out_uri into (is_s3, bucket, prefix_base, local_base).

    Args:
        out_uri: Either ``s3://bucket/prefix/`` or ``file:///path/``.

    Returns:
        Tuple of:
            is_s3       — True if S3, False if local
            bucket      — S3 bucket name (empty string if local)
            prefix_base — S3 key prefix stripped of trailing slash (empty if local)
            local_base  — Path for local; None if S3
    """
    is_s3 = out_uri.startswith("s3://")
    bucket = ""
    prefix_base = ""
    local_base: Path | None = None

    if is_s3:
        without_scheme = out_uri[len("s3://") :]
        bucket, _, prefix = without_scheme.partition("/")
        prefix_base = prefix.rstrip("/")
    else:
        local_base = Path(out_uri.removeprefix("file://"))

    return is_s3, bucket, prefix_base, local_base
