"""Hermetic tests for scripts/ops/preflight_watchdog.py.

No launchctl, no venv exec, no repo log reads: the subprocess seam is a fake
runner and every file is a tmp_path fixture (the same load-by-path pattern as
test_preflight_paper_account.py). Load-bearing properties: (1) each check is
read-only and pure given its injected inputs; (2) exit-78 (EX_CONFIG) is
distinguished from other non-zero launchd exits; (3) age thresholds are
report-only when omitted (OPERATOR-CONFIRM posture — the script ships no
staleness number) and RED only when the operator supplies them; (4) missing /
unparseable files are always RED; (5) green output is a single summary line
and exit 0, any RED is loud and exit 1.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "ops" / "preflight_watchdog.py"

_NOW = dt.datetime(2026, 8, 5, 12, 0, 0, tzinfo=dt.UTC)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("preflight_watchdog_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    # Register before exec: the script's frozen dataclass resolves its
    # PEP-563 string annotations through sys.modules[cls.__module__].
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def wd() -> ModuleType:
    return _load()


def _proc(returncode: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


# --- venv import check --------------------------------------------------------


def test_venv_check_green_on_import_ok(wd: ModuleType, tmp_path: Path) -> None:
    python = tmp_path / "python"
    python.touch()
    calls: list[list[str]] = []

    def runner(argv):  # type: ignore[no-untyped-def]
        calls.append(list(argv))
        return _proc(0)

    result = wd.check_venv_import(python, runner)
    assert result.ok
    assert calls == [[str(python), "-c", wd.VENV_PROBE_STMT]]
    assert "AlpacaAdapter" in wd.VENV_PROBE_STMT and "yaml" in wd.VENV_PROBE_STMT


def test_venv_check_red_on_import_failure(wd: ModuleType, tmp_path: Path) -> None:
    python = tmp_path / "python"
    python.touch()
    result = wd.check_venv_import(
        python, lambda argv: _proc(1, stderr="ModuleNotFoundError: No module named 'yaml'")
    )
    assert not result.ok
    assert "GUTTED" in result.detail
    assert "No module named 'yaml'" in result.detail


def test_venv_check_red_on_missing_interpreter(wd: ModuleType, tmp_path: Path) -> None:
    result = wd.check_venv_import(tmp_path / "nope" / "python", lambda argv: _proc(0))
    assert not result.ok
    assert "missing" in result.detail


# --- launchd check ------------------------------------------------------------


def test_launchd_green_on_zero_exit(wd: ModuleType) -> None:
    out = "state = running\n\tlast exit code = 0\n"
    result = wd.check_launchd_job("com.optionsrr.research-cycle", 501, lambda argv: _proc(0, out))
    assert result.ok


def test_launchd_red_on_ex_config_78_with_specific_message(wd: ModuleType) -> None:
    out = "state = not running\n\tlast exit code = 78\n"
    result = wd.check_launchd_job("com.optionsrr.research-cycle", 501, lambda argv: _proc(0, out))
    assert not result.ok
    assert "EX_CONFIG" in result.detail
    assert "DEAD" in result.detail


def test_launchd_red_on_other_nonzero_exit(wd: ModuleType) -> None:
    out = "last exit code = 1\n"
    result = wd.check_launchd_job(
        "com.optionsrr.paper-shadow-cycle", 501, lambda argv: _proc(0, out)
    )
    assert not result.ok
    assert "1" in result.detail
    assert "EX_CONFIG" not in result.detail


def test_launchd_red_when_job_not_loaded(wd: ModuleType) -> None:
    result = wd.check_launchd_job("com.optionsrr.research-cycle", 501, lambda argv: _proc(113))
    assert not result.ok
    assert "NOT LOADED" in result.detail


def test_launchd_dormant_labels_are_green_when_not_loaded(wd: ModuleType) -> None:
    """Every ruled-dormant label: unloaded is the CORRECT state, not a RED."""
    for label in sorted(wd.EXPECTED_DORMANT_LABELS):
        result = wd.check_launchd_job(label, 501, lambda argv: _proc(113))
        assert result.ok
        assert "RULED DORMANT" in result.detail


def test_launchd_dormant_paper_shadow_is_green_when_not_loaded(wd: ModuleType) -> None:
    """add.18 boot-out ruling: paper-shadow is deliberately unloaded until the
    Phase-3 mini cutover — unloaded is its CORRECT state, not a RED. Entry
    sanctioned SESSION-30 add.8 after the doctrine audit found the standing
    false-alarm made watchdog exit-1 unable to flag a real fault."""
    result = wd.check_launchd_job("com.optionsrr.paper-shadow-cycle", 501, lambda argv: _proc(113))
    assert result.ok
    assert "RULED DORMANT" in result.detail
    assert "add.18" in result.detail


def test_dormant_details_cite_per_label_provenance(wd: ModuleType) -> None:
    """Each dormant GREEN must cite THAT label's ruling, never a sibling's —
    a wrong provenance string is the printed-mislabel class (I4)."""
    zerodte = wd.check_launchd_job(
        "com.optionsrr.zerodte.capture.eod", 501, lambda argv: _proc(113)
    )
    shadow = wd.check_launchd_job("com.optionsrr.paper-shadow-cycle", 501, lambda argv: _proc(113))
    assert "addendum 17" in zerodte.detail
    assert "add.18" in shadow.detail


def test_launchd_dormant_zerodte_still_red_when_loaded_and_failing(wd: ModuleType) -> None:
    result = wd.check_launchd_job(
        "com.optionsrr.zerodte.capture.eod", 501, lambda argv: _proc(0, "last exit code = 1\n")
    )
    assert not result.ok


def test_launchd_green_when_never_exited(wd: ModuleType) -> None:
    result = wd.check_launchd_job(
        "com.optionsrr.research-cycle", 501, lambda argv: _proc(0, "state = running\n")
    )
    assert result.ok
    assert "never exited" in result.detail


def test_launchd_queries_the_gui_domain_of_the_given_uid(wd: ModuleType) -> None:
    seen: list[list[str]] = []

    def runner(argv):  # type: ignore[no-untyped-def]
        seen.append(list(argv))
        return _proc(0, "last exit code = 0")

    wd.check_launchd_job("com.optionsrr.zerodte.capture.eod", 501, runner)
    assert seen == [["launchctl", "print", "gui/501/com.optionsrr.zerodte.capture.eod"]]


def test_expected_labels_cover_the_four_host_jobs(wd: ModuleType) -> None:
    assert wd.LAUNCHD_LABELS == (
        "com.optionsrr.research-cycle",
        "com.optionsrr.paper-shadow-cycle",
        "com.optionsrr.zerodte.capture.intraday",
        "com.optionsrr.zerodte.capture.eod",
    )


# --- fleet log check ----------------------------------------------------------


def _fleet_log(tmp_path: Path, stamp: str) -> Path:
    path = tmp_path / "fleet.log"
    path.write_text(
        f"{stamp},998 INFO iv_surface_v2: 1800/12252 tickers done [budget {{}}]\n"
        "2026-08-02 02:23:15,337 WARNING iv_surface: RE-DERIVING something\n",
        encoding="utf-8",
    )
    return path


def test_fleet_log_report_only_without_threshold(wd: ModuleType, tmp_path: Path) -> None:
    path = _fleet_log(tmp_path, "2026-08-01 22:13:15")
    result = wd.check_fleet_log(path, _NOW, None)
    assert result.ok  # ancient, but no operator threshold -> report-only green
    assert "1800/12252" in result.detail


def test_fleet_log_red_beyond_operator_threshold(wd: ModuleType, tmp_path: Path) -> None:
    path = _fleet_log(tmp_path, "2026-08-01 22:13:15")
    result = wd.check_fleet_log(path, _NOW, 1.0)
    assert not result.ok
    assert "STALE" in result.detail


def test_fleet_log_red_when_missing(wd: ModuleType, tmp_path: Path) -> None:
    result = wd.check_fleet_log(tmp_path / "absent.log", _NOW, None)
    assert not result.ok
    assert "missing" in result.detail


def test_fleet_log_red_without_any_tickers_done_line(wd: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "fleet.log"
    path.write_text("2026-08-02 02:23:15,337 WARNING nothing structured here\n", encoding="utf-8")
    result = wd.check_fleet_log(path, _NOW, None)
    assert not result.ok
    assert "tickers done" in result.detail


# --- ledger tail check --------------------------------------------------------


_LEDGER_HEADER = (
    "| ts | id | a | b | detail | state | src | note |\n|---|---|---|---|---|---|---|---|\n"
)


def test_ledger_report_only_without_threshold(wd: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "CYCLES_LEDGER.md"
    path.write_text(
        _LEDGER_HEADER
        + "| 2026-07-24T03:29:37Z | SKIP-1 | 0 | 1 | x | HALTED | cycle_tick | kill |\n"
        + "| 2026-07-24T03:40:03Z | SKIP-2 | 0 | 1 | x | HALTED | cycle_tick | kill |\n",
        encoding="utf-8",
    )
    result = wd.check_ledger_tail(path, _NOW, None)
    assert result.ok
    assert "2026-07-24T03:40:03" in result.detail  # the LAST row wins


def test_ledger_red_beyond_operator_threshold(wd: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "CYCLES_LEDGER.md"
    path.write_text(
        _LEDGER_HEADER + "| 2026-07-24T03:40:03Z | SKIP | 0 | 1 | x | HALTED | cycle_tick | k |\n",
        encoding="utf-8",
    )
    result = wd.check_ledger_tail(path, _NOW, 24.0)
    assert not result.ok
    assert "STALE" in result.detail


def test_ledger_red_when_missing_or_unparseable(wd: ModuleType, tmp_path: Path) -> None:
    assert not wd.check_ledger_tail(tmp_path / "absent.md", _NOW, None).ok
    empty = tmp_path / "CYCLES_LEDGER.md"
    empty.write_text("# no table rows here\n", encoding="utf-8")
    result = wd.check_ledger_tail(empty, _NOW, None)
    assert not result.ok
    assert "no parseable" in result.detail


# --- aggregation / exit contract ---------------------------------------------


def test_main_green_prints_single_line_and_exits_zero(
    wd: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    python = tmp_path / "python"
    python.touch()
    fleet = _fleet_log(tmp_path, _NOW.astimezone().strftime("%Y-%m-%d %H:%M:%S"))
    ledger = tmp_path / "CYCLES_LEDGER.md"
    ledger.write_text(
        _LEDGER_HEADER
        + f"| {_NOW.strftime('%Y-%m-%dT%H:%M:%SZ')} | S | 0 | 1 | x | HALTED | cycle_tick | k |\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(wd, "_run", lambda argv: _proc(0, "last exit code = 0"))
    code = wd.main(
        [
            "--venv-python",
            str(python),
            "--fleet-log",
            str(fleet),
            "--ledger",
            str(ledger),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    lines = [line for line in out.splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0].startswith("PREFLIGHT-WATCHDOG GREEN")


def test_main_red_is_loud_and_exits_one(
    wd: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(wd, "_run", lambda argv: _proc(0, "last exit code = 78"))
    code = wd.main(
        [
            "--venv-python",
            str(tmp_path / "absent-python"),
            "--fleet-log",
            str(tmp_path / "absent.log"),
            "--ledger",
            str(tmp_path / "absent.md"),
        ]
    )
    out = capsys.readouterr().out
    assert code == 1
    assert "PREFLIGHT-WATCHDOG RED" in out
    assert "EX_CONFIG" in out  # the 78 diagnosis surfaces loudly


def test_script_is_read_only_by_construction(wd: ModuleType) -> None:
    source = _SCRIPT.read_text(encoding="utf-8")
    for verb in (
        "write_text",
        "write_bytes",
        "unlink",
        "os.remove",
        "shutil.",
        "kickstart",
        "bootout",
        "bootstrap",
    ):
        assert verb not in source, verb
    # The only subprocess surfaces are the import probe and launchctl print.
    assert "launchctl" in source and '"print"' in source
