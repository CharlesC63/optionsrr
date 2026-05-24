"""Strategy-spec validator with LOCK-017 enforcement.

LOCK-017 (≤5-feature primary-model cap; memo §LOCK-014) enforces hard
constraints on `config/feature_slots.yml` at strategy ratification time.

See `optionsr_logs/decisions/LOCK-017.md` for the full rule.
"""

from __future__ import annotations

from pathlib import Path

import yaml

_REPO_ROOT = Path(__file__).resolve().parents[3]
_FEATURE_SLOTS_PATH = _REPO_ROOT / "config" / "feature_slots.yml"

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
