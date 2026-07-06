# OptionsRR Build Campaign — RESCOPE v2 (ORATS-from-M1, EOD-only substrate)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Date:** 2026-06-25 (14:20 EDT)
**Status:** Operative — supersedes `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md` (06-24 rescope addendum) and `OptionsRR_BuildCampaign_M0_M4_MassiveOnly.md` (equity-only original).
**Repo state at write time:** `main` @ `ba6e973a12966ec8468096a8039a7f8816c0a267`

**Operator decisions locked 2026-06-25 (this memo):**
- **D1** LOCK-043 → `Status: PAUSED`. Intrinio parked indefinitely. D32/D33 retained as binding doctrine for any future revival. No Intrinio code permitted without explicit revival LOCK. LOCK-043-am-1 also PAUSED (fundamentals carve-out hangs off paused parent).
- **D2** `src/optionsr/data/market_state_producer.py` → PARK (rename `_dormant_market_state_producer.py`). Live ORATS endpoints (`/tickers`, `/cores`, `/hist/dailies`) have nothing to produce against an EOD-only substrate.
- **D3** CODEOWNERS + branch protection → ADD repository enforcement on `optionsr_logs/decisions/**` and `LOCK-*.md` before LOCK-044 commit.
- **D4** PR-CI-BASELINE-001 → ONE PR fixing all 3 root causes (LOCK-038 manifest, universe.yaml hash drift, allowlist test rename).
- **D5** Calendar → Full M0→M4 (50–75 working days).

**Substrate locked:**
- **Massive stocks** — historical EOD, ACTIVE
- **Massive indices** — historical EOD, ACTIVE
- **ORATS bulk EOD historical** — purchased, IN-FLIGHT
- **Intrinio** — PARKED INDEFINITELY
- **Live data of any kind** — NONE

This is a **backtest-only substrate**. There is no real-time chain, no live Greeks, no streaming regime updates. All strategy decisions are made against EOD data at prior close. Paper brokers simulate fills against their own quote streams independently.

---

## 1. Critical-path inversion (read this first)

The Q-A premium-collection family this rescope exists to unlock is gated by `src/optionsr/agents/broker/sizing_rules.py:117`:

```python
package_cost = abs(limit_price) * _CONTRACT_MULTIPLIER
```

For a credit spread, `limit_price` is the **net credit**, not max loss `(width − credit) · 100`. Under a $25k cap with $100k equity, $1.00 credit on a 5-wide → **250 spreads ≈ $125k width exposure inside the cap**. Five-times under-bounded.

This bug:
- Gates the **entire** Q-A premium-collection family (credit verticals, iron condors, short strangles).
- Is **fixable today** via `src/optionsr/symbology.py:120` (`parse_occ().strike` already exists).
- Has **zero data dependency** — buying ORATS does nothing about it.
- Requires Three-Opus Board re-validation (the strategy advancement gate the repo never bypasses).

**The critical path for Q-A activation is off the data axis.** ORATS bulk delivery is necessary but not sufficient. M2.2 must land this fix; Three-Opus Board re-validation gates Q-A activation in M3.1.

---

## 2. Repo reality (corrected from 06-24 rescope memo)

The 06-24 rescope was written before the code-grounded audits (Claude Code + fugu) ran. It described a repo state that does not exist on `main`. Corrections:

| Claim in 06-24 rescope | Corrected reality at `ba6e973` |
|---|---|
| "7 Intrinio dead stubs to archive" | **0 Intrinio scripts exist.** No `backfill_intrinio_*`, no `query_intrinio`, no `compute_regime_state.py`, no `src/optionsr/research/`. The only Intrinio artifacts are `data/static/intrinio_sector_allowlist.yml` + the LOCK file. PR-CLEAN-002 has nothing to archive. |
| "ORATS bulk ingest + IV/greeks normalization (new M1.4)" | **ORATS is the most built-out vendor.** Existing: `scripts/backfill_orats.py` (sole writer, 13 sources, LOCK-012), `src/optionsr/ingest/orats/{schemas,pullers,paths,manifest,universe}.py`, `src/optionsr/data/orats_lake.py`, `src/optionsr/data/historical/orats_*.py`, `src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py`, ORATS fixtures + tests + `ORATS_AUDIT_2026-05-24.md`. M1.4 is **field-surface expansion + unit-registry layer**, not greenfield. |
| "~100 untracked files in M0.2" | **2 untracked files** at `ba6e973`, both audit prompts. The rest is ignored `data/` cache + `.venv` artifacts. |
| "Massive ambiguity is `backfill_massive_lake.py` vs `backfill_massive.py`" | **3 writers, 2 buckets:** `backfill_massive.py` writes old `optionsrr-data` carve-out; `backfill_massive_bars.py` writes the bars-lake bucket (the operational top-up writer); `backfill_massive_lake.py` is stale/local-hardcoded. |
| "Replace `compute_regime_state.py` hardcoded Intrinio-gate" | **`compute_regime_state.py` doesn't exist.** Real regime service is `src/optionsr/agents/regime.py` (HMM + LightGBM bundle, no Intrinio dependency). PR-REGIME-001 is **greenfield** — define service, schema, axes, output writer, tests, and relation to existing `regime.py`. |
| "ORATS reactivation" framed as forward-pull of new capability | ORATS is **resume + buy + re-point**. Existing schemas persist `atm_iv_30d`, `iv_pctile_1y`, `skew_30d`, `iv_30d_smv`, `dlt25Iv30d`, `dlt75Iv30d`, strikes greeks, monies surfaces, dailies, hvs, earnings/divs/splits. **Missing fields M1.4 must add:** `exErnIv30d`, `orFcst20d`, `wksNextErn`, `nextErnTod`, `contango`, `mktWidthVol` (cores) / `mwAdj30` / `mwAdj2y` (summaries), full earnings-effect fields. Note: `mktWidthVol30` is NOT the canonical name. |
| "LOCK-043 ratified, paused under LOCK-044 trigger" | **LOCK-043 was never actually ratified by its own rules** — body says `Status: DRAFT v2`, ratify commit did 1 of 7 mandated actions, LOCK-043-am-1 is ACTIVE hanging off DRAFT parent. **Resolution:** D1 above — re-label to `Status: PAUSED`. |
| CI is "5 PRs blocked by lock_integrity" | **3 root causes manifest as 4 red workflows.** Fix in PR-CI-BASELINE-001. |

**Doctrine path desync (silent enforcement theater):**
- D33's gate scans `src/optionsr/ladder/` — actual ladder is `src/optionsr/agents/broker/`
- LOCK-040-am-1 §A5 indicator library at `src/optionsr/research/indicators/` — actual is `src/optionsr/indicators/`
- LOCK-040-am-1 §A2 hypothesis files at `src/optionsr/agents/strategies/` — actual is `src/optionsr/strategies/`

A gate scanning a nonexistent directory passes vacuously. PR-CLEAN-002 fixes all three.

---

## 3. What changes from the original M0→M4 memo (consolidated)

| Item | Original (equity-only) | Rescope v2 (ORATS from M1, EOD-only) |
|---|---|---|
| Q-A (premium collection / vol selling) | Dormant until M5 | Live from M3 alongside Q-B + Q-C |
| Q-B (directional) | Live equity-directional variant | Live with options leg available |
| Q-C (mean-reversion / dispersion / RV) | Equity stat-pairs only | Full family including dispersion / RV-IV |
| D35 (`optionable_liquid`) | Placeholder/sentinel during M0–M4 | **ORATS-coverage-backed at M2 completion (5 probes pass)** |
| MOS | Permanently dropped | Permanently dropped (real ORATS data, no mock layer) |
| `PR-ORATS-LIB-001` | Future M5 | **M1.4 — field-surface expansion + unit registry on existing ORATS code** |
| `PR-ORATS-INGEST-001` | N/A | **M1.5 — operational daily ingest + expiry-calendar service** |
| LOCK-044 scope | Massive substrate + ORATS deferred | Two-pass: items (a)-(f) pre-M3, items (g)-(i) post-M3 |
| M5 | ORATS arrival day | Retired — folded into M1/M2 |
| Live data | N/A | **Explicitly NONE** — backtest substrate only |
| `market_state_producer.py` | Active code path | **PARK** (rename `_dormant_`) per D2 |
| CODEOWNERS / branch protection | Not addressed | **ADD before LOCK-044** per D3 |
| LOCK-043 status | Treated as ratified | **PAUSED** per D1 |

