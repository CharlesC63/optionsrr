"""Tests for src/optionsr/data/adjusted.py (PR-Data-Split-Adjustment).

No live data / no cache reads: synthetic in-memory panels and a monkeypatched
``load_massive_panel``. Covers the three things the loader promises —

  1. a 2:1 split is back-adjusted so returns are continuous (hand-computed);
  2. the regression guard trips loudly on an unregistered split-band move
     (including the SMH-style case where the raw ratio is 0.5106, OUTSIDE a
     naive 0.49-0.51 band);
  3. the raw-vs-adjusted contract: ``load_adjusted_ohlcv`` returns exactly
     ``back_adjust_panel(raw, actions)`` and leaves post-split rows at the raw
     (anchor) scale.
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.data import adjusted
from optionsr.data.adjusted import (
    DEFAULT_ACTIONS_PATH,
    Split,
    UnregisteredSplitError,
    back_adjust_panel,
    detect_unregistered_splits,
    load_adjusted_ohlcv,
    load_corporate_actions,
)


def _panel(closes: dict[str, list[float]], dates: pd.DatetimeIndex) -> pd.DataFrame:
    """Build a (trade_date, ticker) OHLCV panel from per-ticker close lists.

    open=low=close, high=close*1.01, volume=1000 constant, vwap=close,
    n_trades=10 — enough structure to exercise price/volume adjustment and the
    high>=low ordering invariant.
    """
    frames = []
    for tk, cl in closes.items():
        c = np.asarray(cl, dtype=float)
        frames.append(
            pd.DataFrame(
                {
                    "trade_date": dates,
                    "ticker": tk,
                    "open": c,
                    "high": c * 1.01,
                    "low": c * 0.99,
                    "close": c,
                    "volume": np.full(len(c), 1000.0),
                    "vwap": c,
                    "n_trades": np.full(len(c), 10),
                }
            )
        )
    return pd.concat(frames, ignore_index=True).set_index(["trade_date", "ticker"]).sort_index()


# --- back-adjustment ---------------------------------------------------------


def test_back_adjust_2to1_returns_continuous() -> None:
    dates = pd.bdate_range("2024-01-01", periods=6)
    # "True" continuous path on the post-split scale.
    true_path = [50.0, 51.0, 52.0, 53.0, 54.0, 55.0]
    # RAW = un-adjusted: pre-split (first 3 days) printed at 2x the true price;
    # split ex-date is the 4th bar (index 3).
    raw_close = [100.0, 102.0, 104.0, 53.0, 54.0, 55.0]
    raw = _panel({"AAA": raw_close}, dates)
    actions = {"AAA": [Split("AAA", dt.date(2024, 1, 4), 2.0)]}

    adj = back_adjust_panel(raw, actions)
    out = adj.xs("AAA", level="ticker")["close"]

    # Pre-split prices halved onto the post-split scale → exactly the true path.
    np.testing.assert_allclose(out.to_numpy(), true_path)
    # The cross-split return is now the genuine +1.92% (53/52-1), not -49%.
    ret = out.pct_change().to_numpy()
    assert ret[3] == pytest.approx(53.0 / 52.0 - 1.0)
    assert abs(ret[3]) < 0.05  # no fake -50% shock
    # Volume forward-adjusts: pre-split bars carry 2x shares, ex-date onward raw.
    vol = adj.xs("AAA", level="ticker")["volume"].to_numpy()
    np.testing.assert_allclose(vol, [2000, 2000, 2000, 1000, 1000, 1000])
    # high/low ordering preserved (per-row scalar multiply cannot reorder).
    assert bool((adj["high"] >= adj["low"]).all())


def test_back_adjust_compounds_two_splits() -> None:
    dates = pd.bdate_range("2024-01-01", periods=6)
    raw_close = [400.0, 400.0, 200.0, 200.0, 100.0, 100.0]
    raw = _panel({"BBB": raw_close}, dates)
    actions = {
        "BBB": [
            Split("BBB", dt.date(2024, 1, 3), 2.0),  # first 2 bars get x0.5
            Split("BBB", dt.date(2024, 1, 5), 2.0),  # first 4 bars get x0.5 again
        ]
    }
    out = back_adjust_panel(raw, actions).xs("BBB", level="ticker")["close"].to_numpy()
    # bars 0,1: x0.25 ; bars 2,3: x0.5 ; bars 4,5: x1.0  → fully continuous at 100.
    np.testing.assert_allclose(out, [100.0, 100.0, 100.0, 100.0, 100.0, 100.0])


def test_back_adjust_leaves_untouched_ticker_identical() -> None:
    dates = pd.bdate_range("2024-01-01", periods=4)
    raw = _panel({"AAA": [10, 11, 12, 13], "ZZZ": [20, 21, 22, 23]}, dates)
    actions = {"AAA": [Split("AAA", dt.date(2024, 1, 3), 2.0)]}
    adj = back_adjust_panel(raw, actions)
    zr = raw.xs("ZZZ", level="ticker")
    za = adj.xs("ZZZ", level="ticker")
    pd.testing.assert_frame_equal(zr, za)


def test_back_adjust_empty_actions_is_copy() -> None:
    dates = pd.bdate_range("2024-01-01", periods=3)
    raw = _panel({"AAA": [10, 11, 12]}, dates)
    adj = back_adjust_panel(raw, {})
    pd.testing.assert_frame_equal(raw, adj)
    assert adj is not raw  # a copy, never the same object


# --- regression guard --------------------------------------------------------


def test_detect_unregistered_split_trips_then_clears() -> None:
    dates = pd.bdate_range("2024-01-01", periods=5)
    raw = _panel({"AAA": [100.0, 101.0, 50.5, 51.0, 51.5]}, dates)  # 2:1 on bar 2
    # No table → flagged.
    flagged = detect_unregistered_splits(raw, {})
    assert len(flagged) == 1
    f = flagged[0]
    assert f.ticker == "AAA"
    assert f.date.date() == dt.date(2024, 1, 3)
    assert f.band == "forward 2:1"
    # Registered → cleared.
    actions = {"AAA": [Split("AAA", dt.date(2024, 1, 3), 2.0)]}
    assert detect_unregistered_splits(raw, actions) == []


def test_detect_catches_smh_style_up_day_split() -> None:
    """A real 2:1 split on a +2.1% up day prints 0.5106 — OUTSIDE a naive
    0.49-0.51 band. The widened band must still catch it (the SMH lesson)."""
    dates = pd.bdate_range("2024-01-01", periods=3)
    raw = _panel({"SMH": [243.61, 124.38, 125.0]}, dates)  # ratio 124.38/243.61 = 0.5106
    flagged = detect_unregistered_splits(raw, {})
    assert len(flagged) == 1
    assert flagged[0].ratio == pytest.approx(124.38 / 243.61, rel=1e-4)
    assert flagged[0].band == "forward 2:1"


def test_detect_ignores_ordinary_large_move() -> None:
    """A genuine -17% crash day (ratio 0.83) must NOT be flagged as a split."""
    dates = pd.bdate_range("2024-01-01", periods=3)
    raw = _panel({"AAA": [100.0, 83.0, 84.0]}, dates)
    assert detect_unregistered_splits(raw, {}) == []


# --- load_adjusted_ohlcv (monkeypatched massive loader) ----------------------


def _patch_massive(monkeypatch: pytest.MonkeyPatch, panel: pd.DataFrame) -> None:
    monkeypatch.setattr(adjusted, "load_massive_panel", lambda *a, **k: panel)


def test_load_adjusted_applies_adjustment_and_respects_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dates = pd.bdate_range("2024-01-01", periods=5)
    raw = _panel({"AAA": [100.0, 101.0, 50.5, 51.0, 51.5]}, dates)
    _patch_massive(monkeypatch, raw)
    actions = {"AAA": [Split("AAA", dt.date(2024, 1, 3), 2.0)]}
    monkeypatch.setattr(adjusted, "load_corporate_actions", lambda *a, **k: actions)

    adj = load_adjusted_ohlcv(["AAA"], start=dt.date(2024, 1, 1), end=dt.date(2024, 1, 5))
    # Contract: load_adjusted_ohlcv == back_adjust_panel(raw, actions).
    pd.testing.assert_frame_equal(adj, back_adjust_panel(raw, actions))
    close = adj.xs("AAA", level="ticker")["close"].to_numpy()
    # Pre-split halved; post-split rows untouched (anchor).
    np.testing.assert_allclose(close, [50.0, 50.5, 50.5, 51.0, 51.5])


def test_load_adjusted_guard_raises_on_unregistered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dates = pd.bdate_range("2024-01-01", periods=5)
    raw = _panel({"AAA": [100.0, 101.0, 50.5, 51.0, 51.5]}, dates)
    _patch_massive(monkeypatch, raw)
    monkeypatch.setattr(adjusted, "load_corporate_actions", lambda *a, **k: {})
    with pytest.raises(UnregisteredSplitError, match="unregistered split-band"):
        load_adjusted_ohlcv(["AAA"], start=dt.date(2024, 1, 1), end=dt.date(2024, 1, 5))


def test_load_adjusted_guard_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    dates = pd.bdate_range("2024-01-01", periods=5)
    raw = _panel({"AAA": [100.0, 101.0, 50.5, 51.0, 51.5]}, dates)
    _patch_massive(monkeypatch, raw)
    monkeypatch.setattr(adjusted, "load_corporate_actions", lambda *a, **k: {})
    # guard=False → no raise, returns the raw panel unchanged (no actions).
    out = load_adjusted_ohlcv(
        ["AAA"], start=dt.date(2024, 1, 1), end=dt.date(2024, 1, 5), guard=False
    )
    pd.testing.assert_frame_equal(out, raw)


# --- corporate-actions table -------------------------------------------------


def test_real_corporate_actions_file_parses_the_etf_split_surface() -> None:
    actions = load_corporate_actions(DEFAULT_ACTIONS_PATH)
    flat = [sp for sps in actions.values() for sp in sps]
    # Six vendor-verified forward 2:1 splits + the XOP 1:4 reverse (verified vs RAW bars).
    assert len(flat) == 7
    forward = {sp.ticker for sp in flat if sp.ratio == 2.0}
    assert forward == {"SMH", "XLB", "XLE", "XLK", "XLU", "XLY"}
    smh = actions["SMH"]
    assert smh[0].ex_date == dt.date(2023, 5, 5)
    for tk in ("XLB", "XLE", "XLK", "XLU", "XLY"):
        assert actions[tk][0].ex_date == dt.date(2025, 12, 5)
    # XOP reverse split (1:4 -> ratio 0.25): Massive RAW 8.03 -> 32.01 (~4x).
    assert actions["XOP"][0].ratio == 0.25
    assert actions["XOP"][0].ex_date == dt.date(2020, 3, 30)


def test_load_corporate_actions_missing_file_returns_empty(tmp_path) -> None:
    assert load_corporate_actions(tmp_path / "nope.yaml") == {}


def test_split_rejects_nonpositive_ratio() -> None:
    with pytest.raises(ValueError, match="ratio must be > 0"):
        Split("AAA", dt.date(2024, 1, 1), 0.0)
