# PR-DELTAPATCH-2026-07-03 — Cursor Lead Prompt

**Orchestrator:** Cursor (build orch + EXCLUSIVE git-commit seam per D55)
**Type:** Doctrine application — inaugural post-D55 Δ Patch
**Umbrella:** Apply Δ Patch 2026-07-03 (Δ1-Δ18) to `main`
**Repo:** `/Users/charleslyding/Documents/Projects/optionsrr` · branch `main` · HEAD `6746c76`
**Author signature policy:** NO `Co-Authored-By: Claude` · NO `🤖 Generated with Claude Code`
**GPG:** BROKEN — use `git -c commit.gpgSign=false commit -m "..."` (`-c` BEFORE subcommand)
**Ship-rule hook:** `.claude/hooks/ship-rule-check.sh` BLOCKS the 8-letter word starting with "promo" — use "advancement gate" / "LOCK-N gate" in all commit messages and diffs

---

## §1 — Source of truth

Two memos on Mac define this work:

1. `optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md` — Δ1-Δ17 umbrella
2. `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03_Delta18.md` — Δ18 addendum

**BEFORE STARTING:** splice the Δ18 addendum content into the main Δ Patch memo,
inline after Δ17, so there is a single canonical Δ Patch document. Then delete
the standalone `_Delta18.md` file (its content will live in the main memo).

---

## §2 — Commit sequence

Apply as **6 signed commits** in order. Each commit is atomic — do not squash.
All commits use the flag pattern `git -c commit.gpgSign=false commit -m "..."`.

### Commit 1 · Δ Patch memo consolidation
- Splice Δ18 content into main memo (per §1 above)
- Delete `_Delta18.md`
- `git add optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md`
- `git rm optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03_Delta18.md`
- Message: `docs(delta-patch): consolidate 2026-07-03 Δ1-Δ18 into single memo`

### Commit 2 · Δ1-Δ11 (lessons)
- Append L20-L34 to `docs/lessons.md` per Δ11 in memo
- Message: `docs(lessons): append L20-L34 covering M13-M15 + Fable 5 + arch audit`

### Commit 3 · Δ12 (drift register)
- Create `optionsr_logs/audits/drift_register_2026-06-30.md` per Δ12 in memo
- Message: `docs(drift): create drift register 2026-06-30 (Δ12 companion)`

### Commit 4 · Δ13-Δ16 (governance files already installed — VERIFY ONLY)
- Verify commits `aa4a520`, `a7086cb`, `df16539`, `e856580` exist in `git log`
- These are Δ13-Δ16 (already committed). If verification passes, skip Commit 4.
- If any missing: re-apply the missing governance file and commit.

### Commit 5 · Δ17 (Fable 5 doctrine capture)
Per Δ17 in memo — capture Fable 5 reactivation doctrine. Two options:
- **Option A:** LOCK-040 amendment-002 (append to existing LOCK-040)
- **Option B:** New LOCK-047 (standalone Fable 5 charter)

**Decision authority:** operator. Ask operator which option before writing.
Default recommendation: **Option A** (amendment-002) — Fable 5 selection is
already scoped by LOCK-040 quant charter authority, so it's an amendment
rather than a new lock. But operator decides.

- Message: `doctrine(lock-040): amendment-002 — Fable 5 as all research-role default`
  (or `doctrine(lock-047): Fable 5 charter for research-loop roles` if Option B)

### Commit 6 · Δ18.1 (arch diagram commits)
Four untracked files at `docs/architecture/`:
- `optionsrr_arch_2a_research.dot`
- `optionsrr_arch_2a_research.svg`
- `optionsrr_arch_2b_live.dot`
- `optionsrr_arch_2b_live.svg`

- `git add docs/architecture/optionsrr_arch_2{a,b}_{research,live}.{dot,svg}`
- Message: `docs(arch): v2 diagrams — src-layout paths, broker BUILT, Fable 5, LOCK-046 regime active, four-orchestrator layer`

### Commit 7 · Δ18.2 (Master Plan §S02 + §4.5 doctrine repair)

**Three edits in one commit** — use `pc files edit` OR direct file editing.
All edits target `docs/master_plan/MASTER_PLAN_v2.md`.

#### Δ18.2a — §2.3 cluster 6 broker BUILT state

**FIND (exact text at line ~286):**
```
6. **Live track** — `agents/broker/` (empty directory today). `promote.py`
   is the only entry. Runtime Orchestrator → Risk → Execution → broker
   adapters. Alpaca paper is the rehearsal venue; tastytrade cert sandbox
   is the live venue (LOCK-028 retired IB). Both broker adapters and all
   internal agents are unbuilt. See §13 for the institutional checklist
   LOCK-029 must address.
```

