"""Hermetic tests for EdgeCampaignRunner (Task 2): orchestration only.

The real simulators + lake loaders are injected as tiny fakes — these tests
exercise the runner's trigger build, the disjoint discovery/OOS split (#113), the
series extraction, the cemetery cell, and the blocked-on-data / -engine routing.
The real lake/sim path is exercised only by the operator smoke (Task 7), never CI.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from optionsr.agents.research.campaign_runner import (
    EdgeCampaignRunner,
    _lake_long_to_wide_chain,
)
from optionsr.agents.research.edge_backlog import seed_edge_ids, spec_for
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)


def _hyp(edge_id: str) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        edge_id=edge_id,
        mechanism="a real mechanism statement for the test",
        as_of=_NOW,
    )


def _runnable_edge_id() -> str:
    # EDGE-02 (iv_pctile_1y > 95, iron_condor) — runnable with a known column.
    return "EDGE-02-ivpctile-extreme-short"


def _fake_iv_loader_factory(column: str = "iv_pctile_1y"):
    """Return SPY data with the trigger column above threshold; empty otherwise."""

    def _loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker != "SPY":
            return pd.DataFrame(columns=["trade_date", column])
        rows = [
            ("2023-02-01", 96.0),
            ("2023-03-01", 97.0),
            ("2023-04-01", 98.0),  # discovery (3)
            ("2023-08-01", 99.0),
            ("2023-09-01", 96.5),  # oos (2)
        ]
        return pd.DataFrame({"trade_date": [r[0] for r in rows], column: [r[1] for r in rows]})

    return _loader


def _fake_ic_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) if i % 2 == 0 else -5.0 for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _make_runner(**overrides: object) -> EdgeCampaignRunner:
    defaults: dict[str, object] = {
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "iv_loader": _fake_iv_loader_factory(),
        "chain_loader": lambda _t, _d: None,
        "underlying_loader": lambda _t, _d: None,
        "ic_sim": _fake_ic_sim,
        "dv_sim": _fake_ic_sim,
        "binom_test": lambda _k, _n, _p: 0.04,
    }
    defaults.update(overrides)
    return EdgeCampaignRunner(**defaults)  # type: ignore[arg-type]


def test_runnable_edge_produces_disjoint_series(tmp_path: Path) -> None:
    runner = _make_runner(artifact_dir=tmp_path / "art")
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)

    assert result.status == "ok"
    assert len(result.net_pnls) == 3  # discovery events
    assert len(result.edges) == 3
    assert len(result.event_times) == 3
    assert len(result.oos_net_stopfill) == 2  # oos events
    assert len(result.oos_event_times) == 2
    # discovery / OOS event times fall in their windows (disjoint).
    assert all(_DISC[0] <= e.date() <= _DISC[1] for e in result.event_times)
    assert all(_OOS[0] <= e.date() <= _OOS[1] for e in result.oos_event_times)
    assert result.binom_p == 0.04
    assert result.n_study == 1
    # one cemetery cell whose signal_id is the edge id (burial blocks re-proposal).
    assert len(result.cells) == 1
    assert result.cells[0].signal_id == _runnable_edge_id()
    assert result.cells[0].verdict == "FAIL"
    assert result.artifact_uri.startswith("file://")


def test_overlapping_windows_rejected() -> None:
    with pytest.raises(ValueError, match="disjoint"):
        EdgeCampaignRunner(
            discovery_window=(dt.date(2023, 1, 1), dt.date(2023, 7, 1)),
            oos_window=(dt.date(2023, 6, 1), dt.date(2023, 12, 1)),
        )


def test_dealer_flow_edge_blocked_on_data(tmp_path: Path) -> None:
    runner = _make_runner(artifact_dir=tmp_path / "art")
    result = runner.run(_hyp("EDGE-05-netgamma-flip"), regime_conditioning=False)
    assert result.status == "blocked_on_data"
    assert result.net_pnls == []
    assert "blocked-on-data" in result.blocked_reason


def test_calendar_edge_blocked_on_engine(tmp_path: Path) -> None:
    runner = _make_runner(artifact_dir=tmp_path / "art")
    result = runner.run(_hyp("EDGE-03-termstructure-calendar"), regime_conditioning=False)
    assert result.status == "blocked_on_engine"
    assert result.net_pnls == []


def test_missing_trigger_column_is_blocked_on_data(tmp_path: Path) -> None:
    # The lake returns data but not the trigger column -> honest blocked-on-data.
    runner = _make_runner(
        iv_loader=_fake_iv_loader_factory(column="some_other_column"),
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.status == "blocked_on_data"
    assert "not in the lake" in result.blocked_reason


# --- P3.4: a blocked-on-data campaign carries a coverage report ONLY when the
#     absent column maps to a KNOWN gap (so the loop can re-arm it) ------------

_P34_GAP_REGISTRY = """
gaps:
  - id: fcst-blind-tail
    dataset: monies_forecast
    tickers: "*"
    gap_start: "2023-05-01"
    gap_end: "2023-12-31"
    status: open
