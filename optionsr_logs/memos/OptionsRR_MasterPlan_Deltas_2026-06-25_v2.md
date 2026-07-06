# OptionsRR Master Plan Deltas — 2026-06-25 v2

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Supersedes:** `OptionsRR_MasterPlan_Deltas_2026-06-25.md` (13 deltas, AM session)
**Reason for v2:** ORATS bulk delivery + storage architecture surface adds 4 new deltas (Δ14–Δ17) and modifies the §7 substrate table + §S07 substrate doc.
**Inscription:** Operator commits all 17 deltas in the §29 first commit batch (task list reference). Deltas are tracked here in workspace; not yet committed to Master Plan v2 source.

---

## Carry-forward from v1 (Δ1–Δ13, unchanged)

These are the original 13 deltas from `OptionsRR_MasterPlan_Deltas_2026-06-25.md`. Listed here as one-line stubs for completeness; full text remains in v1.

| # | Surface | Status |
|---|---|---|
| Δ1 | §7.6 — 3-Massive-writer disposition | resolved by PR-CLEAN-002 §2-§3 |
| Δ2 | §7.8 — market_state_producer.py PARK per D2 | resolved by PR-CLEAN-002 §4 |
| Δ3 | §7.11.d — doctrine path desync corrections | resolved by PR-CLEAN-002 §5 (operator commit) |
| Δ4 | §7.PIVOT closed (Intrinio halt finalized) | operator commit pending |
| Δ5 | §12 — K32 K-debt closeout | resolved by PR-CLEAN-002 §6 (operator commit) |
| Δ6 | D38 rewrite (substrate locked) | operator commit pending |
| Δ7 | D39 new (LOCK-043 PAUSED indefinitely) | operator commit pending |
| Δ8 | D40 new (CODEOWNERS + branch protection) | operator commit pending |
| Δ9 | K30-K39 K-debt reorganization | operator commit pending |
| Δ10 | §14.5 status-log v2 commit | operator commit pending |
| Δ11 | LOCK-043 status reconcile (PAUSED) | operator commit pending |
| Δ12 | universe.yaml owner: field | operator commit pending |
| Δ13 | massive_bars_lake.yaml owner: field | operator commit pending |

---

## New this session — Δ14 through Δ17

### Δ14 — ORATS bulk DELIVERED (substrate state change)

**Surface:** Master Plan v2 §7 substrate table — ORATS row transitions IN-FLIGHT → DELIVERED.

**Facts:**
- Location at delivery: `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` (MacBook Pro M3 Max)
- Size: 175 GB
- File count: 4,905 (`ORATS_SMV_Strikes_YYYYMMDD.zip`, one CSV per trading day in zip)
- Coverage: 2007-01-03 → 2026-06-24 (20 years; ~252 trading days/year)
- Operational freshness verified: 2026-06-24 file delivered 2026-06-25 09:04 = next-day delivery
- Companion spec doc: `ORATS Strikes Description 1.1.docx` (39-field schema)

**Master Plan v2 §7 substrate table — proposed new line:**

> `| ORATS bulk EOD Strikes | DELIVERED 2026-06-25 | 175 GB, 4,905 files, 2007-01-03→2026-06-24 | smoothSmvVol + extVol + full Greeks per strike per day | M1.0 uploads to S3 (pending OD-B); M1.5 transcodes to per-ticker Parquet (pending OD-C) |`

**Master Plan v2 §S07 (substrate document):** add subsection §S07.4 "ORATS bulk delivered substrate" with the 39-field inventory, the SMV/extVol semantic explanation from the spec doc, and the derivable/non-derivable layer breakdown.

**Authority:** rescope-v2 D5 (full M0→M4) + operator bulk-purchase commit + 2026-06-25 21:12 EDT delivery verification.

---

### Δ15 — Storage architecture decision pending (LOCK-045 forthcoming)

**Surface:** Master Plan v2 §S07 (substrate doc) gains a new subsection §S07.5 on lake topology + IAM. New LOCK-045 inscribed once OD-B/C/D are answered.

**Proposed architecture (recommendation pending operator OD-B/C/D):**

- **Lake bucket:** `s3://optionsrr-research-lake/` (single bucket, three substrate prefixes)
- **Prefix layout:** `massive-stocks/{raw,by-ticker}/`, `massive-indices/by-symbol/`, `orats-strikes/{raw,by-ticker}/`
- **Storage class:** S3 Intelligent-Tiering (auto-tier hot/warm/cold without retrieval fees)
- **IAM split:** MacBook Pro = RW (operator); Mac mini = R-only (autonomous fund cannot rewrite history)
- **Read facade:** `src/optionsr/data/query_lake.py` (single read interface; matches existing `query_orats` doctrine pattern)
- **Mac mini cache:** local Parquet hot-slice (UNIVERSE_134, last 2 years) synced from S3 each AM by `scripts/sync_lake_cache.py` daemon

**Cost envelope (estimated, US-East-1, full 225 GB lake):** ~$3-5/month storage + ~$0.50-2/month GET requests + $0 ingress + $0 same-region egress.

