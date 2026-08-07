"""Hermetic tests for the research-loop scheduler entry (Task 5 wiring).

The real cycle needs Claude + the network, so these only test the
disabled-by-default safety, the promote adapter's sha256 helper, and that
``build_loop_config`` assembles the full team without running anything.

PERSIST-034 additions: mirror-hook integration (kill-switch, raising mirror does
not change outcome), push helper argv shape, and push failure swallowed.

LOOP-HARDEN-039 additions: cycle tombstone — research.cycle_error on unhandled
cycle exceptions (S2-V10).
"""

from __future__ import annotations

import importlib.util
import subprocess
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
    spec = importlib.util.spec_from_file_location("run_loop_cycle_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _pin_dry_guard_to_run(monkeypatch, tmp_path: Path) -> None:
    """Pin the mine-until-dry guard to a deterministic RUN for every ``_load()``.

    Tests in THIS module drive ``main()`` past the cycle flock to exercise the
    cycle / mirror / tombstone machinery. Without this, ``main()`` calls the REAL
    ``_evaluate_dry_guard`` against the PRODUCTION ledger / registry / prereg and
    would flip to SKIPPED_DRY the day the novelty well runs dry, short-circuiting
    ``main()`` before the behavior under test (a latent hermeticity coupling, C1
    advisory). Wrap ``_load`` so every freshly-loaded module returns a pinned RUN;
    tests that never reach the guard are unaffected. The guard's own logic is
    covered against fixtures in test_run_loop_cycle_dry_guard.py (wiring) and
    test_dry_guard.py (decision matrix), which stub / drive it explicitly.

    R13 (LOCK-035 am-001 A6) additions the same seam: the armed-tick checkout
    preflight is pinned to "proceed" here too. CI runs actions/checkout@v4 at
    fetch-depth 1, so the remote-tracking ref ``origin/main`` does not exist and
    the fail-CLOSED gate would refuse every armed tick -- a failure that shows up
    ONLY in CI. The gate's own hermetic coverage is
    tests/agents/research/test_checkout_preflight.py, which builds real
    throwaway git repositories and never reads this checkout.
    """
    from optionsr.agents.research.dry_guard import DryGuardDecision

    real_load = _load

    def _load_with_run_guard() -> ModuleType:
        mod = real_load()
        mod._evaluate_dry_guard = lambda: DryGuardDecision(  # type: ignore[attr-defined]
            run=True,
            reason="pinned RUN (test autouse _pin_dry_guard_to_run)",
            coverage_token="test:2020-01-01..2020-01-02",
            coverage_advanced=None,
            consecutive_zero_novel=0,
            baseline="test-pinned",
        )
        mod._checkout_preflight_reason = lambda: None  # type: ignore[attr-defined]
        # HERMETICITY: `_KILL_FILE = _RESEARCH_DIR / "KILL"` in the script under
        # test resolves against the REAL repo, so these drivers read the
        # operator's live pause flag. While the research loop is hard-paused
        # (LOCK-049 D2.2) that file is present, and every test here bails out at
        # "not running this tick -- kill file present" — failing for a reason
        # with nothing to do with the behaviour under test. Point it at a
        # guaranteed-absent path instead.
        #
        # This redirects the PATH only, never the semantics: the kill-file
        # contract is covered where it belongs, against explicitly-constructed
        # SafetyControls (tests/agents/research/test_controls.py). Deliberately
        # NOT an environment override on the production module — an env var that
        # can move the kill-file path is a pause-bypass vector, and the pause is
        # ratified.
        mod._KILL_FILE = tmp_path / "absent" / "KILL"  # type: ignore[attr-defined]
        # Same hermeticity hole for the Anthropic credit-halt marker
        # (`_CREDIT_HALT = _RESEARCH_DIR / "CREDIT_HALT"`): main() consults it
        # BEFORE the armed/disarmed preflight, so while the operator's real
        # marker stands (2026-08-06 vendor credit death) every driver here
        # bails at "credit-halt marker present" — 20 failures with nothing to
        # do with the behaviour under test. Point the READ path at a
        # guaranteed-absent tmp path, and the WRITE paths (marker + notice,
        # `_handle_credit_exhausted`) at tmp too so no future test can ever
        # write the REAL operator-cleared-only marker (the tests/conftest.py
        # ledger-isolation lesson). PATH only, never semantics: the credit-halt
        # contract is covered against explicit tmp markers in
        # tests/scripts/test_credit_halt_preflight.py. Deliberately NOT an env
        # override — an env var that can move the marker is a halt-bypass
        # vector, and the marker is operator-owned.
        mod._CREDIT_HALT = tmp_path / "absent" / "CREDIT_HALT"  # type: ignore[attr-defined]
        mod._CREDIT_HALT_NOTICE = (  # type: ignore[attr-defined]
            tmp_path / "absent" / "CREDIT_HALT_NOTICE.md"
        )
        return mod

    monkeypatch.setattr(sys.modules[__name__], "_load", _load_with_run_guard)


def test_rebuild_inventory_cli_forces_rebuild_and_skips_the_tick_path(monkeypatch, capsys) -> None:
    """F4 manual path: `--rebuild-inventory` routes to the forced rebuild, not main().

    The tick path always binds the default (staleness-checked) inventory; the
    CLI is the only caller passing rebuild_cache=True.
    """
    mod = _load()
    seen: list[dict[str, Any]] = []

    class _FakeColumn:
        dataset = "iv_surface"

    def _fake_make_inventory_fn(**kwargs: Any) -> Any:
        seen.append(kwargs)
        return lambda: types.SimpleNamespace(columns=(_FakeColumn(), _FakeColumn()))

    monkeypatch.setattr(mod, "_make_inventory_fn", _fake_make_inventory_fn)

    def _boom() -> int:
        raise AssertionError("--rebuild-inventory must never enter the tick path")

    monkeypatch.setattr(mod, "main", _boom)
    assert mod._rebuild_inventory_main() == 0
    assert seen == [{"rebuild_cache": True}]
    out = capsys.readouterr().out
    assert "REBUILT" in out and "2 runnable columns" in out


def test_disabled_main_refuses_and_returns_zero(monkeypatch, capsys) -> None:
    mod = _load()
    monkeypatch.setattr(mod, "_is_armed", lambda: False)
    rows: list[dict[str, Any]] = []
    monkeypatch.setattr(mod, "_append_tick_ledger", lambda **kw: rows.append(kw))
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    rc = mod.main()
    assert rc == 0
    out = capsys.readouterr().out
    assert "not running this tick" in out
    assert "disabled" in out
    assert rows[-1]["disposition"] == "SKIPPED"
    assert rows[-1]["admits"] == 0
    assert rows[-1]["halts"] == 1


def test_monthly_budget_breach_refuses_to_arm_and_writes_notice(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    """P3.3: armed scheduler preflight refuses before building any clients."""
    mod = _load()
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    monkeypatch.setenv("RESEARCH_LLM_MONTHLY_CEILING_USD", "1")
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", str(tmp_path / "llm_spend_ledger.jsonl"))
    monkeypatch.setattr(mod, "_LLM_BUDGET_NOTICE", tmp_path / "LLM_BUDGET_NOTICE.md")
    rows: list[dict[str, Any]] = []
    monkeypatch.setattr(mod, "_append_tick_ledger", lambda **kw: rows.append(kw))
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)

    from optionsr.agents.research.spend_ledger import LlmSpendLedger

    ledger = LlmSpendLedger(tmp_path / "llm_spend_ledger.jsonl")
    ledger.append_turn(
        role="hypothesis_agent",
        model="claude-fable-5",
        correlation_id="CAMP-preflight",
        usage_input=1,
        usage_output=1,
        usage_cached_input=0,
        cost_usd_estimate=1.0,
        pricing_known=True,
    )

    def _boom(**_kwargs: Any) -> Any:
        raise AssertionError("budget preflight must run before build_loop_config")

    monkeypatch.setattr(mod, "build_loop_config", _boom)
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "monthly LLM spend rail breached" in out
    assert "not running this tick" in out
    assert (tmp_path / "LLM_BUDGET_NOTICE.md").is_file()
    assert rows[-1]["disposition"] == "HALTED"
    assert "known_usd=1.00" in rows[-1]["budget"]


def test_artifact_sha256_hashes_a_file(tmp_path: Path) -> None:
    mod = _load()
    f = tmp_path / "CAMPAIGN-x.json"
    f.write_text('{"a": 1}', encoding="utf-8")
    out = mod._artifact_sha256(f"file://{f}")
    assert list(out.keys()) == ["CAMPAIGN-x.json"]
    assert len(out["CAMPAIGN-x.json"]) == 64
    assert all(c in "0123456789abcdef" for c in out["CAMPAIGN-x.json"])


def test_artifact_sha256_non_file_still_provides_a_digest() -> None:
    mod = _load()
    out = mod._artifact_sha256("s3://bucket/key.json")
    assert "key.json" in out
    assert len(out["key.json"]) == 64


def test_date_env_parsing(monkeypatch) -> None:
    import datetime as dt

    mod = _load()
    monkeypatch.delenv("X_DATE", raising=False)
    assert mod._date_env("X_DATE", dt.date(2020, 1, 1)) == dt.date(2020, 1, 1)
    monkeypatch.setenv("X_DATE", "2025-03-04")
    assert mod._date_env("X_DATE", dt.date(2020, 1, 1)) == dt.date(2025, 3, 4)


def test_build_loop_config_assembles_disabled_team() -> None:
    mod = _load()
    cfg = mod.build_loop_config(enabled=False)
    # disabled -> the preflight halts before any work; nothing can run.
    assert cfg.controls.enabled is False
    # the full team is wired:
    assert callable(cfg.promote_fn)
    assert cfg.report_fn is not None
    assert cfg.discovery_inbox_path is not None
    assert cfg.trial_increment_fn is not None
    assert cfg.prereg_commit_fn is not None
    assert len(cfg.backlog) == 18  # seed backlog (incl. EDGE-13..-18; -16/-17/-18 BLOCKED_OPERATOR)
    assert set(cfg.reviewers) == {"auditor", "tester", "risk"}


def test_build_loop_config_windows_are_disjoint() -> None:
    # The runner itself asserts #113 disjointness at construction; if the default
    # windows overlapped, build_loop_config would have raised here.
    mod = _load()
    cfg = mod.build_loop_config(enabled=False)
    assert cfg is not None


def test_build_loop_config_uses_derived_r10_windows(monkeypatch) -> None:
    """P2.5: build_loop_config sources windows from the coverage-registry
    derivation (not the retired RESEARCH_* hardcoded defaults), and the derived
    campaign-runner windows satisfy the R10 embargo/tail inequalities."""
    from optionsr.agents.research.windows import MAX_LABEL_HORIZON_DAYS, resolve_windows

    mod = _load()
    # No env override -> auto-derive. Clear the module's per-process cache so the
    # resolution runs fresh against the real committed registry.
    monkeypatch.setattr(mod, "_WINDOWS_HOLDER", [])
    for k in (
        "RESEARCH_DISCOVERY_START",
        "RESEARCH_DISCOVERY_END",
        "RESEARCH_OOS_START",
        "RESEARCH_OOS_END",
    ):
        monkeypatch.delenv(k, raising=False)

    expected = resolve_windows(mod._COVERAGE_REGISTRY_PATH, env={})
    cfg = mod.build_loop_config(enabled=False)
    runner = cfg.campaign_runner
    assert runner._discovery == expected.discovery
    assert runner._oos == expected.oos
    # R10 both directions on the wired windows.
    assert (runner._oos[0] - runner._discovery[1]).days >= MAX_LABEL_HORIZON_DAYS
    assert (expected.coverage_end - runner._oos[1]).days >= MAX_LABEL_HORIZON_DAYS


def test_build_loop_config_fails_loud_on_unreadable_registry(monkeypatch, tmp_path: Path) -> None:
    """P2.5 fail-LOUD: an unreadable coverage registry raises rather than
    falling back to a stale window."""
    from optionsr.agents.research.windows import WindowDerivationError

    mod = _load()
    monkeypatch.setattr(mod, "_WINDOWS_HOLDER", [])
    monkeypatch.setattr(mod, "_COVERAGE_REGISTRY_PATH", tmp_path / "absent.yaml")
    with pytest.raises(WindowDerivationError):
        mod.build_loop_config(enabled=False)


def test_representative_orats_sampler_prefers_dataset_available_ticker(
    monkeypatch, tmp_path: Path
) -> None:
    """P2.3: the inventory sampler must not hard-code SPY for every dataset."""
    mod = _load()
    monkeypatch.setattr(mod, "_LOCAL_ORATS_MIRROR", tmp_path / "orats_lake")
    part = (
        tmp_path
        / "orats_lake"
        / "historical"
        / "AAPL"
        / "iv_surface"
        / "yyyy=2024"
        / "mm=06"
        / "AAPL_iv_surface_2024-06.parquet"
    )
    part.parent.mkdir(parents=True)
    part.write_bytes(b"placeholder")

    sample = mod._representative_orats_sample("iv_surface", ("SPY", "AAPL"))

    assert sample.ticker == "AAPL"
    assert sample.start.isoformat() == "2024-06-01"
    assert sample.end.isoformat() == "2024-06-30"


def test_representative_bars_sampler_prefers_widest_local_window(
    monkeypatch, tmp_path: Path
) -> None:
    """P2.3: system-score stats also choose a representative local ticker."""
    mod = _load()
    monkeypatch.setattr(mod, "_LOCAL_MASSIVE_BARS_MIRROR", tmp_path / "massive_bars")
    aapl = tmp_path / "massive_bars" / "massive-stocks" / "by-ticker" / "AAPL"
    spy = tmp_path / "massive_bars" / "massive-stocks" / "by-ticker" / "SPY"
    aapl.mkdir(parents=True)
    spy.mkdir(parents=True)
    (aapl / "2023.parquet").write_bytes(b"placeholder")
    (spy / "2022.parquet").write_bytes(b"placeholder")
    (spy / "2023.parquet").write_bytes(b"placeholder")

    sample = mod._representative_bars_sample(("AAPL", "SPY"))

    assert sample.ticker == "SPY"
    assert sample.start.isoformat() == "2022-01-01"
    assert sample.end.isoformat() == "2023-12-31"


def test_disabled_default_cannot_run(monkeypatch) -> None:
    # Belt-and-suspenders: even if build_loop_config is reachable, an unarmed
    # main() never constructs it (preflight halts first).
    mod = _load()
    monkeypatch.setattr(mod, "_is_armed", lambda: False)
    monkeypatch.setattr(mod, "_append_tick_ledger", lambda **_kw: None)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)

    def _boom(**_kwargs):
        raise AssertionError("build_loop_config must not be called when disabled")

    monkeypatch.setattr(mod, "build_loop_config", _boom)
    assert mod.main() == 0


