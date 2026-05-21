"""Massive REST pullers — daily OHLCV aggregates (LOCK-009 v2 §5).

Massive and Polygon.io share infrastructure (see ``docs/architecture.md``
"Retired data sources" note — both used the Polygon REST surface). The
puller targets the standard Polygon-style aggregates endpoint:

    GET {base}/v2/aggs/ticker/{TICKER}/range/1/day/{FROM}/{TO}
        ?adjusted=true&apiKey={token}

Returns JSON with a ``results`` array of bar dicts containing:

    t (ms epoch), o, h, l, c, v, vw, n

The puller parses one (asset_class, ticker, year, month) partition per
call. Token resolution + retry/backoff piggyback on the existing
``optionsr.data.historical._orats_base`` helpers (the HTTP retry
contract — exponential backoff on 429/5xx — is vendor-agnostic).

If Massive's production REST URL differs from the Polygon path
(unknown at draft time — the user holds entitlement and supplies
credentials), only ``MASSIVE_BASE_URL`` + the path template in
``fetch_month`` need updating. The downstream pipeline — schema,
manifest, partition layout — is endpoint-agnostic.
"""

from __future__ import annotations

import calendar
import logging
from datetime import date
from typing import Any

import pandas as pd

from optionsr.data.historical._orats_base import (
    MAX_RETRIES,
    RETRY_BASE_SECONDS,
    _get_with_retry,
)
from optionsr.ingest.massive.schemas import ASSET_CLASSES, get_schema

logger = logging.getLogger(__name__)

MASSIVE_BASE_URL = "https://api.massive.io/"
HTTP_TIMEOUT_S = 30.0
AWS_SECRET_NAME = "optionsr/prod/massive/token"


# ---------------------------------------------------------------------------
# Token resolution (mirrors orats _orats_base.resolve_orats_token)
# ---------------------------------------------------------------------------


