"""Unit tests for the Sleeve-A campaign gate wiring (synthetic, no data/network)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.A.campaign import (
    annualized_sharpe,
    compute_oos_predictions,
    run_baseline,
    run_meta_hypothesis,
    score_hypothesis,
    taken_subset_skew,
)


def _events(n: int) -> pd.DataFrame:
    entry = pd.bdate_range("2021-01-04", periods=n)
    return pd.DataFrame(
        {
            "ticker": ["TST"] * n,
            "trade_date": entry,
            "exit_date": entry + pd.Timedelta(days=5),
        }
    )


def test_annualized_sharpe_sign_and_zero() -> None:
    assert annualized_sharpe(np.array([0.1, 0.1, 0.1]), n_per_year=252) == 0.0  # zero std
    pos = annualized_sharpe(np.array([0.02, 0.01, 0.03, 0.015] * 20), n_per_year=252)
    assert pos > 0
    neg = annualized_sharpe(np.array([-0.02, -0.01, -0.03, -0.015] * 20), n_per_year=252)
    assert neg < 0


def test_baseline_losing_strategy_fails_gate() -> None:
    n = 120
    rng = np.random.default_rng(7)
    ret = pd.Series(rng.normal(-0.3, 0.2, size=n))  # losing series, with variance
    win = pd.Series((ret > 0).astype(int))
    res = run_baseline(ret, win, _events(n))
    assert res.name == "H0_baseline"
    assert res.n_events == n
    assert res.post_cost_sharpe < 0
    assert res.lock025_pass is False


def test_meta_hypothesis_returns_result_and_gate_fields() -> None:
    rng = np.random.default_rng(1)
    n = 200
    feats = pd.DataFrame(rng.normal(size=(n, 5)), columns=[f"f{i}" for i in range(5)])
    win = pd.Series((rng.normal(size=n) > 0).astype(int))
    ret = pd.Series(rng.normal(-0.1, 0.4, size=n))  # net-negative economics
    res = run_meta_hypothesis(
        "H1_test", feats, win, ret, _events(n), trial_count=2, compute_importance=False
    )
    assert res.name == "H1_test"
    assert res.trial_count == 2
    assert 0.0 <= (res.auc or 0.0) <= 1.0
    assert isinstance(res.gate_failures, list)
    assert isinstance(res.lock025_pass, bool)
    assert res.n_taken <= res.n_events


def test_taken_subset_skew_sign() -> None:
    # small wins (+0.01) with a few big losers (-0.5) → negative skew.
    ret = np.array([0.01] * 50 + [-0.5, -0.6, -0.7])
    take = np.ones(len(ret), dtype=bool)
    assert taken_subset_skew(ret, take) < 0
    # symmetric → ~0
    sym = np.array([-0.1, 0.1] * 30)
    assert abs(taken_subset_skew(sym, np.ones(len(sym), dtype=bool))) < 0.2


def test_score_hypothesis_rescore_same_model_two_reads() -> None:
    """The diagnostic pattern: one model (p_oos), two economic reads, same taken set."""
    rng = np.random.default_rng(5)
    n = 200
    feats = pd.DataFrame(rng.normal(size=(n, 5)), columns=[f"f{i}" for i in range(5)])
    win = pd.Series((feats["f0"] + 0.5 * rng.normal(size=n) > 0).astype(int))
    ret_a = pd.Series(rng.normal(0.0, 0.3, size=n))
    ret_b = pd.Series(ret_a.to_numpy() - 0.05)  # a different (worse) read
    p_oos = compute_oos_predictions(feats, win, ret_a)
    assert p_oos.shape == (n,)
    res_a = score_hypothesis("A", p_oos, win, ret_a, _events(n), trial_count=2)
    res_b = score_hypothesis("B", p_oos, win, ret_b, _events(n), trial_count=2)
    # same model+threshold → identical taken set across the two reads
    assert res_a.n_taken == res_b.n_taken
    # read B is uniformly 5bp worse → lower mean taken return
    assert res_b.mean_ret_taken < res_a.mean_ret_taken


def test_run_meta_hypothesis_matches_building_blocks() -> None:
    rng = np.random.default_rng(11)
    n = 180
    feats = pd.DataFrame(rng.normal(size=(n, 4)), columns=[f"f{i}" for i in range(4)])
    win = pd.Series((rng.normal(size=n) > 0).astype(int))
    ret = pd.Series(rng.normal(-0.05, 0.3, size=n))
    ev = _events(n)
    direct = run_meta_hypothesis("X", feats, win, ret, ev, trial_count=2, compute_importance=False)
    p_oos = compute_oos_predictions(feats, win, ret)
    composed = score_hypothesis("X", p_oos, win, ret, ev, trial_count=2)
    assert direct.n_taken == composed.n_taken
    assert direct.post_cost_sharpe == composed.post_cost_sharpe
    assert direct.dsr == composed.dsr
