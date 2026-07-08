# CURSOR — STALE ARTIFACT CLEANUP BATCH PROCEED (R2.7)

**Anchor:** `main @ ec83fceff175d5b0be93c25da80b8e48eb9a31f8`. Verify with `git rev-parse HEAD` before starting. If HEAD differs, STOP and report.

**Doctrine:**
- D40: **operator-only-write on `optionsr_logs/decisions/**`** — this batch does NOT touch decisions/ except one iCloud phantom DELETE (§5.5).
- D55: Cursor is the sole commit seam.
- `git -c commit.gpgSign=false commit -m "..."` — GPG broken; `-c` BEFORE the subcommand.
- No `Co-Authored-By: Claude` and no `🤖 Generated with Claude Code`.
- S1: `grep -Hn` for positive claims; K46 four-probe (`CLAUDE.md:42`) for negative claims.

**Source of verdicts:** Fugu stale-artifact audit 2026-07-08 30m 08s runtime — `/home/user/workspace/uploaded_attachments/95763d3ad2b74e4cb7b66eb69fcacdfc/paste.txt` lines 308–1015. All 189 verdicts are evidence-anchored to MP v2, HANDOFF_STATE, lessons, or LOCK files.

**Verdicts this batch executes:** 160 ARCHIVE + 9 DELETE + 2 RATIFY. Blocks 5 KEEP, 13 UNKNOWN, and 2 ARCHIVE_AFTER_DEBT_SPLIT items until R2.4 lands D49–D53 Δ20 and R2.5 rules on UNKNOWNs.

**Scope excluded from this batch:**
- `OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md` — K46 doctrine debt now closed at HEAD `ec83fce` `CLAUDE.md:42`; this memo is safe to archive but wait for R2.7 successor batch to avoid conflating with R2.4 (D49–D53) archival
- `OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md` (ARCHIVE_AFTER_DEBT_SPLIT) — hold for R2.4 D49–D53 corrected Δ20
- `OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md` (ARCHIVE_AFTER_DEBT_SPLIT) — hold for R2.4
- `OptionsRR_ProjectLedger_2026-06-30.md` (ARCHIVE_AFTER_DEBT_SPLIT) — hold for R2.4
- 13 UNKNOWN handoff prompts — hold for R2.5 operator ruling
- 2 KEEP handoff prompts (PR-BARS-LAKE-WRITE-PERF, PR-L3-Risk-001) — stay in place
- 2 KEEP root files (CLAUDE.md, PROGRESS.md) — stay in place

---

## Step 1 — Verify anchor + create archive roots

```bash
git rev-parse HEAD
# Expected: ec83fceff175d5b0be93c25da80b8e48eb9a31f8

mkdir -p optionsr_logs/archaeology/charter_drafts
mkdir -p optionsr_logs/archaeology/strategy_005
mkdir -p optionsr_logs/archaeology/doctrine_memos
mkdir -p optionsr_logs/archaeology/checkpoints
mkdir -p optionsr_logs/archaeology/root_scratch
mkdir -p optionsr_logs/archaeology/lead_prompts
```

## Step 2 — RATIFY untracked canonical prompts (§5.1)

```bash
git add optionsr_logs/prompts/PR-DATA-SCAN-001_Lead_prompt.md
git add optionsr_logs/prompts/PR-PHASE5-BUNDLE_Lead_prompt.md
```

## Step 3 — Archive strategy archaeology (§5.2)

```bash
git -c commit.gpgSign=false mv optionsr_logs/handoffs/charter_drafts optionsr_logs/archaeology/charter_drafts/charter_drafts_2026-05-25

git -c commit.gpgSign=false mv optionsr_logs/strategy_005 optionsr_logs/archaeology/strategy_005/optionsr_logs_strategy_005
git -c commit.gpgSign=false mv tests/strategies/strategy_005 optionsr_logs/archaeology/strategy_005/tests_strategy_005
git -c commit.gpgSign=false mv scripts/strategy_005 optionsr_logs/archaeology/strategy_005/scripts_strategy_005
git -c commit.gpgSign=false mv src/optionsr/strategies/strategy_005_vrp_ic_index optionsr_logs/archaeology/strategy_005/src_strategy_005_vrp_ic_index

# Delete __pycache__ noise inside the moved trees (untracked build output only)
find optionsr_logs/archaeology/strategy_005 -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
```

