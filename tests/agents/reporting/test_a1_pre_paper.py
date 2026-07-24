"""Hermetic tests for the A1 pre-paper report writer (LOCK-029 am-1 §A9).

Covers: §A9 path shape, the READY-FOR-PAPER marker both ways (gate-advanced +
unanimous PASS -> yes; dissent / non-advanced gate -> no), the content
self-hash + sibling ``A1.sha256``, artifact hash rendering (real sha256 vs the
honest ``hash unavailable``), and the ``a1_from_cycle`` hash-computing seam.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.reporting import (
    HASH_LINE_PREFIX,
    HASH_UNAVAILABLE,
    a1_from_cycle,
    a1_report_path,
    write_a1_report,
)
from optionsr.agents.research.types import (
    BoardOutcome,
    BoardVerdict,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_REPO_ROOT = Path(__file__).resolve().parents[3]

_NOW = datetime(2026, 7, 10, 14, 30, tzinfo=UTC)

_METRICS = {"auc": 0.61, "path_ic": 0.052, "dsr": 0.97, "net_sharpe": 1.31}


def _hypothesis(sleeve_id: str = "SYS-H1-EXAMPLE") -> Hypothesis:
    return Hypothesis(
        hypothesis_id="HYP-0001",
        sleeve_id=sleeve_id,
        edge_id="EDGE-042",
        mechanism="Post-earnings VRP persists while dealers stay short gamma.",
        as_of=_NOW,
        params={
            "book": "H1",
            "dataset": "iv_surface",
            "structure": "debit_vertical",
            "trigger": "iv_surface.term_slope_30_90 > 0.02",
            "universe_policy": "liquid_chain",
            "universe": [],
        },
    )


def _gate(*, advanced: bool = True) -> GateOutcome:
    if advanced:
        return GateOutcome(
            verdict="ADVANCE",
            advanced=True,
            underpowered=False,
            stage_b_verdict="ADVANCE",
            delta1_verdict="SURVIVES",
            metrics=dict(_METRICS),
        )
    return GateOutcome(
        verdict="FAIL",
        advanced=False,
        underpowered=False,
        stage_b_verdict="FAIL",
        delta1_verdict="FAILS",
        metrics={"auc": 0.51, "path_ic": 0.01, "dsr": 0.20, "net_sharpe": 0.4},
        reason="stage-B four-metric gate FAIL",
    )


def _campaign() -> CampaignResult:
    return CampaignResult(
        hypothesis_id="HYP-0001",
        sleeve_id="SYS-H1-EXAMPLE",
        correlation_id="corr-abc123",
        artifact_uri="file:///tmp/campaign.json",
        n_study=5,
        net_pnls=[1.0, -0.5, 2.0, 0.25, -1.0],
        edges=[0.7, 0.4, 0.9, 0.6, 0.3],
        event_times=[_NOW, _NOW, _NOW, _NOW, _NOW],
        oos_net_stopfill=[0.4, -0.2, 0.8],
        oos_event_times=[_NOW, _NOW, _NOW],
        binom_p=0.03,
        coverage={"universe": ["AAPL", "MSFT"], "covered": True},
    )


def _coverage_yaml(tmp_path: Path) -> Path:
    path = tmp_path / "data_coverage.yaml"
    path.write_text(
        """
datasets:
  iv_surface:
    coverage_start: '2022-01-03'
    coverage_end: '2026-06-24'
    consumption_basis: 'EOD-derived -> t+1 entry (R9)'
    note: 'iv_surface v1 working window; v2 deep window in flight.'
  bars:
    coverage_start: '2016-07-05'
    coverage_end: '2026-07-02'
universe:
  known_debt: 'Residual liquidity-momentum bias (K49): frozen as-of discovery end.'
gaps:
  - id: test-hole
    dataset: iv_surface
    gap_start: '2022-01-03'
    gap_end: '2022-02-01'
    status: open
    note: 'fixture data hole'
