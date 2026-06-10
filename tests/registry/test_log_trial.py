"""Unit tests for ``scripts/log_trial.py``.

Test areas:
  1. read-empty — absent manifest initialises to n=0; --read returns 0.
  2. increment — first --increment returns 1; second --read returns 1.
  3. double-increment — two sequential increments return 1 then 2.
  4. history — --history returns correct JSON after increments.
  5. invalid-JSON — --read on a corrupt manifest aborts with exit 1.
  6. atomic-replace on concurrent increment (threading test with flock).
  7. init on --increment when file absent (first-call init path).
  8. monotonicity — N never goes backwards across multiple increments.

All tests run in temporary directories; no writes to the real manifest.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Load log_trial module without executing main
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "log_trial.py"


def _load_log_trial():
    spec = importlib.util.spec_from_file_location("log_trial", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["log_trial"] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


log_trial_mod = _load_log_trial()


# ---------------------------------------------------------------------------
# Fixture: isolated manifest in a tmp directory
# ---------------------------------------------------------------------------


@pytest.fixture()
def tmp_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Redirect MANIFEST_PATH, LOCK_PATH, and REPO_ROOT to a temp directory.

    REPO_ROOT is also redirected so the HEAD-ancestry guard's git calls operate
    on an empty non-git directory — they return non-zero / OSError, which the
    guard treats as "tolerate, proceed", keeping these pre-existing tests green.

    OPTIONSRR_ACTIVITY_ROOT is set to a temp subdirectory so any activity-log
    writes from _try_activity_log / _push_after_commit (e.g. persist.trial_commit_failed
    emitted when the commit fails because REPO_ROOT is not a git dir) land in the
    isolated tmp dir rather than polluting the real optionsr_logs/activity/ ledger.
    """
    manifest = tmp_path / "trial_manifest.json"
    lock = Path(str(manifest) + ".lock")
    monkeypatch.setattr(log_trial_mod, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(log_trial_mod, "LOCK_PATH", lock)
    # Point git operations at a non-git directory so the ancestry/regression-belt
    # guards fail gracefully (tolerate mode) rather than comparing against the
    # real committed manifest.
    monkeypatch.setattr(log_trial_mod, "REPO_ROOT", tmp_path)
    # Isolate all activity-log writes to the tmp directory.
    activity_root = tmp_path / "activity"
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(activity_root))
    return manifest


# ---------------------------------------------------------------------------
# Test 1: read on absent file initialises to 0
# ---------------------------------------------------------------------------


