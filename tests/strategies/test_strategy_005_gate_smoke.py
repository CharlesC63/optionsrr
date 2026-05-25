"""End-to-end smoke test for the Strategy 005 LOCK-018 gate runner.

Runs ``scripts/strategy_005/run_lock_018_gate.py --synthetic`` as a
subprocess on a tmp ``--decision-record-dir`` and asserts:

* the script exits 0 regardless of PASS / FAIL;
* a decision-record markdown lands at the expected path;
* the record contains the four-metric breakdown and the raw
  ``ShipMetricsReport`` JSON appendix;
* the runner's stdout closes with a JSON line whose ``verdict`` field
  is one of ``{"PASS", "FAIL"}``.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "scripts" / "strategy_005" / "run_lock_018_gate.py"


@pytest.fixture
def gate_record_dir(tmp_path: Path) -> Path:
    out = tmp_path / "decisions"
    out.mkdir()
    return out


def _run_gate(record_dir: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    src = str(_REPO_ROOT / "src")
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return subprocess.run(
        [
            sys.executable,
            str(_SCRIPT),
            "--synthetic",
            "--decision-record-dir",
            str(record_dir),
            *extra,
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=_REPO_ROOT,
        timeout=180,
    )


def test_gate_runner_exits_zero(gate_record_dir: Path) -> None:
    result = _run_gate(gate_record_dir)
    assert result.returncode == 0, (
        f"gate runner exited {result.returncode}:\n--- stdout ---\n"
        f"{result.stdout}\n--- stderr ---\n{result.stderr}"
    )


def test_gate_runner_writes_decision_record(gate_record_dir: Path) -> None:
    result = _run_gate(gate_record_dir)
    assert result.returncode == 0, result.stderr

    today_str = dt.datetime.now(tz=dt.UTC).strftime("%Y-%m-%d")
    expected = gate_record_dir / f"STRATEGY_005_LOCK_018_GATE_{today_str}.md"
    assert expected.exists(), (
        f"expected decision record at {expected}; got "
        f"{sorted(p.name for p in gate_record_dir.iterdir())}"
    )

    body = expected.read_text()
    assert "## Verdict:" in body
    assert "## Four-metric breakdown" in body
    assert "| AUC |" in body
    assert "| path-IC |" in body
    assert "| DSR |" in body
    assert "| post-cost Sharpe |" in body
    assert "Raw `ShipMetricsReport` JSON" in body
    assert "```json" in body


def test_gate_runner_emits_verdict_json(gate_record_dir: Path) -> None:
    result = _run_gate(gate_record_dir)
    assert result.returncode == 0, result.stderr

    # Last non-empty stdout line is the verdict JSON.
    out_lines = [ln for ln in result.stdout.splitlines() if ln.strip()]
    assert out_lines, "runner emitted no stdout"
    parsed = json.loads(out_lines[-1])
    assert parsed["verdict"] in {"PASS", "FAIL"}
    assert "record" in parsed
