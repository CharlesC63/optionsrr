"""R1 CORE (SESSION-27 add.18 §2, the ratified design): the managed-exit
pricing engine — P/T/S rule families, tranche accounting, the fail-honest
marking ladder, and the B4 exit-fill convention.

Every VALUE in these fixtures transcribes an operator ruling (add.18 §2,
deck-confirmed): weekly_wires 80% profit target + Exit-at-2-DTE + full
exit; squeeze_ultra ATR(14) ladder +1.5x/+2.5x in THIRDS at a 3-LOT
reference, EMA 8x21 cross-below conditions-stop (primary) and the
2-consecutive-closes-below-21 sensitivity. The engine prices policies; it
sets no number (D6.1).

Marking honesty (design §2, ratified): EOD marks only (PRICED-AT-EOD-MARKS
disclosure); exits at the B4 mid convention + CostModel leg costs at the
EXIT chain snapshot; missing fire-day marks DEFER to the next marked day
(counted); a chain absent through expiry censors the event into its own
population bucket (the R-8 inheritance — never silently blended).
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from optionsr.sleeves._common.managed_exit import (
    AtrTargetRule,
    EmaCloseStopRule,
    EmaCrossStopRule,
    ExitAtDteRule,
    ExitPolicy,
    ManagedExitResult,
    ProfitTargetRule,
    price_managed_exits,
)
from optionsr.sleeves._common.sim_helpers import CostModel

_COSTS = CostModel(
    commission_per_contract=0.65,
    exchange_fee_per_contract=0.30,
    clearing_fee_per_contract=0.04,
    min_commission_per_order=0.0,
    orf_per_contract=0.02,
    taf_per_contract=0.01,
    sec_section_31_per_dollar_notional=0.0,
    max_commission_pct_of_premium=100.0,
    mega_cap_half_spread_cents=1.0,
    large_cap_half_spread_cents=2.5,
    mid_cap_half_spread_cents=5.0,
    small_cap_half_spread_cents=10.0,
    mega_cap_tickers=frozenset({"SPY"}),
    large_cap_tickers=frozenset(),
    mid_cap_tickers=frozenset(),
    small_cap_tickers=frozenset(),
    default_tier="mid_cap",
)

_ENTRY = dt.date(2024, 1, 2)  # Tuesday
_EXPIRY = dt.date(2024, 1, 12)  # Friday


def _bars(
    closes: list[float],
    *,
    start: dt.date = dt.date(2023, 11, 1),
    spread: float = 1.0,
) -> pd.DataFrame:
    """Business-day OHLC bars; high/low straddle the close by ``spread``."""
    dates = pd.bdate_range(start, periods=len(closes)).date
    return pd.DataFrame(
        {
            "trade_date": dates,
            "open": closes,
            "high": [c + spread for c in closes],
            "low": [c - spread for c in closes],
            "close": closes,
        }
    )


def _flat_bars_through_expiry(level: float = 100.0) -> pd.DataFrame:
    # 60 warmup days (EMA/ATR well-defined) + the hold window (into February).
    return _bars([level] * 75)


def _pcs_legs() -> list[dict]:
    """SPY 100/95 put credit vertical (short 100P, long 95P)."""
    return [
        {"type": "P", "side": "sell", "strike": 100.0},
        {"type": "P", "side": "buy", "strike": 95.0},
    ]


def _chain_for_marks(short_mid: float, long_mid: float, spread: float = 0.02) -> pd.DataFrame:
    """Exit chain with the two put legs marked at the given mids."""
    return pd.DataFrame(
        {
            "strike": [100.0, 95.0],
            "expirDate": [_EXPIRY.isoformat()] * 2,
            "putBidPrice": [short_mid - spread / 2, long_mid - spread / 2],
            "putAskPrice": [short_mid + spread / 2, long_mid + spread / 2],
            "callBidPrice": [1.0, 2.0],
            "callAskPrice": [1.1, 2.1],
        }
    )


def _const_chain(short_mid: float, long_mid: float):
    return lambda _t, _d: _chain_for_marks(short_mid, long_mid)


def _const_chain_expiry(short_mid: float, long_mid: float, expiry: dt.date):
    def _load(_t, _d):
        chain = _chain_for_marks(short_mid, long_mid)
        chain["expirDate"] = expiry.isoformat()
        return chain

    return _load


def _dated_chain(by_date: dict):
    return lambda _t, d: by_date.get(d)


# --- P family: the weekly_wires 80% profit target -----------------------------


class TestProfitTarget:
    def test_credit_vertical_80pct_target_fires_when_mark_decays(self) -> None:
        # Entry credit 1.00; marks decay to 0.15 -> profit 85% of max -> the
        # ruled 0.80 target fires; exit prices the buyback at the B4 mids +
        # exit leg costs.
        marks = {
            dt.date(2024, 1, 3): _chain_for_marks(0.60, 0.10),  # profit 50% — no fire
            dt.date(2024, 1, 4): _chain_for_marks(0.20, 0.05),  # close cost 0.15 — fires
        }
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=0.80),)),
            chain_loader=_dated_chain(marks),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert isinstance(result, ManagedExitResult)
        assert len(result.tranches) == 1
        tranche = result.tranches[0]
        assert tranche.exit_date == dt.date(2024, 1, 4)
        assert tranche.reason == "profit_target"
        assert tranche.lots == 1
        # Buyback cost 0.15/spread -> per-spread P&L before costs = 0.85.
        assert tranche.exit_value == pytest.approx(0.15)
        assert tranche.pnl_per_spread == pytest.approx(0.85 * 100 - tranche.exit_cost)
        assert result.remainder_lots == 0
        assert result.censored is False

    def test_target_does_not_fire_below_threshold(self) -> None:
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=0.80),)),
            chain_loader=_const_chain(0.60, 0.10),  # profit stuck at 50%
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert result.tranches == ()
        assert result.remainder_lots == 1
        # Remainder settles at expiry intrinsic (both OTM at 100) — full credit.
        assert result.settlement_pnl_per_spread == pytest.approx(100.0)

    def test_signed_stop_loss_fires_on_adverse_mark(self) -> None:
        # add.14/add.18: P family is SIGNED — a NEGATIVE fraction is a
        # stop-loss on the same max-profit basis. -1.0 = unrealized loss of
        # 100% of max profit; the fixture's close cost 2.10 (frac -1.1) sits
        # clearly PAST the threshold, never exactly on it (float dust).
        marks = {dt.date(2024, 1, 3): _chain_for_marks(2.40, 0.30)}  # cost 2.10
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=-1.0),)),
            chain_loader=_dated_chain(marks),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert len(result.tranches) == 1
        assert result.tranches[0].reason == "stop_loss"
        assert result.tranches[0].exit_date == dt.date(2024, 1, 3)


# --- T family: the weekly_wires Exit-at-2-DTE ---------------------------------


class TestExitAtDte:
    def test_fires_on_wednesday_for_a_friday_expiry(self) -> None:
        # add.18: Exit-at-2-DTE is the ruled canonical translation of "out by
        # Wednesday of expiry week" for Friday expiries (calendar DTE).
        # Expiry Fri 2024-01-12 -> Wednesday 2024-01-10 has DTE exactly 2.
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ExitAtDteRule(dte_days=2),)),
            chain_loader=_const_chain(0.60, 0.10),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert len(result.tranches) == 1
        assert result.tranches[0].exit_date == dt.date(2024, 1, 10)
        assert result.tranches[0].reason == "exit_at_dte"
        assert result.remainder_lots == 0

    def test_never_hold_to_expiration_backstop_for_weekend_gapped_expiries(self) -> None:
        # A MONDAY expiry has no trading day with calendar DTE <= 2 (the
        # 2-DTE days are Sat/Sun) — without a backstop the T rule silently
        # never fires and the position rides to settlement, contradicting
        # the deck's own etched clause ("never hold to expiration",
        # weekly_wires spec.yaml exit_policy verbatim). The rule fires on
        # the LAST pre-expiry trading day when no day satisfies the DTE
        # threshold.
        monday_expiry = dt.date(2024, 1, 8)  # Monday
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,  # Tue 2024-01-02
            expiry=monday_expiry,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ExitAtDteRule(dte_days=2),)),
            chain_loader=_const_chain_expiry(0.60, 0.10, monday_expiry),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert len(result.tranches) == 1
        assert result.tranches[0].exit_date == dt.date(2024, 1, 5)  # Friday
        assert result.tranches[0].reason == "exit_at_dte"
        assert result.remainder_lots == 0

    def test_policy_order_breaks_same_day_ties(self) -> None:
        # Both rules eligible on the same day -> the policy's FIRST rule wins
        # (the design's ordered-rules semantics).
        marks = {dt.date(2024, 1, 10): _chain_for_marks(0.10, 0.02)}
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=0.80), ExitAtDteRule(dte_days=2))),
            chain_loader=_dated_chain(marks),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert result.tranches[0].reason == "profit_target"


# --- S family: the squeeze_ultra ladder + conditions-stop ---------------------


def _rising_bars_after_entry(*, entry_level: float = 100.0, atr_seed: float = 2.0):
    """~60 warmup days oscillating (well-defined ATR ~ atr_seed*OSC shape),
    then a controlled post-entry rise. Returns (bars, entry_atr_estimate)."""
    warmup = [entry_level + ((-1) ** i) * 0.5 for i in range(60)]
    post = [entry_level + step for step in (0.5, 1.0, 2.0, 3.5, 5.0, 6.5, 8.0, 9.0, 9.5, 10.0)]
    closes = warmup + post
    dates = pd.bdate_range(dt.date(2023, 10, 9), periods=len(closes)).date
    bars = pd.DataFrame(
        {
            "trade_date": dates,
            "open": closes,
            "high": [c + atr_seed / 2 for c in closes],
            "low": [c - atr_seed / 2 for c in closes],
            "close": closes,
        }
    )
    return bars, dates


class TestAtrLadderAndConditionsStop:
    def test_thirds_ladder_at_three_lot_reference(self) -> None:
        # add.18: squeeze_ultra prices at a 3-LOT REFERENCE so the thirds
        # ladder is literal — 1 lot at +1.5xATR(14), 1 lot at +2.5xATR(14),
        # the remainder rides the conditions-stop / settlement.
        bars, dates = _rising_bars_after_entry()
        entry_date = dates[59]
        expiry = dates[-1]
        # Debit call vertical marks: constant chain (values irrelevant to S
        # triggers; they price the exits).
        chain = pd.DataFrame(
            {
                "strike": [100.0, 105.0],
                "expirDate": [expiry.isoformat()] * 2,
                "callBidPrice": [3.0, 1.0],
                "callAskPrice": [3.2, 1.2],
                "putBidPrice": [1.0, 2.0],
                "putAskPrice": [1.1, 2.1],
            }
        )
        result = price_managed_exits(
            ticker="SPY",
            entry_date=entry_date,
            expiry=expiry,
            legs=[
                {"type": "C", "side": "buy", "strike": 100.0},
                {"type": "C", "side": "sell", "strike": 105.0},
            ],
            entry_net=-2.0,  # debit
            is_credit=False,
            policy=ExitPolicy(
                rules=(
                    AtrTargetRule(atr_period=14, atr_multiple=1.5, lots=1),
                    AtrTargetRule(atr_period=14, atr_multiple=2.5, lots=1),
                    EmaCrossStopRule(fast_ema=8, slow_ema=21),
                ),
                reference_lots=3,
            ),
            chain_loader=lambda _t, _d: chain,
            underlying_bars=bars,
            cost_model=_COSTS,
            settlement_close=110.0,
        )
        # The rise crosses +1.5xATR then +2.5xATR: two ladder tranches of 1
        # lot each; the EMA stop never fires on a monotone rise; remainder
        # settles at expiry.
        reasons = [t.reason for t in result.tranches]
        assert reasons.count("atr_target") == 2
        assert [t.lots for t in result.tranches if t.reason == "atr_target"] == [1, 1]
        assert result.tranches[0].exit_date < result.tranches[1].exit_date
        assert result.remainder_lots == 1
        assert result.censored is False

    def test_ema_cross_stop_fires_on_stack_break(self) -> None:
        # A decline after entry drags EMA8 below EMA21 -> the PRIMARY
        # conditions-stop (add.18: 8-EMA crossing below 21-EMA) exits the
        # remainder.
        warmup = [100.0 + ((-1) ** i) * 0.5 for i in range(60)]
        post = [100.0 - step for step in (0.5, 1.5, 3.0, 4.5, 6.0, 7.5, 8.5, 9.0, 9.5, 10.0)]
        closes = warmup + post
        dates = pd.bdate_range(dt.date(2023, 10, 9), periods=len(closes)).date
        bars = pd.DataFrame(
            {
                "trade_date": dates,
                "open": closes,
                "high": [c + 1.0 for c in closes],
                "low": [c - 1.0 for c in closes],
                "close": closes,
            }
        )
        chain = pd.DataFrame(
            {
                "strike": [100.0, 105.0],
                "expirDate": [dates[-1].isoformat()] * 2,
                "callBidPrice": [0.5, 0.1],
                "callAskPrice": [0.7, 0.2],
                "putBidPrice": [1.0, 2.0],
                "putAskPrice": [1.1, 2.1],
            }
        )
        result = price_managed_exits(
            ticker="SPY",
            entry_date=dates[59],
            expiry=dates[-1],
            legs=[
                {"type": "C", "side": "buy", "strike": 100.0},
                {"type": "C", "side": "sell", "strike": 105.0},
            ],
            entry_net=-2.0,
            is_credit=False,
            policy=ExitPolicy(
                rules=(
                    AtrTargetRule(atr_period=14, atr_multiple=1.5, lots=1),
                    EmaCrossStopRule(fast_ema=8, slow_ema=21),
                ),
                reference_lots=3,
            ),
            chain_loader=lambda _t, _d: chain,
            underlying_bars=bars,
            cost_model=_COSTS,
            settlement_close=90.0,
        )
        stop = [t for t in result.tranches if t.reason == "ema_cross_stop"]
        assert len(stop) == 1
        # The stop exits ALL remaining lots (no ladder tranche fired on a
        # falling tape -> 3 lots exit on the stop).
        assert stop[0].lots == 3
        assert result.remainder_lots == 0

    def test_two_closes_sensitivity_variant(self) -> None:
        # add.18 SENSITIVITY: 2 consecutive closes below the 21-EMA — a
        # separate policy instance (priced report-only by the campaign; the
        # engine prices any policy it is given).
        warmup = [100.0 + ((-1) ** i) * 0.5 for i in range(60)]
        post = [99.0, 98.5, 98.0, 97.5, 97.0]
        closes = warmup + post
        dates = pd.bdate_range(dt.date(2023, 10, 9), periods=len(closes)).date
        bars = pd.DataFrame(
            {
                "trade_date": dates,
                "open": closes,
                "high": [c + 1.0 for c in closes],
                "low": [c - 1.0 for c in closes],
                "close": closes,
            }
        )
        chain = pd.DataFrame(
            {
                "strike": [100.0, 105.0],
                "expirDate": [dates[-1].isoformat()] * 2,
                "callBidPrice": [0.5, 0.1],
                "callAskPrice": [0.7, 0.2],
                "putBidPrice": [1.0, 2.0],
                "putAskPrice": [1.1, 2.1],
            }
        )
        result = price_managed_exits(
            ticker="SPY",
            entry_date=dates[59],
            expiry=dates[-1],
            legs=[
                {"type": "C", "side": "buy", "strike": 100.0},
                {"type": "C", "side": "sell", "strike": 105.0},
            ],
            entry_net=-2.0,
            is_credit=False,
            policy=ExitPolicy(
                rules=(EmaCloseStopRule(ema=21, consecutive_closes=2),), reference_lots=3
            ),
            chain_loader=lambda _t, _d: chain,
            underlying_bars=bars,
            cost_model=_COSTS,
            settlement_close=97.0,
        )
        stop = [t for t in result.tranches if t.reason == "ema_close_stop"]
        assert len(stop) == 1
        assert stop[0].lots == 3


# --- the fail-honest marking ladder -------------------------------------------


class TestFailHonestLadder:
    def test_missing_fire_day_marks_defer_to_next_marked_day(self) -> None:
        # The target becomes observable only on a marked day (design
        # §2.3(a)/(b)): an unmarked day cannot false-trigger P, and a T fire
        # on an unmarked day defers to the next marked day, counted.
        # Remove 1/4 entirely; the walk sees 1/3 fire day... construct so the
        # fire condition is first observable on a day whose chain is absent:
        marks_deferred = {
            dt.date(2024, 1, 3): _chain_for_marks(0.60, 0.10),  # no fire (50%)
            # 1/4: chain absent — mark unknown, P skips the day (no false
            # trigger), 1/5 shows the decayed mark -> fires 1/5.
            dt.date(2024, 1, 5): _chain_for_marks(0.20, 0.05),
        }
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=0.80),)),
            chain_loader=_dated_chain(marks_deferred),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert result.tranches[0].exit_date == dt.date(2024, 1, 5)
        # T-rule deferral: fire day 1/10 (2-DTE) unmarked -> defers to 1/11
        # with deferral_days counted.
        t_marks = {dt.date(2024, 1, 11): _chain_for_marks(0.30, 0.05)}
        t_result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ExitAtDteRule(dte_days=2),)),
            chain_loader=_dated_chain(t_marks),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert t_result.tranches[0].exit_date == dt.date(2024, 1, 11)
        assert t_result.tranches[0].deferral_days >= 1

    def test_chain_absent_through_expiry_censors_the_event(self) -> None:
        # Fire day arrives, then NO chain ever again (the DDS-class case) ->
        # the event lands in its own censored population bucket, never
        # silently blended (design §2.3(c); the R-8 inheritance).
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ExitAtDteRule(dte_days=2),)),
            chain_loader=lambda _t, _d: None,
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert result.censored is True
        assert "unmarked" in result.censored_reason or "chain" in result.censored_reason

    def test_missing_settlement_censors_via_r8(self) -> None:
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=0.80),)),
            chain_loader=_const_chain(0.60, 0.10),  # never fires
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=None,  # R-8: missing settlement print
        )
        assert result.censored is True
        assert "settlement" in result.censored_reason


# --- review round: settlement sign, gap-day GTC, warmup floor, degenerate P ---


class TestReviewRoundFixes:
    def test_debit_settlement_sign_matches_the_sim_convention(self) -> None:
        # Review BLOCKING fix: buy-100C/sell-105C at debit 2.0. Deep ITM
        # (close 110): value 5, P&L = (5-2)*100 = +300 (the old branch gave
        # +700). OTM (close 95): P&L = -200 (the old branch gave +200).
        from optionsr.sleeves._common.managed_exit import _intrinsic_settlement

        legs = [
            {"type": "C", "side": "buy", "strike": 100.0},
            {"type": "C", "side": "sell", "strike": 105.0},
        ]
        itm = _intrinsic_settlement(legs, close=110.0, entry_net=-2.0, is_credit=False)
        assert itm == pytest.approx(300.0)
        otm = _intrinsic_settlement(legs, close=95.0, entry_net=-2.0, is_credit=False)
        assert otm == pytest.approx(-200.0)
        # Credit unchanged: short-100P/long-95P credit 1.0 at close 85 ->
        # liability 5 -> (1.0 - 5)*100.
        credit = _intrinsic_settlement(_pcs_legs(), close=85.0, entry_net=1.0, is_credit=True)
        assert credit == pytest.approx(-400.0)

    def test_gap_day_fills_every_resting_rung(self) -> None:
        # GTC-faithful semantics (review-corrected registration): a single
        # gap day through BOTH ATR rungs fills both resting orders that day.
        warmup = [100.0 + ((-1) ** i) * 0.5 for i in range(60)]
        post = [100.0, 100.5, 112.0, 112.5]  # one gap through +1.5x AND +2.5x
        closes = warmup + post
        dates = pd.bdate_range(dt.date(2023, 10, 9), periods=len(closes)).date
        bars = pd.DataFrame(
            {
                "trade_date": dates,
                "open": closes,
                "high": [c + 1.0 for c in closes],
                "low": [c - 1.0 for c in closes],
                "close": closes,
            }
        )
        chain = pd.DataFrame(
            {
                "strike": [100.0, 105.0],
                "expirDate": [dates[-1].isoformat()] * 2,
                "callBidPrice": [11.0, 7.0],
                "callAskPrice": [11.2, 7.2],
                "putBidPrice": [1.0, 2.0],
                "putAskPrice": [1.1, 2.1],
            }
        )
        result = price_managed_exits(
            ticker="SPY",
            entry_date=dates[59],
            expiry=dates[-1],
            legs=[
                {"type": "C", "side": "buy", "strike": 100.0},
                {"type": "C", "side": "sell", "strike": 105.0},
            ],
            entry_net=-2.0,
            is_credit=False,
            policy=ExitPolicy(
                rules=(
                    AtrTargetRule(atr_period=14, atr_multiple=1.5, lots=1),
                    AtrTargetRule(atr_period=14, atr_multiple=2.5, lots=1),
                ),
                reference_lots=3,
            ),
            chain_loader=lambda _t, _d: chain,
            underlying_bars=bars,
            cost_model=_COSTS,
            settlement_close=112.5,
        )
        gap_day_exits = [t for t in result.tranches if t.reason == "atr_target"]
        assert len(gap_day_exits) == 2
        assert gap_day_exits[0].exit_date == gap_day_exits[1].exit_date  # same gap day

    def test_warmup_floor_censors_unseasoned_s_rules(self) -> None:
        # Review fix: the primitives seed from bar 1 (min_periods=1) — an
        # entry with fewer pre-entry bars than the policy's LONGEST rule
        # period censors instead of firing off unseasoned EMA/ATR. The floor
        # derives from the operator-set periods (21 here), no invented margin.
        closes = [100.0] * 30  # entry at index 5 -> only 5 pre-entry bars
        dates = pd.bdate_range(dt.date(2024, 1, 1), periods=len(closes)).date
        bars = pd.DataFrame(
            {
                "trade_date": dates,
                "open": closes,
                "high": [c + 1.0 for c in closes],
                "low": [c - 1.0 for c in closes],
                "close": closes,
            }
        )
        result = price_managed_exits(
            ticker="SPY",
            entry_date=dates[5],
            expiry=dates[-1],
            legs=_pcs_legs(),
            entry_net=1.0,
            is_credit=True,
            policy=ExitPolicy(rules=(EmaCrossStopRule(fast_ema=8, slow_ema=21),)),
            chain_loader=lambda _t, _d: None,
            underlying_bars=bars,
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert result.censored is True
        assert "warmup floor" in result.censored_reason

    def test_degenerate_max_profit_censors_instead_of_ignoring_the_stop(self) -> None:
        # Review fix: a debit >= width makes the SIGNED P-rule (incl. a
        # declared stop-loss) unpriceable — censor, never a silent ride to
        # settlement past a registered stop.
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=[
                {"type": "C", "side": "buy", "strike": 100.0},
                {"type": "C", "side": "sell", "strike": 105.0},
            ],
            entry_net=-5.0,  # debit == width -> max profit 0
            is_credit=False,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=-0.5),)),
            chain_loader=_const_chain(0.60, 0.10),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        assert result.censored is True
        assert "max-profit basis" in result.censored_reason


# --- accounting + disclosure ---------------------------------------------------


class TestAccountingAndDisclosure:
    def test_exit_prices_use_b4_mids_plus_exit_leg_costs(self) -> None:
        marks = {dt.date(2024, 1, 3): _chain_for_marks(0.20, 0.05)}
        result = price_managed_exits(
            ticker="SPY",
            entry_date=_ENTRY,
            expiry=_EXPIRY,
            legs=_pcs_legs(),
            entry_net=1.00,
            is_credit=True,
            policy=ExitPolicy(rules=(ProfitTargetRule(fraction=0.80),)),
            chain_loader=_dated_chain(marks),
            underlying_bars=_flat_bars_through_expiry(),
            cost_model=_COSTS,
            settlement_close=100.0,
        )
        tranche = result.tranches[0]
        # Close = buy back the short (mid 0.20, side buy) + sell the long
        # (mid 0.05, side sell): net close cost 0.15; exit legs cost via
        # CostModel at those mids.
        expected_cost = _COSTS.leg_cost(ticker="SPY", price=0.20, side="buy") + _COSTS.leg_cost(
            ticker="SPY", price=0.05, side="sell"
        )
        assert tranche.exit_cost == pytest.approx(expected_cost)
        assert result.eod_marks_disclosure  # PRICED-AT-EOD-MARKS rides every result

    def test_net_managed_totals_sum_tranches_and_settlement(self) -> None:
        bars, dates = _rising_bars_after_entry()
        chain = pd.DataFrame(
            {
                "strike": [100.0, 105.0],
                "expirDate": [dates[-1].isoformat()] * 2,
                "callBidPrice": [3.0, 1.0],
                "callAskPrice": [3.2, 1.2],
                "putBidPrice": [1.0, 2.0],
                "putAskPrice": [1.1, 2.1],
            }
        )
        result = price_managed_exits(
            ticker="SPY",
            entry_date=dates[59],
            expiry=dates[-1],
            legs=[
                {"type": "C", "side": "buy", "strike": 100.0},
                {"type": "C", "side": "sell", "strike": 105.0},
            ],
            entry_net=-2.0,
            is_credit=False,
            policy=ExitPolicy(
                rules=(
                    AtrTargetRule(atr_period=14, atr_multiple=1.5, lots=1),
                    AtrTargetRule(atr_period=14, atr_multiple=2.5, lots=1),
                    EmaCrossStopRule(fast_ema=8, slow_ema=21),
                ),
                reference_lots=3,
            ),
            chain_loader=lambda _t, _d: chain,
            underlying_bars=bars,
            cost_model=_COSTS,
            settlement_close=110.0,
        )
        total = sum(t.pnl_per_spread * t.lots for t in result.tranches)
        total += result.settlement_pnl_per_spread * result.remainder_lots
        assert result.net_managed_total == pytest.approx(total)
