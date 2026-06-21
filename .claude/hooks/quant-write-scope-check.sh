#!/usr/bin/env bash
# LOCK-041 §D4 Point 1 — local pre-commit write_scope hook.
#
# Determines the active quant from the branch name. Skips on `main` and
# `quant/_template`. For `quant/<id>` branches, runs the write_scope
# linter against the staged diff (computed via `git diff --cached`).
#
# The linter normally consumes a base...head diff via git CLI; here we
# pre-compute the staged file list and pass it via the --staged-files
# path. Since the existing linter doesn't accept --staged-files, this
# hook instead writes the staged-name list to a temp file and uses a
# python one-liner to call check_files() directly.
#
# Exit codes:
#   0 — clean (or skip)
#   1 — lint failure (commit blocked)
#   2 — script error (commit blocked)

set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "${REPO_ROOT}"

BRANCH="$(git rev-parse --abbrev-ref HEAD)"

# Skip on main and the template branch.
case "${BRANCH}" in
    main|quant/_template)
        exit 0
        ;;
esac

# Only enforce on quant/<id> branches.
if [[ ! "${BRANCH}" =~ ^quant/[a-z][a-z0-9_-]{1,30}$ ]]; then
    # Not a quant branch — skip silently (operator may use feature branches).
    exit 0
fi

QUANT_ID="${BRANCH#quant/}"
CHARTER="quants/${QUANT_ID}/charter.yaml"

if [[ ! -f "${CHARTER}" ]]; then
    echo "❌ LOCK-041 write_scope check: charter missing at ${CHARTER}" >&2
    exit 2
fi

# Capture staged file list.
STAGED_FILES="$(git diff --cached --name-only)"
if [[ -z "${STAGED_FILES}" ]]; then
    exit 0
fi

# Run check_files() directly via python (uv-managed venv).
STAGED_LIST_TMP="$(mktemp)"
trap 'rm -f "${STAGED_LIST_TMP}"' EXIT
printf '%s\n' "${STAGED_FILES}" > "${STAGED_LIST_TMP}"

if ! uv run python -c "
import sys, yaml
from pathlib import Path
from scripts.lint_quant_write_scope import check_files, _load_charter, LintError

try:
    charter = _load_charter(Path('.'), '${QUANT_ID}')
except LintError as e:
    print(f'lint_quant_write_scope: FAIL: {e}', file=sys.stderr)
    sys.exit(1)

files = [l.strip() for l in open('${STAGED_LIST_TMP}') if l.strip()]
violations = check_files(files, charter['write_scope'], charter['authority_class'])
if violations:
    print('lint_quant_write_scope: FAIL: staged diff violates write_scope:', file=sys.stderr)
    for v in violations:
        print(f'  {v}', file=sys.stderr)
    sys.exit(1)
print(f'lint_quant_write_scope: OK (quant=${QUANT_ID}, {len(files)} files)')
"; then
    echo "" >&2
    echo "❌ LOCK-041 write_scope check FAILED for quant=${QUANT_ID}." >&2
    echo "   Either narrow the commit to your charter's write_scope, or amend" >&2
    echo "   charter.yaml under operator review (requires LOCK)." >&2
    exit 1
fi

exit 0
