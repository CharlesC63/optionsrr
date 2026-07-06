# OptionsRR Master Plan deltas — 2026-06-25

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Scope:** All edits the operator must commit to `docs/master_plan/MASTER_PLAN_v2.md` (and adjacent locked artifacts) following the 3-way audit reconciliation. Agent drafts; operator commits at terminal.

**Source documents:**
- `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md` (reconciled findings)
- `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md` (status-log draft v2)
- `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md` (rescope memo, to be patched to v2)

**Repo state at delta time:** `main` @ `ba6e973a12966ec8468096a8039a7f8816c0a267`

---

## Delta tracking matrix

| # | Section | Edit type | Status | Blocked by |
|---|---|---|---|---|
| Δ1 | §7.6 | Substrate map rewrite | Pending operator | Patched v2 memo |
| Δ2 | §7.8 | Remove stale Massive-trigger text | Pending operator | None |
| Δ3 | §7.11.d | Ingest order rewrite | Pending operator | Patched v2 memo |
| Δ4 | §7.PIVOT | Close (pivot pathway resolved) | Pending operator | §14.5 entry committed |
| Δ5 | §12 | Roadmap M0→M4 ORATS-from-M1 | Pending operator | Patched v2 memo |
| Δ6 | §14.1 D38 | Rewrite for ORATS-active framing | Pending operator | None |
| Δ7 | §14.1 D39 (NEW) | Critical-path off-data-axis | Pending operator | None |
| Δ8 | §14.1 D40 (NEW) | LOCK-043 status reconciliation | Pending operator | Operator choice (§8 Q1) |
| Δ9 | §14.2 K-debt additions | 10 new K-debt rows | Pending operator | None |
| Δ10 | §14.5 status-log | Append new entry | Pending operator | Draft v2 ready |
| Δ11 | LOCK-043 | Status reconciliation | Pending operator | Operator choice (§8 Q1) |
| Δ12 | `config/costs.yaml` | YAML `owner:` field update | Pending operator | None |
| Δ13 | `config/data_coverage.yaml` | YAML `owner:` field update | Pending operator | None |

---

## Δ1 — §7.6 Substrate map rewrite

**Current state:** §7.6 references the LOCK-043 Intrinio substrate map (`scripts/backfill_intrinio_*`, `query_intrinio`, `compute_regime_state.py`). All paths reference code that does not exist on `main` (0 implementation).

**Target state:** Substrate map reflects ORATS-from-M1 reactivation + Massive (stocks + indices) ACTIVE. Single-writer table corrected:

```
Substrate              | Sole writer                                | Bucket
---------------------- | ------------------------------------------ | ------
Massive (bars lake)    | scripts/backfill_massive_bars.py           | s3://optionsrr-massive-bars-569016464204
Massive (indices)      | scripts/backfill_massive_indices.py (NEW)  | (M1.2 TBD prefix)
ORATS (historical)     | scripts/backfill_orats.py                  | s3://optionsrr-orats-569016464204/historical/
ORATS (operational)    | scripts/backfill_orats_ops.py (NEW M1.5)   | (same bucket, ops/ prefix)
```

Stale/wrong references to remove:
- `scripts/backfill_intrinio_stocks.py`
- `scripts/backfill_intrinio_options.py`
- `scripts/backfill_intrinio_indices.py`
- `src/optionsr/research/data/query_intrinio.py`
- `agents/regime/state.json` (until PR-REGIME-001 lands)
- Any §7.6 line claiming `scripts/backfill_massive.py` writes the bars lake

**Operator action:** Edit §7.6 after patched v2 memo signed off.

---

## Δ2 — §7.8 Remove stale Massive-trigger text

**Current state:** §7.8 still contains "Phase 2 — LOCK-043 trigger: Massive options + indices arrive" framing. D26 says this trigger was superseded by the Intrinio pivot (now reversed).

**Target state:** Delete the §7.8 stale-trigger paragraph entirely. Either replace with ORATS-from-M1 trigger (refers to LOCK-044 (a)) or note "§7.8 trigger logic moved to LOCK-044 (a) ratification; see §14.5 status-log 2026-06-25."

