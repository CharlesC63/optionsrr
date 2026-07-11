"""RAF-full spec, etching, and wiring pins (PR-SYS-RAF-047).

The pre-registered spec.yaml validates through the typed loader, its etched
copy under ``feature_registry/strategy_charter_v2/H2/`` is byte-identical and
hash-pinned in ``lock_manifest.txt`` (LOCK-034 D5), and the registry entry is
live (hermetically: no bars cache in CI, so the production score function
returns an EMPTY frame — lake-only, never a fetch).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.raf_full.primary_model import SCORE_COLUMNS, WEIGHTS
from optionsr.sleeves.registry import SYSTEM_SCORES, load_system_scores

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/raf_full/spec.yaml"
_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H2/raf_full.yaml"
_MANIFEST = _REPO_ROOT / "optionsr_logs/decisions/lock_manifest.txt"


def test_spec_validates_and_pins_the_preregistration() -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.system_id == "raf_full"
    assert spec.book == "H2"
    assert spec.dataset == "system:raf_full"
    assert spec.trigger_column == "system_score"
    assert spec.trigger_op == ">"
    # Grid from day one (the #155/#156 lessons — never a bare threshold).
    assert spec.trigger_threshold is None
    assert spec.trigger_threshold_grid == (50.0, 55.0, 60.0, 65.0, 70.0)
    assert spec.expected_events_per_year == (15.0, 60.0)
    assert spec.primary_structure == "debit_vertical"
    assert spec.structures == ("debit_vertical", "long_call")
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
        "exhaustion_sequence": 0.50,
        "oscillator_depth": 0.30,
        "no_squeeze": 0.20,
    }


def test_etched_charter_is_byte_identical_to_the_sleeve_spec() -> None:
    assert _ETCHED.exists(), "v2 etching missing (LOCK-034 D5)"
    assert _ETCHED.read_bytes() == _SLEEVE_SPEC.read_bytes()


def test_etched_charter_is_hash_pinned_in_lock_manifest() -> None:
    pinned = None
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if m and m.group(2).endswith("strategy_charter_v2/H2/raf_full.yaml"):
            pinned = m.group(1)
    assert pinned is not None, "etched raf_full.yaml is not pinned in lock_manifest.txt"
    assert pinned == hashlib.sha256(_ETCHED.read_bytes()).hexdigest()


def test_registry_entry_is_live_and_lake_only() -> None:
    assert "raf_full" in SYSTEM_SCORES
    # The production path is cache-only: with no bars cache (CI) it returns an
    # EMPTY score frame; with a local cache it returns bounded daily scores.
    # Either way it must return the registry frame contract and never fetch.
    frame = load_system_scores(
        "SPY", "system:raf_full", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1)
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    if len(frame):
        assert float(frame["system_score"].min()) >= 0.0
        assert float(frame["system_score"].max()) <= 100.0


def test_empty_bars_yield_an_empty_score_frame() -> None:
    # The hermetic form of lake-only behavior: a cache miss (empty bars)
    # yields an empty frame with the contract columns — no fabrication.
    import pandas as pd

    from optionsr.sleeves._bars import BAR_COLUMNS
    from optionsr.sleeves.H2.raf_full.primary_model import score_frame

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = score_frame(
        "SPY", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1), bars_loader=empty_loader
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0
