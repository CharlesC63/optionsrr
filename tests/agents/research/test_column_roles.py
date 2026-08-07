"""Binding column ROLE registry — LOCK-048 am-002 Condition 3 enforcement.

Hermetic coverage of :mod:`optionsr.agents.research.column_roles` and its two
admission-layer enforcement points (inventory exclusion + validator
rejection), plus the code<->config drift tripwire against
``config/data_coverage.yaml`` ``datasets.iv_surface.v2_column_roles``
(the CLAUDE.md/guild-YAML pattern: the registry is IN CODE and fail-closed;
the yaml block is its human-readable mirror and may never drift).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
import yaml

from optionsr.agents.research import generated_hypothesis as gh
from optionsr.agents.research.campaign_runner import _STRUCTURES_WITH_ENGINE
from optionsr.agents.research.column_roles import (
    COLUMN_ROLES,
    NEVER_STANDALONE_ALPHA_ROLES,
    ROLE_ALPHA_CANDIDATE,
    ROLE_CONDITIONER,
    ROLE_CONTROL_FILTER,
    ROLE_DIAGNOSTIC,
    ROLE_EXPERIMENTAL,
    role_for,
    standalone_alpha_rejection,
    trigger_eligible,
)
from optionsr.ingest.orats.iv_surface_v2 import NEW_COLUMNS_V2
from optionsr.ingest.orats.strikes_ext import NEW_COLUMNS as STRIKES_EXT_NEW_COLUMNS

_REPO_ROOT = Path(__file__).resolve().parents[3]

_DISC = (date(2023, 1, 1), date(2024, 6, 30))
_OOS = (date(2024, 7, 1), date(2024, 12, 31))

_GOOD_MECH = (
    "Mandate-constrained hedgers bid downside protection regardless of price; the marginal "
    "premium seller harvests that overpayment. It persists because the hedgers are "
    "price-insensitive and dealer capacity is bounded. Falsifiable: forward 5-day excess "
    "returns are positive relative to the drift null after the trigger fires."
)


# =====================================================================================
# the pinned table (am-002 A1 rulings, verbatim — changing it is a LOCK event)
# =====================================================================================


def test_roles_pinned_verbatim() -> None:
    assert dict(COLUMN_ROLES) == {
        ("iv_surface", "rr25_30d"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "smile_curv_30d"): ROLE_CONDITIONER,
        ("iv_surface", "iv_rv_gap_30d"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "vol_of_vol_30d"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "vol_spread_30d"): ROLE_CONTROL_FILTER,
        ("iv_surface", "net_gamma_oi"): ROLE_CONDITIONER,
        ("iv_surface", "d_oi_net_1d"): ROLE_EXPERIMENTAL,
        ("iv_surface", "implied_event_move"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "event_kink_days"): ROLE_DIAGNOSTIC,
        ("iv_surface", "borrow_30d"): ROLE_CONTROL_FILTER,
        # underlying_features (am-002 A1b + am-004): correl is the binding conditioner.
        ("underlying_features", "idio_vol_21d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "correl_spy_252d"): ROLE_CONDITIONER,
        ("underlying_features", "ret_21d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "dollar_vol_pctile_21d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "hv_20d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "hv_60d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "volume"): ROLE_ALPHA_CANDIDATE,
        # strikes_ext (LOCK-048 am-005 A2b): spot_px folds to stk_px (no row).
        ("strikes_ext", "smooth_smv_vol"): ROLE_ALPHA_CANDIDATE,
        ("strikes_ext", "ext_vol"): ROLE_ALPHA_CANDIDATE,
        ("strikes_ext", "iv_spread"): ROLE_ALPHA_CANDIDATE,
        ("strikes_ext", "iv_bid"): ROLE_DIAGNOSTIC,
        ("strikes_ext", "iv_ask"): ROLE_DIAGNOSTIC,
        ("strikes_ext", "i_rate"): ROLE_CONTROL_FILTER,
        ("strikes_ext", "div_rate"): ROLE_CONTROL_FILTER,
        ("strikes_ext", "residual_rate_data"): ROLE_CONTROL_FILTER,
        ("strikes_ext", "stk_px"): ROLE_CONTROL_FILTER,
        ("strikes_ext", "yte"): ROLE_CONDITIONER,
        ("strikes_ext", "rho"): ROLE_CONDITIONER,
        ("strikes_ext", "phi"): ROLE_CONDITIONER,
        ("strikes_ext", "driftless_theta"): ROLE_CONDITIONER,
        ("strikes_ext", "theo_value"): ROLE_DIAGNOSTIC,
        ("strikes_ext", "ext_theo"): ROLE_DIAGNOSTIC,
    }
    assert NEVER_STANDALONE_ALPHA_ROLES == {
        ROLE_CONTROL_FILTER,
        ROLE_CONDITIONER,
        ROLE_DIAGNOSTIC,
    }


def test_every_new_v2_column_is_registered() -> None:
    """A v2 column can never ship unregistered (spec §5.3 completeness)."""
    registered = {col for (ds, col) in COLUMN_ROLES if ds == "iv_surface"}
    assert set(NEW_COLUMNS_V2) == registered


def test_yaml_mirror_matches_code_registry() -> None:
    """config/data_coverage.yaml v2_column_roles must mirror the code verbatim."""
    doc = yaml.safe_load((_REPO_ROOT / "config" / "data_coverage.yaml").read_text())
    mirror = doc["datasets"]["iv_surface"]["v2_column_roles"]
    code = {col: role for (ds, col), role in COLUMN_ROLES.items() if ds == "iv_surface"}
    assert mirror == code


def test_underlying_features_yaml_mirror_matches_code_registry() -> None:
    """config/data_coverage.yaml datasets.underlying_features.column_roles must
    mirror the code registry verbatim — the same fail-closed tripwire as
    iv_surface, extended to the am-002 A1b / am-004 rows (correl's binding
    conditioner role must be code-enforced, not just documented)."""
    doc = yaml.safe_load((_REPO_ROOT / "config" / "data_coverage.yaml").read_text())
    mirror = doc["datasets"]["underlying_features"]["column_roles"]
    code = {col: role for (ds, col), role in COLUMN_ROLES.items() if ds == "underlying_features"}
    assert mirror == code


def test_every_strikes_ext_column_is_registered() -> None:
    """A strikes_ext column can never ship unregistered (am-005 A2b completeness).

    spot_px folds to stk_px (column_aliases) so it carries NO role row; every
    other recovered column has exactly one binding role.
    """
    registered = {col for (ds, col) in COLUMN_ROLES if ds == "strikes_ext"}
    assert registered == set(STRIKES_EXT_NEW_COLUMNS) - {"spot_px"}
    assert len(registered) == 15


def test_strikes_ext_yaml_mirror_matches_code_registry() -> None:
    """config/data_coverage.yaml datasets.strikes_ext.column_roles must mirror
    the code registry verbatim (the fail-closed drift tripwire, am-005 A2b/A2d)."""
    doc = yaml.safe_load((_REPO_ROOT / "config" / "data_coverage.yaml").read_text())
    mirror = doc["datasets"]["strikes_ext"]["column_roles"]
    code = {col: role for (ds, col), role in COLUMN_ROLES.items() if ds == "strikes_ext"}
    assert mirror == code


def test_strikes_ext_roles_are_fail_closed() -> None:
    """am-005 A2b: every non-alpha strikes_ext column is barred from a standalone
    alpha trial; iv_spread + the vol estimators stay trigger-eligible."""
    assert trigger_eligible("strikes_ext", "iv_spread") is True
    assert trigger_eligible("strikes_ext", "smooth_smv_vol") is True
    assert trigger_eligible("strikes_ext", "ext_vol") is True
    for col in ("i_rate", "div_rate", "residual_rate_data", "stk_px"):
        assert trigger_eligible("strikes_ext", col) is False  # control_filter
        code, _ = standalone_alpha_rejection("strikes_ext", col, occupied=set())
        assert code == "role_forbids_standalone_alpha"
    for col in ("yte", "rho", "phi", "driftless_theta"):
        assert trigger_eligible("strikes_ext", col) is False  # conditioner
    for col in ("iv_bid", "iv_ask", "theo_value", "ext_theo"):
        assert trigger_eligible("strikes_ext", col) is False  # diagnostic
    # spot_px folds to stk_px (control_filter) -> also barred.
    assert trigger_eligible("strikes_ext", "spot_px") is False


def test_underlying_features_correl_is_conditioner_and_not_trigger_eligible() -> None:
    """correl_spy_252d is a conditioner (am-002 Condition 3): excluded from the
    runnable inventory and terminally rejected as a standalone alpha trigger."""
    assert role_for("underlying_features", "correl_spy_252d") == ROLE_CONDITIONER
    assert trigger_eligible("underlying_features", "correl_spy_252d") is False
    code, _ = standalone_alpha_rejection("underlying_features", "correl_spy_252d", occupied=set())
    assert code == "role_forbids_standalone_alpha"
    # the alpha_candidate siblings (and the folded hv/volume twins) stay eligible.
    assert trigger_eligible("underlying_features", "idio_vol_21d") is True
    assert trigger_eligible("underlying_features", "hv_20d") is True
    assert trigger_eligible("underlying_features", "hv_20d_yz") is True  # folds to hv_20d
    assert trigger_eligible("hvs", "hv_20d") is True  # folds to underlying_features.hv_20d


# =====================================================================================
# role_for / trigger_eligible semantics
# =====================================================================================


def test_system_score_is_the_only_alpha_candidate_on_system_datasets() -> None:
    """P0 fix (e) — D2 audit C6: the sub-parts-never-trigger doctrine becomes
    MECHANISM at the roles registry. ``system:*`` datasets fail CLOSED: only
    ``system_score`` (the ratified composition's output) is an alpha
    candidate; every other column — named confirmation sub-parts included —
    resolves conditioner, for ANY system id, including ones that do not exist
    yet (the rule is the dataset prefix, not an enumeration that can lag)."""
    assert role_for("system:monster_momo", "system_score") == ROLE_ALPHA_CANDIDATE
    assert role_for("system:tenx", "system_score") == ROLE_ALPHA_CANDIDATE
    # Named confirmation sub-parts fail closed to conditioner.
    assert role_for("system:monster_momo", "ema8_above_rising") == ROLE_CONDITIONER
    assert role_for("system:tenx", "bars_since_holb_arrow") == ROLE_CONDITIONER
    # Future/unknown systems and columns: same fail-closed direction.
    assert role_for("system:not_yet_built", "anything_at_all") == ROLE_CONDITIONER
    assert role_for("system:not_yet_built", "system_score") == ROLE_ALPHA_CANDIDATE


def test_system_subcolumns_are_never_trigger_eligible() -> None:
    assert trigger_eligible("system:monster_momo", "system_score")
    assert not trigger_eligible("system:monster_momo", "ema8_above_rising")
    assert not trigger_eligible("system:squeeze_ultra", "squeeze_release")


def test_system_subcolumn_standalone_alpha_is_rejected() -> None:
    rejection = standalone_alpha_rejection(
        "system:monster_momo", "ema8_above_rising", occupied=set()
    )
    assert rejection is not None
    code, message = rejection
    assert code == "role_forbids_standalone_alpha"
    assert "conditioner" in message
    # The composition output itself stays admissible.
    assert standalone_alpha_rejection("system:monster_momo", "system_score", occupied=set()) is None


def test_role_for_defaults_to_alpha_for_unregistered() -> None:
    assert role_for("iv_surface", "atm_iv_30d") == ROLE_ALPHA_CANDIDATE  # pre-am-002 status quo
    assert role_for("hvs", "hv_5d") == ROLE_ALPHA_CANDIDATE


def test_role_for_folds_aliases() -> None:
    # cores.atm_iv_30d folds to iv_surface.atm_iv_30d (unregistered -> alpha);
    # the fold is what keeps a FUTURE role on the canonical name binding on
    # the legacy vocabulary too.
    assert role_for("cores", "atm_iv_30d") == role_for("iv_surface", "atm_iv_30d")


@pytest.mark.parametrize(
    ("column", "eligible"),
    [
        ("rr25_30d", True),
        ("iv_rv_gap_30d", True),
        ("vol_of_vol_30d", True),
        ("implied_event_move", True),
        ("d_oi_net_1d", True),  # experimental: eligible until its ONE family is occupied
        ("smile_curv_30d", False),
        ("net_gamma_oi", False),
        ("vol_spread_30d", False),
        ("borrow_30d", False),
        ("event_kink_days", False),
    ],
)
def test_trigger_eligibility_per_role(column: str, eligible: bool) -> None:
    assert trigger_eligible("iv_surface", column) is eligible


# =====================================================================================
# standalone_alpha_rejection
# =====================================================================================


def test_forbidden_roles_reject_regardless_of_occupancy() -> None:
    code, msg = standalone_alpha_rejection("iv_surface", "vol_spread_30d", occupied=set())
    assert code == "role_forbids_standalone_alpha"
    assert "control_filter" in msg


def test_experimental_unoccupied_is_permitted() -> None:
    assert standalone_alpha_rejection("iv_surface", "d_oi_net_1d", occupied=set()) is None


@pytest.mark.parametrize("direction", ["gt", "lt"])
def test_experimental_cap_blocks_both_directions(direction: str) -> None:
    occupied = {("iv_surface", "d_oi_net_1d", direction)}
    rej = standalone_alpha_rejection("iv_surface", "d_oi_net_1d", occupied=occupied)
    assert rej is not None and rej[0] == "experimental_family_cap"


def test_alpha_candidate_never_role_rejected() -> None:
    # Occupancy on an alpha candidate is the moratorium's job, not the role's.
    occupied = {("iv_surface", "rr25_30d", "gt"), ("iv_surface", "rr25_30d", "lt")}
    assert standalone_alpha_rejection("iv_surface", "rr25_30d", occupied=occupied) is None


# =====================================================================================
# enforcement layer 1: build_runnable_inventory exclusion
# =====================================================================================


def _stats() -> gh.ColumnStats:
    return gh.ColumnStats(min=0.5, p5=0.8, p50=1.0, p95=1.3, max=1.5, n=1000)


def test_inventory_excludes_role_forbidden_columns(tmp_path: Path) -> None:
    inv = gh.build_runnable_inventory(
        discovery_window=_DISC,
        oos_window=_OOS,
        lake_stats_fn=lambda: {
            "iv_surface": {
                "rr25_30d": _stats(),  # alpha_candidate -> stays
                "d_oi_net_1d": _stats(),  # experimental -> stays (cap is occupancy-time)
                "vol_spread_30d": _stats(),  # control_filter -> excluded
                "net_gamma_oi": _stats(),  # conditioner -> excluded
                "event_kink_days": _stats(),  # diagnostic -> excluded
                "borrow_30d": _stats(),  # control_filter -> excluded
            }
        },
        system_stats_fn=lambda: {},
        chain_universe=["SPY", "QQQ"],
        coverage_registry_path=tmp_path / "no_gaps.yaml",
    )
    cols = {c.column for c in inv.columns}
    assert cols == {"rr25_30d", "d_oi_net_1d"}


def test_inventory_exclusion_applies_even_from_stale_cache(tmp_path: Path) -> None:
    """A stats cache written before a role demotion cannot resurrect the column."""
    cache = tmp_path / "column_stats.json"
    stats_payload = {"min": 0.5, "p5": 0.8, "p50": 1.0, "p95": 1.3, "max": 1.5, "n": 1000}
    cache.write_text(json.dumps({"stats": {"iv_surface": {"vol_spread_30d": stats_payload}}}))
    inv = gh.build_runnable_inventory(
        discovery_window=_DISC,
        oos_window=_OOS,
        lake_stats_fn=lambda: (_ for _ in ()).throw(AssertionError("must use cache")),
        system_stats_fn=lambda: (_ for _ in ()).throw(AssertionError("must use cache")),
        chain_universe=["SPY", "QQQ"],
        coverage_registry_path=tmp_path / "no_gaps.yaml",
        cache_path=cache,
    )
    assert {c.column for c in inv.columns} == set()


# =====================================================================================
# enforcement layer 2: validate_generated_proposal rejection (both funnels)
# =====================================================================================


def _proposal(column: str, op: str = ">") -> gh.GeneratedEdgeProposal:
    return gh.parse_generated_proposal(
        json.dumps(
            {
                "edge_id": f"GEN-ivs-{column.replace('_', '-')}-x",
                "title": f"Generated iv_surface {column} trial",
                "family": "vol_pricing",
                "mechanism": _GOOD_MECH,
                "dataset": "iv_surface",
                "trigger_column": column,
                "trigger_op": op,
                "trigger_threshold_grid": [1.0, 1.1, 1.2],
                "structure": "iron_condor",
                "universe": ["SPY", "QQQ"],
                "sample_target": 25,
                "expected_events_per_year": [20, 80],
            }
        )
    )


def _validate(
    proposal: gh.GeneratedEdgeProposal,
    *,
    inventory: gh.Inventory,
    occupied: set[tuple[str, str, str]],
    tmp_path: Path,
) -> gh.ValidationOutcome:
    return gh.validate_generated_proposal(
        proposal,
        inventory=inventory,
        discovery_window=_DISC,
        oos_window=_OOS,
        occupied=occupied,
        structures_with_engine=_STRUCTURES_WITH_ENGINE,
        config=gh.GeneratedHypothesisConfig(),
        coverage_registry_path=tmp_path / "no_gaps.yaml",
    )


def _iv_inventory(column: str) -> gh.Inventory:
    return gh.Inventory(
        columns=(gh.InventoryColumn("iv_surface", column, _stats(), False),),
        chain_universe=("SPY", "QQQ", "IWM", "DIA"),
    )


def test_validator_rejects_control_filter_trigger_terminally(tmp_path: Path) -> None:
    """A proposal on a role-forbidden column is SUBSTANTIVE (terminal) even
    when the (role-filtered) inventory does not carry the column at all."""
    inv = _iv_inventory("rr25_30d")  # vol_spread_30d deliberately absent
    outcome = _validate(
        _proposal("vol_spread_30d"), inventory=inv, occupied=set(), tmp_path=tmp_path
    )
    assert not outcome.ok
    codes = {r.code for r in outcome.rejections}
    assert "role_forbids_standalone_alpha" in codes
    assert not outcome.repairable  # substantive rejection -> terminal for the cycle


def test_validator_rejects_second_experimental_family(tmp_path: Path) -> None:
    inv = _iv_inventory("d_oi_net_1d")
    occupied = {("iv_surface", "d_oi_net_1d", "lt")}  # the ONE family, other direction
    outcome = _validate(
        _proposal("d_oi_net_1d", op=">"), inventory=inv, occupied=occupied, tmp_path=tmp_path
    )
    assert not outcome.ok
    assert "experimental_family_cap" in {r.code for r in outcome.rejections}


def test_validator_admits_first_experimental_family(tmp_path: Path) -> None:
    inv = _iv_inventory("d_oi_net_1d")
    outcome = _validate(
        _proposal("d_oi_net_1d", op=">"), inventory=inv, occupied=set(), tmp_path=tmp_path
    )
    assert outcome.ok, [r.message for r in outcome.rejections]


def test_validator_admits_alpha_candidate(tmp_path: Path) -> None:
    inv = _iv_inventory("rr25_30d")
    outcome = _validate(_proposal("rr25_30d"), inventory=inv, occupied=set(), tmp_path=tmp_path)
    assert outcome.ok, [r.message for r in outcome.rejections]
