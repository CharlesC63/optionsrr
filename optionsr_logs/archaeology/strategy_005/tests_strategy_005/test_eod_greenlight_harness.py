"""Hermetic unit tests for the EOD green-light harness.

Covers the two pure, data-independent seams of
``scripts/eod_backtester_greenlight.py``:

1. ``adapt_lake_chain_to_sim`` — lake LONG ``strikes`` → iron-condor-sim WIDE
   frame: the wide schema, the ``dte`` computation, and the call-delta mapping
   (delta column == the CALL row's delta, never the put's).
2. ``per_event_pnl`` — the position / cost convention shared with
   ``run_lock_018_gate._per_event_pnl`` and ``ship_metrics._realised_pnl``.

These run with NO S3 / no network — tiny synthetic frames only. The live lake
run is a one-off operator script, not a CI test.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

# The harness lives under scripts/ (not an importable package), so load it by path.
_HARNESS_PATH = Path(__file__).resolve().parents[3] / "scripts" / "eod_backtester_greenlight.py"
_spec = importlib.util.spec_from_file_location("eod_backtester_greenlight", _HARNESS_PATH)
assert _spec is not None and _spec.loader is not None
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)


def _long_chain() -> pd.DataFrame:
    """Tiny lake-shaped LONG strikes frame: 1 expiry, 3 strikes, C+P rows each."""
    rows = []
    trade_date = pd.Timestamp("2024-01-16")
    expir = pd.Timestamp("2024-02-16")  # 31 calendar days
    # (strike, call_delta, call_bid, call_ask, put_bid, put_ask)
    spec = [
        (95.0, 0.70, 6.0, 6.1, 1.0, 1.1),
        (100.0, 0.50, 3.0, 3.1, 3.0, 3.1),
        (105.0, 0.30, 1.0, 1.1, 6.0, 6.1),
    ]
    for strike, cdelta, cbid, cask, pbid, pask in spec:
        rows.append(
            {
                "trade_date": trade_date,
                "ticker": "SPY",
                "expir_date": expir,
                "strike": strike,
                "option_type": "C",
                "bid": cbid,
                "ask": cask,
                "mid_iv": 0.2,
                "delta": cdelta,  # CALL delta — must end up in the wide `delta` col
            }
        )
        rows.append(
            {
                "trade_date": trade_date,
                "ticker": "SPY",
                "expir_date": expir,
                "strike": strike,
                "option_type": "P",
                "bid": pbid,
                "ask": pask,
                "mid_iv": 0.2,
                "delta": cdelta - 1.0,  # PUT delta — must NOT leak into wide `delta`
            }
        )
    return pd.DataFrame(rows)


def test_adapt_wide_schema_columns() -> None:
    wide = harness.adapt_lake_chain_to_sim(_long_chain(), dt.date(2024, 1, 16))
    expected = [
        "strike",
        "delta",
        "callBidPrice",
        "callAskPrice",
        "putBidPrice",
        "putAskPrice",
        "expirDate",
        "dte",
    ]
    assert list(wide.columns) == expected
    # One wide row per (expir, strike) — 3 strikes, single expiry.
    assert len(wide) == 3


def test_adapt_call_delta_mapping() -> None:
    """The wide `delta` column carries the CALL leg's delta, per strike."""
    wide = harness.adapt_lake_chain_to_sim(_long_chain(), dt.date(2024, 1, 16))
    by_strike = wide.set_index("strike")["delta"].to_dict()
    assert by_strike[95.0] == 0.70
    assert by_strike[100.0] == 0.50
    assert by_strike[105.0] == 0.30
    # Put delta (call - 1) must never appear in the wide delta column.
    assert -0.30 not in set(np.round(wide["delta"].to_numpy(), 6))


def test_adapt_bid_ask_pivot() -> None:
    """callBidPrice/Ask come from C rows; putBidPrice/Ask from P rows."""
    wide = harness.adapt_lake_chain_to_sim(_long_chain(), dt.date(2024, 1, 16))
    row95 = wide[wide["strike"] == 95.0].iloc[0]
    assert row95["callBidPrice"] == 6.0
    assert row95["callAskPrice"] == 6.1
    assert row95["putBidPrice"] == 1.0
    assert row95["putAskPrice"] == 1.1


