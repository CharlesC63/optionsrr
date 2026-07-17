"""P3.1 mine-until-dry guard tests (HANDOFF §SESSION-9 amendment 2).

Covers the amendment-2 two-condition matrix (coverage-advanced x dry-count),
the SKIPPED_DRY ledger-row shape, the durable-token round trip through the
P3.2 ledger writer, and the first-tick-must-RUN regression against the REAL
committed coverage registry (read-only).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from optionsr.agents.research.cycle_ledger import CycleLedgerRow, append_cycle_ledger_row
from optionsr.agents.research.dry_guard import (
    DRY_CYCLES_REQUIRED,
    SKIPPED_DRY,
    coverage_advanced,
    evaluate_dry_guard,
    fingerprint_token,
    parse_fingerprint_token,
    read_completed_cycle_records,
    read_coverage_fingerprint,
)
from optionsr.agents.research.windows import WindowDerivationError

_REPO = Path(__file__).resolve().parents[3]
_REAL_REGISTRY = _REPO / "config" / "data_coverage.yaml"


def _write_registry(
    path: Path,
    *,
    strikes: tuple[str, str] = ("2007-01-03", "2026-06-24"),
    bars: tuple[str, str] = ("2016-07-05", "2026-07-02"),
    iv_surface: tuple[str, str] = ("2007-01-03", "2026-06-24"),
    last_updated: str = "2026-07-15",
    extra: dict[str, tuple[str, str]] | None = None,
) -> Path:
    lines = [f'last_updated: "{last_updated}"', "datasets:"]
    blocks = {"strikes": strikes, "bars": bars, "iv_surface": iv_surface, **(extra or {})}
    for name, (start, end) in blocks.items():
        lines += [
            f"  {name}:",
            f'    coverage_start: "{start}"',
            f'    coverage_end: "{end}"',
        ]
    lines += ["gaps: []", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _append_completed(
    ledger: Path, *, cid: str, token: str, novel: int, disposition: str = "COMPLETED"
) -> None:
    append_cycle_ledger_row(
        ledger,
        CycleLedgerRow(
            cid=cid,
            admits=novel,
            halts=0,
            budget="month=2026-07",
            disposition=disposition,
            event="cycle_tick",
            detail="quant_army; spawns=3",
            coverage_asof=token,
            novel_admits=novel,
        ),
    )


def _write_prereg(prereg_dir: Path, *, committed: str = "2026-07-10T16:40:16.557961+00:00") -> None:
    prereg_dir.mkdir(parents=True, exist_ok=True)
    (prereg_dir / "PREREG-CAMP-54e484f5a8b54505.md").write_text(
        "# PREREG CAMP-54e484f5a8b54505\n\n"
        f"**Committed:** {committed}\n"
        "**Hypothesis:** H-42dc821f\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# fingerprint primitives
# ---------------------------------------------------------------------------


def test_fingerprint_token_round_trip(tmp_path: Path) -> None:
    registry = _write_registry(tmp_path / "cov.yaml")
    fp = read_coverage_fingerprint(registry)
    token = fingerprint_token(fp)
    assert parse_fingerprint_token(token) == fp
    # Sorted, delimiter-safe (no pipes/semicolons that would break the detail cell).
    assert ";" not in token and "|" not in token
    assert token.index("bars:") < token.index("iv_surface:") < token.index("strikes:")


def test_coverage_advanced_semantics() -> None:
    base = {"strikes": (date(2022, 1, 3), date(2026, 6, 24))}
    same = {"strikes": (date(2022, 1, 3), date(2026, 6, 24))}
    assert coverage_advanced(same, base) is False
    # Mirror top-up: later coverage_end advances.
    assert coverage_advanced({"strikes": (date(2022, 1, 3), date(2026, 7, 24))}, base) is True
    # Deep backfill: earlier coverage_start advances (the 2007 strikes window).
    assert coverage_advanced({"strikes": (date(2007, 1, 3), date(2026, 6, 24))}, base) is True
    # A newly stamped dataset advances (Phase-B underlying_features class).
    assert (
        coverage_advanced(
            {**same, "underlying_features": (date(2016, 7, 5), date(2026, 7, 2))}, base
        )
        is True
    )
    # Narrowed or removed coverage is NOT an advance (nothing new to mine).
    assert coverage_advanced({"strikes": (date(2023, 1, 3), date(2026, 6, 24))}, base) is False
    assert coverage_advanced({}, base) is False


def test_read_coverage_fingerprint_fails_loud_when_registry_missing(tmp_path: Path) -> None:
    with pytest.raises(WindowDerivationError):
        read_coverage_fingerprint(tmp_path / "absent.yaml")


def test_read_coverage_fingerprint_includes_extra_stamped_datasets(tmp_path: Path) -> None:
    registry = _write_registry(
        tmp_path / "cov.yaml", extra={"underlying_features": ("2016-07-05", "2026-07-02")}
    )
    fp = read_coverage_fingerprint(registry)
    assert fp["underlying_features"] == (date(2016, 7, 5), date(2026, 7, 2))


# ---------------------------------------------------------------------------
# the amendment-2 matrix: coverage-advanced x dry-count
# ---------------------------------------------------------------------------


def test_frozen_coverage_and_three_dry_cycles_parks_skipped_dry(tmp_path: Path) -> None:
    """(a) not advanced AND (b) 3 consecutive zero-novel -> SKIP (the only skip cell)."""
    registry = _write_registry(tmp_path / "cov.yaml")
    token = fingerprint_token(read_coverage_fingerprint(registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    for i in range(DRY_CYCLES_REQUIRED):
        _append_completed(ledger, cid=f"ARMY-{i}", token=token, novel=0)

    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is False
    assert decision.coverage_advanced is False
    assert decision.consecutive_zero_novel == DRY_CYCLES_REQUIRED
    assert "zero novel" in decision.reason


def test_frozen_coverage_but_short_dry_streak_runs(tmp_path: Path) -> None:
    """(a) not advanced but (b) only 2/3 dry -> RUN (mine until dry)."""
    registry = _write_registry(tmp_path / "cov.yaml")
    token = fingerprint_token(read_coverage_fingerprint(registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    for i in range(DRY_CYCLES_REQUIRED - 1):
        _append_completed(ledger, cid=f"ARMY-{i}", token=token, novel=0)

    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is True
    assert decision.coverage_advanced is False
    assert decision.consecutive_zero_novel == DRY_CYCLES_REQUIRED - 1
    assert "mine until dry" in decision.reason


def test_advanced_coverage_runs_even_with_dry_history(tmp_path: Path) -> None:
    """(a) advanced -> RUN regardless of the dry count; streak resets on the new window."""
    old_registry = _write_registry(tmp_path / "old.yaml", strikes=("2022-01-03", "2026-06-24"))
    old_token = fingerprint_token(read_coverage_fingerprint(old_registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    for i in range(DRY_CYCLES_REQUIRED):
        _append_completed(ledger, cid=f"ARMY-{i}", token=old_token, novel=0)

    # Deep backfill lands: strikes coverage_start moves 2022 -> 2007.
    registry = _write_registry(tmp_path / "cov.yaml", strikes=("2007-01-03", "2026-06-24"))
    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is True
    assert decision.coverage_advanced is True
    assert decision.consecutive_zero_novel == 0  # dry cycles on the OLD window do not count
    assert "coverage advanced" in decision.reason


def test_advanced_coverage_with_novel_history_runs(tmp_path: Path) -> None:
    """(a) advanced and (b) streak short anyway -> RUN (fourth matrix cell)."""
    old_registry = _write_registry(tmp_path / "old.yaml", bars=("2016-07-05", "2026-06-01"))
    old_token = fingerprint_token(read_coverage_fingerprint(old_registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    _append_completed(ledger, cid="ARMY-0", token=old_token, novel=2, disposition="PROMOTED")

    registry = _write_registry(tmp_path / "cov.yaml")  # bars edge advanced past 2026-06-01
    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is True
    assert decision.coverage_advanced is True


def test_novel_admission_resets_the_dry_streak(tmp_path: Path) -> None:
    registry = _write_registry(tmp_path / "cov.yaml")
    token = fingerprint_token(read_coverage_fingerprint(registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    _append_completed(ledger, cid="ARMY-0", token=token, novel=0)
    _append_completed(ledger, cid="ARMY-1", token=token, novel=1)  # novelty -> streak resets
    _append_completed(ledger, cid="ARMY-2", token=token, novel=0)
    _append_completed(ledger, cid="ARMY-3", token=token, novel=0)

    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is True
    assert decision.consecutive_zero_novel == 2


# ---------------------------------------------------------------------------
# durable-record semantics (ledger rows / prereg fallback)
# ---------------------------------------------------------------------------


def test_skipped_dry_and_tokenless_rows_are_never_completed_records(tmp_path: Path) -> None:
    registry = _write_registry(tmp_path / "cov.yaml")
    token = fingerprint_token(read_coverage_fingerprint(registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    # Legacy pre-token row (P3.2 vintage) — ignored.
    append_cycle_ledger_row(
        ledger,
        CycleLedgerRow(cid="CAMP-legacy", disposition="FAIL", detail="stage=gate_fail"),
    )
    # Preflight SKIPPED / flock SKIPPED_LOCKED rows — no tokens, ignored.
    append_cycle_ledger_row(ledger, CycleLedgerRow(cid="SKIP-1", disposition="SKIPPED"))
    append_cycle_ledger_row(ledger, CycleLedgerRow(cid="LOCK-1", disposition="SKIPPED_LOCKED"))
    # A SKIPPED_DRY row carries coverage_asof for auditability but is NOT a
    # completed cycle (no novel_admits token + excluded disposition).
    append_cycle_ledger_row(
        ledger,
        CycleLedgerRow(cid="DRY-1", disposition=SKIPPED_DRY, coverage_asof=token),
    )
    _append_completed(ledger, cid="ARMY-real", token=token, novel=1)

    records = read_completed_cycle_records(ledger)
    assert [r.cid for r in records] == ["ARMY-real"]
    assert records[0].novel_admits == 1
    assert records[0].coverage_asof == token


def test_crashed_and_halted_rows_break_but_never_extend_the_streak(tmp_path: Path) -> None:
    registry = _write_registry(tmp_path / "cov.yaml")
    token = fingerprint_token(read_coverage_fingerprint(registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    for i in range(DRY_CYCLES_REQUIRED):
        _append_completed(ledger, cid=f"ARMY-{i}", token=token, novel=0)
    # A CRASHED tick (no tokens) is not a completed record — the three prior
    # dry cycles still stand and the guard may park.
    append_cycle_ledger_row(
        ledger, CycleLedgerRow(cid="ARMY-ERR-1", disposition="CRASHED", detail="boom")
    )
    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is False


def test_crashed_row_with_both_tokens_is_excluded_by_the_never_completed_filter(
    tmp_path: Path,
) -> None:
    """Second-defense filter: a CRASHED row bearing BOTH tokens is still excluded.

    The primary filter in read_completed_cycle_records is token presence; the
    belt-and-suspenders defense is the disposition check against
    ``_NEVER_COMPLETED``. Hand-write a hostile CRASHED row carrying
    ``coverage_asof=`` AND ``novel_admits=0`` (as if a future writer bug attached
    them) as the NEWEST row: were it counted it would push the streak from 2 to 3
    and PARK the guard, so RUN==True with streak==2 pins the disposition filter.
    """
    registry = _write_registry(tmp_path / "cov.yaml")
    token = fingerprint_token(read_coverage_fingerprint(registry))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    _append_completed(ledger, cid="ARMY-0", token=token, novel=0)
    _append_completed(ledger, cid="ARMY-1", token=token, novel=0)
    # Hand-written hostile row: CRASHED disposition but BOTH amendment-2 tokens
    # present in the 8-column detail cell (tokens `;`-joined, matching the
    # cycle_ledger writer's serialization). The token carries no `|`/`;`.
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write(
            f"| 2026-07-17T12:00:00Z | ARMY-CRASH-TOKENED | 0 | 1 | month=2026-07 "
            f"| CRASHED | cycle_tick | coverage_asof={token}; novel_admits=0 |\n"
        )

    # The reader drops the hostile row despite its tokens (disposition defense).
    records = read_completed_cycle_records(ledger)
    assert [r.cid for r in records] == ["ARMY-0", "ARMY-1"]

    decision = evaluate_dry_guard(
        registry_path=registry, ledger_path=ledger, prereg_dir=tmp_path / "prereg"
    )
    assert decision.run is True  # streak 2 < 3 — NOT parked
    assert decision.consecutive_zero_novel == 2  # the CRASHED row did not extend it


def test_bootstrap_without_any_record_runs(tmp_path: Path) -> None:
    registry = _write_registry(tmp_path / "cov.yaml")
    decision = evaluate_dry_guard(
        registry_path=registry,
        ledger_path=tmp_path / "CYCLES_LEDGER.md",  # absent
        prereg_dir=tmp_path / "prereg",  # absent
    )
    assert decision.run is True
    assert decision.coverage_advanced is None
    assert "first tick RUNS" in decision.reason


def test_prereg_fallback_detects_advance_via_registry_last_updated(tmp_path: Path) -> None:
    """Pre-token history: prereg Committed 2026-07-10 vs last_updated 2026-07-15 -> RUN."""
    registry = _write_registry(tmp_path / "cov.yaml", last_updated="2026-07-15")
    _write_prereg(tmp_path / "prereg")
    decision = evaluate_dry_guard(
        registry_path=registry,
        ledger_path=tmp_path / "CYCLES_LEDGER.md",
        prereg_dir=tmp_path / "prereg",
    )
    assert decision.run is True
    assert decision.coverage_advanced is True
    assert "2026-07-10" in decision.baseline


def test_prereg_fallback_without_advance_still_runs_until_dry(tmp_path: Path) -> None:
    """Registry not re-stamped since the prereg -> not advanced, but streak=0 -> RUN."""
    registry = _write_registry(tmp_path / "cov.yaml", last_updated="2026-07-01")
    _write_prereg(tmp_path / "prereg")
    decision = evaluate_dry_guard(
        registry_path=registry,
        ledger_path=tmp_path / "CYCLES_LEDGER.md",
        prereg_dir=tmp_path / "prereg",
    )
    assert decision.run is True
    assert decision.coverage_advanced is False
    assert decision.consecutive_zero_novel == 0


# ---------------------------------------------------------------------------
# SKIPPED_DRY row shape (P3.2 wiring)
# ---------------------------------------------------------------------------


def test_skipped_dry_ledger_row_shape(tmp_path: Path) -> None:
    ledger = tmp_path / "CYCLES_LEDGER.md"
    append_cycle_ledger_row(
        ledger,
        CycleLedgerRow(
            cid="DRY-20260716T180000Z",
            admits=0,
            halts=0,
            budget="month=2026-07; known_usd=0.00; ceiling_usd=300.00",
            disposition=SKIPPED_DRY,
            event="cycle_tick",
            detail="coverage unchanged AND last 3 completed cycles admitted zero novel",
            coverage_asof="strikes:2007-01-03..2026-06-24",
        ),
    )
    text = ledger.read_text(encoding="utf-8")
    assert "| ts_utc | cid | admits | halts | budget | disposition | event | detail |" in text
    row = next(line for line in text.splitlines() if "DRY-20260716T180000Z" in line)
    cells = [c.strip() for c in row.split("|")[1:-1]]
    assert len(cells) == 8  # the table stays 8 columns — tokens live in detail
    assert cells[5] == SKIPPED_DRY
    assert "coverage_asof=strikes:2007-01-03..2026-06-24" in cells[7]


def test_completed_row_tokens_round_trip_through_the_writer(tmp_path: Path) -> None:
    ledger = tmp_path / "CYCLES_LEDGER.md"
    token = "bars:2016-07-05..2026-07-02,strikes:2007-01-03..2026-06-24"
    _append_completed(ledger, cid="ARMY-rt", token=token, novel=2)
    records = read_completed_cycle_records(ledger)
    assert len(records) == 1
    assert records[0].coverage_asof == token
    assert records[0].novel_admits == 2
    assert parse_fingerprint_token(records[0].coverage_asof)["strikes"] == (
        date(2007, 1, 3),
        date(2026, 6, 24),
    )


# ---------------------------------------------------------------------------
# FIRST-TICK REGRESSION — the REAL coverage registry, read-only
# ---------------------------------------------------------------------------


def test_first_armed_tick_must_run_against_real_registry(tmp_path: Path) -> None:
    """SESSION-9 amendment: the first armed tick RUNS the full window.

    Reproduces today's durable state with the REAL committed registry
    (read-only): the production CYCLES_LEDGER.md carries no completed-cycle
    tokens (P3.2 landed after the last cycle), the newest prereg record is the
    2026-07-10 cycle (PREREG-CAMP-54e484f5a8b54505), and coverage HAS advanced
    since (deep strikes + full iv_surface + repairs, registry re-stamped
    2026-07-15). The guard must decide RUN.
    """
    assert _REAL_REGISTRY.is_file(), "committed coverage registry must exist"
    # Empty header-only ledger == the production ledger's state at build time.
    ledger = tmp_path / "CYCLES_LEDGER.md"
    from optionsr.agents.research.cycle_ledger import CYCLE_LEDGER_HEADER

    ledger.write_text(CYCLE_LEDGER_HEADER, encoding="utf-8")
    prereg_dir = tmp_path / "prereg"
    _write_prereg(prereg_dir, committed="2026-07-10T16:40:16.557961+00:00")

    fingerprint = read_coverage_fingerprint(_REAL_REGISTRY)
    # The real registry values (floors — coverage edges only ever expand).
    assert set(fingerprint) >= {"iv_surface", "strikes", "bars"}
    assert fingerprint["strikes"][0] <= date(2007, 1, 3)
    assert fingerprint["strikes"][1] >= date(2026, 6, 24)
    assert fingerprint["iv_surface"][0] <= date(2007, 1, 3)
    assert fingerprint["bars"][1] >= date(2026, 7, 2)

    decision = evaluate_dry_guard(
        registry_path=_REAL_REGISTRY, ledger_path=ledger, prereg_dir=prereg_dir
    )
    assert decision.run is True, decision.reason
    assert decision.coverage_advanced is True  # last_updated 2026-07-15 > 2026-07-10 as-of
    assert decision.consecutive_zero_novel == 0
