"""Unit tests for ``scripts.strategy_005.audit_primary_rule_subset``.

The full audit consumes a live feature panel; tests here exercise only
the pure-Python core (``audit`` + bootstrap CI) on a synthetic
fixture where the ground-truth IC is known per subset.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    PRIMARY_FEATURE_NAMES,
)
from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import L1_FEATURE_COLUMNS
from scripts.strategy_005 import audit_primary_rule_subset as m


def _build_synthetic_panel(seed: int = 7) -> pd.DataFrame:
    """3 tickers × 50 days. One L1 feature correlates with label only inside the trigger mask.

    The "trigger" is encoded into the 5 primary features so the real
    ``apply_primary_rule`` fires exactly on the rows we constructed —
    no monkeypatching needed.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-02", periods=50).normalize()
    tickers = ("SPY", "QQQ", "IWM")
    idx = pd.MultiIndex.from_product([dates, tickers], names=["trade_date", "ticker"])
    n = len(idx)

    # Build a mask where the primary rule will fire (roughly the first 40%).
    fires = np.zeros(n, dtype=bool)
    fires[: int(0.4 * n)] = True
    rng.shuffle(fires)

    # Construct primary features so apply_primary_rule's bands match `fires`.
    # vrp_adj in (1.00, 1.50) ⇒ pass when fires; (0.50, 0.99) ⇒ fail otherwise.
    vrp_adj = np.where(fires, rng.uniform(1.05, 1.20, n), rng.uniform(0.60, 0.95, n))
    iv_rank = np.where(fires, rng.uniform(0.30, 0.85, n), rng.uniform(0.30, 0.85, n))
    ts_vrp = np.where(fires, rng.uniform(0.95, 1.10, n), rng.uniform(0.95, 1.10, n))
    gex_sign = np.ones(n, dtype=np.int64)
    osc_state = np.zeros(n, dtype=np.int64)

    panel = pd.DataFrame(
        {
            "vrp_adj": vrp_adj,
            "ts_vrp_ratio": ts_vrp,
            "ivRank1y": iv_rank,
            "gex_net_sign": gex_sign,
            "oscillator_state": osc_state,
        },
        index=idx,
    )
    assert list(panel.columns) == list(PRIMARY_FEATURE_NAMES)

    # 9 L1 features — all noise except `ten_x_bars__signal` which we wire
    # to a signal that ONLY correlates with the label inside `fires`.
    for col in L1_FEATURE_COLUMNS:
        panel[col] = rng.normal(0.0, 1.0, n)

    # The label is the deterministic synthetic_straddle_paths short PnL
    # at seed=42 — already determined by the index. Compute it now.
    label = m._build_continuous_label(idx, k_ahead=5, seed=42).to_numpy()

    # Inside the fires mask, make ten_x_bars__signal = label + small noise
    # (strong positive correlation, point Spearman ~ +0.7+).
    in_mask = panel.index[fires]
    panel.loc[in_mask, "ten_x_bars__signal"] = label[fires] + rng.normal(0.0, 0.05, len(in_mask))
    # Outside the mask leave it as pure noise (already set above).
    return panel


def test_audit_recovers_signal_only_in_triggered_subset() -> None:
    panel = _build_synthetic_panel()
    df = m.audit(panel)
    assert set(df["feature"]) == set(L1_FEATURE_COLUMNS)
    assert set(df["subset"]) == {"triggered", "non_triggered"}

    # The correlated feature in the triggered subset should have a
    # strongly positive Spearman IC; the non-triggered subset should be
    # near-zero and its CI should bracket 0.
    trg = df[(df["feature"] == "ten_x_bars__signal") & (df["subset"] == "triggered")].iloc[0]
    nontrg = df[(df["feature"] == "ten_x_bars__signal") & (df["subset"] == "non_triggered")].iloc[0]

    assert trg["spearman_ic"] > 0.5, f"triggered IC too low: {trg['spearman_ic']:.3f}"
    assert trg["spearman_ic_ci_low"] > 0, (
        f"triggered CI should exclude 0; got [{trg['spearman_ic_ci_low']:.3f}, "
        f"{trg['spearman_ic_ci_high']:.3f}]"
    )
    assert (
        abs(nontrg["spearman_ic"]) < 0.2
    ), f"non_triggered IC should be ~0; got {nontrg['spearman_ic']:.3f}"


def test_audit_returns_one_row_per_feature_subset_pair() -> None:
    panel = _build_synthetic_panel()
    df = m.audit(panel)
    assert len(df) == len(L1_FEATURE_COLUMNS) * 2


def test_bootstrap_ci_excludes_zero_for_strong_signal() -> None:
    rng = np.random.default_rng(0)
    n = 200
    x = pd.Series(rng.normal(0, 1, n))
    y = x + rng.normal(0, 0.1, n)
    point, low, high = m._bootstrap_spearman_ci(x, y, iters=200)
    assert point > 0.9
    assert low > 0, f"CI should exclude 0 for r>0.9; got [{low}, {high}]"


def test_bootstrap_ci_includes_zero_for_pure_noise() -> None:
    rng = np.random.default_rng(1)
    n = 200
    x = pd.Series(rng.normal(0, 1, n))
    y = pd.Series(rng.normal(0, 1, n))
    point, low, high = m._bootstrap_spearman_ci(x, y, iters=200)
    assert low < 0 < high, f"CI should bracket 0 for noise; got [{low}, {high}]"
