"""test_historical_provider_cache_hit.py

Verify that after the cache is warm, a second get() call performs zero S3
downloads (all data comes from the local LRU cache).

Strategy: mock boto3.Session so any S3 call raises AssertionError on the
second call; confirm the first call populates the cache and the second call
succeeds without touching S3.
"""

from __future__ import annotations

import io
import json
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd

from optionsr.data.marketstate import HistoricalMarketStateProvider


def _make_parquet_bytes(source: str, trade_date: str, ticker: str = "SPY") -> bytes:
    """Build a minimal valid parquet for the given source and trade_date."""
    if source == "cores":
        df = pd.DataFrame(
            [
                {
                    "trade_date": trade_date,
                    "ticker": ticker,
                    "atm_iv_30d": 0.1072,
                    "atm_iv_60d": 0.1095,
                    "atm_iv_90d": 0.1131,
                    "iv_pctile_1y": 21.0,
                    "skew_30d": 3.47,
                }
            ]
        )
    elif source == "hvs":
        df = pd.DataFrame(
            [
                {
                    "trade_date": trade_date,
                    "ticker": ticker,
                    "hv_5d": 0.1097,
                    "hv_10d": 0.0952,
                    "hv_20d": 0.0897,
                    "hv_30d": 0.0962,
                    "hv_60d": 0.1038,
                    "hv_90d": 0.1095,
                    "hv_180d": float("nan"),
                    "hv_360d": float("nan"),
                }
            ]
        )
    elif source == "summaries":
        df = pd.DataFrame(
            [
                {
                    "trade_date": trade_date,
                    "ticker": ticker,
                    "iv_30d_smv": 0.1072,
                    "iv_60d_smv": 0.1095,
                    "iv_90d_smv": 0.1131,
                }
            ]
        )
    elif source == "ivrank":
        df = pd.DataFrame(
            [
                {
                    "trade_date": trade_date,
                    "ticker": ticker,
                    "iv_rank": 55.0,
                    "iv_pct": 60.0,
                }
            ]
        )
    else:
        df = pd.DataFrame([{"trade_date": trade_date, "ticker": ticker}])

    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    return buf.getvalue()


def _make_manifest(source: str, ticker: str, year: int, month: int, n_rows: int = 1) -> bytes:
    m = {
        "manifest_version": "v1",
        "backfill_script_version": "0.2.0",
        "source": source,
        "ticker": ticker,
        "year": year,
        "month": month,
        "n_rows": n_rows,
        "parquet_sha256": "aabbcc",
        "row_key_hash": "ddeeff",
        "written_at_utc": "2026-05-23T00:00:00Z",
    }
    return json.dumps(m).encode()


def _build_mock_s3(
    trade_date: str, ticker: str = "SPY", year: int = 2024, month: int = 7
) -> MagicMock:
    """Build a mock boto3 S3 client that returns valid parquets + manifests."""
    sources = ["cores", "hvs", "summaries", "ivrank"]

    def get_object(Bucket, Key):  # noqa: N803
        for src in sources:
            manifest_key = (
                f"historical/{ticker}/{src}/yyyy={year}/mm={month:02d}/"
                f"{ticker}_{src}_{year}-{month:02d}.manifest.json"
            )
            parquet_key = (
                f"historical/{ticker}/{src}/yyyy={year}/mm={month:02d}/"
                f"{ticker}_{src}_{year}-{month:02d}.parquet"
            )
            if Key == manifest_key:
                return {"Body": io.BytesIO(_make_manifest(src, ticker, year, month))}
            if Key == parquet_key:
                return {"Body": io.BytesIO(_make_parquet_bytes(src, trade_date, ticker))}
        # Unknown key
        exc = type("NoSuchKey", (Exception,), {})()
        raise exc

    mock_s3 = MagicMock()
    mock_s3.get_object.side_effect = get_object
    mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})
    return mock_s3


def test_second_get_makes_no_s3_calls() -> None:
    """After a warm first call, second get() must not call S3 at all."""
    trade_date = date(2024, 7, 15)
    ticker = "SPY"
    year, month = 2024, 7

    mock_s3 = _build_mock_s3(trade_date.isoformat(), ticker, year, month)

    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir)
        provider = HistoricalMarketStateProvider(cache_dir=cache_dir)
        provider._s3 = mock_s3

        # First call — populates cache, hits S3
        ms1 = provider.get(ticker, trade_date)
        assert ms1.provider_mode == "historical"
        first_call_count = mock_s3.get_object.call_count
        assert first_call_count > 0, "First call should hit S3"

        # Reset call count
        mock_s3.get_object.reset_mock()

        # Second call — should read entirely from cache
        ms2 = provider.get(ticker, trade_date)
        assert ms2.provider_mode == "historical"
        assert mock_s3.get_object.call_count == 0, (
            f"Second get() made {mock_s3.get_object.call_count} S3 call(s); "
            "expected 0 (cache should be warm)"
        )


def test_cache_populated_after_first_get() -> None:
    """After the first get(), local parquet files must exist for each source."""
    trade_date = date(2024, 7, 15)
    ticker = "SPY"
    year, month = 2024, 7
    sources = ["cores", "hvs", "summaries", "ivrank"]

    mock_s3 = _build_mock_s3(trade_date.isoformat(), ticker, year, month)

    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir)
        provider = HistoricalMarketStateProvider(cache_dir=cache_dir)
        provider._s3 = mock_s3

        provider.get(ticker, trade_date)

        cache = provider._cache
        for src in sources:
            assert cache.contains(
                ticker, src, year, month
            ), f"Cache miss for {src} after first get()"
