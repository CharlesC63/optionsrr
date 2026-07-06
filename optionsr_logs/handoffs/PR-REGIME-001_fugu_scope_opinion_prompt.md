# PR-REGIME-001 — Fugu Scope-Reconciliation Opinion Request

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Role**: You are sakana fugu (codex CLI), acting as an independent technical reviewer for OptionsRR. You have **read-only authority**. Do NOT write code, do NOT open PRs, do NOT branch. Produce a written opinion only.

**Operator**: Charles Lyding (`/Users/charleslyding/Documents/Projects/optionsrr`, main@`4a5cfd8`)

**Mission**: Recommend which of four scope paths M1.3 PR-REGIME-001 should take, optimizing for **OptionsRR's eventual profitability AND classification accuracy**. The chosen path becomes the binding Lead-prompt scope.

---

## §1 — Why M1.3 is blocked on scope

The current task-list brief for M1.3 says:

> *"M1.3 NEXT — PR-REGIME-001 Lead prompt: greenfield regime service; `agents/regime/state.json` schema; 4 axes (trend/vol/breadth/dispersion); `days_to_nearest_monthly_expiry` + `is_opex_week` helpers; consumes `massive_indices_lake.load_indices_raw()` directly (no M1.4 facade dependency yet); earnings-agnostic per OD-A"*

**That brief conflicts with what's actually in the repo on `main@4a5cfd8`.** A regime service already exists with a different contract shape. The operator wants you to determine the most profitable+accurate path forward before we draft the Lead prompt.

---

## §2 — Existing regime infrastructure (evidence audit)

### 2.1 `src/optionsr/agents/regime.py` (692 lines, LangGraph runtime node)
- Loads `current_paper.regime_v0_1_0` artifacts from S3 (HMM + LightGBM twin + standardiser), sha256-verified.
- Exposes `predict(state: MarketState) -> RegimeState`.
- Governed by LOCK-001/002/003/006.
- Most recent fix (PR-Regime-Serve-Decoder-Fix, 2026-06-08): online causal forward filter replaces single-obs argmax. 98.3% faithful to validated Viterbi. No re-fit.

### 2.2 `src/optionsr/data/market_state_producer.py` (680 lines, LOCK-010)
- Sole producer of `MarketState v1.1.0`.
- Reads **live ORATS** (`/tickers`, `/cores`, `/hist/dailies`) + **live UW** (`/api/stock/{T}/spot-exposures/strike`).
- This file is **FLAGGED FOR PARK** per OD reconciliation (executed by PR-CLEAN-002 §4 when dispatched).
- Per LOCK-007 it imports only from `data/` and below.

### 2.3 `src/optionsr/sleeves/_regime/` (AFML training surface)
`hmm.py` · `lightgbm_twin.py` · `cpcv.py` · `causal_decode.py` · `features.py` · `train.py` · `spec.yaml`
Research/training only — not live serving.

### 2.4 Golden contracts (`tests/contracts/golden/`)
**`RegimeState.json` enum: `trend_up / trend_down / chop / high_vol / crisis`** (5 labels, single discrete).
Required: `as_of`, `regime_label`, `probabilities`, `hmm_likelihood`, `lgbm_auc`, `agreement`.

`MarketState.json` carries `as_of`, `as_of_source` (audit map), `spx_last`, `vix_last`, `realized_vol_5d`, `vix_slope`, `gex_total`, `gex_cp_ratio`, `gex_available`, `vix_slope_available`, `spy_logret_lag1`, `session`, `is_holiday`.

### 2.5 Feature registry
- `feature_registry/cards/regime_state.yaml`
- `feature_registry/cards/b3_ensemble__iv_regime_percentile.yaml`

### 2.6 Substrate (the new thing M1.3 must consume)
Three sole-writers now in main, all Path A K42 INTELLIGENT_TIERING at PutObject:

| Substrate | Lake prefix |
|---|---|
| ORATS strikes raw | `s3://optionsrr-research-lake/orats-strikes/raw/` |
| Massive stocks bars | `s3://…/massive-stocks/by-ticker/{T}/{YYYY}.parquet` |
| Massive indices bars | `s3://…/massive-indices/by-symbol/{SYM}/{YYYY}.parquet` |

