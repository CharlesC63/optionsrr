"""Hermetic tests for the sleeves/_bars.py daily-bars seam (PR-SYS-CORE-042).

The production panel loader is replaced by fixture frames via the
``panel_loader`` seam; the no-network client class is exercised directly so
the cache-only guarantee (a miss raises the NoSuchKey shape the loaders treat
as partition-absent, never a vendor call) is pinned.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
import pytest

from optionsr.sleeves._bars import (
    BAR_COLUMNS,
    _NoNetworkS3Client,
    load_daily_bars,
)

_START = dt.date(2023, 1, 2)
_END = dt.date(2023, 1, 6)


def _panel(rows: dict[tuple[str, str], tuple[float, ...]]) -> pd.DataFrame:
    """Build a (trade_date, ticker) MultiIndex OHLCV panel like the loader's."""
    index = pd.MultiIndex.from_tuples(
        [(pd.Timestamp(d), t) for (d, t) in rows], names=["trade_date", "ticker"]
    )
    cols = ["open", "high", "low", "close", "volume", "vwap", "n_trades"]
    return pd.DataFrame([list(v) for v in rows.values()], index=index, columns=cols)


def _fixture_panel() -> pd.DataFrame:
    return _panel(
        {
            ("2023-01-04", "SPY"): (101.0, 103.0, 100.0, 102.5, 1200.0, 101.9, 10.0),
            ("2023-01-03", "SPY"): (100.0, 102.0, 99.0, 101.0, 1000.0, 100.7, 9.0),
            ("2023-01-05", "SPY"): (102.0, 104.0, 101.5, float("nan"), 0.0, 102.0, 0.0),
            ("2023-01-03", "QQQ"): (300.0, 305.0, 299.0, 304.0, 2000.0, 302.1, 20.0),
        }
    )


def _loader_for(panel: pd.DataFrame):
    calls: list[tuple[list[str], dt.date, dt.date]] = []

    def _loader(tickers: list[str], *, start: dt.date, end: dt.date) -> pd.DataFrame:
        calls.append((tickers, start, end))
        return panel

    return _loader, calls


def test_returns_single_ticker_bars_with_fixed_contract() -> None:
    loader, calls = _loader_for(_fixture_panel())
    bars = load_daily_bars("SPY", _START, _END, panel_loader=loader)

    assert calls == [(["SPY"], _START, _END)]
    assert tuple(bars.columns) == BAR_COLUMNS
    # NaN-close row (2023-01-05, the cache-miss rendering) dropped; ascending dates.
    assert list(bars["trade_date"]) == [dt.date(2023, 1, 3), dt.date(2023, 1, 4)]
    assert all(isinstance(d, dt.date) for d in bars["trade_date"])
    assert bars["close"].tolist() == [101.0, 102.5]
    assert bars["volume"].tolist() == [1000.0, 1200.0]


def test_other_tickers_rows_never_leak() -> None:
    loader, _calls = _loader_for(_fixture_panel())
    bars = load_daily_bars("QQQ", _START, _END, panel_loader=loader)
    assert bars["close"].tolist() == [304.0]


def test_empty_panel_yields_empty_contract_frame() -> None:
    empty = _panel({})
    loader, _calls = _loader_for(empty)
    bars = load_daily_bars("SPY", _START, _END, panel_loader=loader)
    assert tuple(bars.columns) == BAR_COLUMNS
    assert len(bars) == 0


def test_all_nan_close_yields_empty_frame() -> None:
    panel = _panel({("2023-01-03", "SPY"): (1.0, 1.0, 1.0, float("nan"), 0.0, 1.0, 0.0)})
    loader, _calls = _loader_for(panel)
    bars = load_daily_bars("SPY", _START, _END, panel_loader=loader)
    assert len(bars) == 0


def test_ticker_absent_from_panel_yields_empty_frame() -> None:
    panel = _panel({("2023-01-03", "QQQ"): (1.0, 2.0, 0.5, 1.5, 10.0, 1.2, 1.0)})
    loader, _calls = _loader_for(panel)
    bars = load_daily_bars("SPY", _START, _END, panel_loader=loader)
    assert tuple(bars.columns) == BAR_COLUMNS
    assert len(bars) == 0


def test_loader_returning_none_yields_empty_frame() -> None:
    bars = load_daily_bars("SPY", _START, _END, panel_loader=lambda _t, *, start, end: None)
    assert tuple(bars.columns) == BAR_COLUMNS
    assert len(bars) == 0


def test_lowercase_ticker_matches_the_uppercased_panel_index() -> None:
    loader, _calls = _loader_for(_fixture_panel())
    bars = load_daily_bars("spy", _START, _END, panel_loader=loader)
    assert bars["close"].tolist() == [101.0, 102.5]


def test_total_cache_miss_yields_empty_frame_without_network(tmp_path: Path) -> None:
    # DEFAULT path (no injected loader) against an empty cache dir: the panel
    # loader's empty-result raise is contained to the documented empty-frame
    # contract, and the pinned no-network client guarantees no vendor call.
    bars = load_daily_bars("SPY", _START, _END, cache_dir=tmp_path / "massive")
    assert tuple(bars.columns) == BAR_COLUMNS
    assert len(bars) == 0


def test_no_network_client_raises_partition_absent_shape() -> None:
    # The pinned client makes cache misses render as NoSuchKey — the exact shape
    # massive_loader._load_one_partition treats as partition-absent (NaN rows),
    # so the default path can NEVER reach a vendor.
    client = _NoNetworkS3Client()
    with pytest.raises(Exception) as excinfo:
        client.get_object(Bucket="x", Key="y")
    assert excinfo.value.response["Error"]["Code"] == "NoSuchKey"  # type: ignore[attr-defined]
