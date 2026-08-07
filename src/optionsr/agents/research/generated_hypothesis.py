"""Generative hypothesis mode — the fund proposes its own edges (PR-HYP-GEN-049).

Today ``ClaudeHypothesisAgent.propose`` only DRAWS from the curated
``EDGE_BACKLOG`` and sharpens its mechanism. Generative mode lets the brain
ORIGINATE a novel, mechanism-first edge spec — the discovery arm — when the
curated backlog yields no runnable candidate (or on a periodic cadence), inside
every existing safety boundary.

This module is the **deterministic core** (no LLM): the structured proposal
schema, a strict JSON parser, the runnable dataset/column inventory + the
``column_stats`` reachability sidecar, and ``validate_generated_proposal`` — the
admission gate. The model call + the single (syntactic-only) repair pass live on
the agent (``hypothesis.py``); everything here is pure/data so the admission gate
is exercised hermetically.

Zero trading authority is unchanged (Invariant 3 / LOCK-004): the model returns a
STRUCTURED SPEC that is parsed and validated, never code and never executed text.
The generated text reaches only ``json.loads`` (parsing), dataclass fields
(data), markdown ``write_text`` (the audit trail), and the next prompt — never an
``eval``/``exec``/``os.system`` sink or a shell-meaningful ``subprocess`` argv
element (the FABLE5_FULL_AUDIT §7.5 / S7-V5 no-execution invariant, asserted by
``tests/agents/research/test_generated_hypothesis.py``). The ``GEN-`` id is
regex-pinned so even the one model-authored value that DOES reach a list-form
``subprocess`` argv (``log_generated_trial.py --edge-id``) cannot carry a
metacharacter.

The deterministic gate stays binding and is untouched. Generative mode changes
WHAT gets proposed; the only judging change is the stricter effective ``n_study``
the generated-family multiplicity already applies (LOCK-035/036) — activated here
by ``EdgeSpec.generated=True`` flowing through ``hypothesis.params`` to the
campaign runner and the loop. ``lib/afml/gates.py`` is not touched.
"""

from __future__ import annotations

import itertools
import json
import logging
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from optionsr.agents.research.column_aliases import canonical_dataset_column
from optionsr.agents.research.column_roles import standalone_alpha_rejection, trigger_eligible
from optionsr.agents.research.data_coverage import (
    _gap_applies,
    load_known_gaps,
    windows_fully_covered,
)
from optionsr.agents.research.edge_backlog import (
    CONFLUENCE,
    DEALER_FLOW,
    RUNNABLE,
    SYSTEM_PRIMARY,
    VOL_PRICING,
    EdgeSpec,
    spec_for,
)

logger = logging.getLogger("optionsr.agents.research.generated_hypothesis")

__all__ = [
    "GEN_ID_RE",
    "ColumnStats",
    "GeneratedEdgeProposal",
    "GeneratedHypothesisConfig",
    "GeneratedProposalError",
    "GeneratedRegistryCollisionError",
    "Inventory",
    "InventoryColumn",
    "Rejection",
    "ValidationOutcome",
    "append_edge_backlog",
    "append_generated_registry",
    "append_rejected_proposal",
    "build_generation_prompt",
    "build_runnable_inventory",
    "canonical_column_key",
    "canonicalize_trigger_column",
    "citation_rejection",
    "occupied_column_keys",
    "open_trigger_cells",
    "parse_generated_proposal",
    "proposal_to_edge_spec",
    "read_generated_registry",
    "recent_admission_count",
    "validate_generated_proposal",
]

# A generated edge id is namespaced GEN- and STRICTLY constrained: the only
# model-authored string that reaches a list-form subprocess argv
# (log_generated_trial.py --edge-id) and a git commit message. The strict
# alphabet means it can never carry a shell metacharacter even though the
# subprocess is already shell-free (list-form argv) — defense in depth for the
# S7-V5 no-execution invariant.
GEN_ID_RE = re.compile(r"^GEN-[a-z0-9][a-z0-9-]{2,63}$")

# The families an EdgeSpec may declare (mirrors edge_backlog's family constants).
_FAMILIES: frozenset[str] = frozenset({VOL_PRICING, DEALER_FLOW, CONFLUENCE, SYSTEM_PRIMARY})

# Generated grids are greater-than only (EdgeSpec.__post_init__ already enforces
# this for any grid; the reachability oracle below is written for that direction).
_GRID_OPS: frozenset[str] = frozenset({">", ">="})

# Placeholder/echo markers that disqualify a "mechanism" as un-vouched filler.
# Kept narrow so a real mechanism ("IV < forecast", "the four legs") is never a
# false positive: only prompt-instruction echoes and explicit placeholders.
_ECHO_MARKERS: tuple[str, ...] = (
    "no mechanism",
    "todo",
    "tbd",
    "placeholder",
    "mechanism statement",
    "the four-part charter",
    "lorem ipsum",
    "insert mechanism",
    "your mechanism here",
)
# An unfilled angle-bracket template token, e.g. "<who is on the losing side>".
_ECHO_TEMPLATE_RE = re.compile(r"<[a-zA-Z][^>]*>")
# The mechanism floor (un-vouched edges have no human author): a real four-part
# statement does not fit in a sentence fragment.
_MECHANISM_MIN_CHARS = 120


class GeneratedProposalError(ValueError):
    """A SYNTACTIC failure parsing the model's JSON into a proposal.

    Raised by :func:`parse_generated_proposal` for malformed JSON, a missing or
    wrong-typed field, or a structurally invalid value. Syntactic errors are the
    ONLY class the single repair pass may feed back (handoff: schema / JSON /
    column-existence). Substantive rejections never reach the model again.
    """


@dataclass(frozen=True)
class ColumnStats:
    """Discovery-window distribution summary for a thresholdable lake column.

    Materialised from the lake at inventory-build time (never the disjoint OOS
    leg — the runner keeps OOS out of selection, and so does this generation-time
    pre-check). Drives the reachability oracle: a grid every cell of which is
    beyond ``max`` can never fire (the EDGE-01 1.30-vs-1.230 lesson); a grid
    whose most-selective cell sits at/below ``p5`` fires on ~every bar
    (over-firing / saturated).
    """

    min: float
    p5: float
    p50: float
    p95: float
    max: float
    n: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "min": self.min,
            "p5": self.p5,
            "p50": self.p50,
            "p95": self.p95,
            "max": self.max,
            "n": self.n,
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> ColumnStats:
        return cls(
            min=float(d["min"]),
            p5=float(d["p5"]),
            p50=float(d["p50"]),
            p95=float(d["p95"]),
            max=float(d["max"]),
            n=int(d["n"]),
        )


@dataclass(frozen=True)
class InventoryColumn:
    """One runnable (dataset, column) the generator may target.

    ``open_gap`` is a PROMPT HINT (an OPEN ``data_coverage.yaml`` gap overlaps a
    representative universe over the candidate windows); admission re-checks
    coverage authoritatively over the proposal's actual universe. ``stats`` is the
    reachability sidecar (None for a column whose distribution could not be
    materialised — e.g. a system score before any bars are cached).
    """

    dataset: str
    column: str
    stats: ColumnStats | None = None
    open_gap: bool = False


