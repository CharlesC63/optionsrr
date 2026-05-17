"""Validate every YAML under ``feature_registry/per_ticker/`` against the
Phase 7 schema (resolves Phase 6 deviation (i)).

Usage::

    uv run python scripts/per_ticker_lint.py

Exit codes:
    0 — every per-ticker file validates AND all cross-checks pass
    1 — at least one file failed validation
    2 — directory or required files missing (universe, cards)

The linter is intentionally strict (``extra="forbid"``) so typos in field
names are caught early. Eight invariants enforced on top of the schema:

  1. Filename match.   ``<ticker>.yaml``'s ``ticker`` field equals the stem.
  2. Universe member.  ``ticker`` is present in ``config/universe.yaml::tickers``.
  3. Feature exists.   Every key in ``frac_diff`` corresponds to a real card
                       in ``feature_registry/cards/``.
  4. Stationarity.     The referenced card's ``stationarity`` field is
                       ``frac_diff_required`` or ``non_stationary``.
  5. ADF passes.       ``adf_pvalue <= adf_threshold``.
  6. d bounds.         ``0.0 <= d <= 1.0`` (matches ``find_min_d`` grid).
  7. extra='forbid'.   Any unknown key fails CI.
  8. Empty-at-seed.    Files with ``frac_diff: {}`` are valid.

This linter is the Phase 7 sister of ``scripts/feature_card_lint.py``.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
PER_TICKER_DIR = REPO_ROOT / "feature_registry" / "per_ticker"
CARDS_DIR = REPO_ROOT / "feature_registry" / "cards"
UNIVERSE_PATH = REPO_ROOT / "config" / "universe.yaml"

# Stationarities that legally require a frac_diff entry.
FRAC_DIFF_ELIGIBLE_STATIONARITIES = {"frac_diff_required", "non_stationary"}


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


class FitWindow(BaseModel):
    """The data window that fit produced ``d``."""

    model_config = ConfigDict(extra="forbid")

    start: str = Field(..., min_length=1)   # ISO-8601 date or datetime
    end: str = Field(..., min_length=1)
    n_obs: int = Field(..., ge=20)          # find_min_d's floor

    @field_validator("start", "end")
    @classmethod
    def _iso_parsable(cls, v: str) -> str:
        # Accept both YYYY-MM-DD and full ISO-8601 with Z or offset.
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"not an ISO-8601 date/datetime: {v!r}") from exc
        return v


class FracDiffEntry(BaseModel):
    """One frac-diff calibration result per (ticker, feature_id)."""

    model_config = ConfigDict(extra="forbid")

    d: float = Field(..., ge=0.0, le=1.0)
    adf_threshold: float = Field(..., gt=0.0, lt=1.0)
    adf_pvalue: float = Field(..., ge=0.0, le=1.0)
    series_label: str = Field(..., min_length=1)
    fit_window: FitWindow
    fit_timestamp: str = Field(..., min_length=1)
    mlfinpy_thresh: float = Field(..., gt=0.0, le=1.0)
    notes: str | None = None

    @field_validator("fit_timestamp")
    @classmethod
    def _iso_parsable(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"fit_timestamp not ISO-8601: {v!r}") from exc
        return v

    @model_validator(mode="after")
    def _adf_passes(self) -> "FracDiffEntry":
        if self.adf_pvalue > self.adf_threshold:
            raise ValueError(
                f"adf_pvalue ({self.adf_pvalue}) must be <= "
                f"adf_threshold ({self.adf_threshold})"
            )
        return self


class PerTickerCard(BaseModel):
    """Schema for ``feature_registry/per_ticker/<ticker>.yaml``."""

    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(..., min_length=1)
    universe_version: str = Field(..., min_length=1)
    last_updated: str = Field(..., min_length=1)
    frac_diff: dict[str, FracDiffEntry] = Field(default_factory=dict)
    calibration: dict[str, Any] = Field(default_factory=dict)
    regime_tags: dict[str, Any] = Field(default_factory=dict)

    @field_validator("ticker")
    @classmethod
    def _no_whitespace(cls, v: str) -> str:
        if v != v.strip() or " " in v:
            raise ValueError("ticker must not contain whitespace")
        return v

    @field_validator("last_updated")
    @classmethod
    def _iso_parsable(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"last_updated not ISO-8601: {v!r}") from exc
        return v


# ---------------------------------------------------------------------------
# Cross-checks (universe, cards)
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(
            f"{path.name}: top-level YAML must be a mapping (got {type(data).__name__})"
        )
    return data


def _load_universe() -> tuple[set[str], str]:
    """Returns (ticker_set, universe_version). Raises if file missing."""
    if not UNIVERSE_PATH.exists():
        raise FileNotFoundError(f"missing {UNIVERSE_PATH}")
    raw = _load_yaml(UNIVERSE_PATH)
    return set(raw["tickers"]), str(raw["version"])


def _load_card_stationarity() -> dict[str, str]:
    """Returns {feature_id: stationarity} for every card in cards/."""
    out: dict[str, str] = {}
    for card_path in sorted(CARDS_DIR.glob("*.yaml")):
        raw = _load_yaml(card_path)
        out[card_path.stem] = str(raw["stationarity"])
    return out


# ---------------------------------------------------------------------------
# Linter
# ---------------------------------------------------------------------------


def lint_file(
    path: Path,
    universe: set[str],
    universe_version: str,
    card_stationarity: dict[str, str],
) -> list[str]:
    """Return a list of human-readable errors for one file. Empty = clean."""
    errors: list[str] = []
    try:
        raw = _load_yaml(path)
    except (yaml.YAMLError, ValueError) as exc:
        return [f"{path.name}: YAML parse error: {exc}"]

    try:
        card = PerTickerCard.model_validate(raw)
    except ValidationError as exc:
        for err in exc.errors():
            loc = ".".join(str(p) for p in err["loc"])
            errors.append(f"{path.name}: {loc}: {err['msg']}")
        return errors

    # Invariant 1: filename match
    expected = path.stem
    if card.ticker != expected:
        errors.append(
            f"{path.name}: ticker ({card.ticker!r}) must match filename stem "
            f"({expected!r})"
        )

    # Invariant 2: universe membership
    if card.ticker not in universe:
        errors.append(
            f"{path.name}: ticker {card.ticker!r} is not in "
            f"config/universe.yaml::tickers (universe v={universe_version})"
        )

    # Soft-check: universe_version drift
    if card.universe_version != universe_version:
        errors.append(
            f"{path.name}: universe_version {card.universe_version!r} does not "
            f"match config/universe.yaml::version {universe_version!r}"
        )

    # Invariants 3 + 4 + (5 covered by FracDiffEntry validator)
    for feature_id, _entry in card.frac_diff.items():
        if feature_id not in card_stationarity:
            errors.append(
                f"{path.name}: frac_diff[{feature_id!r}] does not match any "
                f"card in feature_registry/cards/"
            )
            continue
        stationarity = card_stationarity[feature_id]
        if stationarity not in FRAC_DIFF_ELIGIBLE_STATIONARITIES:
            errors.append(
                f"{path.name}: frac_diff[{feature_id!r}] is ineligible — "
                f"card stationarity is {stationarity!r}, must be one of "
                f"{sorted(FRAC_DIFF_ELIGIBLE_STATIONARITIES)}"
            )

    return errors


def main() -> int:
    if not PER_TICKER_DIR.exists():
        print(f"FAIL: missing directory {PER_TICKER_DIR}", file=sys.stderr)
        return 2
    if not CARDS_DIR.exists():
        print(f"FAIL: missing directory {CARDS_DIR}", file=sys.stderr)
        return 2
    if not UNIVERSE_PATH.exists():
        print(f"FAIL: missing {UNIVERSE_PATH}", file=sys.stderr)
        return 2

    try:
        universe, universe_version = _load_universe()
        card_stationarity = _load_card_stationarity()
    except Exception as exc:
        print(f"FAIL: cross-check setup error: {exc}", file=sys.stderr)
        return 2

    files = sorted(PER_TICKER_DIR.glob("*.yaml"))
    if not files:
        print(f"FAIL: no .yaml files in {PER_TICKER_DIR}", file=sys.stderr)
        return 2

    all_errors: list[str] = []
    for path in files:
        all_errors.extend(
            lint_file(path, universe, universe_version, card_stationarity)
        )

    if all_errors:
        print(f"FAIL: {len(all_errors)} error(s) across {len(files)} file(s)")
        for err in all_errors:
            print(f"  {err}")
        return 1

    # Universe-coverage soft-check (warn if a universe ticker has no per_ticker file)
    seen = {p.stem for p in files}
    missing = sorted(universe - seen)
    if missing:
        print(
            f"WARN: {len(missing)} universe tickers have no per_ticker file: "
            f"{missing[:10]}{' …' if len(missing) > 10 else ''}"
        )

    print(f"OK — {len(files)} per_ticker files validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
