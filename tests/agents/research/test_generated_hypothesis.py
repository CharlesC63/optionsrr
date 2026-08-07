"""Generative hypothesis mode — the fund proposes its own edges (PR-HYP-GEN-049).

Hermetic coverage of the deterministic admission core (parse + validate +
inventory + reachability + column-level moratorium + registry/backlog writers)
and the agent's generative seam driven by a STUB model client — no network, no
lake. Asserts every rejection class, the syntactic-only one-repair-pass bound,
the rate limiter, the switch-off byte-identical regression, the EdgeSpec
round-trip (no ``spec_for`` reliance), the generated-family ``n_study``
deflation through the loop, and the S7-V5 no-execution invariant (generated text
is data, never an eval/exec/os.system/subprocess sink).

No gate threshold literal (0.95 / 0.04 / 0.55) appears here — gates.py is
untouched and is exercised only via injected GateOutcomes / the real evaluate_gate
in the multiplicity suite.
"""

from __future__ import annotations

import builtins
import json
import os
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest

from optionsr.agents.research import generated_hypothesis as gh
from optionsr.agents.research.campaign_runner import _STRUCTURES_WITH_ENGINE, EdgeCampaignRunner
from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.hypothesis import ClaudeHypothesisAgent
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

_NOW = datetime(2026, 6, 14, 12, 0, tzinfo=UTC)
_DISC = (datetime(2023, 1, 1).date(), datetime(2024, 6, 30).date())
_OOS = (datetime(2024, 7, 1).date(), datetime(2024, 12, 31).date())

_GOOD_MECH = (
    "Mandate-constrained hedgers bid downside protection regardless of price; the marginal "
    "premium seller harvests that overpayment. It persists because the hedgers are "
    "price-insensitive and dealer capacity is bounded. Falsifiable: forward 5-day excess "
    "returns are positive relative to the drift null after the trigger fires."
)


# =====================================================================================
# stub Anthropic client (the contract: resp.content = [obj with .text], resp.usage)
# =====================================================================================
@dataclass
class _Block:
    text: str


@dataclass
class _Usage:
    input_tokens: int = 100
    output_tokens: int = 50
    cache_read_input_tokens: int = 0


class _Resp:
    def __init__(self, text: str) -> None:
        self.content = [_Block(text)]
        self.usage = _Usage()


class _StubMessages:
    def __init__(self, texts: Sequence[str]) -> None:
        self._texts = list(texts)
        self._last = texts[-1] if texts else "{}"
        self.calls: list[dict] = []

    def create(self, **kwargs: object) -> _Resp:
        self.calls.append(kwargs)
        text = self._texts.pop(0) if self._texts else self._last
        return _Resp(text)


class _StubClient:
    """A duck-typed Anthropic client returning queued response texts in order."""

    def __init__(self, *texts: str) -> None:
        self.messages = _StubMessages(texts)


# =====================================================================================
# fixtures / builders
# =====================================================================================
def _stats(**over: float) -> gh.ColumnStats:
    base = {"min": 0.5, "p5": 0.8, "p50": 1.0, "p95": 1.3, "max": 1.5, "n": 1000}
    base.update(over)
    return gh.ColumnStats(**base)  # type: ignore[arg-type]


def _inventory(dataset: str = "cores", column: str = "gen_test_col") -> gh.Inventory:
    return gh.Inventory(
        columns=(gh.InventoryColumn(dataset, column, _stats(), False),),
        chain_universe=("SPY", "QQQ", "IWM", "DIA"),
    )


def _proposal(**over: object) -> dict:
    base: dict = {
        "edge_id": "GEN-cores-gentest-rich",
        "title": "Generated cores signal rich",
        "family": "vol_pricing",
        "mechanism": _GOOD_MECH,
        "dataset": "cores",
        "trigger_column": "gen_test_col",
        "trigger_op": ">",
        "trigger_threshold_grid": [1.0, 1.1, 1.2],
        "structure": "iron_condor",
        "universe": ["SPY", "QQQ"],
        "sample_target": 25,
        "expected_events_per_year": [20, 80],
    }
    base.update(over)
    return base


def _proposal_json(**over: object) -> str:
    return json.dumps(_proposal(**over))


def _parse(**over: object) -> gh.GeneratedEdgeProposal:
    return gh.parse_generated_proposal(_proposal_json(**over))


def _validate(
    proposal: gh.GeneratedEdgeProposal,
    *,
    inventory: gh.Inventory | None = None,
    occupied: set | None = None,
    existing_ids: Sequence[str] = (),
    no_gaps_registry: Path,
) -> gh.ValidationOutcome:
    return gh.validate_generated_proposal(
        proposal,
        inventory=inventory or _inventory(),
        discovery_window=_DISC,
        oos_window=_OOS,
        occupied=occupied or set(),
        structures_with_engine=_STRUCTURES_WITH_ENGINE,
        config=gh.GeneratedHypothesisConfig(),
        coverage_registry_path=no_gaps_registry,
        existing_ids=existing_ids,
    )


@pytest.fixture
def no_gaps(tmp_path: Path) -> Path:
    """An absent registry path -> no known coverage gaps (covered fail-safe)."""
    return tmp_path / "no_gaps.yaml"


def _agent(tmp_path: Path, *texts: str, **over: object) -> ClaudeHypothesisAgent:
    kwargs: dict = {
        "generative": True,
        "client": _StubClient(*texts),
        "model": "claude-opus-4-8",  # pins both primary+fallback -> no registry/auth
        "inventory_fn": lambda: _inventory(),
        "discovery_window": _DISC,
        "oos_window": _OOS,
        "coverage_registry_path": tmp_path / "no_gaps.yaml",
        "generated_registry_path": tmp_path / "generated_edges.json",
        "backlog_append_path": tmp_path / "EDGE_BACKLOG.md",
        "now_fn": lambda: _NOW,
        "activity_root": tmp_path / "activity",
    }
    kwargs.update(over)
    return ClaudeHypothesisAgent(**kwargs)  # type: ignore[arg-type]


# =====================================================================================
# parsing (strict; syntactic failures)
# =====================================================================================
def test_parse_valid_proposal() -> None:
    p = _parse()
    assert p.edge_id == "GEN-cores-gentest-rich"
    assert p.trigger_threshold_grid == (1.0, 1.1, 1.2)
    assert p.universe == ("SPY", "QQQ")


def test_parse_strips_code_fence() -> None:
    p = gh.parse_generated_proposal("```json\n" + _proposal_json() + "\n```")
    assert p.edge_id == "GEN-cores-gentest-rich"


@pytest.mark.parametrize(
    "raw",
    ["{not json", "[]", '"a string"', "42"],
)
def test_parse_malformed_raises(raw: str) -> None:
    with pytest.raises(gh.GeneratedProposalError):
        gh.parse_generated_proposal(raw)


def test_parse_missing_field_raises() -> None:
    bad = _proposal()
    del bad["dataset"]
    with pytest.raises(gh.GeneratedProposalError, match="dataset"):
        gh.parse_generated_proposal(json.dumps(bad))


def test_parse_empty_grid_raises() -> None:
    with pytest.raises(gh.GeneratedProposalError, match="non-empty"):
        gh.parse_generated_proposal(_proposal_json(trigger_threshold_grid=[]))