def resolve_massive_token(*, aws_first: bool = True) -> str:
    """Resolve Massive token: AWS SM -> MASSIVE_TOKEN env -> ~/.optionsrr/.env.

    The fallback chain mirrors the ORATS token resolver — identical
    discovery order so an operator's local-dev credentials surface the
    same way for both vendors.
    """
    import json
    import os
    from pathlib import Path

    if aws_first:
        try:
            from boto3 import Session  # type: ignore[import-untyped]

            session = Session(profile_name="optionsrr")
            client = session.client("secretsmanager", region_name="us-east-1")
            resp = client.get_secret_value(SecretId=AWS_SECRET_NAME)
            secret = resp.get("SecretString")
            if secret:
                try:
                    parsed = json.loads(secret)
                    if isinstance(parsed, dict) and "token" in parsed:
                        return str(parsed["token"])
                except json.JSONDecodeError:
                    pass
                return secret.strip()
        except Exception as exc:
            logger.debug("AWS SM lookup failed for Massive token: %s", exc)

    env_token = os.environ.get("MASSIVE_TOKEN", "").strip()
    if env_token:
        return env_token

    env_file = Path.home() / ".optionsrr" / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            if key.strip() == "MASSIVE_TOKEN":
                token = value.strip().strip('"').strip("'")
                if token:
                    return token

    raise RuntimeError(
        f"No Massive token found. Tried AWS SM ({AWS_SECRET_NAME!r}), "
        f"env var MASSIVE_TOKEN, and {env_file}."
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return (first-of-month, last-of-month) inclusive."""
    _, last_day = calendar.monthrange(year, month)
    return date(year, month, 1), date(year, month, last_day)


def resolve_vendor_ticker(ticker: str, asset_class: str) -> str:
    """Map a universe ticker to its Massive vendor symbol.

    Indices: the universe yaml uses the ``^TICKER`` form (^SPX, ^VIX,
    etc.); Polygon-family vendors typically expose these under the
    ``I:`` namespace (``I:SPX``, ``I:VIX``). Equities pass through
    unchanged.

    The mapping is conservative — if Massive accepts the literal
    ``^TICKER`` form, this helper is a no-op for both classes.
    Override at deployment time via env var ``MASSIVE_INDEX_NAMESPACE``
    if the vendor's symbology differs at the moment of the PR-Q.3 run.
    """
    import os

    if asset_class == "indices" and ticker.startswith("^"):
        ns = os.environ.get("MASSIVE_INDEX_NAMESPACE", "I:")
        return f"{ns}{ticker[1:]}"
    return ticker


def _coerce_float(value: Any) -> float:
    if value is None:
        return float("nan")
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def _coerce_int(value: Any) -> int:
    if value is None:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _parse_bars(rows: list[dict[str, Any]], ticker: str) -> pd.DataFrame:
    """Parse Polygon-style aggregate bars (``t/o/h/l/c/v/vw/n``).

    ``t`` (ms epoch) is converted to ISO ``YYYY-MM-DD``. ``vw`` and
    ``n`` are passed through when present and zero-filled otherwise so
    the schema stays uniform across vendors with sparse field sets.
    """
    import datetime as _dt

    records: list[dict[str, Any]] = []
    for row in rows:
        t_ms = row.get("t")
        if t_ms is None:
            continue
        try:
            d = _dt.datetime.fromtimestamp(int(t_ms) / 1000, tz=_dt.UTC).date()
        except (TypeError, ValueError, OSError):
            continue
        records.append(
            {
                "trade_date": d.isoformat(),
                "ticker": ticker,
                "open": _coerce_float(row.get("o")),
                "high": _coerce_float(row.get("h")),
                "low": _coerce_float(row.get("l")),
                "close": _coerce_float(row.get("c")),
                "volume": _coerce_int(row.get("v")),
                "vwap": _coerce_float(row.get("vw")),
                "n_trades": _coerce_int(row.get("n")),
            }
        )
    return pd.DataFrame.from_records(records)


# ---------------------------------------------------------------------------
# Public puller
# ---------------------------------------------------------------------------


def fetch_month(
    asset_class: str,
    ticker: str,
    year: int,
    month: int,
    *,
    token: str,
    http_client: Any | None = None,
    max_retries: int = MAX_RETRIES,
    base_seconds: float = RETRY_BASE_SECONDS,
    base_url: str = MASSIVE_BASE_URL,
) -> pd.DataFrame:
    """Fetch one (asset_class, ticker, year, month) Massive partition.

    Args:
        asset_class: ``"indices"`` or ``"equities"``.
        ticker: Universe ticker (``"^VIX"`` or ``"SPY"``). The vendor
            ticker is resolved via ``resolve_vendor_ticker``.
        year: Calendar year.
        month: 1-12.
        token: Resolved Massive API token.
        http_client: Optional ``httpx.Client`` (tests inject mocks).
        max_retries: Forwarded to ``_get_with_retry`` (429/5xx backoff).
        base_seconds: Forwarded to ``_get_with_retry``.
        base_url: Vendor base URL — overrideable in tests / deployment.

    Returns:
        Parsed OHLCV DataFrame matching ``get_schema(asset_class)``.

    Raises:
        KeyError: ``asset_class`` is unknown.
    """
    if asset_class not in ASSET_CLASSES:
        raise KeyError(
            f"unknown Massive asset class {asset_class!r}; valid: {ASSET_CLASSES}"
        )
    # Schema lookup ensures every code path goes through the registry.
    get_schema(asset_class)

    start, end = month_bounds(year, month)
    vendor_ticker = resolve_vendor_ticker(ticker, asset_class)
    endpoint = (
        f"v2/aggs/ticker/{vendor_ticker}/range/1/day/"
        f"{start.isoformat()}/{end.isoformat()}"
    )
    params = {"adjusted": "true", "apiKey": token, "sort": "asc", "limit": "50000"}

    if http_client is None:
        import httpx

        with httpx.Client(
            base_url=base_url,
            timeout=HTTP_TIMEOUT_S,
            headers={"Accept": "application/json"},
        ) as http:
            payload = _get_with_retry(
                http,
                endpoint,
                params,
                max_retries=max_retries,
                base_seconds=base_seconds,
            )
    else:
        payload = _get_with_retry(
            http_client,
            endpoint,
            params,
            max_retries=max_retries,
            base_seconds=base_seconds,
        )

    rows: list[dict[str, Any]] = payload.get("results", []) if payload else []
    logger.debug(
        "Massive %s: ticker=%s %04d-%02d returned %d bars",
        asset_class,
        vendor_ticker,
        year,
        month,
        len(rows),
    )
    return _parse_bars(rows, ticker)


__all__ = [
    "fetch_month",
    "month_bounds",
    "resolve_massive_token",
    "resolve_vendor_ticker",
    "MASSIVE_BASE_URL",
]