@dataclass(frozen=True)
class Inventory:
    """The runnable dataset/column universe handed to the generator + validator."""

    columns: tuple[InventoryColumn, ...]
    chain_universe: tuple[str, ...]

    def get(self, dataset: str, column: str) -> InventoryColumn | None:
        for c in self.columns:
            if c.dataset == dataset and c.column == column:
                return c
        return None

    def has(self, dataset: str, column: str) -> bool:
        return self.get(dataset, column) is not None

    def as_dict(self) -> dict[str, Any]:
        return {
            "chain_universe": list(self.chain_universe),
            "columns": [
                {
                    "dataset": c.dataset,
                    "column": c.column,
                    "open_gap": c.open_gap,
                    "stats": (c.stats.as_dict() if c.stats is not None else None),
                }
                for c in self.columns
            ],
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> Inventory:
        cols = tuple(
            InventoryColumn(
                dataset=str(c["dataset"]),
                column=str(c["column"]),
                stats=(ColumnStats.from_dict(c["stats"]) if c.get("stats") else None),
                open_gap=bool(c.get("open_gap", False)),
            )
            for c in d.get("columns", [])
        )
        return cls(columns=cols, chain_universe=tuple(str(t) for t in d.get("chain_universe", ())))


@dataclass(frozen=True)
class GeneratedEdgeProposal:
    """The strict structured spec the model returns (parsed, never executed)."""

    edge_id: str
    title: str
    family: str
    mechanism: str
    dataset: str
    trigger_column: str
    trigger_op: str
    trigger_threshold_grid: tuple[float, ...]
    structure: str
    universe: tuple[str, ...]
    sample_target: int
    expected_events_per_year: tuple[float, float]
    confirmation: str = ""
    stops: str = ""
    long_delta: float | None = None
    short_delta: float | None = None
    target_dte: int | None = None
    target_dte_low: int | None = None
    target_dte_high: int | None = None
    # R4: optional pre-2007 mechanism citation. Absent ("") -> byte-identical to
    # a pre-R4 proposal in every downstream path (parse round-trip, asdict audit,
    # spec build, params). Only requested by the prompt when the FinCAD contract
    # is active, and only rejection-binding when require_pre2007_citation is on.
    mechanism_citation: str = ""


@dataclass(frozen=True)
class Rejection:
    """One admission failure, classified for the repair-pass policy.

    ``kind == "syntactic"`` failures (schema / JSON / column-existence / banned
    structure / grid shape / id format) MAY be fed back to the model once.
    ``kind == "substantive"`` failures (moratorium / coverage / reachability /
    over-firing / mechanism echo / id collision) are TERMINAL for the cycle —
    feeding them back teaches evasion.
    """

    kind: str  # "syntactic" | "substantive"
    code: str
    message: str


@dataclass(frozen=True)
class ValidationOutcome:
    """Result of :func:`validate_generated_proposal`."""

    ok: bool
    edge_spec: EdgeSpec | None
    rejections: tuple[Rejection, ...]

    @property
    def repairable(self) -> bool:
        """True iff there is at least one failure and EVERY failure is syntactic.

        A single substantive rejection makes the whole proposal terminal: a
        repair pass that fixed only the syntactic parts would still be rejected,
        and feeding the substantive reasons back is exactly the evasion the
        handoff forbids.
        """
        return bool(self.rejections) and all(r.kind == "syntactic" for r in self.rejections)


@dataclass(frozen=True)
class GeneratedHypothesisConfig:
    """Operator-tunable generation policy (config DATA, not code literals).

    Loaded from ``config/generated_hypothesis.yaml``; a missing/partial file
    falls back to these conservative defaults (mirrors the other research
    fail-safe config loaders). None of these are gate constants (LOCK-027 §7
    governs the four-metric thresholds, which live ONLY in ``lib/afml/gates.py``
    and are untouched).
    """

    generate_every: int = 5
    max_admits_per_cycle: int = 1
    max_admits_per_rolling_7d: int = 3
    rolling_window_days: int = 7
    # Reachability: reject a grid whose MOST-SELECTIVE cell still fires on more
    # than this fraction of bars (estimated from the percentile sidecar). The
    # FIRST firing-rate convention in the repo (no prior X to copy); anchored to
    # the p5/p50/p95 sidecar and stated as such in the decision record.
    over_firing_max_fraction: float = 0.90
    # R4: when True, a missing/post-2007 mechanism_citation is a SUBSTANTIVE
    # rejection; default False keeps admission byte-identical (the citation is
    # then only flagged, never rejected). The value is resolved by the agent
    # from config/generator_diversification.yaml + the R4_REQUIRE_PRE2007_CITATION
    # env override and injected here, so this loader defaults it False and the
    # generated_hypothesis.yaml file need not carry the key.
    require_pre2007_citation: bool = False

    @classmethod
    def from_yaml(cls, path: Path | None) -> GeneratedHypothesisConfig:
        if path is None or not Path(path).is_file():
            return cls()
        import yaml

        try:
            raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            return cls()
        if not isinstance(raw, dict):
            return cls()
        d = cls()
        return cls(
            generate_every=int(raw.get("generate_every", d.generate_every)),
            max_admits_per_cycle=int(raw.get("max_admits_per_cycle", d.max_admits_per_cycle)),
            max_admits_per_rolling_7d=int(
                raw.get("max_admits_per_rolling_7d", d.max_admits_per_rolling_7d)
            ),
            rolling_window_days=int(raw.get("rolling_window_days", d.rolling_window_days)),
            over_firing_max_fraction=float(
                raw.get("over_firing_max_fraction", d.over_firing_max_fraction)
            ),
            require_pre2007_citation=bool(
                raw.get("require_pre2007_citation", d.require_pre2007_citation)
            ),
        )


# ---------------------------------------------------------------------------
# parsing (strict; raises GeneratedProposalError on any syntactic failure)
# ---------------------------------------------------------------------------


def _require(d: Mapping[str, Any], key: str, typ: type | tuple[type, ...]) -> Any:
    if key not in d:
        raise GeneratedProposalError(f"missing required field {key!r}")
    val = d[key]
    if not isinstance(val, typ) or (isinstance(val, bool) and typ is not bool):
        raise GeneratedProposalError(f"field {key!r} must be {typ}, got {type(val).__name__}")
    return val


def parse_generated_proposal(raw: str) -> GeneratedEdgeProposal:
    """Parse the model's JSON into a :class:`GeneratedEdgeProposal` (strict).

    Tolerates a leading/trailing markdown code fence (```json ... ```), then
    requires a single JSON object with the declared fields and types. Any
    deviation raises :class:`GeneratedProposalError` — a SYNTACTIC failure the
    one repair pass may feed back.
    """
    text = raw.strip()
    if text.startswith("```"):
        # strip an optional ```json fence
        text = re.sub(r"^```[a-zA-Z0-9]*\n", "", text)
        text = re.sub(r"\n```\s*$", "", text).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GeneratedProposalError(f"malformed JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise GeneratedProposalError("top-level JSON must be an object")

    grid_raw = _require(data, "trigger_threshold_grid", list)
    if not grid_raw:
        raise GeneratedProposalError("trigger_threshold_grid must be non-empty")
    try:
        grid = tuple(float(x) for x in grid_raw)
    except (TypeError, ValueError) as exc:
        raise GeneratedProposalError(f"trigger_threshold_grid must be numbers: {exc}") from exc

    universe_raw = _require(data, "universe", list)
    if not universe_raw or not all(isinstance(t, str) and t.strip() for t in universe_raw):
        raise GeneratedProposalError("universe must be a non-empty list of ticker strings")

    band_raw = _require(data, "expected_events_per_year", list)
    if len(band_raw) != 2:
        raise GeneratedProposalError("expected_events_per_year must be a [low, high] band")
    try:
        band = (float(band_raw[0]), float(band_raw[1]))
    except (TypeError, ValueError) as exc:
        raise GeneratedProposalError(f"expected_events_per_year must be numbers: {exc}") from exc
    if band[0] < 0 or band[1] < band[0]:
        raise GeneratedProposalError("expected_events_per_year must satisfy 0 <= low <= high")

    def _opt_float(key: str) -> float | None:
        v = data.get(key)
        return None if v is None else float(v)

    def _opt_int(key: str) -> int | None:
        v = data.get(key)
        return None if v is None else int(v)

    try:
        return GeneratedEdgeProposal(
            edge_id=str(_require(data, "edge_id", str)),
            title=str(_require(data, "title", str)),
            family=str(_require(data, "family", str)),
            mechanism=str(_require(data, "mechanism", str)),
            dataset=str(_require(data, "dataset", str)),
            trigger_column=str(_require(data, "trigger_column", str)),
            trigger_op=str(_require(data, "trigger_op", str)),
            trigger_threshold_grid=grid,
            structure=str(_require(data, "structure", str)),
            universe=tuple(str(t) for t in universe_raw),
            sample_target=int(_require(data, "sample_target", int)),
            expected_events_per_year=band,
            confirmation=str(data.get("confirmation", "")),
            stops=str(data.get("stops", "")),
            long_delta=_opt_float("long_delta"),
            short_delta=_opt_float("short_delta"),
            target_dte=_opt_int("target_dte"),
            target_dte_low=_opt_int("target_dte_low"),
            target_dte_high=_opt_int("target_dte_high"),
            mechanism_citation=str(data.get("mechanism_citation", "") or ""),
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, GeneratedProposalError):
            raise
        raise GeneratedProposalError(f"field coercion failed: {exc}") from exc


# ---------------------------------------------------------------------------
# column handshake (PR-GEN-HANDSHAKE-FIXES): tolerate a dataset-qualified column
# ---------------------------------------------------------------------------


def canonicalize_trigger_column(proposal: GeneratedEdgeProposal) -> GeneratedEdgeProposal:
    """Strip a redundant *own-dataset* prefix from ``trigger_column`` (idempotent).

    The schema asks for the BARE column name with ``dataset`` as a separate field,
    but the model commonly restates the column as ``"<dataset>.<column>"`` (the
    GEN-84f3f2aa787f smoke: ``dataset="hvs"``, ``trigger_column="hvs.hv_5d"`` — a
    real column, rejected only over the naming handshake). When ``trigger_column``
    begins with the proposal's OWN ``"<dataset>."`` prefix, strip it and store the
    bare name so the inventory lookup, the admitted ``EdgeSpec``, the registry /
    backlog writers, and the campaign runner all resolve the same real column.

    Only the proposal's own dataset prefix is stripped: a MISMATCHED prefix
    (``"cores.hv_5d"`` on ``dataset="hvs"``) is left untouched and still rejects as
    ``unknown_column``. Stripping to an empty column is refused (left for the
    existence check to reject). Frozen dataclass -> returns a normalised copy;
    a bare column is returned unchanged (idempotent).
    """
    dataset, column = proposal.dataset, proposal.trigger_column
    prefix = f"{dataset}."
    if dataset and column.startswith(prefix):
        bare = column[len(prefix) :]
        if bare:
            return replace(proposal, trigger_column=bare)
    return proposal


# ---------------------------------------------------------------------------
# reachability oracle (generation-time analogue of the EDGE-01/EDGE-13 lesson)
# ---------------------------------------------------------------------------


def _estimate_fire_fraction(threshold: float, stats: ColumnStats) -> float:
    """Estimated fraction of bars with ``column > threshold`` (greater-than op).

    Piecewise-linear over the percentile knots (min->1.0, p5->0.95, p50->0.50,
    p95->0.05, max->0.0): a threshold at p5 fires on ~95% of bars, at p50 ~50%,
    at p95 ~5%, at/above max ~0%. Used only for the over-firing (saturated) guard
    — never to select a cell (the runner does power-based selection at runtime).
    """
    knots = [
        (stats.min, 1.0),
        (stats.p5, 0.95),
        (stats.p50, 0.50),
        (stats.p95, 0.05),
        (stats.max, 0.0),
    ]
    if threshold <= knots[0][0]:
        return 1.0
    if threshold >= knots[-1][0]:
        return 0.0
    for (x0, y0), (x1, y1) in itertools.pairwise(knots):
        if x0 <= threshold <= x1:
            if x1 == x0:
                return y1
            frac = (threshold - x0) / (x1 - x0)
            return y0 + frac * (y1 - y0)
    return 0.0


def _reachability_rejection(
    proposal: GeneratedEdgeProposal, stats: ColumnStats | None, over_firing_max_fraction: float
) -> Rejection | None:
    """Substantive reject if the grid is unreachable or saturated; else None.

    No stats (a column whose distribution could not be materialised) -> no
    reachability claim can be made, so do NOT reject on reachability (fail toward
    admission; the runtime power-based selection still governs). Mirrors the
    coverage UNKNOWN fail-safe direction at its own layer.
    """
    if stats is None:
        return None
    grid = proposal.trigger_threshold_grid
    smallest, largest = min(grid), max(grid)
    op = proposal.trigger_op
    # Unreachable: even the SMALLEST (most-reachable) cell cannot fire. For ">"
    # equality at max is already unreachable; for ">=" it needs to exceed max.
    if (op == ">" and smallest >= stats.max) or (op == ">=" and smallest > stats.max):
        return Rejection(
            "substantive",
            "unreachable_grid",
            f"every grid cell is beyond the observed max ({stats.max:g}); smallest cell "
            f"{smallest:g} {op} would never fire (the EDGE-01 1.30-vs-1.230 / EDGE-13 "
            f"70-vs-69.42 lesson).",
        )
    # Over-firing / saturated: even the MOST-SELECTIVE (largest) cell fires on
    # more than the configured fraction of bars -> a degenerate near-always trigger.
    fire = _estimate_fire_fraction(largest, stats)
    if fire > over_firing_max_fraction:
        return Rejection(
            "substantive",
            "over_firing_grid",
            f"the most-selective cell {largest:g} {op} fires on an estimated {fire:.0%} of bars "
            f"(> {over_firing_max_fraction:.0%}); the grid is saturated/degenerate.",
        )
    return None


# ---------------------------------------------------------------------------
# moratorium / near-duplicate resolution (column-level, GEN--id-aware)
# ---------------------------------------------------------------------------


def _op_direction(op: str) -> str:
    """Collapse an operator to its threshold DIRECTION ('gt' | 'lt')."""
    return "gt" if op in (">", ">=") else "lt"


def canonical_column_key(dataset: str, column: str, op: str) -> tuple[str, str, str]:
    """The moratorium/dedup key: alias-folded ``(dataset, column, op_direction)``.

    Folds the ``(dataset, column)`` pair through the P1.4 alias registry
    (:mod:`optionsr.agents.research.column_aliases`) so equivalent triggers
    published under two vocabularies — ``cores.atm_iv_30d`` and
    ``iv_surface.atm_iv_30d`` (and the 60/90d twins) — occupy ONE key. Every
    producer (:func:`occupied_column_keys`) and consumer
    (:func:`validate_generated_proposal`) of the occupied set MUST build keys
    through this helper; a raw tuple constructed elsewhere reintroduces the
    cemetery-blind-twin hole this closes.
    """
    dataset, column = canonical_dataset_column(dataset, column)
    return (dataset, column, _op_direction(op))


def occupied_column_keys(
    ids: Iterable[str], *, generated_registry: Sequence[Mapping[str, Any]]
) -> set[tuple[str, str, str]]:
    """``(dataset, trigger_column, op_direction)`` keys the moratorium reserves.

    Two sources, unioned:

    1. **Curated edges** named in ``ids`` (the active backlog + the cemetery /
       retest skip set) resolve their trigger via the static ``EDGE_SPECS`` table
       (:func:`spec_for`).
    2. **Every admitted generated edge** in the append-only registry — LIVE or
       buried — occupies its trigger permanently. The registry is iterated in
       full (not merely used as a lookup for ids that happen to be in ``ids``):
       a live generated sibling is in NEITHER the curated backlog (``load_edge_ids``
       parses only ``EDGE-NN`` headers) NOR the cemetery skip set (it is not
       buried), so without seeding from the whole registry a fresh ``GEN-`` id
       could reuse a live sibling's ``(dataset,column,op-direction)`` and the
       generated family would test the same trigger twice — defeating the
       multiplicity deflation. Seeding from the whole registry also subsumes the
       buried/queued ``GEN-`` case (design-review finding #2): a buried generated
       edge keyed only on its dead signal_id is still recovered to its real
       trigger.
    """
    keys: set[tuple[str, str, str]] = set()
    for edge_id in ids:
        spec = spec_for(edge_id)
        if spec is not None:
            keys.add(canonical_column_key(spec.dataset, spec.trigger_column, spec.trigger_op))
    for entry in generated_registry:
        dataset = str(entry.get("dataset", ""))
        column = str(entry.get("trigger_column", ""))
        op = str(entry.get("trigger_op", ">"))
        if dataset and column:
            keys.add(canonical_column_key(dataset, column, op))
    return keys


def open_trigger_cells(
    inventory: Inventory, occupied: set[tuple[str, str, str]]
) -> list[tuple[str, str, str]]:
    """The open-cell complement of ``occupied`` over the runnable inventory.

    F3 (FIFTY_DOLLAR_POSTMORTEM FIX 1): a cell is one alias-canonical
    ``(dataset, column, op_direction)`` key the validator would NOT reject on
    moratorium or coverage grounds — the column is in the (already
    role-filtered) inventory, carries no open-coverage-gap flag, the direction
    is expressible in the generated grammar (:data:`_GRID_OPS` — 'gt' only
    today), and the key is not occupied. Built from the exact primitives
    :func:`validate_generated_proposal` applies (:func:`canonical_column_key`
    against the same occupied set), so the $0 army reachability precheck and
    the quant-facing occupancy view can never drift from the validator.
    Alias twins fold to one cell (set semantics), sorted for determinism.
    """
    directions = sorted({_op_direction(op) for op in _GRID_OPS})
    representative_op = {"gt": ">", "lt": "<"}
    cells: set[tuple[str, str, str]] = set()
    for col in inventory.columns:
        if col.open_gap:
            continue
        for direction in directions:
            key = canonical_column_key(col.dataset, col.column, representative_op[direction])
            if key not in occupied:
                cells.add(key)
    return sorted(cells)


# ---------------------------------------------------------------------------
# admission (deterministic; no LLM)
# ---------------------------------------------------------------------------


def _mechanism_rejection(mechanism: str) -> Rejection | None:
    text = mechanism.strip()
    if len(text) < _MECHANISM_MIN_CHARS:
        return Rejection(
            "substantive",
            "mechanism_echo",
            f"mechanism is too thin ({len(text)} chars < {_MECHANISM_MIN_CHARS}); an un-vouched "
            f"edge needs a real four-part statement, not a fragment.",
        )
    low = text.lower()
    for marker in _ECHO_MARKERS:
        if marker in low:
            return Rejection(
                "substantive",
                "mechanism_echo",
                f"mechanism contains the template/echo marker {marker!r}.",
            )
    if _ECHO_TEMPLATE_RE.search(text):
        return Rejection(
            "substantive",
            "mechanism_echo",
            "mechanism contains an unfilled <angle-bracket> template token.",
        )
    # A verbatim curated-seed echo is not an original mechanism.
    from optionsr.agents.research.edge_backlog import EDGE_SPECS

    for seed in EDGE_SPECS.values():
        if seed.mechanism.strip() and seed.mechanism.strip() in text:
            return Rejection(
                "substantive",
                "mechanism_echo",
                f"mechanism echoes the curated seed {seed.edge_id} verbatim.",
            )
    return None


# R4: a 4-digit publication year token in the mechanism citation (1500-2099).
_CITATION_YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")


def _citation_year(citation: str) -> int | None:
    """The LATEST plausible 4-digit year in the citation, or None if none found.

    Uses the latest year so a citation that (mistakenly) names both a pre- and a
    post-2007 year is judged by its most recent — the conservative reading for a
    'must pre-date 2007' rule.
    """
    years = [int(m) for m in _CITATION_YEAR_RE.findall(citation)]
    return max(years) if years else None


def citation_rejection(proposal: GeneratedEdgeProposal, require: bool) -> Rejection | None:
    """R4 pre-2007 mechanism-citation check.

    ``require=False`` (the default) ALWAYS returns ``None`` — a missing or
    post-2007 citation is flag-only, admission is byte-identical to pre-R4.
    ``require=True`` makes it a SUBSTANTIVE rejection: absent/blank, or a latest
    citation year >= 2007. A citation whose latest year is < 2007 passes in both
    modes. Presence + a parseable pre-2007 year is the whole check; semantic
    verification (is the source real/on-topic) is deferred to the Board reviewer.
    """
    if not require:
        return None
    text = (proposal.mechanism_citation or "").strip()
    if not text:
        return Rejection(
            "substantive",
            "citation_missing",
            "require_pre2007_citation is on: a pre-2007 mechanism_citation is mandatory "
            "and this proposal has none.",
        )
    year = _citation_year(text)
    if year is None:
        return Rejection(
            "substantive",
            "citation_no_year",
            f"mechanism_citation {text!r} carries no parseable publication year; a pre-2007 "
            "year is required.",
        )
    if year >= 2007:
        return Rejection(
            "substantive",
            "citation_not_pre2007",
            f"mechanism_citation year {year} is not pre-2007; the mechanism must be grounded "
            "in prior theory, not hindsight fitted to the evaluation era.",
        )
    return None


def validate_generated_proposal(
    proposal: GeneratedEdgeProposal,
    *,
    inventory: Inventory,
    discovery_window: tuple[Any, Any],
    oos_window: tuple[Any, Any],
    occupied: set[tuple[str, str, str]],
    structures_with_engine: frozenset[str],
    config: GeneratedHypothesisConfig,
    coverage_registry_path: Path | None = None,
    existing_ids: Iterable[str] = (),
) -> ValidationOutcome:
    """Deterministically admit-or-reject a parsed proposal (no LLM).

    Every check is mechanical and probes the inventory/registry/coverage — never
    trusts the model. Returns a :class:`ValidationOutcome`; on PASS the
    ``edge_spec`` carries ``generated=True`` and is ready to hand to the campaign
    runner DIRECTLY (the runner rebuilds it from ``hypothesis.params``;
    ``spec_for("GEN-…")`` is None by design, so nothing relies on the static
    table — design-review finding #5).
    """
    # Column handshake: accept a dataset-qualified trigger_column ("hvs.hv_5d")
    # by canonicalising it to the bare name BEFORE the inventory lookup, so the
    # admitted EdgeSpec (and thus the campaign runner) resolves the real column.
    # Idempotent for an already-bare column; a mismatched prefix is left to reject.
    proposal = canonicalize_trigger_column(proposal)
    rej: list[Rejection] = []

    # -- id format (syntactic) + collision (substantive) ----------------------
    if not GEN_ID_RE.match(proposal.edge_id):
        rej.append(
            Rejection(
                "syntactic",
                "bad_edge_id",
                f"edge_id {proposal.edge_id!r} must match {GEN_ID_RE.pattern}",
            )
        )
    elif proposal.edge_id in set(existing_ids):
        rej.append(
            Rejection(
                "substantive", "edge_id_collision", f"edge_id {proposal.edge_id!r} already exists"
            )
        )

    # -- family (syntactic) ---------------------------------------------------
    if proposal.family not in _FAMILIES:
        rej.append(
            Rejection(
                "syntactic", "schema", f"family {proposal.family!r} not in {sorted(_FAMILIES)}"
            )
        )

    # -- structure allowlist (syntactic) --------------------------------------
    if proposal.structure not in structures_with_engine:
        rej.append(
            Rejection(
                "syntactic",
                "banned_structure",
                f"structure {proposal.structure!r} has no wired engine; "
                f"allowed: {sorted(structures_with_engine)}",
            )
        )

    # -- dataset+column EXIST in the inventory (syntactic; never trust model) --
    inv_col = inventory.get(proposal.dataset, proposal.trigger_column)
    if inv_col is None:
        # Repair-pass feedback: name the valid BARE columns for the chosen dataset
        # (or the valid datasets if the dataset itself is unknown) so the single
        # syntactic repair can correct precisely instead of guessing again.
        cols_for_ds = sorted(c.column for c in inventory.columns if c.dataset == proposal.dataset)
        if cols_for_ds:
            hint = (
                f"valid BARE columns for dataset {proposal.dataset!r}: {cols_for_ds}; put the "
                f"bare column name in trigger_column (NOT {proposal.dataset!r}-prefixed)"
            )
        else:
            datasets = sorted({c.dataset for c in inventory.columns})
            hint = f"dataset {proposal.dataset!r} is unknown; valid datasets: {datasets}"
        rej.append(
            Rejection(
                "syntactic",
                "unknown_column",
                f"{proposal.dataset}.{proposal.trigger_column} is not a runnable inventory "
                f"column; {hint}",
            )
        )

    # -- op + grid shape (syntactic) ------------------------------------------
    if proposal.trigger_op not in _GRID_OPS:
        rej.append(
            Rejection(
                "syntactic",
                "bad_op",
                f"a grid trigger requires op in {sorted(_GRID_OPS)} (the "
                f"conservative largest-survivor rule), got {proposal.trigger_op!r}",
            )
        )
    grid = proposal.trigger_threshold_grid
    if any(b <= a for a, b in itertools.pairwise(grid)):
        rej.append(
            Rejection(
                "syntactic",
                "bad_grid_shape",
                f"trigger_threshold_grid must be strictly ascending, got {grid!r}",
            )
        )

    # -- universe subset of the chain universe (syntactic) --------------------
    chain = set(inventory.chain_universe)
    if chain:
        extra = [t for t in proposal.universe if t not in chain]
        if extra:
            rej.append(
                Rejection(
                    "syntactic",
                    "bad_universe",
                    f"universe members {extra} are not in the chain universe",
                )
            )

    # -- mechanism quality (substantive; never repairable) --------------------
    mech_rej = _mechanism_rejection(proposal.mechanism)
    if mech_rej is not None:
        rej.append(mech_rej)

    # -- R4 pre-2007 mechanism citation (substantive) -------------------------
    # No-op unless config.require_pre2007_citation is on (default OFF), so
    # admission is byte-identical to pre-R4 in the default report-only mode.
    cite_rej = citation_rejection(proposal, config.require_pre2007_citation)
    if cite_rej is not None:
        rej.append(cite_rej)

    # -- binding column ROLE (substantive; LOCK-048 am-002 Condition 3) -------
    # control_filter / conditioner / diagnostic columns never consume a
    # standalone alpha trial; experimental columns are capped at ONE occupied
    # family across BOTH op directions. Checked OUTSIDE the inventory branch:
    # build_runnable_inventory excludes role-forbidden columns, so a proposal
    # naming one has inv_col=None — the substantive role rejection must still
    # land (terminal), not just the syntactic unknown_column repair hint. Both
    # the loop path and the quant memo_submit path funnel through here.
    role_rej = standalone_alpha_rejection(
        proposal.dataset, proposal.trigger_column, occupied=occupied
    )
    if role_rej is not None:
        rej.append(Rejection("substantive", *role_rej))

    # The remaining checks need a valid inventory column; skip them if unknown
    # (the unknown_column syntactic reject already drives the repair pass).
    if inv_col is not None:
        # -- column-level moratorium / near-dup (substantive) -----------------
        # Alias-canonical key (P1.4): cores.atm_iv_{30,60,90}d and their
        # iv_surface twins fold to one key, so a burial/registry row under
        # either vocabulary blocks both.
        key = canonical_column_key(proposal.dataset, proposal.trigger_column, proposal.trigger_op)
        if key in occupied:
            rej.append(
                Rejection(
                    "substantive",
                    "moratorium_overlap",
                    f"{proposal.dataset}.{proposal.trigger_column} "
                    f"({_op_direction(proposal.trigger_op)}) overlaps a curated / "
                    f"buried / retest-queued edge at the column/op level "
                    f"(alias-canonical key {key[0]}.{key[1]})",
                )
            )

        # -- coverage at admission (substantive) ------------------------------
        report = windows_fully_covered(
            proposal.dataset,
            proposal.universe,
            discovery_window,
            oos_window,
            registry_path=coverage_registry_path,
        )
        if report.covered is False:
            gap_ids = ", ".join(str(g.get("id", "")) for g in report.gaps)
            rej.append(
                Rejection(
                    "substantive",
                    "coverage_gap",
                    f"{proposal.dataset} has an OPEN coverage gap over the candidate "
                    f"windows ({gap_ids}); a slot would be burned discovering it",
                )
            )

        # -- reachability / over-firing (substantive) -------------------------
        reach_rej = _reachability_rejection(
            proposal, inv_col.stats, config.over_firing_max_fraction
        )
        if reach_rej is not None:
            rej.append(reach_rej)

    if rej:
        return ValidationOutcome(ok=False, edge_spec=None, rejections=tuple(rej))

    # PASS: build the full EdgeSpec (generated=True). EdgeSpec.__post_init__
    # re-asserts the grid invariants (XOR/ascending/finite/op) as a final guard.
    try:
        spec = proposal_to_edge_spec(proposal)
    except ValueError as exc:  # any residual EdgeSpec invariant -> syntactic
        return ValidationOutcome(
            ok=False,
            edge_spec=None,
            rejections=(Rejection("syntactic", "schema", f"EdgeSpec rejected: {exc}"),),
        )
    return ValidationOutcome(ok=True, edge_spec=spec, rejections=())


def proposal_to_edge_spec(proposal: GeneratedEdgeProposal) -> EdgeSpec:
    """Build the RUNNABLE, generated :class:`EdgeSpec` from a parsed proposal."""
    return EdgeSpec(
        edge_id=proposal.edge_id,
        title=proposal.title,
        family=proposal.family,
        readiness=RUNNABLE,
        mechanism=proposal.mechanism,
        dataset=proposal.dataset,
        trigger_column=proposal.trigger_column,
        trigger_op=proposal.trigger_op,
        trigger_threshold=None,
        trigger_threshold_grid=proposal.trigger_threshold_grid,
        structure=proposal.structure,
        confirmation=proposal.confirmation or "(generated edge — no confirmation declared)",
        stops=proposal.stops or "(generated edge — sim's own hold/exit semantics)",
        sample_target=proposal.sample_target,
        universe=proposal.universe,
        long_delta=proposal.long_delta,
        short_delta=proposal.short_delta,
        target_dte=proposal.target_dte,
        target_dte_low=proposal.target_dte_low,
        target_dte_high=proposal.target_dte_high,
        generated=True,
    )


# ---------------------------------------------------------------------------
# generated-edge registry (durable resolution + rolling rate limit)
# ---------------------------------------------------------------------------


def read_generated_registry(path: Path | None) -> list[dict[str, Any]]:
    """Every admitted generated edge, in admission order; [] if absent/corrupt.

    A missing registry is the legitimate "nothing generated yet" state. A
    present-but-corrupt registry returns [] (fail-safe toward admission of the
    column-level check, but the rolling rate limit then counts zero — acceptable
    because the cycle still admits at most one and the registry is rewritten on
    the next append).
    """
    if path is None or not Path(path).is_file():
        return []
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    entries = data.get("entries", [])
    return [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []


class GeneratedRegistryCollisionError(RuntimeError):
    """The registry already holds this edge_id or canonical trigger key.

    Raised by :func:`append_generated_registry` from INSIDE its lock — the
    append is the serialization point, so this re-check is the authoritative
    one. Concurrent quants (N=3 army threads sharing one registry file) can
    each pass ``validate_generated_proposal`` against occupied-set snapshots
    taken before either append; without this re-check both twins would admit
    (the P1.4 cross-vocabulary case included: both fold to one canonical key).
    Callers treat it as a substantive rejection, never a crash.
    """


def append_generated_registry(
    path: Path,
    *,
    edge_id: str,
    dataset: str,
    trigger_column: str,
    trigger_op: str,
    trigger_threshold_grid: Sequence[float],
    structure: str,
    universe: Sequence[str],
    correlation_id: str,
    now: datetime,
) -> None:
    """Atomically append one admitted generated edge to the registry.

    The registry is the durable map that lets a FUTURE cycle resolve a
    buried/queued ``GEN-`` id back to its ``dataset+column+op`` for the
    column-level moratorium, AND the rolling-window store for the
    ≤N-admits/7-days rate limit. Filesystem-durable (rides the loop's
    evidence-branch push); never a git call from the agent.

    Serialized with an exclusive ``flock`` on a ``<path>.lock`` sidecar (the
    target inode changes on every ``os.replace``, so the lockfile — not the
    registry itself — carries the lock). The read happens INSIDE the lock:
    the previous read-outside/replace-inside shape let two army threads
    silently drop each other's rows (last ``os.replace`` wins), and a dropped
    row permanently frees its trigger for a future twin because buried GEN-
    ids are recovered ONLY through this registry.

    Raises:
        GeneratedRegistryCollisionError: an existing entry already holds this
            ``edge_id`` or the same alias-canonical
            ``(dataset, column, op-direction)`` key.
    """
    import fcntl
    import os
    import tempfile

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(f"{p}.lock", os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        entries = read_generated_registry(p)
        new_key = canonical_column_key(dataset, trigger_column, trigger_op)
        for entry in entries:
            if entry.get("edge_id") == edge_id:
                raise GeneratedRegistryCollisionError(
                    f"edge_id {edge_id!r} already in the generated registry"
                )
            existing_key = canonical_column_key(
                str(entry.get("dataset", "")),
                str(entry.get("trigger_column", "")),
                str(entry.get("trigger_op", ">")),
            )
            if existing_key == new_key:
                raise GeneratedRegistryCollisionError(
                    f"trigger {dataset}.{trigger_column} "
                    f"({_op_direction(trigger_op)}) already occupied by "
                    f"{entry.get('edge_id')!r} (alias-canonical key "
                    f"{new_key[0]}.{new_key[1]})"
                )
        entries.append(
            {
                "edge_id": edge_id,
                "dataset": dataset,
                "trigger_column": trigger_column,
                "trigger_op": trigger_op,
                "trigger_threshold_grid": [float(t) for t in trigger_threshold_grid],
                "structure": structure,
                "universe": list(universe),
                "correlation_id": correlation_id,
                "admitted_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        )
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".generated_edges_tmp_", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"entries": entries}, fh, indent=2, sort_keys=True)
                fh.write("\n")
            os.replace(tmp, p)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def recent_admission_count(
    registry: Sequence[Mapping[str, Any]], *, now: datetime, window_days: int
) -> int:
    """How many registry entries were admitted within ``window_days`` of ``now``."""
    cutoff = now - timedelta(days=window_days)
    n = 0
    for entry in registry:
        ts = entry.get("admitted_at")
        if not isinstance(ts, str):
            continue
        try:
            when = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        except ValueError:
            continue
        if when >= cutoff:
            n += 1
    return n


# ---------------------------------------------------------------------------
# EDGE_BACKLOG.md append-only writer (the human-readable mirror / audit trail)
# ---------------------------------------------------------------------------

_GENERATED_SECTION = "## Generated edges (autonomous discovery — PR-HYP-GEN-049)"


def append_edge_backlog(
    path: Path, proposal: GeneratedEdgeProposal, *, correlation_id: str, now: datetime
) -> None:
    """Append one admitted generated edge to ``EDGE_BACKLOG.md`` (append-only).

    The id is namespaced ``GEN-`` and recorded under a dedicated section so the
    operator-facing backlog shows the autonomous-discovery provenance.
    ``load_edge_ids`` parses only ``EDGE-NN`` headers, so this append is the
    AUDIT TRAIL — the live campaign uses the EdgeSpec carried through
    ``hypothesis.params`` directly, never a re-draw of this section.
    """
    p = Path(path)
    grid = ", ".join(f"{t:g}" for t in proposal.trigger_threshold_grid)
    block = (
        f"\n### {proposal.edge_id} — {proposal.title}\n\n"
        f"- **Admitted:** {now.date().isoformat()} (cid {correlation_id}); "
        f"autonomous generation, validated, generated=True\n"
        f"- **Family:** {proposal.family}\n"
        f"- **Mechanism:** {proposal.mechanism}\n"
        f"- **Trigger:** {proposal.dataset}.{proposal.trigger_column} "
        f"{proposal.trigger_op} grid[{grid}]\n"
        f"- **Structure:** {proposal.structure}\n"
        f"- **Universe:** {', '.join(proposal.universe)}\n"
        f"- **Sample target:** {proposal.sample_target}; "
        f"expected events/yr ~{proposal.expected_events_per_year[0]:g}"
        f"-{proposal.expected_events_per_year[1]:g}\n"
    )
    p.parent.mkdir(parents=True, exist_ok=True)
    existing = p.read_text(encoding="utf-8") if p.is_file() else ""
    if _GENERATED_SECTION not in existing:
        existing = existing.rstrip("\n") + f"\n\n{_GENERATED_SECTION}\n"
    with p.open("w", encoding="utf-8") as fh:
        fh.write(existing.rstrip("\n") + "\n" + block)


# ---------------------------------------------------------------------------
# rejected-proposal audit log (PR-GEN-HANDSHAKE-FIXES): durable, append-only
# ---------------------------------------------------------------------------


def append_rejected_proposal(
    path: Path,
    *,
    correlation_id: str,
    reasons: Sequence[str],
    repaired: bool,
    now: datetime,
    kinds: Sequence[str] = (),
    proposal: GeneratedEdgeProposal | None = None,
    raw: str | None = None,
    detail: str | None = None,
) -> None:
    """Append one rejected generative proposal to a durable JSONL audit log.

    The activity-log event ``research.edge_generation_rejected`` records the
    reasons/kinds/correlation_id but NOT the proposal; this log captures the FULL
    rejected payload — the parsed proposal (via :func:`dataclasses.asdict`), or the
    raw model text + parse error when it never parsed — so the audit trail survives
    terminal scrollback. It lives under the committed ``optionsr_logs/research/``
    tree (not the gitignored activity ledger), so it rides the loop's
    evidence-branch push. One JSON object per line, append-only and durable like
    :mod:`optionsr.lib.activity_log` (``O_APPEND`` + advisory lock + fsync); a line
    is never mutated once written. Secret material is redacted before the write
    (reusing the activity-log redactor) so model-authored text can never leak a
    secret-shaped substring into the durable record.
    """
    import fcntl
    import os

    from optionsr.lib.activity_log import redact

    record: dict[str, Any] = {
        "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "correlation_id": correlation_id,
        "reasons": list(reasons),
        "kinds": list(kinds),
        "repaired": bool(repaired),
    }
    if proposal is not None:
        record["proposal"] = asdict(proposal)
    if raw is not None:
        record["raw"] = raw[:8000]
    if detail is not None:
        record["detail"] = detail[:2000]
    safe = redact(record)
    payload = safe if isinstance(safe, dict) else record
    line = json.dumps(payload, sort_keys=True, default=str) + "\n"

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, line.encode("utf-8"))
        os.fsync(fd)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


# ---------------------------------------------------------------------------
# inventory builder (production; injectable lake/stat seams for hermetic tests)
# ---------------------------------------------------------------------------

# Identity / category columns that are never thresholdable triggers.
_NON_TRIGGER_COLS: frozenset[str] = frozenset({"trade_date", "ticker", "expir_date", "option_type"})


def _registry_freshness_stamp(registry_path: Path | None) -> dict[str, str | None] | None:
    """The coverage registry's comparable freshness facts, or None when absent.

    Two independent facts (F4 staleness — FIFTY_DOLLAR_POSTMORTEM FIX 5):
    the top-level ``last_updated`` date and the dataset-stamp fingerprint
    (:func:`dry_guard.read_coverage_fingerprint` token — the same primitive
    the mine-until-dry guard compares). Each is read fail-soft: a registry
    this builder cannot fingerprint (e.g. the hermetic fixtures without the
    binding three datasets) still yields whatever fact IS readable, and a
    registry yielding NEITHER fact returns None — no fact, no staleness
    claim, warm-cache behaviour unchanged.
    """
    if registry_path is None:
        return None
    path = Path(registry_path)
    if not path.is_file():
        return None
    from optionsr.agents.research import dry_guard as _dry_guard

    last_updated = _dry_guard._registry_last_updated(path)
    try:
        fingerprint: str | None = _dry_guard.fingerprint_token(
            _dry_guard.read_coverage_fingerprint(path)
        )
    except Exception:
        fingerprint = None
    if last_updated is None and fingerprint is None:
        return None
    return {
        "last_updated": last_updated.isoformat() if last_updated is not None else None,
        "fingerprint": fingerprint,
    }


def _cache_staleness_reason(
    cached_payload: Mapping[str, Any], current: Mapping[str, Any]
) -> str | None:
    """Why the stats cache is STALE against the current registry; None = fresh.

    A fact comparison only (no operator number): the cache is stale when the
    registry's dataset stamps or ``last_updated`` are NEWER than the stamp the
    cache recorded at build time — or when freshness cannot be shown at all
    (the legacy stampless cache: production's Jul-13 ``column_stats.json``
    predates the stamp and hid the covered dv3 columns from three paid
    armies). The failure direction is toward REBUILD: an unprovably-fresh
    cache rebuilds once and comes out stamped.
    """
    recorded = cached_payload.get("registry")
    if not isinstance(recorded, Mapping):
        return "the cache records no registry stamp (legacy cache) — freshness cannot be shown"

    cur_updated, rec_updated = current.get("last_updated"), recorded.get("last_updated")
    if cur_updated is not None:
        if rec_updated is None:
            return (
                f"registry last_updated={cur_updated} but the cache recorded none — "
                "freshness cannot be shown"
            )
        if str(cur_updated) > str(rec_updated):  # ISO dates: lexicographic == chronological
            return (
                f"registry last_updated={cur_updated} is newer than the cache's "
                f"recorded {rec_updated}"
            )

    cur_fp, rec_fp = current.get("fingerprint"), recorded.get("fingerprint")
    if cur_fp is not None:
        if rec_fp is None:
            return (
                "the registry carries dataset stamps but the cache recorded no "
                "fingerprint — freshness cannot be shown"
            )
        from optionsr.agents.research import dry_guard as _dry_guard

        try:
            advanced = _dry_guard.coverage_advanced(
                _dry_guard.parse_fingerprint_token(str(cur_fp)),
                _dry_guard.parse_fingerprint_token(str(rec_fp)),
            )
        except ValueError:
            return "the cache's recorded fingerprint is unparseable — freshness cannot be shown"
        if advanced:
            return (
                f"registry dataset stamps advanced since the recorded build "
                f"(recorded {rec_fp} -> current {cur_fp})"
            )
    return None


def build_runnable_inventory(
    *,
    discovery_window: tuple[Any, Any],
    oos_window: tuple[Any, Any],
    lake_stats_fn: Any,
    system_stats_fn: Any,
    chain_universe: Sequence[str],
    coverage_registry_path: Path | None = None,
    cache_path: Path | None = None,
    rebuild_cache: bool = False,
) -> Inventory:
    """Build (or load from cache) the coverage-annotated runnable inventory.

    ``lake_stats_fn() -> dict[dataset, dict[column, ColumnStats]]`` and
    ``system_stats_fn() -> dict[system_dataset, dict[column, ColumnStats]]`` are
    injectable seams: production binds them to lake/registry samplers
    (heavy; cached to ``cache_path``), hermetic tests inject canned dicts. The
    expensive lake materialisation is cached as ``column_stats.json``; coverage
    annotation is recomputed each build (cheap, reads the registry yaml).

    F4 staleness (FIFTY_DOLLAR_POSTMORTEM FIX 5): the cache records the
    registry freshness stamp it was built under, and a warm cache is USED only
    while the current registry shows no newer dataset stamps / ``last_updated``
    than the recorded stamp — production never passed ``rebuild_cache=True``,
    so the Jul-13 cache silently hid every column derived after it (the dv3
    alpha keys) from three paid armies. A stale or unprovably-fresh cache
    rebuilds from the lake with a LOUD warning; no registry fact at all keeps
    the pre-F4 warm-cache behaviour byte-identical (test-pinned).
    """
    current_stamp = _registry_freshness_stamp(coverage_registry_path)
    stats_map: dict[str, dict[str, ColumnStats]] | None = None
    if cache_path is not None and Path(cache_path).is_file() and not rebuild_cache:
        try:
            cached = json.loads(Path(cache_path).read_text(encoding="utf-8"))
            candidate = {
                ds: {col: ColumnStats.from_dict(s) for col, s in cols.items()}
                for ds, cols in cached.get("stats", {}).items()
            }
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            cached, candidate = {}, None
        if candidate is not None:
            stale_reason = (
                _cache_staleness_reason(cached, current_stamp)
                if current_stamp is not None
                else None
            )
            if stale_reason is None:
                stats_map = candidate
            else:
                logger.warning(
                    "inventory cache STALE — rebuilding from the lake: %s (cache=%s)",
                    stale_reason,
                    cache_path,
                )

    if stats_map is None:
        stats_map = {}
        for source in (lake_stats_fn(), system_stats_fn()):
            for dataset, cols in source.items():
                stats_map.setdefault(dataset, {})
                for column, stats in cols.items():
                    if column in _NON_TRIGGER_COLS:
                        continue
                    stats_map[dataset][column] = stats
        if cache_path is not None:
            _write_stats_cache(cache_path, stats_map, registry_stamp=current_stamp)

    known_gaps = load_known_gaps(coverage_registry_path)
    columns: list[InventoryColumn] = []
    for dataset in sorted(stats_map):
        open_gap = any(_gap_applies(g, dataset, chain_universe) for g in known_gaps)
        for column in sorted(stats_map[dataset]):
            # Binding ROLE filter (LOCK-048 am-002 Condition 3): columns whose
            # role forbids a standalone alpha trial never enter the runnable
            # inventory, so the generator is never prompted with them. Applied
            # HERE (after the cache branch) so a stale stats cache cannot
            # resurrect an ineligible column.
            if not trigger_eligible(dataset, column):
                continue
            columns.append(
                InventoryColumn(
                    dataset=dataset,
                    column=column,
                    stats=stats_map[dataset][column],
                    open_gap=open_gap,
                )
            )
    return Inventory(columns=tuple(columns), chain_universe=tuple(chain_universe))


def _write_stats_cache(
    cache_path: Path,
    stats_map: Mapping[str, Mapping[str, ColumnStats]],
    *,
    registry_stamp: Mapping[str, str | None] | None = None,
) -> None:
    import os
    import tempfile

    p = Path(cache_path)
    payload: dict[str, Any] = {
        "stats": {
            ds: {col: s.as_dict() for col, s in cols.items()} for ds, cols in stats_map.items()
        }
    }
    # F4: record when and against which registry stamp this cache was built,
    # so a future build can compare facts instead of trusting mtime forever.
    payload["built_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if registry_stamp is not None:
        payload["registry"] = dict(registry_stamp)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".column_stats_tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# prompt builder (the inventory/charter/cemetery context handed to the model)
# ---------------------------------------------------------------------------


def build_generation_prompt(
    *,
    charter: str,
    inventory: Inventory,
    structures_with_engine: frozenset[str],
    cemetery_context: Sequence[Mapping[str, Any]],
    retest_context: Sequence[str],
    trial_manifest_count: int,
    config: GeneratedHypothesisConfig,
    fincad_active: bool = False,
) -> str:
    """Compose the generative prompt: charter rules + a machine-generated literal
    inventory table (coverage-annotated, with the column_stats sidecar) + the
    structure allowlist + the cemetery/retest context + the trial count.

    The model must reply with STRICT JSON matching the GeneratedEdgeProposal
    schema; the deterministic validator does the real admission, so the prompt is
    advisory — it never widens any boundary.
    """
    rows: list[str] = []
    for c in inventory.columns:
        s = c.stats
        stat_txt = (
            f"min={s.min:g} p5={s.p5:g} p50={s.p50:g} p95={s.p95:g} max={s.max:g} n={s.n}"
            if s is not None
            else "stats=unavailable"
        )
        gap = "  [OPEN COVERAGE GAP — do not target]" if c.open_gap else ""
        rows.append(f"  - dataset={c.dataset}  column={c.column}  ({stat_txt}){gap}")
    inventory_table = "\n".join(rows) if rows else "  (no runnable columns)"

    cemetery_lines = [
        f"  - {e.get('edge_id', '?')}: {e.get('dataset', '?')}.{e.get('trigger_column', '?')} "
        f"{e.get('trigger_op', '?')} ({e.get('reason', 'retired')})"
        for e in cemetery_context
    ]
    cemetery_txt = "\n".join(cemetery_lines) if cemetery_lines else "  (none)"
    retest_txt = "\n".join(f"  - {rid}" for rid in retest_context) if retest_context else "  (none)"

    # R4: when the FinCAD suppression contract is active, request a pre-2007
    # mechanism citation as an extra schema field. Default OFF -> empty string ->
    # the prompt (and its redacted hash) is byte-identical to the pre-R4 prompt.
    citation_field = (
        '  "mechanism_citation": "<pre-2007 academic/practitioner source for the '
        'ECONOMIC MECHANISM, with its publication year>",\n'
        if fincad_active
        else ""
    )

    return (
        "You are the OptionsRR discovery quant. ORIGINATE ONE novel, "
        "mechanism-first options edge as STRICT JSON. You have ZERO trading "
        "authority: your output is a structured spec that a deterministic "
        "validator and the four-metric gate dispose of. Do not write code.\n\n"
        "=== EDGE-DESIGN CHARTER (binding) ===\n"
        f"{charter[:6000]}\n\n"
        "=== RUNNABLE INVENTORY (each row: dataset + BARE column + discovery-window stats) ===\n"
        "Target ONLY a column listed here, on the DECIMAL/native scale shown. Put the "
        "dataset in the `dataset` field and the BARE column name in `trigger_column` — do "
        "NOT prefix the column with the dataset (write `hv_5d`, never `hvs.hv_5d`). A column "
        "flagged OPEN COVERAGE GAP is data-blind — do not target it.\n"
        f"{inventory_table}\n\n"
        "=== STRUCTURE ALLOWLIST (wired engines) ===\n"
        f"  {sorted(structures_with_engine)}\n"
        "  Optional per-leg deltas (long_delta/short_delta) and expiry policy "
        "(target_dte/target_dte_low/target_dte_high) may be declared.\n\n"
        "=== DO NOT RE-PROPOSE (cemetery + retest queue; column/op level) ===\n"
        f"{cemetery_txt}\n  retest-queued ids:\n{retest_txt}\n\n"
        f"=== MULTIPLICITY ===\nTrials adjudicated so far: {trial_manifest_count}. Your edge joins "
        "the generated family and its gate deflates against the cumulative family count — propose "
        "only a mechanism you genuinely believe survives an honest, deflated gate.\n\n"
        "=== REQUIRED OUTPUT (strict JSON object, no prose, no code fence) ===\n"
        "{\n"
        '  "edge_id": "GEN-<short-slug>",            // lowercase a-z0-9-, namespaced GEN-\n'
        '  "title": "...",\n'
        '  "family": "vol_pricing|dealer_flow|confluence|system_primary",\n'
        '  "mechanism": "Four parts: (1) the economic mechanism; (2) WHO is on the losing side and '
        "why they transact anyway; (3) why it persists rather than being arbitraged away; "
        '(4) the falsifiable prediction.",\n'
        '  "dataset": "<dataset from inventory>",\n'
        '  "trigger_column": "<BARE column from inventory — do NOT prefix with the dataset>",\n'
        '  "trigger_op": ">",                          // grids are greater-than only\n'
        '  "trigger_threshold_grid": [..ascending..],   // within the column\'s observed range\n'
        '  "structure": "<from allowlist>",\n'
        '  "universe": ["SPY", ...],                    // subset of the chain universe\n'
        '  "sample_target": 25,\n'
        '  "expected_events_per_year": [low, high],\n'
        '  "confirmation": "...", "stops": "...",\n'
        '  "long_delta": null, "short_delta": null,\n'
        '  "target_dte": null, "target_dte_low": null, "target_dte_high": null'
        + (",\n" + citation_field.rstrip("\n") + "\n" if citation_field else "\n")
        + "}\n"
    )