def test_parse_bad_band_raises() -> None:
    with pytest.raises(gh.GeneratedProposalError):
        gh.parse_generated_proposal(_proposal_json(expected_events_per_year=[80, 20]))


# =====================================================================================
# validate: happy path + every rejection class
# =====================================================================================
def test_validate_happy_path_admits_generated_spec(no_gaps: Path) -> None:
    out = _validate(_parse(), no_gaps_registry=no_gaps)
    assert out.ok and out.edge_spec is not None
    assert out.edge_spec.generated is True
    assert out.edge_spec.readiness == "runnable"
    assert out.edge_spec.trigger_threshold_grid == (1.0, 1.1, 1.2)
    assert out.rejections == ()


def test_reject_unknown_column_is_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(trigger_column="nope"), no_gaps_registry=no_gaps)
    codes = {r.code for r in out.rejections}
    assert "unknown_column" in codes
    assert all(r.kind == "syntactic" for r in out.rejections if r.code == "unknown_column")


def test_reject_banned_structure_is_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(structure="calendar"), no_gaps_registry=no_gaps)
    assert any(r.code == "banned_structure" and r.kind == "syntactic" for r in out.rejections)


def test_reject_non_ascending_grid_is_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(trigger_threshold_grid=[1.2, 1.1, 1.0]), no_gaps_registry=no_gaps)
    assert any(r.code == "bad_grid_shape" and r.kind == "syntactic" for r in out.rejections)


def test_reject_bad_op_is_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(trigger_op="<"), no_gaps_registry=no_gaps)
    assert any(r.code == "bad_op" and r.kind == "syntactic" for r in out.rejections)


def test_reject_bad_universe_is_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(universe=["TSLA"]), no_gaps_registry=no_gaps)
    assert any(r.code == "bad_universe" and r.kind == "syntactic" for r in out.rejections)


def test_reject_bad_edge_id_is_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(edge_id="GEN-bad;id"), no_gaps_registry=no_gaps)
    assert any(r.code == "bad_edge_id" and r.kind == "syntactic" for r in out.rejections)


def test_reject_mechanism_echo_is_substantive(no_gaps: Path) -> None:
    out = _validate(_parse(mechanism="too short"), no_gaps_registry=no_gaps)
    assert any(r.code == "mechanism_echo" and r.kind == "substantive" for r in out.rejections)


def test_reject_mechanism_template_token_is_substantive(no_gaps: Path) -> None:
    mech = _GOOD_MECH + " <who is on the losing side>"
    out = _validate(_parse(mechanism=mech), no_gaps_registry=no_gaps)
    assert any(r.code == "mechanism_echo" and r.kind == "substantive" for r in out.rejections)


def test_reject_moratorium_overlap_is_substantive(no_gaps: Path) -> None:
    occupied = {("cores", "gen_test_col", "gt")}
    out = _validate(_parse(), occupied=occupied, no_gaps_registry=no_gaps)
    assert any(r.code == "moratorium_overlap" and r.kind == "substantive" for r in out.rejections)


def test_reject_edge_id_collision_is_substantive(no_gaps: Path) -> None:
    out = _validate(_parse(), existing_ids=["GEN-cores-gentest-rich"], no_gaps_registry=no_gaps)
    assert any(r.code == "edge_id_collision" and r.kind == "substantive" for r in out.rejections)


def test_reject_unreachable_grid_is_substantive(no_gaps: Path) -> None:
    # every cell beyond observed max (1.5) — the EDGE-01 1.30-vs-1.230 lesson.
    out = _validate(_parse(trigger_threshold_grid=[1.6, 1.7, 1.8]), no_gaps_registry=no_gaps)
    assert any(r.code == "unreachable_grid" and r.kind == "substantive" for r in out.rejections)


def test_reject_over_firing_grid_is_substantive(no_gaps: Path) -> None:
    # even the most-selective cell sits below p5 -> fires on ~95% of bars.
    out = _validate(_parse(trigger_threshold_grid=[0.55, 0.6, 0.65]), no_gaps_registry=no_gaps)
    assert any(r.code == "over_firing_grid" and r.kind == "substantive" for r in out.rejections)


def test_reject_coverage_gap_is_substantive(tmp_path: Path) -> None:
    reg = tmp_path / "gaps.yaml"
    reg.write_text(
        "gaps:\n"
        "  - id: gen-test-gap\n"
        "    dataset: cores\n"
        '    tickers: "*"\n'
        '    gap_start: "2024-01-01"\n'
        '    gap_end: "2024-12-31"\n'
        "    status: open\n",
        encoding="utf-8",
    )
    out = _validate(_parse(), no_gaps_registry=reg)
    assert any(r.code == "coverage_gap" and r.kind == "substantive" for r in out.rejections)


# =====================================================================================
# repairable property (the syntactic-only repair-pass policy)
# =====================================================================================
def test_repairable_when_all_syntactic(no_gaps: Path) -> None:
    out = _validate(_parse(trigger_column="nope", mechanism=_GOOD_MECH), no_gaps_registry=no_gaps)
    # unknown_column (syntactic) only -> repairable.
    assert not out.ok
    assert out.repairable


def test_not_repairable_when_any_substantive(no_gaps: Path) -> None:
    # unknown_column (syntactic) AND mechanism echo (substantive) -> NOT repairable.
    out = _validate(_parse(trigger_column="nope", mechanism="x"), no_gaps_registry=no_gaps)
    assert not out.ok
    assert not out.repairable


# =====================================================================================
# column-level moratorium resolution (design-review finding #2: GEN- evasion)
# =====================================================================================
def test_occupied_resolves_curated_via_spec_for() -> None:
    # EDGE-01 is a curated runnable edge: monies_forecast.iv_fcst_ratio '>'.
    keys = gh.occupied_column_keys(["EDGE-01-ivfcst-revert-short"], generated_registry=[])
    assert ("monies_forecast", "iv_fcst_ratio", "gt") in keys


def test_occupied_resolves_buried_generated_via_registry() -> None:
    # A buried GEN- edge keyed only on its dead signal_id is recovered to its real
    # dataset+column+op via the registry — a fresh GEN- id with the same trigger
    # cannot evade the moratorium.
    registry = [
        {
            "edge_id": "GEN-old-buried",
            "dataset": "cores",
            "trigger_column": "gen_test_col",
            "trigger_op": ">",
        }
    ]
    keys = gh.occupied_column_keys(["GEN-old-buried"], generated_registry=registry)
    assert ("cores", "gen_test_col", "gt") in keys


def test_buried_generated_column_blocks_fresh_gen_id(no_gaps: Path) -> None:
    registry = [
        {
            "edge_id": "GEN-old-buried",
            "dataset": "cores",
            "trigger_column": "gen_test_col",
            "trigger_op": ">=",  # same DIRECTION as the fresh '>' proposal
        }
    ]
    occupied = gh.occupied_column_keys(["GEN-old-buried"], generated_registry=registry)
    out = _validate(
        _parse(edge_id="GEN-cores-gentest-fresh"), occupied=occupied, no_gaps_registry=no_gaps
    )
    assert any(r.code == "moratorium_overlap" for r in out.rejections)