---

## 4. Updated M0→M4 sequence

### M0 — Repo hygiene + governance enforcement

**M0.1 — Operator commit batch (doctrine cleanup, no PR)**
- Commit §14.5 status-log entry (draft v2 at `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md`)
- LOCK-043 re-label to `Status: PAUSED` (per D1; LOCK-043-am-1 also PAUSED)
- §7.PIVOT closed
- §14.1 D38 row rewrite (ORATS-active framing)
- §14.1 D39 new row (critical-path off-data-axis)
- §14.1 D40 new row (LOCK-043 status reconciliation)
- §14.2 K30-K39 K-debt rows (10 new from 3-way audit)
- `config/costs.yaml` + `config/data_coverage.yaml` YAML `owner:` field updates

**M0.2 — PR-CLEAN-002 (Lead prompt forthcoming)**
- 3-Massive-writer resolution: `backfill_massive_bars.py` is the live writer; `backfill_massive.py` writes the old `optionsrr-data` carve-out (clarify or deprecate); `backfill_massive_lake.py` retire to `scripts/archived/`.
- **No Intrinio stubs to archive** (0 exist) — drop the `scripts/archived_intrinio/` plan from 06-24 rescope.
- `market_state_producer.py` PARK — rename `_dormant_market_state_producer.py`, remove from active imports.
- Doctrine path desync fixes (K32) — either move code to match doctrine OR amend doctrine to match code. Recommended: amend LOCK-040-am-1 + LOCK-043 to point at actual paths (`src/optionsr/agents/broker/`, `src/optionsr/indicators/`, `src/optionsr/strategies/`). Smaller diff than moving live code.
- **§7.6 substrate map rewrite** (per Master Plan Deltas Δ1)
- **§7.8 stale Massive-trigger text removal** (per Δ2)
- **§7.11.d ingest order rewrite** (per Δ3)
- **§12 roadmap rewrite** (per Δ5)

**M0.3 — PR-CI-BASELINE-001 (Lead prompt forthcoming, ONE PR per D4)**
3 root causes → 4 workflows green:
1. **LOCK-038 manifest line** — `LOCK-038_folded_into_LOCK-040.md` is present but absent from `lock_manifest.txt`. Add the row. Fixes `lock_integrity`.
2. **`config/universe.yaml` hash repin** — LOCK-042 D4 Owner-header edit drifted hash from `71b269…` → `186e57…`. Update LOCK-009 pin to current sha. Fixes `universe_lock`.
3. **Allowlist tests update** — LOCK-042 D3 renamed `## Guild allow/deny` → `## Authority & write_scope` in CLAUDE.md but `tests/swarm/test_allowlists_match_claude_md.py` still expects old section. Update the 3 failing tests. Fixes `pytest` + `guild_hook` (both workflows depend on these tests).

**M0.4 — CODEOWNERS + branch protection (Lead prompt forthcoming, per D3)**
- `CODEOWNERS` file in repo root: map `optionsr_logs/decisions/**`, `LOCK-*.md`, `docs/master_plan/**` to `@CharlesC63`.
- GitHub branch protection on `main`: require PR before merge; require status checks (the 4 baseline workflows now green); require linear history; require review by code owners.
- M0.4 lands AFTER M0.3 so required-status-checks setting points at green workflows, not red ones.

### M1 — Substrate alive end-to-end (Massive + ORATS, EOD-only)

**M1.1 — PR-MASSIVE-TOPUP-001 (Lead prompt forthcoming)**
- Run `scripts/backfill_massive_bars.py --incremental --yes` against `s3://optionsrr-massive-bars-569016464204`.
- 5 pre-flight checks: bucket access, schema match, manifest append, coverage probe, idempotent re-run.
- NOT `backfill_massive.py`, NOT `backfill_massive_lake.py`.

**M1.2 — PR-MASSIVE-INDICES-001 (Lead prompt forthcoming)**
- New sole-writer `backfill_massive_indices.py` writing to `indices/` prefix in same bucket (or new bucket per operator).
- Probe + ingest with 5 pre-flight checks.

