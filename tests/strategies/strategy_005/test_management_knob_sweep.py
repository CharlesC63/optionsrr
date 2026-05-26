"""Unit tests for ``base_edge_sweep.sweep_management_knob``.

Synthetic chain + scripted underlying path exercises:
- 3-point mini-grid dimensionality + canonical column set
- close_at_25pct hold_to_expiry replays match the PR #93 engine on identical
  (wing, dte) point (sanity)
- pct_mtm_target_hit is monotone non-increasing as the threshold tightens
- malformed style strings raise
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.strategies.strategy_005_vrp_ic_index.base_edge_sweep import (
    MANAGEMENT_KNOB_EVENT_COLUMNS,
    MANAGEMENT_KNOB_SUMMARY_COLUMNS,
    _parse_close_threshold_fraction,
    sweep_base_edge,
    sweep_management_knob,
)


def _build_synthetic_chain(spot: float = 100.0) -> pd.DataFrame:
    """30-DTE chain — identical to test_base_edge_sweep fixture."""
    from scipy.stats import norm

    strikes = np.arange(80.0, 121.0, 1.0)
    sigma_eff = 7.5
    deltas = 1.0 - norm.cdf((strikes - spot) / sigma_eff)
    sigma_price = 5.0
    time_value = 3.0 * np.exp(-(((strikes - spot) / sigma_price) ** 2))
    put_intrinsic = np.maximum(0.0, strikes - spot)
    call_intrinsic = np.maximum(0.0, spot - strikes)
    put_mid = put_intrinsic + time_value
    call_mid = call_intrinsic + time_value
    spread = 0.05
    return pd.DataFrame(
        {
            "strike": strikes,
            "delta": deltas,
            "callBidPrice": np.maximum(0.05, call_mid - spread),
            "callAskPrice": call_mid + spread,
            "putBidPrice": np.maximum(0.05, put_mid - spread),
            "putAskPrice": put_mid + spread,
            "expirDate": pd.Timestamp("2024-02-15"),
            "dte": 30,
        }
    )


def _trigger_df() -> pd.DataFrame:
    return pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2024, 1, 16)]})


def test_mini_grid_dimensionality() -> None:
    """3-point mini grid + 1 baseline = 4 summary rows; new canonical columns present."""
    chain = _build_synthetic_chain()
    summary, events = sweep_management_knob(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(15, 25, 50),
        include_hold_to_expiry_baseline=True,
    )
    assert list(summary.columns) == list(MANAGEMENT_KNOB_SUMMARY_COLUMNS)
    assert list(events.columns) == list(MANAGEMENT_KNOB_EVENT_COLUMNS)

    materialized = summary[summary["n_events"] > 0]
    assert len(materialized) == 4
    thresholds = set(materialized["exit_threshold_pct"].dropna().astype(int))
    assert thresholds == {15, 25, 50}
    # hold_to_expiry baseline row has NaN threshold
    hold_rows = summary[summary["management_style"] == "hold_to_expiry"]
    assert len(hold_rows) == 1
    assert pd.isna(hold_rows.iloc[0]["exit_threshold_pct"])


def test_close_at_25pct_replays_base_edge_sweep() -> None:
    """sweep_management_knob's close_at_25pct row must equal sweep_base_edge's
    same-cell row (wing=0.08, dte=30) within numerical noise."""
    chain = _build_synthetic_chain()
    mk_summary, _ = sweep_management_knob(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(25,),
        include_hold_to_expiry_baseline=False,
    )
    be_summary, _ = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_deltas=(0.08,),
        target_dtes=(30,),
        management_styles=("close_at_25pct",),
    )
    mk_row = mk_summary.iloc[0]
    be_row = be_summary.iloc[0]
    for col in ("win_rate", "mean_pnl", "total_pnl", "max_drawdown", "base_sharpe"):
        assert (
            abs(float(mk_row[col]) - float(be_row[col])) < 1e-9
        ), f"{col} mismatch: management_knob={mk_row[col]} base_edge={be_row[col]}"


def test_hold_to_expiry_baseline_replays_base_edge_sweep() -> None:
    chain = _build_synthetic_chain()
    mk_summary, _ = sweep_management_knob(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(),
        include_hold_to_expiry_baseline=True,
    )
    be_summary, _ = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_deltas=(0.08,),
        target_dtes=(30,),
        management_styles=("hold_to_expiry",),
    )
    mk_row = mk_summary.iloc[0]
    be_row = be_summary.iloc[0]
    for col in ("win_rate", "mean_pnl", "total_pnl", "max_drawdown", "base_sharpe"):
        assert abs(float(mk_row[col]) - float(be_row[col])) < 1e-9


def test_pct_mtm_target_hit_decreases_with_threshold() -> None:
    """Looser thresholds (15%) hit MTM target more often than tighter (75%)."""
    chain = _build_synthetic_chain()
    summary, _ = sweep_management_knob(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(15, 75),
        include_hold_to_expiry_baseline=False,
    )
    loose = summary[summary["exit_threshold_pct"] == 15].iloc[0]
    tight = summary[summary["exit_threshold_pct"] == 75].iloc[0]
    assert (
        loose["pct_mtm_target_hit"] >= tight["pct_mtm_target_hit"]
    ), f"15pct={loose['pct_mtm_target_hit']} < 75pct={tight['pct_mtm_target_hit']}"


def test_canonical_exit_reasons_present() -> None:
    """events_df exit_reason must be one of {mtm_target_hit, expiry_settled}."""
    chain = _build_synthetic_chain()
    _, events = sweep_management_knob(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(25,),
        include_hold_to_expiry_baseline=True,
    )
    reasons = set(events["exit_reason"].unique())
    assert reasons.issubset({"mtm_target_hit", "expiry_settled"})


def test_parse_close_threshold_edge_cases() -> None:
    assert _parse_close_threshold_fraction("close_at_1pct") == pytest.approx(0.01)
    assert _parse_close_threshold_fraction("close_at_99pct") == pytest.approx(0.99)
    assert _parse_close_threshold_fraction("hold_to_expiry") is None
    with pytest.raises(ValueError):
        _parse_close_threshold_fraction("close_at_0pct")
    with pytest.raises(ValueError):
        _parse_close_threshold_fraction("close_at_100pct")
    with pytest.raises(ValueError):
        _parse_close_threshold_fraction("close_at_25percent")
    with pytest.raises(ValueError):
        _parse_close_threshold_fraction("close_at_abcpct")
    with pytest.raises(ValueError):
        _parse_close_threshold_fraction("random_garbage")


def test_days_held_column_finite() -> None:
    chain = _build_synthetic_chain()
    _, events = sweep_management_knob(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(25,),
        include_hold_to_expiry_baseline=True,
    )
    assert (events["days_held"] >= 0).all()
    assert events["days_held"].dtype.kind == "i"
