"""Hermetic tests for the IC-screen near-miss OOS re-adjudication (campaign #4).

FROZEN by ``optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md``.
Covers: the quarantine guard, the frozen 10-cell backlog, the delta-1 net golden
(engine + stop-fill), the verdict taxonomy, the grid-level BH-FDR across the 10
cells, the UNDERPOWERED path, and an end-to-end structural smoke test. No network,
no data files, deterministic.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.lib.afml.gates import BH_FDR_Q, benjamini_hochberg
from optionsr.sims.zero_dte_study.nearmiss_oos import (
    BACKLOG,
    N_TRIAL4,
    REQUIRED_FRAMES,
    RESULT_COLUMNS,
    _cell_nets,
    build_oos_frames,
    classify_verdict,
    run_nearmiss_oos,
)
from optionsr.sims.zero_dte_study.oos_trial import QUARANTINE_START

# --- the frozen backlog ------------------------------------------------------


def test_backlog_is_frozen_ten() -> None:
    assert len(BACKLOG) == 10
    assert N_TRIAL4 == 10
    assert all(c.direction == "long" for c in BACKLOG)
    labels = {c.label for c in BACKLOG}
    # the four handoff-named examples must be present
    for name in (
        "EmaFibStack/MIDDAY/h60",
        "MaLines/MIDDAY/h60",
        "KdeSupportResistance/OPEN/h30",
        "C2_mtf@3m/MIDDAY/h60",
    ):
        assert name in labels
    # single-indicator cells on 5m; confluence on 3m
    fams = {c.family for c in BACKLOG}
    assert fams == {"I", "C1", "C2"}
    assert all(c.frame == "5m" for c in BACKLOG if c.family == "I")
    assert all(c.frame == "3m" for c in BACKLOG if c.family in {"C1", "C2"})


# --- delta-1 net golden (LOCK-027 §4: engine vs stop-fill) -------------------


def test_cell_nets_golden() -> None:
    grp = pd.DataFrame(
        {
            "spy_entry": [100.0, 200.0, 400.0],
            "spy_exit": [101.0, 198.0, 408.0],
            "spy_exit_stopfill": [100.5, 197.0, 407.0],
        }
    )
    engine = _cell_nets(grp, "spy_exit", is_long=True, tick=0.01)
    stop = _cell_nets(grp, "spy_exit_stopfill", is_long=True, tick=0.01)
    # net = (exit-entry)/entry - 2*0.01/entry
    assert engine == pytest.approx([0.01 - 0.0002, -0.01 - 0.0001, 0.02 - 0.00005])
    assert stop == pytest.approx([0.005 - 0.0002, -0.015 - 0.0001, 0.0175 - 0.00005])
    # the conservative stop-fill is always <= the engine fill here
    assert (stop <= engine).all()


def test_cell_nets_short_sign() -> None:
    grp = pd.DataFrame({"spy_entry": [100.0], "spy_exit": [99.0], "spy_exit_stopfill": [99.0]})
    short = _cell_nets(grp, "spy_exit", is_long=False, tick=0.01)
    # short profits when price falls: sgn=-1 -> (-1)*(99-100)/100 - 0.0002 = 0.01-0.0002
    assert short == pytest.approx([0.01 - 0.0002])


# --- verdict taxonomy (pre-reg §5) -------------------------------------------


def _classify(**kw):
    base = dict(
        n_events=100,
        min_btl_events=50.0,
        crit_binom=True,
        crit_economic=True,
        crit_bh=True,
        crit_advance=True,
    )
    base.update(kw)
    return classify_verdict(**base)


def test_verdict_underpowered_below_30() -> None:
    assert _classify(n_events=29) == "UNDERPOWERED"


def test_verdict_survive() -> None:
    assert _classify() == "SURVIVE"


def test_verdict_fail_on_each_screen_leg() -> None:
    assert _classify(crit_binom=False) == "FAIL"
    assert _classify(crit_economic=False) == "FAIL"
    assert _classify(crit_bh=False) == "FAIL"


def test_verdict_stage_a_confirmed_when_underpowered_for_advancement() -> None:
    # screen confirmed but n < minBTL -> paper, not live, no cemetery
    assert _classify(n_events=100, min_btl_events=200.0) == "STAGE-A-CONFIRMED-UFA"


def test_verdict_fail_when_powered_confirmed_but_advance_fails() -> None:
    assert _classify(crit_advance=False) == "FAIL"


# --- grid-level BH-FDR across the 10 cells (pre-reg §5 criterion 4) ----------


def test_bh_fdr_across_ten_cells_drops_a_marginal_binomial() -> None:
    # 10 p-values; only the two smallest survive BH at q=0.10 (thresh_k = 0.01*k).
    ps = np.array([1e-9, 1e-3, 0.049, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
    mask = benjamini_hochberg(ps, BH_FDR_Q)
    assert mask[0] and mask[1]
    assert not mask[2]  # p=0.049 passes the per-cell 0.05 but FAILS BH across the 10
    # a cell that clears the per-cell binomial but fails BH is NOT stage-A-confirmed
    assert (
        classify_verdict(
            n_events=200,
            min_btl_events=50.0,
            crit_binom=True,  # 0.049 < 0.05
            crit_economic=True,
            crit_bh=bool(mask[2]),  # False
            crit_advance=True,
        )
        == "FAIL"
    )


# --- quarantine guard (pre-reg §4) -------------------------------------------


def _synth_spy_1m(days: int = 50, seed: int = 11, start: str = "2021-03-01") -> pd.DataFrame:
    """Synthetic SPY 1m RTH frame (``timestamp`` UTC column) over ``days`` pre-quarantine
    business days; deterministic GBM-ish close with non-zero volume."""
    rng = np.random.default_rng(seed)
    stamps = []
    for d in pd.bdate_range(start, periods=days):
        idx = pd.date_range(f"{d.date()} 09:30", periods=390, freq="1min", tz="America/New_York")
        stamps.append(idx)
    ts = pd.DatetimeIndex(np.concatenate([s.values for s in stamps])).tz_localize(
        "America/New_York"
    )
    n = len(ts)
    close = 380 + np.cumsum(rng.normal(0, 0.05, n))
    high = close + np.abs(rng.normal(0, 0.04, n))
    low = close - np.abs(rng.normal(0, 0.04, n))
    return pd.DataFrame(
        {
            "timestamp": ts.tz_convert("UTC"),
            "open": close,
            "high": high,
            "low": low,
            "close": close,
            "volume": rng.integers(1_000, 50_000, n).astype(float),
        }
    )


def test_build_oos_frames_rejects_discovery_data() -> None:
    bad = _synth_spy_1m(days=3, start="2024-06-10")  # inside the quarantine
    with pytest.raises(AssertionError, match="quarantine violated"):
        build_oos_frames(bad)


def test_run_nearmiss_oos_rejects_discovery_frames() -> None:
    # frames built from quarantined data must be refused by the engine too
    from optionsr.sims.zero_dte_study.confluence import resample_ohlcv_1m, to_indexed
    from optionsr.sims.zero_dte_study.nearmiss_oos import FRAME_MIN

    bad1m = _synth_spy_1m(days=3, start="2024-06-10")
    frames = {f: to_indexed(resample_ohlcv_1m(bad1m, FRAME_MIN[f])) for f in REQUIRED_FRAMES}
    with pytest.raises(AssertionError, match="quarantine violated"):
        run_nearmiss_oos(frames)


# --- end-to-end structural smoke (pre-reg §4/§5) -----------------------------


def test_run_nearmiss_oos_end_to_end_structure() -> None:
    frames = build_oos_frames(_synth_spy_1m(days=60))
    res = run_nearmiss_oos(frames)
    # one row per backlog cell, in backlog order
    assert list(res["cell"]) == [c.label for c in BACKLOG]
    assert list(res.columns) == list(RESULT_COLUMNS)
    # every verdict is a legal category
    legal = {"SURVIVE", "FAIL", "UNDERPOWERED", "STAGE-A-CONFIRMED-UFA"}
    assert set(res["verdict"]).issubset(legal)
    # drift-null and legacy binomials are both reported and the gate uses the drift-null one
    assert {"binom_p", "binom_p_vs_half"}.issubset(res.columns)
    # all bars strictly before the quarantine start
    for f in REQUIRED_FRAMES:
        assert max(frames[f].index.tz_convert("America/New_York").date) < QUARANTINE_START


def test_dsr_trial_count_is_backlog_size() -> None:
    # the deflation count is the frozen N_trial4 (pre-reg §6)
    assert N_TRIAL4 == len(BACKLOG) == 10
