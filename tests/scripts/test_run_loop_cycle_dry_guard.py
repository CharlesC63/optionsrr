"""Hermetic scheduler tests for the P3.1 mine-until-dry guard wiring.

SESSION-9 amendment-2 semantics at the cycle preflight seam: the guard is
evaluated UNDER the cycle flock, a parked tick logs SKIPPED_DRY and exits
cleanly, a RUN tick threads the coverage fingerprint + novelty count into its
completed-cycle ledger row, and a guard failure is fail-LOUD (CRASHED row,
exception propagates). Kept in a separate file from test_run_loop_cycle.py so
this PR's hunks stay disjoint from the open board/promote PRs.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "research" / "run_loop_cycle.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_loop_cycle_dry_guard_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _isolate_credit_halt_marker(monkeypatch, tmp_path: Path) -> None:
    """Point the credit-halt marker paths at guaranteed-absent tmp paths.

    HERMETICITY (the test_run_loop_cycle.py `_KILL_FILE` fixture pattern):
    `_CREDIT_HALT = _RESEARCH_DIR / "CREDIT_HALT"` in the script under test
    resolves against the REAL repo, and main() consults it BEFORE the
    armed/disarmed preflight — so while the operator's live marker stands
    (2026-08-06 vendor credit death) every driver here, including the two
    DISARMED ones `_arm()` never touches, bails at "credit-halt marker
    present". Redirect the READ path, plus the WRITE paths
    (`_handle_credit_exhausted` writes marker + notice) so no test can ever
    write the REAL operator-cleared-only marker. PATH only, never semantics:
    the credit-halt contract is covered against explicit tmp markers in
    tests/scripts/test_credit_halt_preflight.py. Deliberately NOT an env
    override — an env var that can move the marker is a halt-bypass vector.
    """
    real_load = _load

    def _load_with_absent_credit_marker() -> ModuleType:
        mod = real_load()
        mod._CREDIT_HALT = tmp_path / "absent" / "CREDIT_HALT"  # type: ignore[attr-defined]
        mod._CREDIT_HALT_NOTICE = (  # type: ignore[attr-defined]
            tmp_path / "absent" / "CREDIT_HALT_NOTICE.md"
        )
        return mod

    monkeypatch.setattr(sys.modules[__name__], "_load", _load_with_absent_credit_marker)


@dataclass
class _FakeCycleOutcome:
    stage: str = "gate_fail"
    correlation_id: str = "CAMP-test-cid"
    hypothesis: Any = None
    promoted: bool = False
    halt_reason: str = ""


@dataclass
class _FakeLease:
    released: bool = False

    def release(self) -> None:
        self.released = True


@dataclass(frozen=True)
class _FakeGuardDecision:
    run: bool
    reason: str = "test-reason"
    coverage_token: str = "strikes:2007-01-03..2026-06-24"
    coverage_advanced: bool | None = False
    consecutive_zero_novel: int = 0
    baseline: str = "test-baseline"
    disposition: str = "SKIPPED_DRY"  # F2: the guard names its parked disposition


def _install_recovery_ok(monkeypatch, mod: ModuleType) -> _FakeLease:
    lease = _FakeLease()
    monkeypatch.setattr(
        mod,
        "_preflight_crash_recovery",
        lambda: types.SimpleNamespace(run_allowed=True, reason="", lock=lease),
    )
    return lease


def _capture_tick_rows(monkeypatch, mod: ModuleType) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    monkeypatch.setattr(mod, "_append_tick_ledger", lambda **kw: rows.append(kw))
    return rows


def _arm(monkeypatch, mod: ModuleType) -> None:
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    # R13 (LOCK-035 am-001 A6): pin the armed-tick checkout preflight to
    # "proceed". This module has its own _load() and no autouse fixture, so the
    # pin lives in _arm() -- one edit covering every armed driver here, while
    # test_disarmed_preflight_precedes_the_dry_guard (which does NOT call _arm)
    # stays correctly unpinned. CI runs actions/checkout@v4 at fetch-depth 1, so
    # origin/main does not exist and the fail-CLOSED gate would refuse every
    # armed tick -- a failure visible ONLY in CI. The gate's own hermetic suite
    # is tests/agents/research/test_checkout_preflight.py.
    monkeypatch.setattr(mod, "_checkout_preflight_reason", lambda: None)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    monkeypatch.setattr(mod, "_route_rejected_promotions", lambda: None)
    # HERMETICITY: `_KILL_FILE = _RESEARCH_DIR / "KILL"` resolves against the
    # REAL repo, so an armed driver reads the operator's live pause flag. While
    # the research loop is hard-paused (LOCK-049 D2.2) that file is present and
    # the tick bails at "not running this tick -- kill file present", before any
    # behaviour under test. Point it at a guaranteed-absent path.
    #
    # PATH only, never semantics: the kill-file contract is covered against
    # explicitly-constructed SafetyControls in
    # tests/agents/research/test_controls.py. Deliberately not an environment
    # override on the production module — an env var able to move the kill-file
    # path would be a pause-bypass vector, and the pause is ratified.
    monkeypatch.setattr(mod, "_KILL_FILE", _REPO / ".pytest-absent" / "KILL")


def _patch_run_cycle(monkeypatch, outcome: _FakeCycleOutcome) -> None:
    import optionsr.agents.research.loop as loop_mod

    monkeypatch.setattr(loop_mod, "run_cycle", lambda cfg: outcome)


def _stub_cfg(cid: str = "CAMP-stub") -> types.SimpleNamespace:
    return types.SimpleNamespace(cid_factory=lambda: cid)


def test_dry_guard_skip_logs_skipped_dry_and_runs_nothing(monkeypatch, capsys) -> None:
    mod = _load()
    _arm(monkeypatch, mod)
    lease = _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(
        mod,
        "_evaluate_dry_guard",
        lambda: _FakeGuardDecision(run=False, reason="well is dry", consecutive_zero_novel=3),
    )

    def _boom(**_kw: Any) -> Any:
        raise AssertionError("a SKIPPED_DRY tick must never build the loop config")

    monkeypatch.setattr(mod, "build_loop_config", _boom)

    assert mod.main() == 0
    assert lease.released is True
    assert rows[-1]["disposition"] == "SKIPPED_DRY"
    assert rows[-1]["cid"].startswith("DRY-")
    assert rows[-1]["detail"] == "well is dry"
    assert rows[-1]["coverage_asof"] == "strikes:2007-01-03..2026-06-24"
    assert "novel_admits" not in rows[-1]  # NOT a completed-cycle record
    assert "well is dry" in capsys.readouterr().out


def test_dry_guard_run_threads_tokens_into_the_completed_row(monkeypatch) -> None:
    mod = _load()
    _arm(monkeypatch, mod)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_evaluate_dry_guard", lambda: _FakeGuardDecision(run=True))
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _stub_cfg())
    hypothesis = types.SimpleNamespace(edge_id="GEN-h3-test")
    _patch_run_cycle(
        monkeypatch,
        _FakeCycleOutcome(stage="blocked", correlation_id="CAMP-run", hypothesis=hypothesis),
    )

    assert mod.main() == 0
    row = rows[-1]
    assert row["cid"] == "CAMP-run"
    assert row["disposition"] == "BLOCKED"
    assert row["coverage_asof"] == "strikes:2007-01-03..2026-06-24"
    assert row["novel_admits"] == 1  # admitted AND survived dedup/cemetery/alias


def test_cemetery_skipped_stage_records_zero_novel(monkeypatch) -> None:
    """A proposed-but-cemetery-rejected hypothesis is a completed ZERO-novel cycle."""
    mod = _load()
    _arm(monkeypatch, mod)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_evaluate_dry_guard", lambda: _FakeGuardDecision(run=True))
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _stub_cfg())
    hypothesis = types.SimpleNamespace(edge_id="EDGE-01-dead")
    _patch_run_cycle(
        monkeypatch,
        _FakeCycleOutcome(
            stage="skipped_cemetery", correlation_id="CAMP-dead", hypothesis=hypothesis
        ),
    )

    assert mod.main() == 0
    row = rows[-1]
    assert row["admits"] == 1  # existing P3.2 admits semantics unchanged
    assert row["novel_admits"] == 0  # amendment-2 novelty: did NOT survive cemetery
    assert row["coverage_asof"] == "strikes:2007-01-03..2026-06-24"


def test_halted_cycle_gets_no_completed_record_tokens(monkeypatch) -> None:
    mod = _load()
    _arm(monkeypatch, mod)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_evaluate_dry_guard", lambda: _FakeGuardDecision(run=True))
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _stub_cfg())
    _patch_run_cycle(
        monkeypatch,
        _FakeCycleOutcome(stage="halted", correlation_id="CAMP-halt", halt_reason="kill file"),
    )

    assert mod.main() == 0
    row = rows[-1]
    assert row["disposition"] == "HALTED"
    assert row["coverage_asof"] == ""
    assert row["novel_admits"] == ""


def test_guard_failure_is_fail_loud_with_crashed_row(monkeypatch) -> None:
    mod = _load()
    _arm(monkeypatch, mod)
    lease = _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)

    def _unreadable() -> Any:
        raise RuntimeError("coverage registry unreadable (P2.5 fail-LOUD)")

    monkeypatch.setattr(mod, "_evaluate_dry_guard", _unreadable)

    with pytest.raises(RuntimeError, match="coverage registry unreadable"):
        mod.main()
    assert lease.released is True
    assert rows[-1]["disposition"] == "CRASHED"
    assert rows[-1]["cid"].startswith("GUARD-ERR-")
    assert "dry-guard" in rows[-1]["detail"]


def test_flock_precedes_the_dry_guard(monkeypatch) -> None:
    """A live-locked tick logs SKIPPED_LOCKED and never consults the guard."""
    mod = _load()
    _arm(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(
        mod,
        "_preflight_crash_recovery",
        lambda: types.SimpleNamespace(
            run_allowed=False, reason="cycle lock held by live pid 123", lock=None, cid="LOCKED-x"
        ),
    )

    def _boom() -> Any:
        raise AssertionError("guard must not run while another tick holds the flock")

    monkeypatch.setattr(mod, "_evaluate_dry_guard", _boom)

    assert mod.main() == 0
    assert rows[-1]["disposition"] == "SKIPPED_LOCKED"


def test_disarmed_preflight_precedes_the_dry_guard(monkeypatch) -> None:
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    monkeypatch.setattr(mod, "_is_armed", lambda: False)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    rows = _capture_tick_rows(monkeypatch, mod)

    def _boom() -> Any:
        raise AssertionError("guard must not run on a disarmed tick")

    monkeypatch.setattr(mod, "_evaluate_dry_guard", _boom)

    assert mod.main() == 0
    assert rows[-1]["disposition"] == "SKIPPED"


def test_disarmed_tick_never_consults_the_checkout_preflight(monkeypatch) -> None:
    """R13 ordering contract: the checkout gate is ARMED-ONLY and runs LAST.

    A disabled / killed / capped / over-budget tick must stay byte-identical to
    its pre-R13 behaviour and must not shell out to git. Pins the ordering so it
    cannot silently invert.
    """
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    monkeypatch.setattr(mod, "_is_armed", lambda: False)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    rows = _capture_tick_rows(monkeypatch, mod)

    def _boom() -> Any:
        raise AssertionError("the checkout preflight must not run on a disarmed tick")

    monkeypatch.setattr(mod, "_checkout_preflight_reason", _boom)
    monkeypatch.setattr(mod, "_evaluate_dry_guard", _boom)

    assert mod.main() == 0
    assert rows[-1]["disposition"] == "SKIPPED"


def test_stale_checkout_halts_before_the_flock_and_the_dry_guard(monkeypatch, capsys) -> None:
    """An armed tick on a checkout that cannot be shown current logs HALTED."""
    mod = _load()
    _arm(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(
        mod,
        "_checkout_preflight_reason",
        lambda: "checkout preflight (LOCK-035 am-001 A6): missing data_gate.py",
    )

    def _boom(*_a: Any, **_kw: Any) -> Any:
        raise AssertionError("a stale-checkout tick must not take the flock or run the guard")

    monkeypatch.setattr(mod, "_preflight_crash_recovery", _boom)
    monkeypatch.setattr(mod, "_evaluate_dry_guard", _boom)
    monkeypatch.setattr(mod, "build_loop_config", _boom)

    assert mod.main() == 0
    assert rows[-1]["disposition"] == "HALTED"
    assert rows[-1]["halts"] == 1
    assert rows[-1]["detail"].startswith("checkout preflight (LOCK-035 am-001 A6)")
    assert "missing data_gate.py" in capsys.readouterr().out


def test_f2_parked_stalled_disposition_threads_to_ledger_row_and_cid(monkeypatch, capsys) -> None:
    """F2: a SKIPPED_STALLED guard park writes its own disposition + cid prefix.

    The guard (not the scheduler) names the parked disposition; the scheduler
    threads it through and derives the cid prefix (STALLED- / COOLDOWN- / the
    unchanged DRY-). Byte-compat is pinned by
    test_dry_guard_skip_logs_skipped_dry_and_runs_nothing above, whose fake
    decision leaves the default disposition.
    """
    mod = _load()
    _arm(monkeypatch, mod)
    lease = _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(
        mod,
        "_evaluate_dry_guard",
        lambda: _FakeGuardDecision(
            run=False,
            reason="2 consecutive HALTED attempts at this fingerprint",
            disposition="SKIPPED_STALLED",
        ),
    )

    def _boom(**_kw: Any) -> Any:
        raise AssertionError("a SKIPPED_STALLED tick must never build the loop config")

    monkeypatch.setattr(mod, "build_loop_config", _boom)

    assert mod.main() == 0
    assert lease.released is True
    assert rows[-1]["disposition"] == "SKIPPED_STALLED"
    assert rows[-1]["cid"].startswith("STALLED-")
    assert rows[-1]["coverage_asof"] == "strikes:2007-01-03..2026-06-24"
    assert "novel_admits" not in rows[-1]  # NOT a completed-cycle record
    assert "consecutive HALTED attempts" in capsys.readouterr().out


def test_f2_real_army_writer_stamps_coverage_attempt_on_every_army_row(
    monkeypatch, tmp_path: Path
) -> None:
    """F2 mechanism A wiring: the REAL ``_run_army`` summary row records the
    attempted fingerprint on HALTED and COMPLETED rows alike, while the
    completed-record tokens keep their exact pre-F2 semantics."""
    import datetime as real_dt

    import optionsr.agents.research.edge_backlog as edge_backlog_mod
    import optionsr.agents.research.quant_runner as quant_runner_mod

    token = "bars:2016-07-05..2026-07-02,strikes:2007-01-03..2026-06-24"

    def _drive(halt_reason: str) -> str:
        mod = _load()
        ledger = tmp_path / f"CYCLES_LEDGER_{halt_reason or 'ok'}.md"
        monkeypatch.setattr(mod, "_CYCLE_LEDGER", ledger)
        monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
        monkeypatch.setattr(
            mod,
            "_loop_windows",
            lambda: types.SimpleNamespace(
                discovery=(real_dt.date(2016, 7, 5), real_dt.date(2025, 2, 14)),
                oos=(real_dt.date(2025, 4, 21), real_dt.date(2026, 4, 20)),
            ),
        )
        monkeypatch.setattr(mod, "_make_inventory_fn", lambda: lambda: None)
        monkeypatch.setattr(edge_backlog_mod, "load_edge_ids", lambda path: [])
        # F3c seam: pin the reachability precheck OPEN — this test exercises
        # the F2 row writer, not the surface computation (covered by the
        # test_f3_* drivers below against real fixture files).
        monkeypatch.setattr(
            mod,
            "_army_surface_precheck",
            lambda inventory: mod._SurfacePrecheck(
                open_cells=1, occupied_keys=0, inventory_columns=1, fence="(no occupied keys)"
            ),
        )
        mod._GUARD_TOKEN_HOLDER[0] = token

        spawn = types.SimpleNamespace(
            stamp=types.SimpleNamespace(quant_id="quant-test-h1-0", book="H1"),
            hypothesis=None,
            halt_reason=halt_reason,
            tool_calls=0,
        )

        class _StubRunner:
            def __init__(self, **_kw: Any) -> None:
                pass

            def spawn_cycle(self) -> list[Any]:
                return [spawn]

        monkeypatch.setattr(quant_runner_mod, "QuantRunner", _StubRunner)
        assert mod._run_army() == 0
        return ledger.read_text(encoding="utf-8")

    halted = _drive("max_turns")
    halted_row = next(line for line in halted.splitlines() if "| ARMY-" in line)
    assert "| HALTED |" in halted_row
    assert f"coverage_attempt={token}" in halted_row
    assert "coverage_asof=" not in halted_row  # HALTED stays token-less (pre-F2 semantics)
    assert "novel_admits=" not in halted_row

    completed = _drive("")
    completed_row = next(line for line in completed.splitlines() if "| ARMY-" in line)
    assert "| COMPLETED |" in completed_row
    assert f"coverage_asof={token}" in completed_row
    assert "novel_admits=0" in completed_row
    assert f"coverage_attempt={token}" in completed_row


def _fixture_inventory(columns: list[tuple[str, str]]) -> Any:
    from optionsr.agents.research import generated_hypothesis as gh

    stats = gh.ColumnStats(min=0.5, p5=0.8, p50=1.0, p95=1.3, max=1.5, n=1000)
    return gh.Inventory(
        columns=tuple(gh.InventoryColumn(ds, col, stats, False) for ds, col in columns),
        chain_universe=("SPY",),
    )


def _surface_fixtures(
    mod: ModuleType, monkeypatch, tmp_path: Path, columns: list[tuple[str, str]]
) -> None:
    """Point every occupied-set source at tmp fixtures: the registry occupies
    iv_surface.atm_iv_30d (gt); backlog/cemetery/retest queue are empty."""
    import json as _json

    registry = tmp_path / "generated_edges.json"
    registry.write_text(
        _json.dumps(
            {
                "entries": [
                    {
                        "edge_id": "GEN-occupier-01",
                        "dataset": "iv_surface",
                        "trigger_column": "atm_iv_30d",
                        "trigger_op": ">=",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    backlog = tmp_path / "EDGE_BACKLOG.md"
    backlog.write_text("# backlog\n", encoding="utf-8")
    monkeypatch.setattr(mod, "_GENERATED_EDGES_REGISTRY", registry)
    monkeypatch.setattr(mod, "_BACKLOG_PATH", backlog)
    monkeypatch.setattr(mod, "_CEMETERY_PATH", tmp_path / "absent_cemetery.parquet")
    monkeypatch.setattr(mod, "_RETEST_QUEUE_PATH", tmp_path / "absent_retest_queue.md")
    monkeypatch.setattr(mod, "_CEMETERY_LIFTS_PATH", tmp_path / "absent_lifts.yaml")
    monkeypatch.setattr(mod, "_CYCLE_LEDGER", tmp_path / "CYCLES_LEDGER.md")
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    monkeypatch.setattr(mod, "_make_inventory_fn", lambda: lambda: _fixture_inventory(columns))
    import datetime as real_dt

    monkeypatch.setattr(
        mod,
        "_loop_windows",
        lambda: types.SimpleNamespace(
            discovery=(real_dt.date(2016, 7, 5), real_dt.date(2025, 2, 14)),
            oos=(real_dt.date(2025, 4, 21), real_dt.date(2026, 4, 20)),
        ),
    )


def test_f3_army_parks_skipped_no_surface_when_every_cell_is_fenced(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    """F3c — the $0 reachability precheck that replaces a $15.70 rediscovery:
    with the ONLY inventory cell occupied, the army parks BEFORE spawning any
    quant, with a ledger row naming the fence."""
    import optionsr.agents.research.quant_runner as quant_runner_mod

    mod = _load()
    _surface_fixtures(mod, monkeypatch, tmp_path, columns=[("iv_surface", "atm_iv_30d")])
    mod._GUARD_TOKEN_HOLDER[0] = "bars:2016-07-05..2026-07-02"

    class _NeverSpawn:
        def __init__(self, **_kw: Any) -> None:
            raise AssertionError("a SKIPPED_NO_SURFACE tick must never construct QuantRunner")

    monkeypatch.setattr(quant_runner_mod, "QuantRunner", _NeverSpawn)
    assert mod._run_army() == 0
    ledger = (tmp_path / "CYCLES_LEDGER.md").read_text(encoding="utf-8")
    row = next(line for line in ledger.splitlines() if "NOSURF-" in line)
    assert "| SKIPPED_NO_SURFACE |" in row
    assert "0 open trigger cells" in row
    assert "iv_surface.atm_iv_30d(gt)" in row  # the row NAMES the fence
    assert "coverage_attempt=bars:2016-07-05..2026-07-02" in row
    assert "coverage_asof=" not in row  # never a completed-cycle record
    assert "SKIPPED_NO_SURFACE" in capsys.readouterr().out


def test_f3_army_spawns_when_one_cell_is_open(monkeypatch, tmp_path: Path) -> None:
    """One open cell -> the precheck passes and the army proceeds to spawn."""
    import optionsr.agents.research.edge_backlog as edge_backlog_mod
    import optionsr.agents.research.quant_runner as quant_runner_mod

    mod = _load()
    _surface_fixtures(
        mod,
        monkeypatch,
        tmp_path,
        columns=[("iv_surface", "atm_iv_30d"), ("iv_surface", "atm_iv_60d")],
    )
    monkeypatch.setattr(edge_backlog_mod, "load_edge_ids", lambda path: [])
    mod._GUARD_TOKEN_HOLDER[0] = "bars:2016-07-05..2026-07-02"

    constructed: list[bool] = []

    class _StubRunner:
        def __init__(self, **_kw: Any) -> None:
            constructed.append(True)

        def spawn_cycle(self) -> list[Any]:
            return [
                types.SimpleNamespace(
                    stamp=types.SimpleNamespace(quant_id="quant-open-h1-0", book="H1"),
                    hypothesis=None,
                    halt_reason="no_mechanism",
                    tool_calls=2,
                )
            ]

    monkeypatch.setattr(quant_runner_mod, "QuantRunner", _StubRunner)
    assert mod._run_army() == 0
    assert constructed == [True]
    ledger = (tmp_path / "CYCLES_LEDGER.md").read_text(encoding="utf-8")
    assert "SKIPPED_NO_SURFACE" not in ledger
    assert any("| ARMY-" in line and "| HALTED |" in line for line in ledger.splitlines())


def test_army_summary_row_carries_guard_tokens(monkeypatch) -> None:
    """The QUANT_ARMY path records the guard fingerprint + novelty on its row."""
    mod = _load()
    _arm(monkeypatch, mod)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_army_armed", lambda: True)
    monkeypatch.setattr(
        mod,
        "_evaluate_dry_guard",
        lambda: _FakeGuardDecision(run=True, coverage_token="bars:2016-07-05..2026-07-02"),
    )

    def _fake_army() -> int:
        # main() published the token before dispatching to the army.
        assert mod._GUARD_TOKEN_HOLDER[0] == "bars:2016-07-05..2026-07-02"
        mod._append_tick_ledger(
            cid="ARMY-x",
            admits=1,
            halts=0,
            budget="b",
            disposition="COMPLETED",
            event="cycle_tick",
            detail="quant_army",
            coverage_asof=mod._GUARD_TOKEN_HOLDER[0],
            novel_admits=1,
        )
        return 0

    monkeypatch.setattr(mod, "_run_army", _fake_army)

    assert mod.main() == 0
    assert rows[-1]["coverage_asof"] == "bars:2016-07-05..2026-07-02"
    assert rows[-1]["novel_admits"] == 1
