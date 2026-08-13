"""B3 (R1 stage 2, SESSION-27 add.18 B-queue): per-event persistence.

The EDGE-15 test audit found the artifact persists LESS than the gate
consumes: the per-event edges/score series was never written (AUC/path-IC
unrecomputable from the artifact — two of four ship-rule legs rested on
in-memory data), no per-event ticker labels exist (concentration
unanswerable), and exit reasons were unrepresentable. B3 makes the artifact
self-sufficient:

* ``per_trial.<leg>`` gains ``edges``, ``tickers``, ``exit_reasons`` —
  aligned with ``net_pnls`` — on BOTH writer paths (single + grid cells).
* ``CampaignResult`` gains ``event_tickers`` / ``oos_event_tickers`` /
  ``oos_edges``; ``compute_empirics`` auto-consumes ``event_tickers`` so the
  memo per-ticker split becomes real (the empirics socket's "future caller").
* the artifact gains a campaign-level ``feature_snapshot`` (thin: the
  trigger column for lake datasets; every non-bookkeeping score column for
  ``system:`` datasets — the P2 meta-labeler's training substrate).

Persistence-only: NO gate verdict, gate constant, or ledger schema reads the
new blocks.
"""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)
_PNL_CYCLE = [1.0 / 3.0, -2.0 / 7.0, 5.0 / 11.0, -3.0 / 13.0, 7.0 / 17.0]


def _hyp(
    *,
    edge_id: str = "EDGE-B3-TEST",
    dataset: str = "cores",
    trigger_column: str = "sig",
    universe: tuple[str, ...] = ("SPY", "QQQ"),
    threshold: float = 95.0,
    grid: list[float] | None = None,
    cid: str = "CAMP-B3TEST00000001",
) -> Hypothesis:
    params: dict[str, object] = {
        "correlation_id": cid,
        "family": "vol_pricing",
        "readiness": "runnable",
        "dataset": dataset,
        "trigger_column": trigger_column,
        "trigger_op": ">",
        "structure": "iron_condor",
        "universe": universe,
    }
    if grid is not None:
        params["trigger_threshold"] = None
        params["trigger_threshold_grid"] = grid
    else:
        params["trigger_threshold"] = threshold
    return Hypothesis(
        hypothesis_id="H-B3",
        sleeve_id="SIM-b3",
        edge_id=edge_id,
        mechanism="B3 per-event persistence fixture",
        as_of=_NOW,
        params=params,
    )


def _two_ticker_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    """SPY: 3 discovery + 2 OOS signals; QQQ: 1 discovery + 1 OOS."""
    rows = {
        "SPY": [
            ("2023-02-01", 96.0),
            ("2023-03-01", 97.5),
            ("2023-04-03", 98.0),
            ("2023-08-01", 99.0),
            ("2023-09-01", 96.5),
        ],
        "QQQ": [("2023-05-01", 97.0), ("2023-10-02", 98.5)],
    }.get(ticker, [])
    return pd.DataFrame({"trade_date": [r[0] for r in rows], "sig": [r[1] for r in rows]})


