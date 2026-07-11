"""Typed loader/validator for system ``spec.yaml`` files (PR-SYS-CORE-042).

Every LOCK-034 D2 system declares its campaign contract in a small
``spec.yaml`` next to its score function (``sleeves/H0..H3/<system>/``); the
same document is etched immutably under
``feature_registry/strategy_charter_v2/<book>/`` in the system's own PR
(hash-pinned per LOCK-034 D5). This module is the single schema both copies
must satisfy.

**Threshold policy (amended by PR-GATE-GRID-045).** Each spec pre-registers
EITHER one deck-derived ``trigger_threshold`` OR a ``trigger_threshold_grid``
(non-empty, strictly ascending) — mutually exclusive, both declared before
the campaign runs. The grid form is the BH-FDR-gridded sweep LOCK-034 D2 /
LOCK-030 D3 / operator decision #2 (RESTRUCTURE_PLAN 2026-06-09) chartered:
the campaign runner counts every cell (``n_study = len(grid)``), applies
Benjamini-Hochberg across the family's discovery legs, and selects the
surviving cell with the largest threshold. Do NOT hand-roll a sweep by
re-running campaigns at varied thresholds; that is unaccounted multiplicity —
declare the grid in the spec instead.

**Exit-policy honesty.** ``exit_policy`` is DOCUMENTATION of the deck's exit
rules. The campaign sims execute exits via their own existing semantics
(settlement / stop-fill behavior of the wired structure engines); the decks'
ATR scale-outs, GTC ladders, and credit buybacks are the future trader-agent
layer (LOCK-034 D6) and are NOT simulated by a campaign. A spec's exit_policy
therefore informs the reader and the future trader agent — it does not change
what the backtest prices.
"""

from __future__ import annotations

import itertools
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from optionsr.sleeves.registry import SYSTEM_DATASET_PREFIX

__all__ = [
    "ENGINE_STRUCTURES",
    "UNIVERSE_POLICIES",
    "UNIVERSE_POLICY_LIQUID_CHAIN",
    "SystemSpec",
    "load_system_spec",
    "validate_system_spec",
]

_BOOKS = frozenset({"H0", "H1", "H2", "H3"})

# SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10 — named universe policies a spec may declare instead
# of an explicit ticker list. ``liquid_chain`` = the constitutional research
# universe (LOCK-048 D2 + Charter §6.1): chain-bearing per the strikes
# coverage manifest AND liquid_priced, resolved as-of the campaign's
# discovery-window end (optionsr.data.universe.resolve_liquid_chain_universe;
# the resolution seam lives in the campaign runner — the sleeves layer never
# touches the lake).
UNIVERSE_POLICY_LIQUID_CHAIN = "liquid_chain"
UNIVERSE_POLICIES: frozenset[str] = frozenset({UNIVERSE_POLICY_LIQUID_CHAIN})
_TRIGGER_OPS = frozenset({">", "<", ">=", "<="})
# fullmatch (not $-anchored match): a YAML block scalar can smuggle a trailing
# newline past a $ anchor.
_SYSTEM_ID_RE = re.compile(r"[a-z0-9_]+")
_TICKER_RE = re.compile(r"[A-Z][A-Z0-9.]{0,9}")

# Mirror of campaign_runner._STRUCTURES_WITH_ENGINE. The sleeves layer may not
# import optionsr.agents (three-groups layer chain, pyproject import-linter
# contract 1), so the allowlist is duplicated here and pinned equal to the
# runner's by tests/sleeves/test_spec.py::test_engine_structures_match_runner.
ENGINE_STRUCTURES: frozenset[str] = frozenset(
    {
        "iron_condor",
        "debit_vertical",
        "long_call",
        "long_put",
        "put_debit_vertical",
        "call_credit_vertical",
        "put_credit_vertical",
    }
)


