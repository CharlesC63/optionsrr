"""TrueMomentum spec, etching, and wiring pins (TrueMomentum encoding, 2026-08-01).

The proposed spec.yaml validates through the typed loader, its etched copy
under ``feature_registry/strategy_charter_v2/H3/`` is byte-identical, the
deck constants in the feature code are the operator's published values, and
the registry entry is live (hermetically: no bars cache in CI, so the
production score function returns an EMPTY frame — lake-only, never a
fetch). The lock_manifest.txt hash pin is OPERATOR-PENDING (the manifest is
operator-only, LOCK-040 am-003) — that test xfails until the operator
ratifies the etching.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import pytest

from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H3.true_momentum.features import (
    ATR_LENGTH,
    BULL_TIER_MAX,
    BULL_TIER_MIN,
    MAX_TIER_MIN,
    ZONE_ATR_MULT_EMA10,
    ZONE_ATR_MULT_EMA20,
)
from optionsr.sleeves.H3.true_momentum.primary_model import SCORE_COLUMNS
from optionsr.sleeves.registry import SYSTEM_SCORES, load_system_scores

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H3/true_momentum/spec.yaml"
_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H3/true_momentum.yaml"
_MANIFEST = _REPO_ROOT / "optionsr_logs/decisions/lock_manifest.txt"


def test_spec_validates_and_pins_the_proposal() -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.system_id == "true_momentum"
    assert spec.book == "H3"
    assert spec.dataset == "system:true_momentum"
    assert spec.trigger_column == "system_score"
    # The grid is the deck's OWN two published trigger tiers, per the
    # operative ThinkScript (ORIGINALS_thinkscript.md:1351-1352): 75 = the
    # BullPullback band lower bound (">= 75", inclusive), 95 = the
    # MaxBullPullback bound (">= 95", inclusive — the operative code, not the
    # slide-prose "> 95"). ">=" matches both operative bounds; ">= 95"
    # selects exactly the new-bubble days whose totalScore sits in the
    # Max-Bull band.
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (75.0, 95.0)
    # OPERATOR-PENDING placeholder (deck prints no frequency numbers) —
    # copied from the sibling H3 etching as scaffold; the operator sets it.
    assert spec.expected_events_per_year == (20.0, 80.0)
    assert spec.primary_structure == "long_call"
    assert spec.structures == ("long_call", "debit_vertical", "put_credit_vertical")
    assert spec.mechanism_required is True


def test_spec_universe_is_policy_declared() -> None:
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: universe by the
    # constitutional liquid_chain policy (LOCK-048 D2 + Charter §6.1),
    # resolved to concrete tickers by the campaign runner as-of each
    # campaign's discovery-window end — never a deck scan roster.
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.universe_policy == "liquid_chain"
    assert spec.universe == ()


def test_constants_are_the_deck_published_values() -> None:
    # LOCK-040 D6.1: every constant is the operator's published deck value,
    # reproduced from the OPERATIVE ThinkScript (docs/indicators/originals/
    # ORIGINALS_thinkscript.md:1341-1343 inputs, :1351-1352 bands — it
    # outranks slide prose). There is deliberately NO weights dict — the
    # trigger is the study's own conjunction + edge gate.
    assert BULL_TIER_MIN == 75.0  # :1352 ">= 75", inclusive
    assert BULL_TIER_MAX == 100.0  # :1352 "< 100", exclusive (NOT the slide "75-94")
    assert MAX_TIER_MIN == 95.0  # :1351 ">= 95", inclusive (NOT the slide "> 95")
    assert ZONE_ATR_MULT_EMA10 == 0.33  # :1342 ATRMult10
    assert ZONE_ATR_MULT_EMA20 == 0.45  # :1343 ATRMult20
    assert ATR_LENGTH == 14  # :1341 ATRLength


def test_etched_charter_is_byte_identical_to_the_sleeve_spec() -> None:
    assert _ETCHED.exists(), "v2 etching missing (LOCK-034 D5)"
    assert _ETCHED.read_bytes() == _SLEEVE_SPEC.read_bytes()


@pytest.mark.xfail(
    strict=False,
    reason=(
        "OPERATOR-PENDING: lock_manifest.txt is operator-only (LOCK-040 "
        "am-003); the SHA-256 pin for the true_momentum etching lands with "
        "the operator's ratification, not with the encoding PR"
    ),
)
def test_etched_charter_is_hash_pinned_in_lock_manifest() -> None:
    pinned = None
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if m and m.group(2).endswith("strategy_charter_v2/H3/true_momentum.yaml"):
            pinned = m.group(1)
    assert pinned is not None, "etched true_momentum.yaml is not pinned in lock_manifest.txt"
    assert pinned == hashlib.sha256(_ETCHED.read_bytes()).hexdigest()


def test_registry_entry_is_live_and_lake_only() -> None:
    assert "true_momentum" in SYSTEM_SCORES
    # HERMETIC by construction: route through the registry seam with an
    # injected empty-bars loader. This proves the registry wiring and the
    # frame contract without touching the lake — the uninjected production
    # path is environment-dependent (a bars cache-miss constructs an S3
    # client via the optionsrr profile, absent in CI; caught on PR #321's
    # pytest run 2026-08-02). Score bounds are pinned by the components
    # suite; empty-bars honesty by test_empty_bars_yield_an_empty_score_frame.
    import pandas as pd

    from optionsr.sleeves._bars import BAR_COLUMNS

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = load_system_scores(
        "SPY",
        "system:true_momentum",
        start=dt.date(2023, 1, 1),
        end=dt.date(2023, 3, 1),
        bars_loader=empty_loader,
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0


def test_empty_bars_yield_an_empty_score_frame() -> None:
    # The hermetic form of lake-only behavior: a cache miss (empty bars)
    # yields an empty frame with the contract columns — no fabrication.
    import pandas as pd

    from optionsr.sleeves._bars import BAR_COLUMNS
    from optionsr.sleeves.H3.true_momentum.primary_model import score_frame

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = score_frame(
        "SPY", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1), bars_loader=empty_loader
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0