**Operator action:** Edit §7.8 inline.

---

## Δ3 — §7.11.d Ingest order rewrite

**Current state:** §7.11.d ingest order assumes Intrinio path.

**Target state:** Ingest order on ORATS path:

```
M1.1  Massive top-up (operational backfill) via backfill_massive_bars.py
M1.2  Massive indices new ingest
M1.3  Regime service (greenfield) via PR-REGIME-001
M1.4  ORATS field-surface expansion + unit registry + golden-record fixture
M1.5  ORATS operational daily ingest + expiry-calendar service
M1.6  D35 wires to ORATS coverage (post 5 coverage probes)
```

**Operator action:** Edit §7.11.d after patched v2 memo signed off.

---

## Δ4 — §7.PIVOT Close

**Current state:** §7.PIVOT documents the Intrinio pivot pathway (LOCK-043 + LOCK-043-am-1).

**Target state:** Mark §7.PIVOT closed. Append: "Pivot resolved 2026-06-25 — Intrinio HALTED, ORATS-from-M1 rescope governs M1-M4. See §14.5 status-log entry 2026-06-25 + LOCK-044 (or LOCK-043 status reconciliation per operator choice)."

**Operator action:** Edit §7.PIVOT after §14.5 entry committed.

---

## Δ5 — §12 Roadmap M0→M4 ORATS-from-M1

**Current state:** §12 roadmap may reference Intrinio milestones.

**Target state:** Roadmap mirrors the rescoped M0→M4 plan:

```
M0: Hygiene + CI baseline (PR-CLEAN-002, PR-CI-BASELINE-001)
    + Decision on LOCK-043 status, market_state_producer.py, CODEOWNERS
M1: Massive top-up + indices + Regime service + ORATS reactivation + ingest + D35 wire
M2: L1 (multi-leg intent) + L2 (CRITICAL sizing bug fix) + L3 (greenfield) + L4 + L5 + L6 (greenfield)
M3: Q-A/Q-B/Q-C activation + first hypothesis batches + first paper trade (Alpaca + tastytrade cert)
M4: LOCK-044 two-pass drafting (a-f pre-M3, g-i post-M3) + D38 active + ratification commit
```

Calendar: 55–80 working days full M0→M4, 25–40 substrate-only (M0–M2).

**Operator action:** Edit §12 after patched v2 memo signed off.

---

## Δ6 — §14.1 D38 rewrite

**Current state:** D38 (proposed) text in §14.1 reads "ORATS deferred until purchase" (or equivalent dormant framing).

**Target state:** D38 reads:
> "D38 | ORATS bulk historical data purchased 2026-06-25; ORATS substrate reactivating into existing built-out code (scripts/backfill_orats.py, src/optionsr/ingest/orats/, src/optionsr/data/orats_lake.py). M1.4 expands field surface to add exErnIv30d, orFcst20d, wksNextErn, nextErnTod, contango, mktWidthVol, mwAdj30; M1.5 adds operational daily ingest + expiry-calendar service. Unit registry covers cores (percent-points) vs summaries (decimals) 100× scaling. | §14.5 status-log 2026-06-25, RESCOPE memo v2, LOCK-044 item (c)"

**Operator action:** Edit §14.1 D38 row inline.

---

## Δ7 — §14.1 D39 NEW: Critical-path off-data-axis

**Target state — new row:**
> "D39 | Q-A premium-collection family activation is gated by src/optionsr/agents/broker/sizing_rules.py:117 — credit-spread max-loss is read as net credit (abs(limit_price)) rather than (width − credit)·100. Five-times under-bounded. Fixable today via src/optionsr/symbology.py:120 (parse_occ().strike already exists). Triggers Three-Opus Board re-validation. M2.2 leading fix. Independent of data buy. | M2.2 PR-L2-Sizing-001, 3-Way Reconciliation §6, Claude Code audit §4 item 7"

**Operator action:** Append to §14.1 D-table.

---

## Δ8 — §14.1 D40 NEW: LOCK-043 status reconciliation

