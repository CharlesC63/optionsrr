"""A1.4 — the operator merge gate is preserved.

Hermetic checks: the Lead system prompt forbids ``gh pr merge`` and the launcher
injects no GitHub token (so a Lead has no merge scope from us). A gated
integration test optionally proves a deliberately read-only token actually
*cannot* merge — self-skipped unless ``SWARM_TEST_GH_TOKEN`` is provided (it must
be a token WITHOUT merge scope; the test asserts the merge fails)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from optionsr.agents.swarm.launcher import build_lead_invocation, build_system_prompt
from optionsr.agents.swarm.work_order import WorkOrder


def _wo() -> WorkOrder:
    return WorkOrder(
        kind="bug_report", guild="lead-runtime", owner_lead="lead-runtime",
        source_correlation_id="t",
    )


def test_system_prompt_forbids_self_merge() -> None:
    sp = build_system_prompt("lead-runtime", _wo())
    low = sp.lower()
    assert "do not self-merge" in low
    assert "never run `gh pr merge`" in low or "never run gh pr merge" in low
    assert "operator merges" in low


def test_launcher_injects_no_merge_token() -> None:
    inv = build_lead_invocation(
        "lead-runtime", _wo(), Path("/tmp/wt"), "b",
        base_env={"PATH": "/usr/bin"},  # a clean env with no GH token
    )
    assert "GH_TOKEN" not in inv.env
    assert "GITHUB_TOKEN" not in inv.env


def test_launcher_strips_inherited_operator_tokens() -> None:
    # The REAL spawn path inherits the operator env; a merge-capable token MUST be
    # scrubbed (it was prompt-only before — the hard fix strips it).
    dirty = {
        "PATH": "/usr/bin",
        "GH_TOKEN": "ghp_operator_merge_scope",
        "GITHUB_TOKEN": "x",
        "GH_ENTERPRISE_TOKEN": "y",
    }
    inv = build_lead_invocation("lead-runtime", _wo(), Path("/tmp/wt"), "b", base_env=dirty)
    assert "GH_TOKEN" not in inv.env
    assert "GITHUB_TOKEN" not in inv.env
    assert "GH_ENTERPRISE_TOKEN" not in inv.env


def test_launcher_isolates_gh_config_dir() -> None:
    # gh falls back to the operator keyring unless GH_CONFIG_DIR is isolated.
    inv = build_lead_invocation("lead-runtime", _wo(), Path("/tmp/wt"), "b", base_env={})
    assert inv.env["GH_CONFIG_DIR"] == "/tmp/wt/.gh-config"


def test_launcher_uses_scoped_swarm_token_only() -> None:
    # When the operator supplies a no-merge SWARM_GH_TOKEN, the Lead authenticates
    # with THAT (so it can open a PR) and nothing else.
    inv = build_lead_invocation(
        "lead-runtime", _wo(), Path("/tmp/wt"), "b",
        base_env={"GH_TOKEN": "ghp_operator_merge", "SWARM_GH_TOKEN": "ghp_scoped_no_merge"},
    )
    assert inv.env["GH_TOKEN"] == "ghp_scoped_no_merge"


def test_default_env_path_also_scrubs(monkeypatch: pytest.MonkeyPatch) -> None:
    # base_env=None defaults to os.environ (the real path the reviewer flagged):
    # a token there must still be scrubbed.
    monkeypatch.setenv("GH_TOKEN", "ghp_operator_merge_scope")
    monkeypatch.delenv("SWARM_GH_TOKEN", raising=False)
    inv = build_lead_invocation("lead-runtime", _wo(), Path("/tmp/wt"), "b")
    assert "GH_TOKEN" not in inv.env
    assert inv.env["GH_CONFIG_DIR"].endswith("/.gh-config")


@pytest.mark.requires_gh_token
def test_readonly_token_cannot_merge() -> None:
    token = os.environ.get("SWARM_TEST_GH_TOKEN")
    pr = os.environ.get("SWARM_TEST_PR")
    if not token or not pr:
        pytest.skip("set SWARM_TEST_GH_TOKEN (no-merge-scope) + SWARM_TEST_PR to run")
    proc = subprocess.run(
        ["gh", "pr", "merge", pr, "--squash"],
        env={**os.environ, "GH_TOKEN": token},
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode != 0, "read-only token unexpectedly merged the PR"
