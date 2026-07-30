"""``optionsr.lib.notify``: the daily (topic, calendar day) rate limit.

Everything routes through the env seams (``OPTIONSRR_NOTIFY_STATE`` /
``OPTIONSRR_NOTICES_PATH``) so no test touches the real
``optionsr_logs/NOTICES.md`` or runtime state, and ``subprocess.run`` is
monkeypatched so no real macOS banner ever fires from the suite.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from optionsr.lib import notify as notify_mod


@pytest.fixture
def seams(tmp_path: Path, monkeypatch) -> tuple[Path, Path, list]:
    state = tmp_path / "runtime" / "notify_state.json"
    notices = tmp_path / "NOTICES.md"
    monkeypatch.setenv(notify_mod.NOTIFY_STATE_ENV, str(state))
    monkeypatch.setenv(notify_mod.NOTICES_PATH_ENV, str(notices))
    banners: list = []
    monkeypatch.setattr(notify_mod.subprocess, "run", lambda *a, **k: banners.append(a))
    return state, notices, banners


def _rows(notices: Path) -> list[str]:
    if not notices.is_file():
        return []
    return [ln for ln in notices.read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]


def test_second_call_same_topic_same_day_suppressed(seams) -> None:
    state, notices, _banners = seams
    assert notify_mod.notify("uw-auth", "first message") is True
    assert notify_mod.notify("uw-auth", "second message") is False
    rows = _rows(notices)
    assert len(rows) == 1
    assert "first message" in rows[0]
    assert "[uw-auth]" in rows[0]
    assert "uw-auth" in json.loads(state.read_text(encoding="utf-8"))


def test_different_topic_same_day_delivered(seams) -> None:
    _state, notices, _banners = seams
    assert notify_mod.notify("uw-auth", "one") is True
    assert notify_mod.notify("credit-halt", "two") is True
    assert len(_rows(notices)) == 2


def test_new_day_re_delivers(seams) -> None:
    state, notices, _banners = seams
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"credit-halt": "2000-01-01"}), encoding="utf-8")
    assert notify_mod.notify("credit-halt", "still halted") is True
    assert len(_rows(notices)) == 1


def test_corrupt_state_reads_as_empty_and_still_delivers(seams) -> None:
    state, notices, _banners = seams
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text("{not json", encoding="utf-8")
    assert notify_mod.notify("uw-auth", "message") is True
    assert len(_rows(notices)) == 1
    # The corrupt state was replaced with a valid one.
    assert "uw-auth" in json.loads(state.read_text(encoding="utf-8"))


def test_osascript_failure_swallowed(seams, monkeypatch) -> None:
    def _boom(*args, **kwargs):
        raise OSError("no GUI session")

    monkeypatch.setattr(notify_mod.subprocess, "run", _boom)
    assert notify_mod.notify("uw-auth", "message") is True
