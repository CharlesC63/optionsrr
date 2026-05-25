#!/usr/bin/env bash
# LOCK-023 — Strategy Charter immutability: block commits that modify
# feature_registry/strategy_charter/ files without the LOCK-023 amendment
# tagline in the commit message.
#
# Usage as a git commit-msg hook (per-clone, opt-in until central wiring lands):
#
#     ln -s ../../.claude/hooks/charter-immutable.sh .git/hooks/commit-msg
#
# Or invoke manually with the commit message file path:
#
#     .claude/hooks/charter-immutable.sh .git/COMMIT_EDITMSG
#
# Exit codes:
#   0 — no charter files touched, or amendment tagline present
#   1 — charter files touched without amendment tagline (commit blocked)
#
# The amendment procedure is documented in
# optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md.

set -eu

CHANGED_CHARTER="$(git diff --cached --name-only --diff-filter=AM 2>/dev/null \
    | grep -E '^feature_registry/strategy_charter/.*\.(yaml|md)$' || true)"

if [ -z "$CHANGED_CHARTER" ]; then
    exit 0
fi

COMMIT_MSG_FILE="${1:-}"
if [ -z "$COMMIT_MSG_FILE" ] || [ ! -f "$COMMIT_MSG_FILE" ]; then
    # Invoked outside the commit-msg context: the CI drift gate
    # (tests/test_strategy_charter_drift.py) still enforces the manifest pin.
    exit 0
fi

if grep -q "LOCK-023 charter amendment per decision record" "$COMMIT_MSG_FILE"; then
    exit 0
fi

cat >&2 <<EOF
ERROR: .claude/hooks/charter-immutable.sh — commit modifies
feature_registry/strategy_charter/ files without a LOCK-023 amendment record:

$CHANGED_CHARTER

LOCK-023 requires every charter modification to be accompanied by a decision
record (optionsr_logs/decisions/LOCK-023_amendment_<NNN>_<topic>.md) AND a
re-pin in optionsr_logs/decisions/lock_manifest.txt AND a version bump in
the YAML.

Add the exact string below to the commit message and retry:

    LOCK-023 charter amendment per decision record

See optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md
for the full amendment procedure.
EOF
exit 1
