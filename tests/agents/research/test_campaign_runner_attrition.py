"""Per-step cleaning-attrition accounting on the campaign artifact (#57).

Institutional criterion #57 ("published step-by-step cleaning rules with
attrition accounting") was PARTIAL: the intake path dropped rows at four
distinct steps — a ticker whose dataset lacks the trigger column, the trigger
predicate, the LOCK-031 per-day dedup, and the discovery/OOS window partition —
without recording how many rows each step removed or why.

This drives a multi-ticker fixture with a KNOWN drop at every step and pins the
ordered ``attrition`` waterfall the runner now writes into the campaign
artifact. The record is additive persistence only: it feeds NO gate verdict,
gate constant, DSR input, or ledger schema. The four-metric ship rule reads
none of it — asserted here by proving the priced series the gate consumes is
exactly the survivor count the waterfall ends on, and that ``CampaignResult``
carries no attrition field.
"""

from __future__ import annotations

import datetime as dt
import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.types import CampaignResult, Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 3, 31))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 9, 30))


def _attrition_iv_loader(
    ticker: str, dataset: str, *, start: dt.date, end: dt.date
) -> pd.DataFrame | None:
    """Three tickers, each engineered to shed rows at a specific step.

    AAA (5 rows): a same-day duplicate (dedup drop), a sub-threshold row
    (threshold drop), a gap-window row (window_partition drop), plus one
    discovery and one OOS survivor. BBB (2 rows): one discovery survivor + one
    sub-threshold row. CCC (2 rows): frame loads but LACKS the trigger column
    (missing_trigger_column drop). Predicate is ``sig > 90``.
    """
    if ticker == "AAA":
        return pd.DataFrame(
            {
                "trade_date": [
                    dt.date(2023, 1, 10),  # 95 -> discovery survivor
                    dt.date(2023, 1, 10),  # 92 -> same-day dup, dedup drop
                    dt.date(2023, 2, 15),  # 80 -> below threshold, threshold drop
                    dt.date(2023, 5, 1),  # 99 -> in the gap, window drop
                    dt.date(2023, 8, 1),  # 97 -> OOS survivor
                ],
                "sig": [95.0, 92.0, 80.0, 99.0, 97.0],
            }
        )
    if ticker == "BBB":
        return pd.DataFrame(
            {
                "trade_date": [
                    dt.date(2023, 3, 20),  # 91 -> discovery survivor
                    dt.date(2023, 9, 15),  # 70 -> below threshold, threshold drop
                ],
                "sig": [91.0, 70.0],
            }
        )
    if ticker == "CCC":
        # Loads, but the trigger column is absent -> missing_trigger_column.
        return pd.DataFrame(
            {
                "trade_date": [dt.date(2023, 2, 1), dt.date(2023, 8, 15)],
                "other_col": [1.0, 2.0],
            }
        )
    return None


def _fake_sim(triggers: pd.DataFrame, **_kwargs: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-ATTRITION",
        sleeve_id="SIM-attrition",
        edge_id="EDGE-ATTRITION-TEST",
        mechanism="hermetic attrition fixture (#57): known drop at every intake step",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "correlation_id": "CAMP-ATTRITION0001",
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "sig",
            "trigger_op": ">",
            "trigger_threshold": 90.0,
            "structure": "iron_condor",
            "universe": ("AAA", "BBB", "CCC"),
        },
    )


def _run(tmp_path: Path) -> CampaignResult:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_attrition_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    return runner.run(_hyp(), regime_conditioning=False)


# Every intake step drops a known number of rows: 9 loaded -> 2 lack the
# column -> 2 fail the predicate -> 1 same-day dup -> 1 in the window gap.
_EXPECTED_ATTRITION = [
    {
        "step": "loaded",
        "n_in": 9,
        "n_dropped": 0,
        "reason": "rows loaded from the ORATS lake across the resolved universe "
        "(pre-cleaning intake)",
    },
    {
        "step": "missing_trigger_column",
        "n_in": 9,
        "n_dropped": 2,
        "reason": "ticker dataset lacked the trigger column cores.sig",
    },
    {
        "step": "threshold_filter",
        "n_in": 7,
        "n_dropped": 2,
        "reason": "signal did not cross the trigger predicate cores.sig > 90.0",
    },
    {
        "step": "dedup_per_trade_date",
        "n_in": 5,
        "n_dropped": 1,
        "reason": "multiple same-day threshold crossings collapsed to one entry "
        "per (ticker, trade_date) (LOCK-031)",
    },
    {
        "step": "window_partition",
        "n_in": 4,
        "n_dropped": 1,
        "reason": "signal date fell outside both the discovery and OOS windows",
    },
]


