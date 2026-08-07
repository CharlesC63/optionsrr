"""Hermetic tests for the ``system:`` dataset seam in the campaign runner.

PR-SYS-CORE-042: ``EdgeSpec.dataset`` values prefixed ``system:`` resolve
through ``optionsr.sleeves.registry`` (an injectable ``system_loader`` seam
mirroring ``iv_loader``); every other dataset keeps the lake path unchanged.
The LOCK-031 one-row-per-(ticker, trade_date) dedup applies identically on the
system path, and the lake path is pinned byte-identical to the pre-seam runner
via a fixture captured from main (``_EDGE01_LAKE_FLOW_PIN``).
"""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import CampaignResult, Hypothesis
from optionsr.sleeves.registry import SYSTEM_SCORES

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)

# Params an agent-proposed system-primary hypothesis carries (the system PRs
# add seed-table entries; until then _resolve_spec builds the spec from params).
_TOY_SYSTEM_PARAMS: dict[str, object] = {
    "title": "toy system primary",
    "family": "system_primary",
    "readiness": "runnable",
    "dataset": "system:toy_sys",
    "trigger_column": "system_score",
    "trigger_op": ">",
    "trigger_threshold": 0.5,
    "structure": "iron_condor",
    "universe": ("SPY",),
}


def _hyp(edge_id: str, params: dict[str, object] | None = None) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        edge_id=edge_id,
        mechanism="a real mechanism statement for the test",
        as_of=_NOW,
        params=dict(params or {}),
    )


def _score_frame(rows: list[tuple[str, float]]) -> pd.DataFrame:
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "system_score": [r[1] for r in rows]})


def _fake_ic_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) if i % 2 == 0 else -5.0 for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _make_runner(**overrides: object) -> EdgeCampaignRunner:
    defaults: dict[str, object] = {
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "chain_loader": lambda _t, _d: None,
        "underlying_loader": lambda _t, _d: None,
        "ic_sim": _fake_ic_sim,
        "binom_test": lambda _k, _n, _p: 0.04,
    }
    defaults.update(overrides)
    return EdgeCampaignRunner(**defaults)  # type: ignore[arg-type]


