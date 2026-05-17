#!/usr/bin/env bash
# SessionStart hook — writes (or refreshes) .claude/session_start_marker so
# `progress-required.sh` can compare PROGRESS.md mtime against the session boot time.
#
# Exit 0 always — marker-write failures must not block session start.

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

MARKER="$REPO_ROOT/.claude/session_start_marker"

# Refresh the marker. Use `touch -a -m` so the mtime always advances.
mkdir -p "$(dirname "$MARKER")"
: > "$MARKER"
touch "$MARKER"

exit 0
