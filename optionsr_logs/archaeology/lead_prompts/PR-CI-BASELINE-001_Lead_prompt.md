# PR-CI-BASELINE-001 — Lead Prompt (M0.3)

**Mission codename:** PR-CI-BASELINE-001
**Milestone:** M0.3 — Restore CI to all-green baseline before M1.x substrate work
**Operator decision reference:** Reconciliation Q4 — **ONE PR** (all three root causes in a single atomic change)
**LOCK references:** LOCK-009 (universe pin), LOCK-040 (Authority & write_scope), LOCK-041 (per-quant write-scope CI enforcement)
**Lead surface:** sakana fugu via codex CLI
**Authority class:** `lead-platform`
**Repo state at start:** `main` @ `ba6e973a12966ec8468096a8039a7f8816c0a267`

---

## §1. Objective (single sentence)

Make **all currently-failing CI workflows on `main` green** with a single PR that addresses the three independent root causes — manifest gap, universe hash drift, CLAUDE.md ↔ guild-allowlist drift — without changing repo doctrine, without touching `optionsr_logs/decisions/**`, and without modifying any LOCK file.

---

## §2. Current CI State (code-grounded as of 2026-06-26 03:09 UTC)

Re-runs against `ba6e973` show **4 red workflows** resolving to **3 distinct root causes**:

| Workflow | Status | Root cause |
|----------|--------|------------|
| `lock_integrity` | RED | RC-1: manifest gap |
| `universe_lock` | RED | RC-2: universe.yaml hash drift |
| `guild_hook` | RED | RC-3: CLAUDE.md ↔ allowlist drift |
| `pytest` | RED | RC-3 (subset; same 3 assertions in `tests/swarm/test_allowlists_match_claude_md.py`) |

Other workflows on `ba6e973` are green: `evidence_chain`, `import_linter`, `secret_scan`, `per_ticker_guard`, `registry_guard`, `generated_trial_manifest_guard`, `ship-rule`.

---

## §3. Root Cause #1 — LOCK-038 stub file not in manifest

### §3.1 Evidence

CI log (lock_integrity):
```
##[error]LOCK file present but not in manifest: LOCK-038_folded_into_LOCK-040.md
```

File listing:
```
$ ls -la optionsr_logs/decisions/LOCK-038*
-rw-r--r--@ 1 charleslyding  staff  1251 Jun 20 23:32 optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md
```

Workflow logic (from `.github/workflows/lock_integrity.yml`):
```bash
# Verify every LOCK-*.md file is covered by the manifest.
for f in LOCK-*.md; do
  [[ -f "$f" ]] || continue
  if ! grep -qE "[[:space:]]${f}\$" lock_manifest.txt; then
    echo "::error::LOCK file present but not in manifest: $f"
    FAIL=1
  fi
done
```