def _artifact(result: CampaignResult) -> dict:
    return json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())


def test_attrition_waterfall_recorded_on_artifact(tmp_path: Path) -> None:
    result = _run(tmp_path)
    attrition = _artifact(result)["attrition"]
    assert attrition == _EXPECTED_ATTRITION


def test_attrition_waterfall_reconciles(tmp_path: Path) -> None:
    """Each step's ``n_in`` equals the prior step's survivor count, and the
    final survivor count equals the priced sample the gate consumes."""
    result = _run(tmp_path)
    attrition = _artifact(result)["attrition"]
    survivors = attrition[0]["n_in"]
    for step in attrition:
        assert step["n_in"] == survivors, f"waterfall broke at {step['step']!r}"
        survivors = step["n_in"] - step["n_dropped"]
    # The last step's survivors are exactly the priced discovery+OOS events.
    assert survivors == len(result.net_pnls) + len(result.oos_net_stopfill)
    assert len(result.net_pnls) == 2  # AAA 2023-01-10, BBB 2023-03-20
    assert len(result.oos_net_stopfill) == 1  # AAA 2023-08-01


def test_attrition_is_report_only_no_gate_field(tmp_path: Path) -> None:
    """The record is additive artifact persistence only: it is NOT a
    CampaignResult field, so no gate/ledger consumer can read it."""
    result = _run(tmp_path)
    assert not hasattr(result, "attrition")
    # The gate-input series are unchanged by the accounting.
    assert result.status == "ok"
    assert result.n_study == 1


_STEP_ORDER = [
    "loaded",
    "missing_trigger_column",
    "threshold_filter",
    "dedup_per_trade_date",
    "window_partition",
]


def _grid_hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-ATTRITION-GRID",
        sleeve_id="SIM-attrition",
        edge_id="EDGE-ATTRITION-GRID",
        mechanism="hermetic attrition fixture (#57): per-cell intake waterfall",
        as_of=datetime(2023, 1, 1, tzinfo=UTC),
        params={
            "correlation_id": "CAMP-ATTRITIONGRID1",
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "sig",
            "trigger_op": ">",
            "trigger_threshold": None,
            "trigger_threshold_grid": [90.0, 95.0],
            "structure": "iron_condor",
            "universe": ("AAA", "BBB", "CCC"),
        },
    )


def test_grid_records_per_cell_and_gate_attrition(tmp_path: Path) -> None:
    """The grid artifact carries a top-level attrition (the gate cell's) plus
    one waterfall per cell — every cell's own family sheds rows differently."""
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_attrition_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_sim,
        binom_test=lambda _k, _n, _p: 0.5,
        artifact_dir=tmp_path / "art",
        coverage_registry_path=tmp_path / "absent_registry.yaml",
    )
    art = _artifact(runner.run(_grid_hyp(), regime_conditioning=False))

    cells = art["grid"]["cells"]
    assert [c["threshold"] for c in cells] == [90.0, 95.0]
    # Every cell records the ordered 5-step waterfall.
    for c in cells:
        assert [s["step"] for s in c["attrition"]] == _STEP_ORDER
    # Cell thr=90 sheds one sub-threshold row (80, 70) per its predicate;
    # cell thr=95 sheds five (only 99, 97 survive) — the families differ.
    thr90 = next(c for c in cells if c["threshold"] == 90.0)
    thr95 = next(c for c in cells if c["threshold"] == 95.0)
    assert next(s for s in thr90["attrition"] if s["step"] == "threshold_filter")["n_dropped"] == 2
    assert next(s for s in thr95["attrition"] if s["step"] == "threshold_filter")["n_dropped"] == 5
    # The top-level attrition mirrors the GATE cell's (matches sim_skips shape).
    gate_thr = art["grid"]["gate_threshold"]
    gate_cell = next(c for c in cells if c["threshold"] == gate_thr)
    assert art["attrition"] == gate_cell["attrition"]
