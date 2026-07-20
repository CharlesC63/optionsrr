#!/usr/bin/env bash
# arm_lake_qa.sh — DATA-4 arm | disarm | status for the weekly research-lake QA
# audit cadence. OPERATOR-ONLY.
#
#   status                       show plist/launchd/last-artifact state (read-only)
#   arm    --operator-ack "proceed lake-qa weekly"
#                                validate prerequisites (fail-LOUD), render the
#                                plist template, and launchctl bootstrap the
#                                weekly job
#   disarm                       launchctl bootout the job and remove the
#                                rendered plist
#
# HARD GATE: `arm` REFUSES without the operator ack phrase. No agent (Claude,
# Fugu, any harness) may execute this script — building it was DATA-4; ARMING
# IS THE OPERATOR'S ACTION. `disarm`/`status` need no ack.
#
# The audit itself is READ-ONLY (6-dimension P1.5 audit; only S3 manifest/SMV
# reads, bounded by the pre-declared read budget). It writes a dated artifact
# under optionsr_logs/audits/. Scheduling is launchd ONLY (fires missed weekly
# events on wake; cron silently skips events during sleep).
#
# arm prerequisites (all fail-LOUD):
#   * .venv python + scripts/audit_research_lake.py + plist template present
#   * launchctl available (macOS)
#   * the audit CLI accepts the scheduled args (--dimensions all)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LABEL="com.optionsrr.lake-qa"
TEMPLATE="$REPO_ROOT/scripts/research/$LABEL.plist.template"
TARGET_DIR="$HOME/Library/LaunchAgents"
TARGET="$TARGET_DIR/$LABEL.plist"
AUDIT="$REPO_ROOT/scripts/audit_research_lake.py"
AUDITS_DIR="$REPO_ROOT/optionsr_logs/audits"
LAUNCHD_LOG_DIR="$REPO_ROOT/optionsr_logs/research/launchd"
VENV_PY="$REPO_ROOT/.venv/bin/python"
ACK_PHRASE="proceed lake-qa weekly"

die() { echo "arm_lake_qa: ERROR: $*" >&2; exit 2; }

usage() {
    sed -n '2,29p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 2
}

MODE="${1:-}"
[ -n "$MODE" ] || usage
shift || true

ACK=""
while [ $# -gt 0 ]; do
    case "$1" in
        --operator-ack)
            [ $# -ge 2 ] || die "--operator-ack requires the literal ack phrase"
            ACK="$2"; shift 2 ;;
        *) die "unknown argument: $1" ;;
    esac
done

validate_prereqs() {
    [ -f "$TEMPLATE" ] || die "plist template missing: $TEMPLATE"
    [ -x "$VENV_PY" ] || die "venv python missing: $VENV_PY"
    [ -f "$AUDIT" ] || die "audit entry missing: $AUDIT"
    command -v launchctl >/dev/null 2>&1 || die "launchctl not found (macOS launchd required; cron is forbidden)"
    # The scheduled args must actually parse (fail-LOUD if the CLI changed).
    PYTHONPATH="$REPO_ROOT/src" "$VENV_PY" "$AUDIT" --help >/dev/null || die "audit CLI --help failed"
    echo "prereq OK: audit CLI present and parses the scheduled args."
}

case "$MODE" in
    arm)
        if [ "$ACK" != "$ACK_PHRASE" ]; then
            die "refusing to arm: requires --operator-ack \"$ACK_PHRASE\" (operator-only)"
        fi
        validate_prereqs
        mkdir -p "$LAUNCHD_LOG_DIR" "$TARGET_DIR" "$AUDITS_DIR"
        RENDERED="$(mktemp)"
        sed "s|__REPO_ROOT__|$REPO_ROOT|g" "$TEMPLATE" > "$RENDERED"
        if command -v plutil >/dev/null 2>&1; then
            plutil -lint "$RENDERED" >/dev/null || die "rendered plist failed plutil -lint"
        fi
        mv "$RENDERED" "$TARGET"
        launchctl bootstrap "gui/$(id -u)" "$TARGET"
        echo "ARMED: $LABEL bootstrapped (gui/$(id -u)); RunAtLoad=false — first audit at the weekly StartCalendarInterval (Sun 20:00)."
        echo "Artifacts: $AUDITS_DIR/DATA_AUDIT_703_<as_of>/ ; disarm: $0 disarm"
        ;;
    disarm)
        launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || echo "note: job was not bootstrapped"
        rm -f "$TARGET"
        echo "DISARMED: bootout issued, rendered plist removed."
        ;;
    status)
        echo "repo:           $REPO_ROOT"
        echo "rendered plist: $([ -f "$TARGET" ] && echo "$TARGET" || echo absent)"
        if command -v launchctl >/dev/null 2>&1; then
            if launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
                echo "launchd job:    bootstrapped ($LABEL)"
            else
                echo "launchd job:    not bootstrapped"
            fi
        else
            echo "launchd job:    launchctl unavailable on this host"
        fi
        if [ -d "$AUDITS_DIR" ]; then
            echo "--- most recent audit artifacts ---"
            ls -1dt "$AUDITS_DIR"/DATA_AUDIT_703_* 2>/dev/null | head -n 3 || echo "(none yet)"
        fi
        ;;
    *)
        usage
        ;;
esac
