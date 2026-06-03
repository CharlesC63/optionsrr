"""Unit tests for the Sleeve-A campaign gate wiring (synthetic, no data/network)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.A.campaign import (
    annualized_sharpe,
    run_baseline,
    run_meta_hypothesis,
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
