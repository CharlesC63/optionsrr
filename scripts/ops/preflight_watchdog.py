#!/usr/bin/env python3
"""Read-only host-ops watchdog for the OptionsRR launchd/venv/fleet surfaces.

Motivation (PROGRESS.md addendum 18, 2026-08-02/03): the research loop's clock,
the iv_surface fleet, and the paper-shadow cycle all import the SAME ``.venv``
— a gutted venv is a single point of failure that today has ZERO monitoring,
and a launchd job that dies with EX_CONFIG (exit 78, e.g. a TCC denial) looks
exactly like a job that is quietly idling. This script observes and reports;
it NEVER remediates.

Checks (all read-only — stat/parse/exit-code only, no lake reads, no writes):

1. **venv import sanity** — ``<venv-python> -c "import yaml; from
   optionsr.agents.broker import AlpacaAdapter"`` must exit 0 (the modules the
   loop clock, the fleet, and the broker preflight all need). Run THIS script
   with a NON-VENV Python >= 3.11 (e.g. Homebrew ``/opt/homebrew/bin/python3``),
   never with the venv under test; a version guard below fails loud otherwise.
2. **launchd last-exit codes** — ``launchctl print gui/<uid>/<label>`` for
   every ``com.optionsrr.*`` job; a missing job or a non-zero last exit code
   is RED, and 78 (EX_CONFIG — the DEAD-not-idling launchd failure) gets its
   own loud message.
3. **fleet log freshness** — mtime age of the iv_surface fleet log plus the
   age of its last ``tickers done`` progress line
   (``optionsr_logs/build_2026_07_10/p14_iv_surface_v2_publish.log``).
4. **CYCLES_LEDGER tail age** — age of the last table row's timestamp in
   ``optionsr_logs/research/CYCLES_LEDGER.md`` (the addendum-18 BLOCKER
   signature is "no new row while the job claims loaded").

Age thresholds are OPERATOR-CONFIRM (LOCK-040 D6.1 posture: this script ships
NO invented staleness numbers). Without ``--fleet-max-age-hours`` /
``--ledger-max-age-hours`` the age checks REPORT the measured age and stay
green; supply the flags to make staleness RED. Missing/unparseable files are
always RED.

Exit status: 0 = all green (one summary line on stdout); 1 = at least one RED
(one loud line per failure). No notifications, no file writes, no remediation
— the operator wires this to launchd/notify. Suggested plist
(``~/Library/LaunchAgents/com.optionsrr.preflight-watchdog.plist``; interval
and thresholds are the operator's numbers)::

    <?xml version="1.0" encoding="UTF-8"?>
    <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
      "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
    <plist version="1.0"><dict>
      <key>Label</key><string>com.optionsrr.preflight-watchdog</string>
      <key>ProgramArguments</key><array>
        <string>/opt/homebrew/bin/python3</string>
        <string>/Users/charleslyding/Documents/Projects/optionsrr/scripts/ops/preflight_watchdog.py</string>
        <!-- operator adds --fleet-max-age-hours / --ledger-max-age-hours -->
      </array>
      <key>StartInterval</key><integer>OPERATOR-CONFIRM</integer>
      <key>StandardOutPath</key>
      <string>/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/runtime/watchdog.out.log</string>
      <key>StandardErrorPath</key>
      <string>/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/runtime/watchdog.err.log</string>
    </dict></plist>
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys

# This file must PARSE and fail loud on pre-3.11 interpreters (dt.UTC below is
# 3.11+): the runbook interpreter is host-installed, not the repo's toolchain,
# so the repo's py312 target does not apply here.
if sys.version_info < (3, 11):  # noqa: UP036
    _v = sys.version.split()[0]
    sys.stderr.write(
        f"preflight_watchdog: needs Python >= 3.11 (got {_v}) — use a non-venv "
        f"3.11+ interpreter, e.g. /opt/homebrew/bin/python3\n"
    )
    sys.exit(2)
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

#: Modules whose importability the venv check probes — yaml (config surface)
#: and the broker adapter (the deepest import chain the paper path needs).
VENV_PROBE_STMT = "import yaml; from optionsr.agents.broker import AlpacaAdapter"

#: The launchd jobs on this host (~/Library/LaunchAgents, verified 2026-08-05).
LAUNCHD_LABELS: tuple[str, ...] = (
    "com.optionsrr.research-cycle",
    "com.optionsrr.paper-shadow-cycle",
    "com.optionsrr.zerodte.capture.intraday",
    "com.optionsrr.zerodte.capture.eod",
)

#: Jobs the operator has RULED dormant (unloaded) — unloaded is their CORRECT
#: state; loaded-and-failing is the anomaly worth a RED. Per-label provenance
#: lives in DORMANT_PROVENANCE so each GREEN cites its own ruling: the zerodte
#: pair per PROGRESS.md SESSION-26 addendum 17 item 1 (unloaded pending UW
#: renewal); paper-shadow per the add.18 boot-out ruling (job re-homes to the
#: mini at the Phase-3 cutover) — entry sanctioned SESSION-30 add.8 after the
#: doctrine audit found its standing RED made watchdog exit-1 unable to
#: discriminate a real fault.
EXPECTED_DORMANT_LABELS: frozenset[str] = frozenset(
    {
        "com.optionsrr.zerodte.capture.intraday",
        "com.optionsrr.zerodte.capture.eod",
        "com.optionsrr.paper-shadow-cycle",
    }
)

#: The ruling each dormant label's GREEN detail cites (per-label so the
#: disclosure names the actual ruling, never a sibling's — the I4 class).
DORMANT_PROVENANCE: dict[str, str] = {
    "com.optionsrr.zerodte.capture.intraday": "addendum 17 item 1",
    "com.optionsrr.zerodte.capture.eod": "addendum 17 item 1",
    "com.optionsrr.paper-shadow-cycle": ("add.18 boot-out; re-homes at the Phase-3 cutover"),
}

#: launchd EX_CONFIG — the "job is DEAD, not idling" exit (TCC denial etc.).
EX_CONFIG = 78

DEFAULT_VENV_PYTHON = _REPO / ".venv" / "bin" / "python"
DEFAULT_FLEET_LOG = _REPO / "optionsr_logs" / "build_2026_07_10" / "p14_iv_surface_v2_publish.log"
DEFAULT_LEDGER = _REPO / "optionsr_logs" / "research" / "CYCLES_LEDGER.md"

# "2026-08-02 01:07:41,631 INFO iv_surface_v2: 2000/12252 tickers done [...]"
_FLEET_LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ .*?(?P<done>\d+)/(?P<total>\d+) tickers done"
)
# "| 2026-07-24T03:40:03Z | SKIP-... | ... |"
_LEDGER_ROW_RE = re.compile(r"^\|\s*(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\s*\|")
_LAST_EXIT_RE = re.compile(r"last exit code = (\d+)")

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


def _run(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(argv), capture_output=True, text=True, check=False)


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


def check_venv_import(python_bin: Path, runner: Runner = _run) -> CheckResult:
    """The shared venv must still import its critical modules (SPOF probe)."""
    name = "venv-import"
    if not python_bin.exists():
        return CheckResult(name, False, f"venv python missing: {python_bin}")
    proc = runner([str(python_bin), "-c", VENV_PROBE_STMT])
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()
        last = tail[-1] if tail else "no output"
        return CheckResult(
            name,
            False,
            f"venv GUTTED or broken: `{VENV_PROBE_STMT}` exited {proc.returncode} ({last})",
        )
    return CheckResult(name, True, f"{python_bin} imports ok")


def check_launchd_job(label: str, uid: int, runner: Runner = _run) -> CheckResult:
    """One job's launchctl state: loaded, and last exit code 0 / never-exited."""
    name = f"launchd:{label}"
    proc = runner(["launchctl", "print", f"gui/{uid}/{label}"])
    if proc.returncode != 0:
        if label in EXPECTED_DORMANT_LABELS:
            return CheckResult(
                name,
                True,
                f"not loaded — RULED DORMANT ({DORMANT_PROVENANCE[label]}), correct state",
            )
        return CheckResult(
            name, False, f"job NOT LOADED (launchctl print exited {proc.returncode})"
        )
    match = _LAST_EXIT_RE.search(proc.stdout)
    if match is None:
        return CheckResult(name, True, "loaded (no last-exit-code line — never exited)")
    code = int(match.group(1))
    if code == EX_CONFIG:
        return CheckResult(
            name,
            False,
            f"last exit code {EX_CONFIG} = EX_CONFIG (TCC/config denial) — the job is DEAD, not idling",
        )
    if code != 0:
        return CheckResult(name, False, f"non-zero last exit code {code}")
    return CheckResult(name, True, "loaded, last exit code 0")


