"""Massive S3 flat-file pullers — daily OHLCV aggregates (LOCK-014 v2).

Pivot from REST API to S3 flat-file mode (PR-Q.2.1).  Charles's creds are
S3 Access Key + Secret for the Massive flat-files bucket, not a REST bearer
token.  Flat files are the canonical bulk-historical architecture for Massive:
one gzipped CSV per trading day per asset class, no rate limits, ~10-15 min
wall clock for a 10-year backfill.

Bucket layout (discovered via ``boto3 list_objects_v2`` 2026-05-21):

    s3://flatfiles/us_indices/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz
    s3://flatfiles/us_stocks_sip/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz

Indices CSV columns : ticker, open, close, high, low, window_start
Equities CSV columns: ticker, volume, open, close, high, low, window_start,
                      transactions

``window_start`` is nanoseconds since epoch UTC.  Indices carry no volume or
transactions columns in the vendor file; those are synthesised as zero for
schema uniformity (indices like ^VIX are calculated levels — zero_volume_ok=True
per LOCK-014 schema contract).

Vendor ticker format: indices use the ``I:`` prefix (``I:VIX``, ``I:SPX``).
Equities use the plain ticker (``SPY``, ``AAPL``).
``resolve_vendor_ticker`` handles the mapping; S3 keys contain plain universe
symbols (``^VIX``) as per LOCK-014 partition layout.

Credential resolution order:
  1. AWS Secrets Manager: ``optionsr/prod/massive/s3``
     JSON must have keys ``access_key`` + ``secret_key``.
  2. Env vars: ``MASSIVE_S3_ACCESS_KEY`` + ``MASSIVE_S3_SECRET_KEY``.
  3. ``~/.optionsrr/.env``: same two keys.

LOCK references: LOCK-009 v2, LOCK-012, LOCK-014 (v2 amendment).
"""

from __future__ import annotations

import datetime
import gzip
import io
import logging
from typing import TYPE_CHECKING, Literal

import pandas as pd

from optionsr.ingest.massive.schemas import ASSET_CLASSES, get_schema

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants (LOCK-014 v2)
# ---------------------------------------------------------------------------

MASSIVE_S3_ENDPOINT = "https://files.massive.com"
MASSIVE_S3_BUCKET = "flatfiles"

# S3 prefix for each asset class (day aggregates v1, discovered 2026-05-21)
MASSIVE_S3_PREFIX_INDICES = "us_indices/day_aggs_v1"
MASSIVE_S3_PREFIX_EQUITIES = "us_stocks_sip/day_aggs_v1"

AWS_SECRET_NAME = "optionsr/prod/massive/s3"

_PREFIX_MAP: dict[str, str] = {
    "indices": MASSIVE_S3_PREFIX_INDICES,
    "equities": MASSIVE_S3_PREFIX_EQUITIES,
}


# ---------------------------------------------------------------------------
# Credential resolution
# ---------------------------------------------------------------------------


def resolve_massive_s3_creds() -> tuple[str, str]:
    """Resolve (access_key_id, secret_access_key) in priority order.

    1. AWS Secrets Manager: ``optionsr/prod/massive/s3``
       (JSON: ``{"access_key": ..., "secret_key": ...}``)
    2. Env vars: ``MASSIVE_S3_ACCESS_KEY`` + ``MASSIVE_S3_SECRET_KEY``
    3. ``~/.optionsrr/.env``: same two keys

    Raises:
        RuntimeError: All three locations were tried and none yielded creds.
    """
    import json
    import os
    from pathlib import Path

    # --- 1. AWS Secrets Manager ---
    try:
        from boto3 import Session  # type: ignore[import-untyped]

        session = Session(profile_name="optionsrr")
        client = session.client("secretsmanager", region_name="us-east-1")
        resp = client.get_secret_value(SecretId=AWS_SECRET_NAME)
        secret = resp.get("SecretString")
        if secret:
            try:
                parsed = json.loads(secret)
                if isinstance(parsed, dict):
                    ak = str(parsed.get("access_key", "")).strip()
                    sk = str(parsed.get("secret_key", "")).strip()
                    if ak and sk:
                        return ak, sk
            except json.JSONDecodeError:
                pass
    except Exception as exc:
        logger.debug("AWS SM lookup failed for Massive S3 creds: %s", exc)

    # --- 2. Env vars ---
    env_ak = os.environ.get("MASSIVE_S3_ACCESS_KEY", "").strip()
    env_sk = os.environ.get("MASSIVE_S3_SECRET_KEY", "").strip()
    if env_ak and env_sk:
        return env_ak, env_sk

    # --- 3. ~/.optionsrr/.env ---
    env_file = Path.home() / ".optionsrr" / ".env"
    if env_file.exists():
        kv: dict[str, str] = {}
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            kv[k.strip()] = v.strip().strip('"').strip("'")
        file_ak = kv.get("MASSIVE_S3_ACCESS_KEY", "").strip()
        file_sk = kv.get("MASSIVE_S3_SECRET_KEY", "").strip()
        if file_ak and file_sk:
            return file_ak, file_sk

    raise RuntimeError(
        "No Massive S3 credentials found. Tried:\n"
        f"  1. AWS Secrets Manager secret {AWS_SECRET_NAME!r} "
        f"      (keys: access_key, secret_key)\n"
        "  2. Env vars MASSIVE_S3_ACCESS_KEY + MASSIVE_S3_SECRET_KEY\n"
        f"  3. {env_file} (keys: MASSIVE_S3_ACCESS_KEY, MASSIVE_S3_SECRET_KEY)"
    )


