"""Source-side I/O for the Massive bars lake.

All network access is funnelled through here so the ingest orchestration and the
reader stay testable with injected fakes.

**Research-phase doctrine (P1.1, RESEARCH_COMPLETE; R8):** the SOURCE for the
by-ticker conversion is the raw day-file mirror on OUR OWN research bucket
(``massive/us_stocks_sip/day_aggs_v1/`` — operator-mirrored, gap-free
2016-07-05→2026-07-02). The default source client therefore uses the standard
OptionsRR credential chain, exactly like the destination client. The vendor
flat-file mode (external endpoint + ``MASSIVE_S3_*`` env keys) remains
available ONLY when an endpoint is explicitly configured — reserved for the
future paper/live phase; no vendor host is referenced as a default anywhere
on the research path.
"""

from __future__ import annotations

import gzip
import io
import json
import logging
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.ingest.massive_bars.paths import is_equity_lake_ticker

LOGGER = logging.getLogger("optionsr.ingest.massive_bars.source")

DEFAULT_ENV_FILE = Path.home() / ".optionsrr" / ".env"


def load_env_file(path: Path | str = DEFAULT_ENV_FILE) -> dict[str, str]:
    """Parse a ``KEY=VALUE`` env file into a dict (empty if absent)."""
    path = Path(path)
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def make_source_s3_client(
    *,
    endpoint: str | None = None,
    env: dict[str, str] | None = None,
    profile_name: str = "optionsrr",
    region_name: str = "us-east-1",
) -> Any:
    """boto3 client for the bars SOURCE (read-only).

    Default (``endpoint`` empty/None): the own-account research bucket mirror,
    standard credential chain / ``optionsrr`` profile — the research-phase
    source (P1.1; R8: no vendor endpoint on the research path). An explicitly
    configured external ``endpoint`` selects the vendor flat-file mode
    (``MASSIVE_S3_*`` env keys) — reserved for the future paper/live phase.
    """
    import boto3  # type: ignore[import-untyped]
    from botocore.config import Config

    if not endpoint:
        return boto3.Session(profile_name=profile_name).client(
            "s3",
            region_name=region_name,
            config=Config(retries={"max_attempts": 5}, max_pool_connections=20),
        )
    env = env if env is not None else load_env_file()
    ak = env.get("MASSIVE_S3_ACCESS_KEY")
    sk = env.get("MASSIVE_S3_SECRET_KEY")
    if not ak or not sk:
        raise RuntimeError("MASSIVE_S3_ACCESS_KEY / MASSIVE_S3_SECRET_KEY missing from env")
    session = boto3.Session(aws_access_key_id=ak, aws_secret_access_key=sk)
    return session.client(
        "s3",
        endpoint_url=env.get("MASSIVE_S3_ENDPOINT", endpoint),
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 5},
            max_pool_connections=20,
        ),
    )


def make_dest_s3_client(*, profile_name: str = "optionsrr", region_name: str = "us-east-1") -> Any:
    """boto3 client for the OptionsRR-owned destination bars bucket."""
    import boto3  # type: ignore[import-untyped]

    return boto3.Session(profile_name=profile_name).client("s3", region_name=region_name)


def make_dest_sts_client(*, profile_name: str = "optionsrr", region_name: str = "us-east-1") -> Any:
    """boto3 STS client on the destination profile (pre-flight GetCallerIdentity)."""
    import boto3  # type: ignore[import-untyped]

    return boto3.Session(profile_name=profile_name).client("sts", region_name=region_name)


def put_lake_object(
    dest_client: Any,
    *,
    bucket: str,
    key: str,
    body: bytes,
    storage_class: str,
    content_type: str | None = None,
) -> None:
    """Destination ``PutObject`` for a lake object with Path A storage class.

    LOCK-045 K42 (Path A): every ``.parquet`` write to the research lake sets
    ``StorageClass`` at PutObject time rather than relying on a lifecycle
    transition. Routing every destination write through this one helper keeps
    that guarantee in a single, auditable place for both bars and
    corporate-actions Parquet (and the internal year done-markers).
    """
    extra: dict[str, Any] = {}
    if content_type is not None:
        extra["ContentType"] = content_type
    dest_client.put_object(Bucket=bucket, Key=key, Body=body, StorageClass=storage_class, **extra)


def list_day_keys(
    client: Any, bucket: str, day_aggs_prefix: str, year: int, month: int
) -> list[str]:
    """List the ``.csv.gz`` day-file keys for one (year, month), sorted ascending."""
    prefix = f"{day_aggs_prefix.rstrip('/')}/{year:04d}/{month:02d}/"
    keys: list[str] = []
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []) or []:
            if obj["Key"].endswith(".csv.gz"):
                keys.append(obj["Key"])
    keys.sort()
    return keys


