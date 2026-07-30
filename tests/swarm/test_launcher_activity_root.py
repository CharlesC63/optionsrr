"""Tests that build_lead_invocation injects OPTIONSRR_ACTIVITY_ROOT (AUDIT-DURABILITY).

The env var must point at the main repo's optionsr_logs/activity/, not the
disposable worktree copy.  Tests use the pure build_lead_invocation path (no
side effects) and the Popen-capture pattern from test_launcher.py.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from optionsr.agents.swarm import launcher as launcher_mod
from optionsr.agents.swarm.launcher import build_lead_invocation
from optionsr.agents.swarm.queue import WorkOrderQueue
from optionsr.agents.swarm.work_order import WorkOrder


def _wo(guild: str = "lead-platform") -> WorkOrder:
    return WorkOrder(
        kind="spec_amend",
        payload={"x": 1},
        guild=guild,
        owner_lead=guild,
        source_correlation_id="t",
    )


# ---------------------------------------------------------------------------
# Pure build_lead_invocation path
# ---------------------------------------------------------------------------


def test_build_lead_invocation_injects_activity_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OPTIONSRR_ACTIVITY_ROOT must be present in the invocation env."""
    fake_main_root = tmp_path / "main_repo"
    monkeypatch.setattr(launcher_mod, "_MAIN_REPO_ROOT", fake_main_root)

    wo = _wo()
    inv = build_lead_invocation(
        "lead-platform",
        wo,
        Path("/tmp/wt"),
        "lead/lead-platform/abc",
        base_env={"PATH": "/usr/bin"},
    )

    assert (
        "OPTIONSRR_ACTIVITY_ROOT" in inv.env
    ), "OPTIONSRR_ACTIVITY_ROOT must be injected into Lead env"
    expected = str(fake_main_root / "optionsr_logs" / "activity")
    assert (
        inv.env["OPTIONSRR_ACTIVITY_ROOT"] == expected
    ), f"expected {expected!r}, got {inv.env['OPTIONSRR_ACTIVITY_ROOT']!r}"


def test_activity_root_not_under_worktree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The injected OPTIONSRR_ACTIVITY_ROOT must not be under the worktree path."""
    fake_main_root = tmp_path / "main_repo"
    worktree = tmp_path / "worktrees" / "lead-lead-platform-abc12345"
    monkeypatch.setattr(launcher_mod, "_MAIN_REPO_ROOT", fake_main_root)

    wo = _wo()
    inv = build_lead_invocation(
        "lead-platform",
        wo,
        worktree,
        "lead/lead-platform/abc12345",
        base_env={"PATH": "/usr/bin"},
    )

    activity_root = Path(inv.env["OPTIONSRR_ACTIVITY_ROOT"])
    # Must be under main_repo, not under the worktree.
    assert str(activity_root).startswith(
        str(fake_main_root)
    ), f"activity root {activity_root} must be under main repo {fake_main_root}"
    try:
        activity_root.relative_to(worktree)
        pytest.fail(f"activity root {activity_root} must NOT be under worktree {worktree}")
    except ValueError:
        pass  # correct: not relative to worktree


def test_operator_override_wins_over_injected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If OPTIONSRR_ACTIVITY_ROOT already in base_env, setdefault must not overwrite it."""
    fake_main_root = tmp_path / "main_repo"
    operator_override = str(tmp_path / "operator_custom_root")
    monkeypatch.setattr(launcher_mod, "_MAIN_REPO_ROOT", fake_main_root)

    wo = _wo()
    inv = build_lead_invocation(
        "lead-platform",
        wo,
        Path("/tmp/wt"),
        "lead/lead-platform/abc",
        base_env={"PATH": "/usr/bin", "OPTIONSRR_ACTIVITY_ROOT": operator_override},
    )

    assert (
        inv.env["OPTIONSRR_ACTIVITY_ROOT"] == operator_override
    ), "operator-supplied OPTIONSRR_ACTIVITY_ROOT must not be overwritten"


# ---------------------------------------------------------------------------
# Spawn path (Popen-capture pattern)
# ---------------------------------------------------------------------------


def test_spawn_lead_env_carries_activity_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """spawn_lead must pass OPTIONSRR_ACTIVITY_ROOT in the child Popen env."""
    fake_main_root = tmp_path / "main_repo"
    monkeypatch.setattr(launcher_mod, "_MAIN_REPO_ROOT", fake_main_root)
    monkeypatch.chdir(tmp_path)
    # spawn_lead builds the child env from os.environ, and an ambient
    # OPTIONSRR_ACTIVITY_ROOT wins via setdefault (the documented operator
    # override, asserted above). The suite-wide ledger-isolation fixture in
    # tests/conftest.py exports exactly that var, so drop it here: this test
    # asserts the DEFAULT injection when no override exists.
    monkeypatch.delenv("OPTIONSRR_ACTIVITY_ROOT", raising=False)

    q = WorkOrderQueue(tmp_path / "q")
    wo = _wo()
    q.enqueue(wo)
    root = tmp_path / "worktrees"

    monkeypatch.setattr(launcher_mod, "_acquire_guild_lock", lambda *a, **k: None)
    monkeypatch.setattr(launcher_mod, "_ensure_worktree", lambda *a, **k: None)
    monkeypatch.setattr(launcher_mod, "_install_guild_hook", lambda *a, **k: None)

    captured: dict[str, Any] = {}

    class _FakePopen:
        def __init__(
            self,
            argv: list[str],
            cwd: str | None = None,
            env: dict[str, str] | None = None,
            stdout: Any = None,
            stderr: Any = None,
        ) -> None:
            captured["env"] = env

    monkeypatch.setattr(subprocess, "Popen", _FakePopen)

    from optionsr.agents.swarm.launcher import spawn_lead

    spawn_lead("lead-platform", wo.id, worktree_root=root, queue=q)

    assert "env" in captured, "Popen was not called"
    env = captured["env"]
    assert env is not None
    assert (
        "OPTIONSRR_ACTIVITY_ROOT" in env
    ), f"OPTIONSRR_ACTIVITY_ROOT missing from Popen env; keys={list(env.keys())}"
    assert env["OPTIONSRR_ACTIVITY_ROOT"].endswith(
        "optionsr_logs/activity"
    ), f"unexpected value: {env['OPTIONSRR_ACTIVITY_ROOT']!r}"
    # Must be anchored at the main repo, not at any worktree path.
    assert (
        str(fake_main_root) in env["OPTIONSRR_ACTIVITY_ROOT"]
    ), f"activity root not under main repo: {env['OPTIONSRR_ACTIVITY_ROOT']!r}"
