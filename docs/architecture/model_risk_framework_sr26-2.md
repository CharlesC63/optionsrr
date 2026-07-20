# OptionsRR — Model-Risk Management Framework (SR 26-2 / OCC 2026-13)

**Status:** RULE-adjacent governance doc. Referenced by the master plan §9-H (research-side
SOLIDIFIED), §10A/§10B (paper/live SOLIDIFIED), and §13 (per-arc finish lines) as the single place where
model-risk governance is described and where the structural residuals are *honestly registered*.
**Owner:** operator. **First written:** 2026-07-20 (task A5 / C2).
**Guidance basis:** **SR 26-2 (OCC Bulletin 2026-13)**, effective 2026-04-17, which **supersedes SR 11-7 /
OCC 2011-12** as the current U.S. supervisory guidance on model risk management; cross-referenced to PRA SS1/23.
Any governance text in this repo that still anchors to SR 11-7 alone is citing superseded guidance.

> **Honesty banner.** OptionsRR is a **single-operator autonomous engine**. Several controls this framework
> names — an independent validation *function*, separation of duties, a staffed third line — are
> **organizationally infeasible at this scale**. This document does not claim they are met. It (a) implements
> everything code and process *can* implement, (b) claims the remainder as **approximations with named
> compensating controls and named failure modes**, never as "compliance," and (c) records the upgrade path
> that outside capital / organizational scale would trigger. A passed internal review is *necessary, not
> sufficient*.

---

## 1. Scope — what is a "model" here (the narrowed SR 26-2 definition)

SR 26-2 defines a model as a quantitative method that applies statistical/economic/financial assumptions to
input data to produce a quantitative estimate. Applying that definition to OptionsRR partitions the system
into three governance classes:

| Component | SR 26-2 class | Why | Governed by |
|---|---|---|---|
| **System primaries** — rule-based composite `system_score` from the operator's verified discretionary systems (LOCK-034 D2) | **Control / business rule, NOT a model** | Deterministic thresholded rule; no estimated parameters | §2 conceptual soundness (spec provenance) |
| **Meta-labelers** (per-system XGBoost confirmation) | **Model — IN scope** | Estimated parameters producing a probability | Full §2–§4 lifecycle |
| **Regime classifier** (`regime_v0_1_0`; HMM + LightGBM twin, LOCK-006) | **Model — IN scope**, risk-tier T2 | Estimated; the only entry in `current_paper` | Full lifecycle + inventory (§5) |
| **Deterministic four-metric gate** (`src/optionsr/lib/afml/gates.py`, LOCK-027) | **CONTROL, NOT a model** | A fixed decision rule (`SHIP_AUC_MIN=0.55`, `SHIP_PATH_IC_MIN=0.04`, `SHIP_DSR_MIN=0.95`, `SHIP_SHARPE_MIN=1.0`); no fitted parameters. It *validates* models — it is the repo's operationalization of **effective challenge** | Change-management: constants live ONLY in gates.py, editable only via LOCK-027 amendment |
| **LLM/agentic layer** (`models/registry.yaml` `claude_models`: `hypothesis_agent`, `board_reviewer`, `audit_agent`) | **Explicitly OUT of SR 26-2 scope** (guidance excludes GenAI/agentic AI) | Cannot inherit the model-risk umbrella | **Governed separately — §7** |

The distinction matters: treating the gate as a *control* (not a model) is what lets a single operator claim
effective challenge — the challenger is a fixed, LOCK-pinned rule an LLM cannot override (LOCK-030 D3), not a
second staffed team.

---

## 2. Conceptual soundness (SR 26-2 component 1)

Evidence that each in-scope model is built on sound theory and implemented faithfully:

- **Signal/feature substrate.** The 21 clean-room indicators (13 TOS / 225 sub-parts + 8 TSP / 112) are built
  from verbatim vendor originals (`docs/indicators/originals/`, READ-ONLY) and are **provably look-ahead-free**
  by CI (`tests/indicators/**/test_truncation_invariance.py` — truncation invariance over every sub-part + a
  planted-look-ahead self-test proving the probe non-vacuous). Deviations from originals are documented with
  rationale.
- **Methodology.** AFML locked pipeline (triple-barrier, CPCV, sample weighting, DSR) per the manual §5 as
  amended by LOCK-027. Params are LOCK-pinned, not tunable per-run.
- **Provenance pins.** Every campaign prereg is committed FIRST (git-order discipline) and pins the
  campaign-start HEAD + `config/costs.yaml` sha256, so any promotion is reproducible against a known code/cost
  state (verified by the A2 pre-Board replication prerequisite).

## 3. Outcomes analysis (SR 26-2 component 2)

