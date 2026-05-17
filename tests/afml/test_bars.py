"""Tests for :mod:`optionsr.lib.afml.bars`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.bars import dollar_bars, premium_imbalance_bars


def _ticks(prices: list[float], volumes: list[float]) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=len(prices), freq="s")
    return pd.DataFrame({"price": prices, "volume": volumes}, index=idx)


def _trades(prices: list[float], volumes: list[float], sides: list[int]) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=len(prices), freq="s")
    return pd.DataFrame({"price": prices, "volume": volumes, "side": sides}, index=idx)


# ---------------------------------------------------------------------------
# dollar_bars
# ---------------------------------------------------------------------------
class TestDollarBars:
    def test_happy_path_closes_when_threshold_exceeded(self) -> None:
        # Each tick is $100 of dollars; threshold 250 => bars close at indices
        # 2 (cum 300) and 5 (cum 300). Last partial bar (1 tick, $100) is
        # dropped.
        df = _ticks([10.0] * 7, [10.0] * 7)
        bars = dollar_bars(df, threshold=250.0)
        assert list(bars.columns) == [
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "dollar_value",
        ]
        assert len(bars) == 2
        # First bar covers ticks [0,1,2] => dollars = 300
        assert bars["dollar_value"].iloc[0] == pytest.approx(300.0)
        assert bars["volume"].iloc[0] == pytest.approx(30.0)
        assert bars["open"].iloc[0] == 10.0
        assert bars["close"].iloc[0] == 10.0
        # Bar timestamp is the closing tick's index
        assert bars["timestamp"].iloc[0] == df.index[2]
        assert bars["timestamp"].iloc[1] == df.index[5]

    def test_determinism_same_input_same_output(self) -> None:
        rng = np.random.default_rng(42)
        prices = (100 + rng.standard_normal(500).cumsum() * 0.01).tolist()
        volumes = rng.integers(1, 100, size=500).astype(float).tolist()
        df = _ticks(prices, volumes)
        a = dollar_bars(df, threshold=5_000.0)
        b = dollar_bars(df.copy(), threshold=5_000.0)
        pd.testing.assert_frame_equal(a, b)

    def test_empty_input_returns_empty_frame_with_schema(self) -> None:
        df = _ticks([], [])
        out = dollar_bars(df, threshold=100.0)
        assert len(out) == 0
        assert set(out.columns) >= {
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "dollar_value",
        }

    def test_invalid_threshold_raises(self) -> None:
        df = _ticks([10.0], [1.0])
        with pytest.raises(ValueError, match="threshold must be > 0"):
            dollar_bars(df, threshold=0.0)

    def test_missing_columns_raises(self) -> None:
        df = pd.DataFrame({"price": [1.0]})  # no volume
        with pytest.raises(ValueError, match="missing required columns"):
            dollar_bars(df, threshold=1.0)


# ---------------------------------------------------------------------------
# premium_imbalance_bars
# ---------------------------------------------------------------------------
class TestPremiumImbalanceBars:
    def test_happy_path_signed_premium_drives_close(self) -> None:
        # Six trades all buy-side with $100 premium each -> running |theta|
        # climbs +100, +200, +300, ... Seed E with init=150 to make the close
        # times deterministic and independent of EMA.
        df = _trades(
            prices=[10.0] * 6,
            volumes=[10.0] * 6,
            sides=[1] * 6,
        )
        bars = premium_imbalance_bars(df, init_expected_imbalance=150.0)
        assert "signed_premium" in bars.columns
        # First close after tick 1 (|theta|=200 >= 150). EMA then bumps
        # threshold; default alpha=0.05 -> new_E ~= 152.5 -> next close also
        # after 2 more ticks. We just assert >= 2 bars closed, monotonically
        # advancing timestamps.
        assert len(bars) >= 2
        assert bars["timestamp"].is_monotonic_increasing
        # Every closed bar must satisfy |signed_premium| > 0
        assert (bars["abs_imbalance"] > 0).all()

    def test_sign_normalisation(self) -> None:
        # ``side`` values that are non-zero non-unit are normalised by sign.
        df = _trades([1.0] * 4, [100.0] * 4, sides=[2, -3, 5, -10])
        bars = premium_imbalance_bars(df, init_expected_imbalance=50.0)
        # alternating signed premium +100, -100, +100, -100; running theta
        # oscillates between +100 and 0 -> first bar closes at tick 0 since
        # |theta|=100 >= 50.
        assert len(bars) >= 1

    def test_determinism(self) -> None:
        rng = np.random.default_rng(7)
        n = 300
        df = _trades(
            prices=(100 + rng.standard_normal(n).cumsum() * 0.01).tolist(),
            volumes=rng.integers(1, 50, size=n).astype(float).tolist(),
            sides=rng.choice([-1, 1], size=n).tolist(),
        )
        a = premium_imbalance_bars(df, init_expected_imbalance=500.0)
        b = premium_imbalance_bars(df.copy(), init_expected_imbalance=500.0)
        pd.testing.assert_frame_equal(a, b)

    def test_invalid_alpha_raises(self) -> None:
        df = _trades([1.0], [1.0], [1])
        with pytest.raises(ValueError, match="ema_alpha"):
            premium_imbalance_bars(df, ema_alpha=0.0)
        with pytest.raises(ValueError, match="ema_alpha"):
            premium_imbalance_bars(df, ema_alpha=1.5)

    def test_invalid_init_expected_raises(self) -> None:
        df = _trades([1.0], [1.0], [1])
        with pytest.raises(ValueError, match="init_expected_imbalance"):
            premium_imbalance_bars(df, init_expected_imbalance=0.0)

    def test_empty_input(self) -> None:
        df = pd.DataFrame(
            {"price": [], "volume": [], "side": []},
            index=pd.DatetimeIndex([]),
        )
        out = premium_imbalance_bars(df)
        assert len(out) == 0
