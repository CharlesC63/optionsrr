# OptionsRR Checkpoint — 2026-07-03 · Doctrine-Repair Split (Δ18.2a/b/c)

**Timestamp:** 2026-07-03 · 17:22 EDT
**Session:** Master Plan §S02 + §4.5 doctrine-repair concretization
**Prior checkpoints today:**
1. `OptionsRR_Checkpoint_2026-07-03_FourOrchestrator_Adoption.md`
2. `OptionsRR_Checkpoint_2026-07-03_Gate0_GovernanceInstalled.md`
3. `OptionsRR_Checkpoint_2026-07-03_ArchitectureAudit.md`
4. **This checkpoint** (doctrine-repair split — todo items 19/20/21)

---

## §1 — Purpose

This checkpoint records the concretization of the Master Plan v2 doctrine-repair
scope discovered during the architecture audit. Previously item 19 said only
"update §S02 inline references." Audit against `docs/master_plan/MASTER_PLAN_v2.md`
revealed **6 discrete stale claims** across §2.3 and §4.5 that Cursor must fix.

Item 19 has been split into three concrete Cursor-executable edits with the
exact stale text quoted and exact replacement text specified. This closes the
interpretation gap that would have caused Cursor to guess at the doctrine repair.

---

## §2 — The 6 stale claims (audit vs Master Plan)

### §2.3 cluster 3 — path stale
- **Stale:** ``agents/research/hypothesis.py`` (repo-root layout)
- **Truth:** `src/optionsr/agents/research/hypothesis.py` (src-layout)
- **Assigned to:** Δ18.2b (bundled with cluster 7 + cluster 8 fixes)

### §2.3 cluster 6 — broker "empty" is FALSE
- **Stale:** "`agents/broker/` (empty directory today)... Both broker adapters
  and all internal agents are unbuilt"
- **Truth (per audit §2.2):**
  - alpaca_adapter.py — 24 KB, BUILT
  - tastytrade_adapter.py — 17 KB, BUILT
  - reconciliation.py — 16 KB, BUILT
  - intent.py — BUILT
  - sizing.py + sizing_rules.py — BUILT
  - symbology — BUILT
  - exit_queue/ — BUILT
  - promote.py — 1032 lines, BUILT (already correctly stated in cluster 6)
  - **Only risk.py MISSING** — PR-L3-Risk-001 creates it
  - **monitor.py SOFT-tier only** — PR-L6-Monitor-001 elevates to HARD-tier
