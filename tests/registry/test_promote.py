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

# ---------------------------------------------------------------------------
# Canonical test fixture: a valid 64-hex-char sha256 (all zeros — never a
# real artifact hash; used only in unit tests to satisfy the required-for-
# paper/live validation without touching real S3).
# ---------------------------------------------------------------------------
_FAKE_SHA256 = "a" * 64
_FAKE_SHA256_MAP: dict[str, str] = {"model.joblib": _FAKE_SHA256}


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
    artifact_sha256: dict[str, str] | None = None,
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
            artifact_sha256=artifact_sha256,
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
        artifact_sha256=_FAKE_SHA256_MAP,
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
        artifact_sha256=_FAKE_SHA256_MAP,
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
            artifact_sha256=_FAKE_SHA256_MAP,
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
        artifact_sha256=_FAKE_SHA256_MAP,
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
        artifact_sha256=_FAKE_SHA256_MAP,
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
        artifact_sha256=_FAKE_SHA256_MAP,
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
        artifact_sha256=_FAKE_SHA256_MAP,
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


# ---------------------------------------------------------------------------
# Tests 6-12: --artifact-sha256 feature (PR-P.2.1, LOCK-002)
# ---------------------------------------------------------------------------

# Canonical sha256 hashes used across the new tests — 64 lowercase hex chars each.
_H1 = "74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6"
_H2 = "f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4"
_H3 = "67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67"


def _make_empty_repo(tmp_path: Path) -> None:
    """Bootstrap a git repo with an empty-skeleton registry.yaml committed."""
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


# Test 6 -------------------------------------------------------------------


def test_promote_artifact_sha256_required_for_paper(tmp_path):
    """current_paper invocation without any --artifact-sha256 must exit(1)."""
    _make_empty_repo(tmp_path)

    with pytest.raises(SystemExit) as exc_info:
        _run_promote(
            repo=tmp_path,
            slot="current_paper",
            key="model_v0_1_0",
            artifact_uri="file:///tmp/fake/model.joblib",
            lock_ref="LOCK-006",
            artifact_sha256=None,
        )
    assert exc_info.value.code == 1


# Test 7 -------------------------------------------------------------------


def test_promote_artifact_sha256_required_for_live(tmp_path):
    """current_live invocation without any --artifact-sha256 must exit(1)."""
    _make_empty_repo(tmp_path)

    with pytest.raises(SystemExit) as exc_info:
        _run_promote(
            repo=tmp_path,
            slot="current_live",
            key="model_v1_0_0",
            artifact_uri="s3://optionsrr-models/_regime/v1.0.0/model.joblib",
            lock_ref="LOCK-006",
            artifact_sha256=None,
        )
    assert exc_info.value.code == 1


# Test 8 -------------------------------------------------------------------


def test_promote_artifact_sha256_optional_for_cemetery(tmp_path):
    """cemetery slot does NOT require --artifact-sha256; must succeed without it."""
    _make_empty_repo(tmp_path)

    # Should not raise — cemetery is exempt from the sha256 requirement.
    _run_promote(
        repo=tmp_path,
        slot="cemetery",
        key="retired_v0_0_1",
        artifact_uri="s3://optionsrr-models/_regime/v0.0.1/model.joblib",
        lock_ref="LOCK-002",
        artifact_sha256=None,
    )

    reg = _read_registry(tmp_path)
    entry = reg["cemetery"]["retired_v0_0_1"]
    assert "artifact_sha256" not in entry


# Test 9 -------------------------------------------------------------------


def test_promote_artifact_sha256_format_validation(tmp_path):
    """Non-hex or wrong-length hashes must be rejected by _validate_artifact_sha256."""
    # Too short
    with pytest.raises(SystemExit) as exc_info:
        promote_mod._validate_artifact_sha256(["model.joblib=abc123"])
    assert exc_info.value.code == 1

    # Correct length but uppercase (not lowercase hex)
    bad_upper = "A" * 64
    with pytest.raises(SystemExit) as exc_info:
        promote_mod._validate_artifact_sha256([f"model.joblib={bad_upper}"])
    assert exc_info.value.code == 1

    # Non-hex characters
    bad_chars = "z" * 64
    with pytest.raises(SystemExit) as exc_info:
        promote_mod._validate_artifact_sha256([f"model.joblib={bad_chars}"])
    assert exc_info.value.code == 1

    # Exactly 64 lowercase hex — must succeed
    good = "a" * 64
    result = promote_mod._validate_artifact_sha256([f"model.joblib={good}"])
    assert result == {"model.joblib": good}