`massive_indices_lake.load_indices_raw()` is the just-merged reader (PR #176).

Universe indices available:
- `tier_i1_core_vol`: `^SPX ^NDX ^DJI ^RUT ^VIX ^VVIX ^VIX9D ^VIX3M ^VIX6M ^SKEW`
- `tier_i2_sector_rates`: `^OEX ^MID ^SML ^XSP ^TNX ^TYX ^FVX ^IRX ^DXY`
- `tier_i3_specialty`: `^RVX ^GVZ ^OVX ^MOVE ^TICK ^TRIN ^ADD`

---

## §3 — Industry practice — what professional quant shops actually do

The operator specifically asked you to anchor against industry practice, because the existing `sleeves/_regime/` was built as the AFML strategy-029 research artifact, and the current 5-label `RegimeState` was the v0.1.0 serving shape. Evidence gathered 2026-06-26:

### 3.1 Two Sigma — "A Machine Learning Approach to Regime Modeling" (2021, public paper)
- **Output shape**: single discrete label over **4 clusters** (Crisis / Steady State / Inflation / Walking on Ice), with **probabilities summing to 100%** at each as_of. NOT a multi-axis structured tuple.
- **Inputs**: **17 factors** from the Two Sigma Factor Lens (Equity, Interest Rates, Credit, Commodities, EM, FX, Local Inflation, Local Equity, Equity Short Vol, Fixed Income Carry, FX Carry, Trend Following, Low Risk, Momentum, Quality, Value, Small Cap). Each cluster is a **17-dimensional Gaussian**.
- **Model**: Gaussian Mixture Model (GMM), unsupervised. Number of clusters = only hyperparameter, selected by cross-validated log-likelihood. AIC and McAssey p-values cross-checked.
- **Time handling**: each bar treated **independent and identically distributed**; no temporal smoothing in their public version. (Note: this is a Phase-1 simplification; in production they almost certainly use temporal structure — see Bridgewater + AQR below.)
- **Downstream use**: scenario stress-testing + tactical asset allocation. **Explicitly NOT predictive** ("this model is not predictive").
- **Persistence finding**: regimes are persistent but rarely uninterrupted — WOI is followed by WOI 89% of the time, Steady State next at 6.9%, Crisis 3.8%, Inflation 0.2%.
- Source: https://www.twosigma.com/wp-content/uploads/2021/10/Machine-Learning-Approach-to-Regime-Modeling_.pdf

### 3.2 Bridgewater — "Four-Box" framework (Pure Alpha)
- **Output shape**: **2-axis structured** (growth↑/↓ × inflation↑/↓ = 4 quadrants).
- **NOT** a single label — it's an explicit Cartesian product of two macroeconomic axes.
- Downstream: portfolio construction (commodities + IL bonds + EM equity in RG+RI quadrant; DM equity + credit in RG+FI; gold + defensives in FG+RI; bonds + duration in FG+FI).
- Source: https://navnoorbawa.substack.com/p/inside-bridgewaters-pure-alpha-how

### 3.3 AQR / Risk Parity school
- **Output shape**: typically **continuous regime probabilities** over 2–4 unsupervised clusters, then **collapsed into risk-on / risk-off** binary for tactical overlays.
- Bridges the academic "single discrete state" with the practical "continuous probability" view.

### 3.4 Options-shop / dealer-gamma school (SpotGamma, GS QIS, JPM QDS)
- **Output shape**: **multi-axis** but the axes are options-specific, not equity-only.
- Typical axes: (1) **dealer gamma regime** (positive/negative GEX, binary or continuous), (2) **vol regime** (IV rank, term-structure slope, skew), (3) **flow regime** (call/put premium imbalance, charm/vanna drift).
- Used for **expected-move sizing + pinning detection + 0DTE playbook selection** — directly relevant to OptionsRR's M3.x quant hypothesis space.

### 3.5 AFML (Lopez de Prado, López et al.)
- The school the existing `sleeves/_regime/` was built from.
- AFML doctrine: regime is **a meta-label** used for sample weighting + meta-labeling secondary models, not a structured tuple. The AFML HMM is single-discrete because its primary use is **conditioning the sample-weight matrix** for triple-barrier labels.
- Lopez de Prado's *Tactical Investment Algorithms* (SSRN 3459866) treats regime as a meta-state for hypothesis conditioning + survivorship-bias correction.

### 3.6 Industry-practice synthesis (key conclusions for OptionsRR)

| Question | Industry answer |
|---|---|
| Single discrete label or multi-axis structured? | **Both exist in production.** Two Sigma + AFML use single-discrete-with-probabilities. Bridgewater uses 2-axis. Options shops use 3-axis options-specific. **No single industry standard.** |
| Recommended starting shape for a small-shop options system? | **Single discrete label with full probability distribution** (matches the existing 5-label contract). Multi-axis is a *secondary structured view* derived from the same underlying features, exposed as additional fields if downstream needs it. |
| Should the trained HMM+LightGBM v0.1.0 be discarded? | **No.** The serving artifact + LOCK-006 gates already pass. Two Sigma's published model is unsupervised GMM with no temporal structure; OptionsRR's HMM+LightGBM-twin is *more sophisticated* than what Two Sigma publicly documents. Discarding it to greenfield a 4-axis shape would be a step backwards. |
| Where do the "axes" the original brief mentions (trend/vol/breadth/dispersion) belong? | **As additional fields on MarketState (or a sibling RegimeFeatures contract), not as the primary RegimeState shape.** Industry treats axes as feature-engineering inputs that *feed* the discrete-state classifier — not as the classifier output. The classifier outputs probabilities over a small set of named states. |
| Does Two Sigma's GMM use temporal structure? | Public version says no (i.i.d. periods). OptionsRR's HMM already does (transition matrix + online causal forward filter). **OptionsRR's serving path is strictly more sophisticated than Two Sigma's published reference.** |
| Bridgewater 2-axis lesson? | The axes (growth × inflation) are **macroeconomic and orthogonal by construction**. For OptionsRR's equity-directional + earnings-agnostic mandate, the equivalent orthogonal axes would be (return-direction × vol-state), not (trend × vol × breadth × dispersion) which are heavily correlated. |
| What's the right thing to add in M1.3? | (i) Substrate-feed the historical pipeline from the lake instead of live ORATS+UW for backfill/research. (ii) Optionally expose the 4 input *features* (trend / vol / breadth / dispersion) as observable fields on a `RegimeFeatures` contract — useful for quant hypothesis conditioning at M3.x — but keep the primary classifier output as the existing 5-label `RegimeState`. (iii) Add the calendar helpers (`days_to_nearest_monthly_expiry` + `is_opex_week`) as scalar fields on `MarketState`, not as part of regime. |

### 3.7 Implication for path selection

The industry evidence **strongly disfavors path (d)** (greenfield 4-axis replacing the 5-label classifier):
- Discards a working HMM+LightGBM artifact more sophisticated than Two Sigma's public reference.
- Conflates *features* (the 4 axes) with *classifier output* (discrete state).
- Forces a LOCK-001/002/003/006 revision for no clear edge gain.

The industry evidence **favors a hybrid of (a) and (b)**:
- Keep the existing 5-label `RegimeState` + `agents/regime.py` serving path (the trained artifact survives).
- Substrate-feed the historical pipeline (the lake-fed rewrite portion of (b)).
- Add a sibling `RegimeFeatures` contract carrying the 4 axes as **observable inputs**, not as a competing classifier.
- Add calendar helpers to `MarketState`.
- Defer any "replace the 5-label classifier" decision to a future milestone (post-M3.x), only if quant hypotheses demonstrate the structured-axis output materially improves Sharpe.

You are not required to follow this synthesis — disagree if the evidence in the repo warrants. But you must address it explicitly in your opinion.

---

## §4 — Master-plan anchors

- **S02 architecture**: regime is a Layer-3 service feeding Risk/Execution; substrate-fed (lake-first, live-feeds-deprecated).
- **S07 substrate**: `optionsrr-research-lake` is the canonical historical substrate. Live feeds (`ORATS /tickers /cores`, UW spot-exposures) remain for runtime-of-day but the historical backfill source is the lake.
- **OD-A (locked)**: regime service is **earnings-agnostic** — equity-directional only, no MOS, no earnings-aware v1.
- **OD-B**: two-tier S3 + Mac-mini-cache (lake → mini-cache → in-process).
- **OD-C**: raw+Parquet substrate (transcoded by M1.5 ingest service).
- **OD-D**: single bucket + facade (M1.4 `query_lake.py`).
- **LOCK-045** §(b): regime service is a service-layer consumer of `query_lake.*` (M1.4 facade), not a direct lake reader long-term. Per the task-list brief, the M1.3 acceptable shortcut is to consume `massive_indices_lake.load_indices_raw()` directly **until M1.4 lands**.
- **LOCK-038**: LLM authority boundary — regime classifier is deterministic numeric, not LLM-judgment.
- **LOCK-040**: per-quant charter — Q-A/Q-B/Q-C consume regime state but do not own it.
- **M2.3 PR-L3-Risk-001** will gate trade vetos on the regime output — accuracy directly drives veto correctness.
- **M3.x** quants self-generate hypotheses conditioned on regime axes; regime is the conditioning variable for hypothesis-batch dispatch.

---

## §5 — Four candidate paths

### Path (a) — New ADDITIVE 4-axis service
- New module: `src/optionsr/regime/axis_state.py` (or `services/regime_axis.py`).
- Emits **4-axis state** (trend / vol / breadth / dispersion) plus `days_to_nearest_monthly_expiry` + `is_opex_week`.
- Existing `agents/regime.py` + 5-label `RegimeState` golden contract **untouched** (still serves HMM/LightGBM v0.1.0).
- Two regime surfaces coexist; distinct names; distinct contracts.
- Lake-fed from `massive_indices_lake.load_indices_raw()` for historical features; live `MarketState` retained for current-bar.
- **Pro**: zero-risk to existing serve path; LOCK-001/002/003/006 untouched; ship-fast.
- **Con**: two regime surfaces is technical debt; downstream (M2.3 Risk, M3.x quants) must decide which to consume; coherence question.

### Path (b) — Lake-fed `market_state_producer.py` rewrite
- Rewrite the PARKED `market_state_producer.py` to consume `massive_indices_lake.load_indices_raw()` instead of live ORATS+UW.
- `MarketState` contract preserved as-is (LOCK-010 sealed).
- `RegimeState` 5-label contract preserved.
- M1.3 = "fix the parked file in-place; substrate-feed the existing pipeline."
- Live feeds (`ORATS /tickers /cores`, UW) still needed for current-bar — would coexist with lake-fed historical.
- **Pro**: zero new contracts; existing HMM+LightGBM model already trained; LOCK-006 gates already pass; closes the parked-file overhang.
- **Con**: doesn't add the 4-axis surface the original brief envisioned; UW GEX (`gex_total`, `gex_cp_ratio`) is NOT in the lake yet (lake has stocks bars + indices bars + ORATS strikes raw zips, no UW spot-exposures); requires keeping live UW.

### Path (c) — Dispatch PR-CLEAN-002 first, M1.3 after
- Pause M1.3.
- Dispatch PR-CLEAN-002 next — its §4 retires `market_state_producer.py`.
- Then draft M1.3 against the clean post-cleanup state with full context on what survives.
- Sequencing: PR-CLEAN-002 → M1.3 → M1.4.
- **Pro**: cleanest post-substrate baseline; no ambiguity about what stays.
- **Con**: PR-CLEAN-002 is broad-cleanup (likely retires more than just `market_state_producer.py`); M1.3 slips by one milestone; doesn't itself decide the 4-axis-vs-5-label question.

### Path (d) — Original greenfield 4-axis (relocate existing)
- Proceed with the original brief verbatim — greenfield 4-axis service at `agents/regime/state.json` + `agents/regime/*` with trend/vol/breadth/dispersion + opex helpers.
- Existing `agents/regime.py` + `RegimeState` golden contract get **renamed/relocated** (e.g. `agents/regime_v0/regime.py`, `RegimeState_v0`).
- New `RegimeState` becomes the 4-axis structured contract.
- **Pro**: matches original task-list brief; structured-axis output is richer than 5-label for downstream conditioning; cleaner long-term shape.
- **Con**: invalidates the trained HMM+LightGBM artifact (`current_paper.regime_v0_1_0`); requires full re-train against new 4-axis targets; touches LOCK-001/002/003/006 (contract-rename = LOCK-revision); biggest delta to merged state.

---

## §6 — Decision framework — what your opinion must address

For each path (a)/(b)/(c)/(d), score on the following axes. Provide a numeric 1–5 score + 1–3 sentence rationale per cell. Then pick a winner.

### 6.1 Accuracy axes
| # | Question |
|---|---|
| A1 | Does the chosen contract shape (5-label vs 4-axis) better condition downstream M2.3 Risk vetos? |
| A2 | Does the chosen path preserve, retrain, or invalidate the validated HMM+LightGBM v0.1.0 artifact (LOCK-006 gates already pass)? |
| A3 | Does lake-fed historical + live current-bar produce a more accurate state than live-only? Does it introduce point-in-time leakage risk? |
| A4 | Can the chosen path actually compute trend / vol / breadth / dispersion from just `massive_indices_lake` (indices bars only — no per-name cross-section yet)? Note: `massive-stocks` lake exists but is incremental top-up only at this point; full breadth/dispersion needs the cross-section. |
| A5 | Does the chosen path obey LOCK-007 import boundaries (data → agents → sleeves) without inversion? |

### 6.2 Profitability axes
| # | Question |
|---|---|
| P1 | Which path lets the M3.1 quants (Q-A/Q-B/Q-C) activate fastest? (Regime is their conditioning variable.) |
| P2 | Which path lets first paper trade (M3.4) fire fastest with acceptable veto quality? |
| P3 | Which path best supports the OD-A earnings-agnostic equity-directional thesis (IV term-structure / IV rank MR / RV-vs-IV / skew / gamma-dealer / cross-sectional dispersion hypothesis batches)? |
| P4 | Which path best supports cross-sectional dispersion hypotheses (which require breadth + dispersion features that the 4-axis shape natively carries)? |
| P5 | Which path minimizes risk of model-rewrite cost between M1.3 and M3.x (i.e., minimizes the chance we redo regime work after first paper trade)? |

### 6.3 Execution axes
| # | Question |
|---|---|
| E1 | LOCK-006 ship-rule cost. Does this path require new training-gate definitions for a 4-axis output? (LOCK-006 was written for 5-label single-discrete.) |
| E2 | LOCK-001/002/003 revision cost. Does this path touch sealed locks? |
| E3 | Day-count to M1.3 merge under each path. (M1.x quarter has 55-80 working days total; 3 of 6 milestones landed in one session day so far.) |
| E4 | Reversibility — if the chosen path turns out wrong after M2.3 Risk wires, how hard is the rollback/redo? |

---

## §7 — Specific questions you must answer in §7.A

A. **Do you recommend (a), (b), (c), (d), or a hybrid (e.g. a+b per §3.7)?** State unambiguously. If hybrid, name the components explicitly.

B. **If (d), which specific 4 axes?** Validate or contest the brief's trend/vol/breadth/dispersion. Defend or revise. Specifically:
   - Should `vol` be ATM IV-rank, realized-vs-implied spread, or VIX-term-structure?
   - Should `breadth` use ^TICK/^TRIN/^ADD only, or also IWM/SPY cross-section?
   - Should `dispersion` use index-of-indices dispersion or per-name realized-vol dispersion?
   - Is `trend` SPX-only or SPX+NDX+RUT consensus?

C. **If (a), what coexistence rules?** Should downstream consume both, choose one, or ensemble? Who picks?

D. **If (b), what's the UW-GEX substitute path?** UW spot-exposures aren't in the lake yet. Options: keep live UW for that field; add a UW-snapshot writer in M1.x; drop `gex_*` from `MarketState`; defer to M1.4 facade.

E. **What's the impact on M1.4 query_lake facade?** The original brief lets M1.3 read `massive_indices_lake` directly to avoid blocking on M1.4. Is that the right call, or should M1.3 wait for M1.4 to land first?

F. **What's the impact on M2.3 PR-L3-Risk-001 (the gating consumer)?** Risk vetos consume the regime output. Which path produces vetos with the highest precision and lowest false-positive trade-blocks?

G. **What's the impact on the three quants (M3.1)?** Q-A/Q-B/Q-C each propose hypotheses conditioned on regime. Which contract shape gives them the most differentiated hypothesis-space?

H. **Confidence**: state your overall confidence in your recommendation (high / medium / low) and the strongest counter-argument against it.

---

## §8 — Hard constraints (cannot be violated by your recommendation)

1. OD-A locked: equity-directional only, **earnings-agnostic v1**, no MOS, no earnings-aware features in M1.3.
2. OD-B locked: lake → Mac-mini-cache → in-process, two-tier.
3. OD-C locked: raw+Parquet substrate, transcoded by M1.5.
4. OD-D locked: single bucket + facade.
5. LOCK-038 LLM authority boundary: regime classifier is deterministic numeric, no LLM judgment.
6. LOCK-040 per-quant charter: quants consume regime, do not own it.
7. LOCK-045: regime service is a service-layer consumer of `query_lake.*` (facade) — direct `massive_indices_lake` read is a shortcut, not a long-term contract.
8. LOCK-007 import boundary: `data/` ← `agents/` ← `sleeves/` ← `signals/` (no inversion).
9. No new banned-word usage (the 8-letter word starting with "promo"); use "advancement gate" / "LOCK-N gate".
10. No AI attribution in any deliverable (no `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`).
11. Mac mini = autonomous-fund execution host; MacBook Pro = development. The regime service must be runnable from Mac mini (08:30 ET pre-market SLA from M1.5.5).
12. Lake-relative manifest key per K43 — applies to any new writer you might propose.

---

## §9 — Output format

Deliver as Markdown file at:
`/Users/charleslyding/Documents/Projects/optionsrr/PR-REGIME-001_fugu_opinion.md`

Use this skeleton:

```
# PR-REGIME-001 Fugu Opinion
**Date**: 2026-06-26
**Reviewer**: sakana fugu (codex CLI)
**Base**: main@4a5cfd8
**Scope**: M1.3 PR-REGIME-001 path selection

## §A Recommendation
<one of (a)/(b)/(c)/(d) OR a named hybrid, one sentence>

## §B Industry-practice anchor
<one paragraph: do you agree or disagree with the §3.7 synthesis? cite specific shops/papers/repo evidence>

## §C Decision-Framework Scoring
### C.1 Accuracy
| Axis | (a) | (b) | (c) | (d) | Notes |
|---|---|---|---|---|---|
| A1 | … | … | … | … | … |
| … | | | | | |

### C.2 Profitability
<same table for P1-P5>

### C.3 Execution
<same table for E1-E4>

## §D Answers to §7.A-H
<one paragraph per question>

## §E Strongest counter-argument
<the best case against your recommendation>

## §F Confidence
<high/medium/low + why>

## §G Open questions for operator
<anything you cannot decide without operator input>
```

---

## §10 — How to investigate

You have read access to the repo. Run:

```bash
cd ~/Documents/Projects/optionsrr

# Existing regime serve path
sed -n '1,80p' src/optionsr/agents/regime.py
sed -n '1,120p' src/optionsr/data/market_state_producer.py
cat tests/contracts/golden/RegimeState.json
cat tests/contracts/golden/MarketState.json
cat src/optionsr/sleeves/_regime/spec.yaml
cat feature_registry/cards/regime_state.yaml

# Substrate readers M1.3 would consume
ls src/optionsr/ingest/massive_indices/
sed -n '1,80p' src/optionsr/ingest/massive_indices/lake.py   # if that's the module name

# Universe + tier definitions
cat config/universe_v2.yaml

# Master-plan anchors
grep -l 'regime' OptionsRR_MasterPlan_v2_S02_architecture.md OptionsRR_MasterPlan_v2_S07_substrate.md 2>/dev/null
grep -A 5 'OD-A' OptionsRR_OD_Resolutions_2026-06-25.md 2>/dev/null

# What consumes RegimeState today
grep -rn 'RegimeState\|regime_label' src/ --include='*.py' | grep -v test | head -30

# What consumes MarketState today
grep -rn 'MarketState\b' src/ --include='*.py' | grep -v test | head -30
```

**Do NOT**:
- Modify any file in the repo
- Create a branch
- Open a PR
- Commit anything
- Suggest changes outside the regime/MarketState scope

**DO**:
- Read aggressively
- Cite specific files + line ranges in your opinion
- Be opinionated — the operator wants a recommendation, not a survey
- Disagree with the original brief if the evidence warrants it

---

## §11 — Time budget

20–40 minutes of investigation. The opinion file should be ≤ 3000 words.

When done, leave the opinion file at the path in §8 and report "opinion written" — operator will read it and synthesize against my own analysis to pick the M1.3 path.