# ---------------------------------------------------------------------------
# PERSIST-034: mirror hook integration tests
# ---------------------------------------------------------------------------


@dataclass
class _FakeCycleOutcome:
    """Minimal stand-in for CycleOutcome (no agents/research imports needed)."""

    stage: str = "gate_fail"
    correlation_id: str = "CAMP-test-cid"
    hypothesis: Any = None
    promoted: bool = False
    halt_reason: str = ""


def _make_fake_run_cycle(outcome: _FakeCycleOutcome):
    """Return a stub run_cycle that records its call and returns outcome."""

    def _run_cycle(cfg: Any) -> _FakeCycleOutcome:
        return outcome

    return _run_cycle


def _make_stub_cfg(cid: str = "CAMP-stub") -> types.SimpleNamespace:
    """Minimal cfg stub that satisfies main()'s cid_factory wrap."""
    return types.SimpleNamespace(cid_factory=lambda: cid)


@dataclass
class _FakeLease:
    released: bool = False

    def release(self) -> None:
        self.released = True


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


def test_mirror_called_after_cycle(monkeypatch) -> None:
    """_mirror_after_cycle must be called once after a successful armed cycle."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    outcome = _FakeCycleOutcome(stage="gate_fail", correlation_id="CAMP-mirror-test")
    mirror_calls: list[str] = []

    def _fake_mirror(correlation_id: str) -> None:
        mirror_calls.append(correlation_id)

    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    lease = _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg())
    monkeypatch.setattr(mod, "_mirror_after_cycle", _fake_mirror)

    # Patch the local import of run_cycle inside main().
    import optionsr.agents.research.loop as loop_mod

    monkeypatch.setattr(loop_mod, "run_cycle", _make_fake_run_cycle(outcome))

    rc = mod.main()
    assert rc == 0
    assert mirror_calls == ["CAMP-mirror-test"]
    assert lease.released is True
    assert rows[-1]["cid"] == "CAMP-mirror-test"
    assert rows[-1]["disposition"] == "FAIL"


def test_raising_mirror_does_not_change_cycle_outcome(monkeypatch) -> None:
    """A _mirror_after_cycle that raises must not change main()'s return value."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    outcome = _FakeCycleOutcome(stage="gate_fail", correlation_id="CAMP-raise-mirror")

    def _raising_mirror(correlation_id: str) -> None:
        raise RuntimeError("S3 completely unreachable — should not propagate")

    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    _install_recovery_ok(monkeypatch, mod)
    _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg())
    monkeypatch.setattr(mod, "_mirror_after_cycle", _raising_mirror)

    import optionsr.agents.research.loop as loop_mod

    monkeypatch.setattr(loop_mod, "run_cycle", _make_fake_run_cycle(outcome))

    # main() must still return 0 even though _mirror_after_cycle raised.
    rc = mod.main()
    assert rc == 0


