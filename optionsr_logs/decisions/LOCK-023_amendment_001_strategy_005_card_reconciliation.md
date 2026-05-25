# LOCK-023 Amendment 001 — Strategy 005 card ↔ charter reconciliation

**Date:** 2026-05-25
**LOCK:** LOCK-023 (Strategy Charter Immutability)
**Scope:** Strategy 005 (VRP-IC-Index)
**Files:**
- Operational copy: `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` (pinned in LOCK-016, hash `bd0c05c3…`)
- Canonical charter: `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` (etched this PR, PR-Charter-2)

---

## 1. Why this record exists

The strategy 005 card was the first long-form spec produced for Strategy 005 (post-unhold,
PHASE9 reconciliation memo §5 Option C, eight memo §4 drift patches applied).
LOCK-023 introduces `feature_registry/strategy_charter/` as the **canonical immutable
home** for all 30 strategy specs going forward. The two files are not field-aligned —
they were authored against different schemas — so a one-shot reconciliation note is
required before the charter version supersedes the card.

The rule from LOCK-023: **the charter wins.** This record documents what diverged and
why we kept the charter version unmodified at etch time.

## 2. Schema differences (not value disagreements)

The card and the charter describe the same strategy but use different field families:

| Concern              | Card field(s)                                           | Charter field(s)                                            |
|----------------------|---------------------------------------------------------|-------------------------------------------------------------|
| Identity             | `strategy_id`, `name`, `sleeve`, `version`              | same — agree                                                |
| Confluence framing   | `confluence_grade`, narrative comment                    | `bucket`, `tier`, `confluence_grade`, `layers: [L1,L2,L3]`  |
| Capacity             | `capacity_usd: 4_000_000`                                | `capacity_usd: 5_000_000` (range note "$2–5M")              |
| Universe             | `universe: [SPY, QQQ, IWM]`                              | same — agree                                                |
| Status               | `status: paper`                                          | `status: paper`, `maximum_promotion: current_paper`         |
| Lock dependencies    | explicit `lock_dependencies` list (LOCK-006/017/018/019/020/022) | implicit via charter etch under LOCK-023            |
| AFML path-IC config  | `path_ic_config{bar_resolution, k_ahead, embargo_days, …}` | (not in charter — belongs to build/operational layer)     |
| Entry filters        | (drift patches, narrative)                               | `entry_filters{iv30d_ratio_min, ivRank1y_band, …}` table    |
| Data signature       | (not in card)                                            | `data_signature{orats, uw, other}` table                    |
| Economic rationale   | (not in card)                                            | `economic_rationale` paragraph                              |
| Memo §4 patch trail  | narrative comments throughout                            | (not in charter — belongs to decision record layer)         |

There are **no genuine value disagreements** on overlapping fields — the only numeric
delta is capacity_usd (card 4M vs charter 5M-with-range-note), which we attribute to
the charter being authored after the un-hold (which expanded the operating envelope
from $2–4M to $2–5M).

## 3. Resolution

1. **Charter is canonical.** All downstream consumers (build pipeline, advancement gate,
   registry) should read from `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`
   in a follow-up PR (not this one).
2. **Card is preserved as operational copy.** PR: Vol-Sell Extractors (#77, merged) and
   PR: Vol-Sell AFML Run (forthcoming) reference the card path. Keeping the card in
   place avoids invalidating in-flight builds.
3. **Card carries a pointer header** (added in this PR) directing readers to the charter.
4. **Capacity divergence (4M → 5M)** is accepted: the charter value is authoritative; the
   card line will be aligned in the build pipeline's next charter-aware PR.
5. **AFML `path_ic_config` and lock_dependencies** are deliberately not promoted into the
   charter — they belong respectively to the AFML execution layer and to the LOCK ledger,
   and the charter is intentionally schema-thin.

## 4. Amendment procedure compliance

Per LOCK-023 §amendment_procedure:
- This amendment changes neither the charter YAML body nor any hash-pinned LOCK; it is a
  reconciliation record covering schema divergence between two persistent artifacts.
- The card itself is modified only by a leading header comment (pointer to the charter +
  pointer to this record). The YAML body (parsed structure) is unchanged.
- The charter file is etched as-authored — no edits.

Because comment bytes are part of the file hash, the card's prior LOCK-016 pin
(`bd0c05c3…`) is superseded by a new hash in this PR's manifest update. The parsed YAML
body is identical to the LOCK-016 version; only header comments differ.

## 5. Cross-references

- LOCK-016 — Strategy 005 card adoption.
- STRATEGY_005_UNHOLD_2026-05-24.md — eight memo §4 drift patches.
- LOCK-023_strategy_charter_immutability.md — charter regime + amendment procedure.
- PR-Charter-2 — this PR (Bucket B Tier-1 etch, 005–013).
