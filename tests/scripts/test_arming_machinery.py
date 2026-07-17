"""P3.1 arming-machinery tests — BUILD artifacts only, nothing armed.

Validates the launchd plist TEMPLATE (well-formed, caffeinate-wrapped, daily,
RunAtLoad=false, logs under optionsr_logs/research/launchd/), the arm/disarm
helper's literal-GATE-4-ack refusal (the ONLY paths exercised are refusals —
launchctl is never reachable from these tests), and the no-crontab tripwire
(cron is FORBIDDEN, R11).
"""

from __future__ import annotations

import os
import plistlib
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
_TEMPLATE = _REPO / "scripts" / "research" / "com.optionsrr.research-cycle.plist.template"
_ARM_SCRIPT = _REPO / "scripts" / "research" / "arm_research_loop.sh"
_GUARD_MODULE = _REPO / "src" / "optionsr" / "agents" / "research" / "dry_guard.py"

# ---------------------------------------------------------------------------
# plist template well-formedness
# ---------------------------------------------------------------------------


def _load_template() -> dict:
    return plistlib.loads(_TEMPLATE.read_bytes())


def test_plist_template_parses_as_a_plist() -> None:
    plist = _load_template()
    assert plist["Label"] == "com.optionsrr.research-cycle"


def test_plist_wraps_the_cycle_in_caffeinate_i() -> None:
    args = _load_template()["ProgramArguments"]
    assert args[0] == "/usr/bin/caffeinate"
    assert args[1] == "-i"
    assert args[2] == "__REPO_ROOT__/.venv/bin/python"
    assert args[3] == "__REPO_ROOT__/scripts/research/run_loop_cycle.py"


def test_plist_never_fires_at_load_and_runs_daily() -> None:
    plist = _load_template()
    assert plist["RunAtLoad"] is False  # bootstrap NEVER fires an immediate cycle
    interval = plist["StartCalendarInterval"]
    # Hour+Minute (no Day/Weekday/Month keys) == a DAILY launchd cadence.
    assert set(interval) == {"Hour", "Minute"}
    assert 0 <= interval["Hour"] <= 23
    assert 0 <= interval["Minute"] <= 59


def test_plist_working_dir_env_and_logs_are_repo_anchored() -> None:
    plist = _load_template()
    assert plist["WorkingDirectory"] == "__REPO_ROOT__"
    assert plist["EnvironmentVariables"]["PYTHONPATH"] == "__REPO_ROOT__/src"
    prefix = "__REPO_ROOT__/optionsr_logs/research/launchd/"
    assert plist["StandardOutPath"].startswith(prefix)
    assert plist["StandardErrorPath"].startswith(prefix)
    assert plist["StandardOutPath"] != plist["StandardErrorPath"]


def test_plist_contains_no_secrets() -> None:
    env = _load_template()["EnvironmentVariables"]
    joined = " ".join(f"{k}={v}" for k, v in env.items()).lower()
    for needle in ("key", "token", "secret", "password"):
        assert needle not in joined  # ANTHROPIC_API_KEY resolves from ~/.optionsrr/.env in-process