def test_mirror_kill_switch_skips_upload(monkeypatch, tmp_path: Path) -> None:
    """RESEARCH_MIRROR_DISABLED=1 causes _mirror_after_cycle to skip everything."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_MIRROR_DISABLED", "1")

    upload_calls: list[str] = []

    # Patch mirror_artifacts at the lib level so we can detect calls.
    import optionsr.lib.persist as persist_mod

    original = persist_mod.mirror_artifacts

    def _recording_mirror(**kwargs: Any):
        upload_calls.append("called")
        return original(**kwargs)

    monkeypatch.setattr(persist_mod, "mirror_artifacts", _recording_mirror)

    mod._mirror_after_cycle("CAMP-killswitch")
    # With the kill-switch set, mirror_artifacts must never be called.
    assert upload_calls == []


def test_mirror_after_cycle_swallows_import_error(monkeypatch, tmp_path: Path) -> None:
    """_mirror_after_cycle must swallow any exception (import or runtime) and log it."""
    from datetime import UTC, datetime

    from optionsr.lib.activity_log import read_activity

    mod = _load()
    monkeypatch.delenv("RESEARCH_MIRROR_DISABLED", raising=False)
    activity_root = tmp_path / "activity"

    # Override _ACTIVITY_ROOT in the loaded module so events land in tmp_path.
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", activity_root)

    # Patch mirror_artifacts to raise unconditionally.
    import optionsr.lib.persist as persist_mod

    monkeypatch.setattr(
        persist_mod,
        "mirror_artifacts",
        lambda **_kw: (_ for _ in ()).throw(RuntimeError("injected S3 error")),
    )

    # Must not raise.
    mod._mirror_after_cycle("CAMP-swallow")

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    records = read_activity("persist", today, activity_root=activity_root)
    assert any(
        r["event"] == "persist.mirror_failed" for r in records
    ), f"persist.mirror_failed not found in {records}"


def test_push_evidence_ref_argv_shape(monkeypatch) -> None:
    """_push_evidence_ref must call git push with the exact evidence-branch ref."""
    mod = _load()
    captured: list[list[str]] = []

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        captured.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", _fake_run)
    mod._push_evidence_ref(correlation_id="test-push")

    assert len(captured) == 1
    cmd = captured[0]
    full = " ".join(cmd)
    assert "refs/heads/research-evidence" in full
    assert "--force" not in full
    assert "-f" not in cmd


def test_push_evidence_ref_failure_swallowed(monkeypatch, tmp_path: Path) -> None:
    """A failing git push must not propagate; it is handled inside persist lib."""
    mod = _load()

    # Redirect activity writes to tmp_path so this test never mutates the real
    # durable evidence ledger (optionsr_logs/activity/persist/YYYY-MM-DD.jsonl).
    # _push_evidence_ref passes _ACTIVITY_ROOT as activity_root to push_evidence_ref,
    # so monkeypatching _ACTIVITY_ROOT on the loaded module is sufficient.
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", tmp_path / "activity")

    def _failing_run(cmd: list[str], **kwargs: Any) -> Any:
        raise subprocess.CalledProcessError(1, cmd, stderr=b"remote: access denied")

    monkeypatch.setattr(subprocess, "run", _failing_run)

    # Must not raise.
    mod._push_evidence_ref(correlation_id="test-push-fail")


# ---------------------------------------------------------------------------
# LOOP-HARDEN-039: cycle tombstone tests (S2-V10)
# ---------------------------------------------------------------------------


def test_cycle_error_tombstone_lands_in_ledger(monkeypatch, tmp_path: Path) -> None:
    """An exception from run_cycle must land as research.cycle_error in the ledger
    AND re-raise so the process still fails loudly."""
    from datetime import UTC, datetime

    from optionsr.lib.activity_log import read_activity

    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    activity_root = tmp_path / "activity"
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    lease = _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg("CAMP-stub"))
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", activity_root)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)

    import optionsr.agents.research.loop as loop_mod

    def _boom(cfg: Any) -> None:
        raise RuntimeError("injected failure")

    monkeypatch.setattr(loop_mod, "run_cycle", _boom)

    with pytest.raises(RuntimeError, match="injected failure"):
        mod.main()
    assert lease.released is True
    assert rows[-1]["disposition"] == "CRASHED"
    assert rows[-1]["cid"] == "CYCLE-ERR-" or rows[-1]["cid"].startswith("CYCLE-ERR-")

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    records = read_activity("research", today, activity_root=activity_root)
    assert any(
        r["event"] == "research.cycle_error" for r in records
    ), f"research.cycle_error not found in {records}"
    err_record = next(r for r in records if r["event"] == "research.cycle_error")
    assert err_record["error_type"] == "RuntimeError"


def test_cycle_error_tombstone_captures_cid_when_factory_fired(monkeypatch, tmp_path: Path) -> None:
    """When cid_factory fires before the exception, the ledger record must carry
    the real CAMP- id rather than the CYCLE-ERR fallback."""
    from datetime import UTC, datetime

    from optionsr.lib.activity_log import read_activity

    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    activity_root = tmp_path / "activity"
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", activity_root)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)

    # cfg whose factory mints a known id, then run_cycle calls it and raises.
    known_cid = "CAMP-known1234abcd"
    cfg_stub = _make_stub_cfg(known_cid)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: cfg_stub)

    import optionsr.agents.research.loop as loop_mod

    def _call_factory_then_raise(cfg: Any) -> None:
        cfg.cid_factory()  # fires the capturing wrapper -> last_cid updated
        raise ValueError("after cid mint")

    monkeypatch.setattr(loop_mod, "run_cycle", _call_factory_then_raise)

    with pytest.raises(ValueError):
        mod.main()

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    records = read_activity("research", today, activity_root=activity_root)
    err_records = [r for r in records if r["event"] == "research.cycle_error"]
    assert err_records, "research.cycle_error not found"
    assert err_records[0]["correlation_id"] == known_cid
    assert rows[-1]["cid"] == known_cid
    assert rows[-1]["disposition"] == "CRASHED"


def test_cycle_error_tombstone_fallback_cid_when_factory_never_fired(
    monkeypatch, tmp_path: Path
) -> None:
    """When the exception fires before cid_factory, correlation_id must start
    with 'CYCLE-ERR-' (the fallback)."""
    from datetime import UTC, datetime

    from optionsr.lib.activity_log import read_activity

    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    activity_root = tmp_path / "activity"
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", activity_root)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg())

    import optionsr.agents.research.loop as loop_mod

    def _raise_without_calling_factory(cfg: Any) -> None:
        raise OSError("before cid")

    monkeypatch.setattr(loop_mod, "run_cycle", _raise_without_calling_factory)

    with pytest.raises(OSError):
        mod.main()

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    records = read_activity("research", today, activity_root=activity_root)
    err_records = [r for r in records if r["event"] == "research.cycle_error"]
    assert err_records, "research.cycle_error not found"
    assert err_records[0]["correlation_id"].startswith("CYCLE-ERR-")
    assert rows[-1]["cid"].startswith("CYCLE-ERR-")
    assert rows[-1]["disposition"] == "CRASHED"


# ---------------------------------------------------------------------------
# LOOP-HARDEN-039 Item 3: RESEARCH_BOARD_EVERY_CYCLE env wiring
# ---------------------------------------------------------------------------


def test_board_on_every_cycle_wired_from_env(monkeypatch) -> None:
    """RESEARCH_BOARD_EVERY_CYCLE=1 must set board_on_every_cycle=True in the config;
    unset (default) must leave it False."""
    mod = _load()

    # Unset -> False
    monkeypatch.delenv("RESEARCH_BOARD_EVERY_CYCLE", raising=False)
    cfg_off = mod.build_loop_config(enabled=False)
    assert cfg_off.board_on_every_cycle is False

    # Set to "1" -> True
    monkeypatch.setenv("RESEARCH_BOARD_EVERY_CYCLE", "1")
    cfg_on = mod.build_loop_config(enabled=False)
    assert cfg_on.board_on_every_cycle is True

    # Set to "true" (case-insensitive) -> True
    monkeypatch.setenv("RESEARCH_BOARD_EVERY_CYCLE", "true")
    cfg_true = mod.build_loop_config(enabled=False)
    assert cfg_true.board_on_every_cycle is True

    # Non-truthy value -> False
    monkeypatch.setenv("RESEARCH_BOARD_EVERY_CYCLE", "0")
    cfg_zero = mod.build_loop_config(enabled=False)
    assert cfg_zero.board_on_every_cycle is False


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))


# --- R6' (LOCK-030 am-001 A2, staged): promote.py is UNREACHABLE from the loop ---


def test_paper_promotion_held_by_default(monkeypatch, tmp_path: Path, capsys) -> None:
    """Default (no env): promote_fn never loads promote.py; it records the
    would-be promotion durably and returns success (cap over-counts, fail-safe)."""
    mod = _load()
    monkeypatch.delenv("RESEARCH_PAPER_PROMOTION", raising=False)
    monkeypatch.setattr(mod, "_HELD_PROMOTIONS_DIR", tmp_path / "held")

    def _boom(*a: Any, **k: Any) -> None:
        raise AssertionError("promote.py must NEVER be loaded by the loop (R6')")

    monkeypatch.setattr(mod, "_load_script_module", _boom)
    fn = mod._make_promote_fn()
    fn(
        slot="current_paper",
        key="EDGE-test-held",
        artifact_uri="s3://bucket/artifact.json",
        metrics={"sharpe": 1.2},
        lock_ref="LOCK-030",
        initiated_by="research_loop",
        promoted_by="board",
    )
    import json as _json

    rec_path = tmp_path / "held" / "EDGE-test-held.json"
    assert rec_path.is_file()
    rec = _json.loads(rec_path.read_text())
    assert rec["slot"] == "current_paper"
    assert rec["key"] == "EDGE-test-held"
    assert rec["metrics"] == {"sharpe": 1.2}
    assert "operator squash-merge" in rec["reason"]
    assert "R6-prime" in rec["reason"]
    assert "promotion HELD" in capsys.readouterr().out


def test_env_reenable_is_dead(monkeypatch, tmp_path: Path, capsys) -> None:
    """R6' (LOCK-030 am-001 A2): RESEARCH_PAPER_PROMOTION=1 — the deleted PR
    #216 re-enable env — changes NOTHING. The held record is still written and
    promote.py is never loaded (the raise-if-loaded stub must not fire)."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_PAPER_PROMOTION", "1")
    monkeypatch.setattr(mod, "_HELD_PROMOTIONS_DIR", tmp_path / "held")

    def _boom(*a: Any, **k: Any) -> None:
        raise AssertionError("promote.py must NEVER be loaded by the loop (R6')")

    monkeypatch.setattr(mod, "_load_script_module", _boom)
    # The env-parsing helper is DELETED, not merely bypassed.
    assert not hasattr(mod, "_paper_promotion_enabled")
    fn = mod._make_promote_fn()
    fn(
        slot="current_paper",
        key="EDGE-env-dead",
        artifact_uri="s3://bucket/artifact.json",
        metrics=None,
        lock_ref="LOCK-030",
        initiated_by="research_loop",
        promoted_by="board",
    )
    rec_path = tmp_path / "held" / "EDGE-env-dead.json"
    assert rec_path.is_file()
    import json as _json

    rec = _json.loads(rec_path.read_text())
    assert "R6-prime" in rec["reason"]
    assert "promotion HELD" in capsys.readouterr().out


