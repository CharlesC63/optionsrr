"""Hermetic tests for the spread-stress harness (institutional #54).

No I/O, no network, no real data. Synthetic sims drive the ``price_events``
seam without touching a real campaign panel or the deterministic gate's verdict
path. Every Sleeve-A sim (the iron condor included, since the condor cost-model
fix) charges the shared per-leg CostModel schedule, so the harness has ONE
basis: ``per_leg_half_spread``. The retired ``bps_of_credit`` basis described
only the pre-fix condor ``credit * bps`` proxy and was removed with it (every
panel priced on it is void).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

import numpy as np
import pandas as pd
import pytest

from optionsr.agents.research.spread_stress import (
    COST_BASIS_PER_LEG_HALF_SPREAD,
    DEFAULT_SPREAD_MULTS,
    STRUCTURE_COST_BASIS,
    SpreadStressSummary,
    cost_basis_for,
    panel_pricer,
    quoted_legs_for,
    reconcile_per_leg_half_spread,
    render_spread_stress_markdown,
    run_spread_stress,
    scale_spread,
    spread_cost_1x,
)
from optionsr.sleeves._common.sim_helpers import CostModel

_N = 60  # >= STAGE_A_MIN_EVENTS so DSR is defined at every multiplier


def _cost_model() -> CostModel:
    """A self-contained CostModel (no costs.yaml read): mega tier 1.0c, large
    2.5c, mid 5.0c, small 10.0c, so ``half_spread_dollars`` is 1.0 for AAA and
    2.5 otherwise (large_cap is the default tier)."""
    return CostModel(
        commission_per_contract=0.65,
        exchange_fee_per_contract=0.10,
        clearing_fee_per_contract=0.05,
        min_commission_per_order=1.0,
        max_commission_pct_of_premium=1.0,
        sec_section_31_per_dollar_notional=0.0000278,
        orf_per_contract=0.02,
        taf_per_contract=0.0,
        mega_cap_tickers=frozenset({"AAA"}),
        mega_cap_half_spread_cents=1.0,
        large_cap_half_spread_cents=2.5,
        mid_cap_half_spread_cents=5.0,
        small_cap_half_spread_cents=10.0,
    )


def _synthetic_gross() -> tuple[np.ndarray, list[str], list[dt.datetime]]:
    """Deterministic gross PnL with a real spread (so Sharpe/DSR are finite)."""
    rng = np.random.default_rng(7)
    gross = rng.normal(loc=12.0, scale=40.0, size=_N)  # positive-mean edge
    tickers = ["AAA" if i % 2 == 0 else "BBB" for i in range(_N)]
    t0 = dt.datetime(2023, 1, 2)
    times = [t0 + dt.timedelta(days=3 * i) for i in range(_N)]
    return gross, tickers, times


def _synthetic_directional_pricer(structure: str, cost_model: CostModel):
    """A synthetic directional sim behind the ``price_events`` seam: gross is
    invariant to the spread; only ``n_legs`` half-spreads scale with the mult."""
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for(structure)
    spread_1x = np.array([spread_cost_1x(cost_model, t, legs) for t in tickers])

    def _price(mult: float) -> tuple[Sequence[float], Sequence[dt.datetime]]:
        return gross - mult * spread_1x, times

    return _price, gross, spread_1x


def _synthetic_iron_condor_panel(cost_model: CostModel) -> pd.DataFrame:
    """A synthetic per-leg panel mirroring ``iron_condor_sim`` columns since the
    condor cost-model fix: cost_dollars is fee-inclusive per-leg (four entry
    legs), NEVER proportional to the entry credit."""
    rng = np.random.default_rng(11)
    _, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("iron_condor")
    credit = rng.uniform(1.0, 4.0, size=_N)  # positive entry credit, $/contract
    pnl_dollars = rng.normal(loc=8.0, scale=30.0, size=_N)  # gross, cost-free
    # Recorded modeled cost: the per-leg spread base plus a fee remainder the
    # spread stress must NOT scale (commissions/fees are spread-invariant).
    spread = np.array([spread_cost_1x(cost_model, t, legs) for t in tickers])
    cost_dollars = spread + 1.5
    net_pnl = pnl_dollars - cost_dollars
    return pd.DataFrame(
        {
            "ticker": tickers,
            "trade_date": [pd.Timestamp(t) for t in times],
            "entry_credit": credit,
            "pnl_dollars": pnl_dollars,
            "cost_dollars": cost_dollars,
            "net_pnl": net_pnl,
        }
    )


# --- basis / leg maps --------------------------------------------------------
def test_every_structure_uses_the_per_leg_basis() -> None:
    # The condor cost-model fix retired the bps_of_credit basis: every wired
    # structure charges the shared per-leg CostModel schedule.
    assert cost_basis_for("iron_condor") == COST_BASIS_PER_LEG_HALF_SPREAD
    assert cost_basis_for("debit_vertical") == COST_BASIS_PER_LEG_HALF_SPREAD
    assert set(STRUCTURE_COST_BASIS.values()) == {COST_BASIS_PER_LEG_HALF_SPREAD}


def test_quoted_legs_iron_condor_crosses_four_entry_legs() -> None:
    # Four quoted entry legs: short put/call at their bids, long wings at asks.
    assert quoted_legs_for("iron_condor") == 4


def test_quoted_legs_unknown_structure_raises() -> None:
    with pytest.raises(KeyError):
        quoted_legs_for("nonexistent_structure")


def test_cost_basis_unknown_structure_raises() -> None:
    with pytest.raises(KeyError):
        cost_basis_for("nonexistent_structure")


# --- scale_spread ------------------------------------------------------------
def test_scale_spread_scales_only_half_spread_fields() -> None:
    cm = _cost_model()
    scaled = scale_spread(cm, 0.5)
    assert scaled.mega_cap_half_spread_cents == pytest.approx(0.5)
    assert scaled.large_cap_half_spread_cents == pytest.approx(1.25)
    assert scaled.mid_cap_half_spread_cents == pytest.approx(2.5)
    assert scaled.small_cap_half_spread_cents == pytest.approx(5.0)
    # every non-spread field is untouched
    assert scaled.commission_per_contract == cm.commission_per_contract
    assert scaled.exchange_fee_per_contract == cm.exchange_fee_per_contract
    assert scaled.orf_per_contract == cm.orf_per_contract
    assert scaled.sec_section_31_per_dollar_notional == cm.sec_section_31_per_dollar_notional
    assert scaled.mega_cap_tickers == cm.mega_cap_tickers
    assert scaled.default_tier == cm.default_tier


def test_scale_spread_rejects_negative() -> None:
    with pytest.raises(ValueError):
        scale_spread(_cost_model(), -0.1)


def test_scale_spread_1x_is_identity_on_spread() -> None:
    cm = _cost_model()
    scaled = scale_spread(cm, 1.0)
    assert scaled.half_spread_dollars("AAA") == cm.half_spread_dollars("AAA")
    assert scaled.half_spread_dollars("BBB") == cm.half_spread_dollars("BBB")


# --- run_spread_stress on a synthetic directional sim (per_leg_half_spread) ---
def test_default_grid_and_shape() -> None:
    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_directional_pricer("debit_vertical", cm)
    summary = run_spread_stress(
        pricer,
        structure="debit_vertical",
        n_legs=2,
        n_study=1,
        cost_basis=COST_BASIS_PER_LEG_HALF_SPREAD,
    )
    assert isinstance(summary, SpreadStressSummary)
    assert tuple(r.spread_mult for r in summary.rows) == DEFAULT_SPREAD_MULTS
    assert all(r.n_events == _N for r in summary.rows)
    assert summary.n_legs == 2
    assert summary.cost_basis == COST_BASIS_PER_LEG_HALF_SPREAD


def test_tighter_spread_improves_metrics_monotonically() -> None:
    # A positive-mean edge: tighter fills (smaller multiplier) pay less spread, so
    # mean net-PnL, net Sharpe and DSR must all improve monotonically as m falls.
    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_directional_pricer("debit_vertical", cm)
    summary = run_spread_stress(
        pricer,
        structure="debit_vertical",
        n_legs=2,
        n_study=1,
        spread_mults=(1.0, 0.75, 0.50),
    )
    means = [r.mean_net_pnl for r in summary.rows]
    sharpes = [r.net_sharpe for r in summary.rows]
    dsrs = [r.dsr for r in summary.rows]
    # rows are ordered 1.0 -> 0.75 -> 0.50, so each metric strictly increases
    assert means[0] < means[1] < means[2]
    assert sharpes[0] < sharpes[1] < sharpes[2]
    assert dsrs[0] < dsrs[1] < dsrs[2]
    assert all(np.isfinite(v) for v in means + sharpes + dsrs)


def test_reprice_delta_matches_closed_form() -> None:
    # net(m) - net(1.0) == (1 - m) * n_legs * half_spread(ticker), per event.
    cm = _cost_model()
    pricer, gross, spread_1x = _synthetic_directional_pricer("debit_vertical", cm)
    net_1x, _ = pricer(1.0)
    net_half, _ = pricer(0.5)
    np.testing.assert_allclose(np.asarray(net_1x), gross - spread_1x)
    np.testing.assert_allclose(np.asarray(net_half) - np.asarray(net_1x), 0.5 * spread_1x)


def test_metrics_match_gate_at_1x() -> None:
    # Report-only faithfulness: the 1.0x row equals stage_b_gate on the same
    # series (we reuse the gate's own metric definitions, never its verdict).
    from optionsr.lib.afml.gates import stage_b_gate

    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_directional_pricer("debit_vertical", cm)
    summary = run_spread_stress(pricer, structure="debit_vertical", n_legs=2, n_study=3)
    net_1x, times = pricer(1.0)
    arr = np.asarray(net_1x, dtype=float)
    res = stage_b_gate(net_pnls=arr, edges=np.zeros(arr.size), event_times=list(times), n_study=3)
    row = summary.rows[0]
    assert row.spread_mult == 1.0
    assert row.mean_net_pnl == pytest.approx(res.mean_pnl)
    assert row.net_sharpe == pytest.approx(res.net_sharpe, nan_ok=True)
    assert row.dsr == pytest.approx(res.dsr, nan_ok=True)


# --- panel pricer, per_leg_half_spread (read-only) ---------------------------
def test_panel_pricer_half_spread_1x_reproduces_baseline() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("debit_vertical")
    base_net = gross - np.array([spread_cost_1x(cm, t, legs) for t in tickers])
    panel = pd.DataFrame(
        {"ticker": tickers, "trade_date": [pd.Timestamp(t) for t in times], "net_pnl": base_net}
    )
    original = panel.copy(deep=True)
    pricer = panel_pricer(panel, structure="debit_vertical", cost_model=cm)
    net_1x, _ = pricer(1.0)
    np.testing.assert_allclose(np.asarray(net_1x), base_net)
    # panel is never mutated
    pd.testing.assert_frame_equal(panel, original)


def test_panel_pricer_half_spread_tighter_adds_back_spread() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("debit_vertical")
    spread_1x = np.array([spread_cost_1x(cm, t, legs) for t in tickers])
    base_net = gross - spread_1x
    panel = pd.DataFrame(
        {"ticker": tickers, "trade_date": [pd.Timestamp(t) for t in times], "net_pnl": base_net}
    )
    pricer = panel_pricer(panel, structure="debit_vertical", cost_model=cm)
    net_half, _ = pricer(0.5)
    np.testing.assert_allclose(np.asarray(net_half) - base_net, 0.5 * spread_1x)


# --- panel pricer, iron_condor (four per-leg entry legs; read-only) ----------
def test_panel_pricer_condor_1x_reproduces_baseline_read_only() -> None:
    cm = _cost_model()
    panel = _synthetic_iron_condor_panel(cm)
    original = panel.copy(deep=True)
    pricer = panel_pricer(panel, structure="iron_condor", cost_model=cm)
    net_1x, _ = pricer(1.0)
    np.testing.assert_allclose(np.asarray(net_1x), panel["net_pnl"].to_numpy())
    pd.testing.assert_frame_equal(panel, original)  # never mutated


def test_panel_pricer_condor_scales_four_half_spreads_not_fees() -> None:
    # Since the condor cost-model fix the condor is per-leg like every other
    # structure: the add-back at m<1 is a fraction of FOUR half-spreads, never
    # of the fee-inclusive recorded cost_dollars (commissions/fees are
    # spread-invariant), and never of the entry credit.
    cm = _cost_model()
    panel = _synthetic_iron_condor_panel(cm)
    legs = quoted_legs_for("iron_condor")
    spread_1x = np.array(
        [spread_cost_1x(cm, t, legs) for t in panel["ticker"].astype(str)], dtype=float
    )
    pricer = panel_pricer(panel, structure="iron_condor", cost_model=cm)
    net_half, _ = pricer(0.5)
    add_back = np.asarray(net_half) - panel["net_pnl"].to_numpy()
    np.testing.assert_allclose(add_back, 0.5 * spread_1x)
    # NOT the whole recorded cost (the fee remainder must not be credited back)
    assert not np.allclose(add_back, 0.5 * panel["cost_dollars"].to_numpy())
    # NOT proportional to credit (the retired bps_of_credit shape)
    assert not np.allclose(add_back, 0.5 * panel["entry_credit"].to_numpy())


def test_reconcile_half_spread_passes_on_a_condor_panel() -> None:
    # The condor panel's four-half-spread stress base sits within its recorded
    # fee-inclusive cost (the non-vacuous basis self-check for condor panels).
    cm = _cost_model()
    panel = _synthetic_iron_condor_panel(cm)
    excess = reconcile_per_leg_half_spread(
        panel, cost_model=cm, n_legs=quoted_legs_for("iron_condor")
    )
    assert excess <= 0.0


# --- non-vacuous basis reconciliation ----------------------------------------
def test_reconcile_half_spread_passes_when_within_cost() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("debit_vertical")
    stress = np.array([spread_cost_1x(cm, t, legs) for t in tickers])
    panel = pd.DataFrame(
        {
            "ticker": tickers,
            "trade_date": [pd.Timestamp(t) for t in times],
            "cost_dollars": stress + 1.0,  # total cost exceeds the spread base
            "net_pnl": gross - (stress + 1.0),
        }
    )
    excess = reconcile_per_leg_half_spread(panel, cost_model=cm, n_legs=legs)
    assert excess <= 0.0


def test_reconcile_half_spread_fails_when_stress_exceeds_cost() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("debit_vertical")
    stress = np.array([spread_cost_1x(cm, t, legs) for t in tickers])
    panel = pd.DataFrame(
        {
            "ticker": tickers,
            "trade_date": [pd.Timestamp(t) for t in times],
            "cost_dollars": stress * 0.5,  # total cost SMALLER than the spread base
            "net_pnl": gross,
        }
    )
    with pytest.raises(ValueError, match="exceeds recorded cost"):
        reconcile_per_leg_half_spread(panel, cost_model=cm, n_legs=legs)


def test_reconcile_half_spread_skips_without_cost_column() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    panel = pd.DataFrame(
        {"ticker": tickers, "trade_date": [pd.Timestamp(t) for t in times], "net_pnl": gross}
    )
    result = reconcile_per_leg_half_spread(panel, cost_model=cm, n_legs=2)
    assert np.isnan(result)


# --- rendering ---------------------------------------------------------------
def test_render_markdown_shape_condor() -> None:
    cm = _cost_model()
    panel = _synthetic_iron_condor_panel(cm)
    pricer = panel_pricer(panel, structure="iron_condor", cost_model=cm)
    summary = run_spread_stress(
        pricer,
        structure="iron_condor",
        n_legs=quoted_legs_for("iron_condor"),
        n_study=1,
        cost_basis=COST_BASIS_PER_LEG_HALF_SPREAD,
    )
    lines = render_spread_stress_markdown(summary)
    assert lines[0] == "### 5.7 Spread stress (report-only)"
    assert "| spread_mult | n_events | mean_net_pnl | net_sharpe | dsr |" in lines
    assert sum(line.startswith("| 1.00 ") for line in lines) == 1
    joined = "\n".join(lines)
    assert "REPORT-ONLY" in joined
    # footer describes the single per-leg basis with the condor's 4 quoted legs
    assert "half-spread" in joined
    assert "4 quoted legs" in joined


def test_render_markdown_shape_half_spread() -> None:
    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_directional_pricer("debit_vertical", cm)
    summary = run_spread_stress(
        pricer,
        structure="debit_vertical",
        n_legs=2,
        n_study=1,
        cost_basis=COST_BASIS_PER_LEG_HALF_SPREAD,
    )
    joined = "\n".join(render_spread_stress_markdown(summary))
    assert "half-spread" in joined
    assert "REPORT-ONLY" in joined


def test_render_empty_summary_is_blank() -> None:
    empty = SpreadStressSummary(rows=(), structure="iron_condor", n_legs=4, n_study=1)
    assert render_spread_stress_markdown(empty) == []
