"""test_historical_provider_missing_raises.py

Verify that when the manifest is absent from S3 (no parquet was ever written),
_load_parquet_table raises HistoricalDataMissing.

Uses a mock S3 client that always returns NoSuchKey so no real S3 call is made.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from optionsr.data.marketstate import HistoricalDataMissing, HistoricalMarketStateProvider
from optionsr.data.marketstate._errors import HistoricalDataError


def _no_such_key_s3() -> MagicMock:
    """Build a mock S3 client that raises NoSuchKey on every get_object call."""
    NoSuchKey = type("NoSuchKey", (Exception,), {})

    mock_s3 = MagicMock()
    mock_s3.exceptions.NoSuchKey = NoSuchKey
    mock_s3.get_object.side_effect = NoSuchKey("No such key")
    return mock_s3


def test_missing_manifest_raises_historical_data_missing() -> None:
    """No manifest on S3 must raise HistoricalDataMissing (not NoSuchKey)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _no_such_key_s3()

        with pytest.raises(HistoricalDataMissing):
            provider._load_parquet_table("SPY", "cores", 2024, 7)


def test_missing_raises_for_non_ipo_ticker() -> None:
    """HistoricalDataMissing is raised even for tickers with no IPO entry."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _no_such_key_s3()

        with pytest.raises(HistoricalDataMissing):
            provider._load_parquet_table("NVDA", "hvs", 2023, 3)


def test_missing_error_message_contains_key() -> None:
    """HistoricalDataMissing message must reference the expected S3 key."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _no_such_key_s3()

        with pytest.raises(HistoricalDataMissing, match="SPY"):
            provider._load_parquet_table("SPY", "cores", 2024, 7)


def test_missing_is_subclass_of_historical_data_error() -> None:
    """HistoricalDataMissing must be catch-able via HistoricalDataError."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _no_such_key_s3()

        with pytest.raises(HistoricalDataError):
            provider._load_parquet_table("SPY", "summaries", 2024, 7)


def test_missing_parquet_after_manifest_raises() -> None:
    """If manifest exists but parquet is absent, HistoricalDataMissing is raised."""
    import io
    import json

    manifest_bytes = json.dumps(
        {
            "manifest_version": "v1",
            "backfill_script_version": "0.2.0",
            "source": "cores",
            "ticker": "SPY",
            "year": 2024,
            "month": 7,
            "n_rows": 22,
            "parquet_sha256": "abc123",
            "row_key_hash": "def456",
            "written_at_utc": "2026-05-23T00:00:00Z",
        }
    ).encode()

    NoSuchKey = type("NoSuchKey", (Exception,), {})
    call_count = [0]

    def get_object(Bucket, Key):  # noqa: N803
        call_count[0] += 1
        # First call (manifest) succeeds; subsequent calls (parquet) raise NoSuchKey
        if call_count[0] == 1:
            return {"Body": io.BytesIO(manifest_bytes)}
        raise NoSuchKey("parquet not found")

    mock_s3 = MagicMock()
    mock_s3.exceptions.NoSuchKey = NoSuchKey
    mock_s3.get_object.side_effect = get_object

    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = mock_s3

        with pytest.raises(HistoricalDataMissing, match="parquet"):
            provider._load_parquet_table("SPY", "cores", 2024, 7)
