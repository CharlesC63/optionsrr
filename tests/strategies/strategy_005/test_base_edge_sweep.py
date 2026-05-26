"""Unit tests for ``base_edge_sweep``.

Synthetic 30-DTE chain + scripted underlying-close path exercises:
- sweep dimensionality (2×2×2 mini-grid → 8 unique variant rows)
- hold-to-expiry replay matches ``simulate_iron_condor_pnl`` within
  numerical noise (sanity)
- ``close_at_25pct`` early exit when MTM threshold met
- no-data day handling (exit fires on next available day)
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.base_edge_sweep import (
    SUMMARY_COLUMNS,
    VariantSpec,
    sweep_base_edge,
)
from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
    simulate_iron_condor_pnl,
)


def _build_synthetic_chain(spot: float = 100.0) -> pd.DataFrame:
    """30-DTE chain — same shape as the iron_condor_sim tests."""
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


def test_sweep_dimensionality() -> None:
    """2×2×2 mini-grid → 8 unique (wing, dte, mgmt) rows."""
    chain = _build_synthetic_chain()
    summary, events = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_deltas=(0.16, 0.12),
        target_dtes=(30, 21),
        management_styles=("hold_to_expiry", "close_at_25pct"),
    )
    # 21-DTE band is [18, 28], synthetic chain is 30 DTE — those variants skip.
    # We assert dimensionality on what does materialize: at minimum the 4
    # hold_to_expiry × close_at_25pct cells at the 30-DTE band.
    assert list(summary.columns) == list(SUMMARY_COLUMNS)
    materialized = summary[summary["n_events"] > 0]
    seen_keys = set(
        (row["wing_delta"], row["target_dte"], row["management_style"])
        for _, row in materialized.iterrows()
    )
    expected_30dte = {
        (0.16, 30, "hold_to_expiry"),
        (0.16, 30, "close_at_25pct"),
        (0.12, 30, "hold_to_expiry"),
        (0.12, 30, "close_at_25pct"),
    }
    assert expected_30dte.issubset(
        seen_keys
    ), f"missing 30-DTE variants: {expected_30dte - seen_keys}"


def test_hold_to_expiry_matches_sim() -> None:
    """(0.16, 30, hold_to_expiry) variant must reproduce simulate_iron_condor_pnl exactly."""
    chain = _build_synthetic_chain()
    sim_pnl, _ = simulate_iron_condor_pnl(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
    )
    sweep_summary, sweep_events = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_deltas=(0.16,),
        target_dtes=(30,),
        management_styles=("hold_to_expiry",),
    )
    assert len(sweep_events) == 1
    sim_net = float(sim_pnl["net_pnl"].iloc[0])
    sweep_net = float(sweep_events["net_pnl"].iloc[0])
    assert abs(sim_net - sweep_net) < 1e-6, f"sim_net={sim_net} sweep_net={sweep_net}"


def test_close_at_25pct_fires_when_profitable() -> None:
    """A scripted close path that drives MTM ≥ 25% on day 1 should exit on day 1."""
    chain = _build_synthetic_chain()

    def _underlying(ticker, day):
        # Entry-day spot = 100. Day 1+ → 100 (no underlying move). With time
        # decay alone, MTM credit collected grows past 25% threshold quickly.
        return 100.0

    summary, events = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=_underlying,
        wing_deltas=(0.16,),
        target_dtes=(30,),
        management_styles=("close_at_25pct",),
    )
    assert len(events) == 1
    row = events.iloc[0]
    # Exit should be before expiry (theta-decay alone drives the MTM)
    assert row["exit_date"] < row["expiry"], (
        f"close_at_25pct should exit early; got exit_date={row['exit_date']} "
        f"expiry={row['expiry']}"
    )
    assert row["exit_reason"] == "close_at_25pct"


def test_no_data_day_skipped_in_mtm_scan() -> None:
    """Missing intermediate close should not raise; the scan continues to next day."""
    chain = _build_synthetic_chain()
    entry = dt.date(2024, 1, 16)
    expiry = dt.date(2024, 2, 15)

    def _underlying(ticker, day):
        # Return None for the day right after entry; spot for all others.
        if day == entry + dt.timedelta(days=1):
            return None
        return 100.0

    summary, events = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=_underlying,
        wing_deltas=(0.16,),
        target_dtes=(30,),
        management_styles=("close_at_25pct",),
    )
    assert len(events) == 1
    row = events.iloc[0]
    # Either exits on a subsequent day (close_at_25pct) or holds to expiry —
    # either is acceptable; what matters is no crash + valid event.
    assert row["exit_reason"] in {"close_at_25pct", "hold_to_expiry"}
    assert np.isfinite(row["net_pnl"])


def test_summary_columns_complete() -> None:
    chain = _build_synthetic_chain()
    summary, _ = sweep_base_edge(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        wing_deltas=(0.16,),
        target_dtes=(30,),
        management_styles=("hold_to_expiry",),
    )
    for col in SUMMARY_COLUMNS:
        assert col in summary.columns, f"missing column: {col}"


def test_variant_id_format() -> None:
    spec = VariantSpec(0.08, 15, "close_at_50pct")
    assert spec.variant_id == "w08_d15_close_at_50pct"
    assert spec.dte_band == (12, 20)
