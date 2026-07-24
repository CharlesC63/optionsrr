"""Hermetic tests for the armed-tick checkout preflight (R13 / LOCK-035 am-001 A6).

Every test builds a REAL throwaway git repository under ``tmp_path`` — nothing
here reads the repository the suite is running from, so the gate's own behaviour
is covered even though CI checks out at ``fetch-depth: 1`` (where ``origin/main``
does not exist and the fail-CLOSED gate would refuse every armed tick). The two
scheduler suites pin the seam to ``None`` for exactly that reason; this file is
where the gate is actually exercised.

Git invocations carry inline identity + ``commit.gpgsign=false`` + ``--no-verify``
so they survive a runner with no global git config and no signing key.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from optionsr.agents.research.checkout_preflight import (
    FETCH_MODE_ENV,
    FETCH_MODES,
    GOVERNANCE_PATHS,
    REQUIRED_MODULES,
    checkout_halt_reason,
    resolve_fetch_mode,
)

_IDENTITY = (
    "-c",
    "user.email=preflight@test.invalid",
    "-c",
    "user.name=preflight-test",
    "-c",
    "commit.gpgsign=false",
)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *_IDENTITY, *args],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"
    return proc.stdout.strip()


def _write(repo: Path, rel: str, text: str) -> None:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _commit(repo: Path, message: str) -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "--no-verify", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A minimal checkout that PASSES all three clauses."""
    root = tmp_path / "repo"
    root.mkdir()
    proc = subprocess.run(
        ["git", "init", "-b", "main", str(root)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    for rel in REQUIRED_MODULES:
        _write(root, rel, "# stub required governance module\n")
    _write(root, "config/generated_multiplicity.yaml", "aggregation: cumulative_configurations\n")
    _write(root, "CLAUDE.md", "# stub\n")
    head = _commit(root, "base")
    # No network: synthesise the remote-tracking ref the gate reads.
    _git(root, "update-ref", "refs/remotes/origin/main", head)
    return root


def test_clean_current_checkout_passes(repo: Path) -> None:
    assert checkout_halt_reason(repo, fetch_mode="off") is None


def test_missing_required_module_refuses(repo: Path) -> None:
    (repo / REQUIRED_MODULES[0]).unlink()
    reason = checkout_halt_reason(repo, fetch_mode="off")
    assert reason is not None
    assert "missing required governance module" in reason
    assert REQUIRED_MODULES[0] in reason


def test_head_not_containing_upstream_refuses(repo: Path) -> None:
    """The SESSION-16 shape: the upstream tip is not an ancestor of HEAD."""
    base = _git(repo, "rev-parse", "HEAD")
    _write(repo, "upstream_only.txt", "landed upstream\n")
    upstream = _commit(repo, "upstream advance")
    _git(repo, "update-ref", "refs/remotes/origin/main", upstream)
    _git(repo, "reset", "--hard", base)

    reason = checkout_halt_reason(repo, fetch_mode="off")
    assert reason is not None
    assert "does not contain origin/main" in reason
    assert upstream[:12] in reason
    # The honest-limitation note must ride along with an off-mode refusal.
    assert "cached remote-tracking ref of unknown age" in reason


def test_unresolvable_upstream_refuses(repo: Path) -> None:
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    reason = checkout_halt_reason(repo, fetch_mode="off")
    assert reason is not None
    assert "unresolvable" in reason


def test_dirty_tracked_governance_path_refuses(repo: Path) -> None:
    _write(repo, "config/generated_multiplicity.yaml", "aggregation: cumulative_campaigns\n")
    reason = checkout_halt_reason(repo, fetch_mode="off")
    assert reason is not None
    assert "tracked governance paths are modified" in reason
    assert "config/generated_multiplicity.yaml" in reason


def test_untracked_file_in_a_governance_path_does_not_refuse(repo: Path) -> None:
    """Clause (iii) is TRACKED modifications only.

    A scratch file or a new ``_staging`` draft under a governance path must not
    refuse every armed tick — the prose in LOCK-035 am-001 A6 says "tracked", and
    the code has to mean it.
    """
    _write(repo, "src/scratch_note.txt", "untracked scratch\n")
    _write(repo, "config/_staging_draft.yaml", "untracked draft\n")
    assert checkout_halt_reason(repo, fetch_mode="off") is None


def test_staged_but_uncommitted_governance_change_refuses(repo: Path) -> None:
    _write(repo, "config/new_binding.yaml", "x: 1\n")
    _git(repo, "add", "config/new_binding.yaml")
    reason = checkout_halt_reason(repo, fetch_mode="off")
    assert reason is not None
    assert "tracked governance paths are modified" in reason


def test_non_git_directory_refuses(tmp_path: Path) -> None:
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    reason = checkout_halt_reason(plain, fetch_mode="off")
    assert reason is not None
    assert "not a usable git work tree" in reason


def test_hard_fetch_mode_refuses_when_the_fetch_fails(repo: Path) -> None:
    """``hard`` couples the tick to the network by design: no refresh, no run."""
    _git(repo, "remote", "add", "origin", str(repo.parent / "does-not-exist.git"))
    reason = checkout_halt_reason(repo, fetch_mode="hard")
    assert reason is not None
    assert "could not refresh origin/main" in reason


def test_soft_fetch_mode_falls_back_to_the_cached_ref(repo: Path) -> None:
    """``soft`` fails OPEN on a network error — an offline laptop still runs."""
    _git(repo, "remote", "add", "origin", str(repo.parent / "does-not-exist.git"))
    assert checkout_halt_reason(repo, fetch_mode="soft") is None


def test_soft_fetch_failure_still_refuses_a_behind_checkout(repo: Path) -> None:
    base = _git(repo, "rev-parse", "HEAD")
    _write(repo, "upstream_only.txt", "landed upstream\n")
    upstream = _commit(repo, "upstream advance")
    _git(repo, "update-ref", "refs/remotes/origin/main", upstream)
    _git(repo, "reset", "--hard", base)
    _git(repo, "remote", "add", "origin", str(repo.parent / "does-not-exist.git"))

    reason = checkout_halt_reason(repo, fetch_mode="soft")
    assert reason is not None
    assert "does not contain origin/main" in reason
    assert "could not be refreshed" in reason


def test_every_reason_is_a_single_ledger_safe_line(repo: Path) -> None:
    """Reasons land in a CYCLES_LEDGER.md row's ``detail`` column."""
    (repo / REQUIRED_MODULES[0]).unlink()
    reason = checkout_halt_reason(repo, fetch_mode="off")
    assert reason is not None
    assert "\n" not in reason
    assert "\r" not in reason


def test_bogus_fetch_mode_falls_back_to_the_default(repo: Path) -> None:
    assert checkout_halt_reason(repo, fetch_mode="not-a-mode") is None


def test_resolve_fetch_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(FETCH_MODE_ENV, raising=False)
    assert resolve_fetch_mode() in FETCH_MODES
    for mode in FETCH_MODES:
        monkeypatch.setenv(FETCH_MODE_ENV, mode.upper())
        assert resolve_fetch_mode() == mode
    monkeypatch.setenv(FETCH_MODE_ENV, "wat")
    assert resolve_fetch_mode() in FETCH_MODES


def test_governance_paths_exclude_loop_write_targets() -> None:
    """The gate must never be able to refuse because the loop did its job."""
    loop_written = (
        "optionsr_logs/research",
        "optionsr_logs/reports",
        "optionsr_logs/activity",
        "optionsr_logs/audits",
        "data",
        "feature_registry",
        "docs",
    )
    for path in loop_written:
        assert path not in GOVERNANCE_PATHS
