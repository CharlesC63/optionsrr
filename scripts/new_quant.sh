#!/usr/bin/env bash
# LOCK-041 §D5 — atomic, idempotent quant bootstrap.
#
# Usage:
#   scripts/new_quant.sh <id> [--lock-ref LOCK-NNN] [--authority-class CLASS]
#
# Behavior:
#   1. Validate <id> against §D1 regex.
#   2. Reject if <id> already registered or branch already exists.
#   3. From main worktree, create sibling worktree at
#      ~/Documents/Projects/optionsrr-quants/<id>/ on new branch quant/<id>.
#   4. Copy quants/_template/ to quants/<id>/ in the new worktree.
#   5. Substitute <ID>, <CREATED_AT>, <LOCK_REF> placeholders.
#   6. Append entry to quants/_registry.yaml on MAIN (not on quant/<id>).
#   7. Commit registry append on main.
#   8. Commit scaffold on quant/<id>.
#   9. Print PR instructions.
#
# Rollback: on failure after worktree creation, removes the worktree and
# deletes the branch.
#
# Special: <id> = "_smoketest" runs the full path and then cleans up
# everything it created. Used by D7.1 acceptance.

set -euo pipefail

ID_REGEX='^[a-z][a-z0-9_-]{1,30}$'

# ---- parse args ----
QUANT_ID=""
LOCK_REF="LOCK-041"   # default; new quant ratification usually passes its own LOCK
AUTHORITY_CLASS="llm_advisory"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --lock-ref)
            LOCK_REF="$2"; shift 2;;
        --authority-class)
            AUTHORITY_CLASS="$2"; shift 2;;
        --help|-h)
            sed -n '2,/^$/p' "$0"; exit 0;;
        -*)
            echo "Unknown flag: $1" >&2; exit 2;;
        *)
            if [[ -n "${QUANT_ID}" ]]; then
                echo "Unexpected positional arg: $1" >&2; exit 2
            fi
            QUANT_ID="$1"; shift;;
    esac
done

if [[ -z "${QUANT_ID}" ]]; then
    echo "Usage: $0 <id> [--lock-ref LOCK-NNN] [--authority-class CLASS]" >&2
    exit 2
fi

# ---- validate ----
if [[ ! "${QUANT_ID}" =~ ${ID_REGEX} ]]; then
    echo "❌ quant id '${QUANT_ID}' fails regex ${ID_REGEX}" >&2
    exit 2
fi

VALID_CLASSES=("llm_advisory" "hybrid" "deterministic")
if ! printf '%s\n' "${VALID_CLASSES[@]}" | grep -qx "${AUTHORITY_CLASS}"; then
    echo "❌ authority_class must be one of: ${VALID_CLASSES[*]}" >&2
    exit 2
fi

# Must run from main worktree (where .git directory lives).
MAIN_REPO="$(git rev-parse --show-toplevel)"
cd "${MAIN_REPO}"

BRANCH="quant/${QUANT_ID}"
WORKTREE_ROOT="$(dirname "${MAIN_REPO}")/optionsrr-quants/${QUANT_ID}"
REGISTRY="quants/_registry.yaml"
TEMPLATE_DIR="quants/_template"

# Reject if branch exists.
if git show-ref --verify --quiet "refs/heads/${BRANCH}"; then
    echo "❌ branch ${BRANCH} already exists" >&2
    exit 2
fi

# Reject if registry already has this id.
if grep -E "^[[:space:]]+id:[[:space:]]+${QUANT_ID}\b" "${REGISTRY}" >/dev/null 2>&1; then
    echo "❌ quant id '${QUANT_ID}' already in ${REGISTRY}" >&2
    exit 2
fi

# Reject if worktree dir already exists.
if [[ -e "${WORKTREE_ROOT}" ]]; then
    echo "❌ worktree path already exists: ${WORKTREE_ROOT}" >&2
    exit 2
fi

CREATED_AT="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
SMOKETEST=0
if [[ "${QUANT_ID}" == "smoketest" ]]; then
    SMOKETEST=1
    echo "🧪 SMOKETEST mode: will clean up everything created."
fi

# ---- rollback handler ----
rollback() {
    local rc=$?
    echo "" >&2
    echo "⚠️  rollback triggered (exit ${rc}); cleaning up." >&2
    if git show-ref --verify --quiet "refs/heads/${BRANCH}"; then
        git worktree remove --force "${WORKTREE_ROOT}" 2>/dev/null || true
        git branch -D "${BRANCH}" 2>/dev/null || true
    fi
    rm -rf "${WORKTREE_ROOT}" 2>/dev/null || true
    exit "${rc}"
}

if [[ "${SMOKETEST}" -eq 0 ]]; then
    trap rollback ERR
fi

# ---- step 3: create worktree ----
echo "[1/5] Creating worktree at ${WORKTREE_ROOT} on branch ${BRANCH}..."
mkdir -p "$(dirname "${WORKTREE_ROOT}")"
# Base the new branch on the local main HEAD (origin/main may not exist
# in smoketest contexts; the user can rebase later).
git worktree add "${WORKTREE_ROOT}" -b "${BRANCH}" HEAD

