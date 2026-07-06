# Strategy 005 · Lead-Strategy · VRP-IC-Index (Sleeve D, Triple-Stack)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Owner:** Lead-Strategy (Claude Code)
**Branch:** `feat/strategy-005-vrp-ic-index`
**Target:** `main`
**Source:** OptionsRR Research Memo v2.0 (Part 6, Rank #2)
**Capacity claim:** $4M (memo); Sharpe 1.2; 2-week build
**Sleeve:** D (Daily VRP iron condors)
**Confluence grade:** Triple-stack (L1 + L2 + L3); L4 deliberately absent (index-level dilution)
**Hard prereqs (final, post-renumber — all merged on main):**
- **LOCK-006** ratified (MarketState v1.x — regime label)
- **LOCK-017** ratified (≤5-feature primary-model cap + `config/feature_slots.yml` registry)
- **LOCK-018** ratified (advancement-gate module + DSR + 4-metric `check_promotion_eligibility` + trial-count tracker)
- **LOCK-019** ratified (TS-VRP indicator — atm_iv_30d / atm_iv_60d; iv_30d_smv / hv_30d)
- **LOCK-020** ratified (S-SKEW indicator — dlt25Iv30d − dlt75Iv30d)
- **LOCK-022** ratified (DISP indicator — Tier 3, sector-ETF dispersion)

Patch 4 (memo §4, Board D7 2026-05-24): the final `lock_dependencies` list is
`[LOCK-006, LOCK-017, LOCK-018, LOCK-019, LOCK-020, LOCK-022]`. LOCK-021
(S-FLOW-PERSIST) is deferred per Option C — no top-10 strategy hard-depends on
`nip` / `c_dpx`; revisit if/when UW infrastructure lands on main.

If any of those is not on main when you start, **STOP** — surface to user, do not proceed. The reason: this PR consumes the LOCK-018 advancement-gate module as a dependency (`from optionsr.promotion import check_promotion_eligibility, deflated_sharpe`). Building Strategy 005 against an unratified scaffold creates rework when the scaffold lands.

**Soft prereqs (submitted IN this PR, not pre-merged):**
- LOCK-013 VRP candidate ratification (`TS-VRP-Ratio`, `VRP-Adj`) — submit to Discovery Swarm on Day 1; ratification not required to open the PR, but required to promote past `paper`
- **LOCK-013 field-schema pre-flight (Day 1, BEFORE building):** run `pyarrow.parquet.read_schema()` on a SPY cores parquet to confirm `atmIv30d` and `atmIv60d` are explicit columns (not derived from `atmIvM1..M4`). If they are derived, add a derivation step to `signals.py` and document. This was flagged as an open question by the triage swarm.

**Note on numbering:** LOCK-015 was consumed by Phase 9 PR-Q.4 (MarketState v1.2.0 additive bump), so the promotion gate role is held by **LOCK-016**. Memo language saying "LOCK-015" refers to the same concept.

**Sleeve-level constraint:**
- **Sleeve D capacity ceiling = $4M total**, NOT a per-strategy ceiling. Strategy 005 occupies the full sleeve allocation. Strategy 012 (TS-VRP-Calendar, rank #7) shares the same D-sleeve liquidity pool and **cannot stack on top** of 005 until cross-sleeve net-Greek governance (Gap 7.6) ships. If 012 is built later, the two must time-share the $4M, not compound.

**NOT blocked by:**
- LOCK-010 S-SKEW (not used — single-index VRP, not dispersion)
- PR-Q.4b / PR-Q.4.1 (PR-Q.4.1 closed at `125f535`, native skew cols hydrated, no remaining gap)
- PR-Q.5 (this strategy reads ingest parquets directly, not via `HistoricalMarketStateProvider`)

**Standing rules (carry forward, all active):**
- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR
- Leave the ~50-file pre-existing formatter drift alone
- ORATS for options data; NEVER Polygon/ThetaData
- Don't modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Per-PR approval gate; user says "merge it" / "approved" / "merge PR #N"
- LOCK-008 indicator rate limit: 5 indicators/week (LOCK-013 submission consumes 2 of this week's allotment)

---

## 1. Why

Strategy 005 (VRP-IC-Index) is the **highest dollar-impact ship-ready strategy** in the Phase 9 v2 build queue: $4M capacity, 2-week build, Sharpe 1.2, no infra blockers. It harvests the **Variance Risk Premium** — the structural persistent gap between implied and subsequent realized vol on index ETFs (SPY / QQQ / IWM) — by selling premium via iron condors when forecast-adjusted VRP exceeds threshold, gated by L1 price oscillator state and L3 dealer-positioning signals.

VRP is an unhedgeable crash-risk premium (Bollerslev, Tauchen & Zhou 2009) and has shown no structural decay since 1996. Index-level vol selling is invisible to the market at $4M notional book size (SPY options trade $20–40B daily). The strategy needs only daily-bar resolution — no intraday IBKR plumbing, no 0DTE infrastructure.

PR-Q.4.1 (just closed at `125f535`) hydrated native `dlt25Iv30d` + `dlt75Iv30d` skew columns across the 23-ticker pilot but Strategy 005 doesn't even need those — it consumes `iv30d`, `orFcst20d`, `ivRank1y`, `atmIv30d`, `atmIv60d`, all already populated in `summaries` and `cores` parquets and verified via the Q.3-rerun (`8580c3e`).

This PR scaffolds the strategy package, wires confluence, runs purged-CPCV ship-rule validation, and promotes to paper trading (`current_paper` registry slot).

---

## 2. Scope

### 2.1 New strategy package

`src/optionsr/strategies/strategy_005_vrp_ic_index/`

```
strategy_005_vrp_ic_index/
├── __init__.py
├── spec.yaml                 # versioned spec, LOCK-016 grade=triple
├── signals.py                # L1/L2/L3 feature extractors
├── primary_model.py          # ≤5-feature rule-based (LOCK-014)
├── meta_labeler.py           # confluence-score consumer (LOCK-014)
├── sizing.py                 # fractional Kelly f = 0.25 * (2Φ(p) - 1)
├── execution.py              # iron condor leg construction (paper)
├── backtest.py               # purged-CPCV harness
└── README.md
```

### 2.2 New feature registry entries

Add to `src/optionsr/signals/feature_registry.yaml`:

```yaml
- name: iv30d_vrp_ratio
  category: L2
  source: derived
  formula: "summaries.iv30d / summaries.orFcst20d"
  unit: ratio
  description: "Forecast-adjusted VRP (LOCK-013 VRP-Adj candidate)"
  introduced_by: strategy_005
  lock_ref: LOCK-013

- name: ts_vrp_ratio
  category: L2
  source: derived
  formula: "cores.atmIv30d / cores.atmIv60d"
  unit: ratio
  description: "Term-structure VRP slope (LOCK-013 TS-VRP-Ratio candidate)"
  introduced_by: strategy_005
  lock_ref: LOCK-013

- name: tide_5d_abs
  category: L3
  source: derived
  formula: "abs(rolling_sum(S_NETP.net_premium, 5))"
  unit: usd
  description: "5-day absolute net-premium tide (rolling)"
  introduced_by: strategy_005
```

Both VRP entries are **gated by LOCK-013 ratification** — Strategy 005's `primary_model.py` MUST refuse to enter `current_paper` until LOCK-013 is ratified (see §5 gates).

### 2.3 LOCK-013 submission packet

Write `docs/locks/LOCK-013-vrp-candidates-submission.md` to be queued in the LOCK-008 Discovery Swarm. Packet must include:
- Field formulas (above)
- ORATS source confirmation (`summaries.iv30d`, `summaries.orFcst20d`, `cores.atmIv30d`, `cores.atmIv60d` — all verified populated post-Q.3-rerun)
- Hypothesis statement (forecast-adjusted VRP > 1.0 indicates above-average vol-selling EV)
- Initial t-stat target (≥ 2.5 on 252d sample)
- Submit-by date: **Day 1 of build** (consumes 2 of LOCK-008 5/week budget)

### 2.4 Spec.yaml fields (LOCK-016 contract)

```yaml
strategy_id: strategy_005_vrp_ic_index
version: 0.1.0
sleeve: D
confluence_grade: triple
universe:
  - SPY
  - QQQ
  - IWM
status: paper       # initial; promotion to current_paper requires LOCK-013 ratified + ship-rule passed
lock_refs:                       # Patch 4 (memo §4) — final list, post-renumber
  - LOCK-006                     # MarketState v1.x regime label
  - LOCK-017                     # ≤5-feature primary-model cap (was LOCK-014 in memo)
  - LOCK-018                     # confluence-grade advancement gate (was LOCK-015/016)
  - LOCK-019                     # TS-VRP indicator (was LOCK-013 in memo)
  - LOCK-020                     # S-SKEW indicator (Strategy 001/004 dep; sibling)
  - LOCK-022                     # DISP indicator (Tier 3 hold; sibling)
ship_rules:
  triple_stack:
    auc_min: 0.55                # was 0.56 in earlier draft; PDF pp.101-102 says 0.55
    dsr_min: 0.95
    path_ic_min: 0.04
    post_cost_sharpe_min: 1.0    # 4th metric per PDF check_promotion_eligibility
    min_history_days: 252
sizing:
  kelly_fraction: 0.25
  use_meta_labeler: true
regime_overrides:
  vix_pause_threshold: 30      # LOCK-006 — pause sleeve when VIX ≥ 30
```

---

## 3. Signal Definitions

### 3.1 L1 — Price (weight 0.30)

Reuse the 9 locked indicators from existing `src/optionsr/signals/indicators/` operating on **daily bars** for SPY / QQQ / IWM. The L1 gate is:

```
L1_pass = oscillator_state == NEUTRAL  # short-vol environment
```

No new L1 code. If `oscillator_state` is missing for the index, the L1 layer contributes 0 to the confluence score.

### 3.2 L2 — Vol Surface (weight 0.25)

Primary trade signal:

```
VRP-Adj = iv30d / orFcst20d
```

Entry filter: `VRP-Adj > 1.10` (Patch 3, Board D5: implied 10%+ over forecast) **and** `ivRank1y` is in the **[0.30, 0.80]** band (Patch 2, single canonical range — the prior `>= 0.40` line from the zip card is omitted as stale).

Secondary term-structure filter (Patch 7 — ORATS bible column names; per LOCK-019):

```
TS-VRP-Ratio = atm_iv_30d / atm_iv_60d
```

`TS-VRP-Ratio` must be in `[0.95, 1.10]` (flat-to-mild-backwardation acceptable; deep backwardation = upcoming vol spike = stand down).

### 3.3 L3 — Dealer / Flow (weight 0.30)

```
gex_net_sign         # from S-GEX (UW live)
tide_5d_abs          # rolling 5d sum of S-NETP net premium
```

L3 gate:
- `gex_net_sign == +1` (stable positive dealer GEX = mean-reversion regime → favorable to short-vol)
- `tide_5d_abs / spy_avg_daily_notional < 0.1` (tide-neutral; no strong directional pressure that would hurt theta)

If either L3 input is stale (>15 min for live), fall back to last-good snapshot for backtest; in live, halt the sleeve and log `S3_L3_STALE`.

### 3.4 L4 — Insiders (weight 0.15)

**Deliberately absent.** Memo §6.2 and audit_strategy_005.md confirm L4 is architecturally inappropriate for index-level vol harvesting (single-name insider signals dilute at the index aggregate). Confluence formula re-normalizes L1+L2+L3 to sum to 1.0 when L4 is excluded.

---

## 4. Primary Model (LOCK-014 compliant — ≤5 features)

`primary_model.py` is a **rule-based decision** (no LightGBM/XGBoost at this layer). LOCK-014 caps the primary model at 5 features. Strategy 005 uses exactly 5:

```python
PRIMARY_FEATURES = [
    "vrp_adj",                    # L2 primary
    "ts_vrp_ratio",               # L2 term-structure
    "ivrank1y",                   # L2 percentile context
    "gex_net_sign",               # L3 dealer positioning
    "oscillator_state",           # L1 price gate
]
```

Decision rule:

```python
def primary_decision(state: MarketState) -> Decision:
    if state.vrp_adj <= 1.10:                       # Patch 3 (Board D5) — was 1.05
        return Decision.NO_TRADE
    if not (0.30 <= state.ivrank1y <= 0.80):
        return Decision.NO_TRADE
    if not (0.95 <= state.ts_vrp_ratio <= 1.10):
        return Decision.NO_TRADE
    if state.gex_net_sign != 1:
        return Decision.NO_TRADE
    if state.oscillator_state != "NEUTRAL":
        return Decision.NO_TRADE
    return Decision.SELL_IRON_CONDOR
```

Meta-labeler (`meta_labeler.py`) consumes the **confluence score** (separate input, LOCK-014 compliant) plus the primary `Decision` and outputs `p` (probability of positive outcome) for the Kelly sizer. The confluence score is the L1+L2+L3 weighted-and-normalized sum and is **not** in `PRIMARY_FEATURES`.

---

## 5. Backtest & Ship-Rule Gates

### 5.1 Purged CPCV

Use the existing `src/optionsr/backtest/cpcv.py` harness (PR-P.1 vintage). Config:

- Universe: SPY, QQQ, IWM (3 tickers)
- Sample: 2016-05-01 → 2025-04-30 (matches PR-Q.4.1 backfill window)
- K-ahead: 5 (1-week holding for typical iron condor)
- N-blocks: 8
- N-test-blocks: 2
- Embargo: 10 trading days
- Random state: 42
- Min history days: 252

### 5.2 Ship-rule gates (LOCK-016 triple-stack row)

| Metric | Threshold | Source |
|--------|-----------|--------|
| AUC (meta-labeler) | ≥ 0.55 | LOCK-016 |
| DSR (Deflated Sharpe Ratio) | ≥ 0.95 | LOCK-016 |
| Path-IC (information coefficient) | ≥ 0.04 | LOCK-016 |
| Post-cost Sharpe | ≥ 1.0 | LOCK-016 |
| Min history | ≥ 252d | LOCK-016 |
| **+ LOCK-013 ratified** | true | this PR |

ALL FIVE gates must pass on CPCV out-of-fold metrics (4 ship metrics + LOCK-013 ratified). Aggregate to mean across folds; report per-fold metrics in `cpcv_results.parquet`. The `post_cost_sharpe` metric requires the costs.yaml fee schedule — use existing `src/optionsr/backtest/costs.py` if present; otherwise add a Reg-T-margin default (IB commission $0.65/contract + $0.02 SEC fee for index ETFs).

### 5.3 Pre-promotion script

`scripts/promote_strategy_005.py` (uses existing `scripts/promote.py` registry helper from LOCK-002). On gate pass, writes registry entry:

```yaml
current_paper:
  strategy_005_vrp_ic_index:
    version: 0.1.0
    promoted_at: <iso>
    lock_refs: [LOCK-013, LOCK-014, LOCK-016]
    gates:
      auc: <value>
      dsr: <value>
      path_ic: <value>
      post_cost_sharpe: <value>
      min_history_days: <value>
    cpcv_artifact: s3://optionsrr-models-569016464204/strategies/strategy_005_vrp_ic_index/v0.1.0/cpcv_results.parquet
    X-Promoted-By: promote_strategy_005.py
```

`X-Promoted-By` trailer must pass `registry_guard`.

---

## 6. Acceptance Tests

All three must pass on `bash tests/strategies/strategy_005/run_acceptance.sh`:

### Test 1 — Signal extraction reproducibility
SPY 2024-07-15 (post-Q.4.1 backfill date): compute `VRP-Adj`, `TS-VRP-Ratio`, `ivrank1y` from `summaries` + `cores` parquets. Re-compute against live ORATS for the same date. Assert relative diff < 1e-4 per field. (PR-Q.4.1 closed the methodology gap that caused PR-Q.4 stop-condition-3 override; this test confirms.)

### Test 2 — Primary model rule coverage
Run `primary_model.primary_decision` on the full pilot range (2016-05 → 2025-04) for SPY/QQQ/IWM. Assert:
- Decision count > 0 in at least 80% of monthly buckets (sleeve actually fires)
- No `NO_TRADE` reasons missing from `decision_audit.log` (every rejection has a recorded reason code)

### Test 3 — Ship-rule gate
Run purged CPCV. Assert AUC ≥ 0.55 AND DSR > 0.95 AND path-IC ≥ 0.04 AND post-cost Sharpe ≥ 1.0 across folds (mean). On failure, log per-gate values to `optionsr_logs/strategy_005/cpcv_fail_<timestamp>.md` and exit nonzero — do NOT advance. (Patch 5: AUC threshold corrected from 0.56 typo to 0.55 per memo pp. 101-102.)

---

## 7. Test Suite

Net new tests (target: ≥ 35 new test cases):

```
tests/strategies/strategy_005/
├── test_spec_yaml.py                       # spec parses, LOCK refs valid
├── test_primary_model_features_le_5.py     # LOCK-014 compliance
├── test_primary_model_decisions.py         # rule branches
├── test_meta_labeler_input_shape.py        # confluence score, no leakage
├── test_sizing_kelly.py                    # f = 0.25 * (2Φ(p) - 1)
├── test_backtest_cpcv_config.py            # config integrity
├── test_signal_iv30d_vrp_ratio.py          # ratio compute + edge cases
├── test_signal_ts_vrp_ratio.py             # ratio compute + backwardation
├── test_signal_tide_5d_abs.py              # 5d rolling, NaN handling
├── test_l3_stale_fallback.py               # live stale → halt; backtest → last-good
├── test_l4_excluded_renormalization.py     # L1+L2+L3 sum to 1 when L4 absent
├── test_post_cost_sharpe_gate.py           # 4th LOCK-016 metric, fee schedule applied
├── test_promote_strategy_005.py            # registry write + LOCK-013 gate
└── test_lock013_gate_blocks_promotion.py   # unratified LOCK-013 → promote rejects
```

Existing tests must continue to pass: `pytest -x` should be green at PR open and merge.

---

## 8. Build Sequence (suggested order)

| Day | Task |
|-----|------|
| 1 | Open branch, scaffold strategy package, **run pyarrow.parquet.read_schema on SPY cores parquet (LOCK-013 pre-flight)**, draft + submit LOCK-013 candidates packet |
| 1 | Add feature registry entries + 3 signal extractors + their tests |
| 2 | Primary model rule-based decision + tests (LOCK-014 ≤5-feature assertion) |
| 3 | Meta-labeler + Kelly sizer + tests |
| 4 | Execution layer — iron condor leg construction (paper mode only this PR) |
| 5–7 | Purged CPCV backtest harness, smoke run on SPY 2020-2024 subset |
| 8–9 | Full CPCV on 2016-05 → 2025-04, three universes; ship-rule gate evaluation |
| 10 | If pass: promote_strategy_005.py registry write; if fail: triage memo + re-tune within LOCK-014 |
| 11 | Acceptance tests + smoke + final CI run |
| 12 | Open PR, address review, MASTER_LOG row, merge |

**Day-1 deliverable that unblocks the rest:** LOCK-013 submission packet to Discovery Swarm. Rate-limit clears by end-of-week, so build can run in parallel.

---

## 9. CI Requirements

- `pytest -x` green
- `ruff check` clean on new files
- `mypy --strict` clean on `primary_model.py`, `signals.py`, `sizing.py`
- `lint-imports` contract: strategy package only imports from `optionsr.signals.*`, `optionsr.data.marketstate.*`, `optionsr.backtest.*` (NO direct ORATS client calls from strategy code)
- 9/9 required status checks green at merge

---

## 10. Out of Scope (explicitly NOT in this PR)

- Live IBKR execution wiring (paper only at promotion)
- Portfolio Margin optimization (memo gap 7.5; tracked separately)
- Cross-sleeve net-Greek governance (memo gap 7.6)
- Historical `HistoricalMarketStateProvider` integration — Strategy 005 reads ingest parquets directly; PR-Q.5 will optionally refactor strategies onto MarketState v1.2.0 after their initial ship
- LOCK-009 (DISP), LOCK-010 (S-SKEW), LOCK-011 (S-FLOW-PERSIST) — not used by Strategy 005
- Re-tuning if first CPCV pass marginally fails — if narrow miss (within 5% of any gate), open follow-up PR `strategy_005.tune.1` with LOCK-014-pinned retune; do NOT promote on a marginal pass

---

## 11. Override Disclosure Protocol

If during build you encounter a constraint that requires deviating from this prompt:

1. **Stop**. Do not silently proceed.
2. Document the override in `docs/strategy_005_overrides.md` with: deviation, rationale, blast radius, LOCK refs touched.
3. Tag commit with `Override-Disclosed: <ref>` trailer (separate from `X-Promoted-By`).
4. Surface in PR description under "Disclosed Overrides" heading.

Examples of override-worthy events:
- A feature in `PRIMARY_FEATURES` turns out to be 100% NaN on the pilot window → must drop and document, but cannot exceed 5 total
- LOCK-013 rejection by Discovery Swarm → halt promotion; strategy stays at `paper` grade until LOCK-013 re-submitted
- `vrp_adj` distribution is bimodal in a way that breaks the single `> 1.05` threshold → may add a regime-conditional threshold IFF total features still ≤ 5

---

## 12. PR Description Template

```
## Strategy 005 — VRP-IC-Index v0.1.0

**Sleeve:** D (Daily VRP iron condors)
**Confluence grade:** Triple-stack
**Universe:** SPY, QQQ, IWM
**LOCK refs:** LOCK-013, LOCK-014, LOCK-016

### Build summary
- LOCK-013 submission status: <queued / ratified / pending Discovery Swarm>
- Primary model: <N> features (LOCK-014 cap: 5)
- CPCV folds: 8 / 2-test / embargo 10
- Window: 2016-05 → 2025-04

### Gates
| Gate | Threshold | Value | Status |
|---|---|---|---|
| AUC | ≥ 0.55 | <v> | <pass/fail> |
| DSR | ≥ 0.95 | <v> | <pass/fail> |
| Path-IC | ≥ 0.04 | <v> | <pass/fail> |
| Post-cost Sharpe | ≥ 1.0 | <v> | <pass/fail> |
| Min history | 252d | <v> | <pass/fail> |
| LOCK-013 ratified | true | <v> | <pass/fail> |

### Disclosed overrides
<none / list>

### Tests
- pytest: <count> new, all pass
- CI: 9/9 green
```

---

## 13. Merge Trailer

Squash commit message MUST include the body `feat(strategy-005): VRP-IC-Index v0.1.0 — sleeve D triple-stack` and the `X-Promoted-By: promote_strategy_005.py` trailer if the promotion script ran successfully. Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.

---

## 14. Post-merge MASTER_LOG row

After merge, append to `optionsr_logs/MASTER_LOG.md` (pipe-delimited, single-line, matching rows 937–944 format):

```
| YYYY-MM-DD | Strategy-005 | <squash-sha> | feat(strategy-005): VRP-IC-Index v0.1.0 sleeve D triple-stack — <build summary, gate metrics, registry slot, capacity claim, LOCK refs, PR #N> |
```

Commit + push directly to main (OOB-style doc commit per project convention — see `125f535` PR-Q.4.1 MASTER_LOG row, `68fcc88` PR-Q.4 row).

---

## 15. Recap — Why this strategy, why now

- **Highest dollar-impact ship-ready strategy in queue:** $4M capacity at Reg-T (1.5× under PM).
- **All prereqs hydrated:** PR-Q.4.1 closed the only outstanding methodology gap; native skew columns are present (Strategy 005 doesn't even need them but they're there for sibling strategies).
- **No infra blockers:** runs on ingest parquets directly, doesn't need PR-Q.5 historical provider.
- **2-week timeline credible per audit:** see `audit_strategy_005.md` § "Build Timeline Realism".
- **VRP edge is structural:** unhedgeable crash-risk premium; no decay since 1996 per memo §1.1.
- **Triple-stack is the correct grade:** L4 absence is architecturally right for index-level vol.

Submit LOCK-013 Day 1. Ship the rest in the next two weeks. Let's go.