**M1.3 — PR-REGIME-001 (Lead prompt forthcoming, GREENFIELD)**
- Define `agents/regime/state.json` schema with 4 axes (vol, gamma, trend, skew).
- Typed degradation flags per axis (e.g., `term_structure_available: bool`).
- Expiry-calendar fields: `days_to_nearest_monthly_expiry: int`, `is_opex_week: bool`.
- Output writer.
- Tests against EOD inputs.
- Document relation to existing `src/optionsr/agents/regime.py` (HMM + LightGBM bundle) — either deprecate, merge, or run in parallel as separate concerns.
- **No Intrinio dependency** — substrate is Massive + ORATS only.

**M1.4 — PR-ORATS-LIB-001 (Lead prompt forthcoming, FIELD-SURFACE EXPANSION on existing code)**
- Build on existing `src/optionsr/ingest/orats/` not greenfield.
- **Unit registry** — cores fields = percent-points, summaries fields = decimals, 100× scale. Schema-level metadata per field. Tests cover all consumed fields.
- **Golden-record CI fixture** — one cores + one summaries record, same ticker/date, normalized `iv30d` must match within 1e-4 before merge.
- Add missing fields: `exErnIv30d`, `orFcst20d`, `wksNextErn`, `nextErnTod`, `contango`, `mktWidthVol` (cores), `mwAdj30` / `mwAdj2y` (summaries), full earnings-effect fields.
- Bulk-file delivery integration (operator provides bulk download, ingest validates manifest).

**M1.5 — PR-ORATS-INGEST-001 (Lead prompt forthcoming, operational EOD ingest)**
- Daily EOD ingest path (post-bulk-seed). EOD-only — no live endpoints.
- **Expiry-calendar service** as first-class platform service: `expiryTod`, DTE convention (cores `dte = raw calendar DTE + 1`), AM-settled handling, weekly/monthly classification, holiday handling, duplicate index expirations by `(expirDate, expiryTod)`.
- Manifest entries; coverage report; freshness gate.

**M1.6 — D35 wires to ORATS coverage**
5 coverage probes must pass before M1.6 lands:
1. Symbol overlap with UNIVERSE_134
2. History depth: floor ≤ 2007-01-31 AND SPY date-spine continuity
3. EOD-vs-intraday scope match (EOD-only — confirm no intraday assumptions leak in)
4. IV surface completeness: `confidence > 0.3`, non-zero `iv30d` ≥ 90% of trading days per name
5. Operational feed freshness baseline (EOD T+1 latency expectation)

### M2 — Trade-execution ladder wired (substrate includes options, EOD-only)

**M2.1 — PR-L1-Intent-001 (finalize)**
- `OptionsLegIntent` multi-leg schema from day one (Option B per Options Domain Q4).
- `OrderSpec` gains: Greek timestamp, quote timestamp, chain-provenance, vol-surface-freshness metadata.

**M2.2 CRITICAL — PR-L2-Sizing-001 (the off-data-axis fix)**
- **Lead fix:** `sizing_rules.py:117` credit-spread max-loss via `symbology.parse_occ().strike` (already exists at `src/optionsr/symbology.py:120`).
- Cash-secured-put margin (buying-power reservation).
- `mktWidthVol` liquidity filter (cores name); `mwAdj30 < 0.02` for summaries.
- Naked calls excluded during single-leg stub period.
- **Triggers Three-Opus Board re-validation** — wall-clock dependent on Board scheduling.

**M2.3 — PR-L3-Risk-001 (Lead prompt forthcoming, GREENFIELD)**
- Options risk math: vega, theta, gamma limits, assignment risk.
- "Fresh `query_orats` at veto" reframed for EOD-only: veto runs against **latest EOD snapshot for this trading day**, not intraday revalidation. TTL check fails the veto if snapshot is stale (e.g., > 24h old, or no snapshot for prior trading day).

**M2.4 — PR-L4-AlpacaPaper-001 (finalize)**
- Pluggable broker interface; tastytrade cert sandbox implements same contract.
- Substrate-residue audit checklist (no Intrinio leaks, no live-endpoint calls).
- Alpaca paper rejects cash-settled index options — route those to tastytrade cert.

**M2.5 — PR-L5-Schema-001 (finalize)**
- Options-schema fields declared `Optional` for vendor migration.
- Multi-leg position schemas.