# ---- step 4-5: scaffold quants/<id>/ in the new worktree ----
echo "[2/5] Scaffolding quants/${QUANT_ID}/ from template..."
NEW_QUANT_DIR="${WORKTREE_ROOT}/quants/${QUANT_ID}"
mkdir -p "${NEW_QUANT_DIR}"
cp -R "${TEMPLATE_DIR}/." "${NEW_QUANT_DIR}/"

# Render templates.
TEMPLATES=(
    "${NEW_QUANT_DIR}/charter.yaml.template:${NEW_QUANT_DIR}/charter.yaml"
    "${NEW_QUANT_DIR}/README.md.template:${NEW_QUANT_DIR}/README.md"
)
for pair in "${TEMPLATES[@]}"; do
    src="${pair%%:*}"
    dst="${pair##*:}"
    sed -e "s|<ID>|${QUANT_ID}|g" \
        -e "s|<CREATED_AT>|${CREATED_AT}|g" \
        -e "s|<LOCK_REF>|${LOCK_REF}|g" \
        "${src}" > "${dst}"
    rm "${src}"
done

# Substitute authority_class in the rendered charter (template default is
# llm_advisory; flag overrides).
if [[ "${AUTHORITY_CLASS}" != "llm_advisory" ]]; then
    sed -i.bak \
        -e "s|^authority_class: llm_advisory.*|authority_class: ${AUTHORITY_CLASS}|" \
        "${NEW_QUANT_DIR}/charter.yaml"
    rm "${NEW_QUANT_DIR}/charter.yaml.bak"
fi

# Commit scaffold on quant branch.
echo "[3/5] Committing scaffold on ${BRANCH}..."
git -C "${WORKTREE_ROOT}" add "quants/${QUANT_ID}"
git -C "${WORKTREE_ROOT}" commit -m "quant(${QUANT_ID}): scaffold from _template

Created via scripts/new_quant.sh under ${LOCK_REF}.
Authority class: ${AUTHORITY_CLASS}.
Default write_scope per charter."

# ---- step 6-7: append registry on main and commit ----
echo "[4/5] Appending registry entry on main..."

# Use Python for safe YAML append (preserves existing structure).
/usr/bin/env python3 - <<PYEOF
import sys
from pathlib import Path

registry = Path("${REGISTRY}")
text = registry.read_text(encoding="utf-8")

# If the file ends with 'quants: []' replace it with 'quants:\n  - ...'.
# Otherwise append the new entry to the existing list.
entry_block = """  - id: ${QUANT_ID}
    authority_class: ${AUTHORITY_CLASS}
    created_at: "${CREATED_AT}"
    lock_ref: ${LOCK_REF}
    status: active
    retired_at: null
    retired_lock_ref: null
"""

if "quants: []" in text:
    new_text = text.replace("quants: []", "quants:\n" + entry_block.rstrip("\n"))
    if not new_text.endswith("\n"):
        new_text += "\n"
elif text.rstrip().endswith("quants:"):
    new_text = text.rstrip() + "\n" + entry_block
else:
    # Append to existing list — assume well-formed.
    new_text = text.rstrip() + "\n" + entry_block

registry.write_text(new_text, encoding="utf-8")
print(f"registry updated: appended {entry_block.strip()[:60]}...")
PYEOF

git add "${REGISTRY}"
git commit -m "quant(_registry): register ${QUANT_ID} under ${LOCK_REF}

Authority class: ${AUTHORITY_CLASS}.
Created at: ${CREATED_AT}."

echo "[5/5] Done."
echo ""
echo "Quant ${QUANT_ID} bootstrapped:"
echo "  branch:      ${BRANCH}"
echo "  worktree:    ${WORKTREE_ROOT}"
echo "  charter:     ${NEW_QUANT_DIR}/charter.yaml"
echo "  registry:    ${REGISTRY} (committed on main)"
echo ""
echo "Next steps:"
echo "  1. Review charter.yaml — narrow write_scope if needed."
echo "  2. Push the registry commit on main:"
echo "       git push origin main"
echo "  3. Push the scaffold commit on ${BRANCH}:"
echo "       git -C ${WORKTREE_ROOT} push -u origin ${BRANCH}"
echo "  4. Open a PR to register the quant; CI runs quant-write-scope."
echo ""

# ---- smoketest cleanup ----
if [[ "${SMOKETEST}" -eq 1 ]]; then
    echo "🧪 SMOKETEST cleanup..."
    # Reset registry to its prior state (last commit on main is the
    # registry append; undo it).
    git reset --hard HEAD^
    git worktree remove --force "${WORKTREE_ROOT}"
    git branch -D "${BRANCH}"
    rm -rf "${WORKTREE_ROOT}" "$(dirname "${WORKTREE_ROOT}")" 2>/dev/null || true
    echo "🧪 SMOKETEST: cleanup complete. Repo restored to pre-smoketest state."
fi