@pytest.mark.skipif(shutil.which("plutil") is None, reason="plutil only exists on macOS")
def test_plist_template_passes_plutil_lint(tmp_path: Path) -> None:
    rendered = tmp_path / "rendered.plist"
    rendered.write_text(
        _TEMPLATE.read_text(encoding="utf-8").replace("__REPO_ROOT__", str(tmp_path)),
        encoding="utf-8",
    )
    result = subprocess.run(
        ["plutil", "-lint", str(rendered)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr


# ---------------------------------------------------------------------------
# arm/disarm helper — refusal paths ONLY (launchctl must stay unreachable)
# ---------------------------------------------------------------------------


def _run_script(
    *argv: str, tmp_path: Path, script: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the helper with a tripwire launchctl/plutil shim FIRST on PATH.

    ``script`` defaults to the real ``_ARM_SCRIPT``; pass a tmp-rooted copy to
    make the script's self-derived ``REPO_ROOT`` (and thus the ENABLED flag
    path) test-controlled rather than the real repo's.
    """
    shim_dir = tmp_path / "shims"
    shim_dir.mkdir(exist_ok=True)
    for tool in ("launchctl", "plutil"):
        shim = shim_dir / tool
        shim.write_text(
            f'#!/bin/sh\necho "TRIPWIRE: {tool} invoked" >&2\ntouch "{shim_dir}/{tool}.called"\nexit 97\n',
            encoding="utf-8",
        )
        shim.chmod(shim.stat().st_mode | stat.S_IEXEC)
    env = dict(os.environ)
    env["PATH"] = f"{shim_dir}:{env['PATH']}"
    env["HOME"] = str(tmp_path / "home")  # never touch the real LaunchAgents dir
    return subprocess.run(
        ["bash", str(script or _ARM_SCRIPT), *argv],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        cwd=str(tmp_path),
    )


def test_arm_refuses_without_the_literal_gate4_ack(tmp_path: Path) -> None:
    result = _run_script("arm", tmp_path=tmp_path)
    assert result.returncode != 0
    assert "proceed GATE 4 daily" in result.stderr
    assert "refusing to arm" in result.stderr
    assert not (tmp_path / "shims" / "launchctl.called").exists()


def test_arm_refuses_a_wrong_ack_phrase(tmp_path: Path) -> None:
    for wrong in ("proceed GATE 4", "proceed gate 4 daily", "yes", "proceed GATE 4 weekly"):
        result = _run_script("arm", "--operator-ack", wrong, tmp_path=tmp_path)
        assert result.returncode != 0, wrong
        assert "refusing to arm" in result.stderr, wrong
        assert not (tmp_path / "shims" / "launchctl.called").exists(), wrong


def test_refused_arm_leaves_no_enabled_flag_or_plist(tmp_path: Path) -> None:
    # Run a tmp-rooted COPY of the arm script so REPO_ROOT (which the script
    # derives from its own BASH_SOURCE, NOT from cwd) — and therefore the
    # ENABLED flag path — is fully test-controlled, instead of the real repo's
    # optionsr_logs/research/ENABLED (which may exist and forced the old
    # vacuous `... or True`).
    repo = tmp_path / "repo"
    script = repo / "scripts" / "research" / "arm_research_loop.sh"
    script.parent.mkdir(parents=True)
    script.write_text(_ARM_SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    enabled_flag = repo / "optionsr_logs" / "research" / "ENABLED"

    result = _run_script("arm", tmp_path=tmp_path, script=script)

    assert result.returncode != 0  # refused: no operator ack
    assert "refusing to arm" in result.stderr
    # The refusal fires before `touch "$ENABLED_FLAG"`, so no flag is created.
    assert not enabled_flag.exists()
    # And no rendered plist in the fake HOME (the refusal is side-effect-free).
    assert not (tmp_path / "home" / "Library").exists()


def test_no_mode_prints_usage_and_exits_nonzero(tmp_path: Path) -> None:
    result = _run_script(tmp_path=tmp_path)
    assert result.returncode != 0
    assert "arm" in result.stdout + result.stderr


def test_unknown_argument_is_rejected(tmp_path: Path) -> None:
    result = _run_script("arm", "--force", tmp_path=tmp_path)
    assert result.returncode != 0
    assert "unknown argument" in result.stderr


def test_script_header_documents_the_operator_only_gate() -> None:
    header = "\n".join(_ARM_SCRIPT.read_text(encoding="utf-8").splitlines()[:40])
    assert "proceed GATE 4 daily" in header
    assert "OPERATOR-ONLY" in header
    assert "cron" in header.lower()  # documents that cron is forbidden


# ---------------------------------------------------------------------------
# no-crontab tripwire (R11: launchd only; cron is FORBIDDEN)
# ---------------------------------------------------------------------------


def test_arming_machinery_never_references_crontab() -> None:
    files = [
        _TEMPLATE,
        _ARM_SCRIPT,
        _GUARD_MODULE,
        _REPO / "scripts" / "research" / "run_loop_cycle.py",
    ]
    pattern = re.compile(r"\bcrontab\b", re.IGNORECASE)
    for path in files:
        assert path.is_file(), path
        assert not pattern.search(
            path.read_text(encoding="utf-8")
        ), f"{path} references crontab — cron is FORBIDDEN (R11); launchd only"