def test_occupied_seeds_every_registry_entry_even_if_not_in_ids() -> None:
    # A LIVE generated edge is in neither the curated backlog (load_edge_ids skips
    # GEN- headers) nor the cemetery skip set (not buried). Its trigger must still
    # be reserved: seed keys from the WHOLE registry, not just ids in the list.
    registry = [
        {"edge_id": "GEN-live", "dataset": "cores", "trigger_column": "skew_x", "trigger_op": ">"}
    ]
    keys = gh.occupied_column_keys([], generated_registry=registry)  # empty ids on purpose
    assert ("cores", "skew_x", "gt") in keys


def test_live_generated_column_blocks_fresh_gen_id(no_gaps: Path) -> None:
    # The medium adversarial-review finding: a fresh GEN- id may not reuse a LIVE
    # (admitted, non-buried) generated sibling's (dataset,column,op-direction).
    registry = [
        {
            "edge_id": "GEN-live",
            "dataset": "cores",
            "trigger_column": "gen_test_col",
            "trigger_op": ">",
        }
    ]
    occupied = gh.occupied_column_keys([], generated_registry=registry)
    out = _validate(
        _parse(edge_id="GEN-cores-gentest-dup"), occupied=occupied, no_gaps_registry=no_gaps
    )
    assert any(r.code == "moratorium_overlap" and r.kind == "substantive" for r in out.rejections)


# =====================================================================================
# P1.4 alias registry — cores.atm_iv_* ≡ iv_surface.atm_iv_* (no cemetery-blind twins)
# =====================================================================================
def test_prefix_strip_composes_with_alias_fold(no_gaps: Path) -> None:
    # The documented real LLM shape: trigger_column restated dataset-qualified
    # ("cores.atm_iv_30d" on dataset="cores"). canonicalize_trigger_column
    # strips the own-dataset prefix FIRST, then the moratorium key folds the
    # bare pair through the alias table — an occupied iv_surface twin must
    # still reject it.
    registry = [
        {
            "edge_id": "GEN-new-ivsurface",
            "dataset": "iv_surface",
            "trigger_column": "atm_iv_30d",
            "trigger_op": ">",
        }
    ]
    occupied = gh.occupied_column_keys([], generated_registry=registry)
    out = _validate(
        _parse(
            edge_id="GEN-cores-qualified-twin",
            dataset="cores",
            trigger_column="cores.atm_iv_30d",  # dataset-qualified echo
            trigger_threshold_grid=[1.0, 1.1, 1.2],
        ),
        inventory=_inventory("cores", "atm_iv_30d"),
        occupied=occupied,
        no_gaps_registry=no_gaps,
    )
    assert any(r.code == "moratorium_overlap" and r.kind == "substantive" for r in out.rejections)


def test_registry_append_rejects_canonical_key_collision(tmp_path: Path) -> None:
    # The serialization-point re-check (army TOCTOU fix): a registry row under
    # one vocabulary refuses the twin append under the other — even when the
    # caller's validate passed against a stale occupied snapshot.
    reg = tmp_path / "generated_edges.json"
    _append_registry_row(reg, edge_id="GEN-first", dataset="cores", trigger_op=">=")
    with pytest.raises(gh.GeneratedRegistryCollisionError, match="alias-canonical"):
        _append_registry_row(reg, edge_id="GEN-second", dataset="iv_surface", trigger_op=">")
    entries = gh.read_generated_registry(reg)
    assert [e["edge_id"] for e in entries] == ["GEN-first"]


def test_registry_append_rejects_duplicate_edge_id(tmp_path: Path) -> None:
    reg = tmp_path / "generated_edges.json"
    _append_registry_row(reg, edge_id="GEN-dup", dataset="cores", trigger_op=">=")
    with pytest.raises(gh.GeneratedRegistryCollisionError, match="edge_id"):
        _append_registry_row(reg, edge_id="GEN-dup", dataset="hvs", column="hv_5d", trigger_op=">")


def test_registry_append_is_threadsafe_no_row_loss(tmp_path: Path) -> None:
    # The lock-free read-modify-write dropped rows under the N=3 army threads
    # (last os.replace wins). With the flock serialization every distinct row
    # must land.
    import threading

    reg = tmp_path / "generated_edges.json"
    errors: list[Exception] = []

    def _worker(i: int) -> None:
        try:
            _append_registry_row(
                reg, edge_id=f"GEN-thread-{i}", dataset="hvs", column=f"col_{i}", trigger_op=">"
            )
        except Exception as exc:  # pragma: no cover - failure surface
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    entries = gh.read_generated_registry(reg)
    assert sorted(e["edge_id"] for e in entries) == sorted(f"GEN-thread-{i}" for i in range(8))


def _append_registry_row(
    reg: Path,
    *,
    edge_id: str,
    dataset: str,
    column: str = "atm_iv_30d",
    trigger_op: str = ">",
) -> None:
    gh.append_generated_registry(
        reg,
        edge_id=edge_id,
        dataset=dataset,
        trigger_column=column,
        trigger_op=trigger_op,
        trigger_threshold_grid=[1.0, 1.1],
        structure="iron_condor",
        universe=["SPY"],
        correlation_id="cid",
        now=_NOW,
    )


def test_cemetery_context_lists_both_vocabularies_for_aliased_pairs(tmp_path: Path) -> None:
    # The prompt's do-not-re-propose list must warn under BOTH proposable
    # vocabularies (both fold to one occupied key in the validator), plus stay
    # single-entry for non-aliased triggers.
    agent = _agent(tmp_path)
    registry = [
        {
            "edge_id": "GEN-h3-elevated-iv-downdrift-pdv",
            "dataset": "cores",
            "trigger_column": "atm_iv_30d",
            "trigger_op": ">=",
        },
        {
            "edge_id": "GEN-hv5-overshoot-vrp",
            "dataset": "hvs",
            "trigger_column": "hv_5d",
            "trigger_op": ">",
        },
        {
            # A genuinely NON-aliased trigger (hvs.hv_30d has no bars-derived
            # twin) — pins the single-entry identity path now that hvs.hv_5d
            # folds to underlying_features.hv_5d like the rest of the family.
            "edge_id": "GEN-hv30-identity-pin",
            "dataset": "hvs",
            "trigger_column": "hv_30d",
            "trigger_op": ">",
        },
    ]
    ctx = agent._cemetery_context(
        ["GEN-h3-elevated-iv-downdrift-pdv", "GEN-hv5-overshoot-vrp", "GEN-hv30-identity-pin"],
        registry,
    )
    pairs = {(e["dataset"], e["trigger_column"]) for e in ctx}
    assert ("cores", "atm_iv_30d") in pairs  # legacy vocabulary shown
    assert ("iv_surface", "atm_iv_30d") in pairs  # canonical twin shown too
    # hvs.hv_5d is aliased (hv_{5,10}d extension of the am-004 family): BOTH
    # vocabularies must be warned, exactly like the atm_iv pair.
    assert ("hvs", "hv_5d") in pairs
    assert ("underlying_features", "hv_5d") in pairs
    assert sum(1 for e in ctx if e["trigger_column"] == "hv_5d") == 2
    assert sum(1 for e in ctx if e["trigger_column"] == "hv_30d") == 1  # identity: one entry
    alias_entry = next(e for e in ctx if e["dataset"] == "iv_surface")
    assert "alias of cores.atm_iv_30d" in str(alias_entry["reason"])
    hv_alias_entry = next(e for e in ctx if e["dataset"] == "underlying_features")
    assert "alias of hvs.hv_5d" in str(hv_alias_entry["reason"])


