"""Unit tests for ``scripts/promote.py``.

Three test areas:
  1. Round-trip: promote into an empty fixture registry → assert YAML structure.
  2. Duplicate-key rejection without --force.
  3. Trailer: the resulting git commit carries 'X-Promoted-By: promote.py'.

All tests run in temporary directories with isolated git repos; no network,
no real S3, no writes to the actual ``models/registry.yaml``.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

# ---------------------------------------------------------------------------
# Load promote module without executing main
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "promote.py"


def _load_promote():
    spec = importlib.util.spec_from_file_location("promote", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["promote"] = mod
    spec.loader.exec_module(mod)
    return mod


promote_mod = _load_promote()


# ---------------------------------------------------------------------------
# Git repo fixture
# ---------------------------------------------------------------------------


def _init_git_repo(path: Path) -> None:
    """Initialise a minimal git repo at *path* with an initial empty commit."""

    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-C", str(path), *args],
            check=True,
            capture_output=True,
        )

    git("init", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    # Create an initial commit so HEAD exists
    (path / ".gitkeep").write_text("")
    git("add", ".gitkeep")
    git("commit", "-m", "chore: initial commit")


def _read_registry(repo: Path) -> dict[str, Any]:
    reg_path = repo / "models" / "registry.yaml"
    with reg_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _last_commit_message(repo: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), "log", "-1", "--format=%B"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


# ---------------------------------------------------------------------------
# Helpers that invoke promote() with a patched REPO_ROOT
# ---------------------------------------------------------------------------


def _run_promote(
    repo: Path,
    slot: str,
    key: str,
    artifact_uri: str,
    metrics: dict[str, float] | None = None,
    lock_ref: str = "LOCK-002",
    force: bool = False,
) -> None:
    """Call promote_mod.promote() with REPO_ROOT and REGISTRY_PATH patched to
    the temporary repo so tests never touch the real registry."""
    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR

    promote_mod.REPO_ROOT = repo
    promote_mod.REGISTRY_PATH = repo / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = repo / "optionsr_logs" / "promotions"

    try:
        promote_mod.promote(
            slot=slot,
            key=key,
            artifact_uri=artifact_uri,
            metrics=metrics,
            lock_ref=lock_ref,
            force=force,
        )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir


# ---------------------------------------------------------------------------
# Test 1: round-trip into empty registry
# ---------------------------------------------------------------------------


def test_promote_round_trip_empty_registry(tmp_path):
    """Promote a key into an empty registry; assert YAML structure is correct."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    # Start with an empty-skeleton registry (same as bootstrap state)
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "chore: add empty registry"],
        check=True,
        capture_output=True,
    )

    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/model.joblib",
        metrics={
            "hmm_log_lik_improvement_nats": 0.12,
            "lgbm_auc": 0.63,
            "viterbi_argmax_agreement": 0.74,
        },
        lock_ref="LOCK-006",
    )

    reg = _read_registry(tmp_path)

    # Top-level structure
    assert set(reg.keys()) == {"current_paper", "current_live", "cemetery"}
    assert reg["current_live"] == {}
    assert reg["cemetery"] == {}

    # The promoted entry
    entry = reg["current_paper"]["regime_v0_1_0"]
    assert entry["artifact_uri"] == "file:///tmp/fake/model.joblib"
    assert entry["lock_ref"] == "LOCK-006"
    assert "promoted_at" in entry
    assert entry["metrics"]["lgbm_auc"] == pytest.approx(0.63)
    assert entry["metrics"]["hmm_log_lik_improvement_nats"] == pytest.approx(0.12)
    assert entry["metrics"]["viterbi_argmax_agreement"] == pytest.approx(0.74)


