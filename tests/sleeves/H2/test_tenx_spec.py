"""tenx spec, etching, and wiring pins (tenx encoding, 2026-08-02).

The proposed spec.yaml validates through the typed loader, its etched copy
under ``feature_registry/strategy_charter_v2/H2/`` is byte-identical, the
constants in the feature code are the operative studies' published values,
and the registry entry is live — HERMETICALLY, via the injected empty-bars
loader seam (the 98aaf1c convention: the uninjected production path is
environment-dependent — a bars cache-miss constructs an S3 client via the
optionsrr profile, absent in CI). The lock_manifest.txt hash RE-pin for the
2026-08-04 third-bar amendment is OPERATOR-PENDING (the manifest is
operator-only, LOCK-040 am-003; the standing pin records the FIRST
encoding) — that test xfails until the operator re-ratifies, and the
LOCK-023 drift gate flags the amended etching BY DESIGN until then (the
weekly_wires am-004 precedent).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import pytest

from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.tenx.features import FEATURE_COLUMNS
from optionsr.sleeves.H2.tenx.primary_model import SCORE_COLUMNS
from optionsr.sleeves.registry import SYSTEM_SCORES, load_system_scores

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/tenx/spec.yaml"
_ETCHED = _REPO_ROOT / "feature_registry/strategy_charter_v2/H2/tenx.yaml"
_MANIFEST = _REPO_ROOT / "optionsr_logs/decisions/lock_manifest.txt"


def test_spec_validates_and_pins_the_proposal() -> None:
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.system_id == "tenx"
    assert spec.book == "H2"
    assert spec.dataset == "system:tenx"
    assert spec.trigger_column == "system_score"
    # SCALAR threshold — the ruling's conjunction is a signed boolean, so
    # the score is its signed indicator function and 1 is the indicator
    # function's own value, not a tuned threshold; no score bands exist in
    # the source, so there is no grid to pre-register (the monster_momo
    # precedent). ">= 1" campaigns the LONG side; the -1 short side is
    # encoded per the ruling but its campaign is a separate operator prereg
    # (spec header item 4).
    assert spec.trigger_op == ">="
    assert spec.trigger_threshold == 1.0
    assert spec.trigger_threshold_grid is None
    # OPERATOR-PENDING placeholder (the deck prints no per-name Setup-#1
    # frequency numbers) — copied from the sibling etchings as scaffold;
    # the operator sets it.
    assert spec.expected_events_per_year == (20.0, 80.0)
    # Primary = long_call (the deck's Setup-#1 momentum expression: stock or
    # ITM call near delta 70, s.55/63); long_put documents the short-side
    # mirror expression (s.60/63). Delta/DTE numbers are operator seed-table
    # calls (spec header item 5).
    assert spec.primary_structure == "long_call"
    assert spec.structures == ("long_call", "long_put")
    assert spec.mechanism_required is True


def test_spec_universe_is_policy_declared() -> None:
    # SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10: universe by the
    # constitutional liquid_chain policy (LOCK-048 D2 + Charter §6.1),
    # resolved by the campaign runner — never the deck's scan filters
    # ($20 / 100k vol / $600M mcap / optionable, s.123).
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.universe_policy == "liquid_chain"
    assert spec.universe == ()


def test_score_columns_carry_the_trigger_and_confirmation_surface() -> None:
    # The trigger components (third-bar flags + arrow direction — the
    # 2026-08-04 third-bar amendment), the streak surface (run counters +
    # the streak-#1 transition markers), and the D2 confirmation features
    # (conviction dots, yellow no-go, ADX, raw arrow recency) ride the
    # score frame as named columns.
    assert SCORE_COLUMNS[0] == "trade_date"
    assert SCORE_COLUMNS[1] == "system_score"
    for col in (
        "third_green",
        "third_red",
        "holb_dir",
        "green_run",
        "red_run",
        "into_green",
        "into_red",
        "tenx_color",
        "yellow_state",
        "pdot",
        "conviction_dot",
        "volume_pct",
        "adx",
        "holb_arrow",
        "bars_since_holb_arrow",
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
        "am-003); the LOCK-023-era pin records the FIRST (first-transition) "
        "encoding, and the re-pin for the 2026-08-04 third-bar amendment "
        "lands with the operator's re-ratification, not with this PR (the "
        "weekly_wires am-004 re-pin precedent)"
    ),
)
def test_etched_charter_is_hash_pinned_in_lock_manifest() -> None:
    pinned = None
    for raw in _MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", raw.strip())
        if m and m.group(2).endswith("strategy_charter_v2/H2/tenx.yaml"):
            pinned = m.group(1)
    assert pinned is not None, "etched tenx.yaml is not pinned in lock_manifest.txt"
    assert pinned == hashlib.sha256(_ETCHED.read_bytes()).hexdigest()


def test_registry_entry_is_live_and_lake_only() -> None:
    assert "tenx" in SYSTEM_SCORES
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
        "system:tenx",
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
    from optionsr.sleeves.H2.tenx.primary_model import score_frame

    empty_loader = lambda *_a, **_k: pd.DataFrame({c: [] for c in BAR_COLUMNS})  # noqa: E731
    frame = score_frame(
        "SPY", start=dt.date(2023, 1, 1), end=dt.date(2023, 3, 1), bars_loader=empty_loader
    )
    assert list(frame.columns) == list(SCORE_COLUMNS)
    assert len(frame) == 0
