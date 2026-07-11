"""Durability tests for scripts/log_trial.py (AUDIT-DURABILITY).

Tests added by PR-AUDIT-DURABILITY covering:
  1. Increment commit lands with exact message format + X-Trial-Logged-By trailer.
  2. Commit contains ONLY the manifest path.
  3. --cid flows into the commit message.
  4. Ancestry check refuses after a simulated git reset --hard past a counted
     increment (non-zero exit).
  5. Regression-belt refusal when working-tree manifest n < HEAD-committed n.
  6. push failure is swallowed; increment still exits 0.
  7. Commit failure -> persist.trial_commit_failed event + exit 0.

All tests run in hermetic tmp-git-repo fixtures; no network, push helper stubbed.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

# ---------------------------------------------------------------------------
# Module loading (fresh per test to avoid cross-test monkeypatch bleed)
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "log_trial.py"


def _load() -> ModuleType:
    """Load log_trial.py fresh (not cached in sys.modules)."""
    spec = importlib.util.spec_from_file_location("log_trial_dur_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# ---------------------------------------------------------------------------
# Fixture: tmp git repo with the manifest already committed once at n=0
# ---------------------------------------------------------------------------


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


@pytest.fixture()
def tmp_git_repo(tmp_path: Path) -> Path:
    """Bare-bones git repo with an initial manifest commit at n=0."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@test.com")
    _git(repo, "config", "user.name", "Test")

    manifest_dir = repo / "optionsr_logs"
    manifest_dir.mkdir(parents=True)
    manifest_path = manifest_dir / "trial_manifest.json"
    manifest_path.write_text(
        json.dumps({"n": 0, "history": []}, indent=2) + "\n",
        encoding="utf-8",
    )
    _git(repo, "add", "optionsr_logs/trial_manifest.json")
    _git(repo, "commit", "-m", "chore: initial manifest\n\nX-Trial-Logged-By: log_trial.py")
    return repo


