"""Unit tests for ``iron_condor_sim``.

Synthetic chain fixtures with known deltas + bid/asks exercise:
- payoff inside both wings (max profit)
- below long put (max loss put-side)
- above long call (max loss call-side)
- between short put and long put (partial put-side loss)
- skip paths: missing chain, crossed strikes, missing underlying close
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
    CONTRACT_MULTIPLIER,
    PNL_COLUMNS,
    SKIP_COLUMNS,
    simulate_iron_condor_pnl,
)


def _build_synthetic_chain(spot: float = 100.0) -> pd.DataFrame:
    """One-expiry chain (~30 DTE) with strikes 80..120 step 1.

    Call deltas constructed so:
      strike 80  → call delta ~ 0.96 (long-put candidate at |put delta|=0.04? no — wing 0.16)
      strike 90  → call delta ~ 0.84 → put delta -0.16 → LONG PUT candidate (wing 0.16)
      strike 95  → call delta ~ 0.70 → put delta -0.30 → SHORT PUT candidate (short 0.30)
      strike 100 → call delta ~ 0.50
      strike 105 → call delta ~ 0.30 → SHORT CALL candidate (short 0.30)
      strike 110 → call delta ~ 0.16 → LONG CALL candidate (wing 0.16)
    """
    strikes = np.arange(80.0, 121.0, 1.0)
    # Smoothly map strike → call delta via 1 - normal CDF((K - spot)/sigma)
    from scipy.stats import norm

    sigma_eff = 7.5
    deltas = 1.0 - norm.cdf((strikes - spot) / sigma_eff)
    # Option premiums via a simple Black-Scholes-style proxy: time value peaks
    # at-the-money and decays toward the wings. Short ATM legs collect more
    # premium than long OTM wings → positive credit, mirroring real chains.
    sigma_price = 5.0
    time_value = 3.0 * np.exp(-(((strikes - spot) / sigma_price) ** 2))
    put_intrinsic = np.maximum(0.0, strikes - spot)
    call_intrinsic = np.maximum(0.0, spot - strikes)
    put_mid = put_intrinsic + time_value
    call_mid = call_intrinsic + time_value
    spread = 0.05  # half-spread
    put_bid = np.maximum(0.05, put_mid - spread)
    put_ask = put_mid + spread
    call_bid = np.maximum(0.05, call_mid - spread)
    call_ask = call_mid + spread
    return pd.DataFrame(
        {
            "strike": strikes,
            "delta": deltas,
            "callBidPrice": call_bid,
            "callAskPrice": call_ask,
            "putBidPrice": put_bid,
            "putAskPrice": put_ask,
            "expirDate": pd.Timestamp("2024-02-15"),
            "dte": 30,
        }
    )


def _trigger_df() -> pd.DataFrame:
    return pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2024, 1, 16)]})


def _run(trigger_df, chain, settlement):
    return simulate_iron_condor_pnl(
        trigger_df,
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: settlement,
    )


def test_columns_match_contract() -> None:
    chain = _build_synthetic_chain()
    pnl, skips = _run(_trigger_df(), chain, 100.0)
    assert list(pnl.columns) == list(PNL_COLUMNS)
    assert list(skips.columns) == list(SKIP_COLUMNS)


def test_inside_both_wings_pays_full_credit() -> None:
    """Settlement between short put and short call → all options expire worthless.

    Per-event PnL = entry_credit × 100. Net = credit - cost.
    """
    chain = _build_synthetic_chain()
    # Settlement at spot = 100 sits between short_put (~95) and short_call (~105).
    pnl, skips = _run(_trigger_df(), chain, 100.0)
    assert len(pnl) == 1 and len(skips) == 0
    row = pnl.iloc[0]
    expected_pnl = row["entry_credit"] * CONTRACT_MULTIPLIER
    assert abs(row["pnl_dollars"] - expected_pnl) < 1e-6
    assert row["net_pnl"] == row["pnl_dollars"] - row["cost_dollars"]


def test_below_long_put_caps_at_max_loss() -> None:
    """Settlement below long put strike → put-side loss is the full wing width."""
    chain = _build_synthetic_chain()
    # First simulate to get strike picks.
    pnl_inside, _ = _run(_trigger_df(), chain, 100.0)
    short_put_K = float(pnl_inside["short_put_K"].iloc[0])
    long_put_K = float(pnl_inside["long_put_K"].iloc[0])

    pnl, _ = _run(_trigger_df(), chain, long_put_K - 1.0)  # well below long put
    row = pnl.iloc[0]
    wing_width = short_put_K - long_put_K
    # Per-contract PnL = credit - wing_width
    expected = (row["entry_credit"] - wing_width) * CONTRACT_MULTIPLIER
    assert abs(row["pnl_dollars"] - expected) < 1e-6


def test_above_long_call_caps_at_max_loss() -> None:
    chain = _build_synthetic_chain()
    pnl_inside, _ = _run(_trigger_df(), chain, 100.0)
    short_call_K = float(pnl_inside["short_call_K"].iloc[0])
    long_call_K = float(pnl_inside["long_call_K"].iloc[0])

    pnl, _ = _run(_trigger_df(), chain, long_call_K + 1.0)  # well above long call
    row = pnl.iloc[0]
    wing_width = long_call_K - short_call_K
    expected = (row["entry_credit"] - wing_width) * CONTRACT_MULTIPLIER
    assert abs(row["pnl_dollars"] - expected) < 1e-6


def test_between_short_put_and_long_put_is_partial_loss() -> None:
    """Settlement K_long < S < K_short on put side → loss = (short_put_K - S)."""
    chain = _build_synthetic_chain()
    pnl_inside, _ = _run(_trigger_df(), chain, 100.0)
    short_put_K = float(pnl_inside["short_put_K"].iloc[0])
    long_put_K = float(pnl_inside["long_put_K"].iloc[0])
    midpoint = (short_put_K + long_put_K) / 2.0

    pnl, _ = _run(_trigger_df(), chain, midpoint)
    row = pnl.iloc[0]
    expected_per_contract = row["entry_credit"] - (short_put_K - midpoint)
    expected = expected_per_contract * CONTRACT_MULTIPLIER
    assert abs(row["pnl_dollars"] - expected) < 1e-6


def test_missing_chain_skips() -> None:
    pnl, skips = simulate_iron_condor_pnl(
        _trigger_df(),
        orats_chain_loader=lambda t, d: None,
        underlying_loader=lambda t, d: 100.0,
    )
    assert pnl.empty and len(skips) == 1
    assert skips.iloc[0]["reason"] == "missing_chain"


def test_no_eligible_expiry_skips() -> None:
    """Chain with all expiries outside [25, 45] DTE → no_eligible_expiry."""
    chain = _build_synthetic_chain()
    chain = chain.assign(dte=10)  # too short
    pnl, skips = _run(_trigger_df(), chain, 100.0)
    assert pnl.empty and len(skips) == 1
    assert skips.iloc[0]["reason"] == "no_eligible_expiry"


def test_missing_underlying_close_skips() -> None:
    chain = _build_synthetic_chain()
    pnl, skips = simulate_iron_condor_pnl(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: None,
    )
    assert pnl.empty and len(skips) == 1
    assert skips.iloc[0]["reason"] == "missing_underlying_close"


def test_non_positive_credit_skips() -> None:
    """Hand-crafted chain where wing asks dominate short bids → credit ≤ 0."""
    chain = _build_synthetic_chain()
    # Inflate wing ask prices so the credit goes negative.
    chain = chain.copy()
    chain["callAskPrice"] = chain["callAskPrice"] + 50.0
    chain["putAskPrice"] = chain["putAskPrice"] + 50.0
    pnl, skips = _run(_trigger_df(), chain, 100.0)
    assert pnl.empty and len(skips) == 1
    assert skips.iloc[0]["reason"] == "non_positive_credit"


def test_multiindex_triggers_accepted() -> None:
    chain = _build_synthetic_chain()
    idx = pd.MultiIndex.from_product(
        [pd.to_datetime(["2024-01-16"]).normalize(), ("SPY",)],
        names=["trade_date", "ticker"],
    )
    triggers = pd.DataFrame(index=idx)
    pnl, skips = simulate_iron_condor_pnl(
        triggers,
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
    )
    assert len(pnl) == 1
    assert pnl.iloc[0]["ticker"] == "SPY"


def test_cost_bps_applied_against_credit() -> None:
    chain = _build_synthetic_chain()
    pnl, _ = simulate_iron_condor_pnl(
        _trigger_df(),
        orats_chain_loader=lambda t, d: chain,
        underlying_loader=lambda t, d: 100.0,
        cost_bps=10.0,
    )
    row = pnl.iloc[0]
    expected_cost = row["entry_credit"] * (10.0 / 1e4) * CONTRACT_MULTIPLIER
    assert abs(row["cost_dollars"] - expected_cost) < 1e-9
