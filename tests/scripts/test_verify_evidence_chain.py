"""Tests for scripts/verify_evidence_chain.py (AUDIT-DURABILITY).

Hermetic, no network. Covers:
  - duplicate-N detection (S2-V6 signature) -> FINDING + non-zero exit
  - clean manifest == event count -> exit 0
  - manifest n > event count -> FINDING + non-zero exit
  - cemetery row count vs buried events (excess events = error)
  - pre-ledger rows -> INFO, not FINDING
  - empty activity dir -> clean exit (no crash)
  - prereg reachability check: path found -> OK; not found -> FINDING
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "verify_evidence_chain.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("verify_evidence_chain_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _write_research_jsonl(activity_dir: Path, records: list[dict[str, Any]]) -> None:
    """Write records to activity_dir/research/2026-06-10.jsonl."""
    research_dir = activity_dir / "research"
    research_dir.mkdir(parents=True, exist_ok=True)
    path = research_dir / "2026-06-10.jsonl"
    with path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")


def _manifest(n: int, history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"n": n, "history": history or []}


# ---------------------------------------------------------------------------
# Helpers for git-related stubs
# ---------------------------------------------------------------------------


def _stub_git_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make all subprocess.run git calls return rc=1 (ref absent / git unavailable)."""

    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)


# ---------------------------------------------------------------------------
# Test: clean case — manifest n matches unique event count
# ---------------------------------------------------------------------------


def test_clean_manifest_matches_events(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(2)), encoding="utf-8")

    _write_research_jsonl(
        activity_dir,
        [
            {"event": "research.trial_logged", "n": 1, "correlation_id": "c1"},
            {"event": "research.trial_logged", "n": 2, "correlation_id": "c2"},
        ],
    )
    _stub_git_unavailable(monkeypatch)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc == 0


# ---------------------------------------------------------------------------
# Test: duplicate-N detection (S2-V6 signature)
# ---------------------------------------------------------------------------


def test_duplicate_n_detected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(2)), encoding="utf-8")

    # Two events both claim n=2 — S2-V6 duplicate.
    _write_research_jsonl(
        activity_dir,
        [
            {"event": "research.trial_logged", "n": 1, "correlation_id": "c1"},
            {"event": "research.trial_logged", "n": 2, "correlation_id": "c2"},
            {"event": "research.trial_logged", "n": 2, "correlation_id": "c3"},
        ],
    )
    _stub_git_unavailable(monkeypatch)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc != 0, "duplicate-N must produce a non-zero exit"


# ---------------------------------------------------------------------------
# Test: manifest n > event count -> FINDING + non-zero exit
# ---------------------------------------------------------------------------


def test_manifest_n_exceeds_event_count(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(5)), encoding="utf-8")

    # Only 3 events logged — 2 lost.
    _write_research_jsonl(
        activity_dir,
        [
            {"event": "research.trial_logged", "n": 1, "correlation_id": "c1"},
            {"event": "research.trial_logged", "n": 2, "correlation_id": "c2"},
            {"event": "research.trial_logged", "n": 3, "correlation_id": "c3"},
        ],
    )
    _stub_git_unavailable(monkeypatch)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc != 0, "lost increments must produce non-zero exit"


# ---------------------------------------------------------------------------
# Test: cemetery event sum > parquet row count -> FINDING
# ---------------------------------------------------------------------------


def test_cemetery_event_sum_exceeds_parquet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(0)), encoding="utf-8")

    # Create a minimal parquet with 1 row.
    try:
        import pandas as pd

        df = pd.DataFrame([{"signal_id": "s1", "sleeve_id": "SL1"}])
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        df.to_parquet(data_dir / "cemetery.parquet", index=False)
    except ImportError:
        pytest.skip("pandas/pyarrow not available")

    # But events claim 3 buried — impossible.
    _write_research_jsonl(
        activity_dir,
        [
            {"event": "research.cemetery_write", "buried": 2, "correlation_id": "c1"},
            {"event": "research.cemetery_write", "buried": 1, "correlation_id": "c2"},
        ],
    )
    _stub_git_unavailable(monkeypatch)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc != 0, "event sum > parquet rows must produce non-zero exit"


