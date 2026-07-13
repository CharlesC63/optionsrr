#!/usr/bin/env bash
# watch_cycle.sh — read-only operator watch surface for the research loop (P2.5/P2.4).
#
# Tails, in one pane, the newest cycle transcript AND the newest quant-scratchpad
# tool_logs so an operator can watch a running (or just-completed) Quant-Army
# cycle without touching any state.
#
# PURE CONVENIENCE TOOLING (binding):
#   * NO writes — it only reads and tails files (`tail`, `ls`, `find`, `cat`).
#   * NO lake reads — it never touches data/cache, S3, or any dataset.
#   * NO LLM calls — it spawns no Python, no model client, nothing networked.
# It cannot arm, halt, or perturb the loop; it is safe to run at any time and to
# Ctrl-C at any time.
#
# Usage:
#   scripts/research/watch_cycle.sh              # follow (tail -f) the live surface
#   scripts/research/watch_cycle.sh --once       # print the current tail once and exit
#   scripts/research/watch_cycle.sh --lines 200  # last N lines per source (default 40)
#   scripts/research/watch_cycle.sh --help
#
# The loop's KILL/ENABLE flags are managed elsewhere (touch .../KILL, .../ENABLED);
# this script never creates or removes them.

set -euo pipefail

# --- repo root (this script lives at scripts/research/) -----------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RESEARCH_DIR="$REPO_ROOT/optionsr_logs/research"
SCRATCHPAD_DIR="$RESEARCH_DIR/quant_scratchpads"
ACTIVITY_DIR="$REPO_ROOT/optionsr_logs/activity/research"

# Candidate "cycle transcript" sinks, newest-first preference. The launchd
# StandardOut/StandardErr logs (P3.1) are the live cycle transcript when the loop
# runs at cadence; the per-day research activity ledger is the durable fallback.
TRANSCRIPT_GLOBS=(
  "$RESEARCH_DIR/launchd.out.log"
  "$RESEARCH_DIR/launchd.err.log"
  "$ACTIVITY_DIR"/*.jsonl
)

LINES=40
FOLLOW=1

usage() {
  sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --once) FOLLOW=0; shift ;;
    --lines)
      shift
      [ "$#" -gt 0 ] || { echo "watch_cycle.sh: --lines needs a value" >&2; exit 2; }
      LINES="$1"; shift ;;
    --lines=*) LINES="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "watch_cycle.sh: unknown argument '$1' (see --help)" >&2; exit 2 ;;
  esac
done

case "$LINES" in
  ''|*[!0-9]*) echo "watch_cycle.sh: --lines must be a positive integer, got '$LINES'" >&2; exit 2 ;;
esac

# --- newest cycle transcript --------------------------------------------------
# Print the single newest readable transcript sink (mtime-sorted). Returns empty
# when nothing exists yet (a fresh checkout before any cycle has run).
newest_transcript() {
  local newest=""
  local candidate
  for candidate in "${TRANSCRIPT_GLOBS[@]}"; do
    [ -f "$candidate" ] || continue
    if [ -z "$newest" ] || [ "$candidate" -nt "$newest" ]; then
      newest="$candidate"
    fi
  done
  printf '%s' "$newest"
}

# --- newest quant tool_logs ---------------------------------------------------
# The newest cycle spawns N quants (one scratchpad each) that share a spawn
# stamp prefix (quant-<cycleTs>-<hash>-<book>-<i>). Group tool_logs by that
# per-cycle prefix and tail every tool_log from the newest cycle.
newest_tool_logs() {
  [ -d "$SCRATCHPAD_DIR" ] || return 0
  # Newest tool_log first; derive its cycle prefix (strip -<book>-<i> suffix),
  # then emit every tool_log whose scratchpad shares that prefix.
  local newest_log
  newest_log="$(find "$SCRATCHPAD_DIR" -type f -name tool_log.jsonl -print0 2>/dev/null \
    | xargs -0 ls -t 2>/dev/null | head -1 || true)"
  [ -n "$newest_log" ] || return 0
  local newest_scratch cycle_prefix
  newest_scratch="$(basename "$(dirname "$newest_log")")"
  # Strip the trailing -<book>-<index> (e.g. -h1-0) to get the cycle prefix.
  cycle_prefix="$(printf '%s' "$newest_scratch" | sed -E 's/-[a-z0-9]+-[0-9]+$//')"
  find "$SCRATCHPAD_DIR" -type f -name tool_log.jsonl -path "*${cycle_prefix}*" 2>/dev/null | sort
}

print_once() {
  local transcript
  transcript="$(newest_transcript)"
  echo "============================================================"
  echo "watch_cycle.sh — read-only research-loop watch  ($(date '+%F %T %Z'))"
  echo "repo: $REPO_ROOT"
  echo "============================================================"
  if [ -n "$transcript" ]; then
    echo "--- cycle transcript: $transcript (last $LINES) ---"
    tail -n "$LINES" "$transcript" || true
  else
    echo "--- cycle transcript: (none yet — no launchd log or research activity ledger) ---"
  fi
  echo
  local logs any=0
  logs="$(newest_tool_logs)"
  if [ -n "$logs" ]; then
    while IFS= read -r log; do
      [ -n "$log" ] || continue
      any=1
      echo "--- tool_log: ${log#"$REPO_ROOT"/} (last $LINES) ---"
      tail -n "$LINES" "$log" || true
      echo
    done <<< "$logs"
  fi
  if [ "$any" -eq 0 ]; then
    echo "--- quant tool_logs: (none yet — $SCRATCHPAD_DIR has no tool_log.jsonl) ---"
  fi
}

if [ "$FOLLOW" -eq 0 ]; then
  print_once
  exit 0
fi

# --- follow mode --------------------------------------------------------------
# Assemble the concrete file set ONCE, then `tail -f` it. New cycles spawn new
# scratchpads that this invocation won't pick up (re-run to re-scan); this keeps
# the watcher a dead-simple, dependency-free `tail -f` with no polling loop.
follow_targets=()
transcript="$(newest_transcript)"
[ -n "$transcript" ] && follow_targets+=("$transcript")
logs="$(newest_tool_logs)"
if [ -n "$logs" ]; then
  while IFS= read -r log; do
    [ -n "$log" ] && follow_targets+=("$log")
  done <<< "$logs"
fi

if [ "${#follow_targets[@]}" -eq 0 ]; then
  echo "watch_cycle.sh: nothing to watch yet (no cycle transcript, no quant tool_logs)." >&2
  echo "  Re-run once a cycle has started:  scripts/research/watch_cycle.sh" >&2
  exit 0
fi

echo "watch_cycle.sh — following $((${#follow_targets[@]})) source(s); Ctrl-C to stop:"
for t in "${follow_targets[@]}"; do
  echo "  * ${t#"$REPO_ROOT"/}"
done
echo "------------------------------------------------------------"
# `tail -F` (capital) tolerates truncation/rotation; the header shows each file.
exec tail -n "$LINES" -F "${follow_targets[@]}"
