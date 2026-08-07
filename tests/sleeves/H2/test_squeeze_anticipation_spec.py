"""squeeze_anticipation spec, etching, and wiring pins (encoding, 2026-08-07).

The proposed spec.yaml validates through the typed loader, its etched copy
under ``feature_registry/strategy_charter_v2/H2/`` is byte-identical, the
feature code introduces no un-sourced constants (the components suite pins
the twin defaults), and the registry entry is live — HERMETICALLY, via the
injected empty-bars loader seam (the 98aaf1c convention: the uninjected
production path is environment-dependent — a bars cache-miss constructs an
S3 client via the optionsrr profile, absent in CI). The lock_manifest.txt
hash pin for the new etching is OPERATOR-PENDING (the manifest is
operator-only, LOCK-040 am-003) — that test xfails until the operator
ratifies, and the LOCK-023 drift gate flags the new etching BY DESIGN until
then (the tenx/monster_momo unpinned-etching precedent).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import pytest

from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.squeeze_anticipation.features import FEATURE_COLUMNS
from optionsr.sleeves.H2.squeeze_anticipation.primary_model import SCORE_COLUMNS
from optionsr.sleeves.registry import SYSTEM_SCORES, load_system_scores

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/squeeze_anticipation/spec.yaml"
_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H2/squeeze_anticipation.yaml"
_MANIFEST = _REPO_ROOT / "optionsr_logs/decisions/lock_manifest.txt"


def test_spec_validates_and_pins_the_proposal() -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.system_id == "squeeze_anticipation"
    # Book H2 is a PROPOSAL flagged OPERATOR-CONFIRM in the etching header
    # (H2 vs H3 is NOT settled): the testimony's credit/debit-spread mix and
    # the days-to-two-weeks resolution of a squeeze-anticipation entry fit
    # H2's structure profile; the compression-family sibling (Squeeze-Ultra)
    # is rostered H3 — the operator confirms at ratification.
    assert spec.book == "H2"
    assert spec.dataset == "system:squeeze_anticipation"
    assert spec.trigger_column == "system_score"
    # SCALAR threshold — the taught conjunction is a signed boolean, so the
    # score is its signed indicator function and 1 is the indicator
    # function's own value, not a tuned threshold; no score bands exist in
    # the testimony, so there is no grid to pre-register (the monster_momo/
    # tenx precedent). ">= 1" campaigns the LONG side; the -1 bearish mirror
    # is encoded per the testimony ("Both sides") but its campaign is a
    # separate operator prereg (spec header item).
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    # OPERATOR-PENDING placeholder (the testimony names no frequency) —
    # copied from the sibling etchings as scaffold; the operator sets it.
    assert spec.expected_events_per_year == (20.0, 80.0)
    # Structure menu = the testimony's own list (item 5: "long calls/puts,
    # debit spreads/ credit spreads"), primary first: long_call is the
    # long-trigger expression with a wired engine; the rest document the
    # taught menu for operator seed-table calls (delta/DTE = OPERATOR-SETS).
    assert spec.primary_structure == "long_call"
    assert spec.structures == (
        "long_call",
        "long_put",
        "debit_vertical",
        "put_debit_vertical",
        "put_credit_vertical",
        "call_credit_vertical",
    )
    assert spec.mechanism_required is True


def test_spec_universe_is_policy_declared() -> None:
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: universe by the
    # constitutional liquid_chain policy (LOCK-048 D2 + Charter §6.1),
    # resolved by the campaign runner — the testimony names no universe.
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.universe_policy == "liquid_chain"
    assert spec.universe == ()


def test_exit_policy_documents_fade_as_operator_pending() -> None:
    # "exit on signal fade" (testimony item 5) is DOCUMENTED, not simulated
    # (sleeves/_spec.py exit-policy honesty note); the fade predicate itself
    # is OPERATOR-PENDING and the candidate fade features (histogram turn,
    # arrow flip, squeeze fire) ride the score frame for the future exit
    # study.
    spec = load_system_spec(_SLEEVE_SPEC)
    assert "fade" in spec.exit_policy.lower()
    assert "operator-pending" in spec.exit_policy.lower()


def test_score_columns_carry_the_trigger_and_confirmation_surface() -> None:
    # The trigger components (compression state, adverse-momentum flags,
    # the encoded daily regime legs, the RAF ready states, the carried
    # arrow directions) and the D2 confirmation/fade surface (squeeze
    # ladder + release, raw histogram, the flagged-alternative stack
    # reading, raw arrows + recency counters, HiLo thrust) ride the score
    # frame as named columns.
    assert SCORE_COLUMNS[0] == "trade_date"
    assert SCORE_COLUMNS[1] == "system_score"
    for col in (
        "squeeze_on",
        "hist_falling",
        "hist_rising",
        "regime_bull",
        "regime_bear",
        "raf_ready_buy",
        "raf_ready_sell",
        "raf_arrow_dir",
        "hilo_arrow_dir",
        "squeeze_type",
        "squeeze_released",
        "histogram",
        "squeeze_is_bullish",
        "ema_stack_state",
        "raf_sc",
        "raf_arrow",
        "bars_since_raf_arrow",
        "hilo_arrow",
        "bars_since_hilo_arrow",
        "hilo_thrust",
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
        "am-003); the pin for the squeeze_anticipation etching lands with "
        "the operator's ratification, not with this PR (the tenx/"
        "monster_momo unpinned-etching precedent — the LOCK-023 drift gate "
        "stays red on this file BY DESIGN until then)"
    ),
)
def test_etched_charter_is_hash_pinned_in_lock_manifest() -> None:
    pinned = None
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if m and m.group(2).endswith("strategy_charter_v2/H2/squeeze_anticipation.yaml"):
            pinned = m.group(1)
    assert pinned is not None, "etched squeeze_anticipation.yaml is not pinned in lock_manifest.txt"
    assert pinned == hashlib.sha256(_ETCHED.read_bytes()).hexdigest()


def test_registry_entry_is_live_and_lake_only() -> None:
    assert "squeeze_anticipation" in SYSTEM_SCORES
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
        "system:squeeze_anticipation",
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
    from optionsr.sleeves.H2.squeeze_anticipation.primary_model import score_frame

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = score_frame(
        "SPY", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1), bars_loader=empty_loader
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0