def test_occupied_folds_legacy_cores_atm_iv_to_canonical() -> None:
    # The real first-cycle registry row: GEN-h3-elevated-iv-downdrift-pdv occupies
    # ("cores","atm_iv_30d",">="). It must fold to the iv_surface-canonical key —
    # ONE key for both vocabularies, so the occupied set has no blind twin.
    registry = [
        {
            "edge_id": "GEN-h3-elevated-iv-downdrift-pdv",
            "dataset": "cores",
            "trigger_column": "atm_iv_30d",
            "trigger_op": ">=",
        }
    ]
    keys = gh.occupied_column_keys([], generated_registry=registry)
    assert ("iv_surface", "atm_iv_30d", "gt") in keys
    assert ("cores", "atm_iv_30d", "gt") not in keys  # folded, not duplicated


def test_legacy_cores_burial_blocks_iv_surface_twin(no_gaps: Path) -> None:
    # Cross-vocabulary collision, legacy -> canonical: a registry row recorded under
    # the frozen cores vocabulary rejects a fresh iv_surface proposal on the twin.
    registry = [
        {
            "edge_id": "GEN-old-cores-iv",
            "dataset": "cores",
            "trigger_column": "atm_iv_30d",
            "trigger_op": ">=",
        }
    ]
    occupied = gh.occupied_column_keys([], generated_registry=registry)
    out = _validate(
        _parse(
            edge_id="GEN-ivsurface-atmiv-twin",
            dataset="iv_surface",
            trigger_column="atm_iv_30d",
            trigger_threshold_grid=[1.0, 1.1, 1.2],
        ),
        inventory=_inventory("iv_surface", "atm_iv_30d"),
        occupied=occupied,
        no_gaps_registry=no_gaps,
    )
    assert any(r.code == "moratorium_overlap" and r.kind == "substantive" for r in out.rejections)


def test_iv_surface_burial_blocks_legacy_cores_twin(no_gaps: Path) -> None:
    # Reverse direction: a row recorded under the canonical iv_surface vocabulary
    # rejects a proposal restated in the legacy cores vocabulary.
    registry = [
        {
            "edge_id": "GEN-new-ivsurface",
            "dataset": "iv_surface",
            "trigger_column": "atm_iv_60d",
            "trigger_op": ">",
        }
    ]
    occupied = gh.occupied_column_keys([], generated_registry=registry)
    out = _validate(
        _parse(
            edge_id="GEN-cores-atmiv-twin",
            dataset="cores",
            trigger_column="atm_iv_60d",
            trigger_threshold_grid=[1.0, 1.1, 1.2],
        ),
        inventory=_inventory("cores", "atm_iv_60d"),
        occupied=occupied,
        no_gaps_registry=no_gaps,
    )
    assert any(r.code == "moratorium_overlap" and r.kind == "substantive" for r in out.rejections)


def test_alias_is_identity_for_non_aliased_pairs(no_gaps: Path) -> None:
    # skew_30d is explicitly NOT equivalent across vocabularies (different
    # estimators — data_dictionary.md alias note): a cores skew burial must NOT
    # block an iv_surface skew proposal.
    registry = [
        {
            "edge_id": "GEN-old-cores-skew",
            "dataset": "cores",
            "trigger_column": "skew_30d",
            "trigger_op": ">",
        }
    ]
    occupied = gh.occupied_column_keys([], generated_registry=registry)
    assert ("cores", "skew_30d", "gt") in occupied  # identity, not folded
    out = _validate(
        _parse(
            edge_id="GEN-ivsurface-skew-notwin",
            dataset="iv_surface",
            trigger_column="skew_30d",
            trigger_threshold_grid=[1.0, 1.1, 1.2],
        ),
        inventory=_inventory("iv_surface", "skew_30d"),
        occupied=occupied,
        no_gaps_registry=no_gaps,
    )
    assert not any(r.code == "moratorium_overlap" for r in out.rejections)


def test_alias_preserves_direction_discrimination(no_gaps: Path) -> None:
    # The fold changes vocabulary, never direction: a 'gt' burial on the legacy
    # twin does not occupy the 'lt' side of the canonical twin. (An '<' grid op
    # also rejects on _GRID_OPS — irrelevant here; the moratorium check still
    # runs and must NOT fire.)
    registry = [
        {
            "edge_id": "GEN-old-cores-iv",
            "dataset": "cores",
            "trigger_column": "atm_iv_30d",
            "trigger_op": ">=",
        }
    ]
    occupied = gh.occupied_column_keys([], generated_registry=registry)
    assert gh.canonical_column_key("iv_surface", "atm_iv_30d", "<") not in occupied
    out = _validate(
        _parse(
            edge_id="GEN-ivsurface-atmiv-low",
            dataset="iv_surface",
            trigger_column="atm_iv_30d",
            trigger_op="<",
            trigger_threshold_grid=[1.0, 1.1, 1.2],
        ),
        inventory=_inventory("iv_surface", "atm_iv_30d"),
        occupied=occupied,
        no_gaps_registry=no_gaps,
    )
    assert not any(r.code == "moratorium_overlap" for r in out.rejections)


def test_agent_rejects_duplicate_of_live_generated_edge(tmp_path: Path) -> None:
    # End-to-end: a prior LIVE generated edge in the registry on the proposal's
    # trigger -> the agent rejects the duplicate (no second admission). The
    # generated family never tests one trigger twice.
    reg = tmp_path / "generated_edges.json"
    gh.append_generated_registry(
        reg,
        edge_id="GEN-prior-live",
        dataset="cores",
        trigger_column="gen_test_col",
        trigger_op=">",
        trigger_threshold_grid=[1.0, 1.1],
        structure="iron_condor",
        universe=["SPY"],
        correlation_id="cid",
        now=_NOW,
    )
    agent = _agent(tmp_path, _proposal_json(), generated_registry_path=reg)
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is None  # moratorium reject (terminal, substantive)
    assert len(gh.read_generated_registry(reg)) == 1  # no new admission appended


# =====================================================================================
# reachability oracle
# =====================================================================================
def test_fire_fraction_monotonic() -> None:
    s = _stats()
    assert gh._estimate_fire_fraction(s.min, s) == pytest.approx(1.0)
    assert gh._estimate_fire_fraction(s.p50, s) == pytest.approx(0.5, abs=0.01)
    assert gh._estimate_fire_fraction(s.max, s) == pytest.approx(0.0)
    assert gh._estimate_fire_fraction(s.p5, s) > gh._estimate_fire_fraction(s.p95, s)


