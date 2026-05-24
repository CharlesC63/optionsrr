"""test_historical_provider_stub_raises.py

Verify that requesting a stub source (divs, earnings, splits) raises
HistoricalDataStub.

These sources are not available in the S3 backfill on the current ORATS
token plan. The provider raises immediately without making any S3 call.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from optionsr.data.marketstate import HistoricalDataStub, HistoricalMarketStateProvider
from optionsr.data.marketstate._errors import HistoricalDataError


def _provider_with_no_s3(tmpdir: str) -> HistoricalMarketStateProvider:
    """Provider whose S3 client is a mock that asserts it is never called."""
    provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
    mock_s3 = MagicMock()
    mock_s3.get_object.side_effect = AssertionError("S3 should not be called for stub sources")
    mock_s3.exceptions.NoSuchKey = type("NoSuchKey", (Exception,), {})
    provider._s3 = mock_s3
    return provider


def test_divs_raises_stub() -> None:
    """Requesting 'divs' source raises HistoricalDataStub immediately."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = _provider_with_no_s3(tmpdir)
        with pytest.raises(HistoricalDataStub):
            provider._load_parquet_table("SPY", "divs", 2024, 7)


def test_earnings_raises_stub() -> None:
    """Requesting 'earnings' source raises HistoricalDataStub immediately."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = _provider_with_no_s3(tmpdir)
        with pytest.raises(HistoricalDataStub):
            provider._load_parquet_table("SPY", "earnings", 2024, 7)


def test_splits_raises_stub() -> None:
    """Requesting 'splits' source raises HistoricalDataStub immediately."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = _provider_with_no_s3(tmpdir)
        with pytest.raises(HistoricalDataStub):
            provider._load_parquet_table("SPY", "splits", 2024, 7)


def test_stub_is_subclass_of_historical_data_error() -> None:
    """HistoricalDataStub must be catch-able via HistoricalDataError."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = _provider_with_no_s3(tmpdir)
        with pytest.raises(HistoricalDataError):
            provider._load_parquet_table("SPY", "divs", 2024, 1)


def test_stub_does_not_make_s3_call() -> None:
    """HistoricalDataStub must be raised before any S3 GetObject is attempted."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = _provider_with_no_s3(tmpdir)
        # The mock's get_object raises AssertionError if called, so if we
        # reach it the test fails with AssertionError, not HistoricalDataStub.
        with pytest.raises(HistoricalDataStub):
            provider._load_parquet_table("SPY", "divs", 2024, 7)
        # Confirm no S3 call was made
        provider._s3.get_object.assert_not_called()


def test_stub_error_message_contains_source_name() -> None:
    """HistoricalDataStub message must name the stub source."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = _provider_with_no_s3(tmpdir)
        with pytest.raises(HistoricalDataStub, match="divs"):
            provider._load_parquet_table("SPY", "divs", 2024, 7)
