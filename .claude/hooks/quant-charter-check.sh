#!/usr/bin/env bash
# LOCK-040 — Per-quant charter lint hook. Runs the charter lint on every
# staged ``quants/<quant_id>/charter.yaml`` (canonical, LOCK-041 §D5 —
# the same file write_scope enforcement reads) or legacy
# ``quants/<quant_id>/charter.md`` file. Block commits whose charters
# fail validation.
#
# Install as a pre-commit hook (per-clone, opt-in until central wiring lands):
#
#     ln -s ../../.claude/hooks/quant-charter-check.sh .git/hooks/pre-commit
#
# Or invoke manually:
#
#     .claude/hooks/quant-charter-check.sh
#
# Exit codes:
#   0 — no charter files staged, or all staged charters lint clean
#   1 — at least one staged charter failed the lint (commit blocked)

set -eu

STAGED_CHARTERS="$(git diff --cached --name-only --diff-filter=AM 2>/dev/null \
    | grep -E '^quants/[a-z][a-z0-9_]*/charter\.(md|yaml)$' || true)"

if [ -z "$STAGED_CHARTERS" ]; then
    exit 0
fi

REPO_ROOT="$(git rev-parse --show-toplevel)"
LINT="$REPO_ROOT/scripts/lint_quant_charter.py"

if [ ! -f "$LINT" ]; then
    echo "ERROR: $LINT missing (LOCK-040 enforcement)" >&2
    exit 1
fi

FAILED=0
for f in $STAGED_CHARTERS; do
    if ! python3 "$LINT" "$REPO_ROOT/$f"; then
        FAILED=1
    fi
done

if [ "$FAILED" -ne 0 ]; then
    cat >&2 <<EOF
ERROR: .claude/hooks/quant-charter-check.sh — LOCK-040 charter lint failed.
See optionsr_logs/decisions/LOCK-040_per_quant_charter.md for the contract.
EOF
    exit 1
fi
exit 0