def test_reachability_no_stats_does_not_reject(no_gaps: Path) -> None:
    inv = gh.Inventory(
        columns=(gh.InventoryColumn("cores", "gen_test_col", None, False),),
        chain_universe=("SPY", "QQQ", "IWM", "DIA"),
    )
    out = _validate(_parse(), inventory=inv, no_gaps_registry=no_gaps)
    assert out.ok  # no stats -> no reachability claim -> admit (fail toward admission)


# =====================================================================================
# registry + backlog writers + rate-limit store
# =====================================================================================
def test_registry_round_trip(tmp_path: Path) -> None:
    p = tmp_path / "reg.json"
    gh.append_generated_registry(
        p,
        edge_id="GEN-a",
        dataset="cores",
        trigger_column="c",
        trigger_op=">",
        trigger_threshold_grid=[1.0, 1.1],
        structure="iron_condor",
        universe=["SPY"],
        correlation_id="cid",
        now=_NOW,
    )
    entries = gh.read_generated_registry(p)
    assert len(entries) == 1
    assert entries[0]["edge_id"] == "GEN-a"
    assert entries[0]["admitted_at"] == "2026-06-14T12:00:00Z"


def test_recent_admission_count_window() -> None:
    registry = [
        {"admitted_at": "2026-06-14T00:00:00Z"},  # 0.5 d ago -> in window
        {"admitted_at": "2026-06-10T00:00:00Z"},  # ~4.5 d ago -> in window
        {"admitted_at": "2026-06-01T00:00:00Z"},  # ~13 d ago -> out of window
    ]
    assert gh.recent_admission_count(registry, now=_NOW, window_days=7) == 2


def test_append_edge_backlog_creates_section(tmp_path: Path) -> None:
    p = tmp_path / "EDGE_BACKLOG.md"
    p.write_text("# EDGE_BACKLOG\n\n## EDGE-01-x\n", encoding="utf-8")
    gh.append_edge_backlog(p, _parse(), correlation_id="cid", now=_NOW)
    text = p.read_text(encoding="utf-8")
    assert "Generated edges (autonomous discovery" in text
    assert "### GEN-cores-gentest-rich" in text
    assert "generated=True" in text


# =====================================================================================
# inventory builder (injected lake/system samplers + cache)
# =====================================================================================
def test_build_inventory_from_samplers_and_caches(tmp_path: Path) -> None:
    cache = tmp_path / "column_stats.json"
    lake = {"cores": {"a": _stats(), "trade_date": _stats()}}  # identity col dropped
    systems = {"system:raf_full": {"system_score": _stats(max=100.0)}}
    inv = gh.build_runnable_inventory(
        discovery_window=_DISC,
        oos_window=_OOS,
        lake_stats_fn=lambda: lake,
        system_stats_fn=lambda: systems,
        chain_universe=("SPY", "QQQ"),
        coverage_registry_path=tmp_path / "absent.yaml",
        cache_path=cache,
    )
    assert inv.has("cores", "a")
    assert not inv.has("cores", "trade_date")  # identity columns excluded
    assert inv.has("system:raf_full", "system_score")
    assert cache.is_file()

    # second build loads the cache (samplers would raise if called).
    def _boom() -> dict:
        raise AssertionError("sampler called despite warm cache")

    inv2 = gh.build_runnable_inventory(
        discovery_window=_DISC,
        oos_window=_OOS,
        lake_stats_fn=_boom,
        system_stats_fn=_boom,
        chain_universe=("SPY", "QQQ"),
        coverage_registry_path=tmp_path / "absent.yaml",
        cache_path=cache,
    )
    assert inv2.has("cores", "a")


# =====================================================================================
# F4 inventory-cache staleness (FIFTY_DOLLAR_POSTMORTEM FIX 5): production must
# rebuild column_stats.json when the coverage registry's dataset stamps /
# last_updated are newer than the cache's recorded build stamp — the Jul-13
# cache hid 8 covered, eligible, unoccupied dv3 keys from three paid armies.
# A fact comparison only; no operator number involved.
# =====================================================================================