`LOCK-038_folded_into_LOCK-040.md` matches the `LOCK-*.md` glob (it's a redirect-stub explaining D38 was folded into LOCK-040 per the master plan delta tracking). Lock_integrity requires it to be hashed in `optionsr_logs/decisions/lock_manifest.txt`.

### §3.2 Fix

Append a single line to `optionsr_logs/decisions/lock_manifest.txt` in the strict two-space sha256sum format:

```
<sha256-of-LOCK-038_folded_into_LOCK-040.md>  LOCK-038_folded_into_LOCK-040.md
```

**Computation procedure (run in repo root):**
```bash
cd optionsr_logs/decisions
sha256sum LOCK-038_folded_into_LOCK-040.md
```

Then append the resulting `<64-hex>  LOCK-038_folded_into_LOCK-040.md` line to `lock_manifest.txt`. Preserve the file's existing order — new entries go at the end (matching the pattern visible for LOCK-020, LOCK-022, LOCK-023*).

### §3.3 Operator-write-scope caveat

⚠️ `optionsr_logs/decisions/**` is **operator-only write scope**. Lead MUST NOT directly modify `lock_manifest.txt`. Instead:

- Lead produces the **exact line to append** as PR review-comment output
- Lead generates a one-line patch file at `tmp/lock_manifest_patch.txt`
- **Operator commits the line manually** to `lock_manifest.txt` in the same PR branch before Lead's other commits land, OR Operator commits the manifest change first as a precursor commit

This is the same protocol that has been used for prior LOCK manifest additions.

---

## §4. Root Cause #2 — universe.yaml hash drift from LOCK-009

### §4.1 Evidence

CI log (universe_lock):
```
##[error]config/universe.yaml has drifted from LOCK-009.
  expected sha256: 71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1
  actual sha256:   186e57a51b4ce70b4f17cd059e5386380079658ffcc3d96d8135510eb94c8cba

If this change is intentional, update LOCK-009.md and lock_manifest.txt
in the same PR (see LOCK-009 mutation procedure).
```

Confirmed locally:
```
$ sha256sum config/universe.yaml
186e57a51b4ce70b4f17cd059e5386380079658ffcc3d96d8135510eb94c8cba  config/universe.yaml

$ grep '64-hex.*universe' optionsr_logs/decisions/LOCK-009.md
    71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1  config/universe.yaml
```

The file is 134 tickers per UNIVERSE_134 doctrine but its current bytes (`186e57…`) no longer match the LOCK-009 pin (`71b269…`).

### §4.2 Diagnostic: identify what drifted

Before deciding the fix, Lead MUST:

1. Pull the LOCK-009-pinned content of `config/universe.yaml` from git history:
   ```bash
   # Find the commit where universe.yaml last had sha 71b269…
   git log --all --oneline -- config/universe.yaml | head -20
   # For each candidate commit:
   git show <SHA>:config/universe.yaml | sha256sum
   # Confirm one matches 71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1
   ```
2. Diff that pinned version against current HEAD:
   ```bash
   git diff <PINNED-COMMIT> HEAD -- config/universe.yaml > tmp/universe_drift.diff
   ```
3. **Report the diff in the PR description.** Specifically:
   - Number of tickers added/removed/reordered
   - Any whitespace/newline differences
   - Whether the drift is **substantive** (universe changed) or **cosmetic** (formatting only)

### §4.3 Fix decision tree

**Branch A — Drift is cosmetic only (whitespace/EOL/ordering, no ticker changes):**
- Re-pin: replace current `config/universe.yaml` bytes with the LOCK-009-pinned bytes (i.e., revert the cosmetic change).
- No LOCK update needed.
- Add a sentence to PR description: "RC-2 was cosmetic drift; reverted to LOCK-009-pinned bytes."

**Branch B — Drift is substantive (tickers changed):**
- This is a **LOCK-009 mutation event**. Per master plan §14 and LOCK-009 mutation procedure, this is operator-only authority.
- Lead MUST NOT amend LOCK-009 or `lock_manifest.txt`.
- Lead halts on RC-2 and reports findings; operator decides whether to:
  - (B.1) revert `config/universe.yaml` to the LOCK-009-pinned content (preserving the lock), OR
  - (B.2) amend LOCK-009 (new SHA + new pin + updated `lock_manifest.txt`) — this would be a separate operator-committed precursor change

**Recommended starting assumption: Branch A.** UNIVERSE_134 has been doctrinally stable; drift is far more likely to be EOL/whitespace from an unintended editor save than a deliberate roster change.

### §4.4 Lead's deliverable for RC-2

- Write `tmp/universe_drift.diff` showing the byte-level delta
- Write `tmp/universe_drift_analysis.md` with the substantive-vs-cosmetic verdict + recommended branch
- If Branch A: produce a **reverted** `config/universe.yaml` ready to commit
- If Branch B: stop; produce only the diagnostic report and notify operator

---

## §5. Root Cause #3 — CLAUDE.md ↔ guild allowlist drift

### §5.1 Evidence

CI log (guild_hook + pytest, identical assertions):
```
E   AssertionError: src/optionsr/sleeves/** missing from CLAUDE.md — drift
FAILED tests/swarm/test_allowlists_match_claude_md.py::test_quants_globs_match_claude_md
FAILED tests/swarm/test_allowlists_match_claude_md.py::test_platform_infra_runtime_globs_match_claude_md
FAILED tests/swarm/test_allowlists_match_claude_md.py::test_claude_md_has_guild_section
```

### §5.2 What the tests expect

From `tests/swarm/test_allowlists_match_claude_md.py`:

```python
_QUANTS_ALLOW = [
    "src/optionsr/sleeves/**",
    "src/optionsr/signals/**",
    "src/optionsr/indicators/**",
    "feature_registry/**",
    "notebooks/research/**",
]
_QUANTS_DENY = ["src/optionsr/agents/**", "infra/**", "models/registry.yaml"]
_PLATFORM_ALLOW = ["src/optionsr/contracts.py", "src/optionsr/lib/**"]
_INFRA_ALLOW = ["infra/**", "models/registry.yaml"]
_RUNTIME_ALLOW = ["src/optionsr/agents/**"]

def _claude_has(glob: str) -> bool:
    # globs appear as `backtick`-quoted tokens in CLAUDE.md.
    return f"`{glob}`" in _CLAUDE_MD

def test_claude_md_has_guild_section() -> None:
    assert re.search(r"^##\s+Guild allow/deny", _CLAUDE_MD, re.MULTILINE)
```

**Three requirements:**
1. Every glob in the four lists above MUST appear in CLAUDE.md as exact backtick-quoted tokens (e.g., `` `src/optionsr/sleeves/**` ``)
2. CLAUDE.md MUST contain a level-2 header exactly matching `## Guild allow/deny`
3. The YAML allowlist at `.claude/guild_allowlists.yaml` MUST list the same globs under the corresponding guilds (`lead-a`, `lead-b`, `lead-c`, `lead-platform`, `lead-infra`, `lead-runtime`)

### §5.3 Current CLAUDE.md state

CLAUDE.md presently has a section titled `## Authority & write_scope` (LOCK-040 doctrine) that delegates the actual scope list to `quants/<id>/charter.yaml` and `LOCK-040 §D4`. The required `## Guild allow/deny` section + backtick-quoted globs are MISSING.

### §5.4 Fix

Add a new section to CLAUDE.md (placed AFTER `## Authority & write_scope`, BEFORE `## Carry-forward (preserved)`):

```markdown
## Guild allow/deny

The six guilds (`lead-a`, `lead-b`, `lead-c`, `lead-platform`, `lead-infra`,
`lead-runtime`) have explicit allow/deny path globs enforced by
`.github/workflows/guild_hook.yml` (A1.3 swarm firewall) and the YAML at
`.claude/guild_allowlists.yaml`. CLAUDE.md is the source of truth for the
glob lists below — any drift between this section and the YAML fails CI.

**Quant guilds (`lead-a`, `lead-b`, `lead-c`) share a single allow/deny set:**

- Allow: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`,
  `src/optionsr/indicators/**`, `feature_registry/**`,
  `notebooks/research/**`
- Deny: `src/optionsr/agents/**`, `infra/**`, `models/registry.yaml`

**Platform guild (`lead-platform`):**

- Allow: `src/optionsr/contracts.py`, `src/optionsr/lib/**`
- Carve-outs (intentional audited additions, NOT silent allows):
  `src/optionsr/agents/swarm/**`

**Infra guild (`lead-infra`):**

- Allow: `infra/**`, `models/registry.yaml`

**Runtime guild (`lead-runtime`):**

- Allow: `src/optionsr/agents/**`

The CI test `tests/swarm/test_allowlists_match_claude_md.py` enforces that
every glob above appears verbatim in this section as a backtick-quoted token
AND in the YAML guild it maps to. Any addition or removal MUST land in both
files in the same PR.
```

### §5.5 YAML allowlist verification

Before declaring RC-3 fixed, Lead MUST verify `.claude/guild_allowlists.yaml` contains all the required globs under the right guild keys. Read the YAML file:

```bash
cat .claude/guild_allowlists.yaml
```

Compare against `_QUANTS_ALLOW`/`_QUANTS_DENY`/`_PLATFORM_ALLOW`/`_INFRA_ALLOW`/`_RUNTIME_ALLOW` from the test. If any glob is missing from the YAML side, **add it** (the YAML IS in lead-platform's write scope per LOCK-040, so Lead may modify it directly).

The carve-out test:
```python
def test_swarm_carveout_is_declared_for_platform() -> None:
    al = gc.load_allowlists()
    carve = al["lead-platform"].get("carveouts", [])
    assert "src/optionsr/agents/swarm/**" in carve
    assert not _claude_has("src/optionsr/agents/swarm/**")
```
…requires `src/optionsr/agents/swarm/**` to be in `lead-platform.carveouts` (YAML) but NOT in CLAUDE.md as a backtick-quoted token. Match this exactly.

---

## §6. Acceptance Criteria (all must hold before PR is mergeable)

1. **CI green** for all of: `lock_integrity`, `universe_lock`, `guild_hook`, `pytest`, plus all previously-green workflows still green
2. **No file modified under `optionsr_logs/decisions/**`** by Lead (only operator may write there)
3. **No LOCK-N.md file modified** — including the patched `lock_manifest.txt` line (operator-handled per §3.3)
4. **CLAUDE.md** has new `## Guild allow/deny` section with all required backtick-quoted globs
5. **`.claude/guild_allowlists.yaml`** contains every CLAUDE.md glob under the correct guild AND the swarm carve-out under `lead-platform.carveouts`
6. **`config/universe.yaml`** either:
   - Restored to LOCK-009-pinned bytes (Branch A), OR
   - Diagnostic-only PR comment explaining substantive drift + halt for operator (Branch B)
7. **PR description** documents:
   - The three root causes
   - Branch A/B decision for RC-2 with diff summary
   - Exact line to append to `lock_manifest.txt` (for operator action)
   - Confirmation that no protected paths were modified by Lead

---

## §7. Branch Naming & Commit Discipline

- **Branch:** `pr-ci-baseline-001`
- **Commit hygiene:**
  - One commit per root cause (3 commits + 1 optional cleanup commit)
  - Commit messages: paraphrase the banned 8-letter word starting with "promo" → use **"advancement gate"** or **"LOCK-N gate"**
  - **No AI attribution.** No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`
- **Push to origin** but DO NOT open the PR until all 4 target workflows are green on the branch (run locally if possible; otherwise push, observe CI, iterate on the same branch)

---

## §8. Scope Boundaries (what's OUT)

- ❌ Do NOT modify any LOCK file
- ❌ Do NOT modify any file under `optionsr_logs/decisions/**`
- ❌ Do NOT modify the universe content (Branch B halts; Branch A only reverts to pinned bytes)
- ❌ Do NOT modify `.github/workflows/*.yml` (workflows are correct as-written; the issue is the data they're verifying)
- ❌ Do NOT add new tests, new locks, new doctrine
- ❌ Do NOT touch any M1.x scope (substrate, S3, ORATS ingest, Massive top-up) — that's M1.0+ work
- ❌ Do NOT update master plan sections, status logs, or delta tracking artifacts (those are operator-committed separately)

---

## §9. Reference Materials

- `OptionsRR_OD_Resolutions_2026-06-25.md` — operator decision context
- `OptionsRR_BuildCampaign_RESCOPE_v2.md` — campaign scope with M0.3 placement
- `LOCK-040` — Authority & write_scope canonical doctrine
- `LOCK-041` — per-quant write-scope CI enforcement
- `LOCK-009` — universe.yaml hash pin
- `.github/workflows/lock_integrity.yml` — LOCK file hash verification
- `.github/workflows/universe_lock.yml` — universe.yaml hash verification
- `.github/workflows/guild_hook.yml` — guild allowlist verification
- `tests/swarm/test_allowlists_match_claude_md.py` — CLAUDE.md ↔ YAML drift test

---

## §10. Time Budget

- Estimated Lead effort: **45-90 minutes**
- Operator manual steps (manifest append): **~5 minutes**
- Critical path: RC-1 (5 min) → RC-2 diagnostic (20 min) + decision → RC-3 CLAUDE.md edit + YAML verify (30 min) → CI iteration (20 min)

---

**END PR-CI-BASELINE-001 Lead prompt.**

**Operator next actions:**
1. Review this prompt for accuracy and completeness
2. Dispatch to Lead (Claude Code) when ready
3. Be available to handle the §3.3 manifest append operator-step
4. Decide §4.3 branch on Lead's RC-2 diagnostic if it lands as Branch B
