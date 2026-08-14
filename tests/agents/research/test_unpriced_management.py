"""Stopfill honesty — the ``oos_net_unmanaged`` alias + UNPRICED-MANAGEMENT flag.

BACKTEST_WFV_AUDIT_2026-08-04 G2(a), ALIAS + FLAG ONLY:

- the gate keeps reading the EXACT series it read before (``oos_net_stopfill``),
  byte-identical values, identical verdict — pinned here by running the same
  hermetic fixture campaign and asserting the gate outcome equals the one
  computed from a pre-change-shaped CampaignResult carrying the same series;
- ``CampaignResult.oos_net_unmanaged`` is a pure read-only alias of the stored
  field (same object);
- a spec that pre-registers stop/management prose gets a LOUD
  ``unpriced_management`` artifact block and a loud memo/report line — never a
  rejection (reject-mode is an operator option documented in the
  ``research.unpriced_management`` module docstring);
- specs without management prose produce artifacts/reports with NO new
  field/line (byte-identical posture for the flag-off path).
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import math
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
from optionsr.agents.research.gate import evaluate_gate
from optionsr.agents.research.reports import write_edge_report
from optionsr.agents.research.types import CampaignResult, Hypothesis
from optionsr.agents.research.unpriced_management import (
    OOS_NET_HONEST_ALIAS,
    UNPRICED_MANAGEMENT_FLAG,
    management_prose,
    unpriced_management_artifact_block,
    unpriced_management_markdown_lines,
)

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)
_EDGE = "EDGE-02-ivpctile-extreme-short"  # seed spec with stops prose


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=_EDGE,
        edge_id=_EDGE,
        mechanism="a real mechanism statement for the test",
        as_of=_NOW,
    )


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    col = "iv_pctile_1y"
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", col])
    rows = [
        ("2023-02-01", 96.0),
        ("2023-03-01", 97.0),
        ("2023-04-01", 98.0),
        ("2023-08-01", 99.0),
        ("2023-09-01", 96.5),
    ]
    return pd.DataFrame({"trade_date": [r[0] for r in rows], col: [r[1] for r in rows]})


def _fake_ic_sim(triggers: pd.DataFrame, **_kw: object) -> tuple[pd.DataFrame, pd.DataFrame]:
    pnl = triggers[["ticker", "trade_date"]].copy()
    pnl["net_pnl"] = [10.0 * (i + 1) if i % 2 == 0 else -5.0 for i in range(len(pnl))]
    skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
    return pnl, skips


def _run_campaign(tmp_path: Path) -> CampaignResult:
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_fake_ic_sim,
        dv_sim=_fake_ic_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
    )
    return runner.run(_hyp(), regime_conditioning=False)


def _artifact(result: CampaignResult) -> dict:
    return json.loads(Path(result.artifact_uri.removeprefix("file://")).read_text())


# --- verdict identity: the gate reads the same series, byte-identical ---------


def test_gate_verdict_and_series_identical_to_pre_alias_shape(tmp_path: Path) -> None:
    result = _run_campaign(tmp_path)
    gate_now = evaluate_gate(result)

    # Rebuild the campaign as a TRUE pre-change-shaped result: a fresh frozen
    # dataclass carrying the same stored fields (old names only) but WITHOUT
    # the ``oos_net_unmanaged`` alias property. Routing it through the same
    # gate proves the gate reads ONLY the pre-change fields — if the gate (or
    # anything on its path) ever started depending on the alias, this shape
    # would raise AttributeError / diverge instead of trivially matching.
    pre_change_cls = dataclasses.make_dataclass(
        "PreAliasCampaignResult",
        [(f.name, f.type) for f in dataclasses.fields(CampaignResult)],
        frozen=True,
    )
    pre_shape = pre_change_cls(
        **{f.name: getattr(result, f.name) for f in dataclasses.fields(result)}
    )
    assert not hasattr(pre_shape, "oos_net_unmanaged")  # genuinely pre-change
    gate_pre = evaluate_gate(pre_shape)
    assert gate_now.verdict == gate_pre.verdict
    assert gate_now.advanced == gate_pre.advanced
    assert gate_now.stage_b_verdict == gate_pre.stage_b_verdict
    assert gate_now.delta1_verdict == gate_pre.delta1_verdict
    assert set(gate_now.metrics) == set(gate_pre.metrics)
    for key, value in gate_now.metrics.items():
        other = gate_pre.metrics[key]
        if isinstance(value, float) and math.isnan(value):
            assert isinstance(other, float) and math.isnan(other), key
        else:
            assert value == other, key

    # The artifact's persisted OOS per-trial series is byte-equal to the
    # gate-read series (no divergence between what is judged and what is
    # published).
    artifact = _artifact(result)
    assert artifact["per_trial"]["oos"]["net_pnls"] == result.oos_net_stopfill


def test_alias_is_the_same_object_and_old_name_fully_functional(tmp_path: Path) -> None:
    result = _run_campaign(tmp_path)
    assert result.oos_net_unmanaged is result.oos_net_stopfill  # pure alias
    assert result.oos_net_unmanaged == result.oos_net_stopfill
    assert OOS_NET_HONEST_ALIAS == "oos_net_unmanaged"
    # The stored field keeps its name (the gate router reads it verbatim).
    assert "oos_net_stopfill" in {f.name for f in dataclasses.fields(result)}


# --- the loud flag ------------------------------------------------------------


def test_artifact_flags_unpriced_management_for_stops_prose(tmp_path: Path) -> None:
    result = _run_campaign(tmp_path)  # EDGE-02 pre-registers stops prose
    artifact = _artifact(result)
    block = artifact["unpriced_management"]
    assert block["flag"] == UNPRICED_MANAGEMENT_FLAG
    assert block["priced"] is False
    assert block["stops_declared"]  # the pre-registered prose is echoed
    assert OOS_NET_HONEST_ALIAS in block["gate_series"]


def test_flag_never_rejects_the_campaign(tmp_path: Path) -> None:
    result = _run_campaign(tmp_path)
    assert result.status == "ok"  # flagged, NEVER rejected/blocked
    assert len(result.oos_net_stopfill) == 2  # priced exactly as before


def test_report_carries_loud_flag_line(tmp_path: Path) -> None:
    result = _run_campaign(tmp_path)
    gate = evaluate_gate(result)
    path = write_edge_report(
        reports_dir=tmp_path / "reports",
        hypothesis=_hyp(),
        campaign=result,
        gate=gate,
        board=None,
        outcome="gate_fail",
        correlation_id=result.correlation_id,
    )
    text = Path(path).read_text(encoding="utf-8")
    assert f"**{UNPRICED_MANAGEMENT_FLAG}:**" in text
    assert "hold-to-settlement" in text


# --- helper semantics ---------------------------------------------------------


def test_no_management_prose_means_no_flag() -> None:
    for empty in ("", None, "  ", "none", "(unspecified)", "N/A"):
        assert management_prose(empty) == ""
        assert unpriced_management_artifact_block(empty) is None
        assert unpriced_management_markdown_lines(empty) == []


def test_prose_is_flagged_verbatim() -> None:
    prose = "STOP -200% credit; SCALE +50% credit; force-close 5 DTE"
    block = unpriced_management_artifact_block(prose)
    assert block is not None and block["stops_declared"] == prose
    lines = unpriced_management_markdown_lines(prose)
    assert lines and UNPRICED_MANAGEMENT_FLAG in lines[0]


def test_legacy_report_suppresses_flag_and_discloses_managed_pricing(tmp_path: Path) -> None:
    """B1 review MAJOR (both lenses): the production loop wires the LEGACY
    report path (run_loop_cycle report_fn passes no memo inputs), which
    rendered the UNPRICED-MANAGEMENT flag unconditionally — a managed
    campaign's durable edge report asserted the opposite of its own artifact
    and memo. The legacy report now suppresses the flag when the campaign
    priced its management AND discloses the managed pricing in its place."""
    from dataclasses import replace

    result = _run_campaign(tmp_path)
    managed = replace(
        result,
        managed_memo={
            "system": "weekly_wires",
            "policy_sha256": "ab" * 32,
            "reference_lots": 1,
            "units": "net_pnl is $ PER SPREAD (net_managed_total / reference_lots)",
            "eod_marks_disclosure": "PRICED-AT-EOD-MARKS: ORATS SMV marks are end-of-day.",
            "censored": {"discovery": 0, "oos": 0},
            "deferred_tranches": {"discovery": 0, "oos": 0},
            "sensitivity_policy_sha256": None,
        },
    )
    gate = evaluate_gate(managed)
    path = write_edge_report(
        reports_dir=tmp_path / "reports_managed",
        hypothesis=_hyp(),
        campaign=managed,
        gate=gate,
        board=None,
        outcome="gate_fail",
        correlation_id=managed.correlation_id,
    )
    text = Path(path).read_text(encoding="utf-8")
    assert f"**{UNPRICED_MANAGEMENT_FLAG}:**" not in text
    assert "**MANAGED (R1):**" in text
    assert "weekly_wires" in text
    assert f"policy sha256 `{'ab' * 32}`" in text
    assert "PRICED-AT-EOD-MARKS" in text
