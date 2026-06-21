# LOCK-041 — Quant army infrastructure (git worktree per quant)

**Date:** 2026-06-21
**Lock ID:** LOCK-041
**Status:** ACTIVE (operator self-ratified per Master Plan v2 §14.3; all D7.1–D7.11 satisfied at commits `1ae83f4` / `4902c63` / `cc29fdd` / `a9f33cb`)
**Depends on:** LOCK-040 (per-quant charter rule; authority classes; write_scope contract).
**Supersedes:** none.
**Amends:** none. Additive infrastructure.
**Scope:** `quants/_template/**`, `quants/_registry.yaml`, `scripts/new_quant.sh`,
`scripts/lint_quant_registry.py`, `.claude/hooks/quant-write-scope-check.sh`,
`.github/workflows/quant_write_scope.yml`, `optionsr_logs/decisions/LOCK-041.md`.

---

## §D0 — Why this LOCK

LOCK-040 ratified the charter rule (every quant has `charter.yaml` declaring
`authority_class` and `write_scope`). LOCK-040 does **not** specify *where* a
quant's code lives, *how* their work reaches `main`, or *what* enforces
write_scope at commit time vs review time. LOCK-041 pins those three things
deterministically so the army runs without operator-by-hand triage.

Master Plan v2 §13.6 listed three isolation options:
- (a) directory only in main repo
- (b) git worktree per quant
- (c) fork per quant

Operator chose **(b)** at 2026-06-21 05:40 CEST. LOCK-041 is the formal record
of (b) and its sub-decisions.

---

## §D1 — Branch naming (DETERMINISTIC)

Quant branches follow exactly: `quant/<id>`

- `<id>` matches `^[a-z][a-z0-9_-]{1,30}$` (lowercase start, lowercase
  alphanumeric + `_` + `-`, length 2-31).
- Reserved branches:
  - `main` — operator-only. Quants MUST NOT push to `main`.
  - `quant/_template` — long-lived template branch; updated only via
    operator PR.
- `quant/_template` is **not a quant**; the leading underscore signals
  template/registry-only and is excluded from `_registry.yaml`.

**Enforcement:** GitHub branch protection on `main` (already enabled, 8
required checks). Additional rule: only operator may merge to `main`.
Quants merge target is always `main` via PR.

---

## §D2 — Worktree layout (DETERMINISTIC)

Filesystem layout on operator's machine:

```
~/Documents/Projects/
├── optionsrr/                          # main checkout (operator, branch: main)
│   ├── .git/                           # the actual git dir
│   ├── .venv/                          # operator's uv venv (3.12.12)
│   ├── .claude/                        # Claude Code config + hooks
│   └── ...                             # all repo files
└── optionsrr-quants/                   # quant worktree root
    ├── alice/                          # worktree on branch quant/alice
    ├── bob/                            # worktree on branch quant/bob
    └── _template/                      # worktree on branch quant/_template
```

Properties:
- All worktrees share the single `.git/` in `~/Documents/Projects/optionsrr/`.
- Each quant worktree has its own working tree but no separate `.git/`
  directory (just a `.git` file pointing to the main repo's
  `worktrees/<id>/` admin dir).
- `.venv/`, `.claude/hooks/`, and operator-only scripts live only in `main`
  worktree. Quants invoke hooks via the repo's installed hook chain when
  they commit — git looks up `core.hooksPath` from the shared `.git/config`,
  so hooks are uniform across worktrees.
- Each quant worktree gets its own `.venv-<id>/` if needed; LOCK-041 does
  not pin per-quant venv policy (deferred to LOCK-041.A if it becomes a
  problem).

**Quant creation command (run by operator):**
```bash
scripts/new_quant.sh <id>
```
Behavior specified in §D5.

---

## §D3 — Merge cadence + gate (DETERMINISTIC)

**Quant work reaches `main` only via PR.** No fast-forward, no direct push.

Required PR checks (all 8 must pass + new quant-specific check = 9):
1. existing 8 status checks (already in place, gated `e181fae`)
2. **NEW: `quant-write-scope`** — CI workflow that verifies every file in
   the PR diff is inside the PR author's declared `write_scope` from
   `quants/<author_id>/charter.yaml`. Specified in §D4.

PR title format (enforced by CI lint, not LOCK-blocking but expected):
- `quant(<id>): <imperative summary>`
- e.g. `quant(alice): add gamma-flip detector v0.1`

PR body MUST include:
- Link to relevant LOCK or memo
- List of files touched, grouped by path prefix
- "Within write_scope" checkbox (CI verifies independently)

Merge method: **squash and merge**, operator-only. Author cannot
self-merge (branch protection: `Restrict who can push to matching branches`
+ `Require pull request reviews before merging`, operator is sole reviewer
for now).

---

## §D4 — Write-scope enforcement (DETERMINISTIC, two enforcement points)

