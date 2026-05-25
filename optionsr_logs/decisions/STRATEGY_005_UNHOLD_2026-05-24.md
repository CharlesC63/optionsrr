# STRATEGY_005_UNHOLD_2026-05-24 — VRP-IC-Index un-hold + drift closeout

**Status:** Ratified (un-hold)
**Date:** 2026-05-24
**Source:** `optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §4 (Board-approved 2026-05-24 09:07 EDT, D1-D7)
**Type:** Strategy card un-hold + 8-patch drift closeout (NOT a numbered LOCK)
**Branch:** `feat/strategy-005-unhold`
**Phase 9 v2 campaign:** 9 of 9 (closeout PR — 100% complete)

## §1 Scope

Un-hold Strategy 005 (VRP-IC-Index — Sleeve D, triple-stack, $4M
capacity, Rank #2) by importing the zip card to
`feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` with all
eight memo §4 drift patches applied at import time, and by applying
line-targeted patches to the existing on-hold handoff prompt
`optionsr_logs/handoffs/Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md`.

The strategy was placed on hold during the Phase 9 v2 audit because
three artifacts disagreed: the zip card, the on-hold handoff prompt, and
the Board-locked memo §LOCK-009..015 contracts (now re-stamped as repo
LOCK-016 through LOCK-022). This unhold reconciles all three to the
final post-renumber state.

**No new strategy logic.** This is a reconciliation pass only — no
indicator code, no signal extractors, no backtest scaffolding. Those
land in subsequent strategy build PRs.

## §2 Card location & provenance

- **Card path:** `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`
- **Source:** zip card at `/home/user/workspace/feature_registry/feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (per handoff §4 "selective per memo §5 Option C — copy fields verbatim except the 8 patched values"). The zip path was not accessible from this repo branch; the final state was constructed from the on-hold prompt's `spec.yaml` block plus the eight patches applied.
- **Hash-pinned in:** `optionsr_logs/decisions/lock_manifest.txt`

## §3 The eight drift patches (memo §4) — evidence trail

### P1 — `bar_resolution: daily` (LOCK-009-v2 §1)

- **Where applied:** card `path_ic_config.bar_resolution: daily`.
- **What changed:** the zip card's `bar_resolution: 5min` was a phantom carryover from an earlier intraday-bar draft. Path-IC is computed on daily bars across the constituent panel per LOCK-009-v2 §1.
- **Status on prompt:** no stale `bar_resolution` reference in the on-hold prompt; card-only.

### P2 — `ivRank1y` single canonical band `[0.30, 0.80]`

- **Where applied:** card `signal_formula.entry_filters.ivRank1y_band: [0.30, 0.80]` and `signal_formula.equations.iv_rank_band_check`.
- **What changed:** the zip card line 17 `ivRank1y ≥ 0.40` was a stale stricter override from an earlier eq-spec draft that contradicted the `[0.30, 0.80]` band used elsewhere. **Deleted at import.** The on-hold prompt L2 text was updated to cite the band explicitly and to note the `≥ 0.40` line is omitted.

### P3 — `iv30d_ratio_min: 1.10` (Board D5)

- **Where applied:** card `signal_formula.entry_filters.iv30d_ratio_min: 1.10`; on-hold prompt L2 entry filter text and `primary_decision` body both updated from `1.05` to `1.10`.
- **What changed:** the card's tighter `1.10` is the locked value per Bollerslev/AFML §18 calibration on the pilot universe. The prompt's looser `1.05` was stale.

### P4 — `lock_dependencies` final list

- **Where applied:** card `lock_dependencies` block; on-hold prompt "Hard prereqs" section and `spec.yaml lock_refs` block both updated.
- **Final list:** `[LOCK-006, LOCK-017, LOCK-018, LOCK-019, LOCK-020, LOCK-022]`.
- **LOCK-021 excluded.** Rationale: per Option C, no top-10 strategy hard-depends on `nip` / `c_dpx`; revisit if/when Unusual Whales infrastructure lands on main and the LOCK-ORATS-AUDIT §7 follow-up UW audit completes.

### P5 — `AUC ≥ 0.55` (memo pp. 101-102)

