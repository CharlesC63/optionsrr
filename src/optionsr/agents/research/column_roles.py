"""Column ROLE registry — binding trial-eligibility per (dataset, column).

LOCK-048 amendment 002 Decision A1 assigns every new ``iv_surface`` v2 column
a ROLE, and Condition 3 makes the roles BINDING: ``control_filter`` /
``conditioner`` (and descriptive ``diagnostic``) columns never consume a
standalone alpha trial; the one ``experimental`` column (``d_oi_net_1d``) is
hard-capped at ONE pre-registered campaign family. Estimator + role pins:
``optionsr_logs/build_2026_07_10/IV_SURFACE_V2_SPEC.md`` §3/§5.

The table is deliberately IN CODE, not config — the
:mod:`optionsr.agents.research.column_aliases` precedent: a missing or corrupt
config file would fail toward "no roles" and silently re-open alpha
eligibility for demoted columns, inverting the repo's fail-closed direction.
Changes are LOCK-governed (any edit widens or narrows the trial-eligible
vocabulary). A human-readable mirror lives at
``config/data_coverage.yaml`` ``datasets.iv_surface.v2_column_roles``;
``tests/agents/research/test_column_roles.py`` fails on any drift between the
two (the CLAUDE.md/guild-YAML pattern).

Enforcement (both admission layers funnel through these helpers):

1. :func:`optionsr.agents.research.generated_hypothesis.build_runnable_inventory`
   drops trigger-ineligible columns via :func:`trigger_eligible` — the
   generator is never prompted with them.
2. :func:`optionsr.agents.research.generated_hypothesis.validate_generated_proposal`
   rejects substantively via :func:`standalone_alpha_rejection` — covering
   both the loop path and the quant ``memo_submit`` path.

Default for UNREGISTERED (dataset, column) pairs is ``alpha_candidate`` — the
pre-am-002 status quo for the existing vocabulary (nothing that was
trial-eligible before am-002 changes eligibility). Completeness for the NEW
v2 columns is enforced by test against
``optionsr.ingest.orats.iv_surface_v2.NEW_COLUMNS_V2``, so a column can never
ship unregistered.

Known limitation (recorded, spec §3.11): ``rr25_30d == -skew_30d`` by
construction; a sign flip is not expressible in the alias registry, so a
``skew_30d <`` trial is economically a ``rr25_30d >`` twin. Reviewers of
prereg proposals on either column must check the other's occupancy.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from optionsr.agents.research.column_aliases import canonical_dataset_column

# agents -> sleeves is the legal downward layer edge; registry.py is
# import-light (no pandas at module scope), so this import is eager.
from optionsr.sleeves.registry import SYSTEM_DATASET_PREFIX

__all__ = [
    "COLUMN_ROLES",
    "NEVER_STANDALONE_ALPHA_ROLES",
    "ROLE_ALPHA_CANDIDATE",
    "ROLE_CONDITIONER",
    "ROLE_CONTROL_FILTER",
    "ROLE_DIAGNOSTIC",
    "ROLE_EXPERIMENTAL",
    "role_for",
    "standalone_alpha_rejection",
    "trigger_eligible",
]

ROLE_ALPHA_CANDIDATE: Final = "alpha_candidate"
ROLE_CONTROL_FILTER: Final = "control_filter"
ROLE_CONDITIONER: Final = "conditioner"
ROLE_EXPERIMENTAL: Final = "experimental"
ROLE_DIAGNOSTIC: Final = "diagnostic"

#: Roles that may NEVER consume a standalone alpha trial (am-002 Condition 3).
NEVER_STANDALONE_ALPHA_ROLES: Final[frozenset[str]] = frozenset(
    {ROLE_CONTROL_FILTER, ROLE_CONDITIONER, ROLE_DIAGNOSTIC}
)

#: (dataset, column) -> role. LOCK-048 am-002 A1 iv_surface rulings verbatim
#: (IV_SURFACE_V2_SPEC.md §3 table) + the am-002 A1b / am-004 underlying_features
#: rulings (config/data_coverage.yaml datasets.underlying_features.column_roles).
#: Keys are alias-canonical (aliased twins fold here; do not list them).
COLUMN_ROLES: Final[Mapping[tuple[str, str], str]] = MappingProxyType(
    {
        ("iv_surface", "rr25_30d"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "smile_curv_30d"): ROLE_CONDITIONER,
        ("iv_surface", "iv_rv_gap_30d"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "vol_of_vol_30d"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "vol_spread_30d"): ROLE_CONTROL_FILTER,
        ("iv_surface", "net_gamma_oi"): ROLE_CONDITIONER,
        ("iv_surface", "d_oi_net_1d"): ROLE_EXPERIMENTAL,
        # am-002 A1.8: MAGNITUDE is the (conditioner/)alpha candidate; the
        # kink-timing column is descriptive only (chain-only date inference
        # is literature-silent).
        ("iv_surface", "implied_event_move"): ROLE_ALPHA_CANDIDATE,
        ("iv_surface", "event_kink_days"): ROLE_DIAGNOSTIC,
        ("iv_surface", "borrow_30d"): ROLE_CONTROL_FILTER,
        # underlying_features (am-002 A1b + am-004). correl_spy_252d is the
        # load-bearing one: it is a programme-input/conditioner that must NEVER
        # be a standalone alpha trigger (am-002 Condition 3) — without this row
        # it would silently default to alpha_candidate and become trigger-
        # eligible once the dataset is materialized (the fail-open the in-code
        # registry exists to prevent). The rest are alpha_candidate = the code
        # default, registered explicitly so the data_coverage mirror is exact;
        # the realized-vol _yz/_gk estimators and volume/hvs.hv_* twins are NOT
        # listed here — they fold to these canonicals via column_aliases.
        ("underlying_features", "idio_vol_21d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "correl_spy_252d"): ROLE_CONDITIONER,
        ("underlying_features", "ret_21d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "dollar_vol_pctile_21d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "hv_20d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "hv_60d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "volume"): ROLE_ALPHA_CANDIDATE,
        # strikes_ext (LOCK-048 am-005 A2b). Keys are alias-canonical: spot_px
        # folds to stk_px (column_aliases) so it carries NO row here. IV bid/ask
        # SPREAD + the two chain-vol estimators are alpha_candidate; the raw
        # financing/underlier levels are control_filter (never a standalone
        # alpha); the greeks + yte are conditioners; the IV legs + theoreticals
        # are diagnostics. Every non-alpha row is in NEVER_STANDALONE_ALPHA_ROLES
        # so it fails closed against a standalone alpha trigger.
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
)


def role_for(dataset: str, column: str) -> str:
    """The binding role for ``(dataset, column)`` (alias-folded; default alpha).

    Idempotent under the P1.4 alias fold: a legacy-vocabulary pair resolves to
    its canonical twin's role. Unregistered pairs default to
    :data:`ROLE_ALPHA_CANDIDATE` — the pre-am-002 status quo; new derived
    columns MUST be registered (completeness is test-enforced).

    EXCEPTION — ``system:*`` datasets fail CLOSED (P0 fix (e), D2 audit C6):
    the alpha-candidate default is precisely the failure direction this
    registry exists to prevent on system score frames, whose named
    confirmation sub-parts are meta-labeler features that may never originate
    a standalone trigger (LOCK-034 D2). The rule is the dataset PREFIX, not an
    enumeration that can lag behind newly encoded systems: ``system_score``
    (the ratified composition's output) is the sole alpha candidate; every
    other column resolves :data:`ROLE_CONDITIONER`. An explicit
    ``COLUMN_ROLES`` registration still wins (registrations are
    LOCK-governed), though none exists for system datasets today.
    """
    ds, col = canonical_dataset_column(dataset, column)
    registered = COLUMN_ROLES.get((ds, col))
    if registered is not None:
        return registered
    if ds.startswith(SYSTEM_DATASET_PREFIX):
        return ROLE_ALPHA_CANDIDATE if col == "system_score" else ROLE_CONDITIONER
    return ROLE_ALPHA_CANDIDATE


def trigger_eligible(dataset: str, column: str) -> bool:
    """Whether the column may EVER be a standalone alpha trigger.

    False for ``control_filter`` / ``conditioner`` / ``diagnostic`` roles —
    those columns are excluded from the runnable inventory entirely.
    ``experimental`` columns remain eligible (their ONE-family cap is
    occupancy-dependent — see :func:`standalone_alpha_rejection`).
    """
    return role_for(dataset, column) not in NEVER_STANDALONE_ALPHA_ROLES


def standalone_alpha_rejection(
    dataset: str,
    column: str,
    *,
    occupied: set[tuple[str, str, str]],
) -> tuple[str, str] | None:
    """``(code, message)`` when a standalone alpha trial on the column is forbidden.

    - ``role_forbids_standalone_alpha`` — the role is in
      :data:`NEVER_STANDALONE_ALPHA_ROLES` (am-002 Condition 3: controls /
      conditioners / diagnostics never consume a standalone alpha trial).
    - ``experimental_family_cap`` — the role is ``experimental`` and the
      alias-canonical column is already occupied in EITHER op direction: the
      capped budget is ONE pre-registered campaign family TOTAL, not one per
      direction (am-002 A1.7).

    ``occupied`` is the alias-canonical key set from
    ``generated_hypothesis.occupied_column_keys``. Returns None when a
    standalone trial is permitted. Role resolution funnels through
    :func:`role_for` so the ``system:*`` fail-closed prefix rule binds on
    this rejection surface too (P0 fix (e)).
    """
    ds, col = canonical_dataset_column(dataset, column)
    role = role_for(ds, col)
    if role in NEVER_STANDALONE_ALPHA_ROLES:
        return (
            "role_forbids_standalone_alpha",
            f"{ds}.{col} carries the binding role {role!r} (LOCK-048 am-002 Condition 3): "
            f"control/conditioner/diagnostic columns never consume a standalone alpha "
            f"trial. Use it as a filter/conditioning feature inside another family.",
        )
    if role == ROLE_EXPERIMENTAL:
        taken = [d for d in ("gt", "lt") if (ds, col, d) in occupied]
        if taken:
            return (
                "experimental_family_cap",
                f"{ds}.{col} is ROLE experimental with a HARD cap of ONE pre-registered "
                f"campaign family (LOCK-048 am-002 A1.7); the column is already occupied "
                f"(direction(s) {taken}). No further trials on this column without a "
                f"further amendment.",
            )
    return None
