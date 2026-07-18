"""Snapshot + section tests for the memo composer (PR-REPORT-UPGRADE-036).

Fully deterministic: every input is a fixed dataclass and ``now`` is pinned, so
the composed markdown is byte-stable. Regenerate the golden with
``UPDATE_SNAPSHOTS=1 pytest tests/agents/research/memo/test_composer.py``.
"""

from __future__ import annotations

import math
import os
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.memo.composer import compose_memo
from optionsr.agents.research.memo.critique import CritiqueBundle
from optionsr.agents.research.memo.empirics import EmpiricalSummary
from optionsr.agents.research.memo.literature import LiteratureNote
from optionsr.agents.research.types import (
    BoardOutcome,
    BoardVerdict,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.lib.afml.lo_sharpe import LoSharpeResult

_NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)
_CID = "CAMP-FIXED-0001"
_SNAPSHOT = Path(__file__).parent / "snapshots" / "full_memo.md"

_SECTIONS = (
    "## Executive summary",
    "## 1. Hypothesis & mechanism",
    "## 2. Literature & prior",
    "## 3. Edge spec",
    "## 4. Deterministic gate",
    "## 5. Empirical analysis",
    "## 6. Sharpe bootstrap CI",
    "## 7. Nearest cemetery analog",
    "## 8. Board critique",
    "## 9. Calibration & next step",
)


def _hyp() -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H-fixed",
        sleeve_id="EDGE-TEST-memo",
        edge_id="EDGE-TEST-memo",  # not in the seed table -> spec fields come from params
        mechanism="Short the variance risk premium via iron condors when implied runs rich.",
        as_of=_NOW,
        params={
            "trigger": "monies_forecast.iv_fcst_ratio > 1.15",
            "confirmation": "iv_pctile_1y elevated",
            "structure": "iron_condor",
            "stops": "STOP -200% credit; SCALE +50% credit; force-close 5 DTE",
            "sample_target": "25",
        },
    )


def _campaign(n_study: int = 1) -> CampaignResult:
    return CampaignResult(
        hypothesis_id="H-fixed",
        sleeve_id="EDGE-TEST-memo",
        correlation_id=_CID,
        artifact_uri="file:///tmp/fixed.json",
        n_study=n_study,
        net_pnls=[1.0, -1.0],
        edges=[1.0, 1.0],
        event_times=[_NOW, _NOW],
        oos_net_stopfill=[1.0],
        oos_event_times=[_NOW],
        binom_p=0.1,
    )


def _gate() -> GateOutcome:
    return GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAIL",
        metrics={
            "auc": 0.69,
            "path_ic": 0.49,
            "dsr": float("nan"),
            "net_sharpe": 0.21,
            "oos_net_sharpe": 1.26,
            "oos_dsr": 0.83,
            "min_btl_events": 0.0,
        },
        reason="discovery DSR nan; net Sharpe below 1.0",
    )


