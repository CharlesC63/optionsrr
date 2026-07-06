# PR-REGIME-001 — Fugu Re-Prompt (Round 2, Reconciliation)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Date**: 2026-06-26
**Reviewer**: sakana fugu via codex CLI
**Base**: main@4a5cfd8
**Round**: 2 (round 1 verdict was `(b' + a')` hybrid; this round resolves contradictions surfaced by re-verification)

---

## §0 Why a second round

In round 1 (`PR-REGIME-001_fugu_opinion.md`, 16,659 bytes), you recommended hybrid `(b' + a')` with three disagreements vs the expert-team synthesis:

1. Use existing `data/marketstate/historical_provider.py:197` HistoricalMarketStateProvider; do NOT rewrite the parked `market_state_producer.py` (PR-CLEAN-002 §4 + DeltaPatch K36/D39).
2. Realize the dangling `feature_registry/cards/regime_state.yaml` whose `implementation_uri: src/optionsr/signals/regime.py::compute_regime_state` does not exist; do NOT invent a new contract.
3. Build calendar helpers as a standalone deterministic module; do NOT add to LOCK-010-sealed MarketState.

The operator agent (Perplexity Computer) initially mis-verified claim #2 by searching `src/optionsr/feature_registry/` instead of the repo-root `feature_registry/`. **Claim #2 is verified true**: `feature_registry/cards/regime_state.yaml` exists; `src/optionsr/signals/regime.py` does not; no `def compute_regime_state` exists anywhere in `src/` or `tests/`.

The reason we are re-prompting you is that the dangling card declares a **6-vector** (`gex_sign`, `gex_distance`, `term_structure`, `tide_z`, `iv_percentile_1y`, `dp_share` — pulled from UW + ORATS, at 15m timeframe, ALL_40_UNIVERSE ticker scope), while two other artifacts prescribe different shapes:

- **`OptionsRR_BuildCampaign_RESCOPE_v2.md:55`** says PR-REGIME-001 is **GREENFIELD** and must "define service, schema, axes, output writer, tests, and relation to existing `regime.py`."
- **`OptionsRR_BuildCampaign_RESCOPE_v2.md:136-140`** explicitly prescribes:
  - 4 axes: `vol`, `gamma`, `trend`, `skew`
  - Typed degradation flags per axis (e.g., `term_structure_available: bool`)
  - Expiry-calendar fields: `days_to_nearest_monthly_expiry: int`, `is_opex_week: bool`
  - Output writer
  - Tests against EOD inputs
  - Document relation to existing `src/optionsr/agents/regime.py` (HMM + LightGBM bundle) — deprecate / merge / parallel
  - No Intrinio dependency — Massive + ORATS only

- **`src/optionsr/agents/regime.py`** is the LOCK-006-validated 5-label HMM + LightGBM-twin `regime_v0_1_0` artifact bundle. It is not the same shape as the dangling 6-vector card or the RESCOPE-v2 4-axis quartet.

So three regime surfaces are at play, with overlapping-but-different axes:

| Surface | Lives at | Shape | Authority | Status |
|---|---|---|---|---|
| 1. `RegimeState` classifier output | `agents/regime.py` + `regime_v0_1_0` artifact | 5 discrete labels + `probabilities` | LOCK-003 contract, LOCK-006 validated | Operational |
| 2. Dangling 6-vector card | `feature_registry/cards/regime_state.yaml` → `src/optionsr/signals/regime.py::compute_regime_state` | 6-vec: gex_sign, gex_distance, term_structure, tide_z, iv_percentile_1y, dp_share | None yet (card has `trial_count: 0`) | **DANGLING — file and function don't exist** |
| 3. RESCOPE-v2 4-axis brief | `agents/regime/state.json` (per RESCOPE-v2:136) | 4-axis: vol, gamma, trend, skew + 2 calendar fields | Doctrine in RESCOPE-v2 | Brief only — not implemented |

Round 1 conflated surfaces 2 and 3 by recommending you realize the card while emitting "trend + vol/term-structure axes today, gamma/skew/breadth/dispersion behind typed flags." But the card's actual declared axes are `gex_sign/gex_distance/term_structure/tide_z/iv_percentile_1y/dp_share`, not `vol/gamma/trend/skew`. These are different surfaces.

## §1 What we need from you in Round 2

Pick **one** of these options and defend it with code-grounded evidence:

### Option R1 — Realize the dangling card AS DECLARED (6-vec, signals layer)

Implement `src/optionsr/signals/regime.py::compute_regime_state` to exactly the 6-vec the card declares. Update the card's `trial_count` lineage if the implementation diverges in detail. Do NOT pivot to the RESCOPE-v2 4-axis quartet — flag RESCOPE-v2:136 as superseded-by-card or as a separate future scope.

### Option R2 — Pivot to the RESCOPE-v2 4-axis quartet (vol/gamma/trend/skew)

Implement a new `RegimeFeatures` Pydantic in `contracts.py` + a new computer (location TBD: `signals/regime_features.py` or `signals/regime.py`) emitting vol/gamma/trend/skew with typed availability flags. **Resolve the dangling card** by either (a) deleting the card with a doctrine note that RESCOPE-v2:136 superseded it, or (b) rewriting the card to match the new 4-axis shape (with new `implementation_uri`). Do NOT leave a third orphan surface.

### Option R3 — Land the card-shape now, defer RESCOPE-v2 4-axis to a future PR

Realize the 6-vec exactly as the card declares it (R1), AND open an explicit doctrine note in `proposed_doctrine_updates.md` that RESCOPE-v2:136's 4-axis quartet is staged for a future M1.x PR after substrate gaps close. This puts a stake in the ground at the card shape today, RESCOPE-v2 4-axis later.

