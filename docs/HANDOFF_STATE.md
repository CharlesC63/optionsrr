# `docs/HANDOFF_STATE.md` v1 — OptionsRR

**Save as:** `/Users/charleslyding/Documents/Projects/optionsrr/docs/HANDOFF_STATE.md`
**Ratified by:** D54/D55 (Δ Patch 2026-07-03, Δ11–Δ18 applied Slots 1–6; Δ19 = this file rewrite)
**Purpose:** Living pointer — which orchestrator holds the baton for each in-flight doctrine or code item at this moment.
**Update cadence:** Update on every handoff. Cursor updates this file whenever a Δ Patch lands. Computer updates when a memo is pushed to Mac. Claude co-work Artifact revisions are logged when the artifact is exported to a repo file.
**Invariant (D55):** Cursor is the exclusive git-commit seam. Every row's "next action" that changes repo state must terminate in Cursor.

---

## Δ Patch 2026-07-03 — Slot ledger (COMPLETE for main body Δ11–Δ18; Δ19–Δ21 queued)

| Slot | Δ | Status | Commit SHA | Notes |
|---|---|---|---|---|
| 1 | Δ11 (lessons L20–L34) | ✅ DONE | `13f1c349b42236e244a03ad6fecbd700ad6b5541` | Appended to `docs/lessons.md` |
| 2 | Δ12 (drift register) | ✅ DONE | `bfec47054cd216ecf6a84d66e5c88554bf375eae` | Created `optionsr_logs/audits/drift_register_2026-06-30.md` |
| 3 | Δ13–Δ16 (governance files) | ✅ SKIP | *(no commit — verified installed at aa4a520 / a7086cb / df16539 / e856580)* | Governance already committed pre-Δ-Patch |
| 4 | Δ17 (Fable 5 reactivation) | ✅ DONE | `1ace3d08fd3ce98e2ebc340f11e7127de4acd0c6` | LOCK-040 am-002 committed |
| 5 | Δ18.1 (arch SVG regen) | ✅ DONE | `aa166699a14fe5a786a19a5af2c07079f1e086fd` | 4 SVGs staged to reflect ahead-of-diagram state |
| 6 | Δ18.2a/b/c (MASTER_PLAN §2.3 + §4.5 doctrine catch-up) | ✅ DONE | `52010a24ef7ff0f5c7c5575325450c2a844f0cbf` | Slot 6 gate-authoring defect at Gate 2.1 (count=0 vs count=4 residuals at lines 108/392/783/1286) ratified as expected; L40 banked |
| 7 | Δ19 (lessons L35–L40 + this HANDOFF_STATE v1) | ⏳ IN FLIGHT | *(to be filled by Cursor at commit time)* | This directive |
| 8 | Checkpoint | ⏸ PENDING | — | Session-close checkpoint per tech-debt #47 |

**HEAD (pre-Slot-7):** `52010a24ef7ff0f5c7c5575325450c2a844f0cbf`

---

## Current baton assignments — 2026-07-03 (late night)