class _RecordingLoader:
    """A load_iv-shaped fake that records its calls."""

    def __init__(self, frame_for_spy: pd.DataFrame, column: str) -> None:
        self._frame = frame_for_spy
        self._column = column
        self.calls: list[tuple[str, str]] = []

    def __call__(self, ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        self.calls.append((ticker, dataset))
        if ticker != "SPY":
            return pd.DataFrame(columns=["trade_date", self._column])
        return self._frame


# -- routing ------------------------------------------------------------------


def _register_toy_sys(monkeypatch: pytest.MonkeyPatch) -> None:
    # Registration gates readiness (effective_readiness, item 4); an injected
    # system_loader replaces only the LOADING seam, never the registry truth.
    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", lambda _t, *, start, end: None)


def test_system_dataset_routes_to_system_loader_never_the_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register_toy_sys(monkeypatch)
    system_loader = _RecordingLoader(
        _score_frame([("2023-02-01", 0.9), ("2023-08-01", 0.8)]), "system_score"
    )
    iv_loader = _RecordingLoader(pd.DataFrame(), "iv_pctile_1y")
    runner = _make_runner(
        iv_loader=iv_loader, system_loader=system_loader, artifact_dir=tmp_path / "art"
    )
    result = runner.run(_hyp("SYS-TOY-01", _TOY_SYSTEM_PARAMS), regime_conditioning=False)

    assert result.status == "ok"
    assert iv_loader.calls == []  # the lake is never consulted for a system: dataset
    assert system_loader.calls == [("SPY", "system:toy_sys")]
    assert len(result.net_pnls) == 1  # discovery event
    assert len(result.oos_net_stopfill) == 1  # oos event


def test_lake_dataset_never_consults_the_system_loader(tmp_path: Path) -> None:
    iv_loader = _RecordingLoader(
        pd.DataFrame({"trade_date": ["2023-02-01"], "iv_pctile_1y": [96.0]}), "iv_pctile_1y"
    )
    system_loader = _RecordingLoader(pd.DataFrame(), "system_score")
    runner = _make_runner(
        iv_loader=iv_loader, system_loader=system_loader, artifact_dir=tmp_path / "art"
    )
    result = runner.run(_hyp("EDGE-02-ivpctile-extreme-short"), regime_conditioning=False)

    assert result.status == "ok"
    assert system_loader.calls == []  # regression: lake datasets keep the lake path
    assert {d for _t, d in iv_loader.calls} == {"cores"}


def test_default_system_loader_resolves_through_the_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No injected system_loader: the default seam goes through SYSTEM_SCORES,
    # hermetically (a registered score fn is pure fixture data — no network).
    def _toy_score(ticker: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        assert ticker == "SPY"
        return _score_frame([("2023-02-01", 0.9), ("2023-08-01", 0.8)])

    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", _toy_score)
    runner = _make_runner(artifact_dir=tmp_path / "art")
    result = runner.run(_hyp("SYS-TOY-01", _TOY_SYSTEM_PARAMS), regime_conditioning=False)

    assert result.status == "ok"
    assert len(result.net_pnls) == 1
    assert len(result.oos_net_stopfill) == 1


def test_score_fn_failure_blocks_honestly_never_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A buggy score fn must surface as an honest block (no fabricated test),
    # mirroring the lake loader's exception -> None -> blocked-on-data shape.
    def _broken_score(ticker: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        raise RuntimeError("synthetic score-fn failure")

    monkeypatch.setitem(SYSTEM_SCORES, "toy_sys", _broken_score)
    runner = _make_runner(artifact_dir=tmp_path / "art")
    result = runner.run(_hyp("SYS-TOY-01", _TOY_SYSTEM_PARAMS), regime_conditioning=False)

    assert result.status == "blocked_on_data"
    assert result.net_pnls == []


def test_unregistered_system_blocks_on_engine_with_registration_reason(tmp_path: Path) -> None:
    # Fail-safe (PR-SYS-CORE-042 item 4): a stale "runnable" readiness cannot
    # run an unregistered system — the registry is the truth, the campaign is
    # blocked-on-engine with an explicit registration message, never a crash.
    params = dict(_TOY_SYSTEM_PARAMS, dataset="system:no_such_system")
    runner = _make_runner(artifact_dir=tmp_path / "art")
    result = runner.run(_hyp("SYS-TOY-02", params), regime_conditioning=False)

    assert result.status == "blocked_on_engine"
    assert "'no_such_system'" in (result.blocked_reason or "")
    assert "SYSTEM_SCORES" in (result.blocked_reason or "")
    assert result.net_pnls == []


# -- LOCK-031 dedup invariant on the system path --------------------------------


def test_system_path_dedupes_to_one_event_per_trade_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Three same-day rows above threshold (sub-daily emission would inflate
    # n_events, the exact LOCK-031 failure) -> ONE event, strongest edge kept.
    _register_toy_sys(monkeypatch)
    system_loader = _RecordingLoader(
        _score_frame(
            [
                ("2023-02-01", 0.8),
                ("2023-02-01", 0.9),  # strongest |score - 0.5| on the dup day
                ("2023-02-01", 0.7),
                ("2023-03-01", 0.6),
            ]
        ),
        "system_score",
    )
    sim_rows: list[int] = []

    def _counting_sim(
        triggers: pd.DataFrame, **_kwargs: object
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        sim_rows.append(len(triggers))
        return _fake_ic_sim(triggers)

    runner = _make_runner(
        system_loader=system_loader, ic_sim=_counting_sim, artifact_dir=tmp_path / "art"
    )
    result = runner.run(_hyp("SYS-TOY-01", _TOY_SYSTEM_PARAMS), regime_conditioning=False)

    assert result.status == "ok"
    assert len(result.net_pnls) == 2  # 2023-02-01 collapsed to one event + 2023-03-01
    assert max(sim_rows) <= 2  # the sim prices deduped entries, never raw rows
    # the kept dup-day row carries the strongest edge magnitude: |0.9 - 0.5|
    assert any(abs(e - 0.4) < 1e-12 for e in result.edges)


# -- lake-path byte-identical regression (acceptance criterion 1) ---------------

# Captured by running THIS exact fixture flow against the pre-seam runner on
# main (commit bd7d518, before PR-SYS-CORE-042). Any behavior change on the
# EDGE-01-shaped lake path breaks this exact-equality pin.
_EDGE01_LAKE_FLOW_PIN = (
    '{"binom_p": 0.04, "cells": [{"cell_id": "EDGE-01-ivfcst-revert-short-primary", '
    '"metrics": {"n_events_discovery": 3.0, "n_events_oos": 2.0}, "p_value": 0.04, '
    '"signal_id": "EDGE-01-ivfcst-revert-short", "verdict": "FAIL"}], '
    '"edges": [0.050000000000000044, 0.010000000000000009, 0.15000000000000013], '
    '"event_times": ["2023-02-01T00:00:00+00:00", "2023-03-01T00:00:00+00:00", '
    '"2023-04-01T00:00:00+00:00"], "n_study": 1, "net_pnls": [-5.0, 30.0, 10.0], '
    '"oos_event_times": ["2023-08-01T00:00:00+00:00", "2023-09-01T00:00:00+00:00"], '
    '"oos_net_stopfill": [-5.0, 10.0], "status": "ok"}'
)


def _edge01_iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    assert dataset == "monies_forecast"
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_fcst_ratio"])
    rows = [
        ("2023-02-01", 1.20),
        ("2023-03-01", 1.16),
        ("2023-04-01", 1.30),
        ("2023-08-01", 1.18),
        ("2023-09-01", 1.25),
    ]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "iv_fcst_ratio": [r[1] for r in rows]})


def _pin_payload(result: CampaignResult) -> str:
    return json.dumps(
        {
            "status": result.status,
            "n_study": result.n_study,
            "binom_p": result.binom_p,
            "net_pnls": result.net_pnls,
            "edges": result.edges,
            "event_times": [t.isoformat() for t in result.event_times],
            "oos_net_stopfill": result.oos_net_stopfill,
            "oos_event_times": [t.isoformat() for t in result.oos_event_times],
            "cells": [
                {
                    "cell_id": c.cell_id,
                    "signal_id": c.signal_id,
                    "verdict": c.verdict,
                    "p_value": c.p_value,
                    "metrics": c.metrics,
                }
                for c in result.cells
            ],
        },
        sort_keys=True,
    )


def test_edge01_shaped_lake_flow_is_byte_identical_to_pre_seam_main(tmp_path: Path) -> None:
    runner = _make_runner(iv_loader=_edge01_iv_loader, artifact_dir=tmp_path / "art")
    result = runner.run(_hyp("EDGE-01-ivfcst-revert-short"), regime_conditioning=False)
    assert _pin_payload(result) == _EDGE01_LAKE_FLOW_PIN


# -- universe policy (SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10) --------------


class TestUniversePolicyResolution:
    def test_seed_table_policy_spec_resolves_before_downstream(self) -> None:
        # EDGE-13's seed entry is policy-declared (universe=()); _resolve_spec
        # must return a spec with concrete tickers and no residual policy.
        seen: list[dt.date] = []

        def resolver(on_date: dt.date) -> set[str]:
            seen.append(on_date)
            return {"aapl", "MSFT", "SPY"}

        runner = _make_runner(universe_resolver=resolver)
        spec = runner._expand_universe_policy(runner._resolve_spec(_hyp("EDGE-13-squeeze-ultra-system")))
        assert spec.universe == ("AAPL", "MSFT", "SPY")  # upper-cased, sorted
        assert spec.universe_policy is None
        assert seen == [_DISC[1]]  # resolved as-of the discovery-window end

    def test_policy_resolution_cached_per_runner(self) -> None:
        calls = {"n": 0}

        def resolver(_on_date: dt.date) -> set[str]:
            calls["n"] += 1
            return {"SPY"}

        runner = _make_runner(universe_resolver=resolver)
        runner._expand_universe_policy(runner._resolve_spec(_hyp("EDGE-13-squeeze-ultra-system")))
        runner._expand_universe_policy(runner._resolve_spec(_hyp("EDGE-14-raf-full-system")))
        assert calls["n"] == 1, "same policy must resolve once per runner"

    def test_agent_params_may_declare_policy(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _register_toy_sys(monkeypatch)
        params = dict(_TOY_SYSTEM_PARAMS)
        del params["universe"]
        params["universe_policy"] = "liquid_chain"
        runner = _make_runner(universe_resolver=lambda _d: {"QQQ", "SPY"})
        spec = runner._expand_universe_policy(runner._resolve_spec(_hyp("EDGE-toy-policy", params)))
        assert spec.universe == ("QQQ", "SPY")
        assert spec.universe_policy is None

    def test_agent_params_unknown_policy_rejected(self) -> None:
        params = dict(_TOY_SYSTEM_PARAMS)
        del params["universe"]
        params["universe_policy"] = "everything"
        runner = _make_runner(universe_resolver=lambda _d: {"SPY"})
        with pytest.raises(ValueError, match="unknown universe_policy"):
            runner._resolve_spec(_hyp("EDGE-toy-bad-policy", params))

    def test_empty_policy_resolution_fails_loud(self) -> None:
        runner = _make_runner(universe_resolver=lambda _d: set())
        with pytest.raises(ValueError, match="ZERO"):
            runner._expand_universe_policy(
                runner._resolve_spec(_hyp("EDGE-13-squeeze-ultra-system"))
            )


# --- P0 review fix: BLOCKED_OPERATOR must block at the RUNNER, not only ------
# --- upstream (dual-review blocking finding, 2026-08-07) ---------------------


def test_blocked_operator_seed_blocks_at_the_runner_never_prices(tmp_path: Path) -> None:
    """The runner is the LAST line: a BLOCKED_OPERATOR seed reaching
    ``run()`` directly (bypassing next_candidate_edge and the dispatcher)
    must produce a blocked disposition, never a priced campaign on frozen
    default deltas/DTE — the exact 'permanent trial on an untaught variant'
    hazard (D2 audit C2c/d) the readiness exists to prevent."""
    from optionsr.agents.research.edge_backlog import BLOCKED_OPERATOR, spec_for
    from optionsr.agents.research.hypothesis import spec_to_params

    spec = spec_for("EDGE-17-monster-momo-system")
    assert spec is not None

    priced: list[int] = []

    def _tripwire_sim(triggers: pd.DataFrame, **_kwargs: object):
        priced.append(len(triggers))
        raise AssertionError("a BLOCKED_OPERATOR edge must never reach a sim")

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        system_loader=lambda _t, _d, *, start, end: _score_frame([("2023-02-01", 1.0)]),
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        dv_sim=_tripwire_sim,
        artifact_dir=tmp_path / "art",
    )
    # Production-shaped params (the dispatcher builds them via spec_to_params),
    # so the seed/params reconciliation passes and the disposition is reached.
    hyp = _hyp("EDGE-17-monster-momo-system", spec_to_params(spec))
    result = runner.run(hyp, regime_conditioning=False)

    assert result.status == BLOCKED_OPERATOR
    assert "OPERATOR-SETS" in result.blocked_reason
    assert priced == []  # nothing was ever handed to a sim


def test_seed_entry_timing_divergence_fails_loud() -> None:
    """PR #313 B2 shape, extended to the fill convention (review finding):
    on a curated seed edge the runner prices the SEED's entry_timing while
    the prereg renders from params — divergence would commit a prereg that
    misstates the fill convention, so it refuses instead (identity passes;
    the dispatcher's spec_to_params path is identity by construction)."""
    from optionsr.agents.research.campaign_runner import EntryTimingPreregDivergenceError

    runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
    # Bare params on a same_close seed: prereg would render the default t+1
    # while the runner fills at the seed's ruled same-close -> loud refusal.
    with pytest.raises(EntryTimingPreregDivergenceError) as excinfo:
        runner._resolve_spec(_hyp("EDGE-17-monster-momo-system"))
    message = str(excinfo.value)
    assert "same_close" in message
    assert "t+1" in message
