# Phase 9 v2 Plan — PR-Q Chain

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Drafted:** 2026-05-21
**Owner:** Lead-AI (orchestration), Charles (approvals + OOB execution)
**Supersedes:** Phase 9 v1 plan (PR-P.1 through P.2.3.b)
**Anchored to:** LOCK-009 v2, LOCK-010 (pending amendment v2), LOCK-012 (carve-out PROPOSED LOCK-014)

---

## 0. Phase 9 v2 goal

Land **Sleeve A v0.1.0** on a clean, principled data foundation:
- Universe v2 (~143 tickers, 13 ORATS sources, ~25 Massive indices, daily timeframe)
- Regime HMM retrained on extended feature set (MODEL v0.2.0 / NODE v0.2.0)
- All ingest scripts under sole-writer + LOCK-012 (+ carve-out) discipline
- Feature cards extended to cover new sources; lint passes

---

## 1. PR chain overview

| # | PR | Owner | Type | Depends on | Output |
|---|---|---|---|---|---|
| Q.1 | Extend `backfill_orats.py` to 13 sources | Lead-Infra | Code | LOCK-009 v2 merged | Script + tests |
| Q.2 | New `backfill_massive.py` (indices + equities) | Lead-Infra | Code | Q.1 merged | Script + tests + LOCK-014 |
| Q.3 | Execute v2 backfill (OOB, 15-25 hr) | Charles | Run | Q.1 + Q.2 merged | S3 populated + integrity report |
| Q.4 | MarketState v1.2.0 schema bump | Lead-Platform | Code + lock | Q.3 verified | Schema + LOCK-010 amendment v2 |
| Q.5 | Regime MODEL v0.2.0 (retrain HMM) | Lead-C | Model | Q.4 merged | Trained model + eval report |
| Q.6 | Regime NODE v0.2.0 (wire new model) | Lead-Runtime | Code | Q.5 merged | Updated pipeline node |
| Q.7 | MarketState real-feed wiring | Lead-Runtime | Code | Q.6 merged | Stub feeds → real Massive |
| — | Sleeve A v0.1.0 lift | Lead-AI | Tag + release | Q.7 merged | Phase 9 closed |

---

## 2. Pre-flight (done before Q.1 opens)

- [x] LOCK-009 v2 drafted (`optionsr_logs/decisions/LOCK-009-v2.md`)
- [x] `config/universe_v2.yaml` drafted
- [x] Pre-nuke snapshot saved (79 v1 tickers)
- [x] `optionsrr-orats-569016464204` bucket nuked (Charles, Terminal)
- [ ] Charles merges LOCK-009 v2 + universe_v2.yaml to main (single commit, no co-author trailers)
- [ ] Charles tags `pre-phase9v2` on main HEAD for rollback anchor

---

## 3. PR-Q.1 — Extend backfill_orats.py to 13 sources

**Owner:** Lead-Infra
**Branch:** `feat/PR-Q.1-orats-13-sources`
**Estimated LOC:** ~400-600 added (incl. tests)

### Scope (in)
- Read `config/universe_v2.yaml` → enumerate ~143 tickers (all tiers)
- Add 8 new ORATS source pullers: `monies/implied`, `monies/forecast`, `summaries`, `hvs`, `ivrank`, `divs`, `earnings`, `splits`
- Keep existing 3: `cores`, `strikes`, `dailies`
- Stub-out `gex_real` + `vix_slope` paths (writers come from Lead-C, not this PR — script must not error on absence)
- Idempotent writes: `s3://optionsrr-orats-569016464204/historical/{ticker}/{source}/yyyy=YYYY/mm=MM/...`
- Per-(ticker, source, date) integrity manifest written alongside data files
- Retry + rate-limit handling per ORATS API guidance
- `--dry-run` flag prints S3 keys without writing
- `--ticker SPY` and `--source strikes` filters for spot testing
- Unit tests: schema validation per source, manifest write, dry-run path
- Integration test: 1 ticker × 1 day × 13 sources against ORATS sandbox or real API with `--limit 1`

### Scope (out)
- Massive equity OHLCV ingestion (deferred to Q.2)
- Index ingestion (deferred to Q.2)
- `gex_real` + `vix_slope` derivation logic (Lead-C, separate PR after Q.3)
- Backfill execution itself (Q.3)