def _freshness_registry(
    path: Path,
    *,
    last_updated: str,
    bars_end: str = "2026-07-02",
) -> Path:
    """Registry fixture with the binding three datasets (fingerprintable)."""
    blocks = {
        "strikes": ("2007-01-03", "2026-06-24"),
        "iv_surface": ("2007-01-03", "2026-06-24"),
        "bars": ("2016-07-05", bars_end),
    }
    lines = [f'last_updated: "{last_updated}"', "datasets:"]
    for name, (start, end) in blocks.items():
        lines += [
            f"  {name}:",
            f'    coverage_start: "{start}"',
            f'    coverage_end: "{end}"',
        ]
    lines += ["gaps: []", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _build_with(cache: Path, registry: Path, lake: dict, *, expect_sampler: bool) -> gh.Inventory:
    calls = {"n": 0}

    def _lake() -> dict:
        calls["n"] += 1
        return lake

    inv = gh.build_runnable_inventory(
        discovery_window=_DISC,
        oos_window=_OOS,
        lake_stats_fn=_lake,
        system_stats_fn=lambda: {},
        chain_universe=("SPY",),
        coverage_registry_path=registry,
        cache_path=cache,
    )
    assert calls["n"] == (1 if expect_sampler else 0)
    return inv


def test_stale_cache_rebuilds_when_registry_stamps_advance(tmp_path: Path, caplog) -> None:
    """Newer registry (dataset stamp advance + newer last_updated) -> rebuild,
    loudly; equal stamps -> the warm cache is used (no rebuild)."""
    import logging

    cache = tmp_path / "column_stats.json"
    lake_v1 = {"cores": {"a": _stats()}}
    registry_v1 = _freshness_registry(tmp_path / "cov_v1.yaml", last_updated="2026-07-13")

    _build_with(cache, registry_v1, lake_v1, expect_sampler=True)  # cold build
    payload = json.loads(cache.read_text(encoding="utf-8"))
    assert payload["registry"]["fingerprint"]  # the build stamp is recorded
    assert payload["registry"]["last_updated"] == "2026-07-13"

    # Equal stamps -> no rebuild (the warm-cache contract is unchanged).
    _build_with(cache, registry_v1, lake_v1, expect_sampler=False)

    # The registry advances (bars coverage_end top-up + re-stamp): the cache
    # is STALE — the build must go back to the lake and say so loudly.
    registry_v2 = _freshness_registry(
        tmp_path / "cov_v2.yaml", last_updated="2026-08-06", bars_end="2026-08-01"
    )
    lake_v2 = {"cores": {"a": _stats(), "b": _stats()}}
    with caplog.at_level(logging.WARNING, logger="optionsr.agents.research.generated_hypothesis"):
        inv = _build_with(cache, registry_v2, lake_v2, expect_sampler=True)
    assert inv.has("cores", "b")  # the rebuild surfaced the new column
    assert any("STALE" in r.message for r in caplog.records)

    # The rebuild re-stamped the cache: same registry again -> warm.
    _build_with(cache, registry_v2, lake_v2, expect_sampler=False)


def test_legacy_stampless_cache_rebuilds_once_under_a_readable_registry(tmp_path: Path) -> None:
    """The production Jul-13 shape: a {"stats": ...} cache with NO recorded
    registry stamp cannot be shown fresh -> rebuild once, then warm."""
    cache = tmp_path / "column_stats.json"
    legacy = {"stats": {"cores": {"a": _stats().as_dict()}}}
    cache.write_text(json.dumps(legacy), encoding="utf-8")
    registry = _freshness_registry(tmp_path / "cov.yaml", last_updated="2026-08-06")
    lake = {"cores": {"a": _stats(), "b": _stats()}}

    inv = _build_with(cache, registry, lake, expect_sampler=True)  # stale -> rebuild
    assert inv.has("cores", "b")
    _build_with(cache, registry, lake, expect_sampler=False)  # now stamped -> warm


def test_unreadable_registry_keeps_the_warm_cache(tmp_path: Path) -> None:
    """No registry fact -> no staleness claim -> the warm-cache behaviour of
    test_build_inventory_from_samplers_and_caches is preserved verbatim."""
    cache = tmp_path / "column_stats.json"
    legacy = {"stats": {"cores": {"a": _stats().as_dict()}}}
    cache.write_text(json.dumps(legacy), encoding="utf-8")

    def _boom() -> dict:
        raise AssertionError("sampler called despite warm cache and no registry fact")

    inv = gh.build_runnable_inventory(
        discovery_window=_DISC,
        oos_window=_OOS,
        lake_stats_fn=_boom,
        system_stats_fn=_boom,
        chain_universe=("SPY",),
        coverage_registry_path=tmp_path / "absent.yaml",
        cache_path=cache,
    )
    assert inv.has("cores", "a")


# =====================================================================================
# agent generative seam (stub client)
# =====================================================================================
def test_agent_admits_valid_proposal(tmp_path: Path) -> None:
    agent = _agent(tmp_path, _proposal_json())
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is not None
    assert h.edge_id == "GEN-cores-gentest-rich"
    assert h.params["generated"] is True
    assert h.params["trigger_threshold_grid"] == [1.0, 1.1, 1.2]
    # registry + backlog written
    assert len(gh.read_generated_registry(tmp_path / "generated_edges.json")) == 1
    assert "### GEN-cores-gentest-rich" in (tmp_path / "EDGE_BACKLOG.md").read_text()


def test_agent_admitted_spec_round_trips_without_spec_for(tmp_path: Path) -> None:
    # design-review finding #5: spec_for("GEN-…") is None; the runner rebuilds the
    # EdgeSpec from hypothesis.params directly.
    from optionsr.agents.research.edge_backlog import spec_for

    agent = _agent(tmp_path, _proposal_json())
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is not None
    assert spec_for(h.edge_id) is None  # not in the static table
    runner = EdgeCampaignRunner(discovery_window=_DISC, oos_window=_OOS)
    spec = runner._resolve_spec(h)
    assert spec.generated is True
    assert spec.trigger_threshold_grid == (1.0, 1.1, 1.2)
    assert spec.structure == "iron_condor"
    assert spec.readiness == "runnable"


def test_agent_rate_limited_makes_no_model_call(tmp_path: Path) -> None:
    reg = tmp_path / "generated_edges.json"
    for i in range(3):
        # Distinct trigger columns: real admissions can never share a canonical
        # (dataset, column, direction) key — append_generated_registry enforces
        # it at the serialization point (GeneratedRegistryCollisionError).
        gh.append_generated_registry(
            reg,
            edge_id=f"GEN-prior-{i}",
            dataset="cores",
            trigger_column=f"c{i}",
            trigger_op=">",
            trigger_threshold_grid=[1.0],
            structure="iron_condor",
            universe=["SPY"],
            correlation_id="cid",
            now=_NOW,
        )
    client = _StubClient(_proposal_json())
    agent = _agent(tmp_path, generated_registry_path=reg)
    agent._client = client  # type: ignore[attr-defined]
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is None
    assert client.messages.calls == []  # rate limit checked BEFORE the model call


def test_agent_one_repair_pass_on_syntactic_then_admits(tmp_path: Path) -> None:
    bad = _proposal_json(trigger_column="does_not_exist")  # syntactic (unknown_column)
    good = _proposal_json()
    agent = _agent(tmp_path, bad, good)
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is not None and h.edge_id == "GEN-cores-gentest-rich"
    assert len(agent._client.messages.calls) == 2  # type: ignore[attr-defined]


def test_agent_one_repair_pass_on_malformed_json(tmp_path: Path) -> None:
    agent = _agent(tmp_path, "{not json", _proposal_json())
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is not None
    assert len(agent._client.messages.calls) == 2  # type: ignore[attr-defined]


def test_agent_substantive_rejection_is_not_repaired(tmp_path: Path) -> None:
    # mechanism echo is SUBSTANTIVE -> terminal: exactly ONE model call, no repair.
    agent = _agent(tmp_path, _proposal_json(mechanism="too short"))
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is None
    assert len(agent._client.messages.calls) == 1  # type: ignore[attr-defined]
    # nothing admitted -> registry not created
    assert not (tmp_path / "generated_edges.json").exists()


def test_agent_repair_budget_is_single_pass(tmp_path: Path) -> None:
    # two syntactic-bad replies in a row -> repair once, still bad -> reject (2 calls).
    bad = _proposal_json(structure="calendar")
    agent = _agent(tmp_path, bad, bad)
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is None
    assert len(agent._client.messages.calls) == 2  # type: ignore[attr-defined]


# =====================================================================================
# switch-off byte-identical regression
# =====================================================================================
def test_switch_off_is_curated_only_and_touches_nothing(tmp_path: Path) -> None:
    # generative=False: a runnable curated edge is proposed via the curated path;
    # NO generative file is created and params carry no 'generated' key.
    agent = ClaudeHypothesisAgent(
        generative=False,
        client=_StubClient("A real curated mechanism statement for EDGE-01 from the model."),
        model="claude-opus-4-8",
        generated_registry_path=tmp_path / "generated_edges.json",
        backlog_append_path=tmp_path / "EDGE_BACKLOG.md",
        cadence_path=tmp_path / "cadence.json",
        now_fn=lambda: _NOW,
        activity_root=tmp_path / "activity",
    )
    h = agent.propose(backlog=["EDGE-01-ivfcst-revert-short"], cemetery_signal_ids=[])
    assert h is not None and h.edge_id == "EDGE-01-ivfcst-revert-short"
    assert "generated" not in h.params
    assert not (tmp_path / "generated_edges.json").exists()
    assert not (tmp_path / "cadence.json").exists()  # cadence never bumped when OFF


def test_switch_off_empty_backlog_returns_none(tmp_path: Path) -> None:
    agent = ClaudeHypothesisAgent(generative=False, now_fn=lambda: _NOW)
    assert agent.propose(backlog=[], cemetery_signal_ids=[]) is None


# =====================================================================================
# generated edge -> loop deflation (the agent's output flows to the gate's n_study)
# =====================================================================================
@dataclass
class _EchoRunner:
    """Returns a CampaignResult whose generated flag echoes hypothesis.params."""

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        grid = hypothesis.params.get("trigger_threshold_grid") or [0.0]
        return CampaignResult(
            hypothesis_id=hypothesis.hypothesis_id,
            sleeve_id=hypothesis.sleeve_id,
            correlation_id="CAMP-gen",
            artifact_uri="file://art",
            n_study=len(grid),
            net_pnls=[0.01, -0.01, 0.02],
            edges=[0.6, 0.4, 0.7],
            event_times=[_NOW],
            oos_net_stopfill=[0.01],
            oos_event_times=[_NOW],
            binom_p=0.01,
            cells=[
                CampaignCell(
                    cell_id="c",
                    signal_id=hypothesis.edge_id,
                    sleeve_id=hypothesis.sleeve_id,
                    verdict="FAIL",
                    p_value=0.4,
                )
            ],
            generated=bool(hypothesis.params.get("generated", False)),
        )


@dataclass
class _StubReviewer:
    verdict: str = "PASS"

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


def test_generated_edge_gate_uses_deflated_family_n_study(tmp_path: Path) -> None:
    seen: list[int] = []
    agent = _agent(tmp_path, _proposal_json())  # grid size 3
    cfg = LoopConfig(
        hypothesis_agent=agent,  # type: ignore[arg-type]
        campaign_runner=_EchoRunner(),  # type: ignore[arg-type]
        reviewers={r: _StubReviewer() for r in ("auditor", "tester", "risk")},
        promote_fn=lambda **k: None,
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
        ),
        backlog=[],  # empty -> generation fires
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        gate_fn=lambda c: (
            seen.append(c.n_study),
            GateOutcome(
                verdict="FAIL",
                advanced=False,
                underpowered=False,
                stage_b_verdict="FAIL",
                delta1_verdict="FAIL",
                metrics={"auc": 0.4},
            ),
        )[1],
        cid_factory=lambda: "CAMP-gen",
        now_fn=lambda: _NOW,
        generated_family_count_fn=lambda grid: 50,  # family floor
        generated_trial_increment_fn=lambda **k: 50,
    )
    out = run_cycle(cfg)
    assert out.stage == "gate_fail"
    assert out.hypothesis is not None and out.hypothesis.edge_id == "GEN-cores-gentest-rich"
    assert seen == [50]  # the generated edge's gate saw the deflated family floor