# --- P2.1 station 5 (LOCK-030 am-001, staged): promotion-bridge wiring ---


def _install_bridge_stub(
    monkeypatch,
    *,
    rejections: list[Any] | None = None,
    raise_on_call: bool = False,
) -> dict[str, list[dict[str, Any]]]:
    """Inject a stub ``promotion_bridge`` module (the real one needs gh) and
    return its call recorder. run_loop_cycle imports the bridge lazily via
    ``importlib.import_module``, so a sys.modules entry is a full stand-in."""

    calls: dict[str, list[dict[str, Any]]] = {"open": [], "detect": []}
    stub = types.ModuleType("optionsr.agents.research.promotion_bridge")

    def _open(**kwargs: Any) -> Any:
        if raise_on_call:
            raise RuntimeError("gh unreachable (injected)")
        calls["open"].append(kwargs)
        return types.SimpleNamespace(
            state="opened", detail="ok", pr_url="https://example.test/pr/1"
        )

    def _detect(**kwargs: Any) -> list[Any]:
        if raise_on_call:
            raise RuntimeError("gh unreachable (injected)")
        calls["detect"].append(kwargs)
        return list(rejections or [])

    stub.open_promotion_pr = _open  # type: ignore[attr-defined]
    stub.detect_rejected_promotions = _detect  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "optionsr.agents.research.promotion_bridge", stub)
    return calls