Evidence that model outputs are checked against actual outcomes before use:

- **The four-metric gate** (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0) with **DSR deflating for
  multiple testing** (Bailey–López de Prado) — the primary outcomes control.
- **Independent replication** (A2, `replication.py`) is a **hard pre-Board prerequisite**: a survivor whose
  artifact does not independently REPRODUCE is parked, never promoted.
- **Falsification audit** (R1) + payoff-transport validation (R5) + multiple-testing haircut surfacing (R2
  when built, Harvey-Liu/Lo) — the methodology §1 A–H controls.
- **Board** — three read-only reviewers (Auditor / Tester / Risk; `docs/architecture/three_groups.md` §6.3);
  all three must PASS to merge a promotion PR.
- **Known limitation (registered, §8):** the entire signal evidence base is delta-hedged/straddle returns; the
  programme trades defined-risk verticals/condors. Outcomes analysis on the *traded payoff* is the R5 campaign
  — until it runs and passes, this is an open outcomes-validation gap, not a closed one.

## 4. Ongoing monitoring (SR 26-2 component 3) — trigger-event revalidation

Models are monitored in production and revalidated on defined trigger events, each with a named revalidation
scope. These triggers wire to the existing fail-loud schema-drift/drift-detection surfaces:

| Trigger event | Detection surface | Revalidation scope |
|---|---|---|
| **Regime flip** | Regime classifier state change | Re-confirm per-system meta-labeler behavior in the new state |
| **ORATS/Massive vendor schema change** | Unknown-column fail-loud gates at every ingest (`ingest/orats/schemas.py`, `ingest/massive/schemas.py`) + the scheduled vendor-schema probe (DATA-9) | Re-derive affected features; re-run the data audit |
| **Universe amendment** | `config/data_coverage.yaml` / universe manifest change (LOCK-048) | Re-run affected campaigns; multiplicity re-accounting |
| **Broker / SDK change** | Pinned SDK (LOCK-028) + banned-imports guard | Re-validate the execution adapter; cert-boundary re-assert |
| **Gate-metric breach in paper/live** | L6 Monitor (CUSUM / Page-Hinkley / SPRT via `river`) | Auto-pause the system; operator review before resume |
| **LLM model version change** | `claude_models` registry pin (§7) | Re-run the look-ahead detection harness (R4); prompt-hash re-pin |

---

## 5. Model inventory + risk tiering (SR 26-2 inventory; the ARCH-10 register)

A living inventory keyed on `models/registry.yaml`. Each in-scope model entry carries: purpose · owner (quant
id) · **risk tier** · validation_status · last_review · lock_ref, with a hash-pinned `model_card.md` whose
limitations/evaluation sections are non-empty. Tiers set the revalidation cadence:

| Tier | Scope | Revalidation cadence | Current members |
|---|---|---|---|
| **T1 — live** | Deployed to `current_live` (real capital) | Every trigger event + monthly | *(none — `current_live = {}`)* |
| **T2 — paper** | Deployed to `current_paper` | Every trigger event + quarterly | `regime_v0_1_0` (LOCK-006 classifier) |
| **T3 — research** | Under campaign; not deployed | On promotion attempt (the gate + Board) | all campaign candidates |

Enforcement (ARCH-10, `[now→LOCK]`): a CI schema test asserts every registry entry carries the inventory
fields, and any registry diff's `lock_ref` must resolve to an existing `decisions/LOCK-*.md`. The 3-tier
classification + cadence is an operator LOCK ruling (staged, then ratified).

---

## 6. Three lines of defense — the honesty register (BCBS-239-style, *as an approximation*)

OptionsRR **approximates** three-lines-of-defense with automation; it does not staff three independent teams.
Claimed as an approximation, with the failure mode named:

| Line | Institutional intent | OptionsRR approximation | Named failure mode |
|---|---|---|---|
| **1st — ownership** | Model developers own risk | The build agents / quants that generate campaigns | Generator optimism |
| **2nd — oversight** | Independent risk/validation function | The **deterministic gate + the Board** (read-only, LLM-cannot-override) + the falsification/replication controls | The gate is a fixed rule (good), but the Board reviewers are LLMs configured by the same operator — not organizationally independent |
| **3rd — assurance** | Independent internal audit | The **operator** + **external adversarial audits (fugu)** | **Third-line independence is the weakest link:** the operator sits in all three lines. Empirically, third-line independence degrades even in fully-staffed firms (Roussy & Rodrigue 2016/2018, *Journal of Business Ethics*) — so a single-operator third line must be treated as a *compensating* control, never as genuine independence. |