# ---------------------------------------------------------------------------
# S3 client factory
# ---------------------------------------------------------------------------


def make_massive_s3_client(access_key: str, secret_key: str) -> object:
    """Return a boto3 S3 client for path-style addressing against MASSIVE_S3_ENDPOINT.

    Path-style addressing is required because ``files.massive.com`` is not an
    AWS bucket; virtual-hosted-style would route to ``flatfiles.files.massive.com``
    which does not resolve.
    """
    import boto3  # type: ignore[import-untyped]
    from botocore.config import Config  # type: ignore[import-untyped]

    return boto3.client(
        "s3",
        endpoint_url=MASSIVE_S3_ENDPOINT,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(s3={"addressing_style": "path"}),
        region_name="us-east-1",
    )


# ---------------------------------------------------------------------------
# Day-key helper
# ---------------------------------------------------------------------------


def day_s3_key(asset_class: str, d: datetime.date) -> str:
    """Return the S3 key for the flat-file CSV for ``asset_class`` on date ``d``.

    Pattern: ``{prefix}/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz``
    """
    prefix = _PREFIX_MAP[asset_class]
    return f"{prefix}/{d.year:04d}/{d.month:02d}/{d.isoformat()}.csv.gz"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def resolve_vendor_ticker(ticker: str, asset_class: str) -> str:
    """Map a universe ticker to its Massive vendor symbol.

    Indices: the universe yaml uses the ``^TICKER`` form (``^SPX``, ``^VIX``);
    Massive exposes these under the ``I:`` namespace (``I:SPX``, ``I:VIX``).
    Equities pass through unchanged.

    The ``MASSIVE_INDEX_NAMESPACE`` env var overrides the default ``I:`` prefix
    at deployment time if Massive changes symbology.
    """
    import os

    if asset_class == "indices" and ticker.startswith("^"):
        ns = os.environ.get("MASSIVE_INDEX_NAMESPACE", "I:")
        return f"{ns}{ticker[1:]}"
    return ticker


def _ns_to_date(window_start_ns: int) -> datetime.date:
    """Convert nanosecond-epoch UTC integer to a ``datetime.date``."""
    ts_s = window_start_ns / 1_000_000_000
    return datetime.datetime.fromtimestamp(ts_s, tz=datetime.UTC).date()


def _parse_csv_gz(raw_bytes: bytes, asset_class: str) -> pd.DataFrame:
    """Decompress and parse a Massive flat-file CSV.

    Indices CSV : ticker, open, close, high, low, window_start
    Equities CSV: ticker, volume, open, close, high, low, window_start,
                  transactions

    Returns a DataFrame with LOCK-014 column set:
        trade_date, ticker, open, high, low, close, volume, vwap, n_trades
    """
    with gzip.open(io.BytesIO(raw_bytes), "rt", encoding="utf-8") as fh:
        df_raw = pd.read_csv(fh, dtype=str)

    if df_raw.empty:
        return pd.DataFrame(
            columns=[
                "trade_date",
                "ticker",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "vwap",
                "n_trades",
            ]
        )

    # Convert window_start (ns epoch) to trade_date string
    df_raw["trade_date"] = (
        df_raw["window_start"].astype("int64").apply(lambda ns: _ns_to_date(ns).isoformat())
    )

    # Reorder and rename to LOCK-014 schema
    out = pd.DataFrame()
    out["trade_date"] = df_raw["trade_date"]
    out["ticker"] = df_raw["ticker"].astype(str)
    out["open"] = pd.to_numeric(df_raw["open"], errors="coerce")
    out["high"] = pd.to_numeric(df_raw["high"], errors="coerce")
    out["low"] = pd.to_numeric(df_raw["low"], errors="coerce")
    out["close"] = pd.to_numeric(df_raw["close"], errors="coerce")

    if "volume" in df_raw.columns:
        out["volume"] = pd.to_numeric(df_raw["volume"], errors="coerce").fillna(0).astype("int64")
    else:
        # Indices have no volume column — synthesise zeros (zero_volume_ok=True)
        out["volume"] = pd.array([0] * len(df_raw), dtype="int64")

    # vwap is not in the flat-file format — set to NaN (not required by schema)
    out["vwap"] = float("nan")

    if "transactions" in df_raw.columns:
        out["n_trades"] = (
            pd.to_numeric(df_raw["transactions"], errors="coerce").fillna(0).astype("int64")
        )
    else:
        out["n_trades"] = pd.array([0] * len(df_raw), dtype="int64")

    return out


