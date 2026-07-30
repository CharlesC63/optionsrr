"""Operator notification helper — stdlib-only, no network (Phase-0 item 3).

One :func:`notify` call produces at most ONE operator-visible ping per
``(topic, calendar day)``: a best-effort macOS banner via ``osascript``
(failures swallowed — headless/CI/non-mac just skips it) plus a durable
append to ``optionsr_logs/NOTICES.md``. The rate-limit state lives in a small
JSON file under ``optionsr_logs/runtime/`` so a scheduler crash-looping every
tick (the 415-CRASHED class, 2026-07) cannot page the operator more than once
a day per topic. State-file IO failure fails OPEN toward notifying again —
for halt conditions, over-notifying beats silence.

Never pass secrets/tokens in ``message``: it lands in NOTICES.md and on
screen.

Env seams (same pattern as ``OPTIONSRR_ACTIVITY_ROOT`` /
``RESEARCH_LLM_SPEND_LEDGER``): ``OPTIONSRR_NOTIFY_STATE`` overrides the
rate-limit state file; ``OPTIONSRR_NOTICES_PATH`` overrides the notices
ledger. Both are read at call time so tests can redirect them.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

__all__ = ["NOTICES_PATH_ENV", "NOTIFY_STATE_ENV", "notify"]

NOTIFY_STATE_ENV = "OPTIONSRR_NOTIFY_STATE"
NOTICES_PATH_ENV = "OPTIONSRR_NOTICES_PATH"

# Repo root: this file is src/optionsr/lib/notify.py
#   parents[0]=lib parents[1]=optionsr parents[2]=src parents[3]=root
_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_STATE_PATH = _REPO_ROOT / "optionsr_logs" / "runtime" / "notify_state.json"
_DEFAULT_NOTICES_PATH = _REPO_ROOT / "optionsr_logs" / "NOTICES.md"


def _state_path() -> Path:
    override = os.environ.get(NOTIFY_STATE_ENV, "").strip()
    return Path(override) if override else _DEFAULT_STATE_PATH


def _notices_path() -> Path:
    override = os.environ.get(NOTICES_PATH_ENV, "").strip()
    return Path(override) if override else _DEFAULT_NOTICES_PATH


def _load_state(path: Path) -> dict[str, str]:
    """topic -> ISO date last notified; missing/corrupt state reads as empty."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


def _applescript_str(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _osascript_banner(topic: str, message: str) -> None:
    """Best-effort macOS banner; EVERY failure (non-mac, no GUI, timeout) is swallowed."""
    if sys.platform != "darwin":
        return
    script = (
        f"display notification {_applescript_str(message)} "
        f"with title {_applescript_str('OptionsRR: ' + topic)}"
    )
    try:
        subprocess.run(
            ["osascript", "-e", script],
            check=False,
            capture_output=True,
            timeout=10,
        )
    except Exception:
        pass


def notify(topic: str, message: str) -> bool:
    """Notify the operator, at most once per ``(topic, calendar day)`` (UTC).

    Returns True when delivered (NOTICES.md row appended + banner attempted),
    False when suppressed by the daily rate limit. IO failures never raise —
    a notification must not be able to crash its caller. Never pass secrets.
    """
    now = dt.datetime.now(dt.UTC)
    today = now.date().isoformat()
    state_path = _state_path()
    state = _load_state(state_path)
    if state.get(topic) == today:
        return False

    notices = _notices_path()
    try:
        notices.parent.mkdir(parents=True, exist_ok=True)
        header = (
            "" if notices.is_file() else "# Operator notices (appended by optionsr.lib.notify)\n\n"
        )
        with notices.open("a", encoding="utf-8") as fh:
            fh.write(f"{header}- {now.isoformat(timespec='seconds')} [{topic}] {message}\n")
    except OSError:
        pass

    _osascript_banner(topic, message)

    try:
        state[topic] = today
        state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = state_path.with_suffix(state_path.suffix + ".tmp")
        tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(state_path)
    except OSError:
        pass
    return True
