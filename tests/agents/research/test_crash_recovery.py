"""P3.5 crash-recovery preflight tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.crash_recovery import preflight_crash_recovery
from optionsr.lib.activity_log import read_activity


def test_stale_dead_pid_lock_is_removed_and_logged(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    research = repo / "optionsr_logs" / "research"
    lock = research / "CYCLE.lock"
    ledger = research / "CYCLES_LEDGER.md"
    lock.parent.mkdir(parents=True)
    lock.write_text(json.dumps({"pid": 999999, "cid": "old"}), encoding="utf-8")

    result = preflight_crash_recovery(
        repo_root=repo,
        research_dir=research,
        cycle_lock_path=lock,
        cycle_ledger_path=ledger,
        activity_root=tmp_path / "activity",
        run_git=lambda *args, cwd: "",
        run_gh=lambda *args, cwd: "[]",
        pid_alive_fn=lambda pid: False,
        cid="RECOVERY-test",
    )

    assert result.run_allowed is True
    assert result.lock is not None
    assert lock.exists()
    assert any(e.event == "stale_cycle_lock_removed" for e in result.events)
    text = ledger.read_text(encoding="utf-8")
    assert "stale_cycle_lock_removed" in text
    assert "RECOVERY-test" in text
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    records = read_activity("research", today, activity_root=tmp_path / "activity")
    assert any(r["event"] == "research.crash_recovery" for r in records)
    result.lock.release()
    assert not lock.exists()


def test_live_pid_lock_skips_without_replacing_lock(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    research = repo / "optionsr_logs" / "research"
    lock = research / "CYCLE.lock"
    ledger = research / "CYCLES_LEDGER.md"
    lock.parent.mkdir(parents=True)
    original = {"pid": 12345, "token": "live"}
    lock.write_text(json.dumps(original), encoding="utf-8")

    result = preflight_crash_recovery(
        repo_root=repo,
        research_dir=research,
        cycle_lock_path=lock,
        cycle_ledger_path=ledger,
        activity_root=tmp_path / "activity",
        run_git=lambda *args, cwd: (_ for _ in ()).throw(AssertionError("git not expected")),
        run_gh=lambda *args, cwd: (_ for _ in ()).throw(AssertionError("gh not expected")),
        pid_alive_fn=lambda pid: True,
        cid="RECOVERY-live",
    )

    assert result.run_allowed is False
    assert result.lock is None
    assert "live pid 12345" in result.reason
    assert json.loads(lock.read_text(encoding="utf-8")) == original
    assert "SKIPPED_LOCKED" in ledger.read_text(encoding="utf-8")


def test_staged_prereg_entries_are_unstaged_and_logged(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    research = repo / "optionsr_logs" / "research"
    calls: list[tuple[str, ...]] = []

    def run_git(*args: str, cwd: Path) -> str:
        calls.append(args)
        if args[:4] == ("diff", "--cached", "--name-only", "--"):
            return "optionsr_logs/research/prereg/PREREG-CAMP-deadbeef.md\nREADME.md\n"
        if args[:2] == ("restore", "--staged"):
            return ""
        if args[0] == "for-each-ref":
            return ""
        if args[:2] == ("branch", "--show-current"):
            return "main\n"
        return ""

    result = preflight_crash_recovery(
        repo_root=repo,
        research_dir=research,
        cycle_ledger_path=research / "CYCLES_LEDGER.md",
        activity_root=tmp_path / "activity",
        run_git=run_git,
        run_gh=lambda *args, cwd: "[]",
        pid_alive_fn=lambda pid: False,
        cid="RECOVERY-prereg",
    )

    assert result.run_allowed is True
    assert any(e.event == "staged_prereg_unstaged" for e in result.events)
    assert any(
        c[:5]
        == (
            "restore",
            "--staged",
            "--",
            "optionsr_logs/research/prereg/PREREG-CAMP-deadbeef.md",
        )
        for c in calls
    )
    assert "staged_prereg_unstaged" in (research / "CYCLES_LEDGER.md").read_text(encoding="utf-8")
    assert result.lock is not None
    result.lock.release()


def test_orphan_promo_branches_without_prs_are_deleted(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    research = repo / "optionsr_logs" / "research"
    git_calls: list[tuple[str, ...]] = []
    gh_calls: list[tuple[str, ...]] = []

    def run_git(*args: str, cwd: Path) -> str:
        git_calls.append(args)
        if args[:3] == ("for-each-ref", "--format=%(refname:short)", "refs/heads/promo"):
            return "promo/ORPHAN\npromo/HASPR\n"
        if args[:3] == (
            "for-each-ref",
            "--format=%(refname:short)",
            "refs/remotes/origin/promo",
        ):
            return "origin/promo/ORPHAN\n"
        if args[:2] == ("branch", "--show-current"):
            return "main\n"
        if args[:2] == ("diff", "--cached"):
            return ""
        return ""

    def run_gh(*args: str, cwd: Path) -> str:
        gh_calls.append(args)
        branch = args[3]
        return json.dumps([{"number": 7, "state": "OPEN"}]) if branch == "promo/HASPR" else "[]"

    result = preflight_crash_recovery(
        repo_root=repo,
        research_dir=research,
        cycle_ledger_path=research / "CYCLES_LEDGER.md",
        activity_root=tmp_path / "activity",
        run_git=run_git,
        run_gh=run_gh,
        pid_alive_fn=lambda pid: False,
        cid="RECOVERY-promo",
    )

    assert result.run_allowed is True
    assert ("branch", "-D", "promo/ORPHAN") in git_calls
    assert ("push", "origin", "--delete", "promo/ORPHAN") in git_calls
    assert ("branch", "-D", "promo/HASPR") not in git_calls
    assert any(e.event == "orphan_promo_branch_deleted" for e in result.events)
    assert len(gh_calls) == 2
    assert result.lock is not None
    result.lock.release()


def test_gh_probe_failure_leaves_promo_branch_untouched_with_warning(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    research = repo / "optionsr_logs" / "research"
    git_calls: list[tuple[str, ...]] = []

    def run_git(*args: str, cwd: Path) -> str:
        git_calls.append(args)
        if args[:3] == ("for-each-ref", "--format=%(refname:short)", "refs/heads/promo"):
            return "promo/UNKNOWN\n"
        if args[:3] == (
            "for-each-ref",
            "--format=%(refname:short)",
            "refs/remotes/origin/promo",
        ):
            return ""
        if args[:2] == ("branch", "--show-current"):
            return "main\n"
        if args[:2] == ("diff", "--cached"):
            return ""
        return ""

    def run_gh(*args: str, cwd: Path) -> str:
        raise RuntimeError("gh offline")

    result = preflight_crash_recovery(
        repo_root=repo,
        research_dir=research,
        cycle_ledger_path=research / "CYCLES_LEDGER.md",
        activity_root=tmp_path / "activity",
        run_git=run_git,
        run_gh=run_gh,
        pid_alive_fn=lambda pid: False,
        cid="RECOVERY-gh-warn",
    )

    assert result.run_allowed is True
    assert ("branch", "-D", "promo/UNKNOWN") not in git_calls
    assert any(
        e.event == "promo_pr_probe_failed" and e.disposition == "WARN" for e in result.events
    )
    assert result.lock is not None
    result.lock.release()
