"""Hermetic tests for R5 payoff-transport (injected loaders/sims, no network).

Covers the delta-hedged CONTROL (exact gain, R9 t+1 shift, R-8 skip), the
end-to-end TransportReport + 1.0x identity, the survival descriptor labels, and
the report-only (no mutation) default.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime

import numpy as np
import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner, _next_weekday
from optionsr.agents.research.payoff_transport import (
    ATTENUATED,
    DOES_NOT_TRANSPORT,
    INCONCLUSIVE,
    SURVIVES,
    BaselineSummary,
    PayoffTransportSpec,
    TransportReport,
    TransportRow,
    delta_hedged_baseline,
    load_payoff_transport_config,
    render_transport_markdown,
    run_payoff_transport,
    survival_descriptor,
)
from optionsr.agents.research.types import Hypothesis
from optionsr.lib.afml.gates import stage_b_gate
from optionsr.sleeves._common.sim_helpers import CostModel

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)
_CFG = {"survival": {"attenuation_sharpe_ratio": 0.5}, "binding": False}


def _cost_model() -> CostModel:
    """A self-contained CostModel (no costs.yaml read) for the hermetic
    spread-stress leg — the same fixture shape test_spread_stress.py uses."""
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


def _chain(*, strike: float, call_delta: float, expiry: dt.date, dte: int) -> pd.DataFrame:
    """One-strike synthetic entry chain (ORATS call-delta convention)."""
    return pd.DataFrame(
        {
            "strike": [strike],
            "delta": [call_delta],
            "expirDate": [pd.Timestamp(expiry)],
            "dte": [dte],
            "callBidPrice": [4.0],
            "callAskPrice": [6.0],
            "putBidPrice": [2.0],
            "putAskPrice": [4.0],
        }
    )


# --------------------------------------------------------------------------- #
# 1. exact gain + ZERO cost
# --------------------------------------------------------------------------- #
def test_delta_hedged_gain_exact_and_zero_cost() -> None:
    signal = dt.date(2023, 2, 1)  # Wednesday
    entry = _next_weekday(signal, 1)  # Thursday 2023-02-02
    expiry = entry + dt.timedelta(days=30)

    def chain_loader(ticker: str, on: dt.date) -> pd.DataFrame | None:
        if ticker == "SPY" and on == entry:
            return _chain(strike=100.0, call_delta=0.60, expiry=expiry, dte=30)
        return None

    spots = {entry: 100.0, expiry: 112.0}

    def underlying_loader(ticker: str, on: dt.date) -> float | None:
        return spots.get(on)

    events = pd.DataFrame({"ticker": ["SPY"], "trade_date": [signal]})
    gains, times = delta_hedged_baseline(events, chain_loader, underlying_loader)

    # net_delta = 0.60 + (0.60-1) = 0.20; straddle_mid = 5 + 3 = 8; intrinsic =
    # |112-100| = 12; gain/share = (12-8) - 0.20*(112-100) = 1.6; *100 = 160.0.
    assert len(gains) == 1
    assert gains[0] == pytest.approx(160.0)  # exact — no transaction cost charged
    assert times[0].date() == signal  # keyed on the SIGNAL date


# --------------------------------------------------------------------------- #
# 2. R9 t+1 entry shift (same as the runner)
# --------------------------------------------------------------------------- #
def test_baseline_applies_r9_t_plus_1_entry() -> None:
    signal = dt.date(2023, 2, 1)
    entry = _next_weekday(signal, 1)
    expiry = entry + dt.timedelta(days=30)
    seen: list[dt.date] = []

    def chain_loader(ticker: str, on: dt.date) -> pd.DataFrame | None:
        seen.append(on)
        # Return the chain ONLY at the t+1 entry; a wrong (t+0) entry -> skip.
        if on == entry:
            return _chain(strike=100.0, call_delta=0.50, expiry=expiry, dte=30)
        return None

    def underlying_loader(ticker: str, on: dt.date) -> float | None:
        return 100.0

    events = pd.DataFrame({"ticker": ["SPY"], "trade_date": [signal]})
    gains, _ = delta_hedged_baseline(events, chain_loader, underlying_loader)
    assert len(gains) == 1  # entered at t+1, chain found
    assert entry in seen and signal not in seen  # chain read at t+1, never at t


# --------------------------------------------------------------------------- #
# 3. missing chain / settlement -> R-8 skip (excluded, not stale-marked)
# --------------------------------------------------------------------------- #
def test_missing_chain_excluded_as_skip() -> None:
    events = pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2023, 2, 1)]})
    gains, times = delta_hedged_baseline(events, lambda _t, _d: None, lambda _t, _d: 100.0)
    assert gains == [] and times == []  # excluded, not carried at a stale mark


def test_missing_settlement_excluded_as_skip() -> None:
    signal = dt.date(2023, 2, 1)
    entry = _next_weekday(signal, 1)
    expiry = entry + dt.timedelta(days=30)

    def chain_loader(ticker: str, on: dt.date) -> pd.DataFrame | None:
        if on == entry:
            return _chain(strike=100.0, call_delta=0.50, expiry=expiry, dte=30)
        return None

    # Underlying present at entry, MISSING at expiry -> missing_settlement skip.
    def underlying_loader(ticker: str, on: dt.date) -> float | None:
        return 100.0 if on == entry else None

    events = pd.DataFrame({"ticker": ["SPY"], "trade_date": [signal]})
    gains, _ = delta_hedged_baseline(events, chain_loader, underlying_loader)
    assert gains == []


# --------------------------------------------------------------------------- #
# 4. end-to-end run_payoff_transport + 1.0x identity
# --------------------------------------------------------------------------- #
def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if ticker != "SPY" or dataset != "underlying_features":
        return pd.DataFrame(columns=["trade_date", "idio_vol_21d"])
    rows = [("2023-02-01", 0.9), ("2023-03-01", 0.8), ("2023-04-01", 0.85)]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "idio_vol_21d": [r[1] for r in rows]})


def _fake_ic_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Emit the iron-condor PNL_COLUMNS the transport panel consumes (the
    fee-inclusive per-leg ``cost_dollars`` the fixed sim records)."""
    n = len(triggers)
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["entry_credit"] = [1.5] * n
    pnl["cost_dollars"] = [7.5] * n
    pnl["net_pnl"] = [40.0 if i % 2 == 0 else -20.0 for i in range(n)]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _chain_loader_any(ticker: str, on: dt.date) -> pd.DataFrame | None:
    if ticker != "SPY":
        return None
    return _chain(strike=100.0, call_delta=0.55, expiry=on + dt.timedelta(days=30), dte=30)