### Acceptance criteria
- [ ] `pytest tests/test_backfill_orats.py` green
- [ ] `python scripts/backfill_orats.py --dry-run --ticker SPY` lists all 13 source paths
- [ ] `python scripts/backfill_orats.py --ticker SPY --source strikes --limit 1` writes 1 day of strikes + manifest, idempotent on re-run
- [ ] No `co-authored-by` trailers, no `🤖 Generated with Claude Code` in commit messages
- [ ] PR description references LOCK-009 v2 + LOCK-012

### Risks
- ORATS rate limits during sandbox testing — mitigate with `--limit` flag
- Manifest schema collision with v1 partial backfill — N/A since bucket nuked

---

## 4. PR-Q.2 — backfill_massive.py (indices + equities)

**Owner:** Lead-Infra
**Branch:** `feat/PR-Q.2-massive-backfill`
**Estimated LOC:** ~500-800 added (incl. tests + LOCK-014)
**Depends on:** Q.1 merged (reuses universe_v2.yaml reader, manifest pattern)

### Scope (in)
- New `scripts/backfill_massive.py` — sole writer for `s3://optionsrr-data-569016464204/historical/massive/...`
- Indices: ~25 across 3 tiers per LOCK-009 v2 §5
- Equities: ~143 tickers × daily OHLCV (NOT ticks/quotes — explicit user constraint)
- Storage:
  - Indices: `historical/massive/indices/{^TICKER}/yyyy=YYYY/mm=MM/...`
  - Equities: `historical/massive/equities/{TICKER}/yyyy=YYYY/mm=MM/...`
- Per-day integrity manifests
- `--dry-run`, `--ticker`, `--asset-class (indices|equities)` filters
- Use Massive REST endpoints per skill reference (`massive-api` user skill)
- LOCK-014 draft: vendor-prefix carve-out under LOCK-012

### Scope (out)
- ORATS sources (Q.1)
- Intraday timeframe (deferred to v3)
- Massive WebSocket / streaming (out of scope for v2 backfill)

### Acceptance criteria
- [ ] `pytest tests/test_backfill_massive.py` green
- [ ] `python scripts/backfill_massive.py --dry-run --asset-class indices` lists all 25 index paths
- [ ] `python scripts/backfill_massive.py --asset-class indices --ticker ^VIX --limit 1` writes 1 day idempotent
- [ ] `optionsr_logs/decisions/LOCK-014.md` drafted in same PR
- [ ] PR description references LOCK-009 v2 + LOCK-012 + LOCK-014 (proposed)

### Risks
- Massive index ticker symbol conventions (^SPX vs $SPX vs .SPX) — verify against skill ref + lock chosen convention in LOCK-014
- Coexistence with existing `historical/SPY/` + `historical/VIX/` regime data — mitigated by `historical/massive/...` prefix (no collision)

---

## 5. PR-Q.3 — Execute v2 backfill (OOB)

**Owner:** Charles
**Type:** Run-only PR (no code changes); PR captures run logs + integrity reports
**Depends on:** Q.1 + Q.2 merged
**Wall-clock:** 15-25 hr (ORATS) + ~5 min (Massive)

### Procedure
1. Verify `optionsrr-orats-569016464204` is empty (post-nuke verification)
2. Verify versioning re-enabled on both target buckets
3. Run `python scripts/backfill_orats.py --years 10` (full universe, 13 sources) — recommend `tmux` / `nohup` session
4. Concurrently or after: `python scripts/backfill_massive.py --asset-class indices --years 10` and `--asset-class equities --years 10`
5. On completion, run integrity audit script (Lead-Infra to provide a one-shot reporter in Q.1/Q.2):
   - Per-ticker per-source object count
   - Date-range coverage
   - Manifest checksum verification
6. Save integrity reports to `optionsr_logs/snapshots/v2_backfill_integrity_<timestamp>.json`
7. Open PR-Q.3 with logs + integrity report attached; merge once Lead-AI verifies green

### Acceptance criteria
- [ ] All 143 tickers × 13 ORATS sources × ~10 yr present (allowing per-source historical depth variance)
- [ ] All 25 indices × ~10 yr present
- [ ] All 143 equities daily OHLCV × ~10 yr present
- [ ] Integrity report shows < 1% missing-date rate per (ticker, source) — investigate any outliers > 5%
- [ ] No object-version explosion (versioning enabled but each path written once)

---

## 6. PR-Q.4 — MarketState v1.2.0 schema bump

**Owner:** Lead-Platform
**Branch:** `feat/PR-Q.4-marketstate-v1.2.0`
**Depends on:** Q.3 verified

