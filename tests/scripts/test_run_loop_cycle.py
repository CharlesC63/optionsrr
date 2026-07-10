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


def test_disabled_main_refuses_and_returns_zero(monkeypatch, capsys) -> None:
    mod = _load()
    monkeypatch.setattr(mod, "_is_armed", lambda: False)
    rc = mod.main()
    assert rc == 0
    out = capsys.readouterr().out
    assert "not running this tick" in out
    assert "disabled" in out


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
    assert len(cfg.backlog) == 15  # seed edge backlog (incl. EDGE-13/-14/-15, SYS-043/-047/-046)
    assert set(cfg.reviewers) == {"auditor", "tester", "risk"}


def test_build_loop_config_windows_are_disjoint() -> None:
    # The runner itself asserts #113 disjointness at construction; if the default
    # windows overlapped, build_loop_config would have raised here.
    mod = _load()
    cfg = mod.build_loop_config(enabled=False)
    assert cfg is not None


def test_disabled_default_cannot_run(monkeypatch) -> None:
    # Belt-and-suspenders: even if build_loop_config is reachable, an unarmed
    # main() never constructs it (preflight halts first).
    mod = _load()
    monkeypatch.setattr(mod, "_is_armed", lambda: False)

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


def _make_fake_run_cycle(outcome: _FakeCycleOutcome):
    """Return a stub run_cycle that records its call and returns outcome."""

    def _run_cycle(cfg: Any) -> _FakeCycleOutcome:
        return outcome

    return _run_cycle


def _make_stub_cfg(cid: str = "CAMP-stub") -> types.SimpleNamespace:
    """Minimal cfg stub that satisfies main()'s cid_factory wrap."""
    return types.SimpleNamespace(cid_factory=lambda: cid)


def test_mirror_called_after_cycle(monkeypatch) -> None:
    """_mirror_after_cycle must be called once after a successful armed cycle."""
    mod = _load()
    outcome = _FakeCycleOutcome(stage="gate_fail", correlation_id="CAMP-mirror-test")
    mirror_calls: list[str] = []

    def _fake_mirror(correlation_id: str) -> None:
        mirror_calls.append(correlation_id)

    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg())
    monkeypatch.setattr(mod, "_mirror_after_cycle", _fake_mirror)

    # Patch the local import of run_cycle inside main().
    import optionsr.agents.research.loop as loop_mod

    monkeypatch.setattr(loop_mod, "run_cycle", _make_fake_run_cycle(outcome))

    rc = mod.main()
    assert rc == 0
    assert mirror_calls == ["CAMP-mirror-test"]


def test_raising_mirror_does_not_change_cycle_outcome(monkeypatch) -> None:
    """A _mirror_after_cycle that raises must not change main()'s return value."""
    mod = _load()
    outcome = _FakeCycleOutcome(stage="gate_fail", correlation_id="CAMP-raise-mirror")

    def _raising_mirror(correlation_id: str) -> None:
        raise RuntimeError("S3 completely unreachable — should not propagate")

    monkeypatch.setattr(mod, "_is_armed", lambda: True)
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
    activity_root = tmp_path / "activity"
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
    monkeypatch.setattr(mod, "build_loop_config", lambda **_kw: _make_stub_cfg("CAMP-stub"))
    monkeypatch.setattr(mod, "_ACTIVITY_ROOT", activity_root)
    monkeypatch.setattr(mod, "_mirror_after_cycle", lambda cid: None)

    import optionsr.agents.research.loop as loop_mod

    def _boom(cfg: Any) -> None:
        raise RuntimeError("injected failure")

    monkeypatch.setattr(loop_mod, "run_cycle", _boom)

    with pytest.raises(RuntimeError, match="injected failure"):
        mod.main()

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
    activity_root = tmp_path / "activity"
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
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


def test_cycle_error_tombstone_fallback_cid_when_factory_never_fired(
    monkeypatch, tmp_path: Path
) -> None:
    """When the exception fires before cid_factory, correlation_id must start
    with 'CYCLE-ERR-' (the fallback)."""
    from datetime import UTC, datetime

    from optionsr.lib.activity_log import read_activity

    mod = _load()
    activity_root = tmp_path / "activity"
    monkeypatch.setattr(mod, "_is_armed", lambda: True)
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


# --- NO-PAPER POSTURE (operator ruling 2026-07-10): promotion hold switch ---


def test_paper_promotion_held_by_default(monkeypatch, tmp_path: Path, capsys) -> None:
    """Default (env unset): promote_fn never loads promote.py; it records the
    would-be promotion durably and returns success (cap over-counts, fail-safe)."""
    mod = _load()
    monkeypatch.delenv("RESEARCH_PAPER_PROMOTION", raising=False)
    monkeypatch.setattr(mod, "_HELD_PROMOTIONS_DIR", tmp_path / "held")

    def _boom(*a: Any, **k: Any) -> None:
        raise AssertionError("promote.py must not be loaded while promotion is held")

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
    assert "no-paper posture" in rec["reason"]
    assert "promotion HELD" in capsys.readouterr().out


def test_paper_promotion_enabled_passes_through(monkeypatch) -> None:
    """RESEARCH_PAPER_PROMOTION=1: the real adapter loads promote.py and calls
    promote() with force + sha256 (existing behaviour, unchanged)."""
    mod = _load()
    monkeypatch.setenv("RESEARCH_PAPER_PROMOTION", "1")
    calls: list[dict[str, Any]] = []

    stub = types.SimpleNamespace(promote=lambda **kw: calls.append(kw))
    monkeypatch.setattr(mod, "_load_script_module", lambda *a, **k: stub)
    fn = mod._make_promote_fn()
    fn(
        slot="current_paper",
        key="EDGE-test-enabled",
        artifact_uri="s3://bucket/artifact.json",
        metrics=None,
        lock_ref="LOCK-030",
        initiated_by="research_loop",
        promoted_by="board",
    )
    assert len(calls) == 1
    assert calls[0]["slot"] == "current_paper"
    assert calls[0]["force"] is True
    assert "artifact_sha256" in calls[0]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1", True), ("true", True), ("YES", True), ("", False), ("0", False), ("no", False)],
)
def test_paper_promotion_enabled_parsing(monkeypatch, raw: str, expected: bool) -> None:
    mod = _load()
    monkeypatch.setenv("RESEARCH_PAPER_PROMOTION", raw)
    assert mod._paper_promotion_enabled() is expected