@pytest.fixture()
def tmp_manifest_in_git_repo(tmp_git_repo: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Redirect log_trial module globals to the tmp git repo; return (mod, manifest).

    OPTIONSRR_ACTIVITY_ROOT is isolated to a tmp subdirectory so activity-log
    writes (e.g. persist.push_failed, persist.trial_commit_failed) do not
    pollute the real optionsr_logs/activity/ ledger.
    """
    mod = _load()
    manifest = tmp_git_repo / "optionsr_logs" / "trial_manifest.json"
    lock = tmp_git_repo / "optionsr_logs" / "trial_manifest.json.lock"
    monkeypatch.setattr(mod, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(mod, "LOCK_PATH", lock)
    monkeypatch.setattr(mod, "REPO_ROOT", tmp_git_repo)
    activity_root = tmp_path / "activity"
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(activity_root))
    return mod, manifest


# ---------------------------------------------------------------------------
# Shared stub builder: intercepts git add/commit/push by exact subcommand,
# not by substring-matching the full command string (which can include path
# components that accidentally contain "push" or "commit" from pytest tmpdir names).
# ---------------------------------------------------------------------------


def _git_subcommand(cmd: list[str]) -> str | None:
    """Return the git subcommand token (e.g. 'add', 'commit', 'push'), or None."""
    # cmd shape: ['git', '-C', '<path>', '<subcommand>', ...]
    # or:        ['git', '-C', '<path>', 'rev-parse', ...]
    if not cmd or cmd[0] != "git":
        return None
    for tok in cmd[1:]:
        if not tok.startswith("-"):
            continue
        # skip flag-like tokens
    # find first non-flag token after 'git'
    for tok in cmd[1:]:
        if tok.startswith("-"):
            continue
        # This is the subcommand (possibly a '-C' path was consumed already)
        # Handle 'git -C <path> <subcmd>': first non-flag is the path value,
        # second is the subcommand.
        pass
    # Robust: find '-C' and skip its value, then take the next non-flag.
    i = 1
    while i < len(cmd):
        tok = cmd[i]
        if tok == "-C":
            i += 2  # skip '-C' and its value
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok  # first non-flag, non-value token = subcommand
    return None


# ---------------------------------------------------------------------------
# Test 1 + 2 + 3: commit message format, trailer, single-file scope, --cid
# ---------------------------------------------------------------------------


def test_increment_commit_message_format_and_trailer(
    tmp_manifest_in_git_repo: tuple[ModuleType, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Commit message must be 'trial: n=<N> (<cid>)' + X-Trial-Logged-By trailer."""
    mod, _ = tmp_manifest_in_git_repo
    captured: list[list[str]] = []

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        captured.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout="deadbeef\n", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    rc = mod.cmd_increment(cid="CAMP-testcid1234567")
    assert rc == 0

    commit_calls = [c for c in captured if _git_subcommand(c) == "commit"]
    assert commit_calls, f"no git commit call found; captured: {captured}"
    commit_cmd = commit_calls[0]

    msg_idx = commit_cmd.index("-m") + 1
    msg = commit_cmd[msg_idx]

    # Subject line.
    assert msg.startswith(
        "trial: n=1 (CAMP-testcid1234567)"
    ), f"unexpected commit subject in: {msg!r}"
    # Trailer must be separated by blank line.
    assert "\n\nX-Trial-Logged-By: log_trial.py" in msg, f"trailer not found in message: {msg!r}"
    # Simulate guard grep: the trailer line starts at column 0.
    trailer_lines = [line for line in msg.splitlines() if line.startswith("X-Trial-Logged-By:")]
    assert trailer_lines, "X-Trial-Logged-By trailer line not found"
    assert "log_trial.py" in trailer_lines[0]


def test_increment_commit_contains_only_manifest(
    tmp_manifest_in_git_repo: tuple[ModuleType, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The git commit command must use '-- <manifest>' to scope to the manifest only."""
    mod, _ = tmp_manifest_in_git_repo
    captured: list[list[str]] = []

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        captured.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)
    mod.cmd_increment(cid="cid-scope-test")

    commit_calls = [c for c in captured if _git_subcommand(c) == "commit"]
    assert commit_calls
    commit_cmd = commit_calls[0]

    assert "--" in commit_cmd, f"'--' not in commit cmd: {commit_cmd}"
    sep_idx = commit_cmd.index("--")
    path_args = commit_cmd[sep_idx + 1 :]
    assert (
        len(path_args) == 1
    ), f"commit scope must be exactly one path (the manifest), got: {path_args}"
    assert "trial_manifest.json" in path_args[0]


def test_cid_flows_into_commit_message(
    tmp_manifest_in_git_repo: tuple[ModuleType, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The --cid value must appear verbatim in the commit subject."""
    mod, _ = tmp_manifest_in_git_repo
    captured: list[list[str]] = []

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        captured.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)
    mod.cmd_increment(cid="CAMP-unique9876abcd")

    commit_calls = [c for c in captured if _git_subcommand(c) == "commit"]
    assert commit_calls
    msg = commit_calls[0][commit_calls[0].index("-m") + 1]
    assert "CAMP-unique9876abcd" in msg


# ---------------------------------------------------------------------------
# Test 4: ancestry check refuses after simulated git reset
# The cleanest approach: write a manifest with a history entry pointing at a
# git_commit SHA that is NOT an ancestor of HEAD (we can fake HEAD commit).
# We use a real tmp-git-repo and manipulate the manifest JSON directly so the
# recorded git_commit is an orphan SHA that will never be merge-base-ancestor.
# ---------------------------------------------------------------------------


def test_ancestry_check_refuses_after_reset(
    tmp_git_repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ancestry guard must exit non-zero when last recorded commit is not ancestor of HEAD."""
    mod = _load()
    manifest = tmp_git_repo / "optionsr_logs" / "trial_manifest.json"
    lock = tmp_git_repo / "optionsr_logs" / "trial_manifest.json.lock"
    monkeypatch.setattr(mod, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(mod, "LOCK_PATH", lock)
    monkeypatch.setattr(mod, "REPO_ROOT", tmp_git_repo)
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))

    # Strategy: advance HEAD to new_head, then reset back to head.
    # After the reset, write a manifest (on disk only, no git add) that records
    # new_head in its history. new_head is now NOT reachable from current HEAD,
    # so the ancestry check must refuse.
    head = _git(tmp_git_repo, "rev-parse", "HEAD").stdout.strip()

    dummy = tmp_git_repo / "dummy_ancestry.txt"
    dummy.write_text("advance HEAD", encoding="utf-8")
    _git(tmp_git_repo, "add", "dummy_ancestry.txt")
    _git(tmp_git_repo, "commit", "-m", "chore: advance HEAD for ancestry test")
    new_head = _git(tmp_git_repo, "rev-parse", "HEAD").stdout.strip()

    # Reset HEAD back — new_head is now NOT an ancestor of current HEAD.
    _git(tmp_git_repo, "reset", "--hard", head)

    # NOW write the forged manifest on disk (after the reset so git reset --hard
    # cannot overwrite it). The history entry points at new_head which is no
    # longer reachable from the current HEAD.
    manifest.write_text(
        json.dumps(
            {
                "n": 1,
                "history": [
                    {"n": 1, "ts": "2026-06-10T00:00:00Z", "git_commit": new_head, "caller": "test"}
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # The ancestry check should refuse because new_head is not ancestor of HEAD.
    with pytest.raises(SystemExit) as exc_info:
        mod.cmd_increment(cid="CAMP-post-reset")
    assert exc_info.value.code != 0, "ancestry guard must exit non-zero"



def test_ancestry_check_tolerates_commit_durable_on_evidence_ref(
    tmp_git_repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A last git_commit reachable from refs/heads/research-evidence is valid.

    Squash-merge workflows orphan the session SHA a trial was recorded under;
    a manifest restored from the evidence belt (the guard's own documented
    reconciliation) records a commit that never joined HEAD's lineage but IS
    durable on the evidence ref. The count is intact, so the increment must
    proceed (SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10 reconciliation
    finding). A commit durable NOWHERE still refuses (previous test).
    """
    mod = _load()
    manifest = tmp_git_repo / "optionsr_logs" / "trial_manifest.json"
    lock = tmp_git_repo / "optionsr_logs" / "trial_manifest.json.lock"
    monkeypatch.setattr(mod, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(mod, "LOCK_PATH", lock)
    monkeypatch.setattr(mod, "REPO_ROOT", tmp_git_repo)
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))

    head = _git(tmp_git_repo, "rev-parse", "HEAD").stdout.strip()
    dummy = tmp_git_repo / "dummy_evidence_ref.txt"
    dummy.write_text("advance HEAD", encoding="utf-8")
    _git(tmp_git_repo, "add", "dummy_evidence_ref.txt")
    _git(tmp_git_repo, "commit", "-m", "chore: session commit later orphaned by squash")
    orphaned = _git(tmp_git_repo, "rev-parse", "HEAD").stdout.strip()

    # The evidence belt captured the trial commit before the lineage diverged.
    _git(tmp_git_repo, "update-ref", "refs/heads/research-evidence", orphaned)
    _git(tmp_git_repo, "reset", "--hard", head)

    manifest.write_text(
        json.dumps(
            {
                "n": 1,
                "history": [
                    {"n": 1, "ts": "2026-06-16T00:00:00Z", "git_commit": orphaned, "caller": "test"}
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # Must NOT refuse: the recorded commit is durable on the evidence ref and
    # the working-tree n equals the durable max (nothing rewound).
    mod.cmd_increment(cid="CAMP-evidence-restore")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["n"] == 2


# ---------------------------------------------------------------------------
# Test 5: regression-belt refusal (working-tree n < HEAD-committed n)
# ---------------------------------------------------------------------------


def test_regression_belt_refuses_when_committed_n_greater(
    tmp_git_repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression belt must refuse when HEAD-committed manifest n > working-tree n."""
    mod = _load()
    manifest = tmp_git_repo / "optionsr_logs" / "trial_manifest.json"
    lock = tmp_git_repo / "optionsr_logs" / "trial_manifest.json.lock"
    monkeypatch.setattr(mod, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(mod, "LOCK_PATH", lock)
    monkeypatch.setattr(mod, "REPO_ROOT", tmp_git_repo)
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))

    # Commit a manifest with n=5 into HEAD.
    manifest.write_text(
        json.dumps(
            {
                "n": 5,
                "history": [
                    {"n": i, "ts": "t", "git_commit": "abc", "caller": "x"} for i in range(1, 6)
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _git(tmp_git_repo, "add", "optionsr_logs/trial_manifest.json")
    _git(
        tmp_git_repo,
        "commit",
        "-m",
        "trial: n=5 (test)\n\nX-Trial-Logged-By: log_trial.py",
    )

    # Now revert the working-tree file back to n=3 (the S2-V6 signature).
    manifest.write_text(
        json.dumps(
            {
                "n": 3,
                "history": [
                    {"n": i, "ts": "t", "git_commit": "abc", "caller": "x"} for i in range(1, 4)
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # The regression belt should refuse.
    with pytest.raises(SystemExit) as exc_info:
        mod.cmd_increment(cid="CAMP-belt-test")
    assert exc_info.value.code != 0, "regression belt must exit non-zero"


# ---------------------------------------------------------------------------
# Test 6: push failure swallowed (increment still exits 0)
# ---------------------------------------------------------------------------


def test_push_failure_swallowed(
    tmp_manifest_in_git_repo: tuple[ModuleType, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A push failure must not propagate; the increment still exits 0."""
    mod, _ = tmp_manifest_in_git_repo

    # Stub subprocess.run: git add/commit succeed; git push fails.
    # Use exact subcommand matching to avoid false positives from path names.
    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        sub = _git_subcommand(cmd)
        if sub == "push":
            raise subprocess.CalledProcessError(1, cmd, stderr=b"remote: access denied")
        return subprocess.CompletedProcess(cmd, 0, stdout="deadbeef\n", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    rc = mod.cmd_increment(cid="CAMP-push-fail-test")
    assert rc == 0


# ---------------------------------------------------------------------------
# Test 7: commit failure -> persist.trial_commit_failed event + exit 0
# ---------------------------------------------------------------------------


def test_commit_failure_ledgered_and_exits_zero(
    tmp_manifest_in_git_repo: tuple[ModuleType, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A git commit failure must emit persist.trial_commit_failed and exit 0."""
    from datetime import UTC, datetime

    from optionsr.lib.activity_log import read_activity

    mod, _ = tmp_manifest_in_git_repo
    activity_root = tmp_path / "activity"

    # Patch _try_activity_log to use our tmp activity_root.
    def _fake_try_activity_log(event: str, cid: str, **fields: Any) -> None:
        from optionsr.lib.activity_log import log_activity

        log_activity(
            event,
            domain="persist",
            env="research",
            actor="log_trial",
            correlation_id=cid,
            activity_root=activity_root,
            **fields,
        )

    monkeypatch.setattr(mod, "_try_activity_log", _fake_try_activity_log)

    # Stub subprocess.run: git add succeeds; git commit fails.
    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        sub = _git_subcommand(cmd)
        if sub == "commit":
            raise subprocess.CalledProcessError(1, cmd, stderr=b"nothing to commit")
        return subprocess.CompletedProcess(cmd, 0, stdout="deadbeef\n", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    rc = mod.cmd_increment(cid="CAMP-commit-fail")
    assert rc == 0, "commit failure must not change exit code"

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    records = read_activity("persist", today, activity_root=activity_root)
    assert any(
        r.get("event") == "persist.trial_commit_failed" for r in records
    ), f"persist.trial_commit_failed not found in {records}"


# ---------------------------------------------------------------------------
# Test 8 (canonical S2-V6): git reset --hard past a counted increment is refused
# ---------------------------------------------------------------------------


def test_canonical_reset_hard_refused(
    tmp_git_repo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The canonical S2-V6 attack (git reset --hard past an increment) must be refused.

    Sequence:
      1. cmd_increment -> creates trial commit C1; updates refs/heads/research-evidence
         to C1 (local ref update in _update_local_evidence_ref).
      2. git reset --hard <C0> -> rewinds HEAD AND the working-tree manifest to n=0.
         After the reset HEAD-committed manifest has n=0, matching the working tree
         (so the old regression belt would pass). But refs/heads/research-evidence
         still points at C1 with n=1.
      3. cmd_increment -> must refuse because research-evidence manifest n=1 > working n=0.
    """
    mod = _load()
    manifest = tmp_git_repo / "optionsr_logs" / "trial_manifest.json"
    lock = tmp_git_repo / "optionsr_logs" / "trial_manifest.json.lock"
    monkeypatch.setattr(mod, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(mod, "LOCK_PATH", lock)
    monkeypatch.setattr(mod, "REPO_ROOT", tmp_git_repo)
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "activity"))

    # Record C0 before any increment.
    c0 = _git(tmp_git_repo, "rev-parse", "HEAD").stdout.strip()

    # Step 1: first increment — creates trial commit C1 and updates
    #         refs/heads/research-evidence locally.
    rc = mod.cmd_increment(cid="CAMP-pre-reset")
    assert rc == 0, "first increment must succeed"

    # Confirm research-evidence now exists locally and points past C0.
    result = _git(tmp_git_repo, "rev-parse", "refs/heads/research-evidence", check=False)
    assert (
        result.returncode == 0
    ), "refs/heads/research-evidence must exist after _update_local_evidence_ref"
    evidence_sha = result.stdout.strip()
    assert evidence_sha != c0, "research-evidence must have advanced past C0"

    # Step 2: canonical S2-V6 attack — reset HEAD back to C0, which also
    #         rewinds the working-tree manifest to n=0.
    _git(tmp_git_repo, "reset", "--hard", c0)
    wt_manifest = json.loads(manifest.read_text(encoding="utf-8"))
    assert wt_manifest["n"] == 0, "working-tree manifest must be back at n=0 after reset"

    # Confirm the refs/heads/research-evidence ref did NOT move (reset only
    # moves HEAD / its branch pointer, not named refs).
    result2 = _git(tmp_git_repo, "rev-parse", "refs/heads/research-evidence", check=False)
    assert result2.returncode == 0
    assert (
        result2.stdout.strip() == evidence_sha
    ), "refs/heads/research-evidence must be unchanged after reset --hard"

    # Step 3: second increment must be REFUSED because research-evidence
    #         has manifest n=1 > working-tree n=0.
    with pytest.raises(SystemExit) as exc_info:
        mod.cmd_increment(cid="CAMP-post-reset")
    assert (
        exc_info.value.code != 0
    ), "canonical reset guard must exit non-zero (S2-V6 duplicate-N prevented)"