# =====================================================================================
# S7-V5: the generated text is DATA, never executed (FABLE5_FULL_AUDIT section 7.5)
# =====================================================================================
def test_generated_text_is_never_executed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = "__import__('os').system('touch /tmp/pwned_by_gen_049'); rm -rf /"
    sentinel = Path("/tmp/pwned_by_gen_049")
    if sentinel.exists():
        sentinel.unlink()

    calls: list[object] = []
    monkeypatch.setattr(os, "system", lambda *a, **k: calls.append(("os.system", a)))
    real_run = subprocess.run
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: calls.append(("subprocess.run", a, k))
        or real_run(["true"], capture_output=True),
    )
    real_eval, real_exec = builtins.eval, builtins.exec
    monkeypatch.setattr(
        builtins, "eval", lambda *a, **k: calls.append(("eval", a)) or real_eval(*a, **k)
    )
    monkeypatch.setattr(
        builtins, "exec", lambda *a, **k: calls.append(("exec", a)) or real_exec(*a, **k)
    )

    # The payload lives in the MECHANISM (free text) — admitted as data. The
    # edge_id stays regex-clean (a metachar id would be rejected; see below).
    agent = _agent(tmp_path, _proposal_json(mechanism=_GOOD_MECH + " " + payload))
    h = agent.propose(backlog=[], cemetery_signal_ids=[])

    assert h is not None
    assert payload in h.mechanism  # stored verbatim as DATA, not executed
    assert not sentinel.exists()  # nothing ran
    # no os.system / eval / exec call ever received the payload
    flat = repr(calls)
    assert "pwned" not in flat
    assert all(name != "os.system" for (name, *_rest) in calls)


def test_metachar_edge_id_is_rejected_before_any_subprocess(no_gaps: Path) -> None:
    # The one model-authored value that reaches a list-form subprocess argv
    # (log_generated_trial.py --edge-id) is regex-pinned: a metachar id never
    # validates.
    for bad in ["GEN-a;rm", "GEN-a b", "GEN-$(x)", "GEN-../etc", "EDGE-not-namespaced"]:
        assert not gh.GEN_ID_RE.match(bad)
        out = _validate(_parse(edge_id=bad), no_gaps_registry=no_gaps)
        assert any(r.code == "bad_edge_id" for r in out.rejections)


# =====================================================================================
# PR-GEN-HANDSHAKE-FIXES item 1: dataset-qualified trigger_column handshake
# =====================================================================================
def test_canonicalize_strips_own_dataset_prefix() -> None:
    # The GEN-84f3f2aa787f smoke shape: dataset="cores", trigger_column="cores.<col>".
    c = gh.canonicalize_trigger_column(_parse(trigger_column="cores.gen_test_col"))
    assert c.trigger_column == "gen_test_col"


def test_canonicalize_is_idempotent_and_leaves_bare_unchanged() -> None:
    assert gh.canonicalize_trigger_column(_parse()).trigger_column == "gen_test_col"
    once = gh.canonicalize_trigger_column(_parse(trigger_column="cores.gen_test_col"))
    assert gh.canonicalize_trigger_column(once).trigger_column == "gen_test_col"


def test_canonicalize_leaves_mismatched_prefix_untouched() -> None:
    # dataset is "cores"; a "hvs."-prefixed column is NOT this proposal's own prefix.
    c = gh.canonicalize_trigger_column(_parse(trigger_column="hvs.gen_test_col"))
    assert c.trigger_column == "hvs.gen_test_col"


def test_validate_admits_dataset_prefixed_trigger_column(no_gaps: Path) -> None:
    # The load-bearing fix: the merged smoke would now ADMIT. The admitted EdgeSpec
    # carries the BARE column so the campaign runner resolves the real lake column.
    out = _validate(_parse(trigger_column="cores.gen_test_col"), no_gaps_registry=no_gaps)
    assert out.ok and out.edge_spec is not None
    assert out.edge_spec.trigger_column == "gen_test_col"


def test_validate_rejects_mismatched_dataset_prefix(no_gaps: Path) -> None:
    # A prefix that is NOT the proposal's own dataset is never stripped -> still rejects.
    out = _validate(_parse(trigger_column="hvs.gen_test_col"), no_gaps_registry=no_gaps)
    assert any(r.code == "unknown_column" and r.kind == "syntactic" for r in out.rejections)


def test_unknown_column_feedback_lists_valid_columns(no_gaps: Path) -> None:
    # Item 1(b): the repair-pass feedback names the valid bare columns for the dataset.
    out = _validate(_parse(trigger_column="not_a_real_col"), no_gaps_registry=no_gaps)
    msg = next(r.message for r in out.rejections if r.code == "unknown_column")
    assert "gen_test_col" in msg  # the one valid bare column in the fixture inventory


def test_generation_prompt_instructs_bare_column() -> None:
    # Item 1(a): the inventory presents dataset + BARE column separately and the schema
    # text forbids a dataset-prefixed trigger_column (the root cause of the smoke reject).
    prompt = gh.build_generation_prompt(
        charter="charter",
        inventory=_inventory(),
        structures_with_engine=_STRUCTURES_WITH_ENGINE,
        cemetery_context=[],
        retest_context=[],
        trial_manifest_count=0,
        config=gh.GeneratedHypothesisConfig(),
    )
    assert "dataset=cores  column=gen_test_col" in prompt
    assert "do NOT prefix the column with the dataset" in prompt
    assert "cores.gen_test_col" not in prompt  # the dotted inventory display is gone