**REPLACE WITH:**
```
6. **Live track** — `src/optionsr/agents/broker/` (BUILT — see honest state
   below). `promote.py` (1032 lines, LOCK-036 fail-closed, X-Promoted-By
   trailer, S3-aware) is the primary entry. Runtime Orchestrator → Risk →
   Execution → broker adapters. Alpaca paper is the rehearsal venue;
   tastytrade cert sandbox is the live venue (LOCK-028 retired IB). Broker
   adapters BUILT: `alpaca_adapter.py` (24 KB), `tastytrade_adapter.py`
   (17 KB). Reconciliation BUILT: `reconciliation.py` (16 KB) +
   `reconciliation_reader` + schema + `account_state`. L1/L2 BUILT: `intent.py`,
   `sizing.py` + `sizing_rules.py`, `symbology`, `exit_queue/`. **The two
   remaining gaps: L3 `risk.py` is MISSING** (PR-L3-Risk-001 creates it,
   approve-or-reject only per D17) **and L6 `monitor.py` is SOFT-tier only**
   (188 lines; PR-L6-Monitor-001 elevates to HARD-tier per D19). See §13
   for the institutional checklist LOCK-029 must address.
```

#### Δ18.2b — §2.3 cluster 7 regime + cluster 3 path + cluster 8 charter reconciliation

**Edit 1 · Cluster 7 regime deferred → active:**

**FIND (exact text at line ~301):**
```
7. **Monitor + Regime** — `agents/monitor.py` (partial, SOFT-tier only)
   and `agents/regime.py` (research-side only). Both are hybrid in design
   per LOCK-038 D2 rows 4–5: deterministic primary, LLM advisory. The
   hybrid LLM layers are **deferred** until after `agents/broker/` exists
   and LOCK-029 is written. For now, only the deterministic primary
   paths are in scope. See §13.
```

**REPLACE WITH:**
```
7. **Monitor + Regime** — `src/optionsr/agents/monitor.py` (188 lines,
   SOFT-tier only; HARD-tier elevation via PR-L6-Monitor-001 per D19) and
   `src/optionsr/agents/regime.py` + `regime_features.py` (ACTIVE per
   LOCK-046 feature surface). Both are hybrid in design per LOCK-038 D2
   rows 4–5: deterministic primary, LLM advisory. The hybrid LLM layers
   remain **deferred** pending LOCK-029 ratification. Broker exists per
   cluster 6 above — the prior "until broker exists" predicate is satisfied.
   See §13.
```

**Edit 2 · Cluster 3 hypothesis path (line 278 — the retired-pipeline reference):**

**FIND (exact text):**
```
   The retired single-Hypothesis-Agent pipeline (`agents/research/hypothesis.py`
   + `generated_hypothesis.py` with `family_allowlist` / `_MECHANISM_MIN_CHARS`
   / `RUNNABLE INVENTORY`) is tracked for removal under LOCK-042. See §4
   and §5.
```

**REPLACE WITH:**
```
   The retired single-Hypothesis-Agent pipeline (`src/optionsr/agents/research/hypothesis.py`
   + `generated_hypothesis.py` with `family_allowlist` / `_MECHANISM_MIN_CHARS`
   / `RUNNABLE INVENTORY`) is tracked for removal under LOCK-042. H0/H1/H2/H3
   remain as `book:` field values inside `hypothesis.py`, NOT filesystem
   charters. See §4 and §5.
```

**Edit 3 · Also fix remaining `agents/research/hypothesis.py` refs at lines 108, 379, 770:**

Use `pc files edit --replace-all` on the file path fragment:
- OLD: `` `agents/research/hypothesis.py` ``
- NEW: `` `src/optionsr/agents/research/hypothesis.py` ``

**DO NOT** change the LOCK-042 table row at line 1273 (that's a historical
ledger entry — keep the old path as archival record).