### Option R4 — Other (justify)

If the right move is a hybrid R1+R2 (e.g., card-shape + 4-axis flag-block coexisting in one file), or a path that contradicts RESCOPE-v2 and requires operator override, name it explicitly and defend it.

## §2 Substrate constraints that bind your answer

These are the load-bearing repo facts you cited in round 1, all verified true:

1. **Indices lake is OHLCV-only**: `src/optionsr/ingest/massive_indices/schemas.py INDICES_SCHEMA` (verified — trade_date / ticker / open / high / low / close / volume / vwap / n_trades).
2. **Stocks substrate floor 2016-06-20** with incremental top-up writer M1.1 PR #175 landed.
3. **ORATS strikes** are RAW zips at `s3://optionsrr-research-lake/orats-strikes/raw/` (M1.0 PR #174). Transcoding to queryable Parquet is M1.5 PR-ORATS-INGEST-001 (NOT LANDED).
4. **UW endpoints** (`/stock/{ticker}/spot-exposures/strike`, `/market/market-tide`, dark-pool aggregates) are NOT in any lake substrate today. There is no UW substrate writer. Live UW is fetched runtime-only by the current `MarketState` producer path.
5. **`HistoricalMarketStateProvider`** at `data/marketstate/historical_provider.py:197` zero-imputes `gex_available=False` line 315 — it does not call UW.
6. **`MarketState`** is LOCK-010 byte-frozen (4,175-byte golden at `tests/contracts/golden/MarketState.json`, asserted by `tests/contracts/test_contracts.py`).
7. **`RegimeState`** is LOCK-003 byte-frozen (similar golden assertion).
8. **`market_state_producer.py`** is being PARKED via `git mv` rename to `_dormant_market_state_producer.py` by PR-CLEAN-002 §1.3 (Edit 1.3, "MEDIUM" risk, queued).
9. **`agents/regime.py`** is the LOCK-006-validated `regime_v0_1_0` artifact bundle.
10. **`OptionsRR_BuildCampaign_RESCOPE_v2.md:55`** says PR-REGIME-001 is GREENFIELD; line 136-140 prescribes the 4-axis + calendar + EOD-only contract.
11. **The dangling card** declares 6-vec at `src/optionsr/signals/regime.py::compute_regime_state` — file does not exist.

Given (3) and (4): if you go R1 (card-as-declared), `gex_sign`/`gex_distance`/`tide_z`/`dp_share` axes are all **live-UW or live-ORATS dependent at runtime** — they have NO historical substrate today. This was your strongest argument in round 1 against the original brief's `breadth/dispersion`: "uncomputable today → false readiness."

Given (10): RESCOPE-v2 explicitly says EOD-only and Massive+ORATS only (no Intrinio). Card axes 1/2/4/6 (gex_sign, gex_distance, tide_z, dp_share) are UW-dependent. Even the card's `term_structure` and `iv_percentile_1y` need ORATS Cores transcoded (M1.5 not landed). So **R1 has the same substrate-uncomputability problem you flagged for `breadth/dispersion` in round 1**.

## §3 Specific questions

A. **Which option** (R1 / R2 / R3 / R4)? Defend with code-grounded evidence.

B. **If R2** (pivot to vol/gamma/trend/skew): what happens to the dangling card? Delete-with-note, rewrite to match new shape, or leave the card and update its `implementation_uri` to point to the new file? Justify in terms of surface debt vs operator clarity.

C. **If R1 or R3** (land 6-vec card as declared): which of the card's 6 axes are computable today from the substrate that exists, and which emit availability=False? Be explicit per axis.

D. **Calendar fields** (`days_to_nearest_monthly_expiry`, `is_opex_week`): RESCOPE-v2:138 puts them in `agents/regime/state.json`. The dangling card has no calendar fields. Round 1 said "standalone module, not on MarketState." Where do they actually live in your Round 2 design?

E. **Output target**: RESCOPE-v2:136 says `agents/regime/state.json` (a JSON file output). The card and your round 1 answer imply an in-memory Pydantic contract returned from a computer function. Which is correct? Both? If both, what's the relationship?

F. **Relation to `agents/regime.py`** (RESCOPE-v2:140): deprecate, merge, or parallel? Your round 1 answer said "untouched, parallel" — confirm or revise given the dangling card lives in `signals/` not `agents/`.

G. **LOCK-007 layer**: the card declares `implementation_uri: src/optionsr/signals/regime.py`, which is the signals layer. `agents/regime.py` is the agents layer. RESCOPE-v2:136 says `agents/regime/state.json`. Which layer owns the new computer in your final design? (Reminder: LOCK-007 graph is `agents → sleeves → signals → indicators → validation → data → lib`.)

H. **PR-CLEAN-002 sequencing**: it is parking the producer via `git mv` rename. If your design touches the producer in any way, does PR-CLEAN-002 need to land first, or can PR-REGIME-001 land first and PR-CLEAN-002 adapt to it?

I. **Confidence** on each of A-H separately. Where is your confidence lowest?

## §4 Format

Same structure as round 1: §A Recommendation, §B repo-grounded justification, §C scoring table if relevant, §D answers A-I, §E strongest counter-argument, §F overall confidence, §G open questions for operator.

Output file: `~/Documents/Projects/optionsrr/PR-REGIME-001_fugu_opinion_v2.md`.

Read round 1 opinion at `~/Documents/Projects/optionsrr/PR-REGIME-001_fugu_opinion.md` and the original prompt at `~/Documents/Projects/optionsrr/PR-REGIME-001_fugu_scope_opinion_prompt.md` before answering.

---

**End of re-prompt — fugu CLI dispatch ready.**
