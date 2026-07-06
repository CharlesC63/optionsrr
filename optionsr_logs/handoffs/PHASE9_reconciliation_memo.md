# Phase 9 Reconciliation Memo — memo↔repo LOCK numbering + threshold + Strategy 005 alignment

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Date:** 2026-05-24
**Author:** Lead-AI (post LOCK-016 + LOCK-017 merge audit)
**Audience:** Charles Lyding (Board sign-off)
**Status:** AWAITING DECISIONS — five open items, all blockers for LOCK-018 and Strategy 005

**Companion sources (primary):**
- Repo `optionsr_logs/decisions/LOCK-009.md` … `LOCK-017.md` on `main @ c2ca4ac` (read via `pc bash`, 2026-05-24 08:48 EDT)
- `OptionsRR_Strategy_Research_v2.0-3.pdf` (workspace)
- `research_memo_v2_triage.md` (workspace, 2026-05-24 swarm output)
- `feature_registry/confluence_grades.yaml` (workspace, unzipped from `feature_registry.zip`)
- `optionsr_logs/handoffs/Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md` (Mac, on hold)

---

## 1. Background

The session that prepared LOCK-016 (PR #68, memo §LOCK-012 visual-only demotion) and LOCK-017 (PR #69, memo §LOCK-014 ≤5-feature cap) **renumbered both ratifications away from their memo slot numbers** because the repo already had unrelated LOCKs at those slots. The squash commits, branches, and PR bodies all carry a "numbering note" pointing back here.

While drafting PR #69 it surfaced that the agent's prior collision table had at least one wrong row: repo **LOCK-014** is the **Massive vendor-prefix carve-out**, not "Confluence architecture" as previously recorded. That made the rest of the table suspect. This memo is the corrected, primary-source rebuild + the three other open reconciliation items needed before LOCK-018 (memo §LOCK-015 promotion gate) and Strategy 005 can proceed.

---

## 2. Corrected memo↔repo LOCK collision table

Built fresh from `head -25` of each repo LOCK file on `main @ c2ca4ac`. **All seven memo §LOCK slots collide.** Renumber targets shown for the five not yet ratified.

| Memo § | Memo topic | Repo LOCK at same slot | Repo topic (primary-source header) | Collision? | Repo renumber target | Status |
|---|---|---|---|---|---|---|
| §LOCK-009 | 13th sleeve **DISP** (Dispersion) | LOCK-009 (+ LOCK-009-v2) | `config/universe.yaml` SHA256 pin / 113-ticker universe v1 (v2 = Phase 9 universe redesign, ~143 tickers) | **YES** | LOCK-022 (after 018→021 below) | Memo Tier 3 — HOLD (citation flip + scope decision) |
| §LOCK-010 | Signal sleeve **S-SKEW** (25Δ put/call IV-spread z-score) | LOCK-010 | `MarketState` v1.1.0 — additive `vix_slope`, `gex_total`, etc. | **YES** | LOCK-020 | Memo Tier 2 — ratify post-018, same Board cycle as §LOCK-011 |
| §LOCK-011 | Signal sleeve **S-FLOW-PERSIST** (5d rolling directional sweeps) | LOCK-011 | `trial_manifest.json` sole legal writer = `scripts/log_trial.py` | **YES** | LOCK-021 | Memo Tier 2 — ratify in same cycle as §LOCK-010 |
| §LOCK-012 | **Visual-only demotion list** (HiLoElite / SamCloud / SwingLevels) | LOCK-012 | Canonical ORATS S3 bucket = `optionsrr-orats-569016464204` | **YES** | **LOCK-016 — RATIFIED** (PR #68, squash `2383789`) | DONE |
| §LOCK-013 | **TS-VRP indicator candidate** (`atmIv30d/60d` + `iv30d/orFcst20d`) | LOCK-013 | `scripts/fit_per_ticker_d.py` sole legal writer to `frac_diff:` blocks | **YES** | LOCK-019 | Memo Tier 2 — ratify this sprint as swarm nom |
| §LOCK-014 | **≤5-feature primary-model cap** + meta-labeler architecture | LOCK-014 | Massive vendor-prefix carve-out under LOCK-012 (S3 path namespace) | **YES** | **LOCK-017 — RATIFIED** (PR #69, squash `318676b`) | DONE |
| §LOCK-015 | **Confluence-grade promotion gate** (AUC/path-IC/DSR/post-cost Sharpe) | LOCK-015 (+ `LOCK-015 2.md` macOS dup) | `MarketState` v1.2.0 — additive `provider_mode` + `as_of_source` | **YES** | LOCK-018 | Memo Tier 1 — **next to ship** after this memo is signed off |

**Previously-wrong row corrected:** memo §LOCK-014 ↔ repo LOCK-014. The agent's earlier table had repo LOCK-014 = "Confluence architecture", which is the *memo's* topic at that slot, not the repo's. The renumbering to LOCK-017 was still correct because the topics are orthogonal; only the diagnosis was wrong.

**Pattern verified across all seven slots:** the memo author wrote against a snapshot of the repo that pre-dates LOCK-009..015 actually being filled. Memo §LOCK-009→015 = 7 new ratifications, all of which slot at repo LOCK-016 onward. No fix to the memo prose is needed; the per-LOCK PR carries the numbering note + this memo's URL.

---

## 3. Threshold reconciliation — memo §LOCK-015 vs `confluence_grades.yaml`

**Memo §LOCK-015 (`OptionsRR_Strategy_Research_v2.0-3.pdf` pp. 101–102, `check_promotion_eligibility`):**

| Metric | Memo value |
|---|---|
| AUC (meta-labeler on path labels) | ≥ 0.55 |
| path-IC | ≥ 0.04 |
| DSR (Deflated Sharpe) | > 0.95 |
| Post-cost Sharpe | ≥ 1.0 |
| History | ≥ 252 days |

**Unzipped `feature_registry/confluence_grades.yaml` (workspace, pre-Phase-9):**

```yaml
promotion_gate_summary:
  source: LOCK-015
  requirements:
    auc_min: 0.55
    path_ic_min: 0.05    # ← memo says 0.04
    dsr_min: 0.8         # ← memo says > 0.95
    cpcv_splits: 6
    embargo_pct: 0.01
    min_trades_for_promotion: 30
```

**Strategy 005 prompt (Mac handoff, on hold) — already uses memo values:** `auc_min: 0.55`, `dsr_min: 0.95`, `path_ic_min: 0.04`.

**Diagnosis:** the `feature_registry.zip` predates the v2 memo. Its `confluence_grades.yaml` has stale numbers. The memo is the binding source. **No production code reads `confluence_grades.yaml` yet** — `grep` across repo for `dsr_min|path_ic_min` returns nothing, and `ship_rule.yaml` does not exist in the repo at all. Risk is forward-only: if we copy the zip's `confluence_grades.yaml` into the repo verbatim, we ship the wrong gate.

**Recommendation A (preferred):** adopt memo values verbatim in LOCK-018. Treat the zip's `confluence_grades.yaml` as draft-only; regenerate it from the LOCK-018 spec rather than copy-edit it.

**Recommendation B:** if either threshold change is desired (e.g. tighter path-IC at 0.05 to reflect harder discriminating-power requirement), it requires a formal **memo amendment** + Board minute, not a silent registry override. The memo is the SoT for ship-rule values.

**Open question for Board:**
- Adopt memo verbatim (0.95 DSR, 0.04 path-IC) under LOCK-018?
- Or amend the memo first (rare — only if we have empirical reason)?

---

## 4. Strategy 005 (`feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`) drift audit

The card in the zip is the candidate spec (read 2026-05-24 from `/home/user/workspace/feature_registry/feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`, 105 lines). The on-hold Mac handoff prompt restates Strategy 005 in code form. Both audited line-by-line vs the memo:

| # | Field | Zip card (line) | Mac handoff prompt | Memo / Phase 9 v2 | Verdict |
|---|---|---|---|---|---|
| 4.1 | `path_ic_config.bar_resolution` | **`5min`** (line 54) | implied **daily** (consumes `atmIv30d`, `iv30d`, `orFcst20d`, `ivRank1y` — all EOD fields) | **daily** per LOCK-009-v2 §1 "Timeframe: daily only for v2; intraday deferred to v3" | **CARD WRONG.** Patch to `bar_resolution: 1d` (or `daily`). Intraday bars are not in the Phase 9 v2 hydration scope. |
| 4.2 | Internal `ivRank1y` threshold inconsistency | `signal_formula.equations` line 17 = `ivRank1y ≥ 0.40`; `thresholds.iv_rank_min: 0.3` (line 30); `side_rule` line 60+65 = `> 0.30` | Prompt line 216 = `0.30 ≤ ivrank1y ≤ 0.80` | Memo: "30th–80th percentile" — i.e. `[0.30, 0.80]` | **CARD INTERNALLY INCONSISTENT** (0.40 vs 0.30 in same file). Resolve to memo: floor `0.30`, ceiling `0.80`. Delete the `≥ 0.40` from `signal_formula`. |
| 4.3 | `iv30d_ratio_min` (VRP-rich threshold) | `1.1` (line 29); `signal_formula` line 17 = `R ≥ 1.10` | Prompt line 167 = `VRP-Adj > 1.05` | Memo §Strategy 005: implied 5% rich = `> 1.05`; but card spec says 10% rich = `≥ 1.10` | **AMBIGUOUS in memo.** Card uses 1.10 consistently; prompt uses 1.05. Prompt is more permissive (more trades, weaker signal). **Board call: pick 1.05 or 1.10.** Recommend **1.10** (matches card + tighter ship-rule alignment). |
| 4.4 | `lock_dependencies` | `[LOCK-006, LOCK-014, LOCK-015]` (lines 102–104) | Prompt line 250–252 cites `LOCK-016` for ship-rule | All pre-Phase-9-renumber numbers | **BOTH WRONG.** Post-renumber: `[LOCK-006, LOCK-017 (≤5-feat), LOCK-018 (promotion gate)]`. Note `LOCK-019` (TS-VRP indicator) belongs in `lock_dependencies` too once it ratifies. |
| 4.5 | AUC threshold in prompt | (not in card) | Prompt line 296 = `AUC ≥ 0.56`; lines 250 + 401 = `≥ 0.55` | **0.55** per memo pp. 101–102 | **PROMPT INTERNALLY INCONSISTENT.** Patch line 296: 0.56 → 0.55. |
| 4.6 | `position_sizing.confluence_weights` | `w_L1: 0.3 / w_L2: 0.45 / w_L3: 0.25 / w_L4: 0.0` (lines 40–43) | Not specified (reads `confluence_grade` flag only) | **Memo does not define explicit weights.** Memo §LOCK-014 §LOCK-015 frame confluence as binary grade, not weighted sum. | **CARD INVENTS WEIGHTS.** Either (a) drop weights, use binary grade per memo, or (b) ratify weight vector as part of LOCK-018 (promotion gate scope creep). **Recommend (a)** — drop weights from card; LOCK-018 enforces binary grade. |
| 4.7 | Card field names | Mixed: `ivRank1y` (camelCase ORATS native) AND `iv_rank_min` (snake_case alias) coexist | Prompt uses `ivRank1y` consistently | ORATS field guide: camelCase native (`ivRank1y`, `atmIv30d`, `atmIv60d`, `iv30d`, `orFcst20d`) | **MINOR.** Both readable, but pick one for the card. Recommend ORATS camelCase verbatim. |
| 4.8 | `meta_label_features` (line 67–77) | Includes **10 features** — `s_iv.iv30d_vrp_ratio`, `s_iv.ivRank1y`, `s_iv.slope`, `s_gex.net_gamma_sign`, `s_netp.net_prem_ticks_5d`, `ema_fib_stack.state`, `squeeze_ultra.squeeze_type`, `ten_x_bars.adx`, `hi_lo_pro.stoch_full_14`, `quant_pivots.h1-l1` | Not in prompt directly | LOCK-017 caps **primary** features at 5; meta-labeler features are separate per memo §LOCK-014 | **CHECK NEEDED.** LOCK-017's `feature_slots.yml` shows Strategy 005 at `4/5` primary slots — meta-labeler features don't count against cap. **But:** `squeeze_ultra.squeeze_type` and `hi_lo_pro.stoch_full_14` may run afoul of LOCK-016's visual-only demotion (HiLoPro/SqueezeUltra family). **Action:** run LOCK-016 linter against this card before un-hold. |

**Action items for Strategy 005 (deferred until after LOCK-018 ratifies):**
1. **Run LOCK-016 linter against the card** (4.8) — `python -c "from optionsr.features import register_feature; …"` — confirm no `squeeze_ultra` / `hi_lo_pro` violations. **If violations, remove or replace before un-hold.**
2. Patch handoff prompt line 296 (`0.56` → `0.55`).
3. Rewrite `lock_dependencies` in both card + prompt to post-renumber values: `[LOCK-006, LOCK-017, LOCK-018, LOCK-019]`.
4. Resolve internal inconsistencies: `ivRank1y` to `[0.30, 0.80]` everywhere; `iv30d_ratio_min` to one value (Board call: 1.05 or 1.10).
5. Patch `bar_resolution: 5min` → `daily` (Phase 9 v2 mandate).
6. Drop `position_sizing.confluence_weights` (or escalate to LOCK-018 scope).
7. Decide regenerate vs in-place edit. **Recommendation:** in-place edit (item 8 below) — the card is mostly sound; the bugs are mechanical.
8. Land patched card in Strategy 005's PR alongside the Strategy 005 code, not as a separate housekeeping commit.

---

## 5. `feature_registry.zip` (94 cards in `feature_registry/cards/` + `feature_cards/`) — adoption decision

**Current state:** workspace has `/home/user/workspace/feature_registry/feature_registry/` unzipped, containing:
- `feature_cards/strategy_001…strategy_030.yaml` (30 strategy cards)
- `confluence_grades.yaml` (stale thresholds — see §3)
- per-strategy yaml each citing pre-Phase-9 LOCK numbers

The repo has **none** of these checked in — `pc bash find` returned nothing for `feature_cards` or `ship_rule.yaml`.

**Options:**

| Option | Description | Pros | Cons |
|---|---|---|---|
| **A. Copy zip → repo verbatim** | Drop the unzipped `feature_registry/` under repo root, commit | Fast | Imports stale LOCK numbers + stale `confluence_grades.yaml` thresholds; will violate LOCK-016/017 in spots; no precommit to enforce |
| **B. Regenerate from post-LOCK-017 schema** | Use the zip as design intent; write a generator that produces cards from `config/feature_slots.yml` + per-LOCK specs; commit only the generated output | Aligned with LOCK-017 `feature_slots.yml`; future-proof | ~3-4h engineering before any card lands |
| **C. Selective import + edit** | Copy only strategy 005's card now (post-§4 fixes); leave the rest until each strategy's LOCK ratifies | Smallest blast radius; matches build sequence | Two card-format generations will coexist until §LOCK-009/010/011/013 ratify |

**Recommendation:** **Option C** — selective import. The zip is research output, not engineering. We've already paid the cost of validator infrastructure in LOCK-017; the marginal cost of importing 30 cards now (most of which depend on un-ratified LOCKs) is rework when each LOCK lands. Pattern: each future LOCK PR adds its strategy card(s) at the same time it adds the spec.

---

## 6. Housekeeping items (not blockers, but should clear before LOCK-018)

| # | Item | Action | Owner |
|---|---|---|---|
| 6.1 | `optionsr_logs/decisions/LOCK-015 2.md` (macOS Finder dup of LOCK-015.md, identical 2669 bytes) | `git rm` in same PR as LOCK-018, or as a chore commit | Charles (one-line `rm` + commit) |
| 6.2 | `optionsr_logs/decisions/LOCK-009-v2.md` — currently a parallel file, not a supersede chain | Decide whether v2 supersedes v1 (current header says it does) — if yes, rename `LOCK-009.md` → `LOCK-009-v1.md` and `LOCK-009-v2.md` → `LOCK-009.md`, or add `Status: SUPERSEDED` to v1 + leave v2 as-is | Charles decision |
| 6.3 | AWS post-merge from PR-Q.2.1: create `optionsr/prod/massive/s3` SecretsManager secret + delete `optionsr/massive-api-key` | Run in real Terminal (`AWS_PROFILE=optionsrr aws secretsmanager …`); sandbox blocks `~/.aws/` | Charles in Terminal |
| 6.4 | `lock_manifest.txt` currently 18 entries — verify all 18 hash-check via `shasum -a 256 -c lock_manifest.txt` from inside `optionsr_logs/decisions/` | Run pre-LOCK-018 to confirm clean baseline | Lead-AI |
| 6.5 | Strategy 005 handoff prompt line 296: `0.56` → `0.55` | One-character edit; do before un-holding Strategy 005 | Lead-AI |

---

## 7. Decisions requested from Board

**D1.** Adopt the corrected collision table in §2 as canonical. Renumber targets for the five remaining memo-§LOCK ratifications:
- §LOCK-013 → repo LOCK-019 (TS-VRP indicator, this sprint)
- §LOCK-015 → repo LOCK-018 (promotion gate, next PR)
- §LOCK-010 → repo LOCK-020 (S-SKEW, same Board cycle as 021)
- §LOCK-011 → repo LOCK-021 (S-FLOW-PERSIST)
- §LOCK-009 → repo LOCK-022 (DISP, after Tier 3 unblocks)

**D2.** Adopt **memo verbatim** thresholds in LOCK-018: `auc_min: 0.55`, `path_ic_min: 0.04`, `dsr_min: 0.95`, `post_cost_sharpe_min: 1.0`, `history_min_days: 252`. Treat zip `confluence_grades.yaml` as draft-only; regenerate from LOCK-018 spec.

**D3.** Adopt **Option C** for the zip cards: selective import only — Strategy 005's card lands with Strategy 005's PR (post-LOCK-018); other 29 cards land with their respective LOCK PRs.

**D4.** Approve §6 housekeeping items 6.1–6.5. Items 6.1, 6.2, 6.4, 6.5 = Lead-AI executes; 6.3 = Charles in real Terminal.

**D5.** **Strategy 005 `iv30d_ratio_min`:** pick **1.05** (more permissive, prompt's current value) or **1.10** (card's current value, tighter). Recommend **1.10** — tracks the card's signal-formula equation `R ≥ 1.10` and is closer to memo §Strategy 005's "IV substantially rich" language.

**D6.** **Strategy 005 confluence weights** (§4.6): adopt recommendation (a) — drop the invented weight vector from the card; LOCK-018 enforces binary confluence grade per memo.

**D7.** Note for record (no decision needed): the agent's prior memo↔repo collision table had ≥1 wrong row (LOCK-014 topic). All future renumber PRs will reference §2 of this memo as authoritative.

---

## 8. Build sequence (post-Board sign-off)

1. **LOCK-018** — memo §LOCK-015 promotion gate (renumber from §15 → repo LOCK-018). 2–3h. Produces:
   - `optionsr_logs/decisions/LOCK-018.md` + hash in `lock_manifest.txt`
   - `src/optionsr/promotion/__init__.py` exposing `check_promotion_eligibility(spec, metrics) -> Result` and `compute_dsr(sharpe, n_trials, skew, kurtosis) -> float`
   - `config/ship_rule.yaml` (new) with memo thresholds
   - `tests/promotion/test_lock_018_promotion_gate.py`
2. **LOCK-019** — memo §LOCK-013 TS-VRP indicator. Specifies `atmIv30d/atmIv60d` and `iv30d/orFcst20d` ratios as nominated indicators + the parquet-schema confirmation gate.
3. **Strategy 005 un-hold** — Mac handoff prompt patched (§6.5) + lock_deps rewritten (§4); Lead-Strategy executes; un-holds Strategy 005 from `PHASE9_HOLD_note_LOCK016_Strategy005.md`.
4. **LOCK-020 + LOCK-021** — memo §LOCK-010 + §LOCK-011 in same Board cycle.
5. **LOCK-022** — memo §LOCK-009 DISP, after citation flip + scope decision.

Estimated runway from D-day (Board sign-off) to Strategy 005 live paper: **5–7 working days**, gated by LOCK-018 + Strategy 005 CPCV runtime, not by spec.

---

## 9. Sign-off

- [ ] D1 corrected collision table accepted
- [ ] D2 memo thresholds verbatim in LOCK-018
- [ ] D3 Option C (selective card import)
- [ ] D4 housekeeping approvals
- [ ] D5 Strategy 005 `iv30d_ratio_min` = 1.05 / 1.10 (circle one)
- [ ] D6 Drop Strategy 005 confluence weights
- [ ] D7 noted

**Sign-off authority:** Charles Lyding. Reply "approve" or "approve with changes <list>" via `pc files` edit at the bottom of this memo, or in chat.

*— End of memo. SHA256 will be recorded in `lock_manifest.txt` only if this memo is later promoted to a LOCK; current status is decision-record only.*
