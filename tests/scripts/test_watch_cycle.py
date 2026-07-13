"""Hermetic tests for scripts/research/watch_cycle.sh (P2.4 watch surface).

Pure convenience tooling: the script only reads/tails files. These tests run it
against a synthetic repo layout under tmp_path (via a copy of the script whose
REPO_ROOT resolves to the fixture) and assert:
  * it is read-only (no files created/removed under the fixture);
  * ``--once`` prints the newest cycle transcript + every tool_log of the
    NEWEST cycle (grouped by spawn-stamp cycle prefix), not older cycles;
  * arg validation (--lines, unknown args) exits non-zero;
  * an empty research dir degrades gracefully (exit 0, no crash).

The script derives REPO_ROOT from its own location (scripts/research/ -> ../..),
so the fixture copies it to <tmp>/scripts/research/watch_cycle.sh and builds the
optionsr_logs/ tree beside it.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "scripts" / "research" / "watch_cycle.sh"


def _install(tmp_path: Path) -> Path:
    """Copy the script into a fixture repo so REPO_ROOT resolves to tmp_path."""
    dest_dir = tmp_path / "scripts" / "research"
    dest_dir.mkdir(parents=True)
    dest = dest_dir / "watch_cycle.sh"
    shutil.copy2(_SCRIPT, dest)
    (tmp_path / "optionsr_logs" / "research").mkdir(parents=True)
    (tmp_path / "optionsr_logs" / "activity" / "research").mkdir(parents=True)
    return dest


def _run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(script), *args],
        capture_output=True,
        text=True,
        timeout=30,
    )


def _snapshot(root: Path) -> set[Path]:
    return {p for p in root.rglob("*")}


def test_help_lists_read_only_contract(tmp_path: Path) -> None:
    script = _install(tmp_path)
    res = _run(script, "--help")
    assert res.returncode == 0
    assert "read-only" in res.stdout.lower()
    assert "NO writes" in res.stdout
    # The header block must not leak the shell prologue.
    assert "set -euo pipefail" not in res.stdout


def test_empty_state_exits_zero_and_writes_nothing(tmp_path: Path) -> None:
    script = _install(tmp_path)
    before = _snapshot(tmp_path)
    res = _run(script, "--once")
    assert res.returncode == 0
    assert "none yet" in res.stdout.lower()
    assert _snapshot(tmp_path) == before  # read-only: nothing created


def test_once_tails_newest_transcript_and_newest_cycle_tool_logs(tmp_path: Path) -> None:
    script = _install(tmp_path)
    research = tmp_path / "optionsr_logs" / "research"
    activity = tmp_path / "optionsr_logs" / "activity" / "research"
    scratch = research / "quant_scratchpads"

    # Two research activity ledgers; the launchd log is newest of all.
    (activity / "2026-07-10.jsonl").write_text('{"event":"old_ledger_line"}\n')
    (research / "launchd.out.log").write_text("NEWEST_TRANSCRIPT_LINE cycle running\n")

    # An OLD cycle (two quants) and a NEW cycle (two quants). Same spawn-stamp
    # shape: quant-<cycleTs>-<hash>-<book>-<i>.
    old = [
        scratch / "quant-20260101T000000-aaaaaa-h1-0",
        scratch / "quant-20260101T000000-aaaaaa-h2-1",
    ]
    new = [
        scratch / "quant-20260202T000000-bbbbbb-h1-0",
        scratch / "quant-20260202T000000-bbbbbb-h3-2",
    ]
    for d in old:
        d.mkdir(parents=True)
        (d / "tool_log.jsonl").write_text('{"tool":"OLD_CYCLE_TOOL_LINE"}\n')
    for d in new:
        d.mkdir(parents=True)
        (d / "tool_log.jsonl").write_text('{"tool":"NEW_CYCLE_TOOL_LINE"}\n')

    # Make the NEW cycle's tool_logs the most-recently-modified.
    import os
    import time

    now = time.time()
    for d in old:
        os.utime(d / "tool_log.jsonl", (now - 1000, now - 1000))
    for d in new:
        os.utime(d / "tool_log.jsonl", (now, now))

    before = _snapshot(tmp_path)
    res = _run(script, "--once")
    assert res.returncode == 0, res.stderr

    # Newest transcript is the launchd log, not either ledger.
    assert "NEWEST_TRANSCRIPT_LINE" in res.stdout
    assert "old_ledger_line" not in res.stdout

    # Both NEW-cycle tool_logs are tailed; neither OLD-cycle log is.
    assert res.stdout.count("NEW_CYCLE_TOOL_LINE") == 2
    assert "OLD_CYCLE_TOOL_LINE" not in res.stdout
    # Both new scratchpads are named in the section headers.
    assert "quant-20260202T000000-bbbbbb-h1-0" in res.stdout
    assert "quant-20260202T000000-bbbbbb-h3-2" in res.stdout

    # Read-only: no fixture file created or removed.
    assert _snapshot(tmp_path) == before


def test_lines_and_unknown_arg_validation(tmp_path: Path) -> None:
    script = _install(tmp_path)
    bad_lines = _run(script, "--lines", "abc")
    assert bad_lines.returncode == 2
    assert "positive integer" in bad_lines.stderr

    unknown = _run(script, "--bogus")
    assert unknown.returncode == 2
    assert "unknown argument" in unknown.stderr


def test_lines_value_is_respected(tmp_path: Path) -> None:
    script = _install(tmp_path)
    research = tmp_path / "optionsr_logs" / "research"
    (research / "launchd.out.log").write_text("".join(f"line{i}\n" for i in range(100)))
    res = _run(script, "--once", "--lines", "5")
    assert res.returncode == 0
    # tail -n 5 of the transcript -> only the last 5 lines appear.
    assert "line99" in res.stdout
    assert "line95" in res.stdout
    assert "line94" not in res.stdout


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
