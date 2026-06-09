#!/usr/bin/env bash
# Per-guild path allow-list enforcement (Phase A1 swarm firewall).
#
# Closed-by-default: a missing/unknown $ACTIVE_GUILD hard-fails. Installed
# per-Lead-worktree by launcher._install_guild_hook (as pre-commit / pre-push) —
# NEVER wired into the shared .claude/settings.json, so operator sessions are
# unaffected.
#
# Delegates the YAML parse + glob match to optionsr.agents.swarm.guild_check so
# the logic is shared with the pytest suite. The module + allow-list are resolved
# relative to THIS script's repo (where guild-check.sh lives), not the working
# tree being checked, so a temp-repo test still finds them.
#
# Usage:
#   guild-check.sh PATH ...      # explicit changed paths (tests)
#   guild-check.sh --staged      # git diff --cached   (pre-commit)
#   guild-check.sh --push        # git diff vs origin/main (pre-push)
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # .../.claude/hooks
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"               # repo root

PY="${REPO_ROOT}/.venv/bin/python"
[ -x "$PY" ] || PY="$(command -v python3 || command -v python)"

# Default to --staged when invoked as a git hook with no args.
if [ "$#" -eq 0 ]; then
  set -- --staged
fi

exec env PYTHONPATH="${REPO_ROOT}/src" \
  GUILD_ALLOWLISTS="${GUILD_ALLOWLISTS:-${REPO_ROOT}/.claude/guild_allowlists.yaml}" \
  "$PY" -m optionsr.agents.swarm.guild_check "$@"