def test_bridge_opens_pr_for_armed_survivor(monkeypatch, tmp_path: Path, capsys) -> None:
    """RESEARCH_PROMOTION_BRIDGE=1 + a held survivor -> open_promotion_pr receives
    the four decision-document paths + the board-votes digest (sha256 of the
    AUTO-PROMO record bytes)."""
    import hashlib

    mod = _load()
    monkeypatch.setenv("RESEARCH_PROMOTION_BRIDGE", "1")
    calls = _install_bridge_stub(monkeypatch)

    a1 = tmp_path / "A1_PRE_PAPER.md"
    a1.write_text("a1", encoding="utf-8")
    memo = tmp_path / "CAMP-x_promoted.md"
    memo.write_text("memo", encoding="utf-8")
    held_dir = tmp_path / "held"
    held_dir.mkdir()
    held = held_dir / "SYS-test.json"
    held.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(mod, "_HELD_PROMOTIONS_DIR", held_dir)
    promo_rec = tmp_path / "AUTO-PROMO-CAMP-x.md"
    promo_rec.write_text("three board votes", encoding="utf-8")

    mod._open_promotion_pr_for_survivor(
        key="SYS-test",
        correlation_id="CAMP-x",
        metrics={"auc": 0.6, "path_ic": 0.05, "dsr": 0.97, "net_sharpe": 1.3},
        a1_path=a1,
        memo_path=memo,
        auto_promotion_record=str(promo_rec),
    )

    assert len(calls["open"]) == 1
    kw = calls["open"][0]
    assert kw["key"] == "SYS-test"
    assert kw["correlation_id"] == "CAMP-x"
    assert kw["held_record_path"] == held
    assert kw["a1_path"] == a1
    assert kw["memo_path"] == memo
    assert kw["auto_promo_path"] == promo_rec
    assert kw["repo_root"] == mod._REPO_ROOT
    assert kw["now"].tzinfo is not None
    assert kw["board_votes_digest"] == hashlib.sha256(b"three board votes").hexdigest()
    assert "promo PR opened" in capsys.readouterr().out