Instead of `--replace-all`, apply the three edits individually with enough
context to be unique:
- Line 108: `` feed lands in `agents/research/hypothesis.py` and is processed ``
- Line 379: `` The retired single-Hypothesis-Agent path (`agents/research/hypothesis.py` + ``
- Line 770: `` constraints) land. The legacy path (`agents/research/hypothesis.py` + ``

**Edit 4 · Cluster 8 charter reconciliation (line ~309):**

**FIND (exact text):**
```
   Today only the H0 charter exists and it is 0DTE-only; H1/H2/H3 are unbuilt.
```

**REPLACE WITH:**
```
   Today only the H0 charter file exists in `docs/charters/` and it is
   0DTE-only. H1/H2/H3 are `book:` field values consumed by the memo pipeline
   in `src/optionsr/agents/research/hypothesis.py`; filesystem charter files
   for H1/H2/H3 are unbuilt.
```

#### Δ18.2c — §4.5 implementation table 3 row corrections

**FIND (exact table at lines ~866-872):**
```
| Deterministic runtime — trading stack (L1–L6, reporting, adapters) | — | — | **Entire stack** |
| Hybrid runtime | — | Monitor SOFT-tier; Regime research-side | Monitor HARD-tier; Regime runtime side; LLM advisory layers |
| LLM-advisory runtime | 3-Opus Board | — | — |
```

**REPLACE WITH:**
```
| Deterministic runtime — trading stack (L1–L6, reporting, adapters) | L1 intent + L2 sizing + L4 Alpaca + L5 reconciliation + promote.py | L6 monitor SOFT-tier | L3 risk.py MISSING; L6 HARD-tier elevation; reporting.py |
| Hybrid runtime | Regime ACTIVE per LOCK-046 feature surface | Monitor SOFT-tier | Monitor HARD-tier; LLM advisory layers |
| LLM-advisory runtime | 3-Fable-5 Board (post-PR #187 activation) | — | — |
```

**Commit 7 message:**
```
doctrine(master-plan): Δ18.2 §2.3 + §4.5 truth-up — broker BUILT except risk.py, regime ACTIVE per LOCK-046, 3-Fable-5 Board

Per audit checkpoint OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md +
doctrine-repair split OptionsRR_Checkpoint_2026-07-03_DoctrineRepair_Split.md.

§2.3 cluster 6: broker "empty" → BUILT (adapters + reconciliation + L1/L2);
gaps are L3 risk.py MISSING + L6 monitor.py SOFT-tier only.
§2.3 cluster 7: regime deferred → ACTIVE per LOCK-046; broker-exists
predicate for LLM advisory layers is satisfied (still gated on LOCK-029).
§2.3 cluster 3: agents/research/hypothesis.py → src/optionsr/agents/research/
(src-layout, 3 refs at lines 108/278/379/770; LOCK-042 archival row unchanged).
§2.3 cluster 8: H0-H3 as book: field values in hypothesis.py, not filesystem.
§4.5 table: trading stack row per-layer breakdown; 3-Opus → 3-Fable-5 Board;
regime moved from Unbuilt/Partial columns to Built column.
```

### Commit 8 · Δ18.3-Δ18.5 (per memo — provenance discipline note + LOCK cross-ref + .cursorrules v1)
Apply per the Δ18 addendum content spliced into the main memo:
- Δ18.3: Add diagram-provenance discipline note (SVG must post-date most recent
  checkpoint; else diagrams stale, checkpoint = ground truth)
- Δ18.4: LOCK cross-reference table (11 LOCKs to mention in §S02)
- Δ18.5: Add "Diagram Discipline" section to `.cursorrules` v1 with
  regenerate command
- Message: `doctrine(discipline): Δ18.3-Δ18.5 diagram provenance + LOCK cross-ref + .cursorrules v1`

---

## §3 — Post-application verification

After all 8 commits:

1. Run `git log --oneline -12` — verify all 8 commits present in order
2. Run `grep -n "3-Opus Board" docs/master_plan/MASTER_PLAN_v2.md` — must return 0 results
3. Run `grep -n "Entire stack" docs/master_plan/MASTER_PLAN_v2.md` — must return 0 results
4. Run `grep -n "empty directory today" docs/master_plan/MASTER_PLAN_v2.md` — must return 0 results
5. Run `find src -name "risk.py"` — must return zero (risk.py creation is PR-L3-Risk-001, not this PR)
6. Run `ls docs/architecture/optionsrr_arch_2*.{dot,svg}` — must list all 4 files as tracked
7. Run `.claude/hooks/ship-rule-check.sh` — must PASS (no forbidden word)

Push to `origin/main` only after all 7 checks pass.

---

## §4 — Post-PR checkpoint

After push, draft **post-application checkpoint** at
`optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_post_DeltaPatch.md`
capturing:
- 8 commit SHAs
- CI status (must be green)
- HEAD advanced from `6746c76` to new SHA
- All 7 verification checks passed
- Todo items to mark complete: 7, 14, 15, 16, 17, 19, 20, 21

Do NOT mark items complete yourself — surface to operator + Perplexity Computer
for todo list update (Computer owns the todo list per orchestrator charter).

---

## §5 — Escalation

If any step fails or ambiguity arises:
1. **STOP** — do not attempt to continue past a failure
2. Report exact failure state to operator via Cursor chat
3. Wait for operator direction before proceeding
4. Do NOT self-repair doctrine — that's a Claude co-work seam, not Cursor

Especially critical for Commit 5 (Δ17 Fable 5 doctrine): **ask operator
Option A vs Option B before writing.** Do not default without confirmation.

---

## §6 — Success criteria

**PR-DELTAPATCH-2026-07-03 succeeds when:**

- 8 signed commits on `main` (or on branch → PR → merged, per operator preference)
- All 7 verification checks pass
- CI green
- Post-application checkpoint drafted
- HEAD documented in checkpoint
- Todo items 7, 14, 15, 16, 17, 19, 20, 21 marked complete by Computer

**END OF LEAD PROMPT.**