# ---------------------------------------------------------------------------
# Public puller
# ---------------------------------------------------------------------------


def pull_day_aggregates(
    *,
    client: object,
    asset_class: Literal["indices", "equities"],
    date: datetime.date,
    tickers: set[str] | None = None,
) -> pd.DataFrame:
    """Download and parse one day's flat-file from the Massive S3 bucket.

    Downloads ``s3://flatfiles/{prefix}/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz``,
    stream-decompresses via gzip, parses CSV, maps vendor tickers back to
    universe symbols, and optionally filters to ``tickers``.

    Args:
        client: A boto3 S3 client configured via ``make_massive_s3_client``.
        asset_class: ``"indices"`` or ``"equities"``.
        date: The trading day to fetch.
        tickers: Universe-symbol set to keep.  ``None`` keeps all rows.
            For indices, universe symbols are ``^VIX``, ``^SPX`` etc.; this
            function reverses the vendor mapping to match.

    Returns:
        DataFrame with columns matching the LOCK-014 schema (trade_date,
        ticker, open, high, low, close, volume, vwap, n_trades).  The
        ``ticker`` column contains universe symbols (``^VIX``, ``SPY`` etc.),
        not vendor symbols.

    Raises:
        KeyError: ``asset_class`` is unknown.
        FileNotFoundError: No flat file exists for this date (non-trading day
            or data not yet available).
    """
    if asset_class not in ASSET_CLASSES:
        raise KeyError(f"unknown Massive asset class {asset_class!r}; valid: {ASSET_CLASSES}")
    get_schema(asset_class)  # schema lookup validates the class is registered

    key = day_s3_key(asset_class, date)
    logger.debug("pulling Massive flat file s3://%s/%s", MASSIVE_S3_BUCKET, key)

    try:
        resp = client.get_object(Bucket=MASSIVE_S3_BUCKET, Key=key)  # type: ignore[union-attr]
        raw_bytes = bytes(resp["Body"].read())
    except Exception as exc:
        msg = str(exc)
        if "404" in msg or "NoSuchKey" in msg or "Not Found" in msg or "NoSuchBucket" in msg:
            raise FileNotFoundError(
                f"No Massive flat file for {asset_class}/{date.isoformat()}: "
                f"s3://{MASSIVE_S3_BUCKET}/{key}"
            ) from exc
        raise

    df = _parse_csv_gz(raw_bytes, asset_class)

    if df.empty:
        logger.debug("flat file for %s/%s returned empty CSV", asset_class, date.isoformat())
        return df

    # Reverse vendor ticker mapping so output uses universe symbols.
    # For indices: I:VIX -> ^VIX, I:SPX -> ^SPX, etc.
    # For equities: vendor ticker == universe ticker (pass-through).
    if asset_class == "indices":
        import os

        ns = os.environ.get("MASSIVE_INDEX_NAMESPACE", "I:")

        def _vendor_to_universe(vt: str) -> str:
            if vt.startswith(ns):
                return f"^{vt[len(ns):]}"
            return vt

        df["ticker"] = df["ticker"].apply(_vendor_to_universe)

    # Filter to requested universe tickers
    if tickers is not None:
        df = df[df["ticker"].isin(tickers)].copy()

    n_rows = len(df)
    logger.debug(
        "Massive %s %s: %d rows after universe filter",
        asset_class,
        date.isoformat(),
        n_rows,
    )
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Month-bounds helper (retained for backfill driver compatibility)
# ---------------------------------------------------------------------------


def month_bounds(year: int, month: int) -> tuple[datetime.date, datetime.date]:
    """Return (first-of-month, last-of-month) inclusive."""
    import calendar

    _, last_day = calendar.monthrange(year, month)
    return datetime.date(year, month, 1), datetime.date(year, month, last_day)


__all__ = [
    "MASSIVE_S3_ENDPOINT",
    "MASSIVE_S3_BUCKET",
    "MASSIVE_S3_PREFIX_INDICES",
    "MASSIVE_S3_PREFIX_EQUITIES",
    "resolve_massive_s3_creds",
    "make_massive_s3_client",
    "pull_day_aggregates",
    "resolve_vendor_ticker",
    "month_bounds",
    "day_s3_key",
]