def test_bridge_not_invoked_by_default(monkeypatch, tmp_path: Path) -> None:
    """Env unset (the unattended default): neither bridge entry point is
    touched, so a tick without gh credentials stays inert."""
    mod = _load()
    monkeypatch.delenv("RESEARCH_PROMOTION_BRIDGE", raising=False)
    calls = _install_bridge_stub(monkeypatch)
    a1 = tmp_path / "A1.md"
    a1.write_text("a1", encoding="utf-8")

    mod._open_promotion_pr_for_survivor(
        key="SYS-test",
        correlation_id="CAMP-x",
        metrics={},
        a1_path=a1,
        memo_path=None,
        auto_promotion_record=None,
    )
    mod._route_rejected_promotions()

    assert calls["open"] == []
    assert calls["detect"] == []


def test_rejected_promotion_routes_one_retest_entry(monkeypatch, tmp_path: Path) -> None:
    """A3 (LOCK-030 am-001): a promotion PR closed without merge parks the
    strategy in the retest queue with the operator's closing comment attached
    and an empty condition-dataset list (never re-arms by silence)."""
    from optionsr.agents.research.retest_queue import load_retest_entries

    mod = _load()
    monkeypatch.setenv("RESEARCH_PROMOTION_BRIDGE", "1")
    comment = "insufficient OOS spread capture; retest after the Q3 harvest"
    rejection = {
        "key": "SYS-rej",
        "edge_id": "EDGE-rej",
        "sleeve_id": "SYS-rej",
        "correlation_id": "CAMP-rej",
        "closing_comment": comment,
    }
    calls = _install_bridge_stub(monkeypatch, rejections=[rejection])
    queue = tmp_path / "retest_queue.md"
    monkeypatch.setattr(mod, "_RETEST_QUEUE_PATH", queue)

    mod._route_rejected_promotions()

    assert len(calls["detect"]) == 1
    assert calls["detect"][0]["state_dir"] == mod._PROMOTIONS_STATE_DIR
    assert calls["detect"][0]["now"].tzinfo is not None
    entries = load_retest_entries(queue)
    assert len(entries) == 1
    entry = entries[0]
    assert entry["edge_id"] == "EDGE-rej"
    assert entry["sleeve_id"] == "SYS-rej"
    assert entry["correlation_id"] == "CAMP-rej"
    assert entry["verdict"] == "OPERATOR-REJECTED"
    assert entry["queued_by"] == "promotion_bridge"
    assert entry["gaps"] == []
    assert entry["retest_condition"]["datasets"] == []
    assert entry["retest_condition"]["human"] == comment


