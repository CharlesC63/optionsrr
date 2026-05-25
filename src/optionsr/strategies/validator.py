"""Strategy-spec validator with LOCK-017 + LOCK-023 enforcement.

LOCK-017 (≤5-feature primary-model cap; memo §LOCK-014) enforces hard
constraints on ``config/feature_slots.yml`` at strategy ratification time.

LOCK-023 (Strategy Charter immutability) enforces that any YAML loaded from
``feature_registry/strategy_charter/`` matches the SHA-256 pinned in
``optionsr_logs/decisions/lock_manifest.txt``. See
``optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md``.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[3]
_FEATURE_SLOTS_PATH = _REPO_ROOT / "config" / "feature_slots.yml"
_MANIFEST = _REPO_ROOT / "optionsr_logs" / "decisions" / "lock_manifest.txt"
_CHARTER_DIR = _REPO_ROOT / "feature_registry" / "strategy_charter"

_MAX_PRIMARY_FEATURES = 5

_FORBIDDEN_PRIMARY: frozenset[str] = frozenset(
    {
        "stack_count",
        "confluence_score",
        "c_t",
        "l1_score",
        "l2_score",
        "l3_score",
        "l4_score",
    }
)

_LOCK_DOC = "optionsr_logs/decisions/LOCK-017.md"


def validate_strategy_spec(spec_path: Path | None = None) -> None:
    """LOCK-017 enforcement. Raises ValueError on first violation."""
    path = spec_path if spec_path is not None else _FEATURE_SLOTS_PATH
    with Path(path).open() as f:
        spec = yaml.safe_load(f)

    if not isinstance(spec, dict) or spec.get("governance") != "LOCK-017":
        raise ValueError(f"{path}: governance header must be 'LOCK-017'. See {_LOCK_DOC}")

    strategies = spec.get("strategies") or {}
    for sid, sdata in strategies.items():
        features = sdata.get("primary_features") or []
        slot_count = sdata.get("slot_count")
        at_cap = sdata.get("at_cap", False)

        if len(features) > _MAX_PRIMARY_FEATURES:
            raise ValueError(
                f"LOCK-017 violation in {sid}: "
                f"{len(features)} primary features (max {_MAX_PRIMARY_FEATURES}). "
                f"See {_LOCK_DOC}"
            )

        if slot_count != len(features):
            raise ValueError(
                f"LOCK-017 violation in {sid}: "
                f"slot_count={slot_count} does not match "
                f"len(primary_features)={len(features)}. See {_LOCK_DOC}"
            )

        for feat in features:
            if str(feat).lower() in _FORBIDDEN_PRIMARY:
                raise ValueError(
                    f"LOCK-017 violation in {sid}: "
                    f"'{feat}' is meta-labeler input only, never primary. "
                    f"See {_LOCK_DOC}"
                )

        is_at_cap = len(features) == _MAX_PRIMARY_FEATURES
        if is_at_cap and not at_cap:
            raise ValueError(
                f"LOCK-017 violation in {sid}: "
                f"primary_features at cap (5) but at_cap flag is false. "
                f"See {_LOCK_DOC}"
            )
        if at_cap and not is_at_cap:
            raise ValueError(
                f"LOCK-017 violation in {sid}: "
                f"at_cap flag is true but primary_features count is "
                f"{len(features)} (must be 5). See {_LOCK_DOC}"
            )


# ---------------------------------------------------------------------------
# LOCK-023 — Strategy Charter immutability (runtime enforcement).
# ---------------------------------------------------------------------------

_CHARTER_LOCK_DOC = "optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md"


class CharterDriftError(RuntimeError):
    """Raised when a loaded charter YAML hash does not match lock_manifest.txt."""


def _parse_manifest_abs() -> dict[Path, str]:
    """Parse ``<sha>  <path>`` lines from the manifest, keyed by resolved abs path.

    Manifest paths are stored relative to the manifest's own directory
    (``optionsr_logs/decisions/``); resolution against that directory gives a
    canonical absolute Path comparable to ``yaml_path.resolve()``.
    """
    entries: dict[Path, str] = {}
    if not _MANIFEST.exists():
        return entries
    manifest_dir = _MANIFEST.parent
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if not m:
            continue
        sha, path_str = m.group(1), m.group(2)
        entries[(manifest_dir / path_str).resolve()] = sha
    return entries


def verify_charter_hash(yaml_path: Path) -> None:
    """Verify a strategy charter file matches its pinned SHA-256.

    Only files under ``feature_registry/strategy_charter/`` are enforced —
    other paths return silently so callers can pass any spec path without
    branching. Raises :class:`CharterDriftError` if the file is not pinned
    in the manifest or if its current hash does not match the pin.
    """
    path = Path(yaml_path).resolve()
    try:
        path.relative_to(_CHARTER_DIR.resolve())
    except ValueError:
        return  # not a charter file → not in scope
    rel_for_msg = path.relative_to(_REPO_ROOT.resolve())
    manifest = _parse_manifest_abs()
    if path not in manifest:
        raise CharterDriftError(
            f"{rel_for_msg} is not pinned in lock_manifest.txt — "
            f"LOCK-023 violation. See {_CHARTER_LOCK_DOC}."
        )
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    pinned = manifest[path]
    if actual != pinned:
        raise CharterDriftError(
            f"{rel_for_msg} hash mismatch:\n"
            f"  pinned: {pinned}\n  actual: {actual}\n"
            f"LOCK-023 violation — charter has drifted without amendment. "
            f"See {_CHARTER_LOCK_DOC}."
        )