**Point 1 — Local pre-commit hook** (`.claude/hooks/quant-write-scope-check.sh`):
- Fires on every commit (Claude Code hook chain).
- Determines the current quant by parsing branch name `quant/<id>`.
- If branch is `main`: skip (operator authority).
- If branch is `quant/_template`: skip (template doesn't have its own
  charter).
- If branch is `quant/<id>`: read `quants/<id>/charter.yaml`, compute the
  diff (`git diff --cached --name-only`), and reject if any file is
  outside `write_scope`.
- `write_scope` semantics: glob patterns (matched with Python `fnmatch`,
  same as `lint_quant_charter.py`).
- Forbidden paths from LOCK-040 §D4 are still forbidden regardless of
  write_scope.

**Point 2 — CI workflow** (`.github/workflows/quant_write_scope.yml`):
- Triggered on `pull_request` to `main`.
- Extracts `<id>` from `head_ref` (must match `^quant/[a-z][a-z0-9_-]{1,30}$`).
- Runs `scripts/lint_quant_write_scope.py --quant-id <id> --base origin/main --head HEAD`.
- Fails the PR if any file in the diff is outside `write_scope`.
- This is the second enforcement point; the local hook is advisory but
  expected.

**Why two points:** local hook gives the quant immediate feedback;
CI is the authoritative gate.

---

## §D5 — Template + bootstrap (DETERMINISTIC)

`quants/_template/` contents (committed on `quant/_template` branch, then
propagated to new quants by `new_quant.sh`):

```
quants/_template/
├── charter.yaml.template       # placeholders <ID>, <CREATED_AT>, <LOCK_REF>
├── README.md.template          # quant onboarding (placeholder <ID>)
├── memos/.gitkeep
├── soft_signals/.gitkeep
└── strategies/.gitkeep         # if authority_class is hybrid/deterministic
```

`charter.yaml.template`:
```yaml
lock_id: LOCK-041
quant_id: "<ID>"
authority_class: llm_advisory  # llm_advisory | hybrid | deterministic
created_at: "<CREATED_AT>"
lock_ref: "<LOCK_REF>"
write_scope:
  - "quants/<ID>/**"
  - "optionsr_logs/memos/<ID>/**"
  - "optionsr_logs/soft_signals/<ID>/**"
owner: "Charles Lyding (operator)"
charter_version: "1.1"
```

`scripts/new_quant.sh <id>` behavior (atomic, idempotent):
1. Validate `<id>` matches the regex in §D1.
2. Check `<id>` is not already in `quants/_registry.yaml`.
3. From the `main` worktree:
   - `git worktree add ../optionsrr-quants/<id> -b quant/<id> origin/main`
4. Copy `quants/_template/` to `quants/<id>/` in the new worktree;
   substitute `<ID>`, `<CREATED_AT>` (UTC ISO 8601), `<LOCK_REF>` (current
   LOCK ratifying this quant).
5. Append `{ id: <id>, authority_class: llm_advisory, created_at: ...,
   lock_ref: ... }` to `quants/_registry.yaml` on **main** (NOT on
   `quant/<id>`).
6. Commit the registry append on `main` with message
   `quant(_registry): register <id> under LOCK-<NNN>`.
7. In the quant's worktree, commit the scaffolded `quants/<id>/` with
   `quant(<id>): scaffold from _template`.
8. Print next steps: PR the scaffold commit to main; CI must pass; operator
   merges.

Script must use `set -euo pipefail`; failure at any step rolls back
worktree creation if step 3 succeeded but later steps failed (`git worktree
remove --force ../optionsrr-quants/<id>` + delete branch).

---

## §D6 — Quant registry (DETERMINISTIC, append-only)

`quants/_registry.yaml` schema:
```yaml
version: 1
quants:
  - id: alice
    authority_class: llm_advisory
    created_at: "2026-06-22T14:30:00Z"
    lock_ref: LOCK-044
    status: active                  # active | retired
    retired_at: null
    retired_lock_ref: null
```

Properties:
- Append-only at the entry level. Existing entries' `id`, `authority_class`,
  `created_at`, `lock_ref` are IMMUTABLE.
- `status` may flip `active -> retired`; when it does, `retired_at` and
  `retired_lock_ref` MUST be set in the same commit.
- A retired quant's branch and worktree are NOT deleted (history preserved);
  the branch is renamed `quant/_retired_<id>` to free the namespace.
- Registry is validated by `scripts/lint_quant_registry.py`:
  - YAML well-formed
  - `version: 1`
  - all `id` values match §D1 regex
  - no duplicate `id`
  - immutable fields unchanged from previous commit (compared against
    `origin/main`)
- Hook `.claude/hooks/quant-registry-check.sh` runs the linter on any
  commit touching `quants/_registry.yaml`.