def test_bridge_errors_are_never_fatal(monkeypatch, tmp_path: Path, capsys) -> None:
    """A raising bridge (e.g. gh unreachable) is logged and swallowed — the
    convenience path can never fail a research tick."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_PROMOTION_BRIDGE", "1")
    # Redirect ledger writes so the durable evidence log is never polluted.
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", tmp_path / "activity")
    _install_bridge_stub(monkeypatch, raise_on_call=True)
    a1 = tmp_path / "A1.md"
    a1.write_text("a1", encoding="utf-8")

    # Neither entry point may raise.
    mod._open_promotion_pr_for_survivor(
        key="SYS-err",
        correlation_id="CAMP-err",
        metrics={},
        a1_path=a1,
        memo_path=None,
        auto_promotion_record=None,
    )
    mod._route_rejected_promotions()

    err = capsys.readouterr().err
    assert "non-fatal" in err


def test_reject_sweep_runs_at_cycle_preflight(monkeypatch) -> None:
    """main() sweeps for operator-rejected promotion PRs BEFORE running the
    cycle (A3 preflight seam)."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    order: list[str] = []
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_route_rejected_promotions", lambda: order.append("sweep"))
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg())
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)

    import optionsr.agents.research.loop as loop_mod

    outcome = _FakeCycleOutcome()

    def _run(cfg: Any) -> _FakeCycleOutcome:
        order.append("cycle")
        return outcome

    monkeypatch.setattr(loop_mod, "run_cycle", _run)
    assert mod.main() == 0
    assert order == ["sweep", "cycle"]
    assert rows[-1]["disposition"] == "FAIL"