""",
        encoding="utf-8",
    )
    return path


def _board(*, dissent_role: str | None = None) -> BoardOutcome:
    verdicts = []
    for role in ("auditor", "tester", "risk"):
        if role == dissent_role:
            verdicts.append(
                BoardVerdict(
                    role=role,
                    verdict="FAIL",
                    report_uri=f"optionsr_logs/board_reports/{role}.md",
                    rationale="reproduction diverged",
                )
            )
        else:
            verdicts.append(
                BoardVerdict(
                    role=role,
                    verdict="PASS",
                    report_uri=f"optionsr_logs/board_reports/{role}.md",
                )
            )
    return BoardOutcome(verdicts=tuple(verdicts))


def _write(tmp_path: Path, **overrides: object) -> Path:
    kwargs: dict[str, object] = dict(
        hypothesis=_hypothesis(),
        gate=_gate(),
        board=_board(),
        correlation_id="corr-abc123",
        memo_path=None,
        memo_sha256=None,
        artifact_uris=[],
        artifact_hashes={},
        metrics=dict(_METRICS),
        now=_NOW,
    )
    kwargs.update(overrides)
    return write_a1_report(tmp_path, **kwargs)  # type: ignore[arg-type]


def _split_self_hash(path: Path) -> tuple[str, str]:
    """Return (body-above-hash-line, embedded digest)."""
    text = path.read_text(encoding="utf-8")
    idx = text.rindex(HASH_LINE_PREFIX)
    body = text[:idx]
    embedded = text[idx + len(HASH_LINE_PREFIX) :].strip()
    return body, embedded


def test_path_shape_is_lock029_am1_a9(tmp_path: Path) -> None:
    path = _write(tmp_path)
    assert path == tmp_path / "promotion" / "SYS-H1-EXAMPLE" / "A1.md"
    assert path == a1_report_path(tmp_path, "SYS-H1-EXAMPLE")
    assert path.is_file()
    assert (path.parent / "A1.sha256").is_file()


def test_header_carries_strategy_correlation_timestamp(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    assert "# A1 pre-paper report — SYS-H1-EXAMPLE" in text
    assert "**Correlation id:** corr-abc123" in text
    assert _NOW.isoformat() in text
    assert "**Hypothesis:** HYP-0001" in text


def test_marker_yes_only_on_advance_plus_unanimous(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    assert "\nREADY-FOR-PAPER: yes\n" in text
    assert "READY-FOR-PAPER: no" not in text


def test_marker_no_on_board_dissent(tmp_path: Path) -> None:
    text = _write(tmp_path, board=_board(dissent_role="tester")).read_text(encoding="utf-8")
    assert "READY-FOR-PAPER: yes" not in text
    assert "READY-FOR-PAPER: no (" in text
    assert "tester=FAIL" in text
    assert "**Unanimous PASS:** False" in text


def test_marker_no_when_gate_did_not_advance(tmp_path: Path) -> None:
    text = _write(tmp_path, gate=_gate(advanced=False)).read_text(encoding="utf-8")
    assert "READY-FOR-PAPER: yes" not in text
    assert "READY-FOR-PAPER: no (gate did not advance: verdict=FAIL" in text
    assert "stage_b=FAIL" in text
    assert "delta1=FAILS" in text


def test_four_gate_metrics_and_verdicts_rendered(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    assert "**verdict:** ADVANCE (advanced=True)" in text
    assert "**stage-B verdict:** ADVANCE" in text
    assert "**delta-1 verdict:** SURVIVES" in text
    assert "**AUC:** 0.6100" in text
    assert "**path-IC:** 0.0520" in text
    assert "**DSR:** 0.9700" in text
    assert "**net Sharpe:** 1.3100" in text
    # R9(a) / LOCK-035 amendment 002 D2: the Board packet must disclose the
    # sigma_SR basis alongside the four-metric line.
    assert "estimation-noise sigma_SR (lower-bound hurdle)" in text


def test_complete_a1_sections_include_prereg_windows_stats_and_known_debt(tmp_path: Path) -> None:
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("# PREREG\n\nverbatim test plan", encoding="utf-8")
    text = _write(
        tmp_path,
        campaign=_campaign(),
        prereg_path=prereg,
        coverage_registry_path=_coverage_yaml(tmp_path),
        metrics={
            **_METRICS,
            "oos_net_sharpe": 1.22,
            "oos_dsr": 0.98,
        },
    ).read_text(encoding="utf-8")

    assert "## Strategy identity" in text
    assert "| book | H1 |" in text
    assert "policy=liquid_chain" in text
    assert "campaign_coverage_universe_n=2" in text
    assert "## Pre-registered plan (verbatim)" in text
    assert "# PREREG" in text
    assert "verbatim test plan" in text
    assert "## Metrics by window (with Wilson hit-rate bounds)" in text
    assert "| discovery / Stage-B | 5 | 3/5 |" in text
    assert "| disjoint OOS / delta-1 | 3 | 2/3 |" in text
    assert "## Per-trade summary statistics" in text
    assert "| discovery / Stage-B | 5.0000 |" in text
    assert "## Known-debt flags carried into paper" in text
    assert "K49 liquid-universe as-of bias" in text
    assert "Survivorship caveat" in text
    # R-8: the delisting-mid-hold exclusion convention is a standing A1 flag.
    assert "Delisting mid-hold convention (R-8)" in text
    assert "missing_underlying_close" in text
    assert "`sim_skips`" in text
    assert "iv_surface: EOD-derived -> t+1 entry (R9)" in text
    assert "test-hole" in text


def test_provenance_pins_costs_head_and_priced_structure_defaults(tmp_path: Path) -> None:
    # P-3 pin completion: config/costs.yaml sha256 + repo HEAD + the sim strike/
    # expiry defaults ACTUALLY priced when the spec leaves them None (debit_vertical
    # frozen defaults: 0.50/0.30 @ band 18-28, target 23, read from the sim source).
    costs = _REPO_ROOT / "config" / "costs.yaml"
    costs_sha = hashlib.sha256(costs.read_bytes()).hexdigest()
    text = _write(tmp_path, campaign=_campaign()).read_text(encoding="utf-8")
    assert "## Provenance pins" in text
    assert "config/costs.yaml sha256 (LOCK-005 cost model priced into the sim):" in text
    assert costs_sha in text
    assert "**repo HEAD (as of A1 render):**" in text
    assert "### Sim structure params priced" in text
    assert "Structure `debit_vertical` priced" in text
    assert "| long_delta | n/a | 0.5000 | sim frozen default |" in text
    assert "| short_delta | n/a | 0.3000 | sim frozen default |" in text
    assert "| target_dte | n/a | 23 | sim frozen default |" in text
    assert "| target_dte_low | n/a | 18 | sim frozen default |" in text
    assert "| target_dte_high | n/a | 28 | sim frozen default |" in text


def test_methodology_notes_dsr_and_fdr_cite_rulings(tmp_path: Path) -> None:
    # P-4/P-5 rulings surfaced in the A1 (the only tracked data-contract surface is
    # the dated audit-dir snapshot; placement is the A1 per the four-probe finding).
    text = _write(tmp_path, campaign=_campaign()).read_text(encoding="utf-8")
    assert "## Methodology notes (P-4/P-5 rulings)" in text
    assert "DSR trial-count semantics (LOCK-035; P-4," in text
    assert "the global trial-ledger count is ADVISORY-only" in text
    assert "scheduled as backlog E1" in text
    assert "Stage-A FDR procedure (P-5," in text
    assert "Benjamini-Hochberg" in text
    assert "positive-regression-dependence (PRDS)" in text
    assert "optionsr_logs/decisions/PHASE0_RULINGS_2026-07-16.md" in text


def test_known_debt_gains_early_assignment_and_llm_lookahead(tmp_path: Path) -> None:
    # (a) early-assignment for short legs; (b) LLM parametric look-ahead with the
    # generating model read from the registry claude_models block (read-only), and
    # the post-cutoff subsample row honestly DEFERRED (no cutoff recorded there).
    text = _write(
        tmp_path,
        campaign=_campaign(),
        coverage_registry_path=_coverage_yaml(tmp_path),
    ).read_text(encoding="utf-8")
    assert "Early assignment not modeled (short legs):" in text
    assert "LLM parametric look-ahead (generated hypotheses):" in text
    assert "generating model claude-fable-5, fallback claude-opus-4-8" in text
    assert "Memorization risk is MITIGATED" in text
    assert "post-cutoff OOS subsample:" in text
    assert "records NO knowledge_cutoff for the generating model" in text
    assert "DEFERRED pending a registry cutoff field" in text


def test_board_verdicts_rendered_per_role(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")
    for role in ("auditor", "tester", "risk"):
        assert f"### {role} — PASS" in text
        assert f"- **report:** optionsr_logs/board_reports/{role}.md" in text
        assert "- **errored:** False" in text
    assert "**Unanimous PASS:** True" in text


def test_self_hash_verifies_and_matches_sibling(tmp_path: Path) -> None:
    path = _write(tmp_path)
    body, embedded = _split_self_hash(path)
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == embedded
    assert (path.parent / "A1.sha256").read_text(encoding="utf-8").strip() == embedded


def test_self_hash_detects_tamper(tmp_path: Path) -> None:
    path = _write(tmp_path)
    body, embedded = _split_self_hash(path)
    tampered = body.replace("READY-FOR-PAPER: yes", "READY-FOR-PAPER: no (tampered)")
    assert hashlib.sha256(tampered.encode("utf-8")).hexdigest() != embedded


def test_artifact_hashes_rendered_or_honestly_unavailable(tmp_path: Path) -> None:
    text = _write(
        tmp_path,
        artifact_uris=["s3://bucket/run/artifact.parquet", "local/verdict.json"],
        artifact_hashes={"local/verdict.json": "ab" * 32},
    ).read_text(encoding="utf-8")
    assert f"- `s3://bucket/run/artifact.parquet` — sha256: {HASH_UNAVAILABLE}" in text
    assert f"- `local/verdict.json` — sha256: {'ab' * 32}" in text


def test_memo_identity_rendered(tmp_path: Path) -> None:
    memo = tmp_path / "memo.md"
    text = _write(tmp_path, memo_path=memo, memo_sha256="cd" * 32).read_text(encoding="utf-8")
    assert f"- **memo path:** {memo}" in text
    assert f"- **memo sha256:** {'cd' * 32}" in text
    # and the honest default when no memo exists
    text2 = _write(tmp_path).read_text(encoding="utf-8")
    assert "- **memo path:** (no memo)" in text2
    assert f"- **memo sha256:** {HASH_UNAVAILABLE}" in text2


def test_a1_from_cycle_hashes_memo_and_local_artifacts(tmp_path: Path) -> None:
    memo = tmp_path / "memo" / "EDGE-042_2026-07-10.md"
    memo.parent.mkdir(parents=True)
    memo.write_bytes(b"prereg memo bytes\n")
    artifact = tmp_path / "artifacts" / "verdict.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b'{"verdict": "ADVANCE"}\n')

    path = a1_from_cycle(
        tmp_path / "reports",
        hypothesis=_hypothesis(),
        gate=_gate(),
        board=_board(),
        correlation_id="corr-cycle-1",
        memo_path=memo,
        artifact_uris=[str(artifact), "s3://bucket/run/series.parquet"],
        now=_NOW,
    )
    assert path == tmp_path / "reports" / "promotion" / "SYS-H1-EXAMPLE" / "A1.md"
    text = path.read_text(encoding="utf-8")
    memo_digest = hashlib.sha256(memo.read_bytes()).hexdigest()
    artifact_digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    assert f"- **memo sha256:** {memo_digest}" in text
    assert f"- `{artifact}` — sha256: {artifact_digest}" in text
    assert f"- `s3://bucket/run/series.parquet` — sha256: {HASH_UNAVAILABLE}" in text
    assert "\nREADY-FOR-PAPER: yes\n" in text
    # self-hash still verifies on the from-cycle path
    body, embedded = _split_self_hash(path)
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == embedded


# --- P-2: the report-only CSCV PBO diagnostic line ----------------------------
def _campaign_with_pbo(pbo: dict[str, object] | None) -> CampaignResult:
    base = _campaign()
    return CampaignResult(**{**base.__dict__, "pbo": pbo})


def test_pbo_diagnostic_line_renders_value_and_is_labeled_not_a_gate(tmp_path: Path) -> None:
    campaign = _campaign_with_pbo(
        {"value": 0.25, "n_configs": 5, "n_days": 8, "method": "cscv", "reason": None}
    )
    text = _write(tmp_path, campaign=campaign).read_text(encoding="utf-8")
    assert "## Reported diagnostics (not gates)" in text
    assert "PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:" in text
    assert "0.2500 across 5 grid configs" in text
    assert "does not affect the gate verdict" in text


def test_pbo_diagnostic_line_renders_null_reason(tmp_path: Path) -> None:
    campaign = _campaign_with_pbo(
        {
            "value": None,
            "n_configs": 1,
            "n_days": 0,
            "method": "cscv",
            "reason": "CSCV needs >=2 grid cells; family has 1",
        }
    )
    text = _write(tmp_path, campaign=campaign).read_text(encoding="utf-8")
    assert "PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:** n/a — " in text
    assert "CSCV needs >=2 grid cells; family has 1" in text


def test_pbo_diagnostic_line_na_for_single_threshold_campaign(tmp_path: Path) -> None:
    text = _write(tmp_path, campaign=_campaign_with_pbo(None)).read_text(encoding="utf-8")
    assert "no grid family; single-threshold or blocked campaign" in text


# --- institutional #9/#25: the report-only Harvey-Liu multiple-testing haircut --
def _strong_campaign() -> CampaignResult:
    # 37 wins of +1.0, 13 losses of -1.0 over 50 events -> a moderate per-event
    # Sharpe whose Harvey-Liu haircut is PARTIAL (not the 0.0 no-op branch).
    return CampaignResult(
        hypothesis_id="HYP-0001",
        sleeve_id="SYS-H1-EXAMPLE",
        correlation_id="corr-abc123",
        artifact_uri="file:///tmp/campaign.json",
        n_study=25,
        net_pnls=[1.0] * 37 + [-1.0] * 13,
        edges=[0.7] * 50,
        event_times=[_NOW] * 50,
        oos_net_stopfill=[0.4, -0.2, 0.8],
        oos_event_times=[_NOW, _NOW, _NOW],
        binom_p=0.01,
    )


def test_haircut_diagnostic_report_only_with_hand_computed_value(tmp_path: Path) -> None:
    # Hand-computed Harvey & Liu (2015) Bonferroni haircut on net=[+1]*37+[-1]*13:
    #   per-event Sharpe = mean/std(ddof=1) = 0.12 / 0.22147... = 0.54170
    #   t = 0.54170*sqrt(50) = 3.83035;  p = norm.sf(t) = 6.40e-5
    #   p_adj = min(1, 25*p) = 0.0016  ;  t_adj = norm.ppf(1 - p_adj) = 2.94781
    #   haircut = 0.54170*(t_adj/t) = 0.4169 ;  ratio = 1 - t_adj/t = 0.2304
    text = _write(tmp_path, campaign=_strong_campaign()).read_text(encoding="utf-8")
    assert "Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):" in text
    assert "0.4169 on the per-observation" in text
    assert "observed per-event Sharpe 0.5417" in text
    assert "N = 25 simultaneous trials" in text
    assert "haircut ratio 0.2304" in text
    assert "adjusted p = 0.0016" in text
    assert "does NOT change the gate verdict" in text
    # report-only: the promotion marker is still driven only by gate + Board.
    assert "\nREADY-FOR-PAPER: yes\n" in text


def test_haircut_diagnostic_na_without_campaign(tmp_path: Path) -> None:
    text = _write(tmp_path).read_text(encoding="utf-8")  # campaign defaults to None
    assert (
        "Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015):** "
        "n/a (no campaign series)." in text
    )