@dataclass(frozen=True, slots=True)
class SystemSpec:
    """One validated system spec (the campaign contract for a deck system).

    ``structures`` is the structure menu, primary first: the primary is what
    campaigns price (it must have a wired engine); the rest document the
    deck's secondary expressions for future engine PRs. Exactly one of
    ``trigger_threshold`` (single pre-registered threshold) /
    ``trigger_threshold_grid`` (pre-registered BH-FDR family,
    PR-GATE-GRID-045) is set — see the module docstring for the sweep policy.
    ``expected_events_per_year`` is the declared (low, high) band the gate's
    sqrt(events/yr) annualization sanity-checks against (LOCK-027 section 3).
    """

    system_id: str
    book: str
    expected_events_per_year: tuple[float, float]
    universe: tuple[str, ...]
    dataset: str
    trigger_column: str
    trigger_op: str
    trigger_threshold: float | None
    structures: tuple[str, ...]
    exit_policy: str
    mechanism_required: bool
    trigger_threshold_grid: tuple[float, ...] | None = None
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: a spec declares EITHER an explicit ticker list
    # (``universe``) OR a named policy (``universe_policy``, resolved to
    # concrete tickers at campaign start). Policy specs carry ``universe=()``
    # until resolution.
    universe_policy: str | None = None

    @property
    def primary_structure(self) -> str:
        return self.structures[0]


def _require(raw: Mapping[str, Any], field: str) -> Any:
    if field not in raw:
        raise ValueError(f"system spec is missing required field {field!r}")
    return raw[field]