def test_read_absent_returns_0(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    assert not tmp_manifest.exists()
    rc = log_trial_mod.cmd_read()
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "0"
    # File should now exist, initialised
    assert tmp_manifest.exists()
    data = json.loads(tmp_manifest.read_text())
    assert data["n"] == 0
    assert data["history"] == []


# ---------------------------------------------------------------------------
# Test 2: first increment returns 1; subsequent read returns 1
# ---------------------------------------------------------------------------


def test_increment_returns_1(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    rc = log_trial_mod.cmd_increment()
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "1"

    # Second read should still show 1
    rc2 = log_trial_mod.cmd_read()
    assert rc2 == 0
    out2 = capsys.readouterr().out.strip()
    assert out2 == "1"


# ---------------------------------------------------------------------------
# Test 3: two increments return 1 then 2 (monotonic)
# ---------------------------------------------------------------------------


def test_double_increment(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    log_trial_mod.cmd_increment()
    out1 = capsys.readouterr().out.strip()
    log_trial_mod.cmd_increment()
    out2 = capsys.readouterr().out.strip()
    assert out1 == "1"
    assert out2 == "2"


# ---------------------------------------------------------------------------
# Test 4: history has correct entries after two increments
# ---------------------------------------------------------------------------


def test_history_after_increments(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    log_trial_mod.cmd_increment()
    capsys.readouterr()
    log_trial_mod.cmd_increment()
    capsys.readouterr()

    rc = log_trial_mod.cmd_history()
    assert rc == 0
    out = capsys.readouterr().out
    history = json.loads(out)
    assert len(history) == 2
    assert history[0]["n"] == 1
    assert history[1]["n"] == 2
    # Each record must have all four required fields
    for record in history:
        assert "n" in record
        assert "ts" in record
        assert "git_commit" in record
        assert "caller" in record


# ---------------------------------------------------------------------------
# Test 5: invalid JSON aborts with exit 1
# ---------------------------------------------------------------------------


def test_invalid_json_aborts(tmp_manifest: Path):
    tmp_manifest.parent.mkdir(parents=True, exist_ok=True)
    tmp_manifest.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        log_trial_mod.cmd_read()
    assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# Test 6: concurrent increments under threading (flock advisory)
# ---------------------------------------------------------------------------


def test_concurrent_increments_atomic(tmp_manifest: Path):
    """Two threads each increment 5 times; final N must equal 10."""
    errors: list[str] = []

    def _do_increments(count: int) -> None:
        for _ in range(count):
            try:
                log_trial_mod.cmd_increment()
            except Exception as exc:
                errors.append(str(exc))

    t1 = threading.Thread(target=_do_increments, args=(5,))
    t2 = threading.Thread(target=_do_increments, args=(5,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert errors == [], f"Increment raised: {errors}"
    data = json.loads(tmp_manifest.read_text())
    assert data["n"] == 10, f"Expected n=10, got n={data['n']}"
    assert len(data["history"]) == 10


# ---------------------------------------------------------------------------
# Test 7: --increment on absent file initialises then increments
# ---------------------------------------------------------------------------


def test_increment_absent_file_inits(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    assert not tmp_manifest.exists()
    rc = log_trial_mod.cmd_increment()
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "1"
    data = json.loads(tmp_manifest.read_text())
    assert data["n"] == 1
    assert len(data["history"]) == 1


# ---------------------------------------------------------------------------
# Test 8: N is strictly monotonic across many increments
# ---------------------------------------------------------------------------


def test_monotonic_n(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    results = []
    for _ in range(5):
        log_trial_mod.cmd_increment()
        out = capsys.readouterr().out.strip()
        results.append(int(out))
    assert results == [1, 2, 3, 4, 5]


# ---------------------------------------------------------------------------
# Test 9: --read on pre-existing file (n=3) returns 3
# ---------------------------------------------------------------------------


def test_read_existing_manifest(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    tmp_manifest.parent.mkdir(parents=True, exist_ok=True)
    tmp_manifest.write_text(
        json.dumps(
            {
                "n": 3,
                "history": [
                    {"n": 1, "ts": "t", "git_commit": "abc", "caller": "x"},
                    {"n": 2, "ts": "t", "git_commit": "abc", "caller": "x"},
                    {"n": 3, "ts": "t", "git_commit": "abc", "caller": "x"},
                ],
            }
        ),
        encoding="utf-8",
    )
    rc = log_trial_mod.cmd_read()
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "3"


# ---------------------------------------------------------------------------
# Test 10: main() --read wires to cmd_read
# ---------------------------------------------------------------------------


def test_main_read(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    rc = log_trial_mod.main(["--read"])
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "0"


# ---------------------------------------------------------------------------
# Test 11: main() --increment wires to cmd_increment
# ---------------------------------------------------------------------------


def test_main_increment(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    rc = log_trial_mod.main(["--increment"])
    assert rc == 0
    out = capsys.readouterr().out.strip()
    assert out == "1"


# ---------------------------------------------------------------------------
# Test 12: main() --history wires to cmd_history
# ---------------------------------------------------------------------------


def test_main_history(tmp_manifest: Path, capsys: pytest.CaptureFixture):
    rc = log_trial_mod.main(["--history"])
    assert rc == 0
    out = capsys.readouterr().out
    history = json.loads(out)
    assert isinstance(history, list)
