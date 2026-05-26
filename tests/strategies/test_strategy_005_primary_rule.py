"""Strategy 005 primary-model rule boundary tests."""

from __future__ import annotations

import pandas as pd
import pytest


def _row(
    *,
    vrp_adj: float = 1.20,
    ts_vrp_ratio: float = 1.00,
    iv_rank: float = 0.50,
    gex_net_sign: int = 1,
    oscillator_state: int = 0,
) -> dict:
    return {
        "vrp_adj": vrp_adj,
        "ts_vrp_ratio": ts_vrp_ratio,
        "ivRank1y": iv_rank,
        "gex_net_sign": gex_net_sign,
        "oscillator_state": oscillator_state,
    }


def _panel(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


@pytest.mark.parametrize(
    ("vrp_adj", "expected"),
    # Boundary updated twice: amendment 003 (1.10 → 1.05), then
    # amendment 004 multi-knob (1.05 → 1.00).
    [(0.99, False), (1.00, True), (1.01, True)],
)
def test_vrp_adj_boundary(vrp_adj, expected):
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    out = apply_primary_rule(_panel([_row(vrp_adj=vrp_adj)]))
    assert bool(out.iloc[0]) is expected


@pytest.mark.parametrize(
    ("iv_rank", "expected"),
    # Boundary updated under LOCK-023 amendment 004 ([0.30, 0.80] → [0.20, 0.90]).
    [(0.19, False), (0.20, True), (0.90, True), (0.91, False)],
)
def test_iv_rank_band_boundary(iv_rank, expected):
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    out = apply_primary_rule(_panel([_row(iv_rank=iv_rank)]))
    assert bool(out.iloc[0]) is expected


@pytest.mark.parametrize(
    ("ts_vrp_ratio", "expected"),
    # Boundary updated under LOCK-023 amendment 004 ([0.95, 1.10] → [0.90, 1.15]).
    [(0.89, False), (0.90, True), (1.15, True), (1.16, False)],
)
def test_ts_vrp_ratio_band_boundary(ts_vrp_ratio, expected):
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    out = apply_primary_rule(_panel([_row(ts_vrp_ratio=ts_vrp_ratio)]))
    assert bool(out.iloc[0]) is expected


@pytest.mark.parametrize(
    ("gex_net_sign", "expected"),
    [(-1, False), (0, False), (1, True)],
)
def test_gex_net_sign_boundary(gex_net_sign, expected):
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    out = apply_primary_rule(_panel([_row(gex_net_sign=gex_net_sign)]))
    assert bool(out.iloc[0]) is expected


@pytest.mark.parametrize(
    ("oscillator_state", "expected"),
    [(0, True), (1, False), (-1, False)],
)
def test_oscillator_state_neutral_boundary(oscillator_state, expected):
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    out = apply_primary_rule(
        _panel([_row(oscillator_state=oscillator_state)]),
        neutral_value=0,
    )
    assert bool(out.iloc[0]) is expected


def test_and_composition_all_pass_vs_any_fail():
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    rows = [
        _row(),  # all pass defaults
        _row(vrp_adj=0.95),  # fails vrp_adj only (threshold = 1.00 under LOCK-023 amendment 004)
        _row(iv_rank=0.10),  # fails iv_rank only
        _row(ts_vrp_ratio=1.30),  # fails ts band
        _row(gex_net_sign=-1),  # fails gex
        _row(oscillator_state=1),  # fails oscillator
    ]
    out = apply_primary_rule(_panel(rows))
    assert bool(out.iloc[0]) is True
    for i in range(1, len(rows)):
        assert bool(out.iloc[i]) is False, f"row {i} expected False"


def test_returned_index_matches_input():
    from optionsr.strategies.strategy_005_vrp_ic_index import apply_primary_rule

    df = _panel([_row(), _row(vrp_adj=1.0)])
    df.index = pd.Index(["a", "b"], name="custom")
    out = apply_primary_rule(df)
    assert list(out.index) == ["a", "b"]
    assert out.index.name == "custom"
    assert out.dtype == bool
