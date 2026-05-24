"""Feature-store registry with LOCK-016 enforcement.

LOCK-016 (visual-only demotion list) bans HiLoElite, SamCloud, SwingLevels and
any future indicator failing the §4 parity test from entering the feature
store. The linter fires at the moment of `register_feature()` so contamination
cannot reach downstream training pipelines.
"""

from __future__ import annotations

from dataclasses import dataclass

_BANNED_TOOLS: frozenset[str] = frozenset(
    {
        # LOCK-016 founding members (case-insensitive substring match)
        "hiloelite",
        "hilo_elite",
        "hiloelitepro",
        "samcloud",
        "sam_cloud",
        "swinglevels",
        "swing_levels",
    }
)

_BANNED_PREFIXES: tuple[str, ...] = ("visual_",)

_LOCK_DOC = "optionsr_logs/decisions/LOCK-016.md"


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    sleeve: str
    dtype: str
    source: str
    description: str


FEATURE_REGISTRY: dict[str, FeatureSpec] = {}


def _lock_016_lint(feature_name: str) -> None:
    """LOCK-016 enforcement.

    Raises ValueError if `feature_name` matches a banned tool (case-insensitive
    substring) or a banned prefix (case-sensitive, snake_case convention).
    """
    name_lower = feature_name.lower()

    for banned in _BANNED_TOOLS:
        if banned in name_lower:
            raise ValueError(
                f"LOCK-016 violation: feature name '{feature_name}' "
                f"references banned tool '{banned}'. "
                f"See {_LOCK_DOC}"
            )

    for prefix in _BANNED_PREFIXES:
        if feature_name.startswith(prefix):
            raise ValueError(
                f"LOCK-016 violation: feature name '{feature_name}' "
                f"begins with reserved prefix '{prefix}'. "
                f"See {_LOCK_DOC}"
            )


def register_feature(
    name: str,
    sleeve: str,
    dtype: str,
    source: str,
    description: str,
) -> FeatureSpec:
    """Register a feature in the feature store after LOCK-016 lint."""
    _lock_016_lint(name)

    if name in FEATURE_REGISTRY:
        raise ValueError(f"feature '{name}' already registered")

    spec = FeatureSpec(
        name=name,
        sleeve=sleeve,
        dtype=dtype,
        source=source,
        description=description,
    )
    FEATURE_REGISTRY[name] = spec
    return spec
