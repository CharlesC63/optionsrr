"""Monster-MOMO spec, etching, and wiring pins (monster_momo encoding, 2026-08-02).

The proposed spec.yaml validates through the typed loader, its etched copy
under ``feature_registry/strategy_charter_v2/H1/`` is byte-identical, the
deck constants in the feature code are the operator's published values, and
the registry entry is live — HERMETICALLY, via the injected empty-bars
loader seam (the 98aaf1c convention: the uninjected production path is
environment-dependent — a bars cache-miss constructs an S3 client via the
optionsrr profile, absent in CI). The lock_manifest.txt hash pin is
OPERATOR-PENDING (the manifest is operator-only, LOCK-040 am-003) — that
test xfails until the operator ratifies the etching, and the LOCK-023 drift
gate flags the unpinned etching BY DESIGN until then.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import pytest

from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H1.monster_momo.features import (
    EMA_ENTRY_LENGTH,
    EMA_TRAIL_LENGTH,
    FEATURE_COLUMNS,
)
from optionsr.sleeves.H1.monster_momo.primary_model import SCORE_COLUMNS
from optionsr.sleeves.registry import SYSTEM_SCORES, load_system_scores

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H1/monster_momo/spec.yaml"
_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H1/monster_momo.yaml"
_MANIFEST = _REPO_ROOT / "optionsr_logs/decisions/lock_manifest.txt"


def test_spec_validates_and_pins_the_proposal() -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.system_id == "monster_momo"
    assert spec.book == "H1"
    assert spec.dataset == "system:monster_momo"
    assert spec.trigger_column == "system_score"
    # SCALAR threshold — the deck's scan is a boolean, so the score is its
    # indicator function and 1 is the indicator function's own value, not a
    # tuned threshold; no score bands exist in the source, so there is no
    # grid to pre-register (contrast the TM deck's own two published tiers).
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    # OPERATOR-PENDING placeholder (deck prints no per-name frequency
    # numbers; "rare" language suggests the operator may set it lower) —
    # copied from the sibling etchings as scaffold; the operator sets it.
    assert spec.expected_events_per_year == (20.0, 80.0)
    # Primary = debit vertical (the memo's encodable-now swing lane); the
    # deck's short-DTE long calls are the menu alternate. DTE/delta numbers
    # are operator seed-table calls (spec header item 3).
    assert spec.primary_structure == "debit_vertical"
    assert spec.structures == ("debit_vertical", "long_call")
    assert spec.mechanism_required is True


def test_spec_universe_is_policy_declared() -> None:
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: universe by the
    # constitutional liquid_chain policy (LOCK-048 D2 + Charter §6.1),
    # resolved by the campaign runner — never the deck's scan filters
    # ($20 / 1M vol / $1B mcap / Weeklys, slides 28/37/42/44).
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.universe_policy == "liquid_chain"
    assert spec.universe == ()


def test_constants_are_the_deck_published_values() -> None:
    # LOCK-040 D6.1: deck values, reproduced (see features.py citations).
    # There is deliberately NO weights dict and NO composite magnitude — the
    # deck publishes neither (primary_model.py docstring).
    assert EMA_ENTRY_LENGTH == 8  # b7c2499 / docs/sleeves/catalog.md:47
    assert EMA_TRAIL_LENGTH == 21  # "trail the 21 EMA", slides 18-19/67/80


def test_score_columns_carry_the_confirmation_surface() -> None:
    # The D2 confirmation features (grey/GBTS, fib pocket, squeeze, EMA8/21)
    # and the dual-role MomentumReversal wiring (slide 70: exit signal AND
    # reversal-entry surface) ride the score frame as named columns.
    assert SCORE_COLUMNS[0] == "trade_date"
    assert SCORE_COLUMNS[1] == "system_score"
    for col in (
        "grey",
        "in_pocket_bull",
        "close_in_pocket_bull",
        "squeeze_type",
        "ema8_above_rising",
        "close_above_ema21",
        "ema8_gt_ema21",
        "mr_signal",
        "bars_since_mc_buy",
    ):
        assert col in FEATURE_COLUMNS
        assert col in SCORE_COLUMNS


def test_etched_charter_is_byte_identical_to_the_sleeve_spec() -> None:
    assert _ETCHED.exists(), "v2 etching missing (LOCK-034 D5)"
    assert _ETCHED.read_bytes() == _SLEEVE_SPEC.read_bytes()


@pytest.mark.xfail(
    strict=False,
    reason=(
        "OPERATOR-PENDING: lock_manifest.txt is operator-only (LOCK-040 "
        "am-003); the SHA-256 pin for the monster_momo etching lands with "
        "the operator's ratification, not with the encoding PR"
    ),
)
def test_etched_charter_is_hash_pinned_in_lock_manifest() -> None:
    pinned = None
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if m and m.group(2).endswith("strategy_charter_v2/H1/monster_momo.yaml"):
            pinned = m.group(1)
    assert pinned is not None, "etched monster_momo.yaml is not pinned in lock_manifest.txt"
    assert pinned == hashlib.sha256(_ETCHED.read_bytes()).hexdigest()


def test_registry_entry_is_live_and_lake_only() -> None:
    assert "monster_momo" in SYSTEM_SCORES
    # HERMETIC by construction (98aaf1c convention): route through the
    # registry seam with an injected empty-bars loader. This proves the
    # registry wiring and the frame contract without touching the lake —
    # the uninjected production path is environment-dependent (bars
    # cache-miss -> S3 client via the optionsrr profile, absent in CI).
    import pandas as pd

    from optionsr.sleeves._bars import BAR_COLUMNS

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = load_system_scores(
        "SPY",
        "system:monster_momo",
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
    from optionsr.sleeves.H1.monster_momo.primary_model import score_frame

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = score_frame(
        "SPY", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1), bars_loader=empty_loader
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0
