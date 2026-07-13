"""promote.py merged-manifest guard (LOCK-030 amendment 001).

The operator's squash-merge of the ``promo/<key>`` PR is the paper-entry
approval artifact. ``scripts/promote.py --from-merged-manifest <key>`` must:

  (a) fetch origin;
  (b) require ``HEAD == origin/main``;
  (c) require the manifest to EXIST on origin/main (not merged = not approved);
  (d) require sha256(local manifest bytes) == sha256(origin/main manifest
      bytes) — CONTENT equality, never ancestry (squash-merge rewrites SHAs);

and only then run the existing ``promote()`` chain. Separately, ``promote()``
itself fails closed: ``slot="current_paper"`` + ``initiated_by="research_loop"``
without the verified proof raises ``LoopPaperPromotionRejected`` before any
registry/git side effect, while human-initiated paper stays manifest-free.

All tests run in temporary git repos (an ``origin`` repo plus a clone); no
network, no real gh, no writes to the actual ``models/registry.yaml``.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "promote.py"


def _load_promote():
    spec = importlib.util.spec_from_file_location("promote_merged_manifest", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["promote_merged_manifest"] = mod
    spec.loader.exec_module(mod)
    return mod


promote_mod = _load_promote()

# ---------------------------------------------------------------------------
# Fixture data
# ---------------------------------------------------------------------------

KEY = "EDGE-042"
CORRELATION_ID = "corr-20260712-abc123"
_FAKE_SHA256 = "a" * 64


def _manifest_dict() -> dict:
    """A valid manifest with the pinned field names. Carries a fifth metric
    ('extra_metric') to prove the reader sources ONLY the four ship-rule keys."""
    return {
        "schema_version": "1",
        "key": KEY,
        "correlation_id": CORRELATION_ID,
        "created_at": "2026-07-12T00:00:00Z",
        "lock_ref": "LOCK-030-amendment-001",
        "initiated_by": "research_loop",
        "artifact_uri": "s3://optionsrr-models/EDGE-042/v1/model.joblib",
        "metrics": {
            "auc": 0.61,
            "path_ic": 0.05,
            "dsr": 0.97,
            "net_sharpe": 1.4,
            "extra_metric": 9.9,
        },
        "artifacts": [
            {
                "relpath": f"optionsr_logs/research/promotions/{KEY}/quant_memo.md",
                "sha256": "a" * 64,
            },
            {
                "relpath": f"optionsr_logs/research/promotions/{KEY}/board_votes.json",
                "sha256": "b" * 64,
            },
        ],
        "board_votes_digest": "c" * 64,
    }


def _manifest_text() -> str:
    return yaml.safe_dump(_manifest_dict(), sort_keys=True)


# ---------------------------------------------------------------------------
# Git fixtures: an "origin" repo plus a clone (hermetic — local path remote)
# ---------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test")
    _git(path, "config", "commit.gpgsign", "false")


def _make_origin_and_clone(tmp_path: Path, *, manifest_text: str | None) -> Path:
    """Create an origin repo on branch main (registry skeleton [+ manifest]),
    then clone it. Returns the clone path (the repo promote.py runs in)."""
    origin = tmp_path / "origin"
    _init_repo(origin)
    (origin / "models").mkdir()
    (origin / "models" / "registry.yaml").write_text(
        "cemetery: {}\ncurrent_live: {}\ncurrent_paper: {}\n"
    )
    if manifest_text is not None:
        manifest_dir = origin / promote_mod.MANIFEST_RELDIR / KEY
        manifest_dir.mkdir(parents=True)
        (manifest_dir / "promotion_manifest.yaml").write_text(manifest_text)
    _git(origin, "add", "-A")
    _git(origin, "commit", "-m", "seed: registry skeleton + promotion manifest")

    local = tmp_path / "local"
    subprocess.run(
        ["git", "clone", str(origin), str(local)],
        check=True,
        capture_output=True,
        text=True,
    )
    _git(local, "config", "user.email", "test@example.com")
    _git(local, "config", "user.name", "Test")
    _git(local, "config", "commit.gpgsign", "false")
    return local


@contextlib.contextmanager
def _patched_paths(repo: Path) -> Iterator[None]:
    """Point the loaded promote module at *repo* so tests never touch the real
    registry (same pattern as tests/registry/test_promote.py)."""
    orig = (
        promote_mod.REPO_ROOT,
        promote_mod.REGISTRY_PATH,
        promote_mod.PROMOTIONS_LOG_DIR,
    )
    promote_mod.REPO_ROOT = repo
    promote_mod.REGISTRY_PATH = repo / "models" / "registry.yaml"
    promote_mod.PROMOTIONS_LOG_DIR = repo / "optionsr_logs" / "promotions"
    try:
        yield
    finally:
        (
            promote_mod.REPO_ROOT,
            promote_mod.REGISTRY_PATH,
            promote_mod.PROMOTIONS_LOG_DIR,
        ) = orig


def _local_manifest_path(repo: Path) -> Path:
    return repo / promote_mod.MANIFEST_RELDIR / KEY / "promotion_manifest.yaml"


# ---------------------------------------------------------------------------
# Guard step (b): HEAD must equal origin/main
# ---------------------------------------------------------------------------


def test_head_not_origin_main_aborts(tmp_path: Path, capsys) -> None:
    local = _make_origin_and_clone(tmp_path, manifest_text=_manifest_text())
    # Advance local HEAD past origin/main (an unmerged local commit).
    (local / "extra.txt").write_text("ahead\n")
    _git(local, "add", "extra.txt")
    _git(local, "commit", "-m", "local-only commit")

    with _patched_paths(local), pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--from-merged-manifest", KEY])
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "origin/main" in err
    assert "HEAD" in err
    # No registry write happened.
    registry = yaml.safe_load((local / "models" / "registry.yaml").read_text())
    assert registry["current_paper"] == {}


# ---------------------------------------------------------------------------
# Guard step (c): manifest absent on origin/main = not merged = hard abort
# ---------------------------------------------------------------------------


def test_missing_manifest_on_origin_main_aborts(tmp_path: Path, capsys) -> None:
    local = _make_origin_and_clone(tmp_path, manifest_text=None)
    # A local (never-merged) manifest must NOT satisfy the guard.
    manifest_path = _local_manifest_path(local)
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(_manifest_text())

    with _patched_paths(local), pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--from-merged-manifest", KEY])
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "not merged" in err
    registry = yaml.safe_load((local / "models" / "registry.yaml").read_text())
    assert registry["current_paper"] == {}


# ---------------------------------------------------------------------------
# Guard step (d): CONTENT equality between local and origin/main bytes
# ---------------------------------------------------------------------------


def test_local_origin_sha_mismatch_aborts(tmp_path: Path, capsys) -> None:
    local = _make_origin_and_clone(tmp_path, manifest_text=_manifest_text())
    # Tamper with the LOCAL manifest (working tree only, HEAD == origin/main).
    manifest_path = _local_manifest_path(local)
    manifest_path.write_text(manifest_path.read_text() + "# tampered\n")

    with _patched_paths(local), pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--from-merged-manifest", KEY])
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "sha256 mismatch" in err
    registry = yaml.safe_load((local / "models" / "registry.yaml").read_text())
    assert registry["current_paper"] == {}


def test_local_manifest_missing_aborts(tmp_path: Path, capsys) -> None:
    local = _make_origin_and_clone(tmp_path, manifest_text=_manifest_text())
    _local_manifest_path(local).unlink()

    with _patched_paths(local), pytest.raises(SystemExit) as exc_info:
        promote_mod.main(["--from-merged-manifest", KEY])
    assert exc_info.value.code == 1
    assert "local manifest missing" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Happy path: merged + content-equal manifest -> registry write + PR-flow print
# ---------------------------------------------------------------------------


def test_happy_path_writes_registry_entry(tmp_path: Path, capsys) -> None:
    manifest_text = _manifest_text()
    local = _make_origin_and_clone(tmp_path, manifest_text=manifest_text)

    with _patched_paths(local):
        rc = promote_mod.main(["--from-merged-manifest", KEY])
    assert rc == 0

    registry = yaml.safe_load((local / "models" / "registry.yaml").read_text())
    entry = registry["current_paper"][KEY]
    assert entry["initiated_by"] == "research_loop"
    assert entry["promoted_by"] == CORRELATION_ID
    assert entry["lock_ref"] == "LOCK-030-amendment-001"
    assert entry["artifact_uri"] == "s3://optionsrr-models/EDGE-042/v1/model.joblib"
    # ONLY the four ship-rule metric keys are sourced from the manifest.
    assert entry["metrics"] == {
        "auc": 0.61,
        "path_ic": 0.05,
        "dsr": 0.97,
        "net_sharpe": 1.4,
    }
    # Manifest artifacts mapped to --artifact-sha256 semantics: basename=sha256.
    assert entry["artifact_sha256"] == {
        "quant_memo.md": "a" * 64,
        "board_votes.json": "b" * 64,
    }
    # Provenance: the verified relpath + sha256 of the merged manifest bytes.
    assert entry["merged_manifest"] == {
        "relpath": f"{promote_mod.MANIFEST_RELDIR}/{KEY}/promotion_manifest.yaml",
        "sha256": hashlib.sha256(manifest_text.encode("utf-8")).hexdigest(),
    }

    # The registry commit carries the registry_guard trailer.
    msg = _git(local, "log", "-1", "--format=%B").stdout
    assert "X-Promoted-By: promote.py" in msg

    # The next-step registry-PR flow is printed (registry commit rides its own PR).
    out = capsys.readouterr().out
    assert f"git checkout -b promo-registry/{KEY}" in out
    assert f"git push -u origin promo-registry/{KEY}" in out
    assert "gh pr create" in out


# ---------------------------------------------------------------------------
# promote() enforcement: loop paper without proof fails closed
# ---------------------------------------------------------------------------


def _loop_paper_kwargs(**overrides) -> dict:
    kwargs = dict(
        slot="current_paper",
        key=KEY,
        artifact_uri="s3://optionsrr-models/EDGE-042/v1/model.joblib",
        metrics=None,
        lock_ref="LOCK-030-amendment-001",
        force=False,
        artifact_sha256={"model.joblib": _FAKE_SHA256},
        initiated_by="research_loop",
    )
    kwargs.update(overrides)
    return kwargs


def test_loop_paper_without_proof_raises(tmp_path: Path) -> None:
    # sha256 supplied so the call clears step 3; the proof gate must raise
    # BEFORE any git/registry side effect (tmp_path is not even a git repo).
    with _patched_paths(tmp_path), pytest.raises(promote_mod.LoopPaperPromotionRejected):
        promote_mod.promote(**_loop_paper_kwargs())
    assert not (tmp_path / "models" / "registry.yaml").exists()


def test_loop_paper_incomplete_proof_raises(tmp_path: Path) -> None:
    # A proof missing relpath or sha256 is no proof (fail closed).
    with _patched_paths(tmp_path), pytest.raises(promote_mod.LoopPaperPromotionRejected):
        promote_mod.promote(**_loop_paper_kwargs(merged_manifest_proof={"relpath": "x"}))
    with _patched_paths(tmp_path), pytest.raises(promote_mod.LoopPaperPromotionRejected):
        promote_mod.promote(**_loop_paper_kwargs(merged_manifest_proof={}))
    assert not (tmp_path / "models" / "registry.yaml").exists()


def test_human_paper_without_proof_still_works(tmp_path: Path) -> None:
    # Human-initiated (operator-discretionary) paper entries stay manifest-free.
    _init_repo(tmp_path)
    (tmp_path / ".gitkeep").write_text("")
    _git(tmp_path, "add", ".gitkeep")
    _git(tmp_path, "commit", "-m", "chore: initial commit")

    with _patched_paths(tmp_path):
        promote_mod.promote(**_loop_paper_kwargs(initiated_by="human"))

    registry = yaml.safe_load((tmp_path / "models" / "registry.yaml").read_text())
    entry = registry["current_paper"][KEY]
    assert entry["initiated_by"] == "human"
    assert "merged_manifest" not in entry


# ---------------------------------------------------------------------------
# CLI: --from-merged-manifest is mutually exclusive with every field flag
# ---------------------------------------------------------------------------


def test_cli_from_merged_manifest_mutually_exclusive(capsys) -> None:
    rc = promote_mod.main(["--from-merged-manifest", KEY, "--slot", "current_paper", "--key", KEY])
    assert rc == 1
    assert "mutually exclusive" in capsys.readouterr().err