def date_from_key(key: str) -> date:
    """Derive the bar date from the ``YYYY-MM-DD.csv.gz`` key (the DQ guard).

    ``window_start`` is deliberately NOT used to set the date — it is a
    session-open epoch and is kept only as a provenance column.
    """
    stem = key.rsplit("/", 1)[-1].removesuffix(".csv.gz")
    return date.fromisoformat(stem)


def download_day_frame(client: Any, bucket: str, key: str) -> pd.DataFrame:
    """Download + parse one day file into an equity-only RAW bars frame.

    Columns: ``ticker, date, open, high, low, close, volume(float), transactions,
    window_start_ns``. ``date`` comes from the key; ``volume`` is parsed as float
    (recent-era volume is fractional). Returns an empty frame for an empty file.

    D-1 ingest contract (operator decision 2026-07-15, P15_RUN2_TRIAGE.md):
    rows whose VERBATIM ticker fails :func:`paths.is_equity_lake_ticker`
    (lowercase marker chars = preferred/rights/sibling share classes) are
    dropped BEFORE the uppercase fold — folding ``CpK`` onto ``CPK`` would
    interleave two instruments in one by-ticker series. This is the SINGLE
    filter call site; every by-ticker derivation (``ingest.ingest_bars`` and
    the D-1 re-derivation driver) reads day frames only through here.
    """
    obj = client.get_object(Bucket=bucket, Key=key)
    body = obj["Body"].read()
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as gz:
        df = pd.read_csv(gz)
    if df.empty:
        return df
    bar_date = date_from_key(key)
    df = df.rename(columns={"window_start": "window_start_ns"})
    df["date"] = bar_date
    df["ticker"] = df["ticker"].astype(str)
    df = df[df["ticker"].map(is_equity_lake_ticker)].copy()  # D-1: BEFORE .upper()
    df["ticker"] = df["ticker"].str.upper()
    df["volume"] = df["volume"].astype("float64")  # FRACTIONAL — never int
    df["transactions"] = df["transactions"].fillna(0).astype("int64")
    df["window_start_ns"] = df["window_start_ns"].astype("int64")
    for col in ("open", "high", "low", "close"):
        df[col] = df[col].astype("float64")
    return df[
        [
            "ticker",
            "date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "transactions",
            "window_start_ns",
        ]
    ]


def _http_get_json(url: str, api_key: str, *, timeout: float = 30.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return dict(json.loads(resp.read().decode()))


class CorpActionsPullError(RuntimeError):
    """A corp-actions REST pull could not be completed exhaustively.

    Raised instead of returning a silently-truncated reference table
    (PR-DATA-SCAN-001-era defect: the 2026-07-06 dividends pull landed at
    exactly 1,000,000 rows == the old max_pages*limit cap, as did M1.1/D50)."""


def fetch_corporate_actions(
    api_key: str,
    kind: str,
    *,
    # No vendor default (R8: no vendor endpoint on the research path) — the
    # caller must configure the REST base explicitly; this function is
    # reserved for the future paper/live phase.
    rest_base: str,
    ticker: str | None = None,
    limit: int = 1000,
    max_pages: int = 50_000,
    retries: int = 3,
) -> list[dict[str, Any]]:
    """Pull ALL ``splits`` | ``dividends`` rows from the Massive REST reference API.

    Follows the Polygon-style ``next_url`` cursor until exhausted. Pass
    ``ticker`` to scope to one symbol (used by the bounded smoke).

    Fail-loud contract (2026-07-06): a terminal HTTP error mid-pull raises
    :class:`CorpActionsPullError` after ``retries`` attempts per page —
    NEVER returns a partial set — and exhausting ``max_pages`` with a
    ``next_url`` still pending also raises (a truncated reference table is
    worse than no table; see fail-loud/dead-letter doctrine, L28).
    """
    if kind not in ("splits", "dividends"):
        raise ValueError(f"unknown corp-action kind {kind!r}")
    url: str | None = f"{rest_base}/v3/reference/{kind}?limit={limit}"
    if ticker:
        url += f"&ticker={ticker.upper()}"
    out: list[dict[str, Any]] = []
    pages = 0
    while url and pages < max_pages:
        attempt = 0
        while True:
            try:
                body = _http_get_json(url, api_key)
                break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
                attempt += 1
                if attempt > retries:
                    raise CorpActionsPullError(
                        f"corp-action pull ({kind}) failed at page {pages} after "
                        f"{retries} retries: {exc} — refusing to write a partial table"
                    ) from exc
                LOGGER.warning(
                    "corp-action pull (%s) page %d attempt %d/%d failed: %s — retrying",
                    kind,
                    pages,
                    attempt,
                    retries,
                    exc,
                )
                time.sleep(2 ** (attempt - 1))
        out.extend(body.get("results", []) or [])
        nxt = body.get("next_url")
        url = str(nxt) if nxt else None
        pages += 1
    if url is not None:
        raise CorpActionsPullError(
            f"corp-action pull ({kind}) hit max_pages={max_pages} with more data pending "
            f"({len(out)} rows gathered) — refusing to write a truncated table"
        )
    return out
