"""Hermetic tests for the Stage-A engine (no network).

Pins the load-bearing mechanics: same-session forward-return truncation (0DTE
no-carry), ET window assignment, the pre-registered pass rule in ``evaluate_cell``,
and that ``run_stage_a`` produces the full 840-cell grid on a synthetic frame.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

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
    """LOCK-027 §1: ``evaluate_cell`` computes the per-cell screen (crit_n,
    crit_economic, drift-null binomial, demoted path-IC); ``passed`` is set at
    grid level (here it stays False — see ``finalize_stage_a_grid``)."""

    def _arrays(self, n_bars, fire_idx, fwd_vals):
        in_window = np.ones(n_bars, dtype=bool)
        fire = np.zeros(n_bars, dtype=bool)
        fire[fire_idx] = True
        fwd = np.full(n_bars, np.nan)
        fwd[fire_idx] = fwd_vals
        edge = np.zeros(n_bars)
        return in_window, fire, edge, fwd

    def _cell(self, n, fwd_vals, *, direction="long", drift_null=0.5, path_ic=0.05):
        iw, fire, edge, fwd = self._arrays(n, list(range(n)), fwd_vals)
        return evaluate_cell(
            indicator="X",
            direction=direction,
            window="OPEN",
            hold_min=5,
            hold_bars=1,
            in_window=iw,
            fire=fire,
            edge=edge,
            fwd_ret_long=fwd,
            drift_null=drift_null,
            path_ic=path_ic,
            ic_fold_mean=0.0,
            ic_fold_std=0.0,
        )

    def test_screen_met_when_powered_and_economic(self):
        rng = np.random.default_rng(0)
        cell = self._cell(40, rng.normal(0.0006, 0.0002, 40))  # mean ~6bp, tight
        assert cell.n_events == 40 and cell.crit_n and cell.crit_economic
        assert cell.mean_net_bps >= 1.0 and cell.t_stat >= 2.0

    def test_low_path_ic_does_not_block(self):
        # path-IC is demoted to a diagnostic (LOCK-027 §1): a near-zero / negative
        # IC must not flip crit_economic.
        rng = np.random.default_rng(1)
        cell = self._cell(40, rng.normal(0.0006, 0.0002, 40), path_ic=-0.014)
        assert cell.crit_economic and cell.path_ic == pytest.approx(-0.014)

    def test_too_few_events_fails_crit_n(self):
        rng = np.random.default_rng(2)
        cell = self._cell(20, rng.normal(0.0006, 0.0002, 20))
        assert cell.n_events == 20 and not cell.crit_n

    def test_trivial_effect_fails_economic(self):
        # mean ~0.05 bp (< 1 bp floor) -> not economic even if "significant".
        cell = self._cell(40, np.full(40, 5e-6) + 1e-9)
        assert cell.crit_n and not cell.crit_economic

    def test_short_flips_return_sign(self):
        # Falling price (negative long return) => short events WIN.
        rng = np.random.default_rng(3)
        cell = self._cell(40, -np.abs(rng.normal(0.0006, 0.0002, 40)), direction="short")
        assert cell.hit_rate == 1.0 and cell.mean_ret > 0 and cell.crit_economic

    def test_drift_null_raises_the_bar(self):
        # The SAME 40 wins are less significant under a 0.6 drift null than 0.5.
        rng = np.random.default_rng(4)
        vals = np.abs(rng.normal(0.0006, 0.0002, 40))
        lo = self._cell(40, vals, drift_null=0.5)
        hi = self._cell(40, vals, drift_null=0.6)
        assert hi.binom_p > lo.binom_p
        assert lo.binom_p_vs_half == pytest.approx(lo.binom_p)  # 0.5 null == vs_half


def test_run_stage_a_full_grid():
    df = _two_session_5m()
    res = run_stage_a(df)
    # 21 indicators x 2 directions x 4 windows x 5 holds = 840 cells.
    assert len(res) == 21 * 2 * len(WINDOWS) * len(HOLDS) == 840
    assert set(res["direction"]) == {"long", "short"}
    assert set(res["window"]) == set(WINDOWS)
    assert set(res["hold_min"]) == set(HOLDS)
    assert res["passed"].dtype == bool
    # LOCK-027 §1 columns are present and reported on every cell.
    for col in (
        "drift_null",
        "binom_p",
        "binom_p_vs_half",
        "mean_net_bps",
        "t_stat",
        "bh_fdr_pass",
    ):
        assert col in res.columns


def test_run_stage_a_requires_tz_aware_index():
    df = _two_session_5m()
    with pytest.raises(ValueError, match="tz-aware"):
        run_stage_a(df.tz_localize(None))
