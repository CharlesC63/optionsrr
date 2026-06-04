"""Hermetic tests for the Stage-A engine (no network).

Pins the load-bearing mechanics: same-session forward-return truncation (0DTE
no-carry), ET window assignment, the pre-registered pass rule in ``evaluate_cell``,
and that ``run_stage_a`` produces the full 840-cell grid on a synthetic frame.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sims.zero_dte_study.stage_a import (
    HOLDS,
    WINDOWS,
    evaluate_cell,
    forward_returns,
    run_stage_a,
)


def _two_session_5m(n_per_day: int = 78) -> pd.DataFrame:
    """Two RTH sessions of 5-min bars with a tz-aware UTC index."""
    blocks = []
    for day in ("2026-01-05", "2026-01-06"):
        blocks.append(pd.date_range(f"{day} 14:30", periods=n_per_day, freq="5min", tz="UTC"))
    idx = pd.DatetimeIndex(np.concatenate([b.values for b in blocks])).tz_localize("UTC")
    n = len(idx)
    rng = np.random.default_rng(0)
    close = 5000 + np.cumsum(rng.normal(0, 1.0, n))
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1,
            "low": close - 1,
            "close": close,
            "volume": np.zeros(n),  # index has no volume (mirrors I:SPX)
        },
        index=idx,
    )


class TestForwardReturns:
    def test_truncates_at_session_end_no_carry(self):
        df = _two_session_5m(n_per_day=10)
        et = df.index.tz_convert("America/New_York")
        date_key = (et.year * 10000 + et.month * 100 + et.day).to_numpy()
        close = df["close"]
        fwd = forward_returns(close, date_key, hold_bars=6)
        c = close.to_numpy()
        # Last bar of session 1 is position 9; a long hold from position 5 must
        # exit at position 9 (session end), NOT position 11 (next session).
        assert fwd[5] == (c[9] - c[5]) / c[5]
        # Last bar of each session: exit == itself => zero return.
        assert fwd[9] == 0.0
        assert fwd[19] == 0.0
        # A bar early in session 2 stays within session 2.
        assert fwd[12] == (c[min(12 + 6, 19)] - c[12]) / c[12]


class TestEvaluateCell:
    def _arrays(self, n_bars, fire_idx, ret_val, edge_corr=True):
        in_window = np.ones(n_bars, dtype=bool)
        fire = np.zeros(n_bars, dtype=bool)
        fire[fire_idx] = True
        fwd = np.full(n_bars, np.nan)
        fwd[fire_idx] = ret_val
        edge = np.zeros(n_bars)
        return in_window, fire, edge, fwd

    def test_passes_when_all_gates_met(self):
        # 40 long events all winning, with a path-IC supplied >= 0.04.
        iw, fire, edge, fwd = self._arrays(40, list(range(40)), 0.01)
        cell = evaluate_cell(
            indicator="X",
            direction="long",
            window="OPEN",
            hold_min=5,
            in_window=iw,
            fire=fire,
            edge=edge,
            fwd_ret_long=fwd,
            path_ic=0.05,
            ic_fold_mean=0.05,
            ic_fold_std=0.01,
        )
        assert cell.n_events == 40 and cell.hit_rate == 1.0 and cell.passed

    def test_fails_on_low_ic(self):
        iw, fire, edge, fwd = self._arrays(40, list(range(40)), 0.01)
        cell = evaluate_cell(
            indicator="X",
            direction="long",
            window="OPEN",
            hold_min=5,
            in_window=iw,
            fire=fire,
            edge=edge,
            fwd_ret_long=fwd,
            path_ic=0.02,
            ic_fold_mean=0.02,
            ic_fold_std=0.01,
        )
        assert not cell.passed  # IC < 0.04

    def test_fails_on_too_few_events(self):
        iw, fire, edge, fwd = self._arrays(20, list(range(20)), 0.01)
        cell = evaluate_cell(
            indicator="X",
            direction="long",
            window="OPEN",
            hold_min=5,
            in_window=iw,
            fire=fire,
            edge=edge,
            fwd_ret_long=fwd,
            path_ic=0.10,
            ic_fold_mean=0.1,
            ic_fold_std=0.0,
        )
        assert cell.n_events == 20 and not cell.passed  # < 30 events

    def test_short_flips_return_sign(self):
        # Falling price (negative long return) => short events WIN.
        iw, fire, edge, fwd = self._arrays(40, list(range(40)), -0.01)
        cell = evaluate_cell(
            indicator="X",
            direction="short",
            window="OPEN",
            hold_min=5,
            in_window=iw,
            fire=fire,
            edge=edge,
            fwd_ret_long=fwd,
            path_ic=0.05,
            ic_fold_mean=0.05,
            ic_fold_std=0.0,
        )
        assert cell.hit_rate == 1.0 and cell.mean_ret == 0.01 and cell.passed


def test_run_stage_a_full_grid():
    df = _two_session_5m()
    res = run_stage_a(df)
    # 21 indicators x 2 directions x 4 windows x 5 holds = 840 cells.
    assert len(res) == 21 * 2 * len(WINDOWS) * len(HOLDS) == 840
    assert set(res["direction"]) == {"long", "short"}
    assert set(res["window"]) == set(WINDOWS)
    assert set(res["hold_min"]) == set(HOLDS)
    assert res["passed"].dtype == bool


def test_run_stage_a_requires_tz_aware_index():
    df = _two_session_5m()
    import pytest

    with pytest.raises(ValueError, match="tz-aware"):
        run_stage_a(df.tz_localize(None))
