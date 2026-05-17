"""Validate every YAML card under ``feature_registry/cards/`` against the
§10 Phase 5 schema of ``OptionsRR_CLAUDE_MANUAL.md``.

Usage::

    uv run python scripts/feature_card_lint.py

Exit codes:
    0 — every card validates AND business rules pass
    1 — at least one card failed validation
    2 — directory or files missing

The linter is intentionally strict (``extra="forbid"``) so typos in field
names are caught early. Business rules enforced *on top of* the schema:

* ``trial_count`` must be ``>= 0``
* ``production_strategies`` must be a list of strings (LOCK-005: a sub-part
  becomes production for a sleeve only after that sleeve's PR ships under
  the four-metric rule; seeding therefore demands an empty list)
* No card may carry a non-empty ``production_strategies`` when ``trial_count``
  is 0 (paranoia check — guards against accidental promotion at seed time)
* ``feature_id`` must equal the filename stem
* ``stationarity`` must be one of the documented values
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
CARDS_DIR = REPO_ROOT / "feature_registry" / "cards"


# ---------------------------------------------------------------------------
# Schema (§10 Phase 5)
# ---------------------------------------------------------------------------

Stationarity = Literal[
    "stationary",
    "non_stationary",
    "frac_diff_required",
    "categorical",
    "bounded",
]


class Performance(BaseModel):
    """Performance metrics block. Empty at seed time; populated post-trial."""

    model_config = ConfigDict(extra="forbid")

    auc: float | None = None
    path_ic: float | None = None
    dsr: float | None = None
    post_cost_sharpe: float | None = None
    notes: str | None = None


class FeatureCard(BaseModel):
    """Schema for ``feature_registry/cards/<feature_id>.yaml``.

    Fields are the exact list mandated by §10 Phase 5 of the manual.
    """

    model_config = ConfigDict(extra="forbid")

    feature_id: str = Field(..., min_length=1)
    indicator: str = Field(..., min_length=1)
    sub_part: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    lineage: str = Field(..., min_length=1)
    implementation_uri: str = Field(..., min_length=1)
    ticker_scope: list[str] = Field(..., min_length=1)
    timeframe: str = Field(..., min_length=1)
    stationarity: Stationarity
    trial_count: int = Field(..., ge=0)
    production_strategies: list[str] = Field(default_factory=list)
    importance: dict[str, Any] = Field(default_factory=dict)
    performance: Performance = Field(default_factory=Performance)
    notes: str | None = None

    @field_validator("feature_id")
    @classmethod
    def _no_whitespace(cls, v: str) -> str:
        if v != v.strip() or " " in v:
            raise ValueError("feature_id must not contain whitespace")
        return v

    @field_validator("production_strategies")
    @classmethod
    def _strategies_are_strings(cls, v: list[str]) -> list[str]:
        if not all(isinstance(s, str) and s for s in v):
            raise ValueError("production_strategies must be non-empty strings")
        return v


# ---------------------------------------------------------------------------
# Linter
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(
            f"{path.name}: top-level YAML must be a mapping (got {type(data).__name__})"
        )
    return data


def lint_card(path: Path) -> list[str]:
    """Return a list of human-readable errors for one card. Empty = clean."""
    errors: list[str] = []
    try:
        raw = _load_yaml(path)
    except (yaml.YAMLError, ValueError) as exc:
        return [f"{path.name}: YAML parse error: {exc}"]

    try:
        card = FeatureCard.model_validate(raw)
    except ValidationError as exc:
        for err in exc.errors():
            loc = ".".join(str(p) for p in err["loc"])
            errors.append(f"{path.name}: {loc}: {err['msg']}")
        return errors

    # --- Business rules on top of the schema --------------------------------
    expected_id = path.stem
    if card.feature_id != expected_id:
        errors.append(
            f"{path.name}: feature_id ({card.feature_id!r}) "
            f"must match filename stem ({expected_id!r})"
        )

    if card.trial_count == 0 and card.production_strategies:
        errors.append(
            f"{path.name}: production_strategies must be empty when trial_count == 0 "
            f"(seed cards have not earned promotion yet)"
        )

    return errors


def main() -> int:
    if not CARDS_DIR.exists():
        print(f"ERROR: cards directory not found: {CARDS_DIR}", file=sys.stderr)
        return 2

    paths = sorted(CARDS_DIR.glob("*.yaml"))
    if not paths:
        print(f"ERROR: no YAML cards under {CARDS_DIR}", file=sys.stderr)
        return 2

    total = len(paths)
    failed = 0
    all_errors: list[str] = []

    for path in paths:
        errs = lint_card(path)
        if errs:
            failed += 1
            all_errors.extend(errs)

    if all_errors:
        for line in all_errors:
            print(line, file=sys.stderr)
        print(
            f"\n{failed}/{total} cards failed validation.",
            file=sys.stderr,
        )
        return 1

    print(f"OK — {total} feature cards validated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