"""


def _p34_registry(tmp_path: Path, body: str = _P34_GAP_REGISTRY) -> Path:
    p = tmp_path / "data_coverage.yaml"
    p.write_text(body, encoding="utf-8")
    return p


def test_blocked_on_data_carries_coverage_when_column_is_a_known_gap(tmp_path: Path) -> None:
    # EDGE-01 triggers on monies_forecast.iv_fcst_ratio; the fake loader lacks
    # that column -> blocked-on-data. The registry POSITIVELY records a gap for
    # monies_forecast over the windows -> the runner attaches covered=False so
    # the loop parks it BLOCKED-PROVISIONAL.
    runner = _make_runner(
        iv_loader=_fake_iv_loader_factory(column="some_other_column"),
        artifact_dir=tmp_path / "art",
        coverage_registry_path=_p34_registry(tmp_path),
    )
    result = runner.run(_hyp("EDGE-01-ivfcst-revert-short"), regime_conditioning=False)
    assert result.status == "blocked_on_data"
    assert result.coverage is not None
    assert result.coverage["covered"] is False
    assert result.coverage["status"] == "gapped"
    assert result.coverage["gaps"][0]["id"] == "fcst-blind-tail"


def test_blocked_on_data_carries_no_coverage_when_gap_unknown(tmp_path: Path) -> None:
    # No registry entry for the dataset (UNKNOWN) -> covered is fail-safe True ->
    # the runner attaches None (the loop keeps the discovery-inbox path). This is
    # the frozen-`cores` case too: a dataset the registry cannot re-arm.
    runner = _make_runner(
        iv_loader=_fake_iv_loader_factory(column="some_other_column"),
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    result = runner.run(_hyp("EDGE-01-ivfcst-revert-short"), regime_conditioning=False)
    assert result.status == "blocked_on_data"
    assert result.coverage is None


def test_blocked_on_data_carries_no_coverage_when_gap_closed(tmp_path: Path) -> None:
    # A CLOSED gap does not apply -> covered fail-safe True -> None attached (the
    # column is genuinely absent for some other reason; a human decides).
    runner = _make_runner(
        iv_loader=_fake_iv_loader_factory(column="some_other_column"),
        artifact_dir=tmp_path / "art",
        coverage_registry_path=_p34_registry(
            tmp_path, _P34_GAP_REGISTRY.replace("status: open", "status: closed")
        ),
    )
    result = runner.run(_hyp("EDGE-01-ivfcst-revert-short"), regime_conditioning=False)
    assert result.status == "blocked_on_data"
    assert result.coverage is None


def test_gex_available_unblocks_dealer_flow(tmp_path: Path) -> None:
    # If GEX history is available, a dealer-flow edge is no longer blocked-on-data
    # (it then runs the engine; with our fake iv_loader lacking gex columns it
    # falls through to a missing-column block, proving the gate was passed).
    runner = _make_runner(
        gex_history_available=lambda _t: True,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_hyp("EDGE-06-putwall-hold"), regime_conditioning=False)
    # EDGE-06 is iron_condor structure, dealer_flow family: gex available -> not
    # blocked on family; its uw_gex column is absent from our fake -> missing col.
    assert result.status == "blocked_on_data"
    assert "not in the lake" in result.blocked_reason


def test_lake_long_to_wide_chain_pivots() -> None:
    long_df = pd.DataFrame(
        {
            "strike": [100.0, 100.0, 110.0, 110.0],
            "option_type": ["C", "P", "C", "P"],
            "bid": [5.0, 1.0, 1.5, 4.0],
            "ask": [5.2, 1.1, 1.6, 4.2],
            "delta": [0.55, -0.45, 0.30, -0.70],
            "expir_date": ["2023-03-17"] * 4,
        }
    )
    wide = _lake_long_to_wide_chain(long_df, dt.date(2023, 2, 1))
    assert wide is not None
    for col in (
        "strike",
        "delta",
        "callBidPrice",
        "callAskPrice",
        "putBidPrice",
        "putAskPrice",
        "expirDate",
        "dte",
    ):
        assert col in wide.columns
    assert len(wide) == 2  # two strikes
    assert (wide["dte"] > 0).all()


def test_lake_long_to_wide_chain_none_on_bad_schema() -> None:
    bad = pd.DataFrame({"strike": [1.0], "foo": [2.0]})
    assert _lake_long_to_wide_chain(bad, dt.date(2023, 2, 1)) is None


def test_runner_accepts_regime_conditioning_flag(tmp_path: Path) -> None:
    runner = _make_runner(artifact_dir=tmp_path / "art")
    # Both values are accepted without error (loop keeps it OFF until GREEN).
    for flag in (True, False):
        result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=flag)
        assert result.status == "ok"


def test_binom_p_computed_on_oos_with_configured_drift_null(tmp_path: Path) -> None:
    # Auditor F2: binom_p feeds the disjoint-OOS delta-1 verdict, so it MUST be
    # computed on the OOS series (2 events here), not discovery (3). B5 amended
    # this contract: the null is no longer the configured constant — it is the
    # IS-win-rate drift null (LOCK-027 §1, _is_drift_null), derived from the
    # campaign's own discovery gate series and disclosed on the result.
    import numpy as np

    captured: dict[str, float] = {}

    def _rec_binom(k: int, n: int, p: float) -> float:
        captured["k"], captured["n"], captured["p"] = float(k), float(n), float(p)
        return 0.03

    runner = _make_runner(binom_test=_rec_binom, drift_null=0.5, artifact_dir=tmp_path / "art")
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.binom_p == 0.03
    assert captured["n"] == len(result.oos_net_stopfill)  # OOS sample...
    assert captured["n"] != len(result.net_pnls)  # ...not the discovery sample
    # B5: the null the binomial received is the clipped IS win rate — and the
    # result DISCLOSES it (a p-value without its null misstates its population).
    expected_null = float(
        np.clip(np.mean(np.asarray(result.net_pnls) > 0), 1e-6, 1.0 - 1e-6)
    )
    assert captured["p"] == expected_null
    assert result.binom_nulls == {"oos": expected_null}


def test_overlapping_windows_rejected_reversed_order() -> None:
    # Tester F3: the #113 guard is bidirectional — OOS nested inside discovery
    # must also be rejected, not just disc.end > oos.start.
    with pytest.raises(ValueError, match="disjoint"):
        EdgeCampaignRunner(
            discovery_window=(dt.date(2023, 1, 1), dt.date(2023, 12, 31)),
            oos_window=(dt.date(2023, 6, 1), dt.date(2023, 8, 1)),  # nested inside discovery
        )


def test_column_present_zero_hits_is_ok_with_empty_series(tmp_path: Path) -> None:
    # Tester F2: the trigger column EXISTS but no row passes the threshold -> a
    # data-coverage gap, NOT blocked-on-data. status stays "ok" with empty series
    # (downstream the gate returns UNDERPOWERED, never a FAIL/cemetery).
    def _below_threshold(
        ticker: str, dataset: str, *, start: dt.date, end: dt.date
    ) -> pd.DataFrame:
        if ticker != "SPY":
            return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
        return pd.DataFrame(
            {"trade_date": ["2023-02-01", "2023-08-01"], "iv_pctile_1y": [50.0, 40.0]}
        )

    runner = _make_runner(iv_loader=_below_threshold, artifact_dir=tmp_path / "art")
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.status == "ok"  # data present, just no trigger hits -> not blocked
    assert result.net_pnls == []
    assert result.oos_net_stopfill == []
    assert result.binom_p == 1.0  # empty OOS sample short-circuits to 1.0 (no edge)


def test_zero_event_ok_campaign_gates_underpowered_not_fail() -> None:
    # Tester F2 (loop side): the burial-vs-underpowered distinction is load-bearing
    # — a zero-event "ok" campaign must gate UNDERPOWERED (no cemetery), not FAIL.
    from optionsr.agents.research.gate import evaluate_gate
    from optionsr.agents.research.types import CampaignResult

    empty = CampaignResult(
        hypothesis_id="H",
        sleeve_id="S",
        correlation_id="c",
        artifact_uri="file://x",
        n_study=1,
        net_pnls=[],
        edges=[],
        event_times=[],
        oos_net_stopfill=[],
        oos_event_times=[],
        binom_p=1.0,
        status="ok",
    )
    gate = evaluate_gate(empty)
    assert gate.verdict == "UNDERPOWERED"
    assert gate.advanced is False


def test_real_seed_edges_are_resolvable() -> None:
    # Every seed edge id resolves to a spec the runner can classify.
    for edge_id in seed_edge_ids():
        assert spec_for(edge_id) is not None


def test_price_discovery_panel_is_additive_and_run_unchanged(tmp_path: Path) -> None:
    # R5 additive seam: price_discovery_panel neither mutates runner state nor
    # changes run()'s series — run() is byte-identical whether or not the panel
    # seam is exercised in between (regression pin on the additive method).
    edge_id = _runnable_edge_id()

    runner_a = _make_runner(artifact_dir=tmp_path / "a")
    baseline = runner_a.run(_hyp(edge_id), regime_conditioning=False)

    runner_b = _make_runner(artifact_dir=tmp_path / "b")
    panel, _skips = runner_b.price_discovery_panel(_hyp(edge_id))  # exercise the seam
    after = runner_b.run(_hyp(edge_id), regime_conditioning=False)

    assert after.net_pnls == baseline.net_pnls
    assert after.oos_net_stopfill == baseline.oos_net_stopfill
    assert [e.isoformat() for e in after.event_times] == [
        e.isoformat() for e in baseline.event_times
    ]
    # The panel's net_pnl matches run()'s discovery series (same priced events).
    assert sorted(float(x) for x in panel["net_pnl"].to_numpy()) == sorted(baseline.net_pnls)


# --- DF-1 (§12A): the honest S3-materialisation data-gate --------------------
#
# The SESSION-16 false negative: the stale SPY-warm data/cache/orats_lake let an
# ETF/index campaign "run" degenerately off SPY's one cached partition (CAMP-9159,
# 150 unconditional trades) while the lake itself was empty for that dataset.
# These tests pin that the gate now BLOCKS on S3 absence regardless of the warm
# loader, and — critically — that the gate is the load-bearing cause (the control
# runs the very same warm loader when the gate confirms materialisation).


def test_unmaterialized_trigger_dataset_is_blocked_even_with_warm_loader(tmp_path: Path) -> None:
    runner = _make_runner(
        # iv_loader still returns SPY data (the stale warm cache)...
        iv_loader=_fake_iv_loader_factory(),
        # ...but S3 has nothing for this dataset (the hvs/dailies-style absence).
        dataset_materialized=lambda _dataset: False,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.status == "blocked_on_data"
    assert result.net_pnls == []
    assert "S3 research lake" in result.blocked_reason
    assert "DF-1" in result.blocked_reason


def test_materialized_trigger_dataset_runs_the_same_warm_loader(tmp_path: Path) -> None:
    # Control for the trap test: SAME warm loader, but the gate confirms S3
    # materialisation -> the campaign runs. Proves the GATE (not the loader) is
    # what blocks the unmaterialised case above (non-vacuous regression guard).
    runner = _make_runner(
        iv_loader=_fake_iv_loader_factory(),
        dataset_materialized=lambda _dataset: True,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.status == "ok"
    assert len(result.net_pnls) == 3


def test_default_data_gate_reuses_injected_loader_offline(tmp_path: Path) -> None:
    # With no explicit dataset_materialized, the default probe reuses the injected
    # iv_loader (SPY warm) -> materialised -> runs. Keeps every existing hermetic
    # test offline and unchanged (no real S3 read in CI).
    runner = _make_runner(artifact_dir=tmp_path / "art")  # only iv_loader injected
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.status == "ok"


def test_cache_bypassing_probe_loader_passes_cache_dir_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The production probe loader reads S3 with the local cache BYPASSED — the
    # "ignore data/cache/orats_lake" half of DF-1. Pin cache_dir=None at the seam.
    from optionsr.agents.research import campaign_runner as cr

    captured: dict[str, object] = {}

    def _fake_load_iv(
        ticker: str, dataset: str, *, start: dt.date, end: dt.date, cache_dir: object, **_kw: object
    ) -> pd.DataFrame:
        captured["cache_dir"] = cache_dir
        captured["ticker"] = ticker
        return pd.DataFrame(columns=["trade_date"])

    monkeypatch.setattr("optionsr.data.orats_lake.load_iv", _fake_load_iv)
    cr._cache_bypassing_iv_loader("SPY", "hvs", start=dt.date(2023, 1, 1), end=dt.date(2023, 2, 1))
    assert captured["cache_dir"] is None
    assert captured["ticker"] == "SPY"


def test_data_gate_probe_uses_full_span_for_injected_loader(tmp_path: Path) -> None:
    # The default probe reuses the injected loader over the FULL campaign span
    # (what _build_triggers queries), NOT a narrow recent slice. A window-sensitive
    # fixture serving data only EARLY in discovery (outside a 62-day recent slice)
    # must therefore still pass the gate and RUN — a narrow-slice probe would have
    # falsely blocked it. Pins the fix for the leakage-probe fixture shape.
    col = "iv_pctile_1y"

    def _early_only_loader(
        ticker: str, dataset: str, *, start: dt.date, end: dt.date
    ) -> pd.DataFrame:
        # Serves SYN-style early data only when the query window includes 2023-02-01.
        if ticker != "SPY" or not (start <= dt.date(2023, 2, 1) <= end):
            return pd.DataFrame(columns=["trade_date", col])
        rows = [("2023-02-01", 96.0), ("2023-03-01", 97.0), ("2023-08-01", 99.0)]
        return pd.DataFrame({"trade_date": [r[0] for r in rows], col: [r[1] for r in rows]})

    runner = _make_runner(iv_loader=_early_only_loader, artifact_dir=tmp_path / "art")
    result = runner.run(_hyp(_runnable_edge_id()), regime_conditioning=False)
    assert result.status == "ok"  # gate saw the early data via the full-span probe


def test_negative_gate_verdict_is_not_cached_across_campaigns(tmp_path: Path) -> None:
    # A NEGATIVE (not-materialized) gate verdict is universe-scoped and must NOT be
    # memoised: on a REUSED runner, a first data-less-universe campaign must not
    # poison a later data-bearing campaign of the same dataset with a stale block.
    col = "iv_pctile_1y"

    def _loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker != "HASDATA":
            return pd.DataFrame(columns=["trade_date", col])
        rows = [("2023-02-01", 96.0), ("2023-03-01", 97.0), ("2023-08-01", 99.0)]
        return pd.DataFrame({"trade_date": [r[0] for r in rows], col: [r[1] for r in rows]})

    runner = _make_runner(iv_loader=_loader, artifact_dir=tmp_path / "art")

    def _mk(edge_id: str, universe: list[str]) -> Hypothesis:
        h = _hyp(edge_id)
        h.params.update(
            {
                "dataset": "cores",
                "trigger_column": col,
                "trigger_op": ">",
                "trigger_threshold": 95.0,
                "family": "vol_pricing",
                "readiness": "runnable",
                "structure": "iron_condor",
                "universe": universe,
            }
        )
        return h

    # Campaign A: universe with NO data -> gate blocks (materialized=False).
    a = runner.run(_mk("VERIFY-memo-a", ["NODATA"]), regime_conditioning=False)
    assert a.status == "blocked_on_data"
    # Campaign B on the SAME runner: same dataset, universe WITH data -> must RUN.
    # Under the old cache-negatives behaviour it would inherit A's False and block.
    b = runner.run(_mk("VERIFY-memo-b", ["HASDATA"]), regime_conditioning=False)
    assert b.status == "ok"