### Scope (in)
- Bump `optionsrr/schemas/market_state.py` to v1.2.0
- Add new fields: ^VIX9D, ^VIX3M, ^VIX6M, ^SKEW, ^MOVE, ^TNX-^IRX spread, sector rotation proxies (XLK/XLP ratio, etc.)
- Backward-compat: v1.1.0 readers must fail loud (no silent coerce) — semver major-minor bump justified by additive but non-trivial
- LOCK-010 amendment v2: drafted in `optionsr_logs/decisions/LOCK-010-amendment-v2.md`
- Migration notes for downstream consumers
- Schema unit tests

### Acceptance criteria
- [ ] `pytest tests/test_market_state_schema.py` green
- [ ] Old MODEL v0.1.0 + NODE v0.1.0 explicitly marked deprecated (not deleted, kept for rollback)
- [ ] LOCK-010 amendment merged in same PR

---

## 7. PR-Q.5 — Regime MODEL v0.2.0 (retrain)

**Owner:** Lead-C
**Branch:** `feat/PR-Q.5-regime-model-v0.2.0`
**Depends on:** Q.4 merged

### Scope (in)
- Retrain Regime HMM on MarketState v1.2.0 feature set
- Use full 10-yr Massive index history as training input
- Hyperparam search via purged k-fold + CPCV (AFML Ch. 7 / Ch. 12)
- PBO report (Ch. 11)
- Model artifact saved to `s3://optionsrr-models-569016464204/regime/v0.2.0/...`
- Eval report: regime classification accuracy, regime transition matrix, in-sample vs OOS performance
- `gex_real` + `vix_slope` derivation modules (read from ORATS bucket, write back to ORATS bucket per LOCK-009 v2 §4)

### Acceptance criteria
- [ ] Eval report attached to PR — OOS regime accuracy ≥ v0.1.0 baseline
- [ ] PBO ≤ 0.4 (per AFML Ch. 11 guidance)
- [ ] Model artifact reproducible from training script + seed
- [ ] Supersedes PR-P.1 (close P.1 as superseded)

---

## 8. PR-Q.6 — Regime NODE v0.2.0

**Owner:** Lead-Runtime
**Branch:** `feat/PR-Q.6-regime-node-v0.2.0`
**Depends on:** Q.5 merged

### Scope (in)
- Wire MODEL v0.2.0 into pipeline node
- Read MarketState v1.2.0 fields
- Backward-compat shim: NODE v0.2.0 can read MODEL v0.1.0 (degraded mode) for rollback
- Supersedes PR-P.2

### Acceptance criteria
- [ ] Integration test: NODE v0.2.0 + MODEL v0.2.0 + MarketState v1.2.0 happy path
- [ ] Integration test: NODE v0.2.0 + MODEL v0.1.0 (rollback path)
- [ ] Pipeline DAG updated

---

## 9. PR-Q.7 — MarketState real-feed wiring

**Owner:** Lead-Runtime
**Branch:** `feat/PR-Q.7-marketstate-real-feeds`
**Depends on:** Q.6 merged
**Subsumes:** P.2.3.b (close as superseded)

### Scope (in)
- Replace stub MarketState feeds with real Massive feeds
- Read from `s3://optionsrr-data-569016464204/historical/massive/...`
- Real-time path: prep for future Massive WebSocket (stubbed; daily batch only for v2)

### Acceptance criteria
- [ ] End-to-end integration test: real Massive data → MarketState v1.2.0 → NODE v0.2.0 → regime classification output
- [ ] No stub feeds remain in pipeline code

---

## 10. Sleeve A v0.1.0 lift

**Owner:** Lead-AI
**Depends on:** Q.7 merged

- Tag `phase9-sleeveA-v0.1.0` on main
- MASTER_LOG entry
- Memory update
- Close Phase 9 v2

---

## 11. Standing rules (this chain)

- **No** `Co-Authored-By: Claude` trailers
- **No** `🤖 Generated with Claude Code` markers
- **Per-PR approval pattern:** Charles says "merge it" / "approved" / "yes" before each merge
- **Sole-writer discipline:** `scripts/backfill_orats.py` is the only writer to `optionsrr-orats-...`; `scripts/backfill_massive.py` is the only writer to `historical/massive/...`
- **Formatter drift:** leave ~50-file pre-existing formatter drift alone — do not include reformatting in Q-chain PRs
- **Dark-pool:** dropped from LOCK-006, do not reintroduce
- **Polygon / ThetaData:** never use — ORATS + Massive + Unusual Whales + IBKR (`ib_async`, never `ib_insync`) only
- **AWS:** Charles runs AWS commands in real Terminal (sandbox protects `~/.aws/`)

---

**Signed:** Lead-AI
**Drafted:** 2026-05-21