**M2.6 — PR-L6-Monitor-001 (Lead prompt forthcoming, GREENFIELD HARD-tier)**
- Existing `src/optionsr/agents/monitor.py` is soft regime-agreement emitter — not the HARD-tier exit arm.
- L6 monitors: regime-state.json freshness, ORATS ingest staleness.
- No corrective writes to state.json.

**M2.7 — Campaign-pause / status review beat between L6 merge and M3.1 quant activation.**

### M3 — Three quants live (Q-A activates from M3.1 after Board re-validation)

**M3.1 — Quant activation** (gated by Three-Opus Board sign-off on M2.2 sizing fix). Three quants turned on via §14.5 mandate-table entry.

**M3.2 — Q-A/Q-B/Q-C self-generate first hypothesis batches** against Massive + ORATS EOD substrate.

**M3.3 — First hypothesis advances through advancement-gate carve-out.** Carve-out text pre-drafted as workspace artifact; LOCK-044 (g) inscribes verbatim.

**M3.4 — First paper trade fires.** Equity → Alpaca paper. Options → tastytrade cert sandbox.
**Q-A first batch discipline:**
- Use `exErnIv30d` / `orFcst20d` (NOT raw `iv30d`)
- `wksNextErn > 3` gate
- `nextErnTod` check (skill warns `nextErn` is null and `wksNextErn=0` is ambiguous without `nextErnTod`)
- First options trade must be a **structurally valid instance** of the quant's research family (multi-leg if family demands), not a single-leg placeholder.

**M3.5 — 9 pre-trade governance checks** (5 base + 4 cert-sandbox):
Base:
1. Ladder completeness attestation
2. D35 operational state verification
3. Hypothesis → strategy-ID traceability
4. Regime state.json freshness (EOD T+1)
5. Broker paper-vs-live API key confirmation

Cert-sandbox additions:
6. Cert-sandbox API key isolation
7. ORATS-as-data-source citation
8. L3 Greeks limits active
9. First options trade within L4 single-leg adapter scope (until multi-leg L4 lands)

### M4 — LOCK-044 ratified (two-pass drafting per audit)

**M4.0 — Pre-work** (must complete before M4.1):
- LOCK-043 status reconciled (already PAUSED per D1 + M0.1).
- §7.8 stale Massive-trigger text removed (already done in M0.2).
- Single-writer table corrected (already done in M0.2).

**M4.1 — First-pass LOCK-044 drafting** (pre-M3 substrate facts, items a-f):
- (a) Revoke D31 (Intrinio primary substrate → SUPERSEDED by LOCK-043 PAUSED + this LOCK)
- (b) Ratify Massive stocks + indices as ACTIVE live substrate (note: backtest-only, no live data)
- (c) Ratify ORATS bulk + operational EOD ingest as ACTIVE substrate (D12 reactivation expanded)
- (d) Preserve D32 + D33 verbatim
- (e) D35 wired to ORATS coverage — predicate active
- (f) Lock expanded forward-compat conditions (7 total, see §5 below)

**M4.2 — Second-pass LOCK-044 drafting** (post-M3 evidence, items g-i):
- (g) Inscribe LOCK-042 advancement-gate carve-out text verbatim (pre-drafted workspace artifact referenced during M3.3)
- (h) Inscribe empty-batch cold-start protocol (two failed generation cycles before "empty batch is a finding" escape hatch); deterministic tiebreaking rule for concurrent multi-quant cold-start submissions
- (i) Document K-debt: multi-leg L4 order adapter for options (M2 stubs single-leg only initially), per-contract liquidity at name vs contract level, CODEOWNERS coverage scope, any unresolved doctrine-path-desync residue

**M4.3 — Operator commits LOCK-044** via PR (per D3 branch protection requires PR + review + green checks).

---

## 5. Forward-compat conditions (7 total, locked)

1. Substrate boundary is the shared indicator library; L1–L6 consume `optionsr.indicators.*` + EOD `state.json` only
2. D35 is THE ONLY universe-side gate for options availability — ORATS-coverage-backed, not placeholder
3. Regime classifier implements all 4 axes from Massive indices + EOD-derived; typed degradation flags for any series proxied
4. LOCK-044 mandate table activates Q-A from M3.1 (no longer dormant) — gated by Three-Opus Board re-validation on M2.2 sizing fix
5. Options-schema fields throughout L1–L6 declared `Optional` for vendor migration
6. `query_massive` + `query_orats` are sole read interfaces; enforced by advancement gate; **no live-endpoint reads anywhere in production code**
7. L4 broker adapter is pluggable interface — Alpaca paper now, tastytrade cert sandbox + future live capital adapters implement same contract

