# OptionsRR — Checkpoint 2026-07-03 — Four-Orchestrator Adoption

**Purpose:** Log where the build stands as of this checkpoint AND ratify the decision to adopt a four-surface orchestration model (Cursor / Perplexity Computer / Claude co-work / Claude Code + codex CLI).

**Author surface:** Perplexity Computer (last checkpoint before Cursor takes the build-orchestrator baton)
**Master plan HEAD ground-truth:** `186b699` on `main` · MASTER_PLAN_v2.md size 173,793 bytes · sha256 `b5644406ca5d3b0ea2ecb846344ccc51a39dc24b62f7fb2201a48af460edd061` · unchanged since 2026-06-28 02:00
**Δ Patch 2026-06-30 status:** DRAFTED, NOT YET APPLIED — will be superseded by Δ Patch 2026-07-03 which folds in D54/D55 + orchestrator charter references

---

## PART I — Where we are in the build (2026-07-03 snapshot)

### Phase position
- **Phase A** (authority foundation): ✅ DONE — LOCK-040/041/042
- **Phase B** (deterministic stack ratification): ✅ DONE — LOCK-029 + am-1 cover L1–L6
- **Phase C** (first equity trip, Wave α): 🟡 IN PROGRESS — 4-of-6 ladder rungs merged (L1/L2/L4/L5), Wave β (L3 + L6) pending
- **M-track substrate**:
  - **M0** (CI baseline): ✅ DONE (PR #172)
  - **M1.0** (ORATS bulk upload infra + operator data upload): ✅ DONE (PR #174 · 4,903 zips / 169 GiB)
  - **M1.1** (Massive equities sole-writer): ✅ DONE (PR #175 · 13,543 partitions / 1.4M rows)
  - **M1.2** (Massive indices sole-writer): ✅ DONE Path A (PR #176 · 75 partitions / 15,523 rows / 19-of-26 symbols)
  - **M1.3** (EOD Regime Feature Surface): ✅ DONE (PR #177 · LOCK-046)
  - **M1.4** (QueryLake facade v0): ✅ DONE (PR #184 · LOCK-045 §6)
  - **M1.5 (probe leg)** (ORATS discovery-first schema probe): ✅ DONE (PR #185 · HEAD `186b699`)
  - **M1.5 (ingest leg)** (INGEST-002 draft/dispatch/merge): ⛔ NOT STARTED — blocked on DRF-005 + DRF-007 + Δ Patch application
- **Wave β** (Phase C rungs 5-6): ⛔ NOT STARTED — postponed for M-track substrate
- **Phase D** (options ingest + first multi-leg strategy): ⛔ NOT STARTED

### LOCKs
- **46 total** ratified: LOCK-001 → LOCK-046 (LOCK-021, LOCK-033 reserved as sequence notes; LOCK-039 folded into LOCK-040 per D09)
- Newest active: **LOCK-045** (research lake substrate + `query_lake.py` facade) + **LOCK-046** (EOD Regime Feature Surface)
- **LOCK-043 PAUSED** indefinitely (Intrinio dropped per D39)
- **§6.1 of master plan currently lists only through LOCK-036** — 10-LOCK drift primary target of Δ Patch

### Decisions ledger (§14.1)
- **D01 → D48** ratified
- **D49–D53** staged in Δ Patch 2026-06-30 (M1.0/M1.1/M1.2 operator-data, M1.5 PIVOT, L32/L33 cures)
- **D54–D55** to be added this checkpoint (four-orchestrator adoption + Cursor-as-git-seam)

### K-debt (§14.2)
- **44 rows** (K01 → K44) actively carried
- Highlights: **K34** (Intrinio K-debt paused with LOCK-043), **K36** (`market_state_producer.py` parked), **K39** (`query_lake.py` golden-record fixture deferred to M1.5 post-lake-populate), **K42–K44** (Path A tier assignment + partition shape)

### Lessons (`docs/lessons.md`)
- **L01–L05** committed
- **L06–L19** batched for PR-DOC-002 sweep
- **L20–L34** staged in Δ Patch 2026-06-30 Δ11 (includes L32 iCloud sync, L33 UF_HIDDEN, L34 master-plan-drift discipline)

### Substrate on disk (S3 canonical per LOCK-045)
- `s3://optionsrr-research-lake/orats-strikes/raw/` — 4,903 zips / 169 GiB / 2007-01-03 → 2026-06-24
- `s3://optionsrr-research-lake/orats-strikes/by-ticker/` — **empty pending M1.5 INGEST-002**
- `s3://optionsrr-research-lake/massive-stocks/by-ticker/` — 13,543 partitions / 1.4M rows
- `s3://optionsrr-research-lake/massive-indices/by-symbol/` — 75 partitions / 15,523 rows / 19 symbols / 2023+
- `s3://optionsrr-research-lake/_manifests/` — 3 sha256 manifests
- **Legacy bucket status:** `optionsrr-orats-569016464204` DORMANT · `optionsrr-massive-bars-569016464204` ORPHANED · `optionsrr-data-569016464204/historical/massive/indices/` ORPHANED · `optionsrr-intrinio-569016464204` PAUSED

### Repo hygiene state
- **Repo still at `/Users/charleslyding/Documents/Projects/optionsrr`** — iCloud sync tech debt (L32/L33) UNRESOLVED
- Selected device: MacBook Pro (2) M3 Max — writer role
- Mac mini M4: R-only role — unattended fund track dormant

### Open pending work items (from prior todo)
1. **Δ Patch 2026-06-30** — DRAFTED, awaiting operator review + application (now to be revised into Δ Patch 2026-07-03)
2. **DRF-005** (LOCK-045 amendment-002 for M1.5 PIVOT rationale) — blocks INGEST-002 dispatch
3. **DRF-007** (LOCK-045 §5.2 transcode contract rewrite for probe-discovered 37↔39 col non-monotonic schema) — blocks INGEST-002 dispatch
4. **M1.5 real-bulk probe scan** — not yet run against merged main
5. **PR-DOC-002 hygiene sweep** — L32 gitignore guard, 175→169 GB drift, K36/K37 disposition, LOCK-043 unpause status, m15_halt_report archival, LOCK-042 DRAFT disposition
6. **Move repo out of `~/Documents/`** — URGENT per L32/L33
7. **`forbidden_imports.yaml`** — LOCK-007 layer boundaries (before M2.x)
8. **CODEOWNERS + branch protection** — D40 enforcement
9. **Fable 5 switchover** — OptionsRR agents only (KB4 explicitly excluded, previously superseded — see Part IV)

---

## PART II — Decision to ratify: Four-orchestrator model

### The problem (root cause)
Compaction-driven drift. Perplexity Computer's context window compacts every ~N turns, replacing structured working memory (exact LOCK numbers, SHAs, byte counts, prefix strings) with lossy prose summaries. For a project with 46 constitutional LOCKs, 48 decision rows, 44 K-debt rows, 34 lessons, and a 2,613-line master plan, lossy compression is corrosive. This produced the 9-day drift Δ Patch 2026-06-30 corrects (§6.1 showed 34 LOCKs when reality was 46; I stated 4,142 lines when reality was 2,613; standing "update master plan every pivot" instruction was not honored).

### The four surfaces

| Surface | Role | Non-overlap |
|---|---|---|
| **Cursor** | Build orchestrator — codebase edits, refactors, Δ Patch application to `MASTER_PLAN_v2.md`, `.cursorrules` enforcement, PR staging, git ceremony in-editor | Repo IS the context; no compaction on files |
| **Perplexity Computer (me)** | Coordination + research orchestrator — Board reviews, deep-research audits, cross-machine ops (`pc`), cron, notifications, connectors, PR-Lead memo drafts | Only surface with `pc`, `schedule_cron`, parallel subagents, and connector fan-out (GitHub `gh` CLI, Slack, Gmail, GCal, Google Drive, HuggingFace, `aws__pipedream`) |
| **Claude co-work** (Anthropic Projects + Artifacts) | Deep-think + artifact drafting — LOCK-N drafts, per-quant charter refinement, opinion-role deep synthesis, Master Plan v3 authoring (post Phase D), long-form doctrine | Larger context window + versioned artifacts + project-scoped knowledge |
| **Claude Code (Fable 5) + codex CLI (fugu)** | Execution — Claude Code = the model doing the typing in IDE/CLI (OptionsRR only); codex CLI = fugu audit dispatcher | Unchanged; keyboard-adjacent |

### The invariant that prevents drift
**Cursor is always the git seam.** Nothing originates in a Computer memo AND lands directly in the repo. Nothing originates in a Claude co-work artifact AND lands directly in the repo. Every commit passes through Cursor's per-hunk diff review. This forces coherence because a human reviews every doctrine change against the file on disk before it becomes committed truth.

### Seam rules (charter preview — full text in `docs/orchestrator_charter.md`)
1. **Doctrine files** (`docs/master_plan/MASTER_PLAN_v2.md`, `LOCK-*.md`, `docs/lessons.md`, `optionsr_logs/decisions/**`): draft anywhere, apply via **Cursor**
2. **Δ Patch discipline** (unchanged): every pivot / milestone / lesson / drift item / PR merged → Δ Patch memo → applied via Cursor
3. **PR-Lead prompts** (`optionsr_logs/prompts/`): drafted by Computer OR Claude co-work → applied via Cursor → dispatched by operator to codex CLI (fugu) or Claude Code (Fable 5)
4. **Board reviews** (multi-opinion synthesis): originated by Computer (parallel subagents) → optional deep-think refinement in Claude co-work → memo committed via Cursor
5. **Cross-machine ops** (`pc bash`, `pc push`, `pc pull`, launchd, S3 IAM, AWS): Computer only
6. **Cron / scheduled tasks**: Computer only
7. **Connectors** (GitHub, Slack, Gmail, GCal, Google Drive, HuggingFace, `aws__pipedream`): Computer only
8. **Code edits under `src/**`, `scripts/**`, `tests/**`**: Cursor Composer or Claude Code (Fable 5), never Computer or Claude co-work
9. **Handoff pointer**: `docs/HANDOFF_STATE.md` names which surface holds the baton for each in-flight item; updated on every handoff

### What must exist in the repo for this model to hold
1. **`.cursorrules`** — standing discipline in repo root (drafted in this artifact bundle)
2. **`docs/HANDOFF_STATE.md`** — baton pointer with today's assignments (drafted)
3. **`docs/orchestrator_charter.md`** — the four-surface contract, worked examples, seam rules (drafted)
4. **D54 + D55** appended to §14.1 decisions ledger (in Δ Patch 2026-07-03)
5. **§11 Operator Runbook** reference to `docs/orchestrator_charter.md` (in Δ Patch 2026-07-03)
6. **Claude co-work Project bootstrap** — mirror `MASTER_PLAN_v2.md` + all LOCK-*.md + `docs/lessons.md` + `optionsr_logs/decisions/**` into a Claude Project; refreshed after every Δ Patch application (checklist below)

---

## PART III — Draft decision rows (for §14.1)

### D54 — Adopt four-orchestrator model
**Text:** Adopt four-surface orchestration model for OptionsRR: (1) **Cursor** as build orchestrator (all repo edits, Δ Patch application, git ceremony); (2) **Perplexity Computer** as coordination + research orchestrator (Board reviews, deep-research, cross-machine ops via `pc`, cron, notifications, connectors, PR-Lead memo drafts); (3) **Claude co-work** (Anthropic Projects + Artifacts) as deep-think + doctrine drafting surface (LOCK bodies, per-quant charter refinement, opinion synthesis, future Master Plan v3); (4) **Claude Code (Fable 5) + codex CLI (fugu)** as execution surfaces (unchanged). Root cause: compaction-driven drift in Computer's chat context (§6.1 showed 34 LOCKs on 2026-06-30 while reality was 46, per Δ Patch 2026-06-30 Δ1). Rationale: Cursor's context IS the repo (no compaction); Computer's parallel subagents + connectors are irreplaceable for research; Claude co-work's Artifacts + Projects surface long-form doctrine authoring better than either. Governance surface: `docs/orchestrator_charter.md`. Ratified alongside D55.
**Anchor:** §14.1, `docs/orchestrator_charter.md`, Checkpoint 2026-07-03
**Kind:** new

### D55 — Cursor is always the git seam
**Text:** Under the four-orchestrator model (D54), **Cursor is the exclusive git-commit seam for OptionsRR.** No commit originates directly from Perplexity Computer (via `pc files edit` or `pc files write`) or from Claude co-work (via artifact copy-paste). Every doctrine change — `MASTER_PLAN_v2.md`, `LOCK-*.md`, `docs/lessons.md`, `optionsr_logs/decisions/**`, `docs/orchestrator_charter.md`, `docs/HANDOFF_STATE.md`, `.cursorrules` — passes through Cursor's per-hunk diff review before operator commit. Enforcement: `docs/HANDOFF_STATE.md` baton must show Cursor as the applier for every doctrine item in flight. Exception carve-out: Computer may push memos to `optionsr_logs/memos/` and `optionsr_logs/checkpoints/` (append-only research artifacts) but must not touch `docs/**`, `LOCK-*.md`, `optionsr_logs/decisions/**`, or `.cursorrules`. This invariant makes drift structurally impossible — a human reviews every doctrine change against the file on disk before it becomes truth.
**Anchor:** §14.1, `docs/orchestrator_charter.md` §Seam-Rules, `.cursorrules`
**Kind:** new (governance invariant)

---

## PART IV — Master plan / Δ Patch updates required

Δ Patch 2026-06-30 is not yet applied. Rather than leave it stale, **it will be revised into Δ Patch 2026-07-03** — same 12 Δ items PLUS:

- **New Δ13**: §14.1 append D54 + D55 (this checkpoint)
- **New Δ14**: §14.5 status log — append "2026-07-03 · Four-orchestrator model adopted (D54/D55) · Cursor takes build-orchestrator baton"
- **New Δ15**: §11 Operator Runbook — add subsection "§11.7 Orchestrator handoff" referencing `docs/orchestrator_charter.md` + `docs/HANDOFF_STATE.md`
- **New Δ16**: NEW files to add to repo: `.cursorrules`, `docs/HANDOFF_STATE.md`, `docs/orchestrator_charter.md`

Δ Patch 2026-07-03 will supersede Δ Patch 2026-06-30 (which will be marked SUPERSEDED at its top; kept for provenance).

Note re: earlier todo item "Fable 5 switchover (OptionsRR ONLY, KB4 stays on Opus)" — user has said "forget kb4 for now"; that switchover remains scoped to OptionsRR Claude Code sessions only and is unblocked. Not part of this decision.

---

## PART V — Updated todo list (authoritative, replaces prior 29-item list)

### GATE 0: Four-orchestrator handoff (blocks Δ Patch application)
1. [in_progress] Draft this checkpoint memo (Perplexity Computer, THIS FILE)
2. [in_progress] Draft `.cursorrules` v0
3. [in_progress] Draft `docs/HANDOFF_STATE.md` v0
4. [in_progress] Draft `docs/orchestrator_charter.md` v0
5. [pending] Draft Δ Patch 2026-07-03 (supersedes Δ Patch 2026-06-30; adds Δ13/Δ14/Δ15/Δ16 for D54/D55 + orchestrator files)
6. [pending] Share all 5 artifacts + push to Mac at `optionsr_logs/memos/` and `optionsr_logs/checkpoints/`
7. [pending] Operator reviews Δ Patch 2026-07-03 + charter + `.cursorrules` + `HANDOFF_STATE.md`
8. [pending] Operator installs Cursor on MacBook Pro M3 Max (if not already) + opens `/Users/charleslyding/Documents/Projects/optionsrr` as a Cursor workspace
9. [pending] Operator bootstraps Claude co-work Project: upload `MASTER_PLAN_v2.md` + all `LOCK-*.md` + `docs/lessons.md` + `optionsr_logs/decisions/lock_manifest.txt` as project knowledge
10. [pending] Cursor's inaugural task: apply Δ Patch 2026-07-03 (Δ1–Δ16) as a series of signed commits (`-c commit.gpgSign=false`)

### GATE 1: Post-handoff cleanup
11. [pending] Append L20–L34 to `docs/lessons.md` (via Cursor, Δ11 of Δ Patch)
12. [pending] Create `optionsr_logs/audits/drift_register_2026-06-30.md` (Δ12 companion file, via Cursor)
13. [pending] Update `docs/HANDOFF_STATE.md` after each doctrine handoff (living pointer, forever)

### GATE 2: M1.5 ORATS parquet ingest (blocks Phase D substrate)
14. [pending] M1.5 full real-bulk ORATS probe scan against merged main: `uv run --no-sync python scripts/probe_orats_bulk.py --workers 4 --output-dir optionsr_logs/probes/`
15. [pending] LOCK-045 amendment-002 draft (DRF-005 — M1.5 PIVOT rationale) — via Claude co-work Artifact or Computer memo, applied via Cursor
16. [pending] LOCK-045 §5.2 transcode contract rewrite (DRF-007 — probe-discovered 37↔39 col non-monotonic schema) — via Claude co-work Artifact, applied via Cursor
17. [pending] Draft PR-ORATS-INGEST-002 Lead prompt against probe findings (via Computer memo), applied via Cursor, dispatched by operator to codex CLI (fugu), merged
18. [pending] PR-MINI-CACHE-001 cache substrate optimization (blocked on INGEST-002 merge)
19. [pending] LOCK-045 §6.2 — derive 8 facade helpers (iv30d/iv60d/iv90d/or_fcst_20d/slope/deriv/contango/iv_rank_1y) + regime + expiry-calendar + strikes + underliers + fundamentals + calendar + universe + provenance

### GATE 3: Wave β (Phase C rungs 5-6)
20. [pending] PR-L3-Risk-001 — approve-or-reject only (D17) — parallel-eligible per LOCK-029 am-1 §A11
21. [pending] PR-L6-Monitor-001 — HARD-tier exits only (D19) — parallel-eligible with #20

### GATE 4: Phase C exit (first equity trip)
22. [pending] Charter + gate-approve one equity-only strategy (passes §5 gate: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0, ADVANCE)
23. [pending] Wire into ladder allow-list; trip end-to-end against tastytrade cert sandbox
24. [pending] Run 30 consecutive trading days · L5 reconciliation drift = 0 · L6 HARD-tier behaving per charter

### GATE 5: Phase D entry
25. [pending] Confirm ORATS strikes substrate queryable via LOCK-045 §6.2 facade
26. [pending] LOCK-043 restatement or successor LOCK decision for Phase D options substrate

### GATE 6: Phase D exit — THE FINISH LINE (Master Plan v2 EXIT)
27. [pending] Charter + gate-approve first multi-leg options strategy (passes §5 gate)
28. [pending] Trip through L1–L6 with multi-leg OrderSpec
29. [pending] 30 consecutive trading days cert-sandbox · L5 drift = 0 · END OF MASTER PLAN v2 SCOPE

### PARALLEL TRACKS (do not block first complete build)
30. [pending] Unattended fund Phase B — wire `mirror_research_artifacts.py` to schedule
31. [pending] Unattended fund Phase C — DEPLOY-MINI-033 (Mac mini bootstrap + nightly launchd + rsync)
32. [pending] Unattended fund Phase D — enable/generative flags on mini; nightly loop autonomous

### TECH DEBT (urgent per L32/L33)
33. [pending] Move repo out of `~/Documents/` (iCloud sync root)
34. [pending] `forbidden_imports.yaml` — LOCK-007 layer boundaries
35. [pending] CODEOWNERS + branch protection on `optionsr_logs/decisions/**` + `LOCK-*.md` (D40 enforcement)
36. [pending] PR-DOC-002 hygiene sweep (L32 gitignore guard, 175→169 GB drift fix, K36/K37 disposition, LOCK-043 unpause status, m15_halt_report archival, LOCK-042 DRAFT disposition)

### POST-BUILD (Master Plan v3 territory)
37. [pending] Live capital LOCK (currently unwritten; tastytrade adapter hard-asserts `cert` until then)
38. [pending] Multi-strategy concurrency + portfolio-level risk rung
39. [pending] Paper → live cutover (multi-strategy / Alpaca paper / live-conversion era)

### STANDING DISCIPLINE (forever)
40. [in_progress] After every pivot / milestone / lesson / drift item / PR merged → Δ Patch to `MASTER_PLAN_v2.md` via Cursor (D54/D55 invariant)

---

## PART VI — Claude co-work Project bootstrap checklist

For operator to execute after Cursor takes the baton:

1. Create Anthropic Claude Project named `OptionsRR` (Opus model, default)
2. Upload as project knowledge (mirror from `/Users/charleslyding/Documents/Projects/optionsrr/`):
   - `docs/master_plan/MASTER_PLAN_v2.md` (post Δ Patch 2026-07-03 application)
   - All `LOCK-*.md` files under `docs/` and any subdirs (locate with `find docs -name "LOCK-*.md"`)
   - `docs/lessons.md` (post L20–L34 append)
   - `optionsr_logs/decisions/lock_manifest.txt`
   - `docs/orchestrator_charter.md`
   - `.cursorrules`
3. Set Project system prompt (copy §Seam-Rules from `orchestrator_charter.md`)
4. Refresh cadence: **after every Δ Patch application, re-upload the changed doctrine files.** Automate via `pc` script if repetitive.
5. Naming convention for artifacts: `OptionsRR_<artifact-kind>_<YYYY-MM-DD>` — mirrors Computer memo naming

---

## PART VII — Sequencing (operator ceremony)

1. Review this checkpoint memo (THIS FILE) — verify D54/D55 language, four-surface split, and updated todo
2. Review `.cursorrules` v0
3. Review `docs/HANDOFF_STATE.md` v0
4. Review `docs/orchestrator_charter.md` v0
5. Review Δ Patch 2026-07-03 (drafted next; supersedes Δ Patch 2026-06-30)
6. On full approval → Cursor's inaugural task: apply Δ Patch 2026-07-03 (Δ1–Δ16) as separate signed commits + install the three new repo files
7. Post-application: update `docs/HANDOFF_STATE.md` to reflect Cursor holding the baton for M1.5 substrate work

---

**END CHECKPOINT 2026-07-03**
