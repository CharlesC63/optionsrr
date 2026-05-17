"""Tests for :mod:`optionsr.lib.afml.weights`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.weights import time_decay, uniqueness_x_return


def _labels(rets: list[float], t_exits: list[int]) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=len(rets), freq="D")
    return pd.DataFrame(
        {
            "label": [int(np.sign(r)) for r in rets],
            "ret": rets,
            "barrier": ["pt"] * len(rets),
            "t_exit": t_exits,
        },
        index=idx,
    )


class TestUniquenessXReturn:
    def test_non_overlapping_events_yield_unit_uniqueness(self) -> None:
        # Each event spans 1 bar only (t_exit=0). No co-occurrence -> u=1.
        lbl = _labels([0.01, -0.02, 0.03], [0, 0, 0])
        w = uniqueness_x_return(lbl)
        np.testing.assert_allclose(w.to_numpy(), [0.01, 0.02, 0.03])

    def test_overlapping_events_dilute_uniqueness(self) -> None:
        # Two events, each spanning 2 bars and starting one apart:
        # bar 0 -> covered by event 0 only -> c=1
        # bar 1 -> covered by both events    -> c=2
        # bar 2 -> covered by event 1 only   -> c=1
        # u_0 = mean(1/1, 1/2) = 0.75
        # u_1 = mean(1/2, 1/1) = 0.75
        lbl = _labels([0.10, 0.20], [1, 1])
        w = uniqueness_x_return(lbl)
        np.testing.assert_allclose(w.to_numpy(), [0.75 * 0.10, 0.75 * 0.20])

    def test_abs_value_of_return_used(self) -> None:
        lbl = _labels([-0.05, 0.05], [0, 0])
        w = uniqueness_x_return(lbl)
        np.testing.assert_allclose(w.to_numpy(), [0.05, 0.05])

    def test_missing_columns_raise(self) -> None:
        bad = pd.DataFrame({"ret": [0.01]})
        with pytest.raises(ValueError, match="t_exit"):
            uniqueness_x_return(bad)

    def test_empty_input(self) -> None:
        lbl = _labels([], [])
        w = uniqueness_x_return(lbl)
        assert len(w) == 0


class TestTimeDecay:
    def test_c_one_is_identity(self) -> None:
        w = pd.Series(
            [1.0, 2.0, 3.0, 4.0],
            index=pd.date_range("2026-01-01", periods=4, freq="D"),
        )
        out = time_decay(w, c=1.0)
        np.testing.assert_allclose(out.to_numpy(), w.to_numpy())

    def test_c_half_oldest_scaled_to_half(self) -> None:
        w = pd.Series(
            [1.0, 1.0, 1.0, 1.0, 1.0],
            index=pd.date_range("2026-01-01", periods=5, freq="D"),
        )
        out = time_decay(w, c=0.5)
        # Linear from 0.5 -> 1.0 across 5 points -> [0.5, 0.625, 0.75, 0.875, 1.0]
        np.testing.assert_allclose(out.to_numpy(), [0.5, 0.625, 0.75, 0.875, 1.0])

    def test_negative_c_zeroes_leading_fraction(self) -> None:
        w = pd.Series(
            [1.0] * 10,
            index=pd.date_range("2026-01-01", periods=10, freq="D"),
        )
        out = time_decay(w, c=-0.5)
        # First half zeroed; second half rises from 0 to 1.
        assert (out.iloc[:5] == 0.0).all()
        # Last entry is 1.0 (newest), and entries are non-decreasing in the
        # active tail.
        assert out.iloc[-1] == pytest.approx(1.0)
        assert (np.diff(out.iloc[5:].to_numpy()) > 0).all()

    def test_c_gt_one_raises(self) -> None:
        w = pd.Series([1.0, 2.0], index=pd.date_range("2026-01-01", periods=2))
        with pytest.raises(ValueError, match="c must be"):
            time_decay(w, c=1.5)

    def test_empty_and_singleton(self) -> None:
        empty = pd.Series([], dtype=float)
        assert len(time_decay(empty)) == 0
        single = pd.Series([3.14], index=pd.DatetimeIndex(["2026-01-01"]))
        out = time_decay(single, c=0.0)
        assert out.iloc[0] == pytest.approx(3.14)
