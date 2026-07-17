#!/usr/bin/env bash
# arm_research_loop.sh — P3.1 arm | disarm | status for the standing research
# loop (GATE 4). OPERATOR-ONLY.
#
#   status                       show flag/plist/launchd/ledger state (read-only)
#   arm    --operator-ack "proceed GATE 4 daily"
#                                validate prerequisites (fail-LOUD), create the
#                                ENABLED flag, render the plist template, and
#                                launchctl bootstrap the daily job
#   disarm                       launchctl bootout the job, remove the rendered
#                                plist and the ENABLED flag
#
# HARD GATE: `arm` REFUSES to run unless invoked with the operator's literal
# GATE 4 acknowledgement:  --operator-ack "proceed GATE 4 daily"
# That phrase is the LOCK-030/RESEARCH_COMPLETE GATE 4 ack (cadence word
# required). No agent (Claude, Fugu, any harness) may ever execute this
# script — building it was Phase C item C1; ARMING IS THE OPERATOR'S ACTION.
# `disarm` and `status` intentionally need no ack: disarming is a safety
# action and must never be gated. The always-available mid-cycle halt is:
#     touch optionsr_logs/research/KILL      (honored per LLM turn)
#
# Scheduling is launchd ONLY (R11) — cron is FORBIDDEN (no serialization, and
# it silently skips events missed during sleep). The plist wraps the cycle in
# /usr/bin/caffeinate -i and sets RunAtLoad=false, so bootstrap NEVER fires an
# immediate cycle; the first tick happens at the daily StartCalendarInterval.
#
# arm prerequisites (all fail-LOUD, P2.5):
#   * coverage registry readable + R10 windows derivable (resolve_windows)
#   * dry-guard evaluable (prints the first-tick RUN/SKIP preview)
#   * cycle-flock machinery importable (P3.5 crash_recovery)
#   * .venv python + run_loop_cycle.py + plist template present
#   * KILL file absent
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LABEL="com.optionsrr.research-cycle"
TEMPLATE="$REPO_ROOT/scripts/research/$LABEL.plist.template"
TARGET_DIR="$HOME/Library/LaunchAgents"
TARGET="$TARGET_DIR/$LABEL.plist"
RESEARCH_DIR="$REPO_ROOT/optionsr_logs/research"
ENABLED_FLAG="$RESEARCH_DIR/ENABLED"
KILL_FILE="$RESEARCH_DIR/KILL"
LEDGER="$RESEARCH_DIR/CYCLES_LEDGER.md"
LAUNCHD_LOG_DIR="$RESEARCH_DIR/launchd"
VENV_PY="$REPO_ROOT/.venv/bin/python"
ACK_PHRASE="proceed GATE 4 daily"

die() { echo "arm_research_loop: ERROR: $*" >&2; exit 2; }

usage() {
    sed -n '2,32p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 2
}

MODE="${1:-}"
[ -n "$MODE" ] || usage
shift || true

ACK=""
while [ $# -gt 0 ]; do
    case "$1" in
        --operator-ack)
            [ $# -ge 2 ] || die "--operator-ack requires the literal gate phrase"
            ACK="$2"; shift 2 ;;
        *) die "unknown argument: $1" ;;
    esac
done

validate_prereqs() {
    [ -f "$TEMPLATE" ] || die "plist template missing: $TEMPLATE"
    [ -x "$VENV_PY" ] || die "venv python missing: $VENV_PY"
    [ -f "$REPO_ROOT/scripts/research/run_loop_cycle.py" ] || die "cycle entry missing"
    [ ! -f "$KILL_FILE" ] || die "KILL file present ($KILL_FILE) — remove it deliberately first"
    command -v launchctl >/dev/null 2>&1 || die "launchctl not found (macOS launchd required; cron is forbidden)"
    # Fail-LOUD prerequisite probe (P2.5): coverage registry -> R10 windows,
    # dry-guard evaluable (first-tick preview), flock machinery importable.
    PYTHONPATH="$REPO_ROOT/src" "$VENV_PY" - "$REPO_ROOT" <<'PY'
import sys
from pathlib import Path

repo = Path(sys.argv[1])
registry = repo / "config" / "data_coverage.yaml"

from optionsr.agents.research import crash_recovery  # noqa: F401  (flock machinery present)
from optionsr.agents.research.dry_guard import evaluate_dry_guard
from optionsr.agents.research.windows import resolve_windows

windows = resolve_windows(registry)
print(f"prereq OK: windows derived — discovery={windows.discovery} oos={windows.oos}")
decision = evaluate_dry_guard(
    registry_path=registry,
    ledger_path=repo / "optionsr_logs" / "research" / "CYCLES_LEDGER.md",
    prereg_dir=repo / "optionsr_logs" / "research" / "prereg",
)
verb = "RUN" if decision.run else "SKIP (SKIPPED_DRY)"
print(f"prereq OK: dry-guard evaluable — first tick would {verb}: {decision.reason}")
PY
}

case "$MODE" in
    arm)
        # THE GATE: refuse without the operator's literal GATE 4 ack.
        if [ "$ACK" != "$ACK_PHRASE" ]; then
            die "refusing to arm: requires --operator-ack \"$ACK_PHRASE\" (the literal GATE 4 acknowledgement; operator-only)"
        fi
        validate_prereqs
        mkdir -p "$LAUNCHD_LOG_DIR" "$TARGET_DIR"
        touch "$ENABLED_FLAG"
        RENDERED="$(mktemp)"
        sed "s|__REPO_ROOT__|$REPO_ROOT|g" "$TEMPLATE" > "$RENDERED"
        if command -v plutil >/dev/null 2>&1; then
            plutil -lint "$RENDERED" >/dev/null || die "rendered plist failed plutil -lint"
        fi
        mv "$RENDERED" "$TARGET"
        launchctl bootstrap "gui/$(id -u)" "$TARGET"
        echo "ARMED: $LABEL bootstrapped (gui/$(id -u)); RunAtLoad=false — first tick at the daily StartCalendarInterval."
        echo "ENABLED flag: $ENABLED_FLAG"
        echo "Halt any time: touch $KILL_FILE ; disarm: $0 disarm"
        ;;
    disarm)
        launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || echo "note: job was not bootstrapped"
        rm -f "$TARGET"
        rm -f "$ENABLED_FLAG"
        echo "DISARMED: bootout issued, rendered plist and ENABLED flag removed."
        echo "(A mid-cycle process, if any, honors: touch $KILL_FILE)"
        ;;
    status)
        echo "repo:          $REPO_ROOT"
        echo "ENABLED flag:  $([ -f "$ENABLED_FLAG" ] && echo present || echo absent)"
        echo "KILL file:     $([ -f "$KILL_FILE" ] && echo PRESENT || echo absent)"
        echo "rendered plist: $([ -f "$TARGET" ] && echo "$TARGET" || echo absent)"
        if command -v launchctl >/dev/null 2>&1; then
            if launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
                echo "launchd job:   bootstrapped ($LABEL)"
            else
                echo "launchd job:   not bootstrapped"
            fi
        else
            echo "launchd job:   launchctl unavailable on this host"
        fi
        if [ -f "$LEDGER" ]; then
            echo "--- last cycle-ledger rows ---"
            tail -n 5 "$LEDGER"
        fi
        ;;
    *)
        usage
        ;;
esac
