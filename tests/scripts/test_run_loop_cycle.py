"""Hermetic tests for the research-loop scheduler entry (Task 5 wiring).

The real cycle needs Claude + the network, so these only test the
disabled-by-default safety, the promote adapter's sha256 helper, and that
``build_loop_config`` assembles the full team without running anything.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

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
    assert len(cfg.backlog) == 12  # the seed edge backlog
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


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
