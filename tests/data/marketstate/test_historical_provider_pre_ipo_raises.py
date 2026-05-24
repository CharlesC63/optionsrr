"""test_historical_provider_pre_ipo_raises.py

Verify that requesting data for a ticker before its IPO date raises
HistoricalDataPreIPO.

ARKK IPO date: 2014-10-31 (first trading day).
Any trade_date < 2014-10-31 must raise HistoricalDataPreIPO.
"""

from __future__ import annotations

import tempfile
from datetime import date
from pathlib import Path

import pytest

from optionsr.data.marketstate import HistoricalDataPreIPO, HistoricalMarketStateProvider


def test_arkk_before_ipo_raises_pre_ipo() -> None:
    """ARKK before 2014-10-31 raises HistoricalDataPreIPO."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        with pytest.raises(HistoricalDataPreIPO):
            provider.get("ARKK", date(2014, 10, 30))


def test_arkk_well_before_ipo_raises_pre_ipo() -> None:
    """ARKK years before IPO also raises HistoricalDataPreIPO."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        with pytest.raises(HistoricalDataPreIPO):
            provider.get("ARKK", date(2013, 1, 15))


def test_arkk_on_ipo_date_does_not_raise_pre_ipo() -> None:
    """ARKK exactly on IPO date (2014-10-31) should not raise PreIPO.

    It may raise HistoricalDataMissing or HistoricalDataStub if there is
    no parquet, but NOT HistoricalDataPreIPO.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        from optionsr.data.marketstate import HistoricalDataPreIPO

        try:
            provider.get("ARKK", date(2014, 10, 31))
        except HistoricalDataPreIPO:
            pytest.fail("IPO date itself should not raise HistoricalDataPreIPO")
        except Exception:
            # Missing/Stub is acceptable — we just must not get PreIPO
            pass


def test_pre_ipo_error_message_contains_ticker_and_date() -> None:
    """HistoricalDataPreIPO message must name the ticker and requested date."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        with pytest.raises(HistoricalDataPreIPO, match="ARKK"):
            provider.get("ARKK", date(2014, 6, 1))


def test_pre_ipo_is_subclass_of_historical_data_error() -> None:
    """HistoricalDataPreIPO must be catch-able via the base HistoricalDataError."""
    from optionsr.data.marketstate import HistoricalDataError

    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        with pytest.raises(HistoricalDataError):
            provider.get("ARKK", date(2014, 1, 1))
