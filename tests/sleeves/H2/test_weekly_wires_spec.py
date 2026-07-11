"""Weekly-Wires spec / etch / registry pins (PR-SYS-WIRES-046).

The pre-registration trio every system PR ships: a spec.yaml that validates
through ``sleeves/_spec.py``, a byte-identical etch under
``feature_registry/strategy_charter_v2/H2/``, and a SHA-256 pin in
``optionsr_logs/decisions/lock_manifest.txt`` (LOCK-034 D5) — plus the live
``SYSTEM_SCORES`` registry entry and its lake-only contract.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import pandas as pd

from optionsr.sleeves._bars import BAR_COLUMNS
from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.weekly_wires.primary_model import (
    SCORE_COLUMNS,
    WEIGHTS,
    score_frame,
)
from optionsr.sleeves.registry import SYSTEM_SCORES, load_system_scores

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/weekly_wires/spec.yaml"
_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H2/weekly_wires.yaml"
_MANIFEST = _REPO_ROOT / "optionsr_logs/decisions/lock_manifest.txt"


def test_spec_validates_and_pins_the_preregistration() -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.system_id == "weekly_wires"
    assert spec.book == "H2"
    assert spec.dataset == "system:weekly_wires"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">"
    # Grid from day one (the #155/#156 lessons): never a bare threshold.
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert spec.expected_events_per_year == (30.0, 120.0)
    assert spec.primary_structure == "put_credit_vertical"
    assert spec.structures == ("put_credit_vertical", "long_call")
    assert spec.mechanism_required is True


def test_spec_universe_is_policy_declared() -> None:
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: the etched 22-ETF list is
    # superseded by the constitutional liquid_chain policy (LOCK-048 D2 +
    # Charter §6.1), resolved to concrete tickers by the campaign runner
    # as-of each campaign's discovery-window end.
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.universe_policy == "liquid_chain"
    assert spec.universe == ()


def test_weights_are_the_preregistered_formula() -> None:
    assert WEIGHTS == {
        "trend_qual": 0.30,
        "level_proximity": 0.45,
        "first_test": 0.25,
    }
    assert sum(WEIGHTS.values()) == 1.0


def test_etched_charter_is_byte_identical_to_the_sleeve_spec() -> None:
    assert _ETCHED.exists(), "etch the spec under feature_registry/strategy_charter_v2/H2/"
    assert _ETCHED.read_bytes() == _SLEEVE_SPEC.read_bytes()


def test_etched_charter_is_hash_pinned_in_lock_manifest() -> None:
    pinned = None
    for raw in _MANIFEST.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if match and match.group(2).endswith("strategy_charter_v2/H2/weekly_wires.yaml"):
            pinned = match.group(1)
    assert pinned is not None, "weekly_wires etch is not pinned in lock_manifest.txt"
    assert pinned == hashlib.sha256(_ETCHED.read_bytes()).hexdigest()


def test_registry_entry_is_live_and_lake_only() -> None:
    assert "weekly_wires" in SYSTEM_SCORES
    frame = load_system_scores(
        "SPY",
        "system:weekly_wires",
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
    )
    # CI has no local lake -> empty frame (never a fetch); a local cache may
    # return rows, in which case the score is bounded by construction.
    assert list(frame.columns) == list(SCORE_COLUMNS)
    if len(frame):
        assert float(frame["system_score"].min()) >= 0.0
        assert float(frame["system_score"].max()) <= 100.0


def test_empty_bars_yield_an_empty_score_frame() -> None:
    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = score_frame(
        "SPY",
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        bars_loader=empty_loader,
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0