## Step 4 — Archive / delete doctrine memos (§5.3, partial — see excluded scope)

```bash
git -c commit.gpgSign=false mv optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-26.md optionsr_logs/archaeology/doctrine_memos/
git -c commit.gpgSign=false rm optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03_Delta18.md

git -c commit.gpgSign=false mv optionsr_logs/memos/OptionsRR_HANDOFF_STATE_v0.md optionsr_logs/archaeology/doctrine_memos/
git -c commit.gpgSign=false mv optionsr_logs/memos/OptionsRR_cursorignore_v0.md optionsr_logs/archaeology/doctrine_memos/
git -c commit.gpgSign=false mv optionsr_logs/memos/OptionsRR_cursorrules_v0.md optionsr_logs/archaeology/doctrine_memos/
git -c commit.gpgSign=false mv optionsr_logs/memos/PR-DELTAPATCH-2026-07-03_Lead_prompt.md optionsr_logs/archaeology/doctrine_memos/
git -c commit.gpgSign=false mv optionsr_logs/memos/PR-DELTAPATCH-2026-07-03_Lead_prompt_v2_FINAL.md optionsr_logs/archaeology/doctrine_memos/
git -c commit.gpgSign=false rm optionsr_logs/memos/OptionsRR_orchestrator_charter_v0.md
```

**HOLD (do not move this batch):**
- `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md` — D49–D53 unresolved
- `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md` — D49–D53 unresolved
- `optionsr_logs/memos/OptionsRR_ProjectLedger_2026-06-30.md` — D49–D53 unresolved
- `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md` — K46 now folded; move in R2.7 successor batch

## Step 5 — Archive checkpoints (§5.4)

```bash
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-06-30_pre_M12.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-06-30_post_M12.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_M12_coverage_ratification_2026-06-30.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_DoctrineRepair_Split.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_Gate0_GovernanceInstalled.md optionsr_logs/archaeology/checkpoints/
git -c commit.gpgSign=false mv optionsr_logs/checkpoints/OptionsRR_Checkpoint_2026-07-03_Late_Night_Slot6_InFlight.md optionsr_logs/archaeology/checkpoints/
```

## Step 6 — Delete iCloud phantoms and superseded scratch (§5.5)

**Note:** the LOCK-045 phantom below is under `optionsr_logs/decisions/` — this is the ONE D40 exception. It's a byte-identical iCloud "* 2.*" duplicate, not a decision authoring operation. Verify byte-identity first:

```bash
diff -q "optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md" "optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor 2.md"
# Expected: no output (files identical). If output appears, STOP and report.

git -c commit.gpgSign=false rm "optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor 2.md"
git -c commit.gpgSign=false rm "scripts/verify_lock_manifest 2.py"
git -c commit.gpgSign=false rm "src/optionsr/lib/buckets 2.py"
git -c commit.gpgSign=false rm "tests/lib/test_buckets 2.py"

git -c commit.gpgSign=false rm .cursorignore.save
git -c commit.gpgSign=false rm CURSOR_SLOT7_PROCEED.md
git -c commit.gpgSign=false rm LOCK-042_advancement_gate_carve_out_DRAFT.md
```

## Step 7 — Archive root one-shot artifacts (§5.6)

```bash
git -c commit.gpgSign=false mv audit_s3_check.py optionsr_logs/archaeology/root_scratch/
git -c commit.gpgSign=false mv m15_halt_report.md optionsr_logs/archaeology/root_scratch/
```

## Step 8 — Archive stale lead prompts (§5.7 — COMPLETE ENUMERATION)