**Target state — new row (after operator answers §8 Q1):**

If Option A (complete ratify):
> "D40 | LOCK-043 ratification completed 2026-06-25 — 6 missing ratify actions performed in commit <hash>; status flipped DRAFT v2 → ACTIVE. | LOCK-043, 3-Way Reconciliation §3.5"

If Option B (re-label PAUSED):
> "D40 | LOCK-043 re-labeled Status: PAUSED — Intrinio pivot halted; substrate dormancy doctrine operative; ORATS-from-M1 rescope governs M1-M4. D32/D33 retained as binding doctrine. No new Intrinio code permitted without explicit revival LOCK. LOCK-043-am-1 status disposition: <operator choice — also PAUSED, or remain ACTIVE for fundamentals-only carve-out>. | LOCK-043, 3-Way Reconciliation §3.5"

**Operator action:** Append to §14.1 D-table after answering reconciliation Q1.

---

## Δ9 — §14.2 K-debt additions (10 new rows)

**Target state — append to §14.2 K-debt list:**

| K | Description | Source |
|---|---|---|
| K30 | Massive writer identity ambiguity: 3 writers (`backfill_massive.py`, `backfill_massive_bars.py`, `backfill_massive_lake.py`) → 2 S3 buckets + 1 local. PR-CLEAN-002 resolves. | 3-Way Reconciliation §3.3 |
| K31 | `src/optionsr/data/market_state_producer.py` runs live ORATS during D11/D34 dormancy. Operator park-or-refit decision required pre-M1.4. | 3-Way Reconciliation §3.6, fugu §5 |
| K32 | Doctrine path desync (3 places): D33 cites `src/optionsr/ladder/` (actual: `agents/broker/`); LOCK-040-am-1 §A5 cites `src/optionsr/research/indicators/` (actual: `indicators/`); §A2 cites `src/optionsr/agents/strategies/` (actual: `strategies/`). Gates scanning nonexistent dirs pass vacuously. Block M2 until cleaned. | 3-Way Reconciliation §2 item 5, Claude Code §3, fugu §5 |
| K33 | `yang_zhang_volatility_v1` indicator referenced in LOCK-040-am-1 §A5 + LOCK-043 K23 exists in neither library location. Only vol indicator on `main` is `src/optionsr/indicators/ts_vrp.py`. | Claude Code §A.2, fugu §5 |
| K34 | No CODEOWNERS file; no branch protection on `main` (HTTP 404); pre-commit hook only validates `quants/<id>/charter.md` — zero protection for `optionsr_logs/decisions/**`. Operator-only is doctrine + partial CI, NOT repository-enforced. | 3-Way Reconciliation §3.7, fugu §7 |
| K35 | `config/costs.yaml` + `config/data_coverage.yaml` YAML `owner:` fields still say `Lead-Platform`/`Lead-Runtime` despite LOCK-042 D4 header retirement to operator. | fugu §5 |
| K36 | LOCK-043 status mismatch: body says `DRAFT v2`, master plan claims ratified, 6 of 7 ratification actions skipped. LOCK-043-am-1 ACTIVE hangs off DRAFT parent. Must be reconciled pre-LOCK-044. | 3-Way Reconciliation §3.5, Claude Code §B.5 |
| K37 | Intrinio implementation count on `main` = 0 (not 7 stubs). PR-CLEAN-002 has no Intrinio archive work. If Intrinio ever resumes, full greenfield from LOCK-043 + LOCK-043-am-1. | 3-Way Reconciliation §3.4, Claude Code §A.1, fugu §1 |
| K38 | ORATS-from-M1 is REACTIVATION not greenfield. Existing built-out ORATS code at `scripts/backfill_orats.py`, `src/optionsr/ingest/orats/`, `src/optionsr/data/orats_lake.py`, `src/optionsr/data/historical/orats_*.py`, `src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py`. M1.4 is field-surface expansion + unit registry, not new ingest. | 3-Way Reconciliation §3.2, Claude Code §A.4, fugu §1+§3 |
| K39 | Expiry-calendar is a first-class platform service, not a per-strategy concern. ORATS skill flags `expiryTod`, duplicate index expirations, AM-settled handling, hist monies lacks `dte`. PR-REGIME-001 adds `days_to_nearest_monthly_expiry: int` + `is_opex_week: bool` to `state.json`. | 3-Way Reconciliation §2 item 4, fugu §3 |