- **Where applied:** on-hold prompt Test 3 line (was `AUC ≥ 0.56`).
- **What changed:** one-char typo fix. The card and LOCK-018 (`config/ship_rule.yaml`) both use `0.55` as the meta-label advancement-gate floor; the prompt's `0.56` was a typo. The Test 3 limb also gained the post-cost-Sharpe ≥ 1.0 check that LOCK-018 has always required.

### P6 — DROP `position_sizing.confluence_weights` (Board D6)

- **Where applied:** card `position_sizing` block has NO `confluence_weights` sub-block; explicit `confluence_grade: binary` line locks-out future weight-map regressions.
- **What changed:** the reconciliation memo treats confluence grade as **binary** (hit / miss against the binary trigger panel), not as a weighted-sum score. Carrying `confluence_weights` invited silent weighting drift.

### P7 — ORATS field-naming reconciliation against `tests/data/orats_schema.md`

- **Where applied:** card uses raw camelCase for `summaries` columns (`dlt25Iv30d`, `dlt75Iv30d`, `ivRank1y`) per the `_SUMMARIES` / `_IVRANK` persisted schemas, and snake_case for cores/derived columns (`atm_iv_30d`, `atm_iv_60d`, `iv_30d_smv`, `hv_30d`) per `_CORES` / `_HVS`. On-hold prompt L2 secondary filter formula updated from `atmIv30d / atmIv60d` to `atm_iv_30d / atm_iv_60d`.
- **Source of truth:** `tests/data/orats_schema.md` from `ORATS_AUDIT_2026-05-24` (PR #73 squash `2f006d2`).
- **Drift-gate:** the universal `tests/test_orats_schema_drift.py` (PR #73) enforces this convention going forward.

### P8 — LOCK-016 visual-only linter on `meta_label_features`

- **Where applied:** card `meta_label_features` list (10 entries).
- **Linter result:** all 15 card features (5 `primary_features` + 10 `meta_label_features`) pass `src/optionsr/features/registry.py::_lock_016_lint()`. Zero failures.
- **Pre-emptive substitution per memo §4 flag:** the zip card's `squeeze_ultra.squeeze_type` (categorical chart-construct classifier; memo flagged as likely visual-only) was replaced with a binary numeric `squeeze_on`. `hi_lo_pro__stoch_full_14` was retained — the LOCK-016 linter does not match it (no banned substring/prefix); per the handoff §P8 wording "the linter is the gate, not human judgment."

Verification command:

```bash
.venv/bin/python -c "
import sys, yaml
sys.path.insert(0, 'src')
from optionsr.features.registry import _lock_016_lint
card = yaml.safe_load(open('feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml'))
for f in list(card['meta_label_features']) + list(card['primary_features']):
    _lock_016_lint(f)
print('all features lint-clean')
"
# all features lint-clean
```

## §4 Final `lock_dependencies` list (verbatim)

```yaml
lock_dependencies:
  - LOCK-006   # MarketState v1.x — regime label
  - LOCK-017   # ≤5-feature primary-model cap
  - LOCK-018   # confluence-grade advancement gate
  - LOCK-019   # TS-VRP indicator
  - LOCK-020   # S-SKEW indicator
  - LOCK-022   # DISP indicator
```

LOCK-021 (S-FLOW-PERSIST) explicitly excluded; rationale in §3 P4.

## §5 LOCK-016 linter outcome

| Feature | Slot | Linter | Notes |
|---|---|---|---|
| `vrp_adj` | primary | clean | LOCK-019 — `iv_30d_smv / hv_30d` |
| `ts_vrp_ratio` | primary | clean | LOCK-019 — `atm_iv_30d / atm_iv_60d` |
| `ivRank1y` | primary | clean | raw ORATS column (camelCase preserved per bible) |
| `gex_net_sign` | primary | clean | L3 dealer positioning |
| `oscillator_state` | primary | clean | L1 price gate |
| `ema_fib_stack__bull_aligned` | meta | clean | L1 alignment flag |
| `b3_ensemble__ensemble_score` | meta | clean | L1 composite |
| `squeeze_on` | meta | clean | **replaced from** `squeeze_ultra.squeeze_type` (memo §4 flag) |
| `hi_lo_pro__stoch_full_14` | meta | clean | numeric stochastic; linter has no banned-substring match |
| `momentum_continuation__score` | meta | clean | composite numeric |
| `quant_pivots__pivot_state` | meta | clean | pivot regime numeric |
| `ready_aim_fire__signal` | meta | clean | composite numeric |
| `reversal_signals__score` | meta | clean | composite numeric |
| `ten_x_bars__signal` | meta | clean | composite numeric |
| `dlt25Iv30d` | meta | clean | raw ORATS summaries column |

**One substitution** (`squeeze_ultra.squeeze_type` → `squeeze_on`), zero
removals. All 15 features clear the LOCK-016 gate.

## §6 Tests & gate verification

```bash
.venv/bin/python -m pytest tests/features/test_lock_016_linter.py -v
.venv/bin/python -m pytest tests/strategies/test_lock_017_validator.py -v
.venv/bin/python -m pytest tests/test_orats_schema_drift.py -v
```

- LOCK-016 visual-only linter — **21/21 PASS** (existing test suite)
- LOCK-017 ≤5-feature cap validator — **13/13 PASS** (existing test suite; `config/feature_slots.yml` Strategy 005 entry already at `slot_count: 5`/`at_cap: true`)
- Universal ORATS schema-drift gate — **3/3 PASS**
- Full `tests/indicators/` — **150 pass + 7 skip** (unchanged)

## §7 Deferred follow-ups

- **LOCK-021 (S-FLOW-PERSIST):** deferred per Option C until a separate UW endpoint audit completes (mirror of PR #73's ORATS audit). Strategy 005's primary model does NOT consume `nip` / `c_dpx`; the L3 layer uses `gex_net_sign` from S-GEX. If a future revision wires the persistence-flow score, that's a follow-up PR.
- **VRP-Adj numerator name reconciliation downstream:** the on-hold prompt §3.2 still references `iv30d` / `orFcst20d` in narrative form. Per the LOCK-019 schema resolution (PR #72), the canonical persisted form is `iv_30d_smv / hv_30d` (the memo's `orFcst20d` is PHANTOM; `hv_30d` is the spec-corrected denominator). Future signal-extractor implementation will use the persisted snake_case names; this card already uses them in `signal_formula.equations.vrp_adj`.
- **Strategy build PR:** un-hold ratifies the card; the actual signal extractors, primary-model decision rule, meta-labeler, sizer, execution scaffolding, and purged-CPCV harness ship in a separate `feat/strategy-005-build` PR.

## §8 Campaign closeout

```
Phase 9 v2 campaign:  9 of 9   100%

DONE:
  LOCK-016 (§LOCK-012 visual demote)        PR #68 squash 2383789
  LOCK-017 (§LOCK-014 ≤5-feat cap)          PR #69 squash 318676b
  LOCK-018 (§LOCK-015 advancement gate)     PR #70 squash 6531ef1
  LOCK-019 (§LOCK-013 TS-VRP)               PR #71 squash d77302c
  LOCK-019 schema resolution                 PR #72 squash e02455f
  ORATS-AUDIT (schema bible + drift gate)   PR #73 squash 2f006d2
  LOCK-020 (§LOCK-010 S-SKEW)               PR #74 squash 60ead32
  LOCK-022 (§LOCK-009 DISP, Tier 3)         PR #75 squash 5492b64
  Strategy 005 un-hold (8 drift patches)    THIS PR

DEFERRED (Option C):
  LOCK-021 (§LOCK-011 S-FLOW-PERSIST)       STOP-gate documented in
                                            ORATS_AUDIT §4 — UW audit needed
```

## §9 Sign-off

- Auditor: Charles Lyding (Board D1-D7 approval 2026-05-24 09:07 EDT)
- Tester:  Lead-Platform (LOCK-016/017 + ORATS drift gate green; card lint-clean)
- Risk:    Charles Lyding (Strategy 005 advancement to `current_paper`
  still gated on LOCK-018 four-metric ship rule; this PR only unblocks
  the card)

— end STRATEGY_005_UNHOLD_2026-05-24 —
