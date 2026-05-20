"""PR-P.1.1 spec.yaml ``state_map`` + ``crisis_rule`` shape assertions.

The mapping is treated as Quants-internal model configuration (Quants
allow-list, LOCK-001) rather than a new cross-group interface, so no new
LOCK file backs these tests.  They DO enforce the structural invariants
the runtime node (PR-P.2) relies on:

* ``state_map`` is a bijection on the four non-crisis labels.
* ``"crisis"`` is NOT assignable in v0.1.0 — the v0.1.0 runtime must
  never emit it.
* ``crisis_rule`` is deferred to v0.2.0 via ``reserved_for_v0_2_0: true``.
* ``LOCK-003`` (the RegimeState v1.0.0 ``regime_label`` Literal) is
  consistent with the state_map values.

Validation path is HMM-likelihood + LightGBM-AUC + agreement per
LOCK-006 — this test file deliberately does NOT call the four-metric
ship rule (regime is a classifier, not a strategy).
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import yaml

SPEC_PATH: Final[Path] = (
    Path(__file__).resolve().parents[3] / "src" / "optionsr" / "sleeves" / "_regime" / "spec.yaml"
)

# LOCK-003 RegimeState v1.0.0 ``regime_label`` Literal — kept here as a
# local copy so this test file does not import the strict-typed contracts
# module just to read its Literal (which would pull mypy --strict into the
# test path).  If LOCK-003 changes the Literal, this constant must change
# in lockstep + a new LOCK-NN.md must be authored.
REGIME_LABELS: Final[frozenset[str]] = frozenset(
    {"trend_up", "trend_down", "chop", "high_vol", "crisis"}
)
NON_CRISIS_LABELS: Final[frozenset[str]] = REGIME_LABELS - {"crisis"}


def _load_spec() -> dict[str, object]:
    return yaml.safe_load(SPEC_PATH.read_text())


def test_spec_yaml_parses() -> None:
    """spec.yaml must be valid YAML and carry the PR-P.1.1 blocks."""
    spec = _load_spec()
    assert "state_map" in spec, "PR-P.1.1: spec.yaml must declare state_map."
    assert "crisis_rule" in spec, "PR-P.1.1: spec.yaml must declare crisis_rule."


def test_state_map_has_exactly_four_integer_keys_0_to_3() -> None:
    """The HMM has 4 components per LOCK-006; state_map keys must be {0,1,2,3}."""
    spec = _load_spec()
    state_map = spec["state_map"]
    assert isinstance(state_map, dict)
    keys = sorted(state_map.keys())
    assert keys == [0, 1, 2, 3], (
        f"state_map keys must be exactly [0,1,2,3], got {keys!r}. "
        "Aligns with spec.yaml hmm.n_components = 4."
    )


def test_state_map_values_are_non_crisis_regime_labels() -> None:
    """state_map values must be drawn from the 4-label non-crisis subset.

    PR-P.1.1 chose option (c) for ``crisis_rule`` — ``"crisis"`` is
    deferred to v0.2.0, so it MUST NOT appear anywhere in the v0.1.0
    state_map.
    """
    spec = _load_spec()
    state_map = spec["state_map"]
    for k, v in state_map.items():
        assert v in NON_CRISIS_LABELS, (
            f"state_map[{k}]={v!r} not in the 4-label non-crisis set "
            f"{sorted(NON_CRISIS_LABELS)!r}. v0.1.0 must not assign ``crisis`` "
            "via the state_map (deferred to v0.2.0 — see crisis_rule)."
        )


def test_crisis_label_not_in_state_map_values_v0_1_0() -> None:
    """v0.1.0 explicitly defers ``"crisis"`` to v0.2.0 — it MUST NOT be
    a state_map value.  Pinned as a separate assertion so a future
    accidental edit (e.g. ``state 1 -> crisis``) trips a named test."""
    spec = _load_spec()
    state_map = spec["state_map"]
    values = set(state_map.values())
    assert "crisis" not in values, (
        f"v0.1.0 state_map MUST NOT contain ``crisis`` (deferred to v0.2.0); "
        f"got values {values!r}."
    )


def test_state_map_is_a_bijection_on_four_labels() -> None:
    """Each non-crisis label must appear exactly once (bijection)."""
    spec = _load_spec()
    state_map = spec["state_map"]
    values = list(state_map.values())
    assert set(values) == NON_CRISIS_LABELS, (
        f"state_map values {set(values)!r} do not cover the 4 non-crisis "
        f"labels {NON_CRISIS_LABELS!r}."
    )
    assert len(set(values)) == 4, (
        f"state_map values must be a bijection on the 4 non-crisis labels; "
        f"got duplicates in {values!r}."
    )


def test_crisis_rule_reserved_for_v0_2_0() -> None:
    """PR-P.1.1 chose option (c): ``"crisis"`` emission deferred to v0.2.0.

    The runtime node (PR-P.2) reads this flag and MUST NEVER emit
    ``"crisis"`` from v0.1.0.  The empirical 0.40-threshold survey is
    preserved in model_card.md as design input for v0.2.0 — see the
    "Why crisis was deferred — annex for v0.2.0 design" subsection.
    """
    spec = _load_spec()
    rule = spec["crisis_rule"]
    assert isinstance(rule, dict), f"crisis_rule must be a mapping; got {type(rule).__name__}."
    assert rule.get("reserved_for_v0_2_0") is True, (
        f"PR-P.1.1 chose option (c): crisis_rule.reserved_for_v0_2_0 must be True. "
        f"Got {rule!r}.  If you want to re-enable a hard-threshold or "
        "HMM-state-based rule, that is a follow-up PR with CPCV validation."
    )


def test_crisis_rule_has_no_active_threshold_block() -> None:
    """The (c) form MUST NOT carry ``kind`` or ``when`` blocks.

    Defensive: if a future edit appends a ``when`` block without flipping
    ``reserved_for_v0_2_0`` to False, this test catches the inconsistency.
    """
    spec = _load_spec()
    rule = spec["crisis_rule"]
    assert "kind" not in rule, (
        f"crisis_rule has both reserved_for_v0_2_0 AND ``kind={rule.get('kind')!r}`` "
        "— pick one shape, not both."
    )
    assert "when" not in rule, (
        f"crisis_rule has both reserved_for_v0_2_0 AND a ``when`` block "
        f"({rule.get('when')!r}) — pick one shape, not both."
    )


def test_locks_cited_includes_006_and_003() -> None:
    """PR-P.1.1 spec.yaml must cite LOCK-006 (regime gates) and LOCK-003
    (RegimeState v1.0.0 contract — unchanged but referenced)."""
    spec = _load_spec()
    cited = set(spec.get("locks_cited", []))
    assert "LOCK-006" in cited
    assert "LOCK-003" in cited, (
        "PR-P.1.1 added LOCK-003 reference to locks_cited so the state_map "
        "→ regime_label provenance is traceable to the RegimeState contract."
    )
