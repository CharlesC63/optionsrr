# HOLD — Do NOT run these prompts yet

**Date:** 2026-05-24
**Status:** ON HOLD pending reconciliation
**Affected files:**
- `PR-LOCK-016_Lead_prompt.md` (30,043 bytes)
- `Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md` (20,419 bytes)

**OK to run (path c):**
- `PR-LOCK-012_Lead_prompt.md` ✅
- `PR-LOCK-014_Lead_prompt.md` ✅

---

## Why these two are on hold

On 2026-05-24 08:00 EDT, Charles delivered two new artifacts:
1. `OptionsRR_Strategy_Research_v2.0-3.pdf` (145pp, MD5 `365c268e…`) — supersedes v2.0
2. `OptionsRR_feature_registry.zip` — formal v1.0.0 registry (30 strategies, 13+DISP sleeves,
   8 signal sleeves, 9 indicators, schemas, ship_rule, confluence_grades)

Both the prompts above were drafted before these artifacts existed. The new artifacts create
**three conflicts** that must be resolved before they can run.

---

## Conflict 1: LOCK-015 numbering collision

| Source | "LOCK-015" means |
|---|---|
| Repo commit `68fcc88` (merged) | MarketState v1.2.0 historical provider |
| `OptionsRR_Strategy_Research_v2.0-3.pdf` pp 139-145 | Confluence-Grade Promotion Gate |
| `feature_registry/ship_rule.yaml` | Promotion gate (matches PDF) |
| `feature_registry/confluence_grades.yaml` | Promotion gate (matches PDF) |
| `PR-LOCK-016_Lead_prompt.md` (this file) | Promotion gate, renamed to LOCK-016 to avoid collision |

The renumbering in `PR-LOCK-016_Lead_prompt.md` was the correct workaround given that
LOCK-015 was already on main. But the **registry uses LOCK-015 for the promotion gate**,
which means merging LOCK-016 as drafted would put the repo permanently out of sync with
the registry.

**Decision required from Charles / Board:**
- (a) Renumber the merged MarketState commit reference (touches history — not recommended)
- (b) Re-letter the promotion gate to LOCK-016 in the registry too (regenerate `ship_rule.yaml`
  and `confluence_grades.yaml`)
- (c) Split into LOCK-015a (MarketState — already merged) and LOCK-015b (Promotion Gate — new)
- (d) Some other resolution

---

## Conflict 2: Ship-rule threshold disagreement

| Metric | `PR-LOCK-016_Lead_prompt.md` | v2.0-3 memo §LOCK-015 | `ship_rule.yaml` | `confluence_grades.yaml` |
|---|---|---|---|---|
| AUC min | 0.55 | 0.55 | 0.55 | 0.55 |
| Path-IC min | 0.04 | 0.04 | **0.05** | **0.05** |
| DSR min | **0.95** | **0.95** | **0.80** | **0.80** |
| Post-cost Sharpe min | ≥1.0 | ≥1.0 | (absent) | (absent) |

The registry uses **looser** thresholds (path-IC 0.05 stricter actually; DSR 0.80 looser) than
the memo. The PDF is more authoritative because the registry's README cites it as the source.
The promotion gate prompt should use memo values, but the registry files have to be regenerated
to match.

---

## Conflict 3: Strategy 005 feature card vs. kickoff prompt

`feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`:

```yaml
signal_formula:
  equations:
    - R = iv30d / orFcst20d ≥ 1.10 AND ivRank1y ≥ 0.40   # ← 0.40
  thresholds:
    iv30d_ratio_min: 1.10
    iv_rank_min: 0.30                                     # ← 0.30 (contradicts equation)
path_ic_config:
  triple_barrier:
    pt: 1.25
    sl: 1.0
    vert: 20
  bar_resolution: 5min                                    # ← 5min, not daily
position_sizing:
  confluence_weights:
    w_L1: 0.30
    w_L2: 0.45                                            # ← overrides default 0.25
    w_L3: 0.25
    w_L4: 0.00
lock_dependencies:
  - LOCK-006
  - LOCK-014
  - LOCK-015                                              # ← NOT LOCK-013 (TS-VRP)
expected_sharpe:
  basis: "Binding ship-rule constraint: DSR > 0.95"       # ← matches memo, NOT registry
```

The kickoff prompt I wrote assumed:
- `iv_rank_min: 0.30` (matches threshold, contradicts equation in card)
- `bar_resolution: daily` (registry says **5min**)
- Default confluence weights (registry says **strategy-specific override 0.30/0.45/0.25/0.00**)
- `LOCK-013` schema pre-flight (registry says **LOCK-006 + LOCK-014 + LOCK-015**)

Each of these is a substantive change to the build. The card itself also has an internal
contradiction (`iv_rank_min: 0.30` in thresholds vs `ivRank1y ≥ 0.40` in equations).

---

## Recommended next steps

1. **Run LOCK-012 (this week, ~2h).** No conflicts. Pure governance ban on visual-only indicators.
2. **Run LOCK-014 (~3h).** No conflicts. Adds ≤5-feature primary-model cap. References to
   "LOCK-015" in this prompt now align with the registry's naming.
3. **Pause.** Resolve Conflicts 1, 2, 3 with the Board or unilaterally if minor enough.
4. **Rebuild prompts.** After resolution, regenerate `PR-LOCK-015_Lead_prompt.md` (or 016 — TBD)
   and `Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md` from the new registry as source of
   truth.

---

## What I will NOT do without your go-ahead

- Touch `feature_registry/cards/` (94 stale files from May 18) — replace with the new zip's
  `feature_cards/`? Confirm before I do this.
- Modify `PR-LOCK-016_Lead_prompt.md` or `Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md`
  in place — they will be rebuilt from registry once Conflicts 1-3 are resolved.
- Regenerate the registry YAML files (`ship_rule.yaml`, `confluence_grades.yaml`) — this is
  a Board-grade artifact and the thresholds disagree with the memo.