def _hours(seconds: float) -> str:
    return f"{seconds / 3600:.1f}h"


def check_fleet_log(path: Path, now: dt.datetime, max_age_hours: float | None) -> CheckResult:
    """Fleet log mtime + last 'tickers done' line age (stat/read-only)."""
    name = "fleet-log"
    if not path.exists():
        return CheckResult(name, False, f"fleet log missing: {path}")
    mtime_age = (now - dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.UTC)).total_seconds()
    last_done: str | None = None
    last_done_age: float | None = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = _FLEET_LINE_RE.match(line)
        if match is not None:
            last_done = f"{match.group('done')}/{match.group('total')}"
            # Fleet log timestamps are host-local naive; compare in local time.
            stamp = dt.datetime.strptime(match.group("ts"), "%Y-%m-%d %H:%M:%S").astimezone()
            last_done_age = (now - stamp).total_seconds()
    if last_done is None:
        detail = f"mtime age {_hours(mtime_age)}; NO 'tickers done' line found"
        return CheckResult(name, False, detail)
    assert last_done_age is not None
    detail = f"mtime age {_hours(mtime_age)}; last progress {last_done} tickers done {_hours(last_done_age)} ago"
    if max_age_hours is not None and (
        mtime_age > max_age_hours * 3600 or last_done_age > max_age_hours * 3600
    ):
        return CheckResult(name, False, f"STALE beyond {max_age_hours}h: {detail}")
    return CheckResult(name, True, detail)


