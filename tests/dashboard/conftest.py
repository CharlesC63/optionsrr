"""Hermetic fixtures for the dashboard tests (PR-DASH-01).

Everything runs against tiny synthetic frames and tmp_path parquet caches —
no lake, no network, no live ORATS/Massive access anywhere.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def make_ohlcv(
    n: int = 300, *, seed: int = 42, start: str = "2024-01-01", trend: float = 30.0
) -> pd.DataFrame:
    """Synthetic daily OHLCV frame (mirrors tests/indicators/conftest.py style)."""
    rng = np.random.default_rng(seed)
    close = np.linspace(100.0, 100.0 + trend, n) + rng.normal(0, 0.3, n)
    close = np.clip(close, 5.0, None)
    frame = pd.DataFrame(
        {
            "open": close - rng.normal(0, 0.2, n),
            "high": close + rng.uniform(0.2, 0.8, n),
            "low": close - rng.uniform(0.2, 0.8, n),
            "close": close,
            "volume": rng.integers(1_000_000, 2_000_000, n).astype(float),
        },
        index=pd.date_range(start, periods=n, freq="B"),
    )
    return frame


@pytest.fixture
def uptrend_300() -> pd.DataFrame:
    return make_ohlcv(300, seed=42, trend=30.0)


@pytest.fixture
def downtrend_300() -> pd.DataFrame:
    # Steep enough that the trend dominates the noise (TenX ADX > 20).
    return make_ohlcv(300, seed=43, trend=-60.0)


def write_massive_cache(
    root: Path, ticker: str, frame: pd.DataFrame, *, asset_class: str = "equities"
) -> None:
    """Write a frame into the canonical monthly-partition cache layout."""
    df = frame.copy()
    df["trade_date"] = [ts.strftime("%Y-%m-%d") for ts in df.index]
    df["ticker"] = ticker
    df["volume"] = df["volume"].astype("int64")
    df["vwap"] = np.nan
    df["n_trades"] = np.int64(1000)
    df = df.reset_index(drop=True)[
        ["trade_date", "ticker", "open", "high", "low", "close", "volume", "vwap", "n_trades"]
    ]
    for (year, month), part in df.groupby(
        [df["trade_date"].str[:4].astype(int), df["trade_date"].str[5:7].astype(int)]
    ):
        out = (
            root
            / asset_class
            / ticker
            / f"yyyy={year:04d}"
            / f"mm={month:02d}"
            / f"{ticker}_{asset_class}_{year:04d}-{month:02d}.parquet"
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        part.reset_index(drop=True).to_parquet(out)


def write_massive_lake(root: Path, ticker: str, frame: pd.DataFrame) -> None:
    """Write a frame into the massive_lake day_aggs staging layout."""
    df = frame.copy()
    df["date"] = [ts.strftime("%Y-%m-%d") for ts in df.index]
    df["ticker"] = ticker
    df["transactions"] = np.int64(1000)
    df["window_start_ns"] = np.int64(0)
    df = df.reset_index(drop=True)[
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
    for (year, month), part in df.groupby(
        [df["date"].str[:4].astype(int), df["date"].str[5:7].astype(int)]
    ):
        out = (
            root
            / ticker
            / "day_aggs"
            / f"yyyy={year:04d}"
            / f"mm={month:02d}"
            / f"{ticker}_day_aggs_{year:04d}-{month:02d}.parquet"
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        part.reset_index(drop=True).to_parquet(out)


def write_cores_cache(root: Path, ticker: str, days: list[tuple[str, float, float]]) -> None:
    """Write per-day ORATS cores parquets: (date, iv30d, ivPctile1y) rows."""
    for date_str, iv30d, pctile in days:
        out = root / ticker / f"{date_str}.parquet"
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(
            {
                "ticker": [ticker],
                "tradeDate": [date_str],
                "iv30d": [iv30d],
                "ivPctile1y": [pctile],
            }
        ).to_parquet(out)


@pytest.fixture
def cache_root(tmp_path: Path) -> Path:
    """A cache root with two bar tickers + one lake-fallback ticker + cores.

    - AAA: monthly cache, ~90 bars ending 2024-05-31
    - SPY: monthly cache (benchmark)
    - LKE: massive_lake staging only
    - ZZZ: nowhere -> must render no-data
    """
    root = tmp_path / "cache"
    bars = make_ohlcv(90, seed=7, start="2024-01-22", trend=10.0)
    spy = make_ohlcv(90, seed=8, start="2024-01-22", trend=5.0)
    lake = make_ohlcv(90, seed=9, start="2024-01-22", trend=-5.0)
    write_massive_cache(root / "massive", "AAA", bars)
    write_massive_cache(root / "massive", "SPY", spy)
    write_massive_lake(root / "massive_lake" / "historical", "LKE", lake)
    days = [(f"2024-05-{d:02d}", 20.0 + d / 2.0, 50.0 + d) for d in range(1, 21)]
    write_cores_cache(root / "orats" / "hist-eod-cores", "AAA", days)
    return root


END_2024 = dt.date(2024, 6, 30)
START_2024 = dt.date(2024, 1, 1)
