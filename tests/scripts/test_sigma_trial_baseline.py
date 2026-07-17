"""Tests for scripts/research/sigma_trial_baseline.py (A6 sigma_trial baseline).

Hermetic, no network. Covers:
  - keep-first de-dup of gate_result events sharing a correlation_id
  - trial_logged n-collision disclosure (ambiguous trial numbers)
  - stats: n / mean / std(ddof=1) / min / max for net_sharpe, oos_net_sharpe
  - tolerant parsing (malformed line skipped, bare NaN dsr tolerated)
  - missing ledger dir -> exit 2
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "research" / "sigma_trial_baseline.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("sigma_trial_baseline_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _write_fixture_ledger(ledger_dir: Path) -> None:
    """Two files (sorted-name order matters): a dup pair + an n=5 collision."""
    ledger_dir.mkdir(parents=True, exist_ok=True)
    day1: list[dict[str, Any]] = [
        {
            "event": "research.gate_result",
            "correlation_id": "CAMP-aaa",
            "net_sharpe": 1.0,
            "oos_net_sharpe": 0.5,
        },
        # duplicate correlation_id — keep-first must DROP this one
        {
            "event": "research.gate_result",
            "correlation_id": "CAMP-aaa",
            "net_sharpe": 99.0,
            "oos_net_sharpe": 99.0,
        },
        {"event": "research.trial_logged", "correlation_id": "CAMP-aaa", "n": 5},
    ]
    day2: list[dict[str, Any]] = [
        {"event": "research.gate_result", "correlation_id": "CAMP-bbb", "net_sharpe": 2.0},
        {"event": "research.trial_logged", "correlation_id": "CAMP-bbb", "n": 5},
    ]
    (ledger_dir / "2026-01-01.jsonl").write_text(
        "\n".join(json.dumps(r) for r in day1) + "\n", encoding="utf-8"
    )
    # bare NaN token (as in the real 2026-06-09 line) + one malformed line
    day2_text = "\n".join(json.dumps(r) for r in day2)
    day2_text = day2_text.replace(
        '"correlation_id": "CAMP-bbb", "net_sharpe": 2.0',
        '"correlation_id": "CAMP-bbb", "net_sharpe": 2.0, "dsr": NaN',
    )
    (ledger_dir / "2026-01-02.jsonl").write_text(day2_text + "\nnot-json{{{\n", encoding="utf-8")


def test_dedup_and_stats(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    mod = _load()
    ledger_dir = tmp_path / "research"
    _write_fixture_ledger(ledger_dir)

    rc = mod.main(["--ledger-dir", str(ledger_dir)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "gate_result_events_raw: 3" in out
    assert "gate_result_events_after_dedup: 2" in out
    assert "duplicates_dropped: ['CAMP-aaa']" in out
    # ambiguous trial number disclosed, not deduped
    assert "n=5 claimed by CAMP-aaa, CAMP-bbb" in out
    # net_sharpe over [1.0, 2.0]: mean 1.5, std(ddof=1) = 0.7071
    assert "  n:                         2" in out
    assert "mean:                      1.5000" in out
    assert "std(ddof=1) [sigma_trial]: 0.7071" in out
    assert "min:                       1.0000" in out
    assert "max:                       2.0000" in out
    # oos_net_sharpe present on only one kept event -> n=1, std n/a
    assert "oos_net_sharpe (present+finite on 1/2 events)" in out
    assert "std(ddof=1) [sigma_trial]: n/a (n<2)" in out


def test_dedup_keeps_first_values(tmp_path: Path) -> None:
    mod = _load()
    ledger_dir = tmp_path / "research"
    _write_fixture_ledger(ledger_dir)

    records, files_scanned = mod.load_events(ledger_dir)
    kept, dropped = mod.dedup_gate_results(records)

    assert files_scanned == 2
    assert dropped == ["CAMP-aaa"]
    assert [r["correlation_id"] for r in kept] == ["CAMP-aaa", "CAMP-bbb"]
    # keep-FIRST: the net_sharpe=99.0 later duplicate must not survive
    assert [r["net_sharpe"] for r in kept] == [1.0, 2.0]
    # bare NaN dsr parsed (not a crash), excluded from finite metric values
    values, skipped = mod.metric_values(kept, "dsr")
    assert values == [] and skipped == 1


def test_missing_ledger_dir_exits_2(tmp_path: Path) -> None:
    mod = _load()
    assert mod.main(["--ledger-dir", str(tmp_path / "nope")]) == 2
