#!/usr/bin/env bash
# PostToolUse hook — runs after Write/Edit/MultiEdit operations.
# Auto-formats and auto-fixes any Python file touched by Claude.
# Exit 0 always — formatting failures must not block the agent loop.

set -u

# Find repo root (the directory containing pyproject.toml). Walk up from CWD.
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

# Only run if uv + ruff are available.
if ! command -v uv >/dev/null 2>&1; then
  exit 0
fi

# Best-effort lint+format. Never block.
uv run ruff check --fix --quiet . >/dev/null 2>&1 || true
uv run ruff format --quiet . >/dev/null 2>&1 || true

exit 0
