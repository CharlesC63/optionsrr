#!/usr/bin/env bash
# LOCK-041 §D6 — quant registry pre-commit hook.
#
# Fires on every commit that touches quants/_registry.yaml. Runs the
# registry linter against the staged version, comparing against the
# committed version at origin/main for immutability enforcement.
#
# Skip conditions:
#   - No staged changes to quants/_registry.yaml.
#
# Exit codes:
#   0 — clean (or no registry change)
#   1 — lint failure (commit blocked)
#   2 — script invocation error (commit blocked)

set -euo pipefail

REGISTRY_PATH="quants/_registry.yaml"

# Only fire if the registry is staged.
if ! git diff --cached --name-only | grep -qx "${REGISTRY_PATH}"; then
    exit 0
fi

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "${REPO_ROOT}"

# Capture the staged (current) version to a temp file.
CURRENT_TMP="$(mktemp)"
trap 'rm -f "${CURRENT_TMP}" "${BASE_TMP:-}"' EXIT
git show ":${REGISTRY_PATH}" > "${CURRENT_TMP}"

# Capture the base version from origin/main, if it exists.
BASE_ARGS=()
BASE_TMP=""
if git rev-parse --verify origin/main >/dev/null 2>&1; then
    if git cat-file -e "origin/main:${REGISTRY_PATH}" 2>/dev/null; then
        BASE_TMP="$(mktemp)"
        git show "origin/main:${REGISTRY_PATH}" > "${BASE_TMP}"
        BASE_ARGS=(--base "${BASE_TMP}")
    fi
fi

# Run the linter.
if ! uv run python scripts/lint_quant_registry.py \
        --registry "${CURRENT_TMP}" "${BASE_ARGS[@]}"; then
    echo "" >&2
    echo "❌ LOCK-041 quant-registry check FAILED." >&2
    echo "   Fix the registry, or revert with: git restore --staged ${REGISTRY_PATH}" >&2
    exit 1
fi

echo "✅ LOCK-041 quant-registry check passed."
exit 0