def _empirics() -> EmpiricalSummary:
    return EmpiricalSummary(
        per_ticker={
            "AAA": {"n": 12.0, "mean_pnl": 3.2, "hit_rate": 0.6, "sharpe": 0.4},
            "BBB": {"n": 9.0, "mean_pnl": -1.1, "hit_rate": 0.44, "sharpe": -0.2},
        },
        pnl_distribution={
            "mean": 1.5,
            "median": 1.0,
            "std": 4.2,
            "skew": 0.3,
            "kurt": -0.5,
            "min": -8.0,
            "max": 12.0,
            "p5": -6.0,
            "p95": 9.5,
        },
        drawdown={"max_dd": 14.0, "max_dd_duration_days": 21.0, "recovery_days": 9.0},
        sharpe_bootstrap_ci=(-0.10, 0.36, 0.82),
        is_oos_coherence={
            "is_sharpe": 0.36,
            "oos_sharpe": 0.30,
            "ratio": 0.83,
            "sign_agreement": 1.0,
        },
        cost_sensitivity={0.5: 2.0, 1.0: 1.5, 1.5: 1.0, 2.0: 0.5},
        capacity_sketch={"avg_contracts": 1.0, "peak_concurrent": 2.0, "est_capacity_usd": 20000.0},
        nearest_cemetery={
            "signal_id": "EDGE-01-ivfcst-revert-short",
            "reason": "gate FAIL (research_loop)",
            "sharpe": "nan",
            "similarity_note": "2 shared edge-id token(s) with this campaign's sleeve",
        },
        lo_sharpe=LoSharpeResult(
            naive_sharpe=0.36,
            q=12,
            autocorrelations=(0.12, 0.05, 0.02, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
            eta=0.90 * math.sqrt(12),
            correction_factor=0.90,
            naive_annualized_sharpe=math.sqrt(12) * 0.36,
            lo_annualized_sharpe=0.90 * math.sqrt(12) * 0.36,
        ),
    )


def _charts() -> dict[str, object]:
    return {
        name: Path(f"./{_CID}/{name}.png")
        for name in (
            "equity_curve",
            "return_histogram",
            "drawdown",
            "per_ticker_bar",
            "cost_sensitivity",
        )
    }


def _literature() -> LiteratureNote:
    return LiteratureNote(
        prior_strength="moderate",
        supporting_refs=["Bakshi & Kapadia 2003 — index variance risk premium is negative"],
        contradicting_refs=["Some 2019 — VRP compresses post-2010"],
        analogs=["short straddle carry", "VIX futures roll-down"],
        ex_ante_summary="The variance risk premium is a documented, durable premium.",
    )


def _critique() -> CritiqueBundle:
    board = BoardOutcome(
        verdicts=(
            BoardVerdict(
                role="auditor", verdict="PASS", report_uri="mem://a", rationale="AFML clean."
            ),
            BoardVerdict(
                role="tester", verdict="CONCERNS", report_uri="mem://t", rationale="Thin sample."
            ),
            BoardVerdict(
                role="risk", verdict="PASS", report_uri="mem://r", rationale="Risk bounded."
            ),
        )
    )
    return CritiqueBundle(board=board, framing="gate-fail")


def _compose(n_study: int = 1) -> str:
    return compose_memo(
        hypothesis=_hyp(),
        campaign=_campaign(n_study=n_study),
        gate=_gate(),
        empirics=_empirics(),
        charts=_charts(),
        literature=_literature(),
        critique=_critique(),
        outcome="gate_fail",
        correlation_id=_CID,
        now=_NOW,
    )


def test_full_memo_matches_snapshot() -> None:
    memo = _compose()
    if os.environ.get("UPDATE_SNAPSHOTS"):
        _SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        _SNAPSHOT.write_text(memo, encoding="utf-8")
    assert _SNAPSHOT.is_file(), "snapshot missing; regenerate with UPDATE_SNAPSHOTS=1"
    assert memo == _SNAPSHOT.read_text(encoding="utf-8")


def test_memo_has_all_nine_sections() -> None:
    memo = _compose()
    for section in _SECTIONS:
        assert section in memo, f"missing section: {section}"
    for sub in ("### 5.1", "### 5.6", "### 8.1 Auditor", "### 8.3 Risk"):
        assert sub in memo


def test_minbtl_na_when_single_study() -> None:
    assert "N/A (n_study=1)" in _compose(n_study=1)


def test_minbtl_numeric_when_multiple_study() -> None:
    memo = _compose(n_study=2)
    assert "N/A (n_study=1)" not in memo
    assert "minBTL events | 0.0" in memo  # numeric render at n_study>=2


def test_lo_serial_correlation_line_is_reported_not_a_gate() -> None:
    memo = _compose()
    # The Lo (2002) line sits in §6 next to the naive Sharpe / bootstrap CI and
    # is explicitly labeled report-only (never a gate input).
    assert "Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate)" in memo
    assert "correction factor = 0.9000" in memo
    assert "positive serial correlation deflates the annualized Sharpe" in memo


def _strong_campaign(n_study: int) -> CampaignResult:
    # 37 wins of +1.0, 13 losses of -1.0 over 50 events -> a moderate per-event
    # Sharpe whose Harvey-Liu haircut is PARTIAL (not the 0.0 no-op branch), so the
    # rendered value exercises the real inverse-normal map.
    return CampaignResult(
        hypothesis_id="H-fixed",
        sleeve_id="EDGE-TEST-memo",
        correlation_id=_CID,
        artifact_uri="file:///tmp/fixed.json",
        n_study=n_study,
        net_pnls=[1.0] * 37 + [-1.0] * 13,
        edges=[1.0] * 50,
        event_times=[_NOW] * 50,
        oos_net_stopfill=[1.0],
        oos_event_times=[_NOW],
        binom_p=0.01,
    )


def test_haircut_line_report_only_with_hand_computed_value() -> None:
    # Hand-computed Harvey & Liu (2015) Bonferroni haircut on net=[+1]*37+[-1]*13:
    #   per-event Sharpe = mean/std(ddof=1) = 0.12 / 0.22147... = 0.54170
    #   t     = 0.54170 * sqrt(50)            = 3.83035
    #   p     = norm.sf(t)                    = 6.40e-5
    #   p_adj = min(1, 25 * p)               = 0.0016009  -> "0.0016"
    #   t_adj = norm.ppf(1 - p_adj)          = 2.94781
    #   haircut = 0.54170 * (t_adj / t)      = 0.41686    -> "0.4169"
    #   ratio   = 1 - t_adj / t              = 0.23044    -> "0.2304"
    memo = compose_memo(
        hypothesis=_hyp(),
        campaign=_strong_campaign(n_study=25),
        gate=_gate(),
        empirics=_empirics(),
        charts=_charts(),
        literature=_literature(),
        critique=_critique(),
        outcome="gate_fail",
        correlation_id=_CID,
        now=_NOW,
    )
    assert "Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):" in memo
    assert "0.4169 on the per-observation (DSR) scale" in memo
    assert "observed per-event Sharpe 0.5417" in memo
    assert "N = 25 simultaneous trials" in memo
    assert "haircut ratio 0.2304" in memo
    assert "adjusted p = 0.0016" in memo
    assert "report-only, it does NOT change the gate verdict" in memo
    # report-only: the binding verdict rendered above is unchanged (the gate's own).
    assert "**Verdict:** FAIL (advanced=False)" in memo