**Operator action:** Append to §14.2 K-table.

---

## Δ10 — §14.5 status-log entry

**Target state:** Commit `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md` to canonical §14.5 location (master-plan S14, separate ledger under `optionsr_logs/status/`, or other — operator choice).

**Operator action:** See draft v2 checklist.

---

## Δ11 — LOCK-043 status reconciliation

**Operator choice required (§8 Q1 in 3-way reconciliation):**

**Option A — complete ratify:** Perform the 6 missing ratification actions (§14.5 status-log entry, §7.6/7.8/7.10 S07 edits, DRAFT→ACTIVE flip) in one commit. Master-plan v2 alignment restored. Original Intrinio doctrine retained as ACTIVE but Intrinio dormancy doctrine takes effect via §14.5 reactivation-or-not.

**Option B — re-label PAUSED:** Edit `optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:3` from `Status: DRAFT v2 (post-adversarial review; awaiting operator ratification)` to `Status: PAUSED — Intrinio pivot halted 2026-06-24; substrate dormancy doctrine operative; ORATS-from-M1 rescope governs M1-M4 per §14.5 status-log 2026-06-25. D32/D33 retained as binding doctrine for any future Intrinio revival. LOCK-043-am-1 status: <operator choice>`.

**Operator action:** Answer §8 Q1, then execute the chosen option.

---

## Δ12 + Δ13 — YAML `owner:` field updates

**Files:**
- `config/costs.yaml`
- `config/data_coverage.yaml`

**Edit:** Update YAML `owner:` field to match LOCK-042 D4 header retirement (operator-owned). Current values still read `Lead-Platform` and `Lead-Runtime`.

**Operator action:** Edit inline; covered by PR-CLEAN-002 if scope expanded, or one-line standalone PR.

---

## Commit order recommendation

When operator is ready to commit (post §8 reconciliation answers + patched v2 memo sign-off):

1. **First commit batch (doctrine cleanup, pre-PR):**
   - Δ11 LOCK-043 status (Option A or B)
   - Δ10 §14.5 status-log entry
   - Δ4 §7.PIVOT closed
   - Δ12 + Δ13 YAML `owner:` field updates
   - Δ9 K30-K39 K-debt rows appended to §14.2
   - Δ7 D39 appended to §14.1
   - Δ8 D40 appended to §14.1
   - Δ6 D38 row rewritten in §14.1

2. **PR-CLEAN-002 (operator branch, M0.2):**
   - Δ1 §7.6 substrate map rewrite
   - Δ2 §7.8 stale Massive-trigger removal
   - Δ3 §7.11.d ingest order rewrite
   - Δ5 §12 roadmap rewrite
   - 3-Massive-writer resolution
   - `market_state_producer.py` park-or-refit
   - Doctrine path desync fixes (K32)

3. **PR-CI-BASELINE-001 (operator branch, M0.3):**
   - LOCK-038 manifest entry
   - `config/universe.yaml` re-hash to match LOCK-009 expected
   - `tests/swarm/test_allowlists_match_claude_md.py` updated for `## Authority & write_scope`
   - Result: 4 CI workflows green

4. **PR-MASSIVE-TOPUP-001 (operator branch, M1.1):**
   - `scripts/backfill_massive_bars.py --incremental --yes` run
   - Coverage manifest updated

5. **(further M1+ PRs per rescope v2 memo)**

---

## Cross-references

- 3-way reconciliation: `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md`
- Status-log entry draft v2: `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md`
- Stale prior draft (superseded): `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-24.md`
- Rescope memo (to be patched to v2): `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md`
- Pivot log: `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md`
- Checkpoint: `OptionsRR_Checkpoint_2026-06-24.md`

---

*Master plan deltas. Agent drafts; operator commits at terminal. No code, no commits, no scripts executed by agent.*