- **Assigned to:** Δ18.2a (isolated because it's the largest text swap)

### §2.3 cluster 7 — regime "deferred" contradicts LOCK-046
- **Stale (a):** "hybrid LLM layers **deferred** until after `agents/broker/`
  exists and LOCK-029 is written"
  - **Contradiction:** `agents/broker/` DOES exist per Δ18.2a — the "until"
    predicate is already satisfied
- **Stale (b):** "`agents/regime.py` (research-side only)"
  - **Truth:** LOCK-046 promoted regime to ACTIVE feature surface
- **Assigned to:** Δ18.2b (bundled with cluster 3 path fix + cluster 8 reconcile)

### §2.3 cluster 8 — H0-H3 as filesystem is FALSE
- **Stale:** "only the H0 charter exists and it is 0DTE-only; H1/H2/H3 are unbuilt"
  (implies filesystem charters)
- **Truth:** H0/H1/H2/H3 are `book:` field values inside `hypothesis.py`, NOT
  filesystem entities
- **Assigned to:** Δ18.2b

### §4.5 table row: "Deterministic runtime — trading stack: **Entire stack** unbuilt"
- **Stale:** implies zero L1-L6 progress
- **Truth (per audit §2.2):**
  - L1 Intent: `intent.py` BUILT
  - L2 Sizing: `sizing.py` + `sizing_rules.py` BUILT (mostly complete)
  - L3 Risk: **`risk.py` MISSING** (PR-L3-Risk-001 creates)
  - L4 Alpaca: `alpaca_adapter.py` 24 KB BUILT
  - L5 Reconciliation: `reconciliation.py` 16 KB BUILT + reconciliation_reader
    + schema + account_state
  - L6 Monitor: `monitor.py` 188 lines SOFT-tier only (PR-L6-Monitor-001 → HARD)
  - Reporting: `reporting.py` UNBUILT (only true "unbuilt" claim from original)
- **Assigned to:** Δ18.2c

### §4.5 table row: "LLM-advisory runtime: **3-Opus Board**"
- **Stale:** was correct pre-PR #187; now stale
- **Truth:** All 3 research-loop roles run on Fable 5 (HYPOTHESIS + BOARD flags
  flipped to true; PR #187 merged as 6746c76)
- **Assigned to:** Δ18.2c

### §4.5 table row: "Hybrid runtime: Regime research-side only"
- **Stale:** contradicts LOCK-046
- **Truth:** Regime ACTIVE per LOCK-046 feature surface + Monitor SOFT-tier only
- **Assigned to:** Δ18.2c

---

## §3 — Three concrete Cursor-executable edits

### Item 19 · Δ18.2a — §2.3 cluster 6 broker rewrite
Cursor operation: `pc files edit` with quoted stale block, replacement block
describing BUILT state per audit §2.2. This is the largest single text swap,
isolated for clarity.

### Item 20 · Δ18.2b — §2.3 clusters 3 + 7 + 8 bundled fixes
Cursor operation: three `pc files edit` calls in one commit:
1. Path: `agents/research/hypothesis.py` → `src/optionsr/agents/research/hypothesis.py`
2. Cluster 7: remove "until agents/broker/ exists" (broker exists per Δ18.2a);
   replace "research-side only" with "ACTIVE per LOCK-046 (feature surface promoted)"
3. Cluster 8: reconcile H0-H3 as `book:` field values in hypothesis.py

### Item 21 · Δ18.2c — §4.5 implementation table 3-row correction
Cursor operation: three `pc files edit` calls on the markdown table:
1. Trading stack row: "Entire stack unbuilt" → L1-L6 per-layer state
2. LLM-advisory row: "3-Opus Board" → "3-Fable-5 Board (post-PR #187)"
3. Hybrid runtime row: "Regime research-side only" → "Regime ACTIVE per
   LOCK-046 feature surface + Monitor SOFT-tier"

All three items land in a single **Δ18.2** commit under the umbrella Δ Patch
2026-07-03 (Δ1-Δ18). Cursor MUST use `git -c commit.gpgSign=false commit -m ...`
per operator-standing-rule.

---

## §4 — Todo list state after this checkpoint

Total items: **47** (was 45 pre-split; +2 for the sub-items)

- Item 19: `[Δ18.2a]` §2.3 cluster 6 broker
- Item 20: `[Δ18.2b]` §2.3 clusters 3/7/8 bundle
- Item 21: `[Δ18.2c]` §4.5 table

All 3 marked `pending`. All 3 to be applied by Cursor as part of the inaugural
Δ Patch task (item 14). No orphan work — every edit references specific quoted
text with a specific replacement.

---

## §5 — Doctrine drift discipline captured

This audit surfaced a systemic issue: **the Master Plan document itself drifts
faster than checkpoints, and checkpoints drift faster than diagrams.** The
correction cascade going forward:

1. **Repo state** = ground truth (files exist or they don't)
2. **Checkpoints** = periodic snapshots of ground truth (this file, ArchitectureAudit)
3. **Master Plan** = doctrine narrative, requires explicit Δ Patch discipline
4. **Diagrams** = must post-date most recent checkpoint or they're stale

**Standing rule (candidate for .cursorrules v1):** Whenever an audit surfaces
a Master Plan stale claim, it MUST be concretized into a specific `pc files edit`
call in a Δ Patch, never left as "update inline references." The interpretation
gap between "update inline references" and "replace exact stale text X with
exact new text Y" is the drift vector this rule closes.

---

## §6 — Next moves (in order)

1. **Item 13** — Operator bootstraps Anthropic Claude co-work Project (upload
   MASTER_PLAN_v2 + all LOCK-*.md + lessons.md + orchestrator_charter + HANDOFF_STATE)
2. **Item 14** — Cursor's inaugural task: apply Δ Patch 2026-07-03 (Δ1-Δ18)
   including Δ18.1 (arch diagram commits) + Δ18.2a/b/c (Master Plan §2.3+§4.5)
   + Δ18.3-Δ18.5 (per Δ Patch memo on Mac)
3. Post-application checkpoint from Cursor (item 17)
4. Refresh Claude Project knowledge (item 18)
5. Then Gate 2 opens (ORATS M1.5 ingest)

---

## §7 — Files produced this segment

| Workspace path | Mac destination |
|---|---|
| `/home/user/workspace/OptionsRR_Checkpoint_2026-07-03_DoctrineRepair_Split.md` | `optionsr_logs/checkpoints/` |

No other files touched. Todo list updated in-session (items 19/20/21 split from
prior item 19).

---

**End of checkpoint.**
