"""Hermetic tests for the Lead launcher (Phase A1.2 / A1.4)."""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.swarm.launcher import (
    LeadInvocation,
    build_lead_invocation,
    build_system_prompt,
    spawn_lead,
)
from optionsr.agents.swarm.queue import WorkOrderQueue
from optionsr.agents.swarm.work_order import WorkOrder


def _wo(guild: str = "lead-platform") -> WorkOrder:
    return WorkOrder(
        kind="spec_amend", payload={"x": 1}, guild=guild, owner_lead=guild,
        source_correlation_id="t",
    )


def test_system_prompt_pins_guild_allowlist_and_rules() -> None:
    wo = _wo("lead-a")
    sp = build_system_prompt("lead-a", wo)
    assert "lead-a" in sp and "Quants" in sp
    assert "src/optionsr/sleeves/**" in sp  # echoed allow-list
    assert wo.id in sp  # WorkOrder json embedded
    assert "do not self-merge" in sp.lower()
    assert "gh pr merge" in sp.lower()  # A1.4 forbiddance
    assert "requires_other_guild" in sp


def test_invocation_is_headless_with_active_guild() -> None:
    wo = _wo()
    inv = build_lead_invocation(
        "lead-platform", wo, Path("/tmp/wt"), "lead/lead-platform/abc",
        base_env={"PATH": "/usr/bin"},
    )
    assert inv.argv[0] == "claude"
    assert "-p" in inv.argv and "--append-system-prompt" in inv.argv
    assert "--add-dir" in inv.argv and "/tmp/wt" in inv.argv
    assert inv.env["ACTIVE_GUILD"] == "lead-platform"
    # A1.4: the launcher injects NO GitHub token (no merge scope from us).
    assert "GH_TOKEN" not in inv.env and "GITHUB_TOKEN" not in inv.env


def test_invocation_optional_model() -> None:
    inv = build_lead_invocation(
        "lead-a", _wo("lead-a"), Path("/tmp/wt"), "b", model="claude-opus-4-8", base_env={}
    )
    assert "--model" in inv.argv and "claude-opus-4-8" in inv.argv


def test_unknown_guild_rejected() -> None:
    with pytest.raises(KeyError):
        build_lead_invocation("lead-zzz", _wo(), Path("/tmp"), "b", base_env={})


def test_spawn_dry_run_plans_without_side_effects(tmp_path: Path) -> None:
    q = WorkOrderQueue(tmp_path / "q")
    wo = _wo()
    q.enqueue(wo)
    root = tmp_path / "worktrees"
    res = spawn_lead(
        "lead-platform", wo.id, worktree_root=root, queue=q, dry_run=True
    )
    assert isinstance(res, LeadInvocation)
    assert res.worktree == root / f"lead-lead-platform-{wo.id.replace('-', '')[:8]}"
    # dry-run creates nothing and does not claim
    assert not root.exists()
    assert q.get(wo.id).status == "queued"
    assert "ACTIVE_GUILD=lead-platform" in res.command_preview()


def test_spawn_lead_opens_per_wo_log_file(tmp_path, monkeypatch) -> None:
    """spawn_lead always writes subprocess output to optionsr_logs/swarm/<wo_id>.log."""
    import subprocess
    from optionsr.agents.swarm import launcher as launcher_mod

    q = WorkOrderQueue(tmp_path / "q")
    wo = _wo()
    q.enqueue(wo)
    root = tmp_path / "worktrees"

    # Run from a temp cwd so the log path is sandboxed.
    monkeypatch.chdir(tmp_path)

    # Stub the heavy side effects: lock, worktree, hook install, Popen.
    monkeypatch.setattr(launcher_mod, "_acquire_guild_lock", lambda *a, **k: None)
    monkeypatch.setattr(launcher_mod, "_ensure_worktree", lambda *a, **k: None)
    monkeypatch.setattr(launcher_mod, "_install_guild_hook", lambda *a, **k: None)

    captured: dict = {}

    class _FakePopen:
        def __init__(self, argv, cwd=None, env=None, stdout=None, stderr=None):
            captured["stdout"] = stdout
            captured["stderr"] = stderr

    monkeypatch.setattr(subprocess, "Popen", _FakePopen)

    spawn_lead(
        "lead-platform", wo.id, worktree_root=root, queue=q,
    )

    log_path = tmp_path / "optionsr_logs" / "swarm" / f"{wo.id}.log"
    assert log_path.exists(), f"log file not created: {log_path}"
    assert captured["stdout"] is not None
    # stderr should be redirected to STDOUT for unified capture
    assert captured["stderr"] == subprocess.STDOUT