**82 handoff prompts to archive.** All are ARCHIVE per Fugu verdicts (GH merged/closed, Strategy-005 archaeology, or explicit supersession). Excluded: 2 KEEP (PR-BARS-LAKE-WRITE-PERF, PR-L3-Risk-001) + 13 UNKNOWN awaiting R2.5 operator ruling + 1 special-case (PR-Strategy-005-unhold is class-1 strategy archaeology, archived alongside strategy_005 tree in §5.2 — but its Lead prompt file lives here, so archive with the other lead prompts).

```bash
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-005-build-1_Lead_prompt.md                              optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-0DTE-Confluence-Study_Lead_prompt.md                   optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-0DTE-Data-Expansion_Lead_prompt.md                     optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-0DTE-Data-Foundation_Lead_prompt.md                    optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-0DTE-Discretionary-Package_Lead_prompt.md              optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-0DTE-Signal-Study_Lead_prompt.md                       optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-0DTE-Visual-Trading-Package_Lead_prompt.md             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-118-XOP-and-Convention-Correction_Lead_prompt.md       optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-130_attribution_fix_Lead_prompt.md                     optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-AUDIT-DURABILITY_Lead_prompt.md                        optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-AUTOROUTE-032_Lead_prompt.md                           optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Autonomous-Research-Loop_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Autonomous-Team-Wiring_Lead_prompt.md                  optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-CI-BASELINE-001_Lead_prompt.md                         optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-CLAUDE-MODELS-OPUS-REPOINT_Lead_prompt.md              optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-CLEAN-002_Lead_prompt.md                               optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-DASH-01_Lead_prompt.md                                 optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-DATA-TRUST-048_Lead_prompt.md                          optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Data-Split-Adjustment_Lead_prompt.md                   optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Delta1-MomCont-OOS-Trial_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-EDGE-01-derived-columns_Lead_prompt.md                 optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Edge-Readiness-Audit_Lead_prompt.md                    optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md                    optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-GATE-FIX-031_Lead_prompt.md                            optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-GATE-GLOBAL-MULTIPLICITY_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-GATE-GRID-045_Lead_prompt.md                           optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-GEN-MANIFEST-DURABILITY_Lead_prompt.md                 optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Gate-DSR-zero-stdev-guard_Lead_prompt.md               optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-HYGIENE-001_Lead_prompt.md                             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-HYP-GEN-049_Lead_prompt.md                             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-IND-GAPS-040_Lead_prompt.md                            optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Indicator-Fresh-Rebuild_Lead_prompt.md                 optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Indicator-Verification_Lead_prompt.md                  optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-L1-Intent-001_Lead_prompt.md                           optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-L2-Sizing-001_Lead_prompt.md                           optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-L4-AlpacaPaper-001_Lead_prompt.md                      optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-L5-Schema-001_Lead_prompt.md                           optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-012_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-014_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-016_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-017_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-018_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-019_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-020_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-021_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-022_Lead_prompt.md                                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOCK-ORATS-AUDIT_Lead_prompt.md                        optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-LOOP-HARDEN-039_Lead_prompt.md                         optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-MASSIVE-BARS-LAKE_Lead_prompt.md                       optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-MASSIVE-INDICES-001_Lead_prompt.md                     optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-MASSIVE-TOPUP-001_Lead_prompt.md                       optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-NearMiss-OOS-Readjudication_Lead_prompt.md             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-ORATS-INGEST-001_Lead_prompt.md                        optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-ORATS-PROBE-001_Lead_prompt.md                         optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-ORATS-UPLOAD-001_Lead_prompt.md                        optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-PERSIST-034_Lead_prompt.md                             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Phase-A1-swarm-bootstrap_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Phase0-Gate-Hardening_Lead_prompt.md                   optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-REGIME-001_Lead_prompt.md                              optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-REPORT-UPGRADE-036_Lead_prompt.md                      optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Regime-Serve-Decoder-Fix_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Regime-Validation-Audit_Lead_prompt.md                 optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-SIM-01_Lead_prompt.md                                  optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-SIM-DV-FIX_Lead_prompt.md                              optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-SYS-CORE-042_Lead_prompt.md                            optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-SYS-RAF-047_Lead_prompt.md                             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-SYS-SQUEEZE-043_Lead_prompt.md                         optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-SYS-WIRES-046_Lead_prompt.md                           optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Sleeve-A-Beta-Alpha-Disambiguation_Lead_prompt.md      optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Sleeve-A-Trend-MetaLabel_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Sleeve-A-Underlying-Diagnostic_Lead_prompt.md          optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Strategy-005-unhold_Lead_prompt.md                     optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Tastytrade-Broker-Foundation_Lead_prompt.md            optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-TrendSpider-Indicators_Lead_prompt.md                  optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Validation-Recalibration_Lead_prompt.md                optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-Base-Strategy-Edge-Audit_Lead_prompt.md        optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-Feature-Lag-Audit_Lead_prompt.md               optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-IronCondor-Sim_Lead_prompt.md                  optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-LOCK-018-Gate-Rerun_Lead_prompt.md             optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-LOCK-024-Amendment-3ETF_Lead_prompt.md         optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-Management-Knob-Fine-Sweep_Lead_prompt.md      optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-Primary-Rule-Subset-Audit_Lead_prompt.md       optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-Walk-Forward-Expanded-Universe_Lead_prompt.md  optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-VolSell-Walk-Forward-Validation_Lead_prompt.md         optionsr_logs/archaeology/lead_prompts/
git -c commit.gpgSign=false mv optionsr_logs/handoffs/PR-Worktree-Cleanup_Lead_prompt.md                        optionsr_logs/archaeology/lead_prompts/
```

