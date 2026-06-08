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
    initiated_by: str | None = None,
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
            initiated_by=initiated_by,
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
        initiated_by="human",  # current_live requires an explicit human grant (LOCK-030)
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
            initiated_by="human",  # pass the live grant so the test exercises the sha256 gate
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


# ---------------------------------------------------------------------------
# Tests 14-23: --amend flag (PR-P.2.1.0.1, LOCK-002)
# ---------------------------------------------------------------------------
#
# All amend tests use _run_amend() which patches REPO_ROOT / REGISTRY_PATH /
# PROMOTIONS_LOG_DIR to a temporary isolated git repo, mirroring _run_promote().
# ---------------------------------------------------------------------------


def _run_amend(
    repo: Path,
    slot: str,
    key: str,
    artifact_uri: str | None = None,
    metrics: dict[str, float] | None = None,
    lock_ref: str | None = None,
    artifact_sha256: dict[str, str] | None = None,
    cli_args: list[str] | None = None,
    per_fold_metrics: dict[str, list[float]] | None = None,
) -> None:
    """Call promote_mod.amend() with REPO_ROOT and REGISTRY_PATH patched to the
    temporary repo so tests never touch the real registry."""
    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR

    promote_mod.REPO_ROOT = repo
    promote_mod.REGISTRY_PATH = repo / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = repo / "optionsr_logs" / "promotions"

    try:
        promote_mod.amend(
            slot=slot,
            key=key,
            artifact_uri=artifact_uri,
            metrics=metrics,
            lock_ref=lock_ref,
            artifact_sha256=artifact_sha256,
            cli_args=cli_args or [],
            per_fold_metrics=per_fold_metrics,
        )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir


def _setup_repo_with_full_entry(tmp_path: Path) -> None:
    """Bootstrap a repo with a fully-populated entry in current_paper."""
    _make_empty_repo(tmp_path)
    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/v1/model.joblib",
        metrics={"lgbm_auc": 0.63, "hmm_log_lik": 0.12},
        lock_ref="LOCK-006",
        artifact_sha256={"hmm.pkl": _H1, "lightgbm.txt": _H2},
    )


# Test 14 — amend adds sha256, preserves metrics --------------------------


def test_amend_adds_artifact_sha256_preserves_metrics(tmp_path):
    """--amend --artifact-sha256 adds a new hash; pre-existing metrics are unchanged."""
    _setup_repo_with_full_entry(tmp_path)

    before = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    prior_metrics = dict(before["metrics"])

    _run_amend(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_sha256={"standardizer.pkl": _H3},
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]

    # sha256 added
    assert after["artifact_sha256"]["standardizer.pkl"] == _H3
    # existing sha256 entries preserved
    assert after["artifact_sha256"]["hmm.pkl"] == _H1
    assert after["artifact_sha256"]["lightgbm.txt"] == _H2
    # metrics byte-equal to prior
    assert after["metrics"] == prior_metrics


# Test 15 — amend preserves promoted_at -----------------------------------


