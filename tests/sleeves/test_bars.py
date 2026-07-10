"""Hermetic tests for the sleeves/_bars.py daily-bars seam (PR-SYS-CORE-042).

The production panel loader is replaced by fixture frames via the
``panel_loader`` seam; the default seam's error contract (``MassiveBarsError``
-> empty frame; anything else propagates loudly) is pinned via a monkeypatched
``massive_bars_lake.load_adjusted_bars`` — no S3, no network.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from optionsr.sleeves._bars import (
    BAR_COLUMNS,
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


def test_default_seam_contains_massive_bars_error_to_empty_frame(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # DEFAULT path (no injected loader): a MassiveBarsError from the lake reader
    # is the seam's total-miss contract -> empty frame, matching the pre-B-2b
    # behaviour on a total cache miss. Patched at the lazy-import target so the
    # test never touches S3.
    from optionsr.data import massive_bars_lake

    def _boom(*_a: object, **_k: object) -> pd.DataFrame:
        raise massive_bars_lake.MassiveBarsError("no usable panel")

    monkeypatch.setattr(massive_bars_lake, "load_adjusted_bars", _boom)
    bars = load_daily_bars("SPY", _START, _END)
    assert tuple(bars.columns) == BAR_COLUMNS
    assert len(bars) == 0


def test_default_seam_propagates_non_lake_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    # Credential / throttle / integrity errors must NOT be silently rendered as
    # empty bars — a fabricated survivorship gap is worse than a loud failure.
    from optionsr.data import massive_bars_lake

    def _cred_error(*_a: object, **_k: object) -> pd.DataFrame:
        raise RuntimeError("Unable to locate credentials")

    monkeypatch.setattr(massive_bars_lake, "load_adjusted_bars", _cred_error)
    with pytest.raises(RuntimeError, match="credentials"):
        load_daily_bars("SPY", _START, _END)


def test_default_seam_requests_panel_without_returns(monkeypatch: pytest.MonkeyPatch) -> None:
    # The seam feeds score functions OHLCV only; the lake's ret column is the
    # directional-P&L path's concern. Pin with_returns=False so a future edit
    # cannot silently double compute.
    from optionsr.data import massive_bars_lake

    seen: dict[str, object] = {}

    def _capture(tickers: list[str], **kwargs: object) -> pd.DataFrame:
        seen["tickers"] = tickers
        seen.update(kwargs)
        return _fixture_panel()

    monkeypatch.setattr(massive_bars_lake, "load_adjusted_bars", _capture)
    bars = load_daily_bars("SPY", _START, _END)
    assert seen["tickers"] == ["SPY"]
    assert seen["with_returns"] is False
    assert bars["close"].tolist() == [101.0, 102.5]
