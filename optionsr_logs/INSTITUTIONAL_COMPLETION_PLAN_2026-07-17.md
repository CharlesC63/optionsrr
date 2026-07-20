# OptionsRR — Institutional-Grade Completion Plan (literature-grounded)

> **⚠️ SUPERSEDED (2026-07-18, SESSION-13).** Folded into the single living master plan
> **`optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`** (repo-state-audited + expert-verified). The literature keys (§6) and
> methodology derivations here remain the canonical source for the §1 A–H upgrades; the master plan carries
> their current build status. Read the master plan for current state and the forward plan.

**Date:** 2026-07-17 · **Status:** Proposed for operator adoption · Sits above
`CONSOLIDATED_PLAN_2026-07-16.md` (research side → GATE 5) and
`PROJECT_COMPLETION_PLAN_2026-07-17.md` (whole-project arcs). This document
grounds the completion roadmap in the academic literature (Consensus + alphaXiv
deep research, 2026-07-17) and turns the 5 operator recommendations + the
76-criterion audit gaps into a concrete, cited build plan across all nine arcs.

Literature keys are listed in §6. Inline tags like `[Nikolopoulos-26]` reference them.

---

## 0. Framing — what "institutional-grade" honestly means here

Two things are simultaneously true, and the plan must hold both:

