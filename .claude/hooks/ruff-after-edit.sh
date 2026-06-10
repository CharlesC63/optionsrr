#!/usr/bin/env bash
# PostToolUse hook — runs after Write/Edit/MultiEdit operations.
# Formats ONLY the edited file, with the repo's PINNED ruff (.venv/bin/ruff).
# Why: the previous version ran an unpinned uv-resolved ruff over the ENTIRE
# repo after every edit; a newer ruff (0.14.x vs the pinned 0.6.x) reformatted
# 13 out-of-scope files on every agent edit, polluting unrelated workstreams
# (found during PR-PERSIST-034). Exit 0 always — formatting must never block.

set -u

# The edited file arrives as JSON on stdin: {"tool_input": {"file_path": ...}}.
FILE="$(python3 -c '
import json, sys
try:
    print(json.load(sys.stdin).get("tool_input", {}).get("file_path", "") or "")
except Exception:
    pass
' 2>/dev/null)"

[[ -n "$FILE" && -f "$FILE" && "$FILE" == *.py ]] || exit 0

# Repo root = walk up from the edited file (NOT from CWD, which may be a
# different checkout). In a linked worktree .venv lives in the main checkout,
# so fall back to the git common dir's parent.
ROOT="$(cd "$(dirname "$FILE")" 2>/dev/null && pwd)" || exit 0
while [[ "$ROOT" != "/" && ! -f "$ROOT/pyproject.toml" ]]; do
  ROOT="$(dirname "$ROOT")"
done
[[ -f "$ROOT/pyproject.toml" ]] || exit 0

RUFF="$ROOT/.venv/bin/ruff"
if [[ ! -x "$RUFF" ]]; then
  COMMON="$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || exit 0
  RUFF="$(dirname "$COMMON")/.venv/bin/ruff"
fi
# Pinned ruff only — if it is not installed, do nothing rather than fall back
# to whatever ruff happens to be on PATH.
[[ -x "$RUFF" ]] || exit 0

"$RUFF" check --fix --quiet "$FILE" >/dev/null 2>&1 || true
"$RUFF" format --quiet "$FILE" >/dev/null 2>&1 || true

exit 0