def _sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [_PNL_CYCLE[i % len(_PNL_CYCLE)] for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _sim_with_exits(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl, skips = _sim(triggers, **_kwargs)
    pnl["exit_date"] = [
        pd.Timestamp(d) + pd.Timedelta(days=5) for d in pd.to_datetime(pnl["trade_date"])
    ]
    pnl["settle_mode"] = ["mtm_chain" if i % 2 == 0 else "intrinsic_exit" for i in range(len(pnl))]
    return pnl, skips


def _make_runner(tmp_path: Path, **overrides: object) -> EdgeCampaignRunner:
    defaults: dict[str, object] = {
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "iv_loader": _two_ticker_loader,
        "chain_loader": lambda _t, _d: None,
        "underlying_loader": lambda _t, _d: None,
        "ic_sim": _sim,
        "binom_test": lambda _k, _n, _p: 0.04,
        "artifact_dir": tmp_path / "art",
    }
    defaults.update(overrides)
    return EdgeCampaignRunner(**defaults)  # type: ignore[arg-type]


def _artifact(result_uri: str) -> dict:
    return json.loads(Path(result_uri.removeprefix("file://")).read_text(encoding="utf-8"))


# --- per_trial gains edges / tickers / exit_reasons (single path) -------------


def test_single_artifact_per_trial_carries_edges_and_tickers(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    assert result.status == "ok"
    assert len(result.net_pnls) == 4 and len(result.oos_net_stopfill) == 3

    per_trial = _artifact(result.artifact_uri)["per_trial"]
    for leg, n in (("discovery", 4), ("oos", 3)):
        block = per_trial[leg]
        assert len(block["edges"]) == n == len(block["net_pnls"])
        assert len(block["tickers"]) == n
        assert all(isinstance(t, str) for t in block["tickers"])
    # Discovery edges round-trip the result's gate-consumed series exactly.
    assert per_trial["discovery"]["edges"] == result.edges
    # OOS edges are REAL |sig - threshold| magnitudes, not zeros/discards:
    # OOS signals 99.0, 96.5 (SPY), 98.5 (QQQ) vs threshold 95.0.
    assert sorted(per_trial["oos"]["edges"]) == sorted([4.0, 1.5, 3.5])
    # Ticker labels reflect the fixture's mix.
    assert set(per_trial["discovery"]["tickers"]) == {"SPY", "QQQ"}


def test_exit_reasons_ride_when_the_sim_reports_them(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path, ic_sim=_sim_with_exits)
    result = runner.run(_hyp(), regime_conditioning=False)
    block = _artifact(result.artifact_uri)["per_trial"]["discovery"]
    assert len(block["exit_reasons"]) == len(block["net_pnls"])
    assert set(block["exit_reasons"]) <= {"mtm_chain", "intrinsic_exit"}
    assert not any(r is None for r in block["exit_reasons"])


def test_exit_reasons_null_when_the_sim_self_determines_the_hold(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    block = _artifact(result.artifact_uri)["per_trial"]["discovery"]
    assert block["exit_reasons"] == [None] * len(block["net_pnls"])


# --- the acceptance bar: AUC / path-IC recomputable from the artifact alone ---


def test_auc_is_recomputable_from_the_artifact_alone(tmp_path: Path) -> None:
    from optionsr.lib.afml.gates import _auc

    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    disc = _artifact(result.artifact_uri)["per_trial"]["discovery"]

    art_pnls = np.asarray(disc["net_pnls"], dtype=float)
    art_edges = np.asarray(disc["edges"], dtype=float)
    mem_pnls = np.asarray(result.net_pnls, dtype=float)
    mem_edges = np.asarray(result.edges, dtype=float)

    assert np.array_equal(art_pnls, mem_pnls) and np.array_equal(art_edges, mem_edges)
    art_auc = _auc((art_pnls > 0).astype(int), art_edges)
    mem_auc = _auc((mem_pnls > 0).astype(int), mem_edges)
    assert art_auc == mem_auc


# --- CampaignResult + memo socket ---------------------------------------------


def test_result_carries_event_tickers_and_oos_edges(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    assert result.event_tickers is not None and len(result.event_tickers) == 4
    assert result.oos_event_tickers is not None and len(result.oos_event_tickers) == 3
    assert result.oos_edges is not None and len(result.oos_edges) == 3
    assert set(result.event_tickers) == {"SPY", "QQQ"}


def test_compute_empirics_auto_consumes_event_tickers(tmp_path: Path) -> None:
    from optionsr.agents.research.memo.empirics import compute_empirics

    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    summary = compute_empirics(result, None)
    # Two tickers in the fixture -> a REAL per-ticker split (dict keyed by
    # ticker), not the single pooled sleeve bucket the pre-B3 callers produced.
    assert set(summary.per_ticker) == {"SPY", "QQQ"}
    assert summary.per_ticker["SPY"]["n"] == 3.0
    assert summary.per_ticker["QQQ"]["n"] == 1.0


# --- feature snapshot ---------------------------------------------------------


def test_feature_snapshot_lake_path_captures_the_trigger_column(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    snap = _artifact(result.artifact_uri)["feature_snapshot"]
    assert snap["columns"] == ["sig"]
    n = len(snap["ticker"])
    assert n == len(snap["trade_date"]) == len(snap["values"]["sig"])
    # Every priced (ticker, trade_date) is covered by the snapshot.
    per_trial = _artifact(result.artifact_uri)["per_trial"]
    snap_keys = set(zip(snap["ticker"], snap["trade_date"], strict=True))
    for leg in ("discovery", "oos"):
        times = [t[:10] for t in per_trial[leg]["event_times"]]
        for tk, d in zip(per_trial[leg]["tickers"], times, strict=True):
            assert (tk, d) in snap_keys


def test_feature_snapshot_system_path_captures_all_feature_columns(tmp_path: Path) -> None:
    def _system_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        rows = [("2023-02-01", 72.0, 1.5), ("2023-03-01", 80.0, 2.5), ("2023-08-01", 75.0, 0.5)]
        return pd.DataFrame(
            {
                "trade_date": [r[0] for r in rows],
                "system_score": [r[1] for r in rows],
                "trend_qual": [r[2] for r in rows],
            }
        )

    # A REGISTERED system id (effective_readiness resolves system: datasets
    # RUNNABLE only while the id is in SYSTEM_SCORES); the loader stub keeps
    # the test hermetic — no sleeve code runs.
    runner = _make_runner(tmp_path, system_loader=_system_loader)
    result = runner.run(
        _hyp(
            dataset="system:weekly_wires",
            trigger_column="system_score",
            universe=("SPY",),
            threshold=70.0,
        ),
        regime_conditioning=False,
    )
    assert result.status == "ok"
    snap = _artifact(result.artifact_uri)["feature_snapshot"]
    assert snap["columns"] == ["system_score", "trend_qual"]
    assert len(snap["values"]["trend_qual"]) == len(snap["ticker"]) == 3


# --- the merge-collision regression (dual-review MAJOR, fixed) ----------------


def test_colliding_feature_column_names_cannot_corrupt_the_series(tmp_path: Path) -> None:
    """A system score frame with columns named net_pnl / exit_date /
    settle_mode / exit_reason must NOT crash the campaign or corrupt the
    persisted exit record: _series merges only the bookkeeping columns; the
    full frame feeds the feature snapshot alone (review reproduction: pandas
    suffix collisions crashed on net_pnl and silently nulled exit_times)."""

    def _colliding_loader(
        ticker: str, dataset: str, *, start: dt.date, end: dt.date
    ) -> pd.DataFrame:
        rows = [("2023-02-01", 72.0), ("2023-03-01", 80.0), ("2023-08-01", 75.0)]
        return pd.DataFrame(
            {
                "trade_date": [r[0] for r in rows],
                "system_score": [r[1] for r in rows],
                "net_pnl": [999.0] * 3,
                "exit_date": ["2099-01-01"] * 3,
                "settle_mode": ["FEATURE_NOT_A_DISPOSITION"] * 3,
                "exit_reason": ["FEATVAL"] * 3,
            }
        )

    runner = _make_runner(tmp_path, system_loader=_colliding_loader, ic_sim=_sim_with_exits)
    result = runner.run(
        _hyp(
            dataset="system:weekly_wires",
            trigger_column="system_score",
            universe=("SPY",),
            threshold=70.0,
        ),
        regime_conditioning=False,
    )
    assert result.status == "ok"  # net_pnl collision no longer crashes
    block = _artifact(result.artifact_uri)["per_trial"]["discovery"]
    # The SIM's dispositions and exits survive; the feature values do not
    # masquerade as them.
    assert set(block["exit_reasons"]) <= {"mtm_chain", "intrinsic_exit"}
    assert not any(t is None for t in block["exit_times"])
    assert "2099-01-01" not in str(block["exit_times"])
    # The colliding names still land where they belong: the feature snapshot.
    snap = _artifact(result.artifact_uri)["feature_snapshot"]
    assert "net_pnl" in snap["columns"] and snap["values"]["net_pnl"][0] == 999.0


def test_feature_snapshot_carries_its_population_note(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path)
    result = runner.run(_hyp(), regime_conditioning=False)
    snap = _artifact(result.artifact_uri)["feature_snapshot"]
    assert "population" in snap and "union" in snap["population"]


# --- verifier round: strict-JSON safety + memo-note truth ---------------------


def test_non_finite_values_persist_as_null_and_artifact_is_strict_json(tmp_path: Path) -> None:
    """B3 verifier finding: ±inf passed _cell's NaN-only guard and
    _per_trial_leg's float() casts, writing non-standard 'Infinity' tokens —
    the durable artifact was rejected by any strict JSON parser. Non-finite
    floats now persist as null on BOTH new surfaces (the established
    'NaN is not JSON' convention, _per_event_sharpe)."""

    def _inf_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        rows = [("2023-02-01", float("inf")), ("2023-03-01", 97.5), ("2023-08-01", 99.0)]
        return pd.DataFrame(
            {
                "trade_date": [r[0] for r in rows],
                "sig": [r[1] for r in rows],
            }
        )

    runner = _make_runner(tmp_path, iv_loader=_inf_loader)
    result = runner.run(_hyp(universe=("SPY",)), regime_conditioning=False)
    assert result.status == "ok"
    raw = Path(result.artifact_uri.removeprefix("file://")).read_text(encoding="utf-8")

    def _reject(token: str) -> float:
        raise ValueError(f"non-standard JSON constant: {token}")

    art = json.loads(raw, parse_constant=_reject)  # strict parse must succeed
    disc = art["per_trial"]["discovery"]
    # The inf-signal event's edge persists as null; the finite one is real.
    assert None in disc["edges"]
    assert any(isinstance(e, float) for e in disc["edges"])
    # The feature snapshot's inf value is null too.
    snap = art["feature_snapshot"]
    assert None in snap["values"]["sig"]


def test_memo_note_renders_only_for_labelless_results() -> None:
    from optionsr.agents.research.memo.composer import _empirics_section
    from optionsr.agents.research.memo.empirics import EmpiricalSummary

    def _summary(per_ticker: dict) -> EmpiricalSummary:
        return EmpiricalSummary(
            per_ticker=per_ticker,
            pnl_distribution={},
            drawdown={},
            sharpe_bootstrap_ci={},
            is_oos_coherence={},
            cost_sensitivity={},
            capacity_sketch={},
            nearest_cemetery=None,
        )

    class _Campaign:
        def __init__(self, tickers: list[str] | None, sleeve_id: str = "SIM-b3") -> None:
            self.event_tickers = tickers
            self.sleeve_id = sleeve_id

    real_single = _summary({"SPY": {"n": 3.0, "mean_pnl": 1.0, "hit_rate": 0.5, "sharpe": 0.1}})
    labelled = "\n".join(
        _empirics_section(real_single, None, "CID", campaign=_Campaign(["SPY"] * 3))
    )
    # A REAL one-name split must NOT carry the no-labels note.
    assert "no per-event ticker label" not in labelled

    # The pooled fallback (single bucket keyed by the SLEEVE id) keeps it.
    pooled = _summary({"SIM-b3": {"n": 3.0, "mean_pnl": 1.0, "hit_rate": 0.5, "sharpe": 0.1}})
    unlabelled = "\n".join(_empirics_section(pooled, None, "CID", campaign=_Campaign(None)))
    assert "no per-event ticker labels" in unlabelled


# --- grid path ----------------------------------------------------------------


def test_grid_cells_carry_edges_and_tickers(tmp_path: Path) -> None:
    runner = _make_runner(tmp_path, binom_test=lambda _k, _n, _p: 0.9)
    result = runner.run(_hyp(grid=[95.0, 97.0], universe=("SPY", "QQQ")), regime_conditioning=False)
    assert result.status == "ok"
    cells = _artifact(result.artifact_uri)["grid"]["cells"]
    assert len(cells) == 2
    for cell in cells:
        for leg in ("discovery", "oos"):
            block = cell["per_trial"][leg]
            n = len(block["net_pnls"])
            assert len(block["edges"]) == n
            assert len(block["tickers"]) == n
            assert len(block["exit_reasons"]) == n