**Stays in `optionsr_logs/handoffs/`:**
- `PR-BARS-LAKE-WRITE-PERF_Lead_prompt.md` (KEEP — GH PR #166 OPEN)
- `PR-L3-Risk-001_Lead_prompt.md` (KEEP — active Wave β prompt, HANDOFF_STATE.md:41)
- 13 UNKNOWN prompts (hold for R2.5 operator ruling): `PR-BARS-DIRECTIONAL-STRUCTURE`, `PR-BARS-FEATURE-LIBRARY`, `PR-BARS-UNIVERSE`, `PR-DEPLOY-MINI-033`, `PR-EDGE-01-threshold-tune`, `PR-GEN-LOOP-SYMMETRY`, `PR-HYP-GEN-049-HARDENED`, `PR-MINE-01`, `PR-Rotation-Instruments`, `PR-StructuralLevels-Study`, `PR-Swarm-Smoke-1`, `PR-Swing-Levels-Generator`, `PR-UNIVERSE-EXPAND-038`

## Step 9 — Verify inventory before commit

```bash
# Handoffs should have exactly 15 remaining prompts (2 KEEP + 13 UNKNOWN)
ls optionsr_logs/handoffs/PR-*_Lead_prompt.md 2>/dev/null | wc -l
# Expected: 15

# Lead prompts archive should have 82
ls optionsr_logs/archaeology/lead_prompts/PR-*_Lead_prompt.md 2>/dev/null | wc -l
# Expected: 82

# Memos should have 4 remaining (3 ARCHIVE_AFTER_DEBT_SPLIT + 1 M13 R2 which is deferred to R2.7-successor)
ls optionsr_logs/memos/*.md 2>/dev/null | wc -l
# Expected: 4

# Checkpoints should have 0 untracked left, all archived
ls optionsr_logs/checkpoints/*.md 2>/dev/null | wc -l
# (any tracked baseline should still be present; verify against git status --short before commit)

# git status --short should show all mv/rm operations staged
git status --short | wc -l
```

## Step 10 — Commit

```bash
git add -A
git -c commit.gpgSign=false commit -m "chore(hygiene): stale-artifact cleanup batch (R2.7) — 160 ARCHIVE + 9 DELETE + 2 RATIFY

Executes the 2026-07-08 Fugu stale-artifact audit verdicts against MP v2
doctrine. Reduces 189-artifact review scope to ratified/archived state.

Class breakdown:
- Class 1 archaeology: charter_drafts/ (34 files, LOCK-034 supersession)
  + strategy_005 tree (4 dirs, LOCK-026 archaeology per MP v2 line 1940)
- Class 2 doctrine memos: DeltaPatch 2026-06-26 archived; Delta18/
  orchestrator_charter_v0 deleted (identical siblings); HANDOFF_STATE_v0/
  cursorignore_v0/cursorrules_v0/DELTAPATCH-2026-07-03 prompts archived
- Class 4 iCloud phantoms: 4 files deleted (byte-identical to siblings
  per docs/lessons.md:75)
- Class 5 checkpoints: 8 archived per docs/orchestrator_charter.md:53
- Class 6 root scratch: 3 deleted (.cursorignore.save committed to
  .cursorignore; CURSOR_SLOT7 executed; LOCK-042 DRAFT not inscribed);
  2 archived (audit_s3_check.py + m15_halt_report.md)
- Class 7 lead prompts: 82 archived per GH merged/closed status or
  Strategy-005 archaeology
- Ratified: PR-DATA-SCAN-001 + PR-PHASE5-BUNDLE canonical prompts

HOLD for R2.4 D49-D53 corrected Δ20:
- OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md
- OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md
- OptionsRR_ProjectLedger_2026-06-30.md

HOLD for R2.7 successor (K46 now folded at CLAUDE.md:42):
- OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md

HOLD for R2.5 operator ruling: 13 UNKNOWN handoff prompts.

KEEP in optionsr_logs/handoffs/:
- PR-BARS-LAKE-WRITE-PERF (GH PR #166 OPEN)
- PR-L3-Risk-001 (active Wave β prompt, HANDOFF_STATE.md:41)

Source: 2026-07-08 Fugu stale-artifact audit, 30m 08s runtime, 189
verdicts, all evidence-anchored to path:line via grep -Hn.
Anchor: ec83fceff175d5b0be93c25da80b8e48eb9a31f8
Successor to K46 fold (CLAUDE.md:42)"
```

## Step 11 — Push and report

```bash
git push origin main
git rev-parse HEAD
```

Report back to Computer:
1. New HEAD sha
2. Output of `ls optionsr_logs/handoffs/PR-*_Lead_prompt.md | wc -l` (expected: 15)
3. Output of `ls optionsr_logs/archaeology/lead_prompts/ | wc -l` (expected: 82)
4. Output of `git status --short` (expected: empty or only build noise)
5. Any warnings/errors during `git mv` (missing paths, permission issues)

## Success criteria

- HEAD advanced from `ec83fce` to a new sha, pushed to `origin/main`
- 15 handoff prompts remain in `optionsr_logs/handoffs/` (2 KEEP + 13 UNKNOWN)
- 82 lead prompts archived in `optionsr_logs/archaeology/lead_prompts/`
- 34 charter drafts archived in `optionsr_logs/archaeology/charter_drafts/charter_drafts_2026-05-25/`
- 4 strategy_005 trees archived under `optionsr_logs/archaeology/strategy_005/`
- 8 checkpoints archived
- 9 files DELETED (4 iCloud phantoms + 3 root scratch + 2 memo duplicates)
- 2 prompts RATIFIED under `optionsr_logs/prompts/`
- Commit body contains no `Co-Authored-By` or `🤖` lines
- 3 ARCHIVE_AFTER_DEBT_SPLIT memos + M13 R2 memo remain in `optionsr_logs/memos/`
- 13 UNKNOWN handoffs remain in `optionsr_logs/handoffs/`

## After completion

Computer proceeds to R2.3 (D49–D53 corrected Δ20 forensic prompt for Fugu).

END OF PROCEED — ACK with `proceed`