def test_p35_locked_tick_exits_before_reject_sweep_or_cycle(monkeypatch, capsys) -> None:
    """P3.5: a live cycle lock makes this scheduled tick SKIPPED_LOCKED."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    monkeypatch.setattr(
        mod,
        "_preflight_crash_recovery",
        lambda: types.SimpleNamespace(
            run_allowed=False,
            reason="cycle lock held by live pid 123",
            lock=None,
        ),
    )
    monkeypatch.setattr(
        mod,
        "_route_rejected_promotions",
        lambda: (_ for _ in ()).throw(AssertionError("sweep must not run")),
    )
    monkeypatch.setattr(
        mod,
        "build_loop_config",
        lambda **_kw: (_ for _ in ()).throw(AssertionError("cycle must not build")),
    )

    assert mod.main() == 0
    assert "cycle lock held by live pid 123" in capsys.readouterr().out
    assert rows[-1]["disposition"] == "SKIPPED_LOCKED"
    assert rows[-1]["halts"] == 1


def test_quant_army_crash_writes_crashed_cycle_ledger_row(monkeypatch) -> None:
    """P3.2: even a Quant-Army exception must leave a CRASHED tick row."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_LLM_SPEND_LEDGER", "/dev/null")
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    monkeypatch.setattr(mod, "_army_armed", lambda: True)
    _install_recovery_ok(monkeypatch, mod)
    rows = _capture_tick_rows(monkeypatch, mod)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)
    monkeypatch.setattr(mod, "_route_rejected_promotions", lambda: None)

    def _raise_army() -> int:
        raise RuntimeError("army exploded")

    monkeypatch.setattr(mod, "_run_army", _raise_army)

    with pytest.raises(RuntimeError, match="army exploded"):
        mod.main()
    assert rows[-1]["disposition"] == "CRASHED"
    assert rows[-1]["cid"].startswith("ARMY-ERR-")


# --- R6' construction guard: promote_fn MUST be the held-record writer ---


def test_promote_fn_guard_accepts_the_held_record_writer(monkeypatch, tmp_path: Path) -> None:
    """The callable minted by _make_promote_fn carries the terminal marker and
    passes the construction guard."""
    mod = _load()
    monkeypatch.setattr(mod, "_HELD_PROMOTIONS_DIR", tmp_path / "held")
    fn = mod._make_promote_fn()
    mod._assert_promote_fn_is_held_record_writer(fn)  # must not raise


def test_promote_fn_guard_rejects_a_direct_promote_callable() -> None:
    """Any promote_fn that is NOT the held-record writer fails loud at
    construction -- a direct registry-promote callable can never be silently
    wired in (R6', LOCK-030 am-001 A2)."""
    mod = _load()

    def _direct_promote(**_kw: Any) -> None:  # a would-be registry writer
        raise AssertionError("must never be invoked")

    with pytest.raises(RuntimeError, match="held-record writer"):
        mod._assert_promote_fn_is_held_record_writer(_direct_promote)


def test_build_loop_config_fail_louds_on_non_held_record_promote_fn(monkeypatch) -> None:
    """build_loop_config itself refuses to construct a LoopConfig around an
    unmarked promote_fn -- the guard runs at loop construction, not first use."""
    mod = _load()
    monkeypatch.setattr(mod, "_make_promote_fn", lambda: (lambda **_kw: None))
    with pytest.raises(RuntimeError, match="held-record writer"):
        mod.build_loop_config(enabled=False)


def test_build_loop_config_wires_the_held_record_writer() -> None:
    mod = _load()
    cfg = mod.build_loop_config(enabled=False)
    # The guard already ran inside build_loop_config; re-assert on the wired fn.
    mod._assert_promote_fn_is_held_record_writer(cfg.promote_fn)