---

## 6. What does NOT change

- **MOS permanently dropped** (real ORATS EOD, no mock layer needed)
- **LOCK-040 + LOCK-040-am-1 + LOCK-042 doctrine** — quants self-generate, operator does not pick strategy (picks family at activation)
- **`optionsr_logs/decisions/**` operator-only write scope** — now repository-enforced per D3
- **Sole-writer per bucket**
- **Repo manifest format** (strict sha256sum two-column)
- **AI attribution / banned-word / GitHub-CLI policies**
- **Three-Opus Board re-validation gate** for any strategy advancement

---

## 7. Reconciled calendar — 50-75 working days (per D5)

Working days, end-to-end M0→M4 substrate alive + first paper options trade fires + LOCK-044 ratified:

| Phase | Lower | Upper | Wall-clock anchors |
|---|---|---|---|
| M0 (hygiene + CI + CODEOWNERS) | 5 | 8 | None — pure effort |
| M1 (Massive top-up + indices + Regime + ORATS expand + ingest + D35 wire) | 18 | 28 | ORATS bulk delivery wall-clock; 5 coverage probes can run in parallel; rate-limited per-ticker pulls if any incremental top-up needed |
| M2 (L1-L6 + critical sizing bug + Board re-validation) | 15 | 22 | **Three-Opus Board re-validation scheduling** — wall-clock anchor |
| M3 (quant activation + first hypothesis + first paper trade) | 8 | 12 | None — quant self-generation runs in parallel |
| M4 (LOCK-044 two-pass + ratification) | 4 | 5 | None |
| **Total** | **50** | **75** | |

**Two wall-clock anchors that cannot compress:**
1. ORATS bulk delivery (operator-controlled; depends on vendor turnaround).
2. Three-Opus Board re-validation after M2.2 sizing fix (Board scheduling).

**EOD-only simplification trims ~5-10 days off the audit-reconciled upper bound** (vs 55-80 working days in the reconciliation memo) by eliminating live-endpoint integration work and streaming-state monitoring.

---

## 8. Tracking + artifacts (all in workspace + on Mac)

**Patched v2 governing memo:**
- `OptionsRR_BuildCampaign_RESCOPE_v2.md` (this file)

**Superseded (kept for history, not authoritative):**
- `OptionsRR_BuildCampaign_M0_M4_MassiveOnly.md` (equity-only original)
- `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md` (06-24 rescope addendum — pre-3-way-audit)

**Audit lane outputs:**
- `expert_audit_v2_synthesis.md` (5 Perplexity experts v2)
- `claude_code_audit_RESCOPE_ORATS.md` (code-grounded RED)
- `fugu_audit_RESCOPE_ORATS.md` (code + ORATS-skill-grounded RED)

**Reconciliation + tracking:**
- `OptionsRR_3Way_Reconciliation_RESCOPE_ORATS.md` (final reconciled findings)
- `OptionsRR_S14.5_StatusLog_Entry_DRAFT_2026-06-25.md` (status-log entry, M0.1 commit-ready)
- `OptionsRR_MasterPlan_Deltas_2026-06-25.md` (13 master-plan deltas)
- `OptionsRR_BuildCampaign_RESCOPE_v2.md` (this file)

**Context:**
- `OptionsRR_Checkpoint_2026-06-24.md`
- `OptionsRR_PivotLog_2026-06-24_INTRINIO_HALT.md`

---

## 9. Operator next steps

1. **Read this memo** (the one place all decisions + corrected reality live).
2. **Commit M0.1 batch** at terminal — see `OptionsRR_MasterPlan_Deltas_2026-06-25.md` commit-order recommendation §1.
3. **Sign off on this memo** — I draft the M0.2 / M0.3 / M0.4 Lead prompts.
4. **Pre-draft LOCK-042 advancement-gate carve-out text** as standalone workspace artifact (so M3.3 can reference it and LOCK-044 (g) inscribes verbatim).

---

*Memo locked at `ba6e973`. Subsequent commits will reference this memo by name. Agent drafts; operator commits at terminal.*