**Compensating controls** that make the approximation defensible (all machine-enforced, not promises): the
gate constants are LOCK-pinned and an LLM cannot override a deterministic FAIL (LOCK-030 D3); the registry has
a single legal writer (`scripts/promote.py`) with audit trailers; a live branch ruleset with required checks;
per-quant least-privilege write_scope (LOCK-040/041); a tamper-evident LOCK ledger; and periodic **external**
adversarial audits by fugu (a genuinely independent model, the closest available proxy for an independent
third line). None of these *is* independence; together they bound the harm the missing independence could do.

---

## 7. LLM-agent layer governance (out of SR 26-2 scope → governed explicitly)

SR 26-2 excludes GenAI/agentic AI, so the `claude_models` layer cannot inherit the model-risk umbrella and is
governed here on its own terms:

- **Version pinning.** Each agent role (`hypothesis_agent`, `board_reviewer`, `audit_agent`) pins primary +
  fallback model IDs, adaptive-reasoning level, token/timeout ceilings, and a feature flag in
  `models/registry.yaml` — a change is a reviewable registry diff.
- **No trading authority.** The Hypothesis agent generates specs with **zero trading authority** (LOCK-04);
  the deterministic gate disposes; an LLM Board may BLOCK but cannot override a deterministic FAIL.
- **Look-ahead controls (R4).** FinCAD prompt-suppression contract (omitted key → prompt-hash byte-identical),
  ensemble-dedup, pre-2007 citation prereg field, + the detection harness — bounding the risk that a
  generative agent smuggles future information into a hypothesis.
- **Reproducibility.** Prompt-hash pinning + the reproducibility manifest (config/git/param hashes + seed) so
  an agent-authored campaign is auditable.
- **Spend governance.** The research loop enforces a monthly LLM spend ceiling
  (`RESEARCH_LLM_MONTHLY_CEILING_USD`) that HALTs the loop on breach.

---

## 8. Structural residuals — named, not claimed (the honest ceiling)

These are **NOT met** and no code change closes them. They are the model-risk half of the master plan §5
structural ceiling and are registered here so no reader mistakes automation for organizational independence:

- **Independent human validation function** + **separation of duties** — the operator is developer, reviewer,
  and approver. Approximated (§6), not achieved.
- **Staffed third line / internal audit** — external fugu audits are the compensating proxy.
- **Model inventory maintained by an independent function** — the inventory (§5) is operator-maintained.
- **Elevated MHT governance, spec-curve multiverse, power/Type-II calibration** — partial in code (DSR, PBO,
  Harvey-Liu); the full method-matched multiverse needs research-org scale.
- **Frozen-panel data breadth** — survivorship-free construction, delisting terminal-return modeling, CUSIP
  lineage — needs broader/vintage vendor data.
- **Forward track record** — the only true OOS the constitution can produce; needs real paper/live time.

**Upgrade trigger (recorded).** Taking **outside capital** activates GIPS-style performance substantiation and
investment-adviser books-and-records obligations, and would justify (and fund) a genuinely independent
validation function — the point at which several §8 residuals become both required and affordable.

---

## 9. Governance / policy / process — in writing, self-assessed annually

Per de Jongh et al. 2017 (best-practice validation framework = governance + policy + process, in writing):

- **Governance:** this document + `docs/architecture/three_groups.md` (three groups, three legal interfaces) +
  LOCK-040/041 (authority + write_scope).
- **Policy:** the four-metric ship rule (LOCK-027), the generated-family multiplicity policy (LOCK-035), the
  promotion doctrine (LOCK-030), the broker-stack closure (LOCK-028/029).
- **Process:** research → prereg → backtest → four-metric gate → falsification → replication → Board →
  operator squash-merge (§9/§10 of the master plan).
- **Annual self-assessment scorecard (do this once per year; the framework validates itself):**

  | Question | Where checked | Pass condition |
  |---|---|---|
  | Every in-scope model in the inventory with a non-empty model card? | `models/registry.yaml` + ARCH-10 CI | schema test green |
  | Gate constants unchanged except via LOCK-027? | `gates.py` git history | no non-LOCK diff |
  | All trigger events (§4) wired to a live detection surface? | grep the drift/schema gates | each row resolves |
  | LLM model pins current + look-ahead controls active? | `claude_models` + R4 flags | pins match deployed IDs |
  | Structural residuals (§8) still honestly registered, none silently "closed"? | this doc vs master plan §5 | no drift |
  | External adversarial audit run in the last cycle? | fugu report on file | ≥1 report |

---

## 10. Change log
- **2026-07-20** — first written (task A5 / C2). Anchored to **SR 26-2 / OCC 2026-13** (supersedes SR 11-7).
  Registers the single-operator structural residuals as approximations with named compensating controls.
