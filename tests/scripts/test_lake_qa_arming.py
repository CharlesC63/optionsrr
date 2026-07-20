"""DATA-4 QA-cadence arming tests — BUILD artifacts only, nothing armed.

Validates the launchd plist TEMPLATE for the weekly research-lake QA audit
(well-formed, caffeinate-wrapped, WEEKLY, RunAtLoad=false, logs repo-anchored,
points at the real audit entry) and the arm helper's ack-refusal path (launchctl
is never reachable — a tripwire shim proves the refusal is side-effect-free).
The scheduled job is the DATA-4 cadence: a dated artifact under
optionsr_logs/audits/ every week.
"""

from __future__ import annotations

import os
import plistlib
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
_TEMPLATE = _REPO / "scripts" / "research" / "com.optionsrr.lake-qa.plist.template"
_ARM_SCRIPT = _REPO / "scripts" / "research" / "arm_lake_qa.sh"
_AUDIT_ENTRY = _REPO / "scripts" / "audit_research_lake.py"


def _load_template() -> dict:
    return plistlib.loads(_TEMPLATE.read_bytes())


def test_plist_template_parses_and_is_labelled() -> None:
    assert _load_template()["Label"] == "com.optionsrr.lake-qa"


def test_plist_runs_the_real_audit_wrapped_in_caffeinate() -> None:
    args = _load_template()["ProgramArguments"]
    assert args[:2] == ["/usr/bin/caffeinate", "-i"]
    assert args[2] == "__REPO_ROOT__/.venv/bin/python"
    assert args[3] == "__REPO_ROOT__/scripts/audit_research_lake.py"
    assert "--dimensions" in args and "all" in args
    # The scheduled job must point at a REAL entry (guards a renamed/moved script).
    assert _AUDIT_ENTRY.is_file(), f"audit entry missing: {_AUDIT_ENTRY}"


def test_plist_never_fires_at_load_and_runs_weekly() -> None:
    plist = _load_template()
    assert plist["RunAtLoad"] is False  # bootstrap NEVER fires an immediate audit
    interval = plist["StartCalendarInterval"]
    # Weekday present == a WEEKLY (not daily) cadence.
    assert "Weekday" in interval, "QA cadence must be weekly (Weekday key present)"
    assert 0 <= interval["Weekday"] <= 7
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
        assert needle not in joined  # AWS creds resolve from the operator profile in-process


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


def _run_arm(*argv: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    """Run the arm helper with a tripwire launchctl/plutil shim FIRST on PATH,
    so any accidental bootstrap is caught (and never touches the real host)."""
    shim_dir = tmp_path / "shims"
    shim_dir.mkdir(exist_ok=True)
    for tool in ("launchctl", "plutil"):
        shim = shim_dir / tool
        shim.write_text(
            f'#!/bin/sh\necho "TRIPWIRE: {tool} invoked" >&2\n'
            f'touch "{shim_dir}/{tool}.called"\nexit 97\n',
            encoding="utf-8",
        )
        shim.chmod(shim.stat().st_mode | stat.S_IEXEC)
    env = dict(os.environ)
    env["PATH"] = f"{shim_dir}:{env['PATH']}"
    env["HOME"] = str(tmp_path / "home")  # never touch the real LaunchAgents dir
    return subprocess.run(
        ["bash", str(_ARM_SCRIPT), *argv],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        cwd=str(tmp_path),
    )


def test_arm_refuses_without_the_operator_ack(tmp_path: Path) -> None:
    result = _run_arm("arm", tmp_path=tmp_path)
    assert result.returncode != 0
    assert "proceed lake-qa weekly" in result.stderr
    assert "refusing to arm" in result.stderr
    assert not (tmp_path / "shims" / "launchctl.called").exists()


def test_arm_refuses_a_wrong_ack_phrase(tmp_path: Path) -> None:
    for wrong in ("proceed lake-qa", "yes", "proceed GATE 4 daily", "proceed lake-qa daily"):
        result = _run_arm("arm", "--operator-ack", wrong, tmp_path=tmp_path)
        assert result.returncode != 0, wrong
        assert "refusing to arm" in result.stderr, wrong
        assert not (tmp_path / "shims" / "launchctl.called").exists(), wrong


def test_arm_script_is_executable() -> None:
    assert _ARM_SCRIPT.stat().st_mode & stat.S_IEXEC, "arm_lake_qa.sh must be executable"
