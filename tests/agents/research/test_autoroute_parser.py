"""Tests for the Board-audit -> Lead-prompt autorouter (PR-AUTOROUTE-032).

Fixtures under ``tests/fixtures/audits/`` are the three real Board audits that
drove PR-GATE-FIX-031, copied with two documented normalizations so the suite is
portable and coheres under the campaign's canonical id:

  1. ``CAMP-3b5976586cec4e67`` (the board-run id the reviewers stamped) ->
     ``CAMP-14b3bce9484748dc`` (the campaign's canonical correlation id, the one
     the research loop / prereg / activity log use for this run).
  2. the absolute ``file://`` artifact path -> a repo-relative path.

The risk audit deliberately carries NO ``CAMP-`` id (the real risk reviewer
omits it), which exercises the ``edge_id`` grouping fallback.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from optionsr.agents.research.autoroute import (
    BoardVerdict,
    aggregate_campaign,
    group_campaigns,
    parse_board_audit,
    render_lead_prompt,
    render_lead_prompt_text,
    route_campaign,
    run_watch,
    scan_once,
    synthesize_workorder,
)

_FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
_AUDITS = _FIXTURES / "audits"
_SNAPSHOT = _FIXTURES / "autoroute" / "expected_PR-AUTO-CAMP-14b3bce9484748dc.md"

CAMPAIGN = "CAMP-14b3bce9484748dc"
TESTER = _AUDITS / "BOARD-tester-8515f571abce.md"
AUDITOR = _AUDITS / "BOARD-auditor-4e634d360d8d.md"
RISK = _AUDITS / "BOARD-risk-dee70bb1ee61.md"

# The 10 sections every rendered prompt must contain (mirrors PR-GATE-FIX-031).
REQUIRED_SECTIONS = (
    "# PR-AUTO-",
    "**Role:**",
    "## Trigger",
    "## Root cause (provisional)",
    "## Required deliverables",
    "## Out of scope",
    "## Three-group invariants",
    "## Ship-rule reminders",
    "## Acceptance gate",
    "## Reference campaign / edge report",
)


def _mk_verdict(
    reviewer: str,
    verdict: str,
    *,
    prescriptions: tuple[str, ...] = (),
    correlation_id: str = CAMPAIGN,
    edge_id: str = "EDGE-01-ivfcst-revert-short",
) -> BoardVerdict:
    return BoardVerdict(
        audit_path=Path(f"BOARD-{reviewer}-deadbeef.md"),
        reviewer=reviewer,
        verdict=verdict,
        correlation_id=correlation_id,
        edge_id=edge_id,
        prescriptions=prescriptions,
        cited_files=(),
        cited_locks=(),
        severity="BLOCKING" if verdict == "FAIL" else "ADVISORY",
    )


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def test_parses_tester_fail() -> None:
    v = parse_board_audit(TESTER)
    assert v is not None
    assert v.reviewer == "tester"
    assert v.verdict == "FAIL"
    assert v.severity == "BLOCKING"
    assert len(v.prescriptions) >= 4
    assert any("uniqueness" in p.lower() for p in v.prescriptions)


def test_parses_auditor_concerns() -> None:
    # The auditor's prose escalates to FAIL/BLOCK in the body, but its canonical
    # top-line **Verdict:** is CONCERNS -- the first parse target wins.
    v = parse_board_audit(AUDITOR)
    assert v is not None
    assert v.reviewer == "auditor"
    assert v.verdict == "CONCERNS"
    assert v.severity == "ADVISORY"
    assert len(v.prescriptions) >= 4


def test_parses_risk_concerns() -> None:
    v = parse_board_audit(RISK)
    assert v is not None
    assert v.reviewer == "risk"
    assert v.verdict == "CONCERNS"
    # The real risk audit omits the campaign id; it groups by edge_id instead.
    assert v.correlation_id == ""
    assert v.edge_id == "EDGE-01-ivfcst-revert-short"
    assert len(v.prescriptions) >= 4


def test_garbled_audit_returns_none(tmp_path: Path) -> None:
    garbled = tmp_path / "BOARD-tester-garbled.md"
    garbled.write_text(
        "# not an audit\n\njust some prose with no verdict header.\n", encoding="utf-8"
    )
    assert parse_board_audit(garbled) is None
    # A missing file is also handled without raising.
    assert parse_board_audit(tmp_path / "does-not-exist.md") is None


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #
def test_aggregate_three_reviewers() -> None:
    agg = aggregate_campaign(_AUDITS, CAMPAIGN)
    assert set(agg.keys()) == {"auditor", "tester", "risk"}
    assert agg["tester"].verdict == "FAIL"
    # The risk audit (no CAMP id) joined the campaign via the shared edge_id.
    assert agg["risk"].correlation_id == ""


def test_aggregate_matches_on_edge_id() -> None:
    # Passing the edge id selects the same campaign.
    agg = aggregate_campaign(_AUDITS, "EDGE-01-ivfcst-revert-short")
    assert set(agg.keys()) == {"auditor", "tester", "risk"}


def test_group_campaigns_attaches_missing_correlation_id() -> None:
    verdicts = [parse_board_audit(p) for p in (TESTER, AUDITOR, RISK)]
    groups = group_campaigns([v for v in verdicts if v is not None])
    assert CAMPAIGN in groups
    assert set(groups[CAMPAIGN].keys()) == {"auditor", "tester", "risk"}


# --------------------------------------------------------------------------- #
# Synthesis
# --------------------------------------------------------------------------- #
def test_synthesize_blocking() -> None:
    wo = synthesize_workorder(aggregate_campaign(_AUDITS, CAMPAIGN))
    assert wo is not None
    assert wo.severity == "BLOCKING"
    # FAIL reviewer leads -> prescription #1 is the tester's uniqueness ask.
    assert wo.prescriptions[0][0] == "tester"
    assert "uniqueness" in wo.prescriptions[0][1].lower()


def test_synthesize_advisory() -> None:
    verdicts = {
        "auditor": _mk_verdict("auditor", "CONCERNS", prescriptions=("widen the embargo",)),
        "tester": _mk_verdict("tester", "CONCERNS", prescriptions=("rerun with more events",)),
        "risk": _mk_verdict("risk", "CONCERNS", prescriptions=("add the sleeve caps",)),
    }
    wo = synthesize_workorder(verdicts)
    assert wo is not None
    assert wo.severity == "ADVISORY"


def test_synthesize_skip_on_unanimous_pass() -> None:
    verdicts = {
        "auditor": _mk_verdict("auditor", "PASS"),
        "tester": _mk_verdict("tester", "PASS"),
        "risk": _mk_verdict("risk", "PASS"),
    }
    assert synthesize_workorder(verdicts) is None
    assert synthesize_workorder({}) is None


def test_synthesize_mixed_fail_pass_is_concerns() -> None:
    # Handoff section 1: a board split between a hard FAIL and a full PASS is not a
    # clean block -- it routes as CONCERNS with an explicit consensus block.
    verdicts = {
        "auditor": _mk_verdict("auditor", "FAIL", prescriptions=("fix the leak",)),
        "tester": _mk_verdict("tester", "PASS"),
        "risk": _mk_verdict("risk", "CONCERNS", prescriptions=("add the caps",)),
    }
    wo = synthesize_workorder(verdicts)
    assert wo is not None
    assert wo.severity == "CONCERNS"
    text = render_lead_prompt_text(wo, next_lock=32)
    assert "SPLIT" in text  # the explicit consensus block is rendered


def test_synthesize_fail_with_concerns_no_pass_is_blocking() -> None:
    # The real-campaign shape (FAIL + CONCERNS, no PASS) stays BLOCKING.
    verdicts = {
        "auditor": _mk_verdict("auditor", "CONCERNS", prescriptions=("a",)),
        "tester": _mk_verdict("tester", "FAIL", prescriptions=("b",)),
        "risk": _mk_verdict("risk", "CONCERNS", prescriptions=("c",)),
    }
    wo = synthesize_workorder(verdicts)
    assert wo is not None
    assert wo.severity == "BLOCKING"


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #
def test_render_includes_required_sections() -> None:
    wo = synthesize_workorder(aggregate_campaign(_AUDITS, CAMPAIGN))
    assert wo is not None
    text = render_lead_prompt_text(wo, next_lock=32)
    for marker in REQUIRED_SECTIONS:
        assert marker in text, f"missing section: {marker}"
    # The root cause must cite the uniqueness prescription verbatim.
    root = text.split("## Root cause (provisional)", 1)[1].split("## Required deliverables", 1)[0]
    assert "uniqueness" in root.lower()
    # Ship-rule discipline: never the 8-letter p-word in our own boilerplate.
    boilerplate = text.split("## Reference campaign", 1)[0]
    assert "promote" not in boilerplate.lower()


def test_render_matches_snapshot() -> None:
    # Regression pin. Regenerate the snapshot intentionally when the renderer
    # changes: render with next_lock=32 and overwrite the fixture.
    wo = synthesize_workorder(aggregate_campaign(_AUDITS, CAMPAIGN))
    assert wo is not None
    text = render_lead_prompt_text(wo, next_lock=32)
    assert text == _SNAPSHOT.read_text(encoding="utf-8")


def test_validation_real_campaign() -> None:
    # Handoff section 6: the rendered prompt names the dedup/uniqueness fix,
    # cites all three reviewers, and is structurally comparable to the human
    # exemplar (all canonical sections present).
    wo = synthesize_workorder(aggregate_campaign(_AUDITS, CAMPAIGN))
    assert wo is not None
    text = render_lead_prompt_text(wo, next_lock=32)
    lower = text.lower()
    assert "uniqueness" in lower
    assert "de-overlap" in lower or "non-overlapping" in lower
    for reviewer in ("auditor", "tester", "risk"):
        assert reviewer in lower
    for name in (
        "BOARD-auditor-4e634d360d8d.md",
        "BOARD-tester-8515f571abce.md",
        "BOARD-risk-dee70bb1ee61.md",
    ):
        assert name in text
    assert sum(1 for s in REQUIRED_SECTIONS if s in text) == len(REQUIRED_SECTIONS)
    assert text.count("\n") >= 50


# --------------------------------------------------------------------------- #
# Routing + idempotency
# --------------------------------------------------------------------------- #
def _copy_audits(dst: Path) -> Path:
    dst.mkdir(parents=True, exist_ok=True)
    for src in (TESTER, AUDITOR, RISK):
        shutil.copy(src, dst / src.name)
    return dst


def test_idempotent_state_tracking(tmp_path: Path) -> None:
    audit_dir = _copy_audits(tmp_path / "audits")
    output_dir = tmp_path / "handoffs"
    state_path = tmp_path / "autoroute_state.json"
    activity_root = tmp_path / "activity"

    first = scan_once(
        audit_dir,
        output_dir=output_dir,
        state_path=state_path,
        activity_root=activity_root,
    )
    assert len(first) == 1
    assert first[0].severity == "BLOCKING"
    prompts = list(output_dir.glob("PR-AUTO-*_Lead_prompt.md"))
    assert len(prompts) == 1

    # Second pass over an unchanged dir routes nothing and writes no new file.
    second = scan_once(
        audit_dir,
        output_dir=output_dir,
        state_path=state_path,
        activity_root=activity_root,
    )
    assert second == []
    assert len(list(output_dir.glob("PR-AUTO-*_Lead_prompt.md"))) == 1
    assert state_path.is_file()


def test_route_campaign_idempotent(tmp_path: Path) -> None:
    verdicts = aggregate_campaign(_AUDITS, CAMPAIGN)
    output_dir = tmp_path / "handoffs"
    state_path = tmp_path / "state.json"
    activity_root = tmp_path / "activity"
    first = route_campaign(
        verdicts, output_dir=output_dir, state_path=state_path, activity_root=activity_root
    )
    assert first is not None
    assert first.prompt_path.is_file()
    assert first.sentinel_path is None  # auto_dispatch defaults off
    second = route_campaign(
        verdicts, output_dir=output_dir, state_path=state_path, activity_root=activity_root
    )
    assert second is None


def test_auto_dispatch_writes_sentinel(tmp_path: Path) -> None:
    verdicts = aggregate_campaign(_AUDITS, CAMPAIGN)
    output_dir = tmp_path / "handoffs"
    res = route_campaign(
        verdicts,
        output_dir=output_dir,
        state_path=tmp_path / "state.json",
        activity_root=tmp_path / "activity",
        auto_dispatch=True,
    )
    assert res is not None
    assert res.sentinel_path is not None
    assert res.sentinel_path.is_file()
    assert res.sentinel_path.name.endswith(".READY_TO_DISPATCH")


def test_unanimous_pass_skips_routing(tmp_path: Path) -> None:
    verdicts = {
        "auditor": _mk_verdict("auditor", "PASS"),
        "tester": _mk_verdict("tester", "PASS"),
        "risk": _mk_verdict("risk", "PASS"),
    }
    res = route_campaign(
        verdicts,
        output_dir=tmp_path / "handoffs",
        state_path=tmp_path / "state.json",
        activity_root=tmp_path / "activity",
    )
    assert res is None
    handoffs = tmp_path / "handoffs"
    assert not (handoffs.is_dir() and list(handoffs.glob("*.md")))


def test_render_lead_prompt_writes_file(tmp_path: Path) -> None:
    wo = synthesize_workorder(aggregate_campaign(_AUDITS, CAMPAIGN))
    assert wo is not None
    path = render_lead_prompt(wo, output_dir=tmp_path, next_lock=32)
    assert path.is_file()
    assert path.name == f"PR-AUTO-{CAMPAIGN}_Lead_prompt.md"


def test_run_watch_single_iteration(tmp_path: Path) -> None:
    # The daemon loop path: one bounded iteration routes the campaign, and a
    # second bounded run is a no-op (idempotent), without ever sleeping.
    audit_dir = _copy_audits(tmp_path / "audits")
    output_dir = tmp_path / "handoffs"
    state_path = tmp_path / "state.json"
    activity_root = tmp_path / "activity"
    routed = run_watch(
        audit_dir,
        output_dir=output_dir,
        state_path=state_path,
        activity_root=activity_root,
        max_iterations=1,
    )
    assert routed == 1
    assert len(list(output_dir.glob("PR-AUTO-*_Lead_prompt.md"))) == 1
    again = run_watch(
        audit_dir,
        output_dir=output_dir,
        state_path=state_path,
        activity_root=activity_root,
        max_iterations=1,
    )
    assert again == 0
