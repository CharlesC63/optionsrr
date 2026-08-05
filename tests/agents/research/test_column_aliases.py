"""P1.4 column-alias registry — table pins + fold semantics.

The alias table widens/narrows the moratorium key-space, so its exact contents
are pinned here (changes are LOCK-governed, like ``EDGE_SPECS``). The
cross-vocabulary collision behaviour through ``occupied_column_keys`` /
``validate_generated_proposal`` is covered in ``test_generated_hypothesis.py``.
"""

from __future__ import annotations

import pytest

from optionsr.agents.research.column_aliases import COLUMN_ALIASES, canonical_dataset_column


def test_table_is_pinned() -> None:
    # Scope pin (data_dictionary.md alias note): the 30/60/90d ATM-IV twins
    # (am-001) plus the LOCK-048 am-004 realized-vol family — and NOTHING else.
    # skew_30d and iv_pctile_1y are deliberately absent (different estimators /
    # percentile baselines). Any change here is a LOCK-governed widening/narrowing
    # of the moratorium key-space.
    assert dict(COLUMN_ALIASES) == {
        ("cores", "atm_iv_30d"): ("iv_surface", "atm_iv_30d"),
        ("cores", "atm_iv_60d"): ("iv_surface", "atm_iv_60d"),
        ("cores", "atm_iv_90d"): ("iv_surface", "atm_iv_90d"),
        ("hvs", "hv_20d"): ("underlying_features", "hv_20d"),
        ("hvs", "hv_60d"): ("underlying_features", "hv_60d"),
        ("underlying_features", "hv_20d_yz"): ("underlying_features", "hv_20d"),
        ("underlying_features", "hv_20d_gk"): ("underlying_features", "hv_20d"),
        ("underlying_features", "hv_60d_yz"): ("underlying_features", "hv_60d"),
        ("underlying_features", "hv_60d_gk"): ("underlying_features", "hv_60d"),
        # hv_{5,10}d extension: the PREREGISTERED windows of GEN-hv5-overshoot-vrp
        # (hvs.hv_5d) and GEN-rv10spike-dipbuy-cdv-01 (hvs.hv_10d) —
        # generated_edges.json (LOCK-040 D6.1); identical am-004 family treatment.
        ("hvs", "hv_5d"): ("underlying_features", "hv_5d"),
        ("hvs", "hv_10d"): ("underlying_features", "hv_10d"),
        ("underlying_features", "hv_5d_yz"): ("underlying_features", "hv_5d"),
        ("underlying_features", "hv_5d_gk"): ("underlying_features", "hv_5d"),
        ("underlying_features", "hv_10d_yz"): ("underlying_features", "hv_10d"),
        ("underlying_features", "hv_10d_gk"): ("underlying_features", "hv_10d"),
        ("dailies", "volume"): ("underlying_features", "volume"),
        # LOCK-048 am-005 (strikes_ext): the single spot_px -> stk_px fold.
        ("strikes_ext", "spot_px"): ("strikes_ext", "stk_px"),
    }


def test_fold_legacy_to_canonical() -> None:
    assert canonical_dataset_column("cores", "atm_iv_30d") == ("iv_surface", "atm_iv_30d")
    assert canonical_dataset_column("cores", "atm_iv_60d") == ("iv_surface", "atm_iv_60d")
    assert canonical_dataset_column("cores", "atm_iv_90d") == ("iv_surface", "atm_iv_90d")


def test_fold_realized_vol_family_to_close_to_close_canonical() -> None:
    # ORATS hvs -> bars-derived canonical (the dataset the loop can extend).
    # Windows 5/10 are the preregistered GEN-hv5-overshoot-vrp /
    # GEN-rv10spike-dipbuy-cdv-01 triggers (generated_edges.json).
    for n in (5, 10, 20, 60):
        assert canonical_dataset_column("hvs", f"hv_{n}d") == (
            "underlying_features",
            f"hv_{n}d",
        )
        # Yang-Zhang / Garman-Klass estimators fold to the cc canonical (one estimand).
        for est in ("yz", "gk"):
            assert canonical_dataset_column("underlying_features", f"hv_{n}d_{est}") == (
                "underlying_features",
                f"hv_{n}d",
            )
        # The cc canonicals are terminal (fold to themselves) — no transitive chains.
        assert canonical_dataset_column("underlying_features", f"hv_{n}d") == (
            "underlying_features",
            f"hv_{n}d",
        )


def test_fold_dailies_volume_to_bars_derived_surface() -> None:
    # DF-3(b): the ETF-volume campaign's Massive-volume surface.
    assert canonical_dataset_column("dailies", "volume") == ("underlying_features", "volume")
    assert canonical_dataset_column("underlying_features", "volume") == (
        "underlying_features",
        "volume",
    )


def test_fold_strikes_ext_spot_px_to_stk_px() -> None:
    # LOCK-048 am-005: spot_px folds to stk_px (single-hop; stk_px is terminal).
    assert canonical_dataset_column("strikes_ext", "spot_px") == ("strikes_ext", "stk_px")
    assert canonical_dataset_column("strikes_ext", "stk_px") == ("strikes_ext", "stk_px")
    # iv_spread is deliberately NOT aliased (distinct estimand from vol_spread_30d).
    assert canonical_dataset_column("strikes_ext", "iv_spread") == ("strikes_ext", "iv_spread")


def test_identity_for_non_aliased_pairs() -> None:
    assert canonical_dataset_column("cores", "skew_30d") == ("cores", "skew_30d")
    assert canonical_dataset_column("cores", "iv_pctile_1y") == ("cores", "iv_pctile_1y")
    # Only the {5,10,20,60} windows are aliased — hv_30d has no bars-derived twin.
    assert canonical_dataset_column("hvs", "hv_30d") == ("hvs", "hv_30d")
    assert canonical_dataset_column("", "") == ("", "")


def test_fold_is_idempotent() -> None:
    for pair in (("cores", "atm_iv_30d"), ("hvs", "hv_20d"), ("underlying_features", "hv_60d_yz")):
        once = canonical_dataset_column(*pair)
        assert canonical_dataset_column(*once) == once


def test_table_is_immutable() -> None:
    # Item assignment on the mapping fails loudly (MappingProxyType). This does
    # NOT protect against rebinding the module attribute itself — that residual
    # surface is accepted: the exact-contents pin above catches any tracked
    # change, and a runtime rebinding is out of threat model for repo code.
    with pytest.raises(TypeError):
        COLUMN_ALIASES[("cores", "skew_30d")] = ("iv_surface", "skew_30d")  # type: ignore[index]