# ---------------------------------------------------------------------------
# Test: pre-ledger rows (parquet > event sum) -> INFO, not FINDING -> exit 0
# ---------------------------------------------------------------------------


def test_pre_ledger_cemetery_rows_are_info_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(0)), encoding="utf-8")

    # Parquet has 16 pre-ledger rows; only 1 cemetery_write event.
    try:
        import pandas as pd

        rows = [{"signal_id": f"s{i}", "sleeve_id": "SL1"} for i in range(16)]
        df = pd.DataFrame(rows)
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        df.to_parquet(data_dir / "cemetery.parquet", index=False)
    except ImportError:
        pytest.skip("pandas/pyarrow not available")

    _write_research_jsonl(
        activity_dir,
        [{"event": "research.cemetery_write", "buried": 1, "correlation_id": "c1"}],
    )
    _stub_git_unavailable(monkeypatch)

    rc = mod.main(["--repo-root", str(tmp_path)])
    # Pre-ledger rows are INFO — should not produce a non-zero exit on their own.
    # (No trial divergence either since manifest n=0 and no trial_logged events.)
    assert rc == 0


# ---------------------------------------------------------------------------
# Test: empty activity dir -> no crash, exits 0
# ---------------------------------------------------------------------------


def test_empty_activity_dir_no_crash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(0)), encoding="utf-8")
    # No activity directory at all.
    _stub_git_unavailable(monkeypatch)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc == 0


# ---------------------------------------------------------------------------
# Test: prereg reachability — path found in a ref -> OK
# ---------------------------------------------------------------------------


def test_prereg_reachability_found(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(0)), encoding="utf-8")

    prereg_path = tmp_path / "optionsr_logs" / "research" / "prereg" / "PREREG-abc.md"
    prereg_path.parent.mkdir(parents=True, exist_ok=True)
    prereg_path.write_text("# prereg", encoding="utf-8")

    _write_research_jsonl(
        activity_dir,
        [
            {
                "event": "research.prereg_committed",
                "prereg_path": str(prereg_path),
                "correlation_id": "c1",
            }
        ],
    )

    # Stub git: rev-parse --verify returns 0 (ref exists), log --oneline returns a line.
    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        flat = " ".join(str(a) for a in cmd)
        if "rev-parse" in flat and "--verify" in flat:
            return subprocess.CompletedProcess(cmd, 0, stdout="abc123\n", stderr="")
        if "log" in flat and "--oneline" in flat:
            return subprocess.CompletedProcess(cmd, 0, stdout="abc123 add prereg\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc == 0


# ---------------------------------------------------------------------------
# Test: prereg reachability — path not found -> FINDING + non-zero exit
# ---------------------------------------------------------------------------


def test_prereg_reachability_not_found(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load()
    activity_dir = tmp_path / "optionsr_logs" / "activity"
    manifest_path = tmp_path / "optionsr_logs" / "trial_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(_manifest(0)), encoding="utf-8")

    prereg_path = tmp_path / "optionsr_logs" / "research" / "prereg" / "PREREG-missing.md"

    _write_research_jsonl(
        activity_dir,
        [
            {
                "event": "research.prereg_committed",
                "prereg_path": str(prereg_path),
                "correlation_id": "c1",
            }
        ],
    )

    # Stub: ref exists but log returns empty (no commit touches the file).
    def _fake_run(cmd: list[str], **kwargs: Any) -> Any:
        flat = " ".join(str(a) for a in cmd)
        if "rev-parse" in flat and "--verify" in flat:
            return subprocess.CompletedProcess(cmd, 0, stdout="abc123\n", stderr="")
        if "log" in flat and "--oneline" in flat:
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    rc = mod.main(["--repo-root", str(tmp_path)])
    assert rc != 0, "unreachable prereg must produce non-zero exit"