def test_adapt_dte_computation() -> None:
    """dte = (expirDate - trade_date).days; 2024-01-16 → 2024-02-16 == 31."""
    wide = harness.adapt_lake_chain_to_sim(_long_chain(), dt.date(2024, 1, 16))
    assert set(wide["dte"].unique()) == {31}
    assert pd.api.types.is_datetime64_any_dtype(wide["expirDate"])


def test_adapt_empty_input() -> None:
    assert harness.adapt_lake_chain_to_sim(pd.DataFrame(), dt.date(2024, 1, 16)).empty


def test_adapt_feeds_the_real_sim() -> None:
    """End-to-end: the adapted wide frame is consumable by simulate_iron_condor_pnl.

    Build a wider chain (so the 16Δ/30Δ pickers have eligible strikes) and run
    the real sim through the adapter — asserts the contract is honored, not just
    column names.
    """
    # Strikes 80..120, smooth call deltas via 1 - Phi((K-spot)/sigma).
    from scipy.stats import norm

    from optionsr.strategies.strategy_005_vrp_ic_index.iron_condor_sim import (
        simulate_iron_condor_pnl,
    )

    strikes = np.arange(80.0, 121.0, 1.0)
    spot = 100.0
    cdelta = 1.0 - norm.cdf((strikes - spot) / 7.5)
    time_value = 3.0 * np.exp(-(((strikes - spot) / 5.0) ** 2))
    call_mid = np.maximum(0.0, spot - strikes) + time_value
    put_mid = np.maximum(0.0, strikes - spot) + time_value
    trade_date = pd.Timestamp("2024-01-16")
    expir = pd.Timestamp("2024-02-16")
    long_rows = []
    for k, cd, cm, pm in zip(strikes, cdelta, call_mid, put_mid, strict=True):
        long_rows.append(
            dict(
                trade_date=trade_date,
                ticker="SPY",
                expir_date=expir,
                strike=k,
                option_type="C",
                bid=max(0.05, cm - 0.05),
                ask=cm + 0.05,
                mid_iv=0.2,
                delta=cd,
            )
        )
        long_rows.append(
            dict(
                trade_date=trade_date,
                ticker="SPY",
                expir_date=expir,
                strike=k,
                option_type="P",
                bid=max(0.05, pm - 0.05),
                ask=pm + 0.05,
                mid_iv=0.2,
                delta=cd - 1.0,
            )
        )
    long_chain = pd.DataFrame(long_rows)

    def _chain_loader(ticker, trade_dt):
        return harness.adapt_lake_chain_to_sim(long_chain, trade_dt)

    triggers = pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2024, 1, 16)]})
    pnl_df, skips_df = simulate_iron_condor_pnl(
        triggers,
        orats_chain_loader=_chain_loader,
        underlying_loader=lambda t, d: 100.0,
    )
    # Settlement at spot=100 is inside the condor → priced, not skipped.
    assert len(pnl_df) == 1, f"unexpected skips: {skips_df.to_dict('records')}"
    assert len(skips_df) == 0
    assert pnl_df.iloc[0]["entry_credit"] > 0


def test_per_event_pnl_convention() -> None:
    """pos = sign(p-0.5)*(|p-0.5|>0.05); pnl = pos*meta_ret - cost*(pos!=0)."""
    # p=0.80 → delta=0.30 (>0.05) → pos=+1
    # p=0.20 → delta=-0.30        → pos=-1
    # p=0.52 → delta=0.02 (<=0.05)→ pos=0 (dead zone)
    proba = pd.Series([0.80, 0.20, 0.52])
    meta_ret = np.array([10.0, 10.0, 10.0])
    cost_bps = 5.0
    out = harness.per_event_pnl(oos_proba=proba, meta_ret=meta_ret, cost_bps=cost_bps)
    cost = cost_bps * 1e-4
    assert np.isclose(out.iloc[0], 1.0 * 10.0 - cost)
    assert np.isclose(out.iloc[1], -1.0 * 10.0 - cost)
    assert np.isclose(out.iloc[2], 0.0)  # dead-zone: no position, no cost


def test_per_event_pnl_dead_zone_no_cost() -> None:
    """A flat position incurs zero cost (cost only when pos != 0)."""
    proba = pd.Series([0.50, 0.51, 0.49])
    meta_ret = np.array([100.0, -100.0, 100.0])
    out = harness.per_event_pnl(oos_proba=proba, meta_ret=meta_ret, cost_bps=5.0)
    assert (out == 0.0).all()
