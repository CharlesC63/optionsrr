"""Hermetic tests for the spread-stress harness (institutional #54).

No I/O, no network, no real data: a synthetic sim (a deterministic gross-PnL +
per-leg spread cost model) drives the ``price_events`` seam so the re-price math,
the metric monotonicity, and the report-only boundary are all exercised without
touching a real campaign panel or the deterministic gate's verdict path.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

import numpy as np
import pandas as pd
import pytest

from optionsr.agents.research.spread_stress import (
    DEFAULT_SPREAD_MULTS,
    SpreadStressSummary,
    panel_pricer,
    quoted_legs_for,
    render_spread_stress_markdown,
    run_spread_stress,
    scale_spread,
    spread_cost_1x,
)
from optionsr.sleeves._common.sim_helpers import CostModel

_N = 60  # >= STAGE_A_MIN_EVENTS so DSR is defined at every multiplier


def _cost_model() -> CostModel:
    """A self-contained CostModel (no costs.yaml read): mega tier 1.0c, large
    2.5c, mid 5.0c, so ``half_spread_dollars`` is 1.0 for AAA and 2.5 otherwise."""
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
    )


def _synthetic_gross() -> tuple[np.ndarray, list[str], list[dt.datetime]]:
    """Deterministic gross PnL with a real spread (so Sharpe/DSR are finite)."""
    rng = np.random.default_rng(7)
    gross = rng.normal(loc=12.0, scale=40.0, size=_N)  # positive-mean edge
    tickers = ["AAA" if i % 2 == 0 else "BBB" for i in range(_N)]
    t0 = dt.datetime(2023, 1, 2)
    times = [t0 + dt.timedelta(days=3 * i) for i in range(_N)]
    return gross, tickers, times


def _synthetic_pricer(structure: str, cost_model: CostModel):
    """A synthetic sim behind the ``price_events`` seam: gross is invariant to the
    spread; only ``n_legs`` half-spreads scale with the multiplier."""
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for(structure)
    spread_1x = np.array([spread_cost_1x(cost_model, t, legs) for t in tickers])

    def _price(mult: float) -> tuple[Sequence[float], Sequence[dt.datetime]]:
        return gross - mult * spread_1x, times

    return _price, gross, spread_1x


# --- scale_spread ------------------------------------------------------------
def test_scale_spread_scales_only_half_spread_fields() -> None:
    cm = _cost_model()
    scaled = scale_spread(cm, 0.5)
    assert scaled.mega_cap_half_spread_cents == pytest.approx(0.5)
    assert scaled.large_cap_half_spread_cents == pytest.approx(1.25)
    assert scaled.mid_cap_half_spread_cents == pytest.approx(2.5)
    # every non-spread field is untouched
    assert scaled.commission_per_contract == cm.commission_per_contract
    assert scaled.exchange_fee_per_contract == cm.exchange_fee_per_contract
    assert scaled.orf_per_contract == cm.orf_per_contract
    assert scaled.sec_section_31_per_dollar_notional == cm.sec_section_31_per_dollar_notional
    assert scaled.mega_cap_tickers == cm.mega_cap_tickers


def test_scale_spread_rejects_negative() -> None:
    with pytest.raises(ValueError):
        scale_spread(_cost_model(), -0.1)


def test_scale_spread_1x_is_identity_on_spread() -> None:
    cm = _cost_model()
    scaled = scale_spread(cm, 1.0)
    assert scaled.half_spread_dollars("AAA") == cm.half_spread_dollars("AAA")
    assert scaled.half_spread_dollars("BBB") == cm.half_spread_dollars("BBB")


# --- run_spread_stress on a synthetic sim ------------------------------------
def test_default_grid_and_shape() -> None:
    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_pricer("iron_condor", cm)
    summary = run_spread_stress(pricer, structure="iron_condor", n_legs=4, n_study=1)
    assert isinstance(summary, SpreadStressSummary)
    assert tuple(r.spread_mult for r in summary.rows) == DEFAULT_SPREAD_MULTS
    assert all(r.n_events == _N for r in summary.rows)
    assert summary.n_legs == 4


def test_tighter_spread_improves_metrics_monotonically() -> None:
    # A positive-mean edge: tighter fills (smaller multiplier) pay less spread, so
    # mean net-PnL, net Sharpe and DSR must all improve monotonically as m falls.
    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_pricer("iron_condor", cm)
    summary = run_spread_stress(
        pricer,
        structure="iron_condor",
        n_legs=4,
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
    pricer, gross, spread_1x = _synthetic_pricer("debit_vertical", cm)
    net_1x, _ = pricer(1.0)
    net_half, _ = pricer(0.5)
    np.testing.assert_allclose(np.asarray(net_1x), gross - spread_1x)
    np.testing.assert_allclose(np.asarray(net_half) - np.asarray(net_1x), 0.5 * spread_1x)


def test_metrics_match_gate_at_1x() -> None:
    # Report-only faithfulness: the 1.0x row equals stage_b_gate on the same
    # series (we reuse the gate's own metric definitions, never its verdict).
    from optionsr.lib.afml.gates import stage_b_gate

    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_pricer("iron_condor", cm)
    summary = run_spread_stress(pricer, structure="iron_condor", n_legs=4, n_study=3)
    net_1x, times = pricer(1.0)
    arr = np.asarray(net_1x, dtype=float)
    res = stage_b_gate(net_pnls=arr, edges=np.zeros(arr.size), event_times=list(times), n_study=3)
    row = summary.rows[0]
    assert row.spread_mult == 1.0
    assert row.mean_net_pnl == pytest.approx(res.mean_pnl)
    assert row.net_sharpe == pytest.approx(res.net_sharpe, nan_ok=True)
    assert row.dsr == pytest.approx(res.dsr, nan_ok=True)


# --- panel pricer (read-only) ------------------------------------------------
def test_panel_pricer_1x_reproduces_baseline() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("iron_condor")
    base_net = gross - np.array([spread_cost_1x(cm, t, legs) for t in tickers])
    panel = pd.DataFrame(
        {"ticker": tickers, "trade_date": [pd.Timestamp(t) for t in times], "net_pnl": base_net}
    )
    original = panel.copy(deep=True)
    pricer = panel_pricer(panel, structure="iron_condor", cost_model=cm)
    net_1x, _ = pricer(1.0)
    np.testing.assert_allclose(np.asarray(net_1x), base_net)
    # panel is never mutated
    pd.testing.assert_frame_equal(panel, original)


def test_panel_pricer_tighter_adds_back_spread() -> None:
    cm = _cost_model()
    gross, tickers, times = _synthetic_gross()
    legs = quoted_legs_for("iron_condor")
    spread_1x = np.array([spread_cost_1x(cm, t, legs) for t in tickers])
    base_net = gross - spread_1x
    panel = pd.DataFrame(
        {"ticker": tickers, "trade_date": [pd.Timestamp(t) for t in times], "net_pnl": base_net}
    )
    pricer = panel_pricer(panel, structure="iron_condor", cost_model=cm)
    net_half, _ = pricer(0.5)
    np.testing.assert_allclose(np.asarray(net_half) - base_net, 0.5 * spread_1x)


# --- rendering ---------------------------------------------------------------
def test_render_markdown_shape() -> None:
    cm = _cost_model()
    pricer, _gross, _s1x = _synthetic_pricer("iron_condor", cm)
    summary = run_spread_stress(pricer, structure="iron_condor", n_legs=4, n_study=1)
    lines = render_spread_stress_markdown(summary)
    assert lines[0] == "### 5.7 Spread stress (report-only)"
    assert "| spread_mult | n_events | mean_net_pnl | net_sharpe | dsr |" in lines
    assert sum(line.startswith("| 1.00 ") for line in lines) == 1
    assert "REPORT-ONLY" in "\n".join(lines)


def test_render_empty_summary_is_blank() -> None:
    empty = SpreadStressSummary(rows=(), structure="iron_condor", n_legs=4, n_study=1)
    assert render_spread_stress_markdown(empty) == []


def test_quoted_legs_unknown_structure_raises() -> None:
    with pytest.raises(KeyError):
        quoted_legs_for("nonexistent_structure")