def _underlying_any(ticker: str, on: dt.date) -> float | None:
    return 105.0


def _make_runner() -> EdgeCampaignRunner:
    return EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=_chain_loader_any,
        underlying_loader=_underlying_any,
        ic_sim=_fake_ic_sim,
        binom_test=lambda _k, _n, _p: 0.04,
    )


def _hyp(spec: PayoffTransportSpec) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-R5",
        sleeve_id="R5",
        edge_id=spec.edge_id,
        mechanism="idiosyncratic vol predicts delta-hedged option returns (Cao-Han 2013)",
        as_of=_NOW,
        params=spec.hypothesis_params(),
    )


def test_run_payoff_transport_end_to_end_and_identity() -> None:
    cfg = load_payoff_transport_config()
    # Explicit universe REQUIRED (LOCK-035 am-003 §4.1); "SPY" is a synthetic
    # fixture symbol here, not the production factor ticker.
    spec = PayoffTransportSpec.from_config(
        "R5-idio-vol-transport", cfg, trigger_threshold=0.5, universe=("SPY",)
    )
    runner = _make_runner()
    report = run_payoff_transport(
        spec,
        runner,
        hypothesis=_hyp(spec),
        chain_loader=_chain_loader_any,
        underlying_loader=_underlying_any,
        cfg=cfg,
        cost_model=_cost_model(),
    )

    assert isinstance(report, TransportReport)
    assert report.structure == "iron_condor"
    assert report.cost_basis == "per_leg_half_spread"
    # transport ladder populated at 1.0/0.75/0.50
    assert [round(r.spread_mult, 2) for r in report.transport_rows] == [1.0, 0.75, 0.5]
    # baseline ran on the SAME 3 surviving events.
    assert report.baseline.n_events == 3
    assert report.baseline.zero_cost is True

    # 1.0x identity: the full-cost transport row equals stage_b_gate on the raw
    # panel net_pnl (panel_pricer at m=1.0 reproduces the panel exactly).
    panel, _ = runner.price_discovery_panel(_hyp(spec))
    net = panel["net_pnl"].to_numpy(dtype=float)
    times = [
        dt.datetime(pd.Timestamp(t).year, pd.Timestamp(t).month, pd.Timestamp(t).day, tzinfo=UTC)
        for t in panel["trade_date"]
    ]
    direct = stage_b_gate(net_pnls=net, edges=np.zeros(net.size), event_times=times, n_study=1)
    row = report.full_cost_row()
    assert row is not None
    assert row.n_events == direct.n_events
    np.testing.assert_allclose(row.net_sharpe, direct.net_sharpe, rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(row.mean_net_pnl, direct.mean_pnl, rtol=1e-9, atol=1e-12)


def test_baseline_and_transport_run_on_identical_event_frame() -> None:
    cfg = load_payoff_transport_config()
    # Explicit universe REQUIRED (LOCK-035 am-003 §4.1); "SPY" is a synthetic
    # fixture symbol here, not the production factor ticker.
    spec = PayoffTransportSpec.from_config(
        "R5-idio-vol-transport", cfg, trigger_threshold=0.5, universe=("SPY",)
    )
    runner = _make_runner()
    panel, _ = runner.price_discovery_panel(_hyp(spec))
    panel_events = sorted(
        (str(t).upper(), pd.Timestamp(d).date())
        for t, d in zip(panel["ticker"], panel["trade_date"], strict=True)
    )
    # baseline candidate frame is panel[["ticker","trade_date"]] -> same set.
    report = run_payoff_transport(
        spec,
        runner,
        hypothesis=_hyp(spec),
        chain_loader=_chain_loader_any,
        underlying_loader=_underlying_any,
        cfg=cfg,
        cost_model=_cost_model(),
    )
    assert report.baseline.n_events == len(panel_events)


# --------------------------------------------------------------------------- #
# 5. survival descriptor labels
# --------------------------------------------------------------------------- #
def _report(
    *, base_mean: float, base_sharpe: float, t_mean: float, t_sharpe: float
) -> TransportReport:
    return TransportReport(
        anchor="underlying_features.idio_vol_21d > 0.5",
        structure="iron_condor",
        cost_basis="per_leg_half_spread",
        n_study=1,
        baseline=BaselineSummary(
            n_events=50, mean_return=base_mean, net_sharpe=base_sharpe, dsr=0.9
        ),
        transport_rows=(
            TransportRow(1.0, 50, t_mean, t_sharpe, 0.9),
            TransportRow(0.75, 50, t_mean, t_sharpe, 0.9),
        ),
    )


def test_survival_descriptor_sign_flip() -> None:
    r = _report(base_mean=5.0, base_sharpe=1.2, t_mean=-3.0, t_sharpe=-0.9)
    assert survival_descriptor(r, _CFG) == DOES_NOT_TRANSPORT


def test_survival_descriptor_survives() -> None:
    r = _report(base_mean=5.0, base_sharpe=1.2, t_mean=4.0, t_sharpe=1.0)
    assert survival_descriptor(r, _CFG) == SURVIVES


def test_survival_descriptor_attenuated() -> None:
    # same sign but net-Sharpe collapses below 0.5 * baseline (1.2 -> < 0.6).
    r = _report(base_mean=5.0, base_sharpe=1.2, t_mean=1.0, t_sharpe=0.3)
    assert survival_descriptor(r, _CFG) == ATTENUATED


# --------------------------------------------------------------------------- #
# 5b. LOCK-035 am-003 §3 — an empty panel is a DATA fact, not a negative result
# --------------------------------------------------------------------------- #
def _empty_report() -> TransportReport:
    return TransportReport(
        anchor="underlying_features.idio_vol_21d > 0.5",
        structure="iron_condor",
        cost_basis="per_leg_half_spread",
        n_study=1,
        baseline=BaselineSummary(n_events=0, mean_return=0.0, net_sharpe=0.0, dsr=float("nan")),
        transport_rows=(),
    )


def test_empty_panel_is_inconclusive_not_does_not_transport() -> None:
    assert survival_descriptor(_empty_report(), _CFG) == INCONCLUSIVE


def test_min_events_floor_is_inconclusive() -> None:
    r = _report(base_mean=5.0, base_sharpe=1.2, t_mean=4.0, t_sharpe=1.0)  # 50 events
    assert survival_descriptor(r, {**_CFG, "survival": {"min_events": 100}}) == INCONCLUSIVE
    # min_events 0 (the shipped no-op default) preserves the pre-amendment label.
    assert survival_descriptor(r, _CFG) == SURVIVES


def test_empty_report_renders_inconclusive_banner_not_empty_list() -> None:
    md = render_transport_markdown(_empty_report(), _CFG)
    assert md, "an empty report must be VISIBLE in the Board packet, not silently absent"
    assert any(INCONCLUSIVE in line for line in md)
    assert any("NON-BINDING" in line for line in md)


def test_spec_rejects_an_empty_universe() -> None:
    with pytest.raises(ValueError, match="universe"):
        PayoffTransportSpec(edge_id="R5-idio-vol-transport", trigger_threshold=0.5)
    # a universe_policy alone is sufficient
    assert (
        PayoffTransportSpec(
            edge_id="R5-idio-vol-transport", trigger_threshold=0.5, universe_policy="liquid_chain"
        ).universe
        == ()
    )


# --------------------------------------------------------------------------- #
# 6. report-only default: descriptor returned, nothing mutated
# --------------------------------------------------------------------------- #
def test_default_is_report_only_non_binding() -> None:
    cfg = load_payoff_transport_config()
    assert cfg["report_only"] is True
    assert cfg["binding"] is False
    # Explicit universe REQUIRED (LOCK-035 am-003 §4.1); "SPY" is a synthetic
    # fixture symbol here, not the production factor ticker.
    spec = PayoffTransportSpec.from_config(
        "R5-idio-vol-transport", cfg, trigger_threshold=0.5, universe=("SPY",)
    )
    runner = _make_runner()
    report = run_payoff_transport(
        spec,
        runner,
        hypothesis=_hyp(spec),
        chain_loader=_chain_loader_any,
        underlying_loader=_underlying_any,
        cfg=cfg,
        cost_model=_cost_model(),
    )
    # descriptor is inert text; report.binding follows the config default (False).
    label = survival_descriptor(report, cfg)
    assert label in {SURVIVES, ATTENUATED, DOES_NOT_TRANSPORT, INCONCLUSIVE}
    # This fixture prices real events, so it must NOT be the empty-panel label.
    assert label != INCONCLUSIVE
    assert report.binding is False
    md = render_transport_markdown(report, cfg)
    assert any("REPORT-ONLY" in line for line in md)
    assert any("NON-BINDING" in line for line in md)
