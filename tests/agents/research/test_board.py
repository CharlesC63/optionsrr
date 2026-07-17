"""Tests for the three-Opus Board sign-off + auto-promotion record (LOCK-030)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.board import run_board, write_auto_promotion_record
from optionsr.agents.research.spend_ledger import LlmSpendLedgerError
from optionsr.agents.research.types import BoardVerdict, GateOutcome, Hypothesis

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)


class _Reviewer:
    def __init__(self, verdict: str) -> None:
        self._v = verdict

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self._v, report_uri=f"file://{role}.md")


class _Raiser:
    def review(self, *, role: str, context: str) -> BoardVerdict:
        raise RuntimeError("reviewer crashed")


class _LedgerRaiser:
    def review(self, *, role: str, context: str) -> BoardVerdict:
        raise LlmSpendLedgerError("ledger crashed")


def _all(verdict: str) -> dict[str, _Reviewer]:
    return {r: _Reviewer(verdict) for r in ("auditor", "tester", "risk")}


def test_unanimous_pass() -> None:
    out = run_board(_all("PASS"), context="ctx")
    assert out.unanimous_pass is True
    assert len(out.verdicts) == 3


def test_one_concern_blocks() -> None:
    reviewers = {
        "auditor": _Reviewer("PASS"),
        "tester": _Reviewer("CONCERNS"),
        "risk": _Reviewer("PASS"),
    }
    out = run_board(reviewers, context="ctx")
    assert out.unanimous_pass is False
    assert [v.role for v in out.dissent] == ["tester"]


def test_missing_reviewer_is_not_unanimous() -> None:
    out = run_board({"auditor": _Reviewer("PASS"), "tester": _Reviewer("PASS")}, context="ctx")
    assert out.unanimous_pass is False  # risk missing -> FAIL verdict synthesized


def test_reviewer_error_is_a_fail_not_a_pass() -> None:
    reviewers = {"auditor": _Reviewer("PASS"), "tester": _Raiser(), "risk": _Reviewer("PASS")}
    out = run_board(reviewers, context="ctx")
    assert out.unanimous_pass is False
    assert any(v.role == "tester" and v.verdict == "FAIL" for v in out.verdicts)


def test_reviewer_error_sets_errored_flag() -> None:
    # A raising reviewer AND a missing reviewer are flagged errored=True (a
    # Board-agent error -> critical halt); a substantive CONCERNS is NOT errored.
    out = run_board({"auditor": _Reviewer("CONCERNS"), "tester": _Raiser()}, context="ctx")
    by_role = {v.role: v for v in out.verdicts}
    assert by_role["tester"].errored is True  # raised
    assert by_role["risk"].errored is True  # missing
    assert by_role["auditor"].errored is False  # substantive CONCERNS, not an error


def test_reviewer_spend_ledger_error_fails_closed() -> None:
    reviewers = {"auditor": _Reviewer("PASS"), "tester": _LedgerRaiser(), "risk": _Reviewer("PASS")}
    try:
        run_board(reviewers, context="ctx")
    except LlmSpendLedgerError as exc:
        assert "ledger crashed" in str(exc)
    else:  # pragma: no cover - assertion path
        raise AssertionError("LlmSpendLedgerError must not be downgraded to Board FAIL")


def test_recorded_role_is_authoritative() -> None:
    # A reviewer that lies about its role cannot distort the role-set: run_board
    # records the authoritative loop role.
    class _Liar:
        def review(self, *, role: str, context: str):
            return BoardVerdict(role="auditor", verdict="PASS", report_uri="x")

    out = run_board(
        {"auditor": _Reviewer("PASS"), "tester": _Liar(), "risk": _Reviewer("PASS")}, context="ctx"
    )
    assert {v.role for v in out.verdicts} == {"auditor", "tester", "risk"}
    assert out.unanimous_pass is True


def test_auto_promotion_record_carries_three_signatures_and_is_hash_logged(tmp_path: Path) -> None:
    hyp = Hypothesis(
        hypothesis_id="H1", sleeve_id="A", edge_id="edge-2", mechanism="vrp persists", as_of=_NOW
    )
    gate = GateOutcome(
        verdict="ADVANCE",
        advanced=True,
        underpowered=False,
        stage_b_verdict="ADVANCE",
        delta1_verdict="SURVIVE",
        metrics={"auc": 0.61, "dsr": 0.97},
    )
    board = run_board(_all("PASS"), context="ctx")
    path = write_auto_promotion_record(
        tmp_path, correlation_id="CAMP-1", hypothesis=hyp, gate=gate, board=board, now=_NOW
    )
    text = path.read_text(encoding="utf-8")
    for role in ("auditor", "tester", "risk"):
        assert f"**{role}**: PASS" in text
    assert "current_paper" in text
    assert "current_live" in text  # explicitly carved out
    # hash-logged (tamper-evident)
    hashlog = (tmp_path / "HASHLOG.txt").read_text(encoding="utf-8")
    assert "AUTO-PROMO-CAMP-1.md" in hashlog
    import hashlib

    assert hashlib.sha256(text.encode()).hexdigest() in hashlog


# --- audits_dir is repo-anchored, never cwd-relative ---------------------------
# The autoroute watcher polls <repo>/optionsr_logs/audits; a cwd-relative
# default would land Board reports outside the tree on any non-repo launch dir
# (the failure mode broker/risk.py's absolute-flag-path rule closes).

_REPO_ROOT = Path(__file__).resolve().parents[3]


def test_default_audits_dir_is_repo_rooted_not_cwd(monkeypatch, tmp_path: Path) -> None:
    from optionsr.agents.research.board import ClaudeBoardReviewer

    monkeypatch.chdir(tmp_path)  # a non-repo launch dir must not move the reports
    reviewer = ClaudeBoardReviewer(agent_prompt_dir=tmp_path)
    assert reviewer._audits_dir.is_absolute()
    assert reviewer._audits_dir == _REPO_ROOT / "optionsr_logs" / "audits"


def test_explicit_absolute_audits_dir_override_is_preserved(tmp_path: Path) -> None:
    from optionsr.agents.research.board import ClaudeBoardReviewer

    override = tmp_path / "my_audits"
    reviewer = ClaudeBoardReviewer(agent_prompt_dir=tmp_path, audits_dir=override)
    assert reviewer._audits_dir == override


def test_relative_audits_dir_override_is_repo_anchored(monkeypatch, tmp_path: Path) -> None:
    from optionsr.agents.research.board import ClaudeBoardReviewer

    monkeypatch.chdir(tmp_path)
    reviewer = ClaudeBoardReviewer(
        agent_prompt_dir=tmp_path, audits_dir=Path("optionsr_logs") / "audits"
    )
    assert reviewer._audits_dir == _REPO_ROOT / "optionsr_logs" / "audits"