def validate_system_spec(raw: Mapping[str, Any]) -> SystemSpec:
    """Validate a parsed spec mapping; raise ``ValueError`` on any violation."""
    if not isinstance(raw, Mapping):
        raise ValueError(f"system spec must be a mapping, got {type(raw).__name__}")

    system_id = _require(raw, "system_id")
    if not isinstance(system_id, str) or not _SYSTEM_ID_RE.fullmatch(system_id):
        raise ValueError(
            f"system_id must be a snake_case identifier ([a-z0-9_]+), got {system_id!r}"
        )

    book = _require(raw, "book")
    if book not in _BOOKS:
        raise ValueError(f"book must be one of {sorted(_BOOKS)}, got {book!r} (LOCK-034 D1)")

    band = _require(raw, "expected_events_per_year")
    if (
        not isinstance(band, list | tuple)
        or len(band) != 2
        or not all(isinstance(b, int | float) and not isinstance(b, bool) for b in band)
    ):
        raise ValueError(f"expected_events_per_year must be a [low, high] band, got {band!r}")
    low, high = float(band[0]), float(band[1])
    if not (0 < low <= high):
        raise ValueError(
            f"expected_events_per_year band must satisfy 0 < low <= high, got [{low}, {high}]"
        )

    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: exactly one of ``universe`` (explicit tickers) /
    # ``universe_policy`` (named predicate, resolved at campaign start).
    universe = raw.get("universe")
    universe_policy = raw.get("universe_policy")
    if (universe is None) == (universe_policy is None):
        raise ValueError(
            "exactly one of universe (explicit ticker list) / universe_policy "
            "(named predicate, SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10) must be declared, got "
            f"universe={universe!r} universe_policy={universe_policy!r}"
        )
    if universe_policy is not None:
        if universe_policy not in UNIVERSE_POLICIES:
            raise ValueError(
                f"unknown universe_policy {universe_policy!r} "
                f"(allowed: {sorted(UNIVERSE_POLICIES)})"
            )
        universe = ()
    else:
        if not isinstance(universe, list | tuple) or not universe:
            raise ValueError(f"universe must be a non-empty list of tickers, got {universe!r}")
        for ticker in universe:
            if not isinstance(ticker, str) or not _TICKER_RE.fullmatch(ticker):
                raise ValueError(f"universe entry {ticker!r} is not an upper-case ticker symbol")

    dataset = _require(raw, "dataset")
    expected_dataset = f"{SYSTEM_DATASET_PREFIX}{system_id}"
    if dataset != expected_dataset:
        raise ValueError(
            f"dataset must be {expected_dataset!r} (the system: convention bound to "
            f"system_id), got {dataset!r}"
        )

    trigger_column = _require(raw, "trigger_column")
    if trigger_column != "system_score":
        raise ValueError(
            f"trigger_column must be 'system_score' (the registry frame contract), "
            f"got {trigger_column!r}"
        )

    trigger_op = _require(raw, "trigger_op")
    if trigger_op not in _TRIGGER_OPS:
        raise ValueError(f"trigger_op must be one of {sorted(_TRIGGER_OPS)}, got {trigger_op!r}")

    threshold = raw.get("trigger_threshold")
    grid = raw.get("trigger_threshold_grid")
    if (threshold is None) == (grid is None):
        raise ValueError(
            "exactly one of trigger_threshold / trigger_threshold_grid must be "
            "declared (pre-registered scalar XOR pre-registered grid; "
            "PR-GATE-GRID-045)"
        )
    if threshold is not None and (
        not isinstance(threshold, int | float)
        or isinstance(threshold, bool)
        or not math.isfinite(threshold)
    ):
        raise ValueError(
            f"trigger_threshold must be a single pre-registered number, got {threshold!r}"
        )
    if grid is not None:
        if not isinstance(grid, list | tuple) or not grid:
            raise ValueError(
                f"trigger_threshold_grid must be a non-empty list of thresholds, got {grid!r}"
            )
        if not all(
            isinstance(t, int | float) and not isinstance(t, bool) and math.isfinite(t)
            for t in grid
        ):
            raise ValueError(f"trigger_threshold_grid entries must be finite numbers, got {grid!r}")
        if any(float(b) <= float(a) for a, b in itertools.pairwise(grid)):
            raise ValueError(
                f"trigger_threshold_grid must be strictly ascending (the pre-declared "
                f"selection rule keeps the largest BH-surviving threshold), got {grid!r}"
            )
        if trigger_op not in (">", ">="):
            raise ValueError(
                f"trigger_threshold_grid requires trigger_op '>' or '>=' (the "
                f"pre-declared largest-survivor rule is conservative only for "
                f"greater-than triggers; a descending-direction grid needs its own "
                f"pre-declared rule via amendment), got {trigger_op!r}"
            )

    structures = _require(raw, "structures")
    if not isinstance(structures, list | tuple) or not structures:
        raise ValueError(f"structures must be a non-empty menu (primary first), got {structures!r}")
    if not all(isinstance(s, str) and s for s in structures):
        raise ValueError(f"structures entries must be non-empty strings, got {structures!r}")
    primary = structures[0]
    if primary not in ENGINE_STRUCTURES:
        raise ValueError(
            f"primary structure {primary!r} has no wired campaign engine "
            f"(allowed: {sorted(ENGINE_STRUCTURES)}); secondary menu entries may "
            "name future engines, the primary may not"
        )

    exit_policy = _require(raw, "exit_policy")
    if not isinstance(exit_policy, str) or not exit_policy.strip():
        raise ValueError(
            "exit_policy must be a non-empty description (documented, not simulated "
            "- see the module docstring)"
        )

    mechanism_required = _require(raw, "mechanism_required")
    if mechanism_required is not True:
        raise ValueError(
            "mechanism_required must be literally true: every system campaign "
            "states a falsifiable mechanism at prereg time (shared edge charter)"
        )

    return SystemSpec(
        system_id=system_id,
        book=book,
        expected_events_per_year=(low, high),
        universe=tuple(str(t) for t in universe),
        universe_policy=universe_policy,
        dataset=dataset,
        trigger_column=trigger_column,
        trigger_op=trigger_op,
        trigger_threshold=(None if threshold is None else float(threshold)),
        structures=tuple(structures),
        exit_policy=exit_policy.strip(),
        mechanism_required=True,
        trigger_threshold_grid=(None if grid is None else tuple(float(t) for t in grid)),
    )


def load_system_spec(path: Path | str) -> SystemSpec:
    """Load + validate one system ``spec.yaml``; raise ``ValueError`` on violation."""
    spec_path = Path(path)
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    if raw is None:
        raise ValueError(f"system spec {spec_path} is empty")
    try:
        return validate_system_spec(raw)
    except ValueError as exc:
        raise ValueError(f"{spec_path}: {exc}") from exc
