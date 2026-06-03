"""Unit tests for the Sleeve-A directional debit-vertical sim.

Hand-computed PnL on a synthetic chain across all three settlement modes
(intrinsic-at-expiry, off-chain mark-to-market, intrinsic-exit fallback),
the cost model (commission cap, half-spread tiers, sell-side reg fees), and
the structured-skip paths.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from optionsr.sleeves.A.debit_vertical_sim import (
    PNL_COLUMNS,
    SKIP_COLUMNS,
    CostModel,
    simulate_debit_vertical_pnl,
)

TRADE_DATE = dt.date(2024, 1, 2)
EXPIRY = dt.date(2024, 1, 23)  # 21 calendar days → in [18, 28]
EXPIRY_STR = "2024-01-23"


def _entry_chain() -> pd.DataFrame:
    """A 5-strike call chain at one in-band expiry (dte=21).

    Call deltas chosen so long≈0.50 → K=100, short≈0.30 → K=105 (above long).
    """
    return pd.DataFrame(
        {
            "strike": [90, 95, 100, 105, 110],
            "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
            "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
            "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
            "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
            "putAskPrice": [0.12, 0.34, 1.00, 2.20, 4.40],
            "expirDate": [EXPIRY_STR] * 5,
            "dte": [21] * 5,
        }
    )


def _cost_model() -> CostModel:
    return CostModel.from_yaml()


def _entry_cost(cm: CostModel, ticker: str) -> float:
    # buy long @5.00 (ask), sell short @2.80 (bid)
    return cm.leg_cost(ticker=ticker, price=5.00, side="buy") + cm.leg_cost(
        ticker=ticker, price=2.80, side="sell"
    )


# --- Cost model --------------------------------------------------------------


def test_cost_model_leg_cost_buy_megacap() -> None:
    cm = _cost_model()
    # SPY mega-cap half-spread = 1.0¢ → $1.00; commission cap not binding @ $5.00.
    c = cm.leg_cost(ticker="SPY", price=5.00, side="buy")
    assert c == pytest.approx(0.65 + 0.30 + 0.04 + 1.00, abs=1e-9)


def test_cost_model_leg_cost_sell_adds_regulatory() -> None:
    cm = _cost_model()
    buy = cm.leg_cost(ticker="SPY", price=2.80, side="buy")
    sell = cm.leg_cost(ticker="SPY", price=2.80, side="sell")
    notional = 2.80 * 100
    expected_extra = 0.0494 + 0.00279 + 0.0000278 * notional
    assert sell - buy == pytest.approx(expected_extra, abs=1e-9)


def test_cost_model_commission_cap_binds_for_cheap_leg() -> None:
    cm = _cost_model()
    # price 0.50 → notional 50 → 1% = $0.50 < $0.65 base commission → cap binds.
    c = cm.leg_cost(ticker="SPY", price=0.50, side="buy")
    assert c == pytest.approx(0.50 + 0.30 + 0.04 + 1.00, abs=1e-9)


def test_cost_model_half_spread_tier_nonmegacap_is_larger() -> None:
    cm = _cost_model()
    assert cm.half_spread_dollars("SPY") == pytest.approx(1.0)
    assert cm.half_spread_dollars("XLF") == pytest.approx(2.5)  # large-cap default


# --- Settlement: intrinsic at expiry -----------------------------------------


def _run_one(exit_date: dt.date, *, exit_chain=None, underlying=None, ticker="SPY"):
    entry = _entry_chain()

    def chain_loader(tk: str, d: dt.date):
        if d == TRADE_DATE:
            return entry
        if exit_chain is not None and d == exit_date:
            return exit_chain
        return None

    def underlying_loader(tk: str, d: dt.date):
        return underlying

    triggers = pd.DataFrame(
        {"ticker": [ticker], "trade_date": [TRADE_DATE], "exit_date": [exit_date]}
    )
    return simulate_debit_vertical_pnl(
        triggers,
        chain_loader=chain_loader,
        underlying_loader=underlying_loader,
        cost_model=_cost_model(),
    )


def test_intrinsic_expiry_capped_at_width() -> None:
    # exit on/after expiry; underlying 108 → intrinsic clip(108-100,0,5)=5.
    pnl, skips = _run_one(EXPIRY, underlying=108.0)
    assert len(skips) == 0 and len(pnl) == 1
    r = pnl.iloc[0]
    cm = _cost_model()
    assert r["settle_mode"] == "intrinsic_expiry"
    assert r["entry_debit"] == pytest.approx(2.20)
    assert r["exit_value"] == pytest.approx(5.0)  # capped at width
    assert r["pnl_dollars"] == pytest.approx((5.0 - 2.20) * 100)
    assert r["cost_dollars"] == pytest.approx(_entry_cost(cm, "SPY"))  # no exit cost
    assert r["net_pnl"] == pytest.approx((5.0 - 2.20) * 100 - _entry_cost(cm, "SPY"))
    assert r["ret_on_debit"] == pytest.approx(r["net_pnl"] / (2.20 * 100))


def test_intrinsic_expiry_partial_and_zero() -> None:
    pnl_mid, _ = _run_one(dt.date(2024, 2, 1), underlying=102.0)
    assert pnl_mid.iloc[0]["exit_value"] == pytest.approx(2.0)
    pnl_otm, _ = _run_one(dt.date(2024, 2, 1), underlying=98.0)
    assert pnl_otm.iloc[0]["exit_value"] == pytest.approx(0.0)
    cm = _cost_model()
    # max loss = debit + entry costs (no exit cost on intrinsic settle).
    assert pnl_otm.iloc[0]["net_pnl"] == pytest.approx(-2.20 * 100 - _entry_cost(cm, "SPY"))


# --- Settlement: off-chain mark-to-market ------------------------------------


def test_mtm_chain_before_expiry() -> None:
    exit_date = dt.date(2024, 1, 15)  # before expiry
    exit_chain = pd.DataFrame(
        {
            "strike": [100, 105],
            "delta": [0.55, 0.34],
            "callBidPrice": [6.00, 3.30],
            "callAskPrice": [6.20, 3.50],
            "putBidPrice": [0.5, 1.5],
            "putAskPrice": [0.6, 1.7],
            "expirDate": [EXPIRY_STR, EXPIRY_STR],
            "dte": [13, 13],
        }
    )
    pnl, skips = _run_one(exit_date, exit_chain=exit_chain, underlying=None)
    assert len(skips) == 0 and len(pnl) == 1
    r = pnl.iloc[0]
    cm = _cost_model()
    # close: sell long @ bid 6.00, buy short @ ask 3.50 → 2.5 (within width 5).
    assert r["settle_mode"] == "mtm_chain"
    assert r["exit_value"] == pytest.approx(2.5)
    exit_cost = cm.leg_cost(ticker="SPY", price=6.00, side="sell") + cm.leg_cost(
        ticker="SPY", price=3.50, side="buy"
    )
    expected_net = (2.5 - 2.20) * 100 - (_entry_cost(cm, "SPY") + exit_cost)
    assert r["cost_dollars"] == pytest.approx(_entry_cost(cm, "SPY") + exit_cost)
    assert r["net_pnl"] == pytest.approx(expected_net)


def test_intrinsic_exit_fallback_when_exit_chain_absent() -> None:
    # exit before expiry, but no exit-date chain → intrinsic vs exit underlying.
    pnl, skips = _run_one(dt.date(2024, 1, 15), exit_chain=None, underlying=103.0)
    assert len(skips) == 0 and len(pnl) == 1
    r = pnl.iloc[0]
    cm = _cost_model()
    assert r["settle_mode"] == "intrinsic_exit"
    assert r["exit_value"] == pytest.approx(3.0)  # clip(103-100,0,5)
    assert r["cost_dollars"] == pytest.approx(_entry_cost(cm, "SPY"))  # no exit trade
    assert r["net_pnl"] == pytest.approx((3.0 - 2.20) * 100 - _entry_cost(cm, "SPY"))


# --- Skips -------------------------------------------------------------------


def test_skip_missing_entry_chain() -> None:
    triggers = pd.DataFrame({"ticker": ["SPY"], "trade_date": [TRADE_DATE], "exit_date": [EXPIRY]})
    pnl, skips = simulate_debit_vertical_pnl(
        triggers,
        chain_loader=lambda tk, d: None,
        underlying_loader=lambda tk, d: 100.0,
        cost_model=_cost_model(),
    )
    assert len(pnl) == 0 and len(skips) == 1
    assert skips.iloc[0]["reason"] == "missing_chain"


def test_skip_no_eligible_expiry() -> None:
    far = _entry_chain()
    far["dte"] = 40
    far["expirDate"] = "2024-02-11"
    triggers = pd.DataFrame(
        {"ticker": ["SPY"], "trade_date": [TRADE_DATE], "exit_date": [dt.date(2024, 2, 11)]}
    )
    pnl, skips = simulate_debit_vertical_pnl(
        triggers,
        chain_loader=lambda tk, d: far if d == TRADE_DATE else None,
        underlying_loader=lambda tk, d: 100.0,
        cost_model=_cost_model(),
    )
    assert len(pnl) == 0 and skips.iloc[0]["reason"] == "no_eligible_expiry"


def test_skip_non_positive_debit() -> None:
    bad = _entry_chain()
    # Make the long-strike ask cheaper than the short-strike bid → debit ≤ 0.
    bad.loc[bad["strike"] == 100, "callAskPrice"] = 1.00
    bad.loc[bad["strike"] == 105, "callBidPrice"] = 2.80
    triggers = pd.DataFrame({"ticker": ["SPY"], "trade_date": [TRADE_DATE], "exit_date": [EXPIRY]})
    pnl, skips = simulate_debit_vertical_pnl(
        triggers,
        chain_loader=lambda tk, d: bad if d == TRADE_DATE else None,
        underlying_loader=lambda tk, d: 100.0,
        cost_model=_cost_model(),
    )
    assert len(pnl) == 0 and skips.iloc[0]["reason"] == "non_positive_debit"


def test_skip_missing_expiry_underlying() -> None:
    # intrinsic-expiry settle but underlying loader returns None.
    pnl, skips = _run_one(EXPIRY, underlying=None)
    assert len(pnl) == 0 and skips.iloc[0]["reason"] == "missing_expiry_underlying"


def test_empty_triggers_returns_typed_empty_frames() -> None:
    pnl, skips = simulate_debit_vertical_pnl(
        pd.DataFrame(columns=["ticker", "trade_date", "exit_date"]),
        chain_loader=lambda tk, d: None,
        underlying_loader=lambda tk, d: None,
        cost_model=_cost_model(),
    )
    assert list(pnl.columns) == list(PNL_COLUMNS)
    assert list(skips.columns) == list(SKIP_COLUMNS)
    assert len(pnl) == 0 and len(skips) == 0


def test_missing_required_column_raises() -> None:
    with pytest.raises(KeyError):
        simulate_debit_vertical_pnl(
            pd.DataFrame({"ticker": ["SPY"], "trade_date": [TRADE_DATE]}),  # no exit_date
            chain_loader=lambda tk, d: None,
            underlying_loader=lambda tk, d: None,
            cost_model=_cost_model(),
        )


def test_pnl_schema_columns_stable() -> None:
    pnl, _ = _run_one(EXPIRY, underlying=108.0)
    assert list(pnl.columns) == list(PNL_COLUMNS)
