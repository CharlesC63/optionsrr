#!/usr/bin/env bash
# Stop hook — blocks session end if PROGRESS.md was not updated in this worktree.
#
# Rule: every Claude Code session must leave a trace in PROGRESS.md describing
# what was accomplished. If PROGRESS.md does not exist, create a stub and warn.
# If it exists but its mtime is older than the session start, block the stop.
#
# Exit code semantics for Stop hooks:
#   0 = allow stop
#   2 = block stop, message goes back to the agent

set -u

find_repo_root() {
  local d
  d="$(pwd)"
  while [[ "$d" != "/" ]]; do
    if [[ -f "$d/pyproject.toml" ]]; then
      echo "$d"
      return 0
    fi
    d="$(dirname "$d")"
  done
  return 1
}

REPO_ROOT="$(find_repo_root)" || exit 0
cd "$REPO_ROOT" || exit 0

PROGRESS_FILE="$REPO_ROOT/PROGRESS.md"

if [[ ! -f "$PROGRESS_FILE" ]]; then
  cat >&2 <<EOF
BLOCK: PROGRESS.md does not exist in the worktree.
Create it and append one section describing what this session changed before stopping:
  - Files touched
  - LOCKs referenced
  - Ship-rule status (if any sleeve was tested)
  - Open questions
EOF
  exit 2
fi

# Compare mtime to session start. The session-start timestamp is taken to be
# the mtime of .claude/session_start_marker, written by the agent at boot.
# If the marker is missing, fall back to "modified in the last 8 hours".
MARKER="$REPO_ROOT/.claude/session_start_marker"

if [[ -f "$MARKER" ]]; then
  if [[ "$PROGRESS_FILE" -nt "$MARKER" ]]; then
    exit 0
  fi
  echo "BLOCK: PROGRESS.md was not updated in this session. Append a section summarising what changed." >&2
  exit 2
fi

# No marker — accept if PROGRESS.md modified in the last 8h (28800 seconds).
NOW="$(date +%s)"
MTIME="$(stat -f %m "$PROGRESS_FILE" 2>/dev/null || stat -c %Y "$PROGRESS_FILE" 2>/dev/null || echo 0)"
AGE=$(( NOW - MTIME ))
if (( AGE < 28800 )); then
  exit 0
fi

echo "BLOCK: PROGRESS.md has not been updated recently. Append a section summarising what changed." >&2
exit 2
