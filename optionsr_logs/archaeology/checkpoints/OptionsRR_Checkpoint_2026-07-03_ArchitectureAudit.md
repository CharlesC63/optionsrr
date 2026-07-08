# OptionsRR — Checkpoint 2026-07-03 — Architecture Audit vs Diagrams 2a/2b

**Date**: 2026-07-03 (post-Gate-0 governance install, post-Fable-5 reactivation)
**Repo HEAD**: `6746c76` (config: activate Fable 5 defaults for all research-loop roles — PR #187)
**Auditor**: Perplexity Computer (coordination surface, D54/D55 four-orchestrator model)
**Scope**: Verify current repo state against the aspirational architecture in `optionsrr_arch_2a_research.svg` (525 lines, 37,322 B) and `optionsrr_arch_2b_live-2.svg` (352 lines, 25,328 B)
**Verdict**: **Diagrams are MOSTLY ACCURATE for the research side, PARTIALLY STALE for the live/broker side, and CONTAIN 3 PATH/NAMING DRIFTS that the diagrams should be updated to reflect (not the repo).**

---

## 1. Executive Summary

| Surface (diagram section) | Repo Reality | Verdict |
|---|---|---|
| ① DATA SUBSTRATE — Massive bars built · options/indices planned · ORATS optional | `src/optionsr/ingest/{massive_bars, massive, massive_indices, orats}/` all present; LOCK-045 substrate + facade doctrine | **ALIGNED** (ORATS is not "optional" — it's M1.5 primary per LOCK-045; diagram understates) |
| ② ALPHA-MINING (M4 · unbuilt) | No `mining/` module; M4 is future work | **ALIGNED** |
| ③ QUANT ARMY — Runner · N quants · memos · Campaign Runner · Gate · Board · A1 | `src/optionsr/agents/research/{loop, board, campaign_runner, gate, hypothesis, memo/, cemetery, retest_queue, edge_backlog, reports}.py` all present | **ALIGNED** (research substrate is BUILT, not aspirational) |
| ④ REPORTS — A2 pre-live · B1 daily · B2 weekly | `optionsr_logs/reports/` has 2 files (`EDGE-01-ivfcst-revert-short_2026-06-08.md`, `_2026-06-09.md`); no A2/B1/B2 templates yet | **PARTIALLY BUILT** (reports substrate exists; A2/B1/B2 machinery unbuilt per LOCK-029 blocking) |
| ⑤ OPERATOR — squash-merge → paper/live auth | D54/D55 four-orchestrator + Cursor-only commit seam installed (`docs/orchestrator_charter.md`, `.cursorrules`, `docs/HANDOFF_STATE.md`) | **ALIGNED + STRONGER** than diagram (four-orchestrator adds detail) |
| ⑥ LIVE TRACK — L1..L6 institutional stack | `src/optionsr/agents/broker/` has adapters + reconciliation + sizing; no `risk.py`; no explicit L1/L2/L4 modules | **PARTIALLY BUILT** — diagram overstates "ALL UNBUILT" |
| ⑦ REGIME — hybrid advisory, deferred | `src/optionsr/agents/regime.py` + `regime_features.py` + LOCK-046 `regime_feature_surface` | **AHEAD OF DIAGRAM** (LOCK-046 exists; diagram calls it "deferred") |
| ⑧ PRIOR-ART STATE — cemetery · retest_queue · edge_backlog · M4 seeds | `cemetery.py`, `retest_queue.py`, `edge_backlog.py` all present in `research/` | **ALIGNED** |
| ⑦ CHARTER SYSTEM (2a) — `EDGE_CHARTER_SHARED.md` + H0/H1/H2/H3 | **File `EDGE_CHARTER_SHARED.md` does NOT exist anywhere in repo.** Charter authority lives in `LOCK-040_per_quant_charter.md` + `LOCK-034_charter_v2.md` + `LOCK-023_strategy_charter_immutability.md` | **DRIFT** — diagram references filename that never landed; doctrine migrated to LOCK-tier |

---

## 2. Detailed Findings

### 2.1 Research side (Diagram 2a) — BUILT

Every named component in Diagram 2a maps to a real file under `src/optionsr/agents/research/`:

| Diagram node | Repo file | Evidence |
|---|---|---|
| Quant Runner (det, spawns N quants) | `src/optionsr/agents/research/loop.py` | Header: "The autonomous research-loop orchestrator (LOCK-030 Tasks 1-3)"; enforces det gate binding + Board veto-only + kill-file check |
| Quant #1..#N (LLM) | `src/optionsr/agents/swarm/{dispatch, launcher, queue, spawn, work_order}.py` | Swarm launcher spawns N quants per LOCK-041 quant_worktree_infra |
| `memo.submit()` (tool surface) | `src/optionsr/agents/research/memo/{composer, empirics, literature, critique, charts}.py` | Full memo composition pipeline |
| Campaign Runner (det) | `src/optionsr/agents/research/campaign_runner.py` | Per-memo pre-registered plan execution |
| GATE (4-metric + Wilson + Disjoint-OOS Council) | `src/optionsr/agents/research/gate.py` | Header: "Deterministic advancement-gate routing... BINDING pass/fail. It routes... into optionsr.lib.afml.gates and NOTHING ELSE" — LOCK-030 D3 |
| 3-Opus Board (Quant · Risk · Skeptic) | `src/optionsr/agents/research/board.py` | Header: "Unanimous three-Opus Board sign-off... veto-only... BLOCK but never turn a deterministic gate FAIL into a pass" — LOCK-030 D2/D3 |
| A1 pre-paper report | `src/optionsr/agents/research/reports.py` (module exists; A1 template TBD) | Module present; per-strategy A1 not yet templated |
| cemetery.py + `cemetery.search()` | `src/optionsr/agents/research/cemetery.py` | Full |
| retest_queue | `src/optionsr/agents/research/retest_queue.py` | Full |
| edge_backlog | `src/optionsr/agents/research/edge_backlog.py` | Full |
| H0/H1/H2/H3 charters | Absent as separate files — collapsed into `LOCK-040_per_quant_charter.md` + amendment 001 + `LOCK-034_charter_v2.md` | **See §2.3 drift** |

**Research verdict**: Diagram 2a labels much of this as "(det forever)" or names it as a target — but virtually all of it exists on disk. **Diagram 2a undersells the built state.**

### 2.2 Live/Broker side (Diagram 2b) — MIXED

Diagram 2b claims **"ALL UNBUILT — LOCK-029 scope"** and specifically calls out **"agents/broker/risk.py EMPTY"**. Repo reality:

| Diagram claim | Repo file | Verdict |
|---|---|---|
| L1 Signal generation — UNBUILT | No `L1` or `signal_generation.py` module named | **ALIGNED** (signals exist as `src/optionsr/signals/{S_DP, S_IV, S_FLOW, S_NETP, S_GEX, S_SM}/` but not wired into an "L1" orchestrator) |
| L2 Portfolio construction — UNBUILT | `src/optionsr/agents/broker/sizing.py` + `sizing_rules.py` present | **PARTIAL** — sizing exists; sleeve caps + vol-target orchestrator unbuilt |
| L3 Pre-trade risk — `agents/broker/risk.py EMPTY` | **NO `risk.py` FILE EXISTS in `src/optionsr/agents/broker/`** (I searched: `find src -name "risk*.py"` returned zero) | **PARTIAL** — file doesn't exist at all, not "empty". Diagram implies it exists as an empty stub; it doesn't exist |
| L4 Execution — UNBUILT | `alpaca_adapter.py` (24 KB), `tastytrade_adapter.py` (17 KB), `intent.py`, `intent_strategy_loader.py`, `symbology.py`, `exit_queue/` | **BUILT** — L4 execution surface is substantial. Diagram overstates "UNBUILT" |
| L5 Position-keeping + reconciliation — UNBUILT | `reconciliation.py` (16 KB), `reconciliation_reader.py`, `reconciliation_schema.py`, `account_state.py` | **BUILT** — reconciliation is a mature module |
| L6 HARD-tier Monitor — SOFT-tier partial only | `src/optionsr/agents/monitor.py` (188 lines) | **PARTIAL** — monitor exists; HARD-tier vs SOFT-tier tiering not yet enforced per D19 |
| Brokers: Alpaca paper + tastytrade cert (post-A2) | Both adapters present; tastytrade hard-asserts cert per LOCK-028 IB retirement | **ALIGNED** |
| Regime Agent (advisory, deferred) | `regime.py`, `regime_features.py`, `LOCK-046_regime_feature_surface.md`, `LOCK-043_intrinio_substrate_and_regime_service.md` | **AHEAD** — regime work is active, not "deferred" |
| `promote.py` (LOCK-036 fail-closed counter) | `scripts/promote.py` (1032 lines, 39,474 B) | **BUILT** — full doctrine header, S3-aware, amend mode, X-Promoted-By trailer |

**Live verdict**: Diagram 2b is **too pessimistic** on adapters/reconciliation (both BUILT) and **inconsistent** on `risk.py` (says "EMPTY", reality is "does not exist"). The core L3/L6 gap is real (D17 approve-or-reject risk + D19 HARD-tier exits) and correctly represents the Wave β blocker.

### 2.3 Structural / Naming Drifts (diagram is stale, not the repo)

Three drifts where **the repo is right and the diagram should be updated** (this is important — Δ Patch 2026-07-03 will queue a diagram refresh):

**Drift 1: `agents/` path**
- Diagram: `agents/broker/risk.py`
- Repo: `src/optionsr/agents/broker/`
- Fix: Diagram should say `src/optionsr/agents/broker/` (the `src/optionsr/` prefix was introduced with the src-layout adoption; not reflected in the SVG)

**Drift 2: `EDGE_CHARTER_SHARED.md`**
- Diagram: `⑦ CHARTER SYSTEM → EDGE_CHARTER_SHARED.md (constitutional rules)`
- Repo: No such file. Constitutional rules live in `LOCK-040_per_quant_charter.md` + `LOCK-040_amendment_001_research_governance.md` + `LOCK-034_charter_v2.md` + `LOCK-023_strategy_charter_immutability.md`
- Fix: Diagram node should read `LOCK-040 (per-quant charter) + LOCK-034 (charter v2)`

**Drift 3: H0/H1/H2/H3 charter files**
- Diagram: Four separate charter files `H0 — 0DTE (data-blocked)`, `H1 — 2-4 day (unbuilt)`, `H2 — weekly (unbuilt)`, `H3 — position (unbuilt)`
- Repo: These do not exist as individual files. They are conceptual holding-period buckets referenced in LOCK-040 charter and the `hypothesis.py` `book:` field (`book: H1/H2/H3` on Quant #1 in the diagram itself matches the runtime concept, but no filesystem entities correspond)
- Fix: Diagram should either remove the H0-H3 filesystem representation OR clarify these are `book:` field values, not files

### 2.4 Ahead-of-Diagram findings (repo is further along than SVG)

**Ahead 1: Four-orchestrator model (D54/D55) — not in diagram at all**
- Repo has: `docs/orchestrator_charter.md` (179 lines), `.cursorrules` (88 lines), `docs/HANDOFF_STATE.md` (66 lines), `.cursorignore` (91 lines) — installed as commits `aa4a520/a7086cb/df16539/e856580` on 2026-07-03
- Diagram: Shows operator as single ⑤ node; four-surface model (Cursor · Computer · Claude co-work · Claude Code + fugu) not represented
- Recommendation: Next diagram revision should add a "governance layer" cluster showing the four surfaces + Cursor-only commit seam

**Ahead 2: Fable 5 reactivation — not in diagram**
- Repo: All three research-loop roles (`hypothesis_agent`, `board_reviewer`, `audit_agent`) default to `claude-fable-5` after PR #187 merge (`6746c76`)
- Diagram: Nodes labeled "3-Opus Board", "Quant #1..#N (LLM)" — model-agnostic in language, but "3-Opus" phrasing is stale
- Recommendation: Update diagram to "3-Fable-5 Board" or model-agnostic "3-model Board" phrasing

**Ahead 3: LOCK-046 regime feature surface — new since diagram**
- Repo: `LOCK-046_regime_feature_surface.md` present + `agents/regime_features.py`
- Diagram: Regime described as "deferred until after L1..L6 + LOCK-029"
- Recommendation: Diagram update should show regime feature surface as active in-flight per LOCK-046

---

## 3. LOCK Inventory Cross-Check

Repo has **46 LOCK files** under `optionsr_logs/decisions/` (+1 handoff draft `LOCK-BARS-ONLY_DRAFT.md`, +1 untracked `LOCK-042_advancement_gate_carve_out_DRAFT.md` at repo root).

Key LOCKs referenced in diagrams:
- ✅ **LOCK-029** (broker_stack_closure) + amendment 001 (runtime_stack_umbrella) — L1..L6 scope
- ✅ **LOCK-030** — research loop D2/D3 (board/gate/loop)
- ✅ **LOCK-036** (generated_manifest_durability) — promote.py fail-closed counter
- ✅ **LOCK-040** (per_quant_charter) + amendment 001 (research_governance) — charter system
- ✅ **LOCK-041** (quant_worktree_infra) — Quant Army
- ✅ **LOCK-045** (research_lake_substrate_and_facade) — data substrate + facade helpers
- ✅ **LOCK-046** (regime_feature_surface) — regime advisory

LOCKs the diagram implicitly needs but does not reference by number:
- **LOCK-034** (charter_v2) — should be shown in ⑦ CHARTER SYSTEM
- **LOCK-023** (strategy_charter_immutability) + 4 amendments — charter immutability
- **LOCK-027** (validation_recalibration) — gate literals policy (SHIP_AUC_MIN etc.)
- **LOCK-028** — IB retirement (why tastytrade cert is the live broker)

---

## 4. Remediation Plan (queued for Cursor)

The audit surfaces material that belongs in the Δ Patch 2026-07-03 that Cursor applies as its inaugural task. Recommend adding **Δ18** to the patch queue:

**Δ18 — Architecture diagram refresh + doctrine truth-up**
- Update SVG generator to reflect: `src/optionsr/` src-layout, LOCK-040 instead of EDGE_CHARTER_SHARED, four-orchestrator governance layer, Fable 5 model naming, LOCK-046 regime feature surface active-not-deferred, broker/ adapters + reconciliation are BUILT
- Regenerate both `optionsrr_arch_2a_research.svg` and `optionsrr_arch_2b_live.svg` under `docs/architecture/`
- Add note to master plan §S02 Architecture: "diagrams reflect state as of <date>; source-of-truth for build status is this checkpoint + docs/HANDOFF_STATE.md"

Nothing above requires code changes to the underlying system — only doctrine/diagram truth-up.

---

## 5. What This Audit Does NOT Do

- Does not re-open the L1/L2/L4/L5 build sequence — those remain per LOCK-029 amendment 001 ladder discipline
- Does not modify LOCK-040 charter authority — H0-H3 as `book:` field values is correct and doctrine-compliant
- Does not touch `optionsr_logs/decisions/` (D40 operator-only-write)
- Does not commit anything — this checkpoint is a Computer-surface memo, per D55 Cursor is the sole commit seam

---

## 6. Files Changed / Untouched This Audit

**Files read** (repo state as of `6746c76`):
- `optionsrr_arch_2a_research.svg` (525 lines)
- `optionsrr_arch_2b_live-2.svg` (352 lines)
- `src/optionsr/agents/{research/*, swarm/*, broker/*, monitor.py, regime*.py}`
- `scripts/promote.py` (head + doctrine block)
- `optionsr_logs/decisions/LOCK-*.md` (46 files, inventory only)
- `docs/master_plan/MASTER_PLAN_v2.md` (path confirmed)
- `docs/architecture/*` (directory inventory)

**Files created**: This memo only — `OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md`

**Files committed**: NONE (per D55 Computer-surface protocol)

---

## 7. Session-Terminal Status Snapshot

- Repo main HEAD: `6746c76`
- Untracked files: 15 (7 governance memos + 4 checkpoints + 4 legacy triage items) — Cursor's job to sort via PR-DOC-002 sweep
- All 4 governance files live and pushed
- All 3 research-loop roles on Fable 5
- Next gate items:
  - GATE 0 item 11: Bootstrap Claude co-work Project
  - GATE 0 item 12: Cursor's inaugural task — apply Δ Patch 2026-07-03 (Δ1..Δ17 + this checkpoint's proposed Δ18)

---

**End of audit checkpoint.**
