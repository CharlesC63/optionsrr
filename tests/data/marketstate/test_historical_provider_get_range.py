"""test_historical_provider_get_range.py

Verify get_range(ticker, start, end) yields exactly the expected trading days:
  - SPY 2024-07-01 → 2024-07-31 must yield 22 trading days
  - No weekends
  - No July 4th (US Independence Day holiday)

Uses a mock S3 client backed by synthetic parquets so no real AWS calls.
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


def _minimal_parquet(source: str, dates: list[str], ticker: str = "SPY") -> bytes:
    """Build a parquet covering all dates in the month for one source."""
    if source == "cores":
        rows = [
            {
                "trade_date": td,
                "ticker": ticker,
                "atm_iv_30d": 0.107,
                "atm_iv_60d": 0.109,
                "atm_iv_90d": 0.113,
                "iv_pctile_1y": 21.0,
                "skew_30d": 3.47,
            }
            for td in dates
        ]
    elif source == "hvs":
        rows = [
            {
                "trade_date": td,
                "ticker": ticker,
                "hv_5d": 0.110,
                "hv_10d": 0.095,
                "hv_20d": 0.090,
                "hv_30d": 0.096,
                "hv_60d": 0.104,
                "hv_90d": 0.110,
                "hv_180d": float("nan"),
                "hv_360d": float("nan"),
            }
            for td in dates
        ]
    elif source == "summaries":
        rows = [
            {
                "trade_date": td,
                "ticker": ticker,
                "iv_30d_smv": 0.107,
                "iv_60d_smv": 0.109,
                "iv_90d_smv": 0.113,
            }
            for td in dates
        ]
    elif source == "ivrank":
        rows = [
            {
                "trade_date": td,
                "ticker": ticker,
                "iv_rank": 55.0,
                "iv_pct": 60.0,
            }
            for td in dates
        ]
    else:
        rows = [{"trade_date": td, "ticker": ticker} for td in dates]

    buf = io.BytesIO()
    pd.DataFrame(rows).to_parquet(buf, index=False)
    return buf.getvalue()


def _manifest(source: str, ticker: str, year: int, month: int, n_rows: int) -> bytes:
    m = {
        "manifest_version": "v1",
        "backfill_script_version": "0.2.0",
        "source": source,
        "ticker": ticker,
        "year": year,
        "month": month,
        "n_rows": n_rows,
        "parquet_sha256": "aabb",
        "row_key_hash": "ccdd",
        "written_at_utc": "2026-05-23T00:00:00Z",
    }
    return json.dumps(m).encode()


# July 2024 trading days (22 expected: Jul 4 is holiday)
_JULY_2024_TRADING_DAYS = [
    "2024-07-01",
    "2024-07-02",
    "2024-07-03",
    # 2024-07-04 = Independence Day (holiday)
    "2024-07-05",
    "2024-07-08",
    "2024-07-09",
    "2024-07-10",
    "2024-07-11",
    "2024-07-12",
    "2024-07-15",
    "2024-07-16",
    "2024-07-17",
    "2024-07-18",
    "2024-07-19",
    "2024-07-22",
    "2024-07-23",
    "2024-07-24",
    "2024-07-25",
    "2024-07-26",
    "2024-07-29",
    "2024-07-30",
    "2024-07-31",
]


def _build_mock_s3() -> MagicMock:
    sources = ["cores", "hvs", "summaries", "ivrank"]
    ticker = "SPY"
    year, month = 2024, 7
    n_rows = len(_JULY_2024_TRADING_DAYS)

    parquet_map = {src: _minimal_parquet(src, _JULY_2024_TRADING_DAYS, ticker) for src in sources}
    manifest_map = {src: _manifest(src, ticker, year, month, n_rows) for src in sources}

    NoSuchKey = type("NoSuchKey", (Exception,), {})

    def get_object(Bucket, Key):  # noqa: N803
        for src in sources:
            mkey = f"historical/{ticker}/{src}/yyyy={year}/mm={month:02d}/{ticker}_{src}_{year}-{month:02d}.manifest.json"
            pkey = f"historical/{ticker}/{src}/yyyy={year}/mm={month:02d}/{ticker}_{src}_{year}-{month:02d}.parquet"
            if Key == mkey:
                return {"Body": io.BytesIO(manifest_map[src])}
            if Key == pkey:
                return {"Body": io.BytesIO(parquet_map[src])}
        raise NoSuchKey(f"Not found: {Key}")

    mock_s3 = MagicMock()
    mock_s3.get_object.side_effect = get_object
    mock_s3.exceptions.NoSuchKey = NoSuchKey
    return mock_s3


def test_get_range_yields_22_trading_days() -> None:
    """get_range(SPY, 2024-07-01, 2024-07-31) must yield exactly 22 trading days."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _build_mock_s3()

        results = list(provider.get_range("SPY", date(2024, 7, 1), date(2024, 7, 31)))
        assert len(results) == 22, f"Expected 22 trading days, got {len(results)}"


def test_get_range_no_weekends() -> None:
    """get_range must not yield any weekend dates."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _build_mock_s3()

        results = list(provider.get_range("SPY", date(2024, 7, 1), date(2024, 7, 31)))
        dates = [td for td, _ in results]
        for d in dates:
            assert d.weekday() < 5, f"Weekend date {d} should not appear in results"


def test_get_range_no_july_4th() -> None:
    """get_range must not yield July 4th 2024 (US Independence Day)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _build_mock_s3()

        results = list(provider.get_range("SPY", date(2024, 7, 1), date(2024, 7, 31)))
        dates = [td for td, _ in results]
        assert date(2024, 7, 4) not in dates, "July 4th is a holiday and must be excluded"


def test_get_range_dates_are_sorted() -> None:
    """Dates from get_range must be in ascending chronological order."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _build_mock_s3()

        results = list(provider.get_range("SPY", date(2024, 7, 1), date(2024, 7, 31)))
        dates = [td for td, _ in results]
        assert dates == sorted(dates), "Dates must be sorted ascending"


def test_get_range_marketstates_are_historical() -> None:
    """Every MarketState from get_range must have provider_mode='historical'."""
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = HistoricalMarketStateProvider(cache_dir=Path(tmpdir))
        provider._s3 = _build_mock_s3()

        results = list(provider.get_range("SPY", date(2024, 7, 1), date(2024, 7, 15)))
        for td, ms in results:
            assert (
                ms.provider_mode == "historical"
            ), f"MarketState for {td} has provider_mode={ms.provider_mode!r}"