| Item | Holder | Status | Next action | Ceremony |
|---|---|---|---|---|
| **Δ19 — this HANDOFF_STATE v1 + L35–L40 lessons append** | Cursor | IN FLIGHT | Apply Slot 7 directive → single atomic commit | Δ Patch Slot 7 |
| **Δ20 — D54/D55 §14.1 row inserts** (Claude co-work bootstrap catch: governance codified in charter/memos but not §14.1) | Perplexity Computer → Cursor | PENDING | Computer drafts §14.1 amendment memo → Cursor applies | Δ Patch (future slot) |
| **Δ21 — MASTER_PLAN_v2.md file-wide sweep** (a) "3-Opus Board" → "3-model Board" residuals at lines 506/662/726/825/855 + §4.5 prose softening; (b) bare-backticked `agents/research/hypothesis.py` → src-layout at lines 108/392/783/1286 | Perplexity Computer → Cursor | PENDING | Computer drafts memo → Cursor applies | Δ Patch (future slot) |
| **M1.5 real-bulk ORATS probe scan** | Operator | PENDING (unblocked after Δ Patch main body landed) | Run `~/.local/bin/uv run --no-sync python scripts/probe_orats_bulk.py --workers 4 --output-dir optionsr_logs/probes/` | Operator command |
| **LOCK-045 amendment-002** (DRF-005 — M1.5 PIVOT rationale) | Claude co-work | PENDING | Draft in Claude co-work Artifact → Cursor applies to `LOCK-045.md` | Amendment ceremony |
| **LOCK-045 §5.2 transcode contract rewrite** (DRF-007 — 37↔39 col schema reality per L27) | Claude co-work | PENDING | Draft in Claude co-work Artifact → Cursor applies | Amendment ceremony |
| **LOCK-045 §6.2 facade helpers** (8 helpers: iv30d/iv60d/iv90d/or_fcst_20d/slope/deriv/contango/iv_rank_1y + regime/expiry/strikes/underliers/fundamentals/calendar/universe/provenance) | Claude co-work → Cursor | PENDING (blocked on §5.2 rewrite) | Draft → apply | Amendment ceremony |
| **PR-ORATS-INGEST-002 Lead prompt** | Perplexity Computer | PENDING (blocked on probe scan + DRF-005 + DRF-007) | Computer drafts memo → push to Mac → Cursor stages in `optionsr_logs/prompts/` → operator dispatches to codex CLI (fugu) | PR-Lead memo pattern |
| **PR-MINI-CACHE-001** (cache substrate optimization) | Claude Code (Fable 5) | PENDING (blocked on PR-ORATS-INGEST-002 merge) | Cursor Composer or Claude Code implements → fugu audit → merge | Standard PR |
| **Wave β PR-L3-Risk-001** (approve-or-reject only per D17, parallel-eligible per LOCK-029 am-1 §A11) | Claude Code (Fable 5) | PENDING (blocked on tech-debt #45 forbidden_imports.yaml) | Creates `src/optionsr/agents/broker/risk.py` (NON-EXISTENT per Δ18.2a doctrine) | Standard PR |
| **Wave β PR-L6-Monitor-001** (HARD-tier exits only per D19, parallel with L3) | Claude Code (Fable 5) | PENDING (blocked on tech-debt #45) | Elevates existing `monitor.py` from SOFT-tier to HARD-tier per Δ18.2a/b/c doctrine | Standard PR |
| **TECH DEBT #1 — CODEOWNERS + branch protection** on `optionsr_logs/decisions/**` + `LOCK-*.md` (D40 enforcement) | Operator + Cursor | URGENT PENDING | Must land before any more LOCK-* work AND before iCloud repo move | Standard PR |
| **TECH DEBT #2 — Move repo out of `~/Documents/`** (iCloud sync root per L32/L33) | Operator | URGENT PENDING | After tech-debt #1 lands; update paths in `.cursorrules`, this file, launchd plists, Anthropic Project paths | Manual + doctrine sync |
| **TECH DEBT #3 — `forbidden_imports.yaml`** (LOCK-007 layer boundaries enforcement) | Cursor | PENDING | Must land before first Wave β PR (PR-L3-Risk-001) | Standard PR |
| **TECH DEBT #4 — PR-DOC-002 hygiene sweep** (L32 gitignore guard, 175→169 GB drift, K36/K37 disposition, LOCK-043 unpause status, m15_halt_report archival, LOCK-042 DRAFT disposition, .cursorignore.save cleanup, .cursorrules commit-syntax fix, LOCK-046 status) | Cursor | PENDING | Standard PR after tech-debt #3 | Standard PR |
| **TECH DEBT #5 — Session-close checkpoint discipline** | Cursor + Operator | STANDING | Every Cursor session MUST end with a checkpoint commit updating this file + MASTER_PLAN_v2.md §14.5 status log with slot ledger + HEAD SHA + open work | Standing rule |

---

## Rules for updating this file

1. **Every row must have a Holder** — one of: `Cursor`, `Perplexity Computer`, `Claude co-work`, `Claude Code (Fable 5)`, `codex CLI (fugu)`, `Operator`.
2. **Every row's "next action" must eventually route to Cursor** if it changes repo state (D55).
3. **When a row completes**, move it to "Recently completed" with completion date + commit SHA.
4. **When a new in-flight item emerges**, add a row immediately. Do not batch.
5. **Baton conflicts** — if two surfaces claim the same doctrine item, freeze both, escalate to operator, resolve via HANDOFF_STATE update before any commit.
6. **Slot ledger updates** — after every Δ Patch slot lands, append the SHA to the Slot ledger table.

---

## Recently completed

| Item | Holder that finished | Date | Commit SHA |
|---|---|---|---|
| **Δ22.A — PR-DELTA22A-MP-RECONCILIATION** (Master Plan v2 text truth-up; PR #193, squash merge, Fugu audit PASS — cryptographic reconstruction proof, F5=8-sites verified, archival row byte-identical) | Cursor (merge) | 2026-07-07 | `3b29a0fb488a61347fa55718166ca6fe8cde059c` |
| Governance install: `.cursorrules` + `docs/HANDOFF_STATE.md` v0 + `docs/orchestrator_charter.md` + `.cursorignore` | Cursor | 2026-07-03 | `aa4a520` / `a7086cb` / `df16539` / `e856580` |
| Fable 5 reactivation (PR #187) — first post-D55 PR-flow merge | Cursor (merge) | 2026-07-03 | `6746c76` |
| Δ Patch 2026-07-03 Slot 1 (Δ11 — lessons L20–L34 append) | Cursor | 2026-07-03 | `13f1c349b42236e244a03ad6fecbd700ad6b5541` |
| Δ Patch 2026-07-03 Slot 2 (Δ12 — drift register creation) | Cursor | 2026-07-03 | `bfec47054cd216ecf6a84d66e5c88554bf375eae` |
| Δ Patch 2026-07-03 Slot 4 (Δ17 — Fable 5 reactivation LOCK-040 am-002) | Cursor | 2026-07-03 | `1ace3d08fd3ce98e2ebc340f11e7127de4acd0c6` |
| Δ Patch 2026-07-03 Slot 5 (Δ18.1 — arch SVG regen, 4 files) | Cursor | 2026-07-03 | `aa166699a14fe5a786a19a5af2c07079f1e086fd` |
| Δ Patch 2026-07-03 Slot 6 (Δ18.2a/b/c — MASTER_PLAN §2.3 + §4.5 doctrine catch-up) | Cursor | 2026-07-03 | `52010a24ef7ff0f5c7c5575325450c2a844f0cbf` |

---

## Lessons banked this Δ Patch cycle

- **L20–L34** — appended in Slot 1 (Δ11).
- **L35 — SHA ledgers from `git show --stat`, never memo prose ordering.**
- **L36 — UserPromptSubmit hooks scan raw pasted prompt text; construct trigger phrases at runtime.**
- **L37 — Python invocations use `~/.local/bin/uv run --no-sync python`.**
- **L38 — Ship-rule hooks exit 0 on empty JSON; guard with non-empty check + canary.**
- **L39 — macOS bash 3.2 has no `declare -A`; use parallel arrays / case.**
- **L40 — Post-apply gate anchors must match pre-apply granularity.**

L35–L40 appended in Slot 7 (this Δ19).

---

## Deep-freeze (out-of-scope for this Master Plan v2 phase)

| Item | Reason | Revisit |
|---|---|---|
| Fable 5 switchover for OptionsRR agents beyond LOCK-040 am-002 | am-002 activated hypothesis/board/audit; further switchover deferred | On next Fable capability delta |
| Live-Capital LOCK | Master Plan v3 territory; tastytrade adapter hard-asserts `cert` until then | Post Phase D exit |
| Multi-strategy concurrency + portfolio-level risk rung | Master Plan v3 territory | Post Phase D exit |
| Paper → live cutover (Alpaca paper → live) | Master Plan v3 territory | Post Phase D exit |
| Unattended fund Phase B/C/D | Parallel track, does not block first complete build | After Phase C exit |
| KB4 / KalshiBot4 | Explicitly excluded ("forget kb4 for now") | Operator decision |

---

## Next-session pointer

**When Cursor next resumes:**

1. Verify HEAD matches the latest Slot ledger tip.
2. Read this file in full before touching any Δ item.
3. If Slot 8 (checkpoint) not yet applied, that is the next scheduled action.
4. Δ20 (§14.1 D54/D55 rows) and Δ21 (MASTER_PLAN sweep) are queued but awaiting Computer memo drafts.
5. Unblocked operator work: M1.5 real-bulk ORATS probe scan.

---

**END `docs/HANDOFF_STATE.md` v1**