**LOCK-045 scope (draft outline, finalized after OD-B/C/D answered):**
1. Bucket name, region, storage class
2. IAM policy — MacBook role ARN, Mac mini role ARN, scoped permissions
3. Prefix layout and naming conventions
4. `query_lake.py` interface contract (function signatures, error semantics, cache TTL policy)
5. Sync daemon spec (cron schedule, launchd plist location, delta-detection algorithm)
6. Operator-only-write enforcement (matches `optionsr_logs/decisions/**` doctrine)
7. Disaster recovery (raw archive at `/raw/` is the durability ground truth; Parquet at `/by-ticker/` is reconstructible)

**Authority:** Operator decision OD-B/C/D + rescope-v2 D2/D5 + Mac mini autonomous-fund topology confirmation 2026-06-25.

---

### Δ16 — ORATS field-surface clarification

**Surface:** LOCK-042 advancement-gate carve-out §(g.2)(3) registered-field list (currently a workspace draft); M1.4 PR-ORATS-LIB-001 scope; Q-A first-hypothesis structure (task #50).

**Re-read of ORATS Strikes Description 1.1.docx (delivered 2026-06-25 by operator):**

| Field | Status | Derivation if absent |
|---|---|---|
| `smoothSmvVol` | ✅ in Strikes | n/a |
| `extVol` (full forecast surface incl. earnings) | ✅ in Strikes | n/a |
| `delta`, `gamma`, `theta`, `driftlessTheta`, `vega`, `rho`, `phi` | ✅ in Strikes (all 7) | n/a |
| `extCTheo`, `extPTheo` | ✅ in Strikes | n/a |
| `residualRateData` | ✅ in Strikes | n/a |
| `iv30d`, `iv60d`, `iv90d` (constant-maturity ATM) | DERIVABLE | interpolate smoothSmvVol on √τ at ATM strike |
| `orFcst20d` | DERIVABLE | interpolate extVol at 20-day tenor at ATM |
| `ivRank1y` | DERIVABLE | rolling 1-year history of derived iv30d |
| `contango` | DERIVABLE | iv60d / iv30d |
| `wksNextErn`, `nextErnTod` | **NOT derivable from options data** | requires earnings calendar source (ORATS Summaries / Wall Street Horizon / equivalent) |
| `exErnIv30d` | NOT derivable without earnings calendar | depends on wksNextErn for scrub window |
| `mktWidthVol`, `mwAdj30`, `mwAdj2y` | NOT derivable from raw bid/ask | ORATS proprietary liquidity construct; only in Summaries product |

**Corrected planning assumption (was wrong in earlier session memo):** the original M1.4 plan listed `exErnIv30d/orFcst20d/wksNextErn/nextErnTod/contango/mktWidthVol/mwAdj30` as "ORATS field-surface expansion on existing ORATS code." Only `orFcst20d` and `contango` are truly derivable; `wksNextErn/nextErnTod/exErnIv30d/mktWidthVol/mwAdj30` need either an additional ORATS Summaries purchase or alternate sources.

**Operator decision OD-A resolves this delta** by selecting one of:
- (a) Buy ORATS Summaries bulk → all 7 fields native, M1.4 unchanged
- (b) Free earnings calendar + in-house derivation → wksNextErn/nextErnTod/exErnIv30d possible; mktWidthVol family still absent
- (c) Drop earnings-aware features for v1 → M1.4 scope reduces; LOCK-042 §(g.2)(3) registered-field list shrinks

**Authority:** ORATS Strikes Description 1.1.docx field semantics + operator OD-A pending.

---

### Δ17 — M1 calendar adjustment

**Surface:** Master Plan v2 §S12 roadmap section; rescope-v2 calendar (currently 50-75 working days full M0→M4).

**Changes:**
- **+1 working day for M1.0** (NEW milestone): operator-driven S3 upload of 175 GB ORATS bulk from MacBook Desktop → `s3://optionsrr-research-lake/orats-strikes/raw/`. `aws s3 sync` over a reasonable home internet connection at 100-300 Mbps = ~2-12 hours wall clock; treat as 1 working day to allow for verification + retry on partial failures.
- **+2-4 working days for M1.5.5** (NEW PR): Mac mini sync daemon. `scripts/sync_lake_cache.py` + launchd plist + delta-detection logic + UNIVERSE_134 hot-slice scope.

**New reconciled range:** 55-80 working days full M0→M4 (was 50-75).

**Substrate-only M0-M2 path:** 25-40 working days (unchanged; M1.5.5 sits in M1 not M2-only).

**Authority:** ORATS delivery 2026-06-25 + Mac mini topology 2026-06-25 + storage architecture proposal pending OD-B.

---

## §99 — Operator commit instructions

When OD-A through OD-D are answered, the operator commits Δ14–Δ17 alongside Δ1–Δ13 in a single first-batch commit:

```bash
cd ~/Documents/Projects/optionsrr
# Apply Δ1–Δ13 per OptionsRR_MasterPlan_Deltas_2026-06-25.md
# Apply Δ14–Δ17 per this v2 doc
git add docs/master_plan/MASTER_PLAN_v2.md optionsr_logs/k_debt.md optionsr_logs/decisions/LOCK-043*.md config/universe.yaml config/massive_bars_lake.yaml
git commit -m "doctrine(master-plan): deltas Δ1–Δ17 (ORATS delivered + storage arch + path desync)"
```

LOCK-045 (storage architecture) is a separate commit after the architecture doc is written.

---

**End of master-plan-deltas v2.**
