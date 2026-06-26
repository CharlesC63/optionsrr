"""Reader tests for the Massive indices lake."""

from __future__ import annotations

import io
from datetime import date

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from optionsr.data.massive_indices_lake import load_indices_raw
from optionsr.ingest.massive_indices.config import load_config
from optionsr.ingest.massive_indices.paths import IndexPartition
from optionsr.ingest.massive_indices.schemas import INDICES_SCHEMA


def _body(symbol: str = "^VIX") -> bytes:
    df = pd.DataFrame(
        [
            {
                "trade_date": date(2024, 6, 6),
                "ticker": symbol,
                "open": 13.0,
                "high": 13.4,
                "low": 12.5,
                "close": 12.8,
                "volume": 0,
                "vwap": float("nan"),
                "n_trades": 0,
            },
            {
                "trade_date": date(2024, 6, 7),
                "ticker": symbol,
                "open": 12.9,
                "high": 13.3,
                "low": 12.7,
                "close": 13.1,
                "volume": 0,
                "vwap": float("nan"),
                "n_trades": 0,
            },
        ]
    )
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(df, schema=INDICES_SCHEMA, preserve_index=False), buf)
    return buf.getvalue()


def test_reader_resolves_new_by_symbol_key_shape_on_s3() -> None:
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    cfg = load_config()
    key = IndexPartition("^VIX", 2024).s3_key()
    assert key == "massive-indices/by-symbol/^VIX/2024.parquet"

    with moto.mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=cfg.bucket)
        s3.put_object(
            Bucket=cfg.bucket,
            Key=key,
            Body=_body(),
            StorageClass="INTELLIGENT_TIERING",
        )
        assert s3.head_object(Bucket=cfg.bucket, Key=key)["StorageClass"] == "INTELLIGENT_TIERING"
        panel = load_indices_raw(
            ["^VIX"],
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            lake_uri=cfg.lake_uri,
            cache_dir=None,
            client_factory=lambda: s3,
        )
    assert len(panel) == 2
    assert set(panel.index.get_level_values("ticker")) == {"^VIX"}
    assert float(panel["close"].iloc[-1]) == 13.1


def test_reader_returns_empty_for_legacy_key_shape() -> None:
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    cfg = load_config()
    legacy_key = "historical/massive/indices/^VIX/yyyy=2024/mm=06/^VIX_indices_2024-06.parquet"

    with moto.mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=cfg.bucket)
        s3.put_object(Bucket=cfg.bucket, Key=legacy_key, Body=_body())
        panel = load_indices_raw(
            ["^VIX"],
            start=date(2024, 6, 1),
            end=date(2024, 6, 30),
            lake_uri=cfg.lake_uri,
            cache_dir=None,
            client_factory=lambda: s3,
        )
    assert panel.empty