# Test 10 ------------------------------------------------------------------


def test_promote_artifact_sha256_duplicate_filename(tmp_path):
    """Two --artifact-sha256 pairs with the same filename must exit(1)."""
    with pytest.raises(SystemExit) as exc_info:
        promote_mod._validate_artifact_sha256(
            [
                f"model.joblib={_H1}",
                f"model.joblib={_H2}",
            ]
        )
    assert exc_info.value.code == 1


# Test 11 ------------------------------------------------------------------


def test_promote_artifact_sha256_path_traversal_rejected(tmp_path):
    """Filenames containing '/' (path traversal) must be rejected."""
    with pytest.raises(SystemExit) as exc_info:
        promote_mod._validate_artifact_sha256([f"sub/model.joblib={_H1}"])
    assert exc_info.value.code == 1


# Test 12 ------------------------------------------------------------------


def test_promote_artifact_sha256_writes_to_registry(tmp_path):
    """Successful invocation writes artifact_sha256 map to the registry entry."""
    _make_empty_repo(tmp_path)

    sha256_map = {
        "hmm.pkl": _H1,
        "lightgbm.txt": _H2,
        "standardizer.pkl": _H3,
    }

    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_2_0",
        artifact_uri="s3://optionsrr-models/_regime/v0.2.0/model.joblib",
        lock_ref="LOCK-006",
        artifact_sha256=sha256_map,
    )

    reg = _read_registry(tmp_path)
    entry = reg["current_paper"]["regime_v0_2_0"]

    assert "artifact_sha256" in entry
    assert entry["artifact_sha256"]["hmm.pkl"] == _H1
    assert entry["artifact_sha256"]["lightgbm.txt"] == _H2
    assert entry["artifact_sha256"]["standardizer.pkl"] == _H3

    # Also verify the promotion log carries the sha256 map.
    log_dir = tmp_path / "optionsr_logs" / "promotions"
    logs = list(log_dir.glob("*.json"))
    assert len(logs) == 1
    with logs[0].open() as fh:
        log_data = json.load(fh)
    assert log_data["artifact_sha256"] == sha256_map


# Test 13 ------------------------------------------------------------------


def test_promote_existing_entry_without_sha256_still_loads(tmp_path):
    """Backward compat: a registry file without artifact_sha256 on an entry
    must load without error (missing key treated as absent).

    This simulates the existing regime_v0_1_0 entry (written before PR-P.2.1)
    that has no artifact_sha256 block.
    """
    _init_git_repo(tmp_path)
    (tmp_path / "models").mkdir()
    # Write a registry file that mimics the pre-PR-P.2.1 regime_v0_1_0 entry.
    old_registry_yaml = (
        "cemetery: {}\n"
        "current_live: {}\n"
        "current_paper:\n"
        "  regime_v0_1_0:\n"
        "    artifact_uri: s3://optionsrr-models/_regime/v0.1.0/model.joblib\n"
        "    lock_ref: LOCK-006\n"
        "    promoted_at: '2026-05-20T04:08:19Z'\n"
        "    metrics:\n"
        "      lgbm_auc: 0.63\n"
    )
    (tmp_path / "models" / "registry.yaml").write_text(old_registry_yaml)

    # Patch REGISTRY_PATH to the tmp file and call _load_registry — must not raise.
    orig_reg = promote_mod.REGISTRY_PATH
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    try:
        data = promote_mod._load_registry()
    finally:
        promote_mod.REGISTRY_PATH = orig_reg

    entry = data["current_paper"]["regime_v0_1_0"]
    assert entry["artifact_uri"] == "s3://optionsrr-models/_regime/v0.1.0/model.joblib"
    # artifact_sha256 key is simply absent — no KeyError, no crash.
    assert "artifact_sha256" not in entry
