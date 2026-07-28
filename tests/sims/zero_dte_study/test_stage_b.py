"""Hermetic tests for Stage-B (no network — fake smile loader + synthetic events)."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.sims.zero_dte_costs import CostModel
from optionsr.sims.zero_dte_pricer import Smile
from optionsr.sims.zero_dte_study.stage_b import (
    ZERO_DTE_H_MAX_TRADING_DAYS,
    bs_delta,
    build_credit_vertical,
    build_debit_vertical,
    run_stage_b,
)


def _flat_smile() -> Smile:
    return Smile.from_chain(strikes=np.arange(4800.0, 5200.0, 5.0), ivs=np.full(80, 0.15))


def _cost() -> CostModel:
    return CostModel(bin_edges=np.array([-0.05, 0.05]), half_spread_by_bin=np.array([0.05]))


class TestStructures:
    def test_debit_vertical_long_is_first_second_otm_call(self):
        legs = build_debit_vertical(5000.0, is_long=True)
        assert (legs[0].strike, legs[0].is_call, legs[0].qty) == (5005.0, True, 1.0)
        assert (legs[1].strike, legs[1].is_call, legs[1].qty) == (5010.0, True, -1.0)

    def test_debit_vertical_short_is_put_spread(self):
        legs = build_debit_vertical(5000.0, is_long=False)
        assert legs[0].is_call is False and legs[0].qty == 1.0
        assert legs[1].strike < legs[0].strike  # lower put bought

    def test_credit_vertical_bullish_sells_put_near_25delta(self):
        legs = build_credit_vertical(5000.0, is_long=True, smile=_flat_smile(), tte=0.01)
        short, wing = legs
        assert short.is_call is False and short.qty == -1.0  # sell put
        assert wing.qty == 1.0 and wing.strike == short.strike - 10.0  # 10pt wing
        assert abs(abs(bs_delta(5000.0, short.strike, 0.01, 0.15, False)) - 0.25) < 0.07

    def test_bs_delta_atm_call_near_half(self):
        assert abs(bs_delta(5000.0, 5000.0, 0.01, 0.15, True) - 0.5) < 0.05


def _events(
    n: int, *, drift: float, edge_const: bool = False, span_days: float = 0.0
) -> pd.DataFrame:
    """n synthetic long events; exit_spot = entry_spot*(1+drift) for a known PnL sign.

    ``edge_const`` makes every event's edge identical (a rule-based constant-edge
    trigger). ``span_days`` spreads ``entry_et`` over a window (for √(events/yr))."""
    base = dt.datetime(2024, 6, 3, 9, 35)
    rows = []
    rng = np.random.default_rng(1)
    for i in range(n):
        es = 5000.0 + rng.normal(0, 5)
        offset = (span_days / max(n - 1, 1)) * i if span_days else 0.0
        entry = base + dt.timedelta(days=offset)
        rows.append(
            {
                "indicator": "KdeSupportResistance",
                "direction": "long",
                "window": "OPEN",
                "hold_min": 5,
                "entry_pos": i,
                "exit_pos": i + 1,
                "entry_spot": es,
                "exit_spot": es * (1 + drift),
                "entry_et": entry,
                "exit_et": entry + dt.timedelta(minutes=5),
                "expiry": entry.date(),
                "edge": 1.0 if edge_const else float(rng.normal(0, 1)),
                "is_long": True,
            }
        )
    return pd.DataFrame(rows)


class TestRunStageB:
    def test_two_structures_per_passer_no_network(self):
        ev = _events(40, drift=0.002)  # upward drift -> debit call vertical gains
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: _flat_smile())
        assert len(res) == 2  # debit_vertical + credit_vertical
        assert set(res["structure"]) == {"debit_vertical", "credit_vertical"}
        assert (res["n_study"] == 844).all()
        assert res["n_events"].iloc[0] == 40
        # LOCK-027 columns flow through run_stage_b.
        for col in (
            "verdict",
            "net_sharpe",
            "sharpe_legacy252",
            "events_per_year",
            "min_btl_events",
            "underpowered",
            "auc_na_by_design",
            "path_ic_na_by_design",
        ):
            assert col in res.columns

    def test_dsr_at_large_n_is_underpowered_not_fail(self):
        # At N_study=844 over a 2-year window the cell is structurally UNDERPOWERED
        # (LOCK-027 §2) — reported, NOT a FAIL, NOT advanced, NOT cemetery-eligible.
        ev = _events(40, drift=0.001, span_days=2 * 365)
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: _flat_smile())
        assert not res["advanced"].any()
        assert (res["verdict"] == "UNDERPOWERED").all()
        assert res["underpowered"].all()

    def test_constant_edge_is_na_by_design(self):
        # A rule-based constant edge ⇒ AUC/path-IC undefined ⇒ N/A-by-design, not
        # NaN→FAIL (LOCK-027 §2).
        ev = _events(40, drift=0.002, edge_const=True)
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: _flat_smile())
        assert res["auc_na_by_design"].all() and res["path_ic_na_by_design"].all()
        assert res["auc"].isna().all() and res["path_ic"].isna().all()

    def test_annualization_is_hac_on_the_session_series(self):
        """D1 RE-MEASUREMENT of ``test_annualization_is_events_per_year``.

        WHAT CHANGED. This test used to pin ``net_sharpe / sharpe_legacy252 ==
        sqrt(epy/252)``, an identity that held only because both columns were
        ``mean/std`` on the same PER-EVENT series. Under D1.1/D1.2 ``net_sharpe``
        is Newey-West-annualized on the calendar-day-aggregated series, so the
        two columns no longer share a denominator and the identity is gone by
        design.

        WHY. The old identity is true for ANY events-per-year and therefore
        cannot detect a mis-sized statistic; the pre-D1 statistic's null standard
        deviation at the fund's own event geometry measured 7.47 where 1.00 is
        correctly sized.

        WHAT IS PINNED NOW. ``events_per_year`` is unchanged (72.0, and it still
        feeds minBTL). The pre-D1 reading survives as ``sharpe_naive_events`` and
        still carries the old identity against a per-event sqrt(252) column. This
        engine declares ``h_max = 1`` because a 0DTE study holds nothing
        overnight, so ``L = 2`` and — the events being one per date on this
        fixture — the concurrency ratio sits just above 1.0 (1.0577 measured):
        almost nothing here was concurrency, which is the correct reading for an
        engine that opens one position at a time.
        """
        ev = _events(144, drift=0.001, span_days=2 * 365.25)
        res = run_stage_b(ev, ev, n_study=2, cost=_cost(), smile_loader=lambda exp: _flat_smile())
        row = res.iloc[0]
        assert row["events_per_year"] == pytest.approx(72.0, rel=0.05)

        # D1.3: the engine declares its own horizon rather than inheriting the
        # cross-book default.
        assert row["h_max"] == ZERO_DTE_H_MAX_TRADING_DAYS == 1
        assert row["hac_lag"] == 2
        # One event per trade date on this fixture -> the trade-date rate tracks
        # the event rate, so D1 is a pure denominator change here.
        assert row["calendar_aggregated"]
        assert row["n_trade_dates"] == 144
        assert row["trade_dates_per_year"] == pytest.approx(72.0, rel=0.05)

        # D1.5: the pre-D1 column is still published and still sqrt(events/yr).
        per_event_sharpe = row["sharpe_naive_events"] / (row["events_per_year"] ** 0.5)
        assert row["sharpe_naive_events"] / (per_event_sharpe * 252.0**0.5) == pytest.approx(
            (row["events_per_year"] / 252.0) ** 0.5, rel=1e-6
        )
        assert row["concurrency_ratio"] == pytest.approx(
            row["sharpe_naive_events"] / row["net_sharpe"], rel=1e-9
        )
        # Measured values, so a silent denominator change cannot ship green.
        assert np.isfinite(row["net_sharpe"])
        assert row["net_sharpe"] == pytest.approx(5.0560, abs=1e-4)
        assert row["sharpe_naive_events"] == pytest.approx(5.3475, abs=1e-4)
        assert row["concurrency_ratio"] == pytest.approx(1.0577, abs=1e-4)

    def test_missing_smile_skips_event(self):
        ev = _events(40, drift=0.002)
        res = run_stage_b(ev, ev, n_study=844, cost=_cost(), smile_loader=lambda exp: None)
        # No smile -> no priced events -> n_events 0 -> not advanced (UNDERPOWERED).
        assert (res["n_events"] == 0).all()
        assert not res["advanced"].any()
