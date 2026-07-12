"""P1.4 column-alias registry — table pins + fold semantics.

The alias table widens/narrows the moratorium key-space, so its exact contents
are pinned here (changes are LOCK-governed, like ``EDGE_SPECS``). The
cross-vocabulary collision behaviour through ``occupied_column_keys`` /
``validate_generated_proposal`` is covered in ``test_generated_hypothesis.py``.
"""

from __future__ import annotations

import pytest

from optionsr.agents.research.column_aliases import COLUMN_ALIASES, canonical_dataset_column


def test_table_is_exactly_the_three_atm_iv_twins() -> None:
    # Scope pin (data_dictionary.md alias note): the 30/60/90d ATM-IV twins and
    # NOTHING else. skew_30d and iv_pctile_1y are deliberately absent (different
    # estimators / percentile baselines). Any change here is a LOCK-governed
    # widening/narrowing of the moratorium key-space.
    assert dict(COLUMN_ALIASES) == {
        ("cores", "atm_iv_30d"): ("iv_surface", "atm_iv_30d"),
        ("cores", "atm_iv_60d"): ("iv_surface", "atm_iv_60d"),
        ("cores", "atm_iv_90d"): ("iv_surface", "atm_iv_90d"),
    }


def test_fold_legacy_to_canonical() -> None:
    assert canonical_dataset_column("cores", "atm_iv_30d") == ("iv_surface", "atm_iv_30d")
    assert canonical_dataset_column("cores", "atm_iv_60d") == ("iv_surface", "atm_iv_60d")
    assert canonical_dataset_column("cores", "atm_iv_90d") == ("iv_surface", "atm_iv_90d")


def test_identity_for_non_aliased_pairs() -> None:
    assert canonical_dataset_column("cores", "skew_30d") == ("cores", "skew_30d")
    assert canonical_dataset_column("cores", "iv_pctile_1y") == ("cores", "iv_pctile_1y")
    assert canonical_dataset_column("hvs", "hv_5d") == ("hvs", "hv_5d")
    assert canonical_dataset_column("", "") == ("", "")


def test_fold_is_idempotent() -> None:
    once = canonical_dataset_column("cores", "atm_iv_30d")
    assert canonical_dataset_column(*once) == once


def test_table_is_immutable() -> None:
    # Item assignment on the mapping fails loudly (MappingProxyType). This does
    # NOT protect against rebinding the module attribute itself — that residual
    # surface is accepted: the exact-contents pin above catches any tracked
    # change, and a runtime rebinding is out of threat model for repo code.
    with pytest.raises(TypeError):
        COLUMN_ALIASES[("cores", "skew_30d")] = ("iv_surface", "skew_30d")  # type: ignore[index]