1. **The methodology backbone is at or above institutional practice** (re-audit
   2026-07-17: EXCEEDS 9 / MEETS 25 / PARTIAL 37 / GAP 3 after today's merges).
2. **"Institutional-grade" is not only methodology.** ~19 of the remaining gaps
   are *structural residual* — single-operator scale, data breadth, no true OOS
   until paper/live, and an independent-organization validation function — that
   **no code change retires.** The literature agrees: an audit gives *necessary,
   not sufficient* conditions `[Nikolopoulos-26]`, and index-option edges that
   look real in-sample are "elusive for institutional investors because of
   limited quote size" `[Post-21]`.

So the target is: **an institutional-grade *methodology and governance* around a
single-operator autonomous engine, honest about the scale/data/track-record
ceiling** — with a concrete, funded path to cross it at the paper/live stage.

---

## 1. Literature-grounded methodology upgrades (the research → decisions)

### A. Falsification audit + synthetic negative controls — the pre-deployment gate *(top add)*
The strongest single upgrade, and it exactly formalizes operator recommendation
#3. `[Nikolopoulos-26]` ("Spurious Predictability in Financial ML") runs the
**entire workflow** against **five synthetic null environments** and *falsifies*
the pipeline if it produces significant performance where none exists:
- **A** white noise (pure selection bias), **B** regime-switching volatility
  (improper normalization), **C** bid–ask-bounce friction placebo (does the sim
  monetize microstructure noise?), **D** factor null / zero-alpha (beta
  confound), **E** GARCH(1,1) (HAC inference under vol clustering).
- Verdict: if the walk-forward winner exceeds its Bonferroni-corrected null
  quantile in **any** environment, the pipeline is falsified.
- **Adopt as:** a `falsification_audit` harness the loop runs before any
  survivor is Board-eligible; a strategy is promotion-eligible only if the
  pipeline is *not* falsified. This subsumes and upgrades the synthetic
  negative-control (rec #3) into a binding pre-deployment gate — the literature's
  recommended use `[Nikolopoulos-26]`, and mirrored operationally by AlgoXpert's
  IS/WFA/OOS gates with catastrophic-veto + kill-switch `[AlgoXpert-26]`.

### B. Effective multiplicity (K_eff) + selection-inflation (ΔZ) — the principled effective-N
This is the *correct* form of the data-gated effective-N (rec #1) and directly
implements López de Prado's "determine the number of essentially independent
trials and the variance across those trials" `[LdP-18]`:
- **K_eff = (tr Σ)² / ‖Σ‖_F²** over the correlation matrix of trial statistics
  (1 = perfectly collinear, K = independent) `[Nikolopoulos-26]`. This replaces
  the naive cumulative trial count in DSR deflation.
- **ΔZ = Z\*_IS − Z\*_WF** (absolute magnitude gap) as the primary, parameter-free
  selection-inflation diagnostic; report `BIF_stab` for ranking.
- **Adopt as:** feed K_eff-based sigma into `deflated_sharpe(trial_sharpes=…)`
  (the P-1 persistence already lays the data foundation); report ΔZ per campaign.
  Threshold-amplification caveat `[Nikolopoulos-26]`: binarizing continuous
  scores into signals **inflates** effective multiplicity — our system-score
  thresholding grid is exactly this shape, so K_eff must be computed on the
  *signals*, not the raw scores.

### C. Binding multi-path validation — PBO/CPCV as a gate *(rec #1, top architectural decision)*
Today PBO is report-only (P-2). The literature and the operator agree the
highest-trust move is to make it *bind*: reject if PBO exceeds a threshold,
and/or make purged combinatorial CV the binding validation path rather than a
single discovery→OOS split. AlgoXpert's WFA uses rolling windows **with purge
gaps** and **majority-pass + catastrophic-veto** decision gates `[AlgoXpert-26]`;
plateau (parameter-stability) selection over single optima is explicitly
prescribed to avoid overfitting `[AlgoXpert-26]`. **This is a LOCK amendment +
real engineering** and should be gated on an operator LOCK discussion (it
changes the binding validation path).

### D. LLM parametric look-ahead — from detection to *control* *(rec #4)*
The literature is unusually specific and gives us a concrete toolkit beyond the
detection harness we just built (#260):
- **Inference-time suppression:** FinCAD `[Li-26]` (Context-Aware Decoding) names
  "**parametric look-ahead bias**" — the exact term our P-3 flag uses — and
  suppresses the model's memory of historical outcomes *without retraining*,
  cutting in-sample memorized-date returns by up to −67% while leaving OOS within
  0.10 Sharpe of baseline. Directly applicable to our hypothesis generator.
- **Temporal-cutoff discipline:** DatedGPT `[DatedGPT-26]` / ChronoBERT
  `[Chrono-25]` train on data with strict annual cutoffs. We can't retrain a
  frontier model, but we can (i) restrict the generator's mechanism claims to
  **pre-sample (pre-2007) literature**, (ii) prefer **post-training-cutoff OOS
  subsamples** (our #260 harness), and (iii) diversify generators.
- **Anonymization:** Glasserman-Lin `[Glasserman-23]` — strip entity identifiers;
  found the *distraction* effect can exceed look-ahead in-sample.
- **Calibrating nuance (do not over-invest):** ChronoBERT `[Chrono-25]` finds
  look-ahead bias is **modest** in an asset-pricing application; FINSABER
  `[FINSABER-25]` shows LLM edges *deteriorate under broader cross-section +
  longer evaluation* — which our 8,008-ticker / 19-year panel already stresses.
- **Adopt as:** (1) generator diversification (Fable-5 + Opus + a non-Anthropic
  model, ensemble-dedup); (2) FinCAD-style memory-suppression prompt contract on
  the hypothesis agent; (3) mandatory pre-2007 mechanism citation in the prereg;
  (4) keep the #260 post-cutoff subsample as the confirmatory check.

### E. Payoff-transport validation *(rec #2)*
Our edges cite **delta-hedged / straddle** results (Cao-Han: delta-hedged option
returns Sharpe > 2, profitable after costs `[Cao-17]`; short-VRP option selling
`[Clark-19]`), but we trade **defined-risk verticals**. The transport is *not*
free: `[Duarte-24]` shows option-return inference is dominated by **microstructure
biases** ("very noisy option prices"), and `[Post-21]` shows index-option edges
that exist in small-scale are capacity-limited for institutions. **Adopt as:** a
pre-registered validation campaign — reproduce a delta-hedged result (Cao-Han
idio-vol), then re-run it as a vertical at real fills; if it does not transport,
that is Board-visible evidence bearing on the whole strategy class.

### F. Options data hygiene — no-arbitrage quote battery
The standard is **no-arbitrage-based filtering/repair**, not ad-hoc screens:
Cohen et al. repair by minimal LP-bounded changes `[Cohen-20]`; Moussa's
real-time filter adjusts only violating quotes from more-liquid neighbors
`[Moussa-25]`; for short-dated/0DTE chains where spreads dwarf premia, ARIES/SEDEx
treat **bid–ask quotes as the primitive constraint** `[Wizman-26]`. **Adopt as:**
the quote-filter-battery item (in flight) should implement no-arb bounds +
zero-bid/degenerate-IV screens + moneyness/near-expiry screens with per-filter
attrition counts (the friction-placebo null-C in §1.A tests it end-to-end).

### G. Multiple-testing hurdle calibration
- **Harvey-Liu double-bootstrap** t-hurdle for a target FDR, with *differential*
  Type-I/Type-II costs `[Harvey-Liu-20]`; empirical-Bayes work says t-hurdles
  should be **raised substantially** (often > 3.0) under p-hacking `[Zhu-21]`,
  `[Chen-Zimmermann-22]`.
- **BY under dependence:** Benjamini-Yekutieli proves BH controls FDR under
  positive regression dependence (PRDS) `[BY-01]` — the written rationale behind
  the operator's keep-BH (P-5) ruling; revisit only if a grid mixes
  anti-correlated statistic families.
- **Calibrating nuance:** don't over-correct — Chen-Zimmermann `[Chen-Zimmermann-22]`
  show most cross-sectional predictors replicate and shrinkage is only ~10-15%.
- **Adopt as:** report the Harvey-Liu haircut Sharpe (in flight) + a
  trial-count-triggered LOCK to raise the hurdle as the mine-until-dry trial
  population grows.

### H. Model governance — SR 26-2 / independent validation
The U.S. standard modernized in 2026: **SR 26-2 replaces SR 11-7** with a
risk-based, materiality-sensitive framework, and there is now an
SR-26-2-compatible **generative-AI risk-control** framework `[SR262-26]`;
agentic-AI systems need belief-state/forecast/policy validation `[POMDP-26]`.
**Adopt as:** a written model-risk framework doc (three lines of defense:
generator → independent validation → Board/operator), the independent-replication
validator (#261, merged) as the second-line control, and an SR-26-2-style model
inventory + risk tiering once survivors exist.

---

## 2. The complete build roadmap (all nine arcs)

Ordered by dependency; every phase carries the §1 methodology.

### PHASE R — Research engine → first survivor (GATE 5) · arc "Research/discovery" 90%→ship
- **R0 (in flight):** the 6 code-closeable PRs (haircut Sharpe, Lo serial-corr
  Sharpe, quote-filter battery, spread-stress, attrition, repro manifest).
- **R1 — Falsification audit gate (§1.A):** build the 5-null-environment harness;
  wire as a promotion prerequisite. *Top priority; ~1 wk.*
- **R2 — K_eff + ΔZ deflation (§1.B):** compute effective multiplicity on signals,
  feed empirical sigma to DSR, report ΔZ. LOCK-035 amendment. *Activates as
  trials accumulate.*
- **R3 — Binding PBO/CPCV (§1.C):** operator LOCK discussion → promote PBO to a
  gate and/or CPCV as the binding path. *Biggest trust lever; LOCK-gated.*
- **R4 — LLM look-ahead controls (§1.D):** generator diversification + FinCAD
  suppression contract + pre-2007 mechanism citation. *~1-2 wk.*
- **R5 — Payoff-transport campaign (§1.E):** pre-registered Cao-Han→vertical. *~1 wk.*
- **R6 — Data-substrate finish (arc "Data" 85%→95%):** the running iv_surface v2
  / underlying_features / free-mirror jobs complete; coverage stamps land; the
  P1.5 audit re-runs to PASS on the expanded substrate.
- **Exit:** a survivor clears the four-metric gate **and** the falsification audit
  **and** independent replication → operator squash-merge (GATE 5).

### PHASE P — Paper execution runtime · arc "Paper execution" 35%→live-paper
The `agents/broker/` scaffolding (alpaca_adapter, intent, sizing, risk,
reconciliation, monitor) becomes a **wired, validated** L1→L6 Alpaca paper
runtime. Institutional deployment discipline `[AlgoXpert-26]`: execution guards
(spread/leverage), equity circuit breakers, and a **kill switch**; strict
paper-parameter lock (no tuning in paper). Reconciliation + TCA against the
sim's assumed fills (clean-up-cost-aware `[Kolm-21]`). **Trigger:** first survivor
in `current_paper`. *~2-3 wk build.*

### PHASE L — Paper → live (tastytrade, LOCK-029) · arc "Live" 5%→gated
After ~30 sessions clean paper for a strategy: SR-26-2-style model-risk sign-off
`[SR262-26]`, human-signature Board, operator merge, tastytrade cert hard-assert.
Live risk caps + portfolio-level correlation limits. **Reserved behind LOCK-029;
human-gated end to end.**

### PHASE D — Discretionary-support branch · arc "Discretionary" 40%→shippable
Independent of the trading path (recommendations-only, no broker creds,
read-only data — LOCK-034 D7). Finish dashboard/scanner; harden the flow/DP
components; ship as an operator decision-support surface. *Parallelizable anytime.*

### CROSS-CUTTING
- **Generator diversification + data breadth (§1.D/E; the structural-residual
  lever):** multi-model hypothesis generation now; at paper/live, provision live
  ORATS/UW, survivorship-free universe construction, corporate-action-complete
  series, and vintage history — the only route that retires the data-breadth
  residuals.
- **Independent validation function (§1.H):** the #261 validator + a written
  model-risk framework = the second line of defense; a genuinely independent
  human/organization is the honest long-run answer.

---

## 3. Milestone ladder (institutional-grade completion)

| # | Milestone | Arc | Gate |
|---|---|---|---|
| 1 | Loop armed + first clean tick | Research | ✅ done |
| 2 | DONE-LINE 5 (≥3 unattended ticks) | Research | ~days |
| 3 | Falsification-audit gate + K_eff live | Research | R1/R2 |
| 4 | Binding PBO/CPCV | Research | R3 (LOCK) |
| 5 | First survivor clears gate **+ falsification + independent replication** | Research | GATE 5 |
| 6 | Paper runtime wired + validated | Paper | Phase P |
| 7 | 30d clean paper + SR-26-2 sign-off | Live | LOCK-029 |
| 8 | First live trade | Live | human |

Milestones 5-8 are **empirically gated** — sound methodology is necessary, not
sufficient; a null result (no survivor) is a *successful* outcome of the
constitution, and the falsification gate exists precisely to make "no survivor"
the honest, frequent answer.

---

## 4. Honest structural ceiling (what no code closes)
Per the re-audit's 19 structural-residual criteria: binding multi-path is
partly addressable (R3), but per-hypothesis method-matching, a design-choice
multiverse, elevated MHT governance, **independent human peer review + separation
of duties**, frozen-panel **data breadth** (survivorship-free construction,
delisting terminal-return modeling, CUSIP lineage), and a **forward track
record** need organizational scale, broader/vintage vendor data, and real
paper/live outcomes. The literature is explicit that even a passed audit is
*necessary, not sufficient* `[Nikolopoulos-26]` and that index-option edges are
capacity-bounded for institutions `[Post-21]`. This plan closes everything code
and near-term data can close, and **names** the rest as a funding/scale/time
roadmap rather than pretending a merge fixes it.

---

## 5. Immediate execution queue (this drives the next waves)
1. **Now (buildable, no survivor needed):** R1 falsification-audit gate; R5
   payoff-transport campaign; R4 generator diversification + FinCAD contract.
2. **Operator decision:** R3 binding PBO/CPCV — a LOCK discussion (changes the
   binding validation path).
3. **As trials accumulate:** R2 K_eff/ΔZ deflation (LOCK-035 amendment).
4. **On first survivor:** Phase P paper runtime.

---

## 6. References (deep research, 2026-07-17)
- `[Nikolopoulos-26]` Nikolopoulos, "Spurious Predictability in Financial ML" (arXiv 2604.15531, 2026) — falsification audit, 5 synthetic nulls, K_eff, ΔZ.
- `[AlgoXpert-26]` Nguyet et al., "AlgoXpert Alpha Research Framework: IS-WFA-OOS" (arXiv 2603.09219, 2026).
- `[LdP-18]` López de Prado, "A Practical Solution to the Multiple-Testing Crisis in Financial Research" (2018).
- `[Li-26]` Li et al., "Summoning the Oracle to Slay It: Mitigating Look-Ahead Bias with LLMs (FinCAD)" (2026) — parametric look-ahead, inference-time control.
- `[DatedGPT-26]` Yan et al., "DatedGPT: Preventing Lookahead Bias with Time-Aware Pretraining" (arXiv, 2026).
- `[Chrono-25]` He et al., "Chronologically Consistent LLMs (ChronoBERT/ChronoGPT)" (2025) — look-ahead bias is modest.
- `[Glasserman-23]` Glasserman-Lin, "Assessing Look-Ahead Bias in GPT Sentiment" (2023) — anonymization.
- `[FINSABER-25]` Li et al., "Can LLM Investing Strategies Outperform in Long Run? (FINSABER)" (KDD 2026) — survivorship/data-snooping degradation.
- `[Cao-17]` Cao et al., "Option Return Predictability" (RFS 2017) — delta-hedged Sharpe>2 net of costs.
- `[Duarte-24]` Duarte et al., "Very Noisy Option Prices and the VRP" (2024) — microstructure biases dominate.
- `[Clark-19]` Clark et al., "Performance expectations of basic options strategies" (JAM 2019) — short-VRP.
- `[Post-21]` Post et al., "Risk Arbitrage Opportunities for Stock Index Options" (Oper. Res. 2021) — capacity limits.
- `[Cohen-20]` Cohen et al., "Detecting and Repairing Arbitrage in Traded Option Prices" (2020).
- `[Moussa-25]` Moussa, "Arbitrage filtering of option prices: a real-time approach" (Quant. Finance 2025).
- `[Wizman-26]` Wizman et al., "From Arbitrage Removal to Density Extraction (ARIES/SEDEx)" (2026) — short-dated chains.
- `[Kolm-21]` Kolm et al., "A Principled Approach to Clean-Up Costs in Algorithmic Trading" (2021).
- `[Harvey-Liu-20]` Harvey & Liu, "False (and Missed) Discoveries in Financial Economics" (JF 2020) — double-bootstrap t-hurdle.
- `[Zhu-21]` Zhu, "Efficient Detection in Large-Scale Testing" (2021) — raise t-hurdles.
- `[Chen-Zimmermann-22]` Chen & Zimmermann, "Publication Bias in Asset Pricing Research" (2022) — don't over-correct.
- `[BY-01]` Benjamini & Yekutieli, "FDR under Dependency" (Ann. Stat. 2001) — PRDS.
- `[Feng-Giglio-Xiu]` Feng et al., "Taming the Factor Zoo" (JF 2019) — incremental-contribution / Lucky-Factors.
- `[SR262-26]` "Governing Generative AI Across Financial Institutions: an SR 26-2-Compatible Framework" (arXiv 2607.04103, 2026).
- `[POMDP-26]` "Model Validation of Agentic AI Systems: a POMDP-Based Framework" (arXiv 2606.17383, 2026).
</content>