def test_promote_without_metrics(tmp_path):
    """Promote a key without --metrics-json; assert 'metrics' key is absent."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "chore: add empty registry"],
        check=True,
        capture_output=True,
    )

    _run_promote(
        repo=tmp_path,
        slot="cemetery",
        key="old_model_v0_0_1",
        artifact_uri="s3://optionsrr-models/_regime/v0.0.1/model.joblib",
        lock_ref="LOCK-002",
    )

    reg = _read_registry(tmp_path)
    entry = reg["cemetery"]["old_model_v0_0_1"]
    assert "metrics" not in entry


# ---------------------------------------------------------------------------
# Test 2: duplicate-key rejection
# ---------------------------------------------------------------------------


def _setup_repo_with_entry(tmp_path: Path) -> None:
    """Helper: create a repo with one existing entry in current_paper."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "chore: add empty registry"],
        check=True,
        capture_output=True,
    )
    # First promotion
    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/v1/model.joblib",
        lock_ref="LOCK-006",
    )


def test_duplicate_key_rejected_without_force(tmp_path):
    """Second promotion of the same key into the same slot must raise SystemExit."""
    _setup_repo_with_entry(tmp_path)

    with pytest.raises(SystemExit) as exc_info:
        _run_promote(
            repo=tmp_path,
            slot="current_paper",
            key="regime_v0_1_0",
            artifact_uri="file:///tmp/fake/v2/model.joblib",
            lock_ref="LOCK-006",
            force=False,
        )
    assert exc_info.value.code == 1


def test_duplicate_key_allowed_with_force(tmp_path):
    """Second promotion with --force must overwrite the existing entry."""
    _setup_repo_with_entry(tmp_path)

    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/v2/model.joblib",
        lock_ref="LOCK-006",
        force=True,
    )

    reg = _read_registry(tmp_path)
    assert (
        reg["current_paper"]["regime_v0_1_0"]["artifact_uri"] == "file:///tmp/fake/v2/model.joblib"
    )


# ---------------------------------------------------------------------------
# Test 3: X-Promoted-By trailer in the resulting commit
# ---------------------------------------------------------------------------


def test_commit_carries_promoted_by_trailer(tmp_path):
    """After promote(), the HEAD commit message must contain
    'X-Promoted-By: promote.py'."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "chore: add empty registry"],
        check=True,
        capture_output=True,
    )

    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/model.joblib",
        lock_ref="LOCK-006",
    )

    msg = _last_commit_message(tmp_path)
    assert "X-Promoted-By: promote.py" in msg, f"Trailer not found in commit message:\n{msg}"


def test_commit_message_references_slot_and_key(tmp_path):
    """Commit message must reference both the slot and the key."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "chore: add empty registry"],
        check=True,
        capture_output=True,
    )

    _run_promote(
        repo=tmp_path,
        slot="current_live",
        key="sleeve_a_v1_0_0",
        artifact_uri="s3://optionsrr-models/A/v1.0.0/model.joblib",
        lock_ref="LOCK-002",
    )

    msg = _last_commit_message(tmp_path)
    assert "current_live" in msg
    assert "sleeve_a_v1_0_0" in msg


# ---------------------------------------------------------------------------
# Test 4: invalid URI scheme rejected
# ---------------------------------------------------------------------------


def test_invalid_uri_scheme_rejected(tmp_path):
    """artifact_uri that is not s3:// or file:// must raise SystemExit."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )

    with pytest.raises(SystemExit) as exc_info:
        _run_promote(
            repo=tmp_path,
            slot="current_paper",
            key="bad_model",
            artifact_uri="https://some-bucket/model.joblib",
            lock_ref="LOCK-002",
        )
    assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# Test 5: promotion log written
# ---------------------------------------------------------------------------


def test_promotion_log_written(tmp_path):
    """A JSON promotion log must be written to optionsr_logs/promotions/."""
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "registry.yaml").write_text(
        "current_paper: {}\ncurrent_live: {}\ncemetery: {}\n"
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "-m", "chore: add empty registry"],
        check=True,
        capture_output=True,
    )

    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/model.joblib",
        metrics={"lgbm_auc": 0.61},
        lock_ref="LOCK-006",
    )

    log_dir = tmp_path / "optionsr_logs" / "promotions"
    logs = list(log_dir.glob("*.json"))
    assert len(logs) == 1

    with logs[0].open() as fh:
        log = json.load(fh)
    assert log["slot"] == "current_paper"
    assert log["key"] == "regime_v0_1_0"
    assert log["lock_ref"] == "LOCK-006"
    assert "commit_sha" in log
    assert log["metrics"]["lgbm_auc"] == pytest.approx(0.61)
