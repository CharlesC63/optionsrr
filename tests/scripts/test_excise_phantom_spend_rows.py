"""Excision script (operator-run) — hermetic tests against a sentinel ledger.

The suite-wide fixture (tests/conftest.py) already points
RESEARCH_LLM_SPEND_LEDGER at pytest tmp, so the script under test resolves the
sentinel path, never the production ledger. A sentinel ledger's md5 never
matches the census pin, so --execute tests pass --allow-md5-drift (the abort
without it is itself pinned by a test).
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "excise_phantom_spend_rows",
    Path(__file__).resolve().parents[2] / "scripts" / "research" / "excise_phantom_spend_rows.py",
)
assert _SPEC is not None and _SPEC.loader is not None
excise = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(excise)

_FP = sorted(excise.PHANTOM_FINGERPRINTS)[0]


def _phantom_row(cid: str = "GEN-abc123", ts: str = "2026-07-30T19:39:52.219Z") -> dict:
    return {
        "ts": ts,
        "correlation_id": cid,
        "model": excise.PHANTOM_MODEL,
        "prompt_sha256": _FP,
        "cost_usd_estimate": 0.00175,
        "calendar_month": "2026-07",
    }


def _real_row() -> dict:
    return {
        "ts": "2026-07-12T01:00:00Z",
        "correlation_id": "quant-20260712-1",
        "model": "claude-opus-4-8",
        "prompt_sha256": "f" * 64,
        "cost_usd_estimate": 0.31,
        "calendar_month": "2026-07",
    }


def _write_ledger(rows: list[dict]) -> Path:
    path = Path(os.environ["RESEARCH_LLM_SPEND_LEDGER"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def test_dry_run_reports_and_writes_nothing(capsys) -> None:
    path = _write_ledger([_real_row(), _phantom_row(), _phantom_row("HYP-xyz")])
    before = path.read_bytes()
    assert excise.main([]) == 0
    out = capsys.readouterr().out
    assert "3 total = 1 kept" in out and "2 phantom" in out
    assert "DRY RUN" in out
    assert path.read_bytes() == before


def test_execute_without_md5_pin_aborts(capsys) -> None:
    _write_ledger([_real_row(), _phantom_row()])
    with pytest.raises(SystemExit, match="census-pinned"):
        excise.main(["--execute"])


def test_execute_kill_absent_aborts(monkeypatch, tmp_path: Path) -> None:
    """The freeze precondition must fire when the loop is not provably paused.

    _repo_root is monkeypatched so the check never reads the real repo's KILL
    file — the runtime marker exists on the operator machine but not in CI
    checkouts, and this test must not depend on ambient machine state.
    """
    monkeypatch.setattr(excise, "_repo_root", lambda: tmp_path)
    _write_ledger([_real_row(), _phantom_row()])
    with pytest.raises(SystemExit, match="KILL"):
        excise.main(["--execute", "--allow-md5-drift"])


def test_execute_backs_up_quarantines_rewrites_and_post_verifies(
    capsys, monkeypatch, tmp_path: Path
) -> None:
    # Hermetic freeze precondition: a tmp repo root WITH a KILL marker, so the
    # test neither reads the real repo's runtime state nor needs the override.
    (tmp_path / "optionsr_logs" / "research").mkdir(parents=True)
    (tmp_path / "optionsr_logs" / "research" / "KILL").write_text("test-pause")
    monkeypatch.setattr(excise, "_repo_root", lambda: tmp_path)
    path = _write_ledger([_real_row(), _phantom_row(), _phantom_row("HYP-xyz")])
    assert excise.main(["--execute", "--allow-md5-drift"]) == 0
    out = capsys.readouterr().out
    assert "EXCISED 2 rows" in out
    kept = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(kept) == 1 and kept[0]["correlation_id"] == "quant-20260712-1"
    backups = list(path.parent.glob(f"{path.stem}.pre-excision-*{path.suffix}"))
    assert len(backups) == 1
    assert len(backups[0].read_text().splitlines()) == 3
    quarantines = list(path.parent.glob(f"{path.stem}.EXCISED-*{path.suffix}"))
    assert len(quarantines) == 1
    excised = [json.loads(line) for line in quarantines[0].read_text().splitlines()]
    assert len(excised) == 2
    assert all(r["prompt_sha256"] == _FP for r in excised)


def test_corroboration_lineage_failure_aborts() -> None:
    bad = _phantom_row()
    bad["correlation_id"] = "quant-20260713-9"  # fingerprint match, wrong lineage
    _write_ledger([_real_row(), bad])
    with pytest.raises(SystemExit, match="corroboration"):
        excise.main(["--execute", "--allow-md5-drift"])


def test_corroboration_burst_day_failure_aborts() -> None:
    drifted = _phantom_row(ts="2026-08-01T00:00:00Z")  # fingerprint on a ninth day
    _write_ledger([_real_row(), drifted])
    with pytest.raises(SystemExit, match="corroboration"):
        excise.main(["--execute", "--allow-md5-drift"])