def check_ledger_tail(path: Path, now: dt.datetime, max_age_hours: float | None) -> CheckResult:
    """Age of the last CYCLES_LEDGER table row (the no-new-row BLOCKER probe)."""
    name = "cycles-ledger"
    if not path.exists():
        return CheckResult(name, False, f"ledger missing: {path}")
    last_ts: dt.datetime | None = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = _LEDGER_ROW_RE.match(line)
        if match is not None:
            last_ts = dt.datetime.strptime(match.group("ts"), "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=dt.UTC
            )
    if last_ts is None:
        return CheckResult(name, False, "no parseable timestamped table row found")
    age = (now - last_ts).total_seconds()
    detail = f"last row {last_ts.isoformat()} ({_hours(age)} ago)"
    if max_age_hours is not None and age > max_age_hours * 3600:
        return CheckResult(
            name,
            False,
            f"STALE beyond {max_age_hours}h — no new ledger row while the job claims loaded: {detail}",
        )
    return CheckResult(name, True, detail)


def run_checks(
    *,
    venv_python: Path,
    labels: Sequence[str],
    uid: int,
    fleet_log: Path,
    ledger: Path,
    now: dt.datetime,
    fleet_max_age_hours: float | None,
    ledger_max_age_hours: float | None,
    runner: Runner = _run,
) -> list[CheckResult]:
    results = [check_venv_import(venv_python, runner)]
    results.extend(check_launchd_job(label, uid, runner) for label in labels)
    results.append(check_fleet_log(fleet_log, now, fleet_max_age_hours))
    results.append(check_ledger_tail(ledger, now, ledger_max_age_hours))
    return results


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--venv-python", type=Path, default=DEFAULT_VENV_PYTHON)
    parser.add_argument("--fleet-log", type=Path, default=DEFAULT_FLEET_LOG)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument(
        "--fleet-max-age-hours",
        type=float,
        default=None,
        help="OPERATOR-CONFIRM staleness bound; omitted = report-only",
    )
    parser.add_argument(
        "--ledger-max-age-hours",
        type=float,
        default=None,
        help="OPERATOR-CONFIRM staleness bound; omitted = report-only",
    )
    args = parser.parse_args(argv)

    results = run_checks(
        venv_python=args.venv_python,
        labels=LAUNCHD_LABELS,
        uid=os.getuid(),
        fleet_log=args.fleet_log,
        ledger=args.ledger,
        now=dt.datetime.now(tz=dt.UTC),
        fleet_max_age_hours=args.fleet_max_age_hours,
        ledger_max_age_hours=args.ledger_max_age_hours,
        # Looked up at call time (module global) so tests can inject a fake.
        runner=_run,
    )

    reds = [r for r in results if not r.ok]
    if not reds:
        summary = "; ".join(f"{r.name}: {r.detail}" for r in results)
        print(f"PREFLIGHT-WATCHDOG GREEN — {summary}")
        return 0
    for r in reds:
        print(f"PREFLIGHT-WATCHDOG RED — {r.name}: {r.detail}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
