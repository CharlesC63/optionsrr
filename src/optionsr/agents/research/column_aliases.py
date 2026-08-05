"""Column-alias registry — cross-dataset trigger-vocabulary equivalences (P1.4).

The chain-derived ``iv_surface`` dataset (LOCK-048 amendment 001 A3) re-publishes
the three ATM-IV columns that hypotheses historically triggered on under the
frozen vendor ``cores`` vocabulary. Moratoria and dedup key on
``(dataset, trigger_column, op_direction)`` — without an equivalence fold, a
burial or live registry row recorded under one vocabulary would not occupy the
other, and the same edge could be re-mined as a "new" trigger (the red-team
"cemetery-blind twins" finding; RESEARCH_COMPLETE P1.4). This is live today:
the admitted ``GEN-h3-elevated-iv-downdrift-pdv`` occupies
``("cores", "atm_iv_30d", ">=")`` in the append-only generated registry while
``iv_surface`` carries the identical column.

The table is deliberately IN CODE, not config: a missing or corrupt config file
would fail toward "no aliases" — silently re-admitting cemetery-blind twins —
inverting the repo's fail-closed direction. Changes are LOCK-governed like
``EDGE_SPECS`` (any edit widens or narrows the moratorium key-space).

Scope is the three ``atm_iv_{30,60,90}d`` twins
(`docs/architecture/data_dictionary.md` "Alias note") plus the LOCK-048 am-004
realized-vol family (``hvs.hv_{5,10,20,60}d`` and the ``underlying_features``
Yang-Zhang/Garman-Klass estimators, all folding to the close-to-close
``underlying_features.hv_{5,10,20,60}d`` canonical — the 5/10 windows are the
PREREGISTERED triggers of GEN-hv5-overshoot-vrp and
GEN-rv10spike-dipbuy-cdv-01, generated_edges.json) and the DF-3(b) volume surface
(``dailies.volume`` -> ``underlying_features.volume``). Deliberately NOT aliased:

- ``skew_30d`` — the iv_surface column is 25Δ putIV minus 25Δ callIV in decimals;
  the cores value is a different construction (NOT the vendor ``slope`` ratio,
  but not the same estimator either).
- ``iv_pctile_1y`` — percentile baselines differ (vendor-smoothed vs
  chain-derived with its own 252-observation warm-up rule).

Known limitation (liveness, not safety): retest-queue re-arm and cemetery-lift
conditions record DATASET names and are evaluated by
``data_coverage.window_covered``, which fails CLOSED on unknown names. A
condition recorded on ``cores`` still waits for ``cores`` coverage (a frozen
dataset — it will not advance) rather than re-arming on ``iv_surface``
coverage. Datasets are not blanket-equivalent (only three columns are), so no
dataset-level alias is applied there; edges parked on such a condition stay
parked until operator review — conservative, never unsafe.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

#: legacy ``(dataset, column)`` -> canonical ``(dataset, column)``.
#: iv_surface is canonical: it is the dataset the research loop can actually
#: extend (cores is frozen at its surviving footprint, LOCK-048 am-001 A2).
#: underlying_features is canonical for the realized-vol family for the same
#: reason (LOCK-048 am-004): the bars-derived hv columns are materialized from
#: the lake, while the ORATS ``hvs`` dataset is not in S3. The three estimators
#: of each realized-vol window fold to the close-to-close canonical (they measure
#: ONE estimand; the fold is the LOCK-035 dedup that stops a campaign from being
#: re-mined once per estimator). All folds are single-hop (the canonicals are
#: never themselves keys), so :func:`canonical_dataset_column` stays idempotent.
COLUMN_ALIASES: Final[Mapping[tuple[str, str], tuple[str, str]]] = MappingProxyType(
    {
        ("cores", "atm_iv_30d"): ("iv_surface", "atm_iv_30d"),
        ("cores", "atm_iv_60d"): ("iv_surface", "atm_iv_60d"),
        ("cores", "atm_iv_90d"): ("iv_surface", "atm_iv_90d"),
        # LOCK-048 am-004 realized-vol family.
        ("hvs", "hv_20d"): ("underlying_features", "hv_20d"),
        ("hvs", "hv_60d"): ("underlying_features", "hv_60d"),
        ("underlying_features", "hv_20d_yz"): ("underlying_features", "hv_20d"),
        ("underlying_features", "hv_20d_gk"): ("underlying_features", "hv_20d"),
        ("underlying_features", "hv_60d_yz"): ("underlying_features", "hv_60d"),
        ("underlying_features", "hv_60d_gk"): ("underlying_features", "hv_60d"),
        # hv_{5,10}d extension (derivation_version 3): identical treatment at the
        # PREREGISTERED windows of GEN-hv5-overshoot-vrp (hvs.hv_5d) and
        # GEN-rv10spike-dipbuy-cdv-01 (hvs.hv_10d) — generated_edges.json,
        # LOCK-040 D6.1. Folding both spellings onto one canonical is the
        # conservative (dedup) direction: the admitted hvs-keyed edges occupy the
        # canonical keys the moment these land, so no twin can be re-mined.
        ("hvs", "hv_5d"): ("underlying_features", "hv_5d"),
        ("hvs", "hv_10d"): ("underlying_features", "hv_10d"),
        ("underlying_features", "hv_5d_yz"): ("underlying_features", "hv_5d"),
        ("underlying_features", "hv_5d_gk"): ("underlying_features", "hv_5d"),
        ("underlying_features", "hv_10d_yz"): ("underlying_features", "hv_10d"),
        ("underlying_features", "hv_10d_gk"): ("underlying_features", "hv_10d"),
        # DF-3(b) am-004 A5: the ETF-volume campaign's Massive-volume surface. ORATS
        # dailies is not in S3; underlying_features.volume (split-adjusted, dailies
        # parity) is the materialized twin the loop triggers on.
        ("dailies", "volume"): ("underlying_features", "volume"),
        # LOCK-048 am-005 (strikes_ext): spot_px (ORATS spot underlier) folds to
        # stk_px (the SMV strike-file underlier reference). Both are control_filter
        # near-identical underlier levels; single-hop (stk_px is never a key), so
        # canonical_dataset_column stays idempotent. iv_spread / smooth_smv_vol /
        # ext_vol are DELIBERATELY NOT aliased to iv_surface twins: different
        # estimands (per-side ask-bid width vs OI-weighted call-put mid-IV spread)
        # and folding iv_spread would inherit vol_spread_30d's control_filter role,
        # contradicting am-005 A2b's alpha_candidate ruling.
        ("strikes_ext", "spot_px"): ("strikes_ext", "stk_px"),
    }
)


def canonical_dataset_column(dataset: str, column: str) -> tuple[str, str]:
    """Fold a ``(dataset, column)`` pair through the alias table.

    Identity for any pair not in :data:`COLUMN_ALIASES`; already-canonical
    pairs pass through unchanged (idempotent).
    """
    return COLUMN_ALIASES.get((dataset, column), (dataset, column))