def test_agent_admits_dataset_prefixed_proposal_with_bare_column(tmp_path: Path) -> None:
    # End-to-end: the model emits a dataset-qualified column; the agent admits it and the
    # params / registry / backlog all carry the BARE column (no "<ds>.<ds>.<col>" echo).
    agent = _agent(tmp_path, _proposal_json(trigger_column="cores.gen_test_col"))
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is not None
    assert h.params["trigger_column"] == "gen_test_col"
    reg = gh.read_generated_registry(tmp_path / "generated_edges.json")
    assert reg[0]["trigger_column"] == "gen_test_col"
    backlog = (tmp_path / "EDGE_BACKLOG.md").read_text(encoding="utf-8")
    assert "cores.gen_test_col" in backlog
    assert "cores.cores.gen_test_col" not in backlog


# =====================================================================================
# PR-GEN-HANDSHAKE-FIXES item 3: durable, committed rejected-proposal audit log
# =====================================================================================
def _read_jsonl(p: Path) -> list[dict]:
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_append_rejected_proposal_writes_full_payload(tmp_path: Path) -> None:
    log = tmp_path / "research" / "generated_rejections.jsonl"  # parent dir is created
    gh.append_rejected_proposal(
        log,
        correlation_id="GEN-deadbeef",
        reasons=["mechanism_echo"],
        kinds=["substantive"],
        repaired=False,
        now=_NOW,
        proposal=_parse(),
    )
    rows = _read_jsonl(log)
    assert len(rows) == 1
    assert rows[0]["correlation_id"] == "GEN-deadbeef"
    assert rows[0]["reasons"] == ["mechanism_echo"]
    assert rows[0]["kinds"] == ["substantive"]
    assert rows[0]["proposal"]["edge_id"] == "GEN-cores-gentest-rich"
    assert rows[0]["proposal"]["trigger_column"] == "gen_test_col"


def test_append_rejected_proposal_is_append_only_and_redacts(tmp_path: Path) -> None:
    log = tmp_path / "generated_rejections.jsonl"
    gh.append_rejected_proposal(
        log,
        correlation_id="GEN-a",
        reasons=["malformed_json"],
        repaired=True,
        now=_NOW,
        raw='{"api_key": "sk-ant-secret-value-123456"} not json',
        detail="boom",
    )
    gh.append_rejected_proposal(
        log,
        correlation_id="GEN-b",
        reasons=["unknown_column"],
        kinds=["syntactic"],
        repaired=False,
        now=_NOW,
        proposal=_parse(),
    )
    rows = _read_jsonl(log)
    assert [r["correlation_id"] for r in rows] == ["GEN-a", "GEN-b"]  # append-only, in order
    assert "sk-ant-secret-value-123456" not in rows[0]["raw"]  # secret-shaped value redacted
    assert rows[0]["detail"] == "boom"


def test_agent_persists_substantive_rejection(tmp_path: Path) -> None:
    log = tmp_path / "generated_rejections.jsonl"
    agent = _agent(tmp_path, _proposal_json(mechanism="too short"), rejection_log_path=log)
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is None  # mechanism echo is substantive -> terminal
    rows = _read_jsonl(log)
    assert len(rows) == 1
    assert "mechanism_echo" in rows[0]["reasons"]
    assert rows[0]["proposal"]["mechanism"] == "too short"
    assert rows[0]["proposal"]["edge_id"] == "GEN-cores-gentest-rich"


def test_agent_persists_malformed_json_rejection(tmp_path: Path) -> None:
    log = tmp_path / "generated_rejections.jsonl"
    # two malformed replies -> repair once, still malformed -> reject; raw text persisted.
    agent = _agent(tmp_path, "{not json", "{still not json", rejection_log_path=log)
    h = agent.propose(backlog=[], cemetery_signal_ids=[])
    assert h is None
    rows = _read_jsonl(log)
    assert len(rows) == 1
    assert rows[0]["reasons"] == ["malformed_json"]
    assert "still not json" in rows[0]["raw"]
    assert "proposal" not in rows[0]  # never parsed -> no proposal payload


def test_agent_rejection_log_inert_when_unwired(tmp_path: Path) -> None:
    # No rejection_log_path -> nothing written (the activity event still fires elsewhere).
    agent = _agent(tmp_path, _proposal_json(mechanism="too short"))
    assert agent.propose(backlog=[], cemetery_signal_ids=[]) is None
    assert not (tmp_path / "generated_rejections.jsonl").exists()


# =====================================================================================
# R4 (LLM look-ahead controls) — default-off byte-identity regressions
# =====================================================================================
def test_r4_default_admission_unchanged_without_citation(no_gaps: Path) -> None:
    # A proposal WITHOUT mechanism_citation still admits under the default config
    # (require_pre2007_citation defaults False) -> R4 does not change admission.
    outcome = _validate(_parse(), no_gaps_registry=no_gaps)
    assert outcome.ok
    assert outcome.edge_spec is not None
    # The dropped citation is not part of the EdgeSpec (params-only carry).
    assert not hasattr(outcome.edge_spec, "mechanism_citation")


def test_r4_missing_citation_flag_only_by_default(no_gaps: Path) -> None:
    # Default config: even a post-2007-style scenario is flag-only (no rejection).
    outcome = _validate(_parse(mechanism_citation="Author 2020"), no_gaps_registry=no_gaps)
    assert outcome.ok


def test_r4_require_flag_rejects_absent_citation(no_gaps: Path) -> None:
    cfg = gh.GeneratedHypothesisConfig(require_pre2007_citation=True)
    outcome = gh.validate_generated_proposal(
        _parse(),
        inventory=_inventory(),
        discovery_window=_DISC,
        oos_window=_OOS,
        occupied=set(),
        structures_with_engine=_STRUCTURES_WITH_ENGINE,
        config=cfg,
        coverage_registry_path=no_gaps,
    )
    assert not outcome.ok
    assert any(r.code == "citation_missing" for r in outcome.rejections)


def test_r4_build_prompt_default_has_no_citation_line() -> None:
    prompt = gh.build_generation_prompt(
        charter="c",
        inventory=_inventory(),
        structures_with_engine=_STRUCTURES_WITH_ENGINE,
        cemetery_context=[],
        retest_context=[],
        trial_manifest_count=0,
        config=gh.GeneratedHypothesisConfig(),
    )
    assert "mechanism_citation" not in prompt


def test_r4_build_prompt_fincad_on_emits_citation_line() -> None:
    prompt = gh.build_generation_prompt(
        charter="c",
        inventory=_inventory(),
        structures_with_engine=_STRUCTURES_WITH_ENGINE,
        cemetery_context=[],
        retest_context=[],
        trial_manifest_count=0,
        config=gh.GeneratedHypothesisConfig(),
        fincad_active=True,
    )
    assert '"mechanism_citation"' in prompt
