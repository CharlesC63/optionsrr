"""Dispatch-table parity + end-to-end campaign routing for PR-SIM-01.

(1) ``_SIM_DISPATCH`` and ``_STRUCTURES_WITH_ENGINE`` stay in lock-step and every
default-factory attribute resolves to a callable sim — catches future drift where
a structure is added to one but not the other. (2) Each of the five new
structures runs a full campaign end-to-end through the real dispatch + real sims
(only the lake/chain/underlying loaders are faked) and reaches a priced ``ok``
result, never ``blocked_on_engine``.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import re
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research import campaign_runner as campaign_runner_module
from optionsr.agents.research.campaign_runner import (
    _SIM_DISPATCH,
    _STRUCTURES_WITH_ENGINE,
    EdgeCampaignRunner,
    HMaxPreregDivergenceError,
)
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.loop import _pre_registered_gate_parameters
from optionsr.agents.research.types import Hypothesis
from optionsr.lib.afml.gates import DEFAULT_H_MAX_TRADING_DAYS, resolve_hac_bandwidth

NEW_STRUCTURES = [
    "long_call",
    "long_put",
    "put_debit_vertical",
    "call_credit_vertical",
    "put_credit_vertical",
]


def test_dispatch_and_engine_set_match() -> None:
    assert _STRUCTURES_WITH_ENGINE == frozenset(_SIM_DISPATCH)
    # The seven wired structures: the original two + the five PR-SIM-01 additions.
    assert set(_SIM_DISPATCH) == {"iron_condor", "debit_vertical", *NEW_STRUCTURES}


def test_every_default_factory_resolves_to_a_callable() -> None:
    runner = EdgeCampaignRunner(
        discovery_window=(dt.date(2023, 1, 1), dt.date(2023, 6, 30)),
        oos_window=(dt.date(2023, 7, 1), dt.date(2023, 12, 31)),
    )
    for structure, (override_attr, default_attr) in _SIM_DISPATCH.items():
        assert hasattr(runner, override_attr), f"{structure} override attr missing"
        assert getattr(runner, override_attr) is None  # not injected by default
        factory = getattr(runner, default_attr)
        sim = factory()
        assert callable(sim), f"{structure} default factory did not return a callable"


# --- end-to-end campaign routing per new structure --------------------------

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))


def _fake_iv_loader(_ticker: str, _dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    if _ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
    rows = [
        ("2023-02-01", 96.0),
        ("2023-03-01", 97.0),  # 2 discovery
        ("2023-08-01", 98.0),
        ("2023-09-01", 99.0),  # 2 oos
    ]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "iv_pctile_1y": [r[1] for r in rows]})


def _fake_chain(_ticker: str, trade_date: dt.date) -> pd.DataFrame:
    expiry = pd.Timestamp(trade_date) + pd.Timedelta(days=35)  # dte 35, in [25, 45]
    return pd.DataFrame(
        {
            "strike": [90, 95, 100, 105, 110],
            "delta": [0.85, 0.70, 0.50, 0.30, 0.15],
            "callBidPrice": [11.0, 7.5, 4.80, 2.80, 1.20],
            "callAskPrice": [11.4, 7.8, 5.00, 3.00, 1.35],
            "putBidPrice": [0.10, 0.30, 0.90, 2.00, 4.10],
            "putAskPrice": [0.12, 0.34, 1.00, 2.20, 4.40],
            "expirDate": [expiry.strftime("%Y-%m-%d")] * 5,
            "dte": [35] * 5,
            # R5 per-leg liquidity columns (BACKTEST_WFV_AUDIT_2026-08-04 G3):
            # the shared fail-closed gate skips any leg without them. The G3
            # hoist updated test_new_sims_smoke's fixture but missed this one,
            # silently breaking every end-to-end test here (0 events priced) —
            # liquid everywhere so the routing assertions test what they claim.
            "callOpenInterest": [500.0] * 5,
            "callVolume": [40.0] * 5,
            "putOpenInterest": [600.0] * 5,
            "putVolume": [50.0] * 5,
        }
    )


def _runnable_hypothesis(structure: str) -> Hypothesis:
    # An unknown edge_id -> the runner builds an EdgeSpec from params; mark it a
    # RUNNABLE vol-pricing edge so it routes to the engine (not blocked).
    return Hypothesis(
        hypothesis_id=f"H-{structure}",
        sleeve_id=f"SIM-{structure}",
        edge_id=f"EDGE-SIM01-{structure}",
        mechanism="synthetic runnable edge for the PR-SIM-01 dispatch integration test",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "iv_pctile_1y",
            "trigger_op": ">",
            "trigger_threshold": 90.0,
            "structure": structure,
            "universe": ("SPY",),
        },
    )


def test_resolve_spec_reads_configurable_deltas_from_params() -> None:
    # PR-SIM-01: an agent-proposed (non-seed) edge can override strike deltas via
    # params; _resolve_spec must surface them onto the EdgeSpec (None otherwise).
    runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
    hyp = _runnable_hypothesis("put_credit_vertical")
    hyp.params["long_delta"] = 0.20
    hyp.params["short_delta"] = 0.45
    spec = runner._resolve_spec(hyp)
    assert spec.long_delta == 0.20
    assert spec.short_delta == 0.45
    # Omitted -> None (sim uses its own default).
    bare = runner._resolve_spec(_runnable_hypothesis("long_call"))
    assert bare.long_delta is None and bare.short_delta is None


@pytest.mark.parametrize("structure", NEW_STRUCTURES)
def test_new_structure_campaign_runs_end_to_end(structure: str, tmp_path: Path) -> None:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_runnable_hypothesis(structure), regime_conditioning=False)
    # The decisive assertion: a wired structure is NOT blocked_on_engine.
    assert result.status == "ok", f"{structure} -> {result.status}: {result.blocked_reason}"
    assert len(result.net_pnls) == 2  # 2 discovery entry-days priced
    assert len(result.oos_net_stopfill) == 2  # 2 oos entry-days priced
    assert all(pd.notna(p) for p in result.net_pnls)


# --- PR-SIM-DV-FIX: the debit_vertical runner<->sim contract -----------------


def test_resolve_spec_reads_dte_policy_from_params() -> None:
    # PR-SIM-DV-FIX: an agent-proposed edge can carry an expiry policy via
    # params; _resolve_spec must surface it onto the EdgeSpec (None otherwise).
    runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
    hyp = _runnable_hypothesis("debit_vertical")
    hyp.params["target_dte"] = 30
    hyp.params["target_dte_low"] = 25
    hyp.params["target_dte_high"] = 35
    spec = runner._resolve_spec(hyp)
    assert spec.target_dte == 30
    assert spec.target_dte_low == 25
    assert spec.target_dte_high == 35
    bare = runner._resolve_spec(_runnable_hypothesis("debit_vertical"))
    assert bare.target_dte is None
    assert bare.target_dte_low is None and bare.target_dte_high is None


def test_resolve_spec_round_trips_the_pre_registered_h_max(tmp_path: Path) -> None:
    """D1.3 (STAGED LOCK-027 amendment 001): prereg -> params -> spec -> result.

    ``h_max`` is written into the prereg BEFORE the campaign runs and must reach
    the gate unmodified. The runner never computes it from the realized series;
    it only carries it. Omitted -> None -> the gate applies its published
    default.
    """
    runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
    hyp = _runnable_hypothesis("debit_vertical")
    hyp.params["h_max"] = 9
    assert runner._resolve_spec(hyp).h_max == 9
    assert runner._resolve_spec(_runnable_hypothesis("debit_vertical")).h_max is None


# --- PR #313 B2: prereg-rendered h_max == the h_max the gate legs receive ----

_SEED_EDGE = "EDGE-01-ivfcst-revert-short"


def _prereg_rendered_h_max(hyp: Hypothesis) -> int:
    """The H_max value the committed prereg document renders for ``hyp``."""
    block = _pre_registered_gate_parameters(hyp)
    match = re.search(r"\*\*H_max \(max holding horizon, TRADING DAYS\):\*\*\s*(\d+)", block)
    assert match is not None, block
    return int(match.group(1))


def _seed_hypothesis(**params: object) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-seed-hmax",
        sleeve_id="A",
        edge_id=_SEED_EDGE,
        mechanism="prereg/gate h_max reconciliation probe (PR #313 B2)",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params=dict(params),
    )


class TestPreregGateHMaxReconciliation:
    """PR #313 B2 (decision packet blocker 2): the prereg's declared ``h_max``
    must BE the ``h_max`` both gate legs receive. The prereg block renders from
    ``hypothesis.params`` (``loop._pre_registered_gate_parameters``) while a
    curated seed edge runs the SEED spec, so ``_resolve_spec`` reconciles the
    two: identity passes, divergence fails LOUD naming both values. The pins
    below compare the prereg-rendered value against
    ``resolve_hac_bandwidth(spec.h_max)[0]`` — the value the gate legs actually
    resolve (``gates.stage_b_gate`` / ``gates.delta1_oos_verdict``)."""

    def test_params_built_path_prereg_equals_gate_input(self) -> None:
        runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
        hyp = _runnable_hypothesis("debit_vertical")
        hyp.params["h_max"] = 9
        gate_h = resolve_hac_bandwidth(runner._resolve_spec(hyp).h_max)[0]
        assert _prereg_rendered_h_max(hyp) == gate_h == 9

    def test_seed_edge_default_prereg_equals_gate_input(self) -> None:
        runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
        hyp = _seed_hypothesis()
        gate_h = resolve_hac_bandwidth(runner._resolve_spec(hyp).h_max)[0]
        assert _prereg_rendered_h_max(hyp) == gate_h == DEFAULT_H_MAX_TRADING_DAYS

    def test_seed_edge_divergence_fails_loud_naming_both_values(self) -> None:
        # The 2026-07-28 adversarial EDGE-01 probe: declaring h_max=7 on a seed
        # edge produced a prereg asserting "H_max=7 DECLARED" while both gate
        # legs ran the default 21. Under B2 the campaign refuses to run instead.
        runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
        hyp = _seed_hypothesis(h_max=7)
        with pytest.raises(HMaxPreregDivergenceError) as excinfo:
            runner._resolve_spec(hyp)
        message = str(excinfo.value)
        assert _SEED_EDGE in message
        assert "h_max=7" in message  # the params-declared value
        assert "h_max=None" in message  # the seed spec's value
        assert str(DEFAULT_H_MAX_TRADING_DAYS) in message  # what the gate would run

    def test_seed_edge_identity_passes_and_prereg_equals_gate_input(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # A seed spec that PINS h_max, declared identically in params: passes,
        # and the prereg-rendered value is exactly what the gate resolves.
        pinned = dataclasses.replace(spec_for(_SEED_EDGE), h_max=5)
        monkeypatch.setattr(campaign_runner_module, "spec_for", lambda _eid: pinned)
        runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
        hyp = _seed_hypothesis(h_max=5)
        spec = runner._resolve_spec(hyp)
        gate_h = resolve_hac_bandwidth(spec.h_max)[0]
        assert _prereg_rendered_h_max(hyp) == gate_h == 5

    def test_seed_pin_with_silent_params_also_fails_loud(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The mirror-image divergence: the seed pins a horizon the hypothesis
        # does not declare -> the prereg would render DEFAULT while the gate
        # runs the pin. Equally a misstatement; equally refused.
        pinned = dataclasses.replace(spec_for(_SEED_EDGE), h_max=5)
        monkeypatch.setattr(campaign_runner_module, "spec_for", lambda _eid: pinned)
        runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
        with pytest.raises(HMaxPreregDivergenceError) as excinfo:
            runner._resolve_spec(_seed_hypothesis())
        assert "h_max=None" in str(excinfo.value)
        assert "h_max=5" in str(excinfo.value)


def test_campaign_result_carries_h_max_to_the_gate(tmp_path: Path) -> None:
    """The end of the plumbing: a declared horizon reaches ``CampaignResult``."""
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        artifact_dir=tmp_path / "art",
    )
    hyp = _runnable_hypothesis("debit_vertical")
    hyp.params["h_max"] = 9
    result = runner.run(hyp, regime_conditioning=False)
    assert result.status == "ok", result.blocked_reason
    assert result.h_max == 9

    bare = runner.run(_runnable_hypothesis("debit_vertical"), regime_conditioning=False)
    assert bare.h_max is None


def test_debit_vertical_campaign_runs_end_to_end(tmp_path: Path) -> None:
    """The SYS-SQUEEZE-043 flag, reproduced-then-fixed at the runner level.

    The runner hands every sim ``triggers[["ticker", "trade_date"]]`` — the
    LOCK-031 one-row-per-(ticker, trade_date) structural unit. At main HEAD
    7cad5a6 the wired debit-vertical sim hard-required an ``exit_date`` column,
    so this exact campaign raised ``KeyError: "triggers missing columns
    ['exit_date']"`` inside ``_price``. Post-fix the sim self-determines the
    hold and the campaign prices end-to-end. The DTE params route the edge's
    expiry policy through ``_resolve_spec`` -> ``_price`` -> the sim (the
    ``_fake_chain`` dte of 35 sits outside the sim's frozen 18-28 default
    band, so pricing succeeds ONLY if the policy genuinely passes through).
    """
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        artifact_dir=tmp_path / "art",
    )
    hyp = _runnable_hypothesis("debit_vertical")
    hyp.params["target_dte"] = 35
    hyp.params["target_dte_low"] = 25
    hyp.params["target_dte_high"] = 45
    result = runner.run(hyp, regime_conditioning=False)
    assert result.status == "ok", f"debit_vertical -> {result.status}: {result.blocked_reason}"
    assert len(result.net_pnls) == 2
    assert len(result.oos_net_stopfill) == 2
    assert all(pd.notna(p) for p in result.net_pnls)


def test_debit_vertical_branch_forwards_spec_deltas_and_dte_to_the_sim(tmp_path: Path) -> None:
    """Mutation guard for _price's debit_vertical branch (review finding).

    The DTE pass-through is proven by the out-of-band-chain test above, but a
    mutant that drops ``long_delta=spec.long_delta, short_delta=spec.short_delta``
    from the branch would leave every other test green while EDGE-13 silently
    reverts to the frozen 0.50/0.30 pricing. A spy sim wrapping the production
    sim pins the exact five kwargs the branch must forward, and the campaign
    artifact must record the same policy for the prereg audit trail.
    """
    import json

    from optionsr.sleeves.A.debit_vertical_sim import simulate_debit_vertical_pnl

    captured: dict[str, object] = {}

    def spy_dv_sim(triggers: pd.DataFrame, **kwargs: object):
        captured.update(kwargs)
        return simulate_debit_vertical_pnl(triggers, **kwargs)  # type: ignore[arg-type]

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        dv_sim=spy_dv_sim,
        artifact_dir=tmp_path / "art",
    )
    hyp = _runnable_hypothesis("debit_vertical")
    hyp.params["long_delta"] = 0.70  # unambiguous on _fake_chain's ladder -> K=95
    hyp.params["short_delta"] = 0.15  # strictly above 95 -> K=110
    hyp.params["target_dte"] = 35
    hyp.params["target_dte_low"] = 25
    hyp.params["target_dte_high"] = 45
    result = runner.run(hyp, regime_conditioning=False)
    assert result.status == "ok", f"debit_vertical -> {result.status}: {result.blocked_reason}"
    assert captured.get("long_delta") == 0.70
    assert captured.get("short_delta") == 0.15
    assert captured.get("target_dte") == 35
    assert captured.get("target_dte_low") == 25
    assert captured.get("target_dte_high") == 45
    # The artifact records the priced structure policy (audit-trail seam).
    artifact = json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())
    assert artifact["structure_params"] == {
        "long_delta": 0.70,
        "short_delta": 0.15,
        "target_dte": 35,
        "target_dte_low": 25,
        "target_dte_high": 45,
    }


# --- PR-SYS-WIRES-046: the put_credit_vertical runner<->sim contract ---------


def test_put_credit_vertical_branch_forwards_spec_deltas_and_dte_to_the_sim(
    tmp_path: Path,
) -> None:
    """Mutation guard for _price's put_credit_vertical branch.

    PR-SYS-WIRES-046 moved put_credit_vertical onto the debit-vertical
    None-defaulting expiry-policy convention so EDGE-15 can price its etched
    7-14 DTE weekly band. A mutant dropping the structure from the forwarding
    branch (or dropping any kwarg) would silently revert the campaign to the
    sim's frozen 0.30/0.15 @ 25-45/35 pricing while every other test stays
    green. A spy sim wrapping the production sim pins the exact five kwargs
    the branch must forward, and the campaign artifact must record the same
    policy for the prereg audit trail.
    """
    import json

    from optionsr.sleeves.A.put_credit_vertical_sim import simulate_put_credit_vertical_pnl

    captured: dict[str, object] = {}

    def spy_pcv_sim(triggers: pd.DataFrame, **kwargs: object):
        captured.update(kwargs)
        return simulate_put_credit_vertical_pnl(triggers, **kwargs)  # type: ignore[arg-type]

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        pcv_sim=spy_pcv_sim,
        artifact_dir=tmp_path / "art",
    )
    hyp = _runnable_hypothesis("put_credit_vertical")
    hyp.params["long_delta"] = 0.15
    hyp.params["short_delta"] = 0.30
    hyp.params["target_dte"] = 35  # _fake_chain's dte
    hyp.params["target_dte_low"] = 30  # distinctive band != the frozen 25-45
    hyp.params["target_dte_high"] = 40
    result = runner.run(hyp, regime_conditioning=False)
    assert result.status == "ok", f"put_credit_vertical -> {result.status}: {result.blocked_reason}"
    assert captured.get("long_delta") == 0.15
    assert captured.get("short_delta") == 0.30
    assert captured.get("target_dte") == 35
    assert captured.get("target_dte_low") == 30
    assert captured.get("target_dte_high") == 40
    # The artifact records the priced structure policy (audit-trail seam).
    artifact = json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())
    assert artifact["structure_params"] == {
        "long_delta": 0.15,
        "short_delta": 0.30,
        "target_dte": 35,
        "target_dte_low": 30,
        "target_dte_high": 40,
    }


# --- P0 fix (c): the shared four-sim branch forwards the expiry policy -------


@pytest.mark.parametrize("structure", ["long_call", "long_put", "call_credit_vertical"])
def test_shared_branch_forwards_spec_deltas_and_dte_to_the_sim(
    structure: str, tmp_path: Path
) -> None:
    """Mutation guard for _price's shared four-sim branch (D2 audit C2d).

    Before this fix the branch forwarded deltas only: TM/tenx would price the
    sims' frozen ~35 DTE regardless of what the prereg declared. The spy pins
    the five kwargs the branch must now forward on every shared-signature sim.
    """
    import importlib

    sim_module = importlib.import_module(f"optionsr.sleeves.A.{structure}_sim")
    production_sim = getattr(sim_module, f"simulate_{structure}_pnl")

    captured: dict[str, object] = {}

    def spy_sim(triggers: pd.DataFrame, **kwargs: object):
        captured.update(kwargs)
        return production_sim(triggers, **kwargs)

    override_attr = _SIM_DISPATCH[structure][0].lstrip("_")  # e.g. "lc_sim"
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        artifact_dir=tmp_path / "art",
        **{override_attr: spy_sim},
    )
    hyp = _runnable_hypothesis(structure)
    hyp.params["long_delta"] = 0.70
    hyp.params["short_delta"] = 0.30
    hyp.params["target_dte"] = 35  # _fake_chain's dte
    hyp.params["target_dte_low"] = 30  # distinctive band != the frozen 25-45
    hyp.params["target_dte_high"] = 40
    result = runner.run(hyp, regime_conditioning=False)
    assert result.status == "ok", f"{structure} -> {result.status}: {result.blocked_reason}"
    assert captured.get("long_delta") == 0.70
    assert captured.get("short_delta") == 0.30
    assert captured.get("target_dte") == 35
    assert captured.get("target_dte_low") == 30
    assert captured.get("target_dte_high") == 40


def test_shared_branch_dte_band_genuinely_binds(tmp_path: Path) -> None:
    """Out-of-band proof: a declared band that EXCLUDES the chain's only
    expiry (dte 35) prices zero events, where the frozen 25-45 default would
    price all four — the policy genuinely reaches expiry selection."""
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_fake_iv_loader,
        chain_loader=_fake_chain,
        underlying_loader=lambda _t, _d: 101.0,
        artifact_dir=tmp_path / "art",
    )
    hyp = _runnable_hypothesis("long_call")
    hyp.params["target_dte"] = 50
    hyp.params["target_dte_low"] = 46
    hyp.params["target_dte_high"] = 60
    result = runner.run(hyp, regime_conditioning=False)
    assert result.status == "ok", f"long_call -> {result.status}: {result.blocked_reason}"
    assert len(result.net_pnls) == 0  # every event skipped: no eligible expiry
    assert len(result.oos_net_stopfill) == 0

    bare = runner.run(_runnable_hypothesis("long_call"), regime_conditioning=False)
    assert len(bare.net_pnls) == 2  # frozen default band still prices
