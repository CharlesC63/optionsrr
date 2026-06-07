"""Hermetic tests for the OOS delta-1 MomentumContinuation trial (no network).

Pins the pre-registered mechanics
(``ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md``): the quarantine guard
(no bar >= 2024-06-03 may enter the OOS frames), the golden delta-1 net convention
(signed SPY return - 2x$0.01/entry), the §5 per-cell gate (n>=30 AND binom p<0.05 AND
delta-1 mean>0 & Sharpe>1 & DSR(trial_count=2)>0.95), the UNDERPOWERED path, and an
end-to-end smoke on a synthetic pre-2024 frame.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.sims.zero_dte_study.oos_trial import (
    QUARANTINE_START,
    assert_oos_only,
    cell_delta1_nets,
    evaluate_cell,
    run_oos_trial,
)

# --- quarantine guard (pre-reg §1) -------------------------------------------


class TestQuarantineGuard:
    def _frame(self, last_day: str, n: int = 30) -> pd.DataFrame:
        idx = pd.date_range(f"{last_day} 14:30", periods=n, freq="15min", tz="UTC")
        c = np.arange(n, dtype=float) + 100
        return pd.DataFrame(
            {"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": np.ones(n)}, index=idx
        )

    def test_raises_on_discovery_window_bar(self):
        # 2024-06-03 is the quarantined discovery start — must raise.
        df = self._frame("2024-06-03")
        with pytest.raises(AssertionError, match="quarantine violated"):
            assert_oos_only(df, "spy15")

    def test_passes_on_pre_discovery_frame(self):
        df = self._frame("2024-05-31")  # last RTH day before discovery
        assert_oos_only(df, "spy15")  # no raise

    def test_run_oos_trial_refuses_discovery_data(self):
        df = self._frame("2024-06-10", n=60)
        with pytest.raises(AssertionError, match="quarantine violated"):
            run_oos_trial(df)


# --- golden delta-1 nets (pre-reg §3) ----------------------------------------


def test_cell_delta1_nets_golden():
    events = pd.DataFrame(
        {
            "direction": ["long", "long", "long"],
            "window": ["OPEN", "OPEN", "OPEN"],
            "hold_min": [15, 15, 15],
            "spy_entry": [100.0, 200.0, 400.0],
            "spy_exit": [101.0, 198.0, 408.0],
        }
    )
    nets = cell_delta1_nets(events, 15, tick=0.01)
    # net = (exit-entry)/entry - 2*0.01/entry
    assert nets == pytest.approx([0.01 - 0.0002, -0.01 - 0.0001, 0.02 - 0.00005])

    # only the requested hold_min / OPEN / long are included
    other = pd.concat(
        [events, events.assign(hold_min=60, window="MIDDAY", direction="short")], ignore_index=True
    )
    assert cell_delta1_nets(other, 15).size == 3


# --- §5 gate logic (deterministic, hand-built Stage-A + events) --------------


def _sa_row(hold_min: int, *, n: int, binom_p: float, hit: float = 0.62) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "window": "OPEN",
                "direction": "long",
                "hold_min": hold_min,
                "n_events": n,
                "hit_rate": hit,
                "binom_p": binom_p,
                "path_ic": 0.02,
            }
        ]
    )


def _events(
    hold_min: int, exits: list[float], entry: float = 100.0, *, span_years: float = 4.0
) -> pd.DataFrame:
    """Synthetic OPEN/long events. ``entry_et`` is spread over ``span_years`` so the
    √(events/yr) annualization and minBTL power gate (LOCK-027) have a real span."""
    n = len(exits)
    times = pd.date_range("2020-01-02 09:35", periods=n, freq=f"{span_years * 365.25 / n}D")
    return pd.DataFrame(
        {
            "direction": "long",
            "window": "OPEN",
            "hold_min": hold_min,
            "spy_entry": [entry] * n,
            "spy_exit": exits,
            "entry_et": times,
        }
    )


class TestGate:
    def test_survive_when_all_criteria_met(self):
        sa = _sa_row(15, n=60, binom_p=0.001)
        exits = [100.42, 100.52] * 30  # nets ~ +0.004 / +0.005, strong positive Sharpe
        r = evaluate_cell("A", 15, sa, _events(15, exits))
        assert r.crit_n and r.crit_binom and r.crit_delta1
        assert r.delta1_net_sharpe > 1.0 and r.delta1_dsr > 0.95 and r.delta1_mean_net > 0
        assert r.verdict == "SURVIVE"

    def test_fail_when_direction_not_significant(self):
        sa = _sa_row(15, n=60, binom_p=0.20)  # binomial not significant
        r = evaluate_cell("A", 15, sa, _events(15, [100.42, 100.52] * 30))
        assert not r.crit_binom and r.verdict == "FAIL"

    def test_fail_when_delta1_weak(self):
        sa = _sa_row(15, n=60, binom_p=0.001)
        exits = [99.6, 99.7] * 30  # negative nets -> mean<0, Sharpe<0
        r = evaluate_cell("A", 15, sa, _events(15, exits))
        assert not r.crit_delta1 and r.verdict == "FAIL"

    def test_underpowered_when_few_events(self):
        sa = _sa_row(15, n=20, binom_p=0.001)
        # 10 events over a 4-year span is below minBTL ⇒ UNDERPOWERED (LOCK-027 §2).
        r = evaluate_cell("A", 15, sa, _events(15, [100.42, 100.52] * 10))
        assert not r.crit_n and r.verdict == "UNDERPOWERED"

    def test_gate_evaluates_stopfill_and_reports_engine(self):
        # With a stopfill column the gate evaluates net_stopfill; the engine column
        # is reported separately (LOCK-027 §4). Here stopfill exits worse than the
        # engine close, so the stopfill mean is below the engine mean.
        sa = _sa_row(15, n=60, binom_p=0.001)
        ev = _events(15, [100.42, 100.52] * 30)
        ev["spy_exit_stopfill"] = ev["spy_exit"] - 0.30  # true stop fills worse
        r = evaluate_cell("A", 15, sa, ev)
        assert r.delta1_mean_net < r.delta1_mean_net_engine


# --- end-to-end smoke on a synthetic pre-2024 frame --------------------------


def _synth_15m(days: int = 24, seed: int = 7) -> pd.DataFrame:
    blocks = []
    for d in pd.bdate_range("2021-03-01", periods=days):  # pre-quarantine
        start = pd.Timestamp(f"{d.date()} 14:30", tz="UTC")  # 09:30 ET (EST)
        blocks.append(pd.date_range(start, periods=26, freq="15min", tz="UTC"))
    idx = pd.DatetimeIndex(np.concatenate([b.values for b in blocks])).tz_localize("UTC")
    n = len(idx)
    rng = np.random.default_rng(seed)
    close = 380 + np.cumsum(rng.normal(0, 0.4, n))
    return pd.DataFrame(
        {
            "open": close,
            "high": close + np.abs(rng.normal(0, 0.3, n)),
            "low": close - np.abs(rng.normal(0, 0.3, n)),
            "close": close,
            "volume": rng.integers(1_000, 90_000, n).astype(float),
        },
        index=idx,
    )


def test_run_oos_trial_end_to_end_structure():
    res = run_oos_trial(_synth_15m())
    assert list(res["cell"]) == ["A", "B"]
    assert list(res["hold_bars"]) == [1, 4]  # 15m: hold 15->1 bar, 60->4 bars
    assert set(res["verdict"]).issubset({"SURVIVE", "FAIL", "UNDERPOWERED"})
    # max ET date stays strictly before the quarantine start
    assert max(_synth_15m().index.tz_convert("America/New_York").date) < QUARANTINE_START
