"""Tests for scripts/ci/check_promo_branch.py (LOCK-030 amendment 001 A1(c)).

Hermetic — every test builds a throwaway git repo under tmp_path; no network,
no real gh, no dependence on the optionsrr checkout's refs. Covers:

  - clean promo packet (manifest + memo + report + held record) -> exit 0
  - smuggled scripts/promote.py change -> exit 1, scripts/** named
  - smuggled models/registry.yaml -> exit 1, LOCK-002 named
  - smuggled .github workflow edit -> exit 1, .github/** named
  - missing promotion_manifest.yaml -> exit 1
  - two promotion_manifest.yaml files -> exit 1
  - out-of-allowlist (but not forbidden) file listed as offender
  - manifest outside MANIFEST_RELDIR rejected (pure check)
  - bad ref -> exit 2 (invocation error)
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "ci" / "check_promo_branch.py"

_MANIFEST = "optionsr_logs/research/promotions/test_key/promotion_manifest.yaml"

#: A clean station-⑤ packet: exactly one manifest + decision documents.
_CLEAN_PACKET: dict[str, str] = {
    _MANIFEST: "schema_version: '1'\nkey: test_key\n",
    "optionsr_logs/research/memos/test_key_quant_memo.md": "# memo\n",
    "optionsr_logs/reports/promotion/test_key.md": "# report\n",
    "optionsr_logs/research/held_promotions/test_key.json": "{}\n",
    "optionsr_logs/research/auto_promo/test_key.md": "# A1\n",
}


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_promo_branch_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "user.name=promo-guard-test",
            *args,
        ],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _commit_files(repo: Path, files: dict[str, str], msg: str) -> None:
    for relpath, text in files.items():
        p = repo / relpath
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def promo_repo(tmp_path: Path) -> Path:
    """Tmp git repo: `main` with a baseline commit, `promo/test_key` checked out."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _commit_files(
        repo,
        {
            "README.md": "# baseline\n",
            "scripts/promote.py": "print('v1')\n",
            "models/registry.yaml": "slots: {}\n",
            ".github/workflows/pytest.yml": "name: pytest\n",
        },
        "baseline",
    )
    _git(repo, "checkout", "-q", "-b", "promo/test_key")
    return repo


def _run_guard(repo: Path) -> subprocess.CompletedProcess[str]:
    """Run the script exactly as CI does (argv = base ref + head ref)."""
    return subprocess.run(
        [sys.executable, str(_SCRIPT), "main", "promo/test_key"],
        cwd=repo,
        capture_output=True,
        text=True,
    )


# ---------------------------------------------------------------------------
# End-to-end (tmp git repo, real diffs)
# ---------------------------------------------------------------------------


def test_clean_packet_passes(promo_repo: Path) -> None:
    _commit_files(promo_repo, _CLEAN_PACKET, "station-5 packet")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 0, proc.stderr
    assert "PASS" in proc.stdout
    assert "exactly one promotion_manifest.yaml" in proc.stdout


def test_smuggled_promote_py_change_fails(promo_repo: Path) -> None:
    smuggle = dict(_CLEAN_PACKET)
    smuggle["scripts/promote.py"] = "print('v2 — backdoored')\n"
    _commit_files(promo_repo, smuggle, "packet + smuggle")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 1
    assert "scripts/promote.py" in proc.stderr
    assert "scripts/**" in proc.stderr  # named forbidden pattern, not a generic miss


def test_smuggled_registry_write_fails_naming_lock_002(promo_repo: Path) -> None:
    smuggle = dict(_CLEAN_PACKET)
    smuggle["models/registry.yaml"] = "slots: {current_paper: hacked}\n"
    _commit_files(promo_repo, smuggle, "packet + registry smuggle")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 1
    assert "models/registry.yaml" in proc.stderr
    assert "LOCK-002" in proc.stderr


def test_smuggled_workflow_edit_fails(promo_repo: Path) -> None:
    smuggle = dict(_CLEAN_PACKET)
    smuggle[".github/workflows/pytest.yml"] = "name: pytest-weakened\n"
    _commit_files(promo_repo, smuggle, "packet + workflow smuggle")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 1
    assert ".github/**" in proc.stderr


def test_missing_manifest_fails(promo_repo: Path) -> None:
    packet = {k: v for k, v in _CLEAN_PACKET.items() if k != _MANIFEST}
    _commit_files(promo_repo, packet, "packet without manifest")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 1
    assert "exactly one promotion_manifest.yaml" in proc.stderr
    assert "found 0" in proc.stderr


def test_two_manifests_fail(promo_repo: Path) -> None:
    packet = dict(_CLEAN_PACKET)
    packet["optionsr_logs/research/promotions/other_key/promotion_manifest.yaml"] = (
        "schema_version: '1'\nkey: other_key\n"
    )
    _commit_files(promo_repo, packet, "two survivors in one PR")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 1
    assert "found 2" in proc.stderr


def test_deleted_file_outside_allowlist_fails(promo_repo: Path) -> None:
    """Deletions count as changes — removing README.md is still a smuggle."""
    _commit_files(promo_repo, _CLEAN_PACKET, "station-5 packet")
    (promo_repo / "README.md").unlink()
    _git(promo_repo, "add", "-A")
    _git(promo_repo, "commit", "-q", "-m", "delete README")
    proc = _run_guard(promo_repo)
    assert proc.returncode == 1
    assert "README.md" in proc.stderr


def test_bad_ref_is_invocation_error(promo_repo: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(_SCRIPT), "origin/does-not-exist", "HEAD"],
        cwd=promo_repo,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "invocation error" in proc.stderr


# ---------------------------------------------------------------------------
# Pure check_files() unit tests (no git)
# ---------------------------------------------------------------------------


def test_check_files_clean_packet_is_empty() -> None:
    mod = _load()
    assert mod.check_files(list(_CLEAN_PACKET)) == []


def test_check_files_lists_every_offender() -> None:
    mod = _load()
    errors = mod.check_files([_MANIFEST, "docs/architecture/foo.md", "notebooks/x.ipynb"])
    joined = "\n".join(errors)
    assert "docs/architecture/foo.md" in joined
    assert "notebooks/x.ipynb" in joined
    assert len([e for e in errors if "OUTSIDE ALLOWLIST" in e]) == 2


def test_check_files_manifest_outside_promotions_dir_rejected() -> None:
    """An allowlisted-but-misplaced manifest violates the MANIFEST_RELDIR contract."""
    mod = _load()
    errors = mod.check_files(["optionsr_logs/research/memos/test_key/promotion_manifest.yaml"])
    assert any("MANIFEST LOCATION" in e for e in errors)


def test_check_files_empty_diff_fails_closed() -> None:
    mod = _load()
    errors = mod.check_files([])
    assert any("found 0" in e for e in errors)


def test_allowlist_constants_pinned() -> None:
    """The allowlist is a LOCK-pinned constant (amendment condition 2) — any
    edit must show up here as a deliberate test change too."""
    mod = _load()
    assert mod.ALLOWLIST_PREFIXES == (
        "optionsr_logs/research/promotions/",
        "optionsr_logs/reports/promotion/",
        "optionsr_logs/research/memos/",
        "optionsr_logs/research/held_promotions/",
        "optionsr_logs/research/auto_promo/",
    )
    assert mod.FORBIDDEN_EXACT == ("models/registry.yaml",)
    assert tuple(label for label, _ in mod.FORBIDDEN_PREFIXES) == (
        "scripts/**",
        "src/**",
        ".github/**",
    )