**Every new quant requires a LOCK** that references the registry append.
The LOCK is the audit trail; the registry is the runtime artifact.

---

## §D7 — Acceptance criteria

LOCK-041 ratifies (flips DRAFT → ACTIVE) only when ALL of the following are
satisfied:

- **D7.1** `scripts/new_quant.sh` exists, is executable, and passes a smoke
  test creating + removing a throwaway `quant/_smoketest` worktree (script
  itself must clean up).
- **D7.2** `quants/_template/` exists on a `quant/_template` branch with
  the files specified in §D5.
- **D7.3** `quants/_registry.yaml` exists on `main` with `version: 1` and
  empty `quants: []`.
- **D7.4** `scripts/lint_quant_registry.py` exists and passes:
  - well-formed YAML accepted
  - duplicate `id` rejected
  - bad `id` regex rejected
  - mutation of immutable field rejected (compared against `origin/main`)
  - 10+ pytest cases in `tests/quants/test_lint_quant_registry.py`, all
    green under `uv run pytest`.
- **D7.5** `scripts/lint_quant_write_scope.py` exists and passes 10+
  pytest cases in `tests/quants/test_lint_quant_write_scope.py`:
  - file inside write_scope accepted
  - file outside write_scope rejected
  - LOCK-040 §D4 forbidden path rejected even if it matches a permissive
    glob
  - missing charter rejected
  - malformed charter rejected.
- **D7.6** `.claude/hooks/quant-write-scope-check.sh` exists, executable,
  short-circuits on `main` and `quant/_template`, blocks a manufactured
  out-of-scope commit on a test `quant/<id>` branch.
- **D7.7** `.claude/hooks/quant-registry-check.sh` exists, executable,
  blocks a manufactured immutable-field mutation.
- **D7.8** `.github/workflows/quant_write_scope.yml` exists with the
  trigger and step spec in §D4 Point 2. Operator may verify by opening a
  PR-style branch and letting CI run; not required to land a real PR for
  D7.
- **D7.9** Manifest line appended in `optionsr_logs/decisions/lock_manifest.txt`
  with sha256 of this ratified file.
- **D7.10** Commit trailers clean (no `Co-Authored-By: Claude`, no
  `🤖 Generated with Claude Code`).
- **D7.11** Master Plan v2 §13.6 updated: the open question becomes
  resolved, with a one-paragraph note pointing to LOCK-041 as the
  resolution. (Single-line edit; no §-renumbering.)

---

## §D8 — Open hinges deferred to later LOCKs

- **LOCK-041.A** — Per-quant venv policy (one shared `.venv` vs
  per-worktree `.venv-<id>`). Deferred until a quant actually needs a
  different dependency set.
- **LOCK-041.B** — Cross-quant code sharing (when quant A wants to use
  quant B's helper). Default for now: copy-paste under your own
  `write_scope`; promotion to shared `src/optionsr/` requires operator
  PR + LOCK.
- **LOCK-041.C** — Quant CI minutes budget (per-quant cap on GitHub Actions
  minutes if it becomes a cost issue).

---

## §D9 — Out of scope for LOCK-041

- The first actual quant. LOCK-041 builds the infrastructure; the first
  quant onboarding is a separate LOCK (LOCK-044 candidate) that exercises
  `new_quant.sh` end-to-end with a real charter.
- LLM client config per quant (which model, which provider). Covered by
  LOCK-040 §D2 authority class + future LOCK on model registry.
- Quant-to-operator handoff protocol for soft signals reaching live trades.
  That's a routing question handled by L2/L3 in the ladder (LOCK-029).

---

## §D10 — Rollback plan

If LOCK-041 needs to be reverted post-ratification:
1. Set `quants/_registry.yaml` to retire all active quants with
   `retired_lock_ref: LOCK-041-REVERT`.
2. Rename all `quant/<id>` branches to `quant/_retired_<id>`.
3. `git worktree remove --force` on all quant worktrees.
4. Delete `quants/`, `scripts/new_quant.sh`,
   `scripts/lint_quant_registry.py`, `scripts/lint_quant_write_scope.py`,
   `.claude/hooks/quant-write-scope-check.sh`,
   `.claude/hooks/quant-registry-check.sh`,
   `.github/workflows/quant_write_scope.yml`.
5. Append rollback entry to manifest.
6. New LOCK records the revert with rationale.

The CHARTER (LOCK-040) survives the revert; it is infrastructure-agnostic.

---

## §D11 — Relationship to Master Plan v2

- §13.6 (open question): RESOLVED by this LOCK choosing option (b).
- §10 (advancement gate sequence): LOCK-041 slots immediately after
  LOCK-040 in the ratification ladder.
- §12 (phase exit): unaffected; LOCK-041 is infrastructure, not strategy.
- §14 (decisions & debt log): LOCK-041 will be appended once ratified.
