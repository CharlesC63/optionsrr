"""LOCK-023 — Strategy Charter drift gate.

Mirrors the LOCK-ORATS-AUDIT universal-drift-gate pattern: any modification
to a charter YAML (or the bucket summary markdown) must be accompanied by
re-pinning the SHA-256 in ``optionsr_logs/decisions/lock_manifest.txt``. CI
fails if a charter file's current hash does not match the manifest, or if a
charter file is added without being pinned.

The manifest stores paths relative to its own directory
(``optionsr_logs/decisions/``); existing entries follow the convention
``../../feature_registry/<...>``. This test resolves manifest paths against
the manifest's parent directory before comparing to the absolute path of
each charter file, so the canonical key is always the resolved absolute
path. See ``optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md``.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_MANIFEST = _REPO_ROOT / "optionsr_logs" / "decisions" / "lock_manifest.txt"
_CHARTER_DIR = _REPO_ROOT / "feature_registry" / "strategy_charter"
# v2 etchings (LOCK-034 D5): same immutability discipline, extended to the
# v2 directory by the first etching PR (PR-SYS-SQUEEZE-043) per the v2 README.
_CHARTER_V2_DIR = _REPO_ROOT / "feature_registry" / "strategy_charter_v2"


def _parse_manifest_abs() -> dict[Path, str]:
    """Parse ``<sha> <path>`` lines into a dict keyed by *resolved* absolute path."""
    entries: dict[Path, str] = {}
    manifest_dir = _MANIFEST.parent
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if not m:
            continue
        sha, path_str = m.group(1), m.group(2)
        resolved = (manifest_dir / path_str).resolve()
        entries[resolved] = sha
    return entries


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


_CHARTER_FILES = (
    sorted(_CHARTER_DIR.glob("strategy_*.yaml"))
    + sorted(_CHARTER_DIR.glob("bucket_*_summary.md"))
    + sorted(_CHARTER_V2_DIR.glob("H*/*.yaml"))
)


@pytest.mark.parametrize("charter_path", _CHARTER_FILES, ids=lambda p: p.name)
def test_charter_file_hash_pinned(charter_path: Path) -> None:
    """Every charter YAML/summary must have a matching SHA in lock_manifest.txt."""
    manifest = _parse_manifest_abs()
    key = charter_path.resolve()
    assert key in manifest, (
        f"{charter_path.relative_to(_REPO_ROOT)} is in the charter directory but "
        f"not pinned in optionsr_logs/decisions/lock_manifest.txt. This means a "
        f"charter file was added without re-pinning the manifest. See LOCK-023 "
        f"amendment procedure (optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md)."
    )
    actual = _sha256(charter_path)
    pinned = manifest[key]
    assert actual == pinned, (
        f"{charter_path.relative_to(_REPO_ROOT)} hash drift detected.\n"
        f"  Pinned:  {pinned}\n"
        f"  Current: {actual}\n"
        f"This means a charter file was modified without re-pinning the manifest. "
        f"See LOCK-023 amendment procedure."
    )


def test_bucket_a_charter_directory_complete() -> None:
    """Bucket A etch (PR-Charter-1) — assert all 4 strategies present."""
    expected = {
        "strategy_001_b3_caprev_4stack.yaml",
        "strategy_002_sm_congress_4stack.yaml",
        "strategy_003_opex_pin_4stack.yaml",
        "strategy_004_disp_shortcorr_4stack.yaml",
    }
    actual = {p.name for p in _CHARTER_DIR.glob("strategy_*.yaml")}
    missing = expected - actual
    assert not missing, f"Bucket A charter missing: {sorted(missing)}"


def test_bucket_a_summary_present() -> None:
    """Bucket A summary doc must accompany the YAMLs."""
    assert (_CHARTER_DIR / "bucket_A_summary.md").exists()
