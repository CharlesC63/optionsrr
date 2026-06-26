"""Read path for the Massive indices research lake.

The lake stores RAW index levels as the flat LOCK-045 §4.1 shape
``massive-indices/by-symbol/{SYM}/{YYYY}.parquet``. Symbols keep the leading
``^`` literally in S3 keys. Indices are calculated/cash-settled levels, so no
split/dividend adjustment is applied and all-zero volume is valid.
"""

from __future__ import annotations

import io
import logging
import os
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.ingest.massive_indices.config import load_config
from optionsr.ingest.massive_indices.paths import (
    IndexPartition,
    iter_years,
    parse_lake_uri,
    safe_symbol,
)
from optionsr.ingest.massive_indices.schemas import INDEX_VALUE_COLUMNS

__all__ = ["INDEX_VALUE_COLUMNS", "MassiveIndicesError", "load_indices_raw"]

logger = logging.getLogger("optionsr.data.massive_indices_lake")


class MassiveIndicesError(RuntimeError):
    """Raised when the reader cannot produce a usable indices panel."""


def _default_client_factory() -> Callable[[], Any]:
    from optionsr.ingest.massive_indices.source import make_dest_s3_client

    return make_dest_s3_client


def _read_object(lake_uri: str, key: str, client_factory: Callable[[], Any] | None) -> bytes | None:
    """Read one lake object's bytes, or ``None`` if absent."""
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        client = (client_factory or _default_client_factory())()
        try:
            resp = client.get_object(Bucket=bucket, Key=key)
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404", "NotFound"):
                return None
            raise
        return bytes(resp["Body"].read())
    assert local_base is not None
    path = local_base / key
    return path.read_bytes() if path.is_file() else None


def _read_partition(
    lake_uri: str,
    partition: IndexPartition,
    cache_dir: Path | None,
    client_factory: Callable[[], Any] | None,
) -> pd.DataFrame | None:
    key = partition.s3_key(parse_lake_uri(lake_uri)[2])
    cache_path = (cache_dir / key) if cache_dir is not None else None
    if cache_path is not None and cache_path.is_file():
        return pd.read_parquet(cache_path)
    data = _read_object(lake_uri, key, client_factory)
    if data is None:
        return None
    df = pd.read_parquet(io.BytesIO(data))
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_suffix(".parquet.tmp")
        df.to_parquet(tmp, index=False)
        os.replace(tmp, cache_path)
    return df


def _empty_panel() -> pd.DataFrame:
    idx = pd.MultiIndex.from_arrays(
        [pd.DatetimeIndex([], name="trade_date"), pd.Index([], dtype=object, name="ticker")],
        names=["trade_date", "ticker"],
    )
    return pd.DataFrame(index=idx, columns=list(INDEX_VALUE_COLUMNS))


def load_indices_raw(
    symbols: list[str] | tuple[str, ...],
    start: date,
    end: date,
    *,
    lake_uri: str | None = None,
    cache_dir: Path | None = Path("data/cache/massive_indices"),
    client_factory: Callable[[], Any] | None = None,
) -> pd.DataFrame:
    """Load RAW index levels into a ``(trade_date, ticker)`` MultiIndex panel.

    Reads each flat ``massive-indices/by-symbol/{SYM}/{YYYY}.parquet`` partition
    over ``[start, end]`` and returns columns ``open/high/low/close/volume/vwap``
    and ``n_trades``. No adjustment math is applied; zero volume is valid for
    calculated levels such as ``^VIX``.
    """
    if start > end:
        raise ValueError(f"start ({start}) must be <= end ({end})")
    if not symbols:
        raise ValueError("symbols is empty; nothing to load")
    lake_uri = lake_uri or load_config().lake_uri

    frames: list[pd.DataFrame] = []
    for raw_symbol in symbols:
        symbol = safe_symbol(raw_symbol)
        for year in iter_years(start, end):
            df = _read_partition(lake_uri, IndexPartition(symbol, year), cache_dir, client_factory)
            if df is not None and not df.empty:
                frames.append(df)

    if not frames:
        logger.info("massive_indices_lake: no index rows for %s over %s..%s", symbols, start, end)
        return _empty_panel()

    out = pd.concat(frames, ignore_index=True)
    out["trade_date"] = pd.to_datetime(out["trade_date"])
    out["ticker"] = out["ticker"].astype(str).map(safe_symbol)
    mask = (out["trade_date"] >= pd.Timestamp(start)) & (out["trade_date"] <= pd.Timestamp(end))
    out = out.loc[mask]
    if out.empty:
        return _empty_panel()
    keep = [c for c in INDEX_VALUE_COLUMNS if c in out.columns]
    return out.set_index(["trade_date", "ticker"]).sort_index()[keep]