def test_amend_preserves_promoted_at(tmp_path):
    """--amend never overwrites promoted_at, even when other fields change."""
    _make_empty_repo(tmp_path)

    # Write a registry with a known promoted_at value directly (bypass promote()
    # to avoid timestamp non-determinism).
    fixed_ts = "2026-05-20T04:08:19Z"
    reg_yaml = (
        "cemetery: {}\n"
        "current_live: {}\n"
        "current_paper:\n"
        "  regime_v0_1_0:\n"
        f"    artifact_uri: file:///tmp/fake/v1/model.joblib\n"
        f"    lock_ref: LOCK-006\n"
        f"    promoted_at: '{fixed_ts}'\n"
        "    artifact_sha256:\n"
        f"      model.joblib: {_FAKE_SHA256}\n"
    )
    (tmp_path / "models" / "registry.yaml").write_text(reg_yaml)
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "commit",
            "--trailer=X-Promoted-By: promote.py",
            "-m",
            "promote(registry): current_paper.regime_v0_1_0 via scripts/promote.py (LOCK-002)",
        ],
        check=True,
        capture_output=True,
    )

    _run_amend(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        lock_ref="LOCK-999",
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert after["promoted_at"] == fixed_ts
    assert after["lock_ref"] == "LOCK-999"


# Test 16 — amend overwrites only supplied fields -------------------------


def test_amend_overwrites_only_supplied_fields(tmp_path):
    """--amend --artifact-uri B leaves lock_ref untouched."""
    _make_empty_repo(tmp_path)

    reg_yaml = (
        "cemetery: {}\n"
        "current_live: {}\n"
        "current_paper:\n"
        "  regime_v0_1_0:\n"
        "    artifact_uri: file:///tmp/fake/A/model.joblib\n"
        "    lock_ref: LOCK-001\n"
        "    promoted_at: '2026-05-20T04:08:19Z'\n"
        "    artifact_sha256:\n"
        f"      model.joblib: {_FAKE_SHA256}\n"
    )
    (tmp_path / "models" / "registry.yaml").write_text(reg_yaml)
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "commit",
            "--trailer=X-Promoted-By: promote.py",
            "-m",
            "promote(registry): current_paper.regime_v0_1_0 via scripts/promote.py (LOCK-002)",
        ],
        check=True,
        capture_output=True,
    )

    _run_amend(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/B/model.joblib",
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert after["artifact_uri"] == "file:///tmp/fake/B/model.joblib"
    assert after["lock_ref"] == "LOCK-001"


# Test 17 — amend sha256 merge semantics ----------------------------------


def test_amend_sha256_merge_semantics(tmp_path):
    """--amend --artifact-sha256 updates/adds keys without removing existing ones."""
    _make_empty_repo(tmp_path)

    reg_yaml = (
        "cemetery: {}\n"
        "current_live: {}\n"
        "current_paper:\n"
        "  regime_v0_1_0:\n"
        "    artifact_uri: file:///tmp/fake/v1/model.joblib\n"
        "    lock_ref: LOCK-006\n"
        "    promoted_at: '2026-05-20T04:08:19Z'\n"
        "    artifact_sha256:\n"
        f"      a.pkl: {_H1}\n"
        f"      b.pkl: {_H2}\n"
    )
    (tmp_path / "models" / "registry.yaml").write_text(reg_yaml)
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "models/registry.yaml"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "commit",
            "--trailer=X-Promoted-By: promote.py",
            "-m",
            "promote(registry): current_paper.regime_v0_1_0 via scripts/promote.py (LOCK-002)",
        ],
        check=True,
        capture_output=True,
    )

    _run_amend(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        # a.pkl gets NEW hash; c.pkl is added; b.pkl is NOT mentioned → preserved
        artifact_sha256={"a.pkl": _H3, "c.pkl": _H3},
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    sha = after["artifact_sha256"]
    assert sha["a.pkl"] == _H3  # updated
    assert sha["b.pkl"] == _H2  # preserved (not mentioned)
    assert sha["c.pkl"] == _H3  # new


# Test 18 — amend aborts when entry missing --------------------------------


def test_amend_aborts_when_entry_missing(tmp_path):
    """--amend on a non-existent entry must exit(1) with the correct message."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    buf = io.StringIO()
    with pytest.raises(SystemExit) as exc_info:
        with redirect_stderr(buf):
            _run_amend(
                repo=tmp_path,
                slot="current_paper",
                key="nonexistent_v0_0_0",
                artifact_uri="file:///tmp/fake/X/model.joblib",
            )
    assert exc_info.value.code == 1
    assert "requires existing entry" in buf.getvalue()


# Test 19 — amend aborts when no field flags ------------------------------


def test_amend_aborts_when_no_field_flags(tmp_path):
    """--amend without any field flags must exit via main() with the correct message."""
    _setup_repo_with_full_entry(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(["--slot", "current_paper", "--key", "regime_v0_1_0", "--amend"])
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    assert "requires at least one of" in buf.getvalue()


# Test 20 — --force and --amend mutually exclusive -------------------------


def test_amend_and_force_mutually_exclusive(tmp_path):
    """Passing both --force and --amend must exit via main() with an error."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(
                [
                    "--slot",
                    "current_paper",
                    "--key",
                    "regime_v0_1_0",
                    "--artifact-uri",
                    "file:///tmp/fake/model.joblib",
                    "--artifact-sha256",
                    f"model.joblib={_FAKE_SHA256}",
                    "--force",
                    "--amend",
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    assert "mutually exclusive" in buf.getvalue()


# Test 21 — amend writes amend promotion log ------------------------------


def test_amend_writes_amend_promotion_log(tmp_path):
    """--amend must write a *_amend.json log with correct mode and field lists."""
    _setup_repo_with_full_entry(tmp_path)

    _run_amend(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        lock_ref="LOCK-007",
        artifact_sha256={"extra.pkl": _H3},
        cli_args=[
            "--slot",
            "current_paper",
            "--key",
            "regime_v0_1_0",
            "--amend",
            "--lock-ref",
            "LOCK-007",
            "--artifact-sha256",
            f"extra.pkl={_H3}",
        ],
    )

    log_dir = tmp_path / "optionsr_logs" / "promotions"
    amend_logs = list(log_dir.glob("*_amend.json"))
    assert len(amend_logs) == 1, f"Expected 1 amend log, found: {amend_logs}"

    with amend_logs[0].open() as fh:
        log = json.load(fh)

    assert log["mode"] == "amend"
    assert log["slot"] == "current_paper"
    assert log["key"] == "regime_v0_1_0"
    assert "lock_ref" in log["fields_updated"]
    assert "artifact_sha256" in log["fields_updated"]
    # metrics and artifact_uri not supplied → preserved
    assert "metrics" in log["fields_preserved"]
    assert "artifact_uri" in log["fields_preserved"]
    # promoted_at always preserved
    assert "promoted_at" in log["fields_preserved"]
    # sha256 fingerprints present
    assert len(log["prior_entry_sha256"]) == 64
    assert len(log["new_entry_sha256"]) == 64
    assert log["prior_entry_sha256"] != log["new_entry_sha256"]


# Test 22 — amend writes X-Promote-Mode: amend trailer --------------------


def test_amend_writes_promote_mode_trailer(tmp_path):
    """The git commit produced by --amend must carry 'X-Promote-Mode: amend'."""
    _setup_repo_with_full_entry(tmp_path)

    _run_amend(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        lock_ref="LOCK-007",
    )

    msg = _last_commit_message(tmp_path)
    assert "X-Promote-Mode: amend" in msg, f"Trailer not found in commit message:\n{msg}"
    assert "X-Promoted-By: promote.py" in msg, f"Base trailer missing:\n{msg}"


# Test 23 — --force behavior unchanged by --amend addition ----------------


def test_force_unchanged_by_amend_addition(tmp_path):
    """Regression: --force still performs a full overwrite of the existing entry.

    Fields NOT supplied on the CLI (e.g. metrics) must be absent from the
    overwritten entry — --force never preserves unsupplied fields.
    """
    _setup_repo_with_full_entry(tmp_path)

    before = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert "metrics" in before  # confirm the setup populated metrics

    # Force-overwrite with a new URI but no metrics
    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/v2/model.joblib",
        metrics=None,  # explicitly absent
        lock_ref="LOCK-006",
        force=True,
        artifact_sha256={"model.joblib": _FAKE_SHA256},
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert after["artifact_uri"] == "file:///tmp/fake/v2/model.joblib"
    # metrics must be absent — --force does NOT preserve unsupplied fields
    assert "metrics" not in after
    # promoted_at must be present (--force always writes a fresh timestamp)
    assert "promoted_at" in after


# ---------------------------------------------------------------------------
# Tests 24-33: --per-fold-metrics flag (PR-P.2.5, LOCK-002, LOCK-006 §3)
# ---------------------------------------------------------------------------
#
# All tests use _run_amend() / promote_mod.main() with paths patched to
# temporary isolated git repos — no writes to the real registry.
# ---------------------------------------------------------------------------


def _run_amend_pfm(
    repo: Path,
    slot: str,
    key: str,
    per_fold_metrics: dict[str, list[float]] | None = None,
    **kwargs: Any,
) -> None:
    """Convenience wrapper: _run_amend with per_fold_metrics kwarg."""
    _run_amend(repo=repo, slot=slot, key=key, per_fold_metrics=per_fold_metrics, **kwargs)


def _setup_repo_with_pfm_entry(tmp_path: Path) -> None:
    """Bootstrap a repo with a fully-populated entry including per_fold_metrics."""
    _make_empty_repo(tmp_path)
    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/v1/model.joblib",
        metrics={"lgbm_auc": 0.63},
        lock_ref="LOCK-006",
        artifact_sha256={"hmm.pkl": _H1},
    )
    # Amend to add per_fold_metrics via the function API directly
    _run_amend_pfm(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        per_fold_metrics={"agreement_pct_by_fold": [0.5, 0.5, 0.5]},
    )


# Test 24 — per_fold_metrics written correctly in create mode via main() ---


def test_per_fold_metrics_create_mode_writes_correctly(tmp_path):
    """--per-fold-metrics in create mode writes a YAML list under per_fold_metrics:."""
    _make_empty_repo(tmp_path)

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    try:
        rc = promote_mod.main(
            [
                "--slot",
                "cemetery",
                "--key",
                "regime_test",
                "--artifact-uri",
                "s3://optionsrr-models/_regime/vtest/model.joblib",
                "--lock-ref",
                "LOCK-006",
                "--per-fold-metrics",
                "agreement_pct_by_fold=[0.7,0.8,0.6]",
            ]
        )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 0

    reg = _read_registry(tmp_path)
    entry = reg["cemetery"]["regime_test"]
    assert "per_fold_metrics" in entry
    pfm = entry["per_fold_metrics"]
    assert "agreement_pct_by_fold" in pfm
    assert pfm["agreement_pct_by_fold"] == pytest.approx([0.7, 0.8, 0.6])


# Test 25 — amend overwrites existing per_fold_metrics key ------------------


def test_per_fold_metrics_amend_overwrites_existing_key(tmp_path):
    """--amend --per-fold-metrics replaces an existing list for the same key."""
    _setup_repo_with_pfm_entry(tmp_path)

    before = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert before["per_fold_metrics"]["agreement_pct_by_fold"] == pytest.approx([0.5, 0.5, 0.5])

    _run_amend_pfm(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        per_fold_metrics={"agreement_pct_by_fold": [0.7, 0.8, 0.6]},
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert after["per_fold_metrics"]["agreement_pct_by_fold"] == pytest.approx([0.7, 0.8, 0.6])


# Test 26 — amend preserves unmentioned per_fold_metrics keys ---------------


def test_per_fold_metrics_amend_preserves_unmentioned_keys(tmp_path, monkeypatch):
    """--amend with one key supplied leaves other per_fold_metrics keys untouched."""
    # Temporarily expand the allow-list to include a second key for this test only.
    monkeypatch.setattr(
        promote_mod,
        "ALLOWED_PER_FOLD_METRICS",
        frozenset({"agreement_pct_by_fold", "lgb_auc_by_fold"}),
    )

    _make_empty_repo(tmp_path)
    _run_promote(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        artifact_uri="file:///tmp/fake/v1/model.joblib",
        metrics={"lgbm_auc": 0.63},
        lock_ref="LOCK-006",
        artifact_sha256={"hmm.pkl": _H1},
    )
    # Seed entry with TWO per-fold keys
    _run_amend_pfm(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        per_fold_metrics={
            "agreement_pct_by_fold": [0.5, 0.5, 0.5],
            "lgb_auc_by_fold": [0.61, 0.62, 0.63],
        },
    )

    # Amend only agreement_pct_by_fold; lgb_auc_by_fold must survive
    _run_amend_pfm(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        per_fold_metrics={"agreement_pct_by_fold": [0.7, 0.8, 0.6]},
    )

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    pfm = after["per_fold_metrics"]
    assert pfm["agreement_pct_by_fold"] == pytest.approx([0.7, 0.8, 0.6])  # updated
    assert pfm["lgb_auc_by_fold"] == pytest.approx([0.61, 0.62, 0.63])  # preserved


# Test 27 — unknown key aborts ----------------------------------------------


def test_per_fold_metrics_unknown_key_aborts(tmp_path):
    """--per-fold-metrics with a key not in ALLOWED_PER_FOLD_METRICS exits(1)."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(
                [
                    "--slot",
                    "cemetery",
                    "--key",
                    "regime_test",
                    "--artifact-uri",
                    "s3://optionsrr-models/_regime/vtest/model.joblib",
                    "--per-fold-metrics",
                    "unknown_key=[1,2,3]",
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    stderr = buf.getvalue()
    assert "ALLOWED_PER_FOLD_METRICS" in stderr or "not in" in stderr


# Test 28 — invalid JSON aborts ---------------------------------------------


def test_per_fold_metrics_invalid_json_aborts(tmp_path):
    """--per-fold-metrics with non-JSON value exits(1)."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(
                [
                    "--slot",
                    "cemetery",
                    "--key",
                    "regime_test",
                    "--artifact-uri",
                    "s3://optionsrr-models/_regime/vtest/model.joblib",
                    "--per-fold-metrics",
                    "agreement_pct_by_fold=not-a-list",
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    assert "not valid JSON" in buf.getvalue()


# Test 29 — non-numeric list aborts -----------------------------------------


def test_per_fold_metrics_non_numeric_list_aborts(tmp_path):
    """--per-fold-metrics with a list of strings exits(1)."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(
                [
                    "--slot",
                    "cemetery",
                    "--key",
                    "regime_test",
                    "--artifact-uri",
                    "s3://optionsrr-models/_regime/vtest/model.joblib",
                    "--per-fold-metrics",
                    'agreement_pct_by_fold=["a","b"]',
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    assert "array of numbers" in buf.getvalue()


# Test 30 — empty list aborts -----------------------------------------------


def test_per_fold_metrics_empty_list_aborts(tmp_path):
    """--per-fold-metrics with an empty list exits(1)."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(
                [
                    "--slot",
                    "cemetery",
                    "--key",
                    "regime_test",
                    "--artifact-uri",
                    "s3://optionsrr-models/_regime/vtest/model.joblib",
                    "--per-fold-metrics",
                    "agreement_pct_by_fold=[]",
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    assert "non-empty" in buf.getvalue()


# Test 31 — --per-fold-metrics alone satisfies amend field requirement ------


def test_per_fold_metrics_alone_satisfies_amend_field_requirement(tmp_path):
    """--amend --per-fold-metrics alone (no other field flags) must succeed."""
    _setup_repo_with_full_entry(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf_err = io.StringIO()
    try:
        with redirect_stderr(buf_err):
            rc = promote_mod.main(
                [
                    "--slot",
                    "current_paper",
                    "--key",
                    "regime_v0_1_0",
                    "--amend",
                    "--per-fold-metrics",
                    "agreement_pct_by_fold=[0.7,0.8,0.6]",
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 0, f"Expected rc=0 but got rc={rc}; stderr: {buf_err.getvalue()}"

    after = _read_registry(tmp_path)["current_paper"]["regime_v0_1_0"]
    assert "per_fold_metrics" in after
    assert after["per_fold_metrics"]["agreement_pct_by_fold"] == pytest.approx([0.7, 0.8, 0.6])


# Test 32 — missing '=' aborts -----------------------------------------------


def test_per_fold_metrics_missing_equals_aborts(tmp_path):
    """--per-fold-metrics without '=' exits(1) with a format error message."""
    _make_empty_repo(tmp_path)

    import io
    from contextlib import redirect_stderr

    orig_root = promote_mod.REPO_ROOT
    orig_reg = promote_mod.REGISTRY_PATH
    orig_log_dir = promote_mod.PROMOTIONS_LOG_DIR
    promote_mod.REPO_ROOT = tmp_path
    promote_mod.REGISTRY_PATH = tmp_path / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = tmp_path / "optionsr_logs" / "promotions"

    buf = io.StringIO()
    try:
        with redirect_stderr(buf):
            rc = promote_mod.main(
                [
                    "--slot",
                    "cemetery",
                    "--key",
                    "regime_test",
                    "--artifact-uri",
                    "s3://optionsrr-models/_regime/vtest/model.joblib",
                    "--per-fold-metrics",
                    "agreement_pct_by_fold",
                ]
            )
    finally:
        promote_mod.REPO_ROOT = orig_root
        promote_mod.REGISTRY_PATH = orig_reg
        promote_mod.PROMOTIONS_LOG_DIR = orig_log_dir

    assert rc == 1
    assert "KEY=JSON_LIST" in buf.getvalue() or "format" in buf.getvalue()


# Test 33 — amend log JSON includes per_fold_metrics_keys_updated -----------


def test_amend_log_json_includes_per_fold_metrics_keys_updated(tmp_path):
    """The amend log JSON must carry per_fold_metrics_keys_updated: [...]."""
    _setup_repo_with_full_entry(tmp_path)

    _run_amend_pfm(
        repo=tmp_path,
        slot="current_paper",
        key="regime_v0_1_0",
        per_fold_metrics={"agreement_pct_by_fold": [0.7, 0.8, 0.6]},
    )

    log_dir = tmp_path / "optionsr_logs" / "promotions"
    amend_logs = list(log_dir.glob("*_amend.json"))
    assert len(amend_logs) == 1, f"Expected 1 amend log, found: {amend_logs}"

    with amend_logs[0].open() as fh:
        log = json.load(fh)

    assert (
        "per_fold_metrics_keys_updated" in log
    ), f"per_fold_metrics_keys_updated not found in log keys: {list(log.keys())}"
    assert log["per_fold_metrics_keys_updated"] == ["agreement_pct_by_fold"]
