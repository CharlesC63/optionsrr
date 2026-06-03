"""Unit tests for the Sleeve-A event panel (bull_aligned onset + tb exits)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.A.events import attach_triple_barrier_exits, compute_bull_onset_events


def _panel(close: np.ndarray, ticker: str = "TST") -> pd.DataFrame:
    n = len(close)
    dates = pd.bdate_range("2021-01-04", periods=n)
    df = pd.DataFrame(
        {
            "open": close,
            "high": close * 1.001,
            "low": close * 0.999,
            "close": close,
            "volume": np.full(n, 1e6),
        },
        index=pd.MultiIndex.from_product([dates, [ticker]], names=["trade_date", "ticker"]),
    )
    return df


def test_steady_uptrend_produces_one_onset() -> None:
    # Monotonic rise → EMA stack becomes bull_aligned once (after burn-in) and stays.
    close = 100 + np.arange(200) * 0.5
    panel = _panel(close)
    onsets = compute_bull_onset_events(panel, ["TST"])
    assert len(onsets) == 1
    assert (onsets["trade_date"] >= panel.index.get_level_values("trade_date")[89]).all()


def test_declining_series_no_onset() -> None:
    # Monotonic decline → close never sits above an ascending EMA stack.
    close = 200 - np.arange(200) * 0.5
    panel = _panel(close)
    onsets = compute_bull_onset_events(panel, ["TST"])
    assert len(onsets) == 0


def test_attach_exits_forward_and_drops_unobservable_tail() -> None:
    close = 100 + np.arange(200) * 0.5
    panel = _panel(close)
    onsets = compute_bull_onset_events(panel, ["TST"])
    ev = attach_triple_barrier_exits(onsets, panel, vert=20)
    assert len(ev) >= 1
    for _, r in ev.iterrows():
        assert pd.Timestamp(r["exit_date"]) > pd.Timestamp(r["trade_date"])
        assert r["tb_barrier"] in {"pt", "sl", "vert"}
