# LOCK-052 — Charter v3: governance re-basing, data-readiness adjudication, and generated-trial vacations

**Status:** RATIFIED (operator directive, 2026-07-29; the operator's commit of this file to main is the ratification signature per the LOCK-049 ceremony — until committed it binds nothing)
**Authority:** operator (LOCK-049 one-way ratification channel; LOCK-040 amendment 003 — `optionsr_logs/decisions/**` is an operator-only enforcement surface)
**Date:** 2026-07-29

---

## Ratification record

In the working session of 2026-07-29 the operator directed, verbatim:

1. *"I give you full authority to work on all operator/LOCK territory. I believe
   these rules are creating more problems than good. now that you know what the
   project is I want all of those to reflect what the project is supposed to be."*
2. *"we need a complete overhaul to get this done. So what I am hearing is the
   703 data isnt fully done. We need to rewrite all locks and charters."*
3. Offered the choice between in-place rewrite of all decision files and a
   single supersession document, the operator selected **supersession**.

What the project is supposed to be is stated in
`~/optionsrr_tranche2_bundles/WHAT_OPTIONSRR_IS.md` (2026-07-28): an autonomous
quantitative options fund whose near-term success criterion is **one honest
paper fill**, with governance judged by whether it moves toward that.

---

## D1 — Data-readiness gaps registered (the "703 data isn't fully done" ruling)

The research lake's core asset is real (ORATS strikes 2007-01-03 → 2026-06-24;
derived iv_surface v1, validation-gated; Massive bars 2016-07 → 2026-07). The
FEATURE layer the generated hypotheses were designed against was not ready:

- `hvs` ends 2025-06 and is absent beyond a legacy few tickers (verified
  2026-07-29 against the local lake mirror; the 2026-07-10 successor-bucket
  study found no vendor hvs mirror).
- `ivrank` ends 2024-06 — before the standing OOS window begins.
- The `iv_surface` SCHEMA-v2 alpha-candidate columns (LOCK-048 am-002 A1) are
  **not yet derived**; the operator's 2026-07-22 KILL names this as the halt
  reason ("the hv/iv_surface feature columns are not in the lake").

**D1.1** These deficiencies are now REGISTERED as gap entries
`orats-hvs-stale-and-sparse`, `orats-ivrank-stale-and-sparse`, and
`orats-iv-surface-v2-underived` in `config/data_coverage.yaml` (this change
set). Per the registry's own fail-closed rule, registration is the prerequisite
for the retest queue to re-arm when harvests/derivations close the gaps.

**D1.2** No campaign may run on `hvs`, `ivrank`, or `iv_surface` while its gap
entry is open. The loop remains KILLed until the operator lifts it per the KILL
file's own conditions.

---

## D2 — GEN-ivstress-pcs-01 burial re-dispositioned FAIL-PROVISIONAL (data coverage)

The 2026-07-17 burial of `GEN-ivstress-pcs-01` (cemetery trace
`9977fa1e-f6ab-4680-8adb-05a4d6805423`, moratorium to 2027-07-06) was measured
five days after the iv_surface v1 derivation landed and before the SCHEMA-v2
feature layer existed. The operator ruled the July 2026 generated batch ran
before the data was ready.

**D2.1** The gate verdict STANDS as measured (no verdict is overturned by
opinion — DATA_SUFFICIENCY_DISPOSITION rule 1). Its DISPOSITION changes to
FAIL-PROVISIONAL (data coverage): a retest-queue entry
(`optionsr_logs/research/retest_queue.md`, queued 2026-07-29) and a sanctioned
lift (`data/cemetery_lifts.yaml`, `lifted_by: LOCK-052.md`) are recorded in
this change set. The lift arms ONLY when the `orats-iv-surface-v2-underived`
gap closes — verified end-to-end against the live cemetery machinery.

**D2.2** The cemetery row itself is not edited (append-only discipline
preserved).

---

## D3 — Trial vacations for the June–July 2026 generated batch

The generated-family manifest charged 7 campaigns / 27 configurations
(2026-06-16 → 2026-07-21), every one adjudicated before its trigger dataset was
ready (D1). The operator vacates these trials.

**D3.1 Mechanism.** The manifest record and its LOCK-036 monotonic high-water
guard are UNTOUCHED — the counter of trials is never turned back. Vacation is
an **aggregation-time subtraction**: `generated_manifest.load_vacations()`
reads the ratified `vacations:` list in `config/generated_multiplicity.yaml`
and `family_count_including()` subtracts it at gate-read only, floored at zero,
before adding the current campaign's own contribution. Fail-safe direction: a
malformed vacation entry contributes nothing (an invalid vacation can never
lower the deflation). Test coverage:
`tests/agents/research/test_generated_manifest_vacations.py`.

**D3.2 The vacated entries** (each cites its evidence in the config):
`GEN-ivfcst-realized-undershoot` (5), `GEN-ivstress-pcs-01` (4),
`GEN-skewrich-putcredit-h2-01` (4), `GEN-termslope-calm-condor-01` (4),
`GEN-ivrank-elevated-condor-h3` (3), `GEN-rv10spike-dipbuy-cdv-01` (3),
`GEN-hvregime-longput-etf-01` (4) — 27 configurations / 7 campaigns.

**D3.3 Evidentiary honesty.** Four vacations rest on registry-documented
dataset absence (ivfcst blind tail; ivrank/hvs staleness — GEN-ivrank's OOS
window sits entirely past its dataset's end, n_oos = 0). The three iv_surface
vacations rest on the operator's data-readiness ruling: the v1 columns were
derived and validation-gated 2026-07-12/14, but the feature layer the
hypothesis generation was designed against (SCHEMA v2) did not exist. This
distinction is recorded so the statistical record stays honest.

**D3.4 Dedup keys.** The trigger keys of vacated edges remain OCCUPIED in the
generated registry (no re-proposal of the same trigger by a fresh id). Re-runs
happen through the retest queue under the SAME edge_id when the gaps close —
re-testing on completed data, not double-spending trials.

**D3.5 Going forward.** Adding a vacation entry requires a ratified LOCK naming
the data evidence. Removing or editing one RAISES the deflation (fail-safe).

---

## D4 — Governance re-basing (the supersession)

**D4.1** Going forward, LOCK files bind ONLY **authority** (who may write,
decide, ratify what) and **invariants** (what must never happen). That is what
governance is for, and those rules are the reason this audit was possible.

**D4.2** **Empirical parameters** — gate thresholds, window lengths,
multiplicity rules, indicator/window defaults, universe contents, cost-schedule
numbers — are NOT constitutional matter. They live in versioned config, changed
by ordinary PR with a measured before/after. LOCK-040 §D6.1 is UNCHANGED: no
LLM may set a number that becomes an OrderSpec field, sizing multiplier, risk
limit, gate threshold, or gate-scored feature — parameter changes are proposed
with derivations and the operator sets the value.

**D4.3** **Appendix A is the complete disposition schedule** for the 110
pre-existing decision files, produced by reading every file in full and
adversarially verifying every demotion (110 classified; 86 demotions checked;
3 corrected in the keep direction, honored in the schedule):

- **A.1 BINDING (24 files)** — authority/invariant records, unchanged in force.
- **A.2 SPLIT (41 files)** — their authority/invariant clauses stay binding;
  their pinned empirical parameters are demoted to config-tier (the numbers
  remain in force as *current config values* until changed by ordinary PR — no
  parameter changes are enacted by this LOCK).
- **A.3 HISTORICAL (45 files)** — records of past events with no
  forward-binding force; preserved verbatim and hash-pinned.

**D4.4** Nothing in this LOCK edits any prior file. Byte-immutability of the
ledger (LOCK-049, LOCK-040 am-004) is preserved; demotion is a reclassification
of FORCE, not a rewrite of RECORD.

**D4.5 Under-review register.** The following are explicitly UNDER REVIEW and
no session may treat them as settled: the four-metric ship rule as a production
conjunction (candidate: ranking function for a fixed-slot tournament); the
1-year confirmatory window; the multiplicity aggregation mode; the gate's
question itself (candidate: survivability — "can this position, at this size,
hurt me more than I have pre-committed to lose?" per WHAT_OPTIONSRR_IS §4); the
roster's per-structure economics (Task 1). Resolving any of these requires the
operator, with evidence.

**D4.6** `CLAUDE.md` is rewritten under the same grant as the Charter v3
session brief, separating WHAT EXISTS from WHAT IS BINDING from WHAT IS UNDER
REVIEW. `CLAUDE.md` remains an operator-only surface (LOCK-040 am-003).

**D4.7 Charters.** The 30 v1 strategy charters remain CLOSED-historical
(LOCK-034 D5) and hash-pinned until a future unpinning ceremony. The v2 system
etchings (`feature_registry/strategy_charter_v2/`) are system SPECIFICATIONS,
not governance — they remain live specs. Per-quant charters (LOCK-040) are
authority and remain binding.

---

## D5 — Priority doctrine

Every task is ordered by whether it moves toward a fill. The standing order:
(1) the economics screen (gross expectancy per structure/tier/DTE, vendor-
calibrated friction overlay); (2) the condor cost-model fix; (3) one strategy
end-to-end to a paper fill; (4) a portfolio layer before a second strategy;
(5) feedback of realized fills into research. Governance work is undertaken
only for authority/invariants, and never ahead of items (1)–(3).

---

## Appendix A — Disposition schedule (110 decision files)

### A.1 — BINDING (authority/invariant; unchanged in force)

- `DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md` (invariant) — coverage-blind FAILs route to the retest queue; the loop may never lift a moratorium; lifts only via the operator-merged lifts file; re-arm fails closed; cemetery rows append-only.
- `LOCK-001.md` (authority) — three-group structure, per-guild write ownership, cross-group interface restrictions, Board PASS-to-merge on promotion PRs.
- `LOCK-003.md` (authority) — change-control channel for every cross-group interface: @stable_contract signature changes require a new LOCK in the same PR.
- `LOCK-004.md` (authority) — Hypothesis Agent zero-trading-authority boundary: idea generation may never place orders, size positions, or mutate the registry.
- `LOCK-011.md` (authority) — sole-writer rule and append-only monotonic semantics of the global trial counter feeding the DSR multiplicity penalty.
- `LOCK-015.md` (authority) — standing authorization for @stable_contract MarketState v1.2.0; further mutation requires a successor.
- `LOCK-023_strategy_charter_immutability.md` (authority) — amendment channel for strategy charters: hash-pinned, editable only via a decision record citing LOCK-023.
- `LOCK-029_amendment_001_runtime_stack_umbrella.md` (authority) — runtime trading stack deterministic-forever authority class; promote.py sole writer of the strategy allowlist; single-writer stores.
- `LOCK-029_broker_stack_closure.md` (invariant) — cert-sandbox-only broker boundary; no live-order path without a future ratifying LOCK; banned-import list.
- `LOCK-030.md` (authority) — paper-tier autonomy boundary: who may promote what; the loop's hard prohibition from current_live.
- `LOCK-030_amendment_001_operator_squash_merge_promotion.md` (authority) — entry to current_paper only via operator squash-merge of an allowlisted promotion PR with merged-manifest verification.
- `LOCK-031_gate_fix_uniqueness.md` (invariant) — at most one event per (ticker, trade_date) in campaign trigger builds.
- `LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md` (invariant) — multiplicity counters are a monotonic high-water mark never reduced; evidence refs never force-written; VOID adjudications recorded.
- `LOCK-035_amendment_002_sigma_sr_units_and_dsr_disclosure.md` (invariant) — per-event units contract for trial_sharpes with fail-closed guard; mandatory SIGMA_SR_BASIS_NOTE disclosure on every DSR surface.
- `LOCK-036_generated_manifest_durability.md` (invariant) — durability, sole-writer, monotonic high-water, fail-closed semantics of the generated-family trial counter.
- `LOCK-040_amendment_003_enforcement_surfaces_operator_only.md` (authority) — `.github/**`, `.claude/**`, `CLAUDE.md`, `optionsr_logs/decisions/**` are operator-only.
- `LOCK-040_amendment_004_ledger_forward_integrity.md` (invariant) — no lock_manifest.txt line is removed or re-pinned without an in-repo citation via a sanctioned channel.
- `LOCK-040_per_quant_charter.md` (authority) — per-quant charter regime: four authority classes, write-scope invariants, charter ratification gate, fund-wide LLM zero-authority defaults incl. §D6.1.
- `LOCK-041_quant_worktree_infra.md` (authority) — PR-only path to main, operator-only squash-merge, two-point write_scope enforcement, append-only registry.
- `LOCK-046_regime_feature_surface.md` (authority) — regime @stable_contract v1.0.0 surfaces; the LOCK-006 classifier's sole authority over the discrete regime label.
- `LOCK-048_amendment_006_strikes_ext_reopen_exemption.md` (invariant) — lake-writer overwrite semantics: strikes_ext-only directional reopen with four unrelaxable hard refusals.
- `LOCK-049_one_way_ratification_channel.md` (authority) — only ratified LOCKs bind; plans propose; LOCK byte-immutability; the ratification ceremony. (Byte-immutability as applied to *empirical records outside decisions/* is on the D4.5 under-review register.)
- `LOCK-050_ledger_ratification_completeness.md` (authority) — ledger-hygiene law: registry-correction exception; no ACTIVE amendment on a non-ACTIVE base; CI enforcement.
- `SEQUENCE_NOTE_LOCK-047_reserved.md` (authority) — LOCK number 047 reserved for the Data Validation Doctrine.

### A.2 — SPLIT (authority/invariant clauses stay binding; pinned empirical parameters demoted to config-tier)

- `GENERATIVE_HYPOTHESIS_2026-06-12.md` (mixed) — keep: operator-only arming, human-LOCK roster boundary, no-execution/no-evasion invariants. Demote: generator rate/cadence numbers.
- `LOCK-002.md` (mixed) — keep: promote.py sole writer of models/registry.yaml; LOCK-per-transition promotion ceremony. Demote: none material.
- `LOCK-005.md` (mixed) — keep: single-source cost rule (every cost assumption flows from config/costs.yaml; no inline cost numbers). Demote: the cents values themselves (re-derive against tastytrade + Alpaca).
- `LOCK-006.md` (mixed) — keep: classifiers exempt from the ship rule; hard-fail quarantine; change-control. Demote: 0.10 nats / AUC 0.60 / K=5 / 70-60% tiers.
- `LOCK-007.md` (mixed) — keep: two-layer architecture, one-way imports, no-broker-calls-from-signals, roster-change-only-via-LOCK. Demote: the 12-sleeve v1 roster contents (already retired by LOCK-034).
- `LOCK-008.md` (mixed) — keep: indicator intake disqualifiers, merge rate limit existence, non-redundancy rule. Demote: the specific rate numbers.
- `LOCK-009-v2.md` (parameter) — keep: the CI hash-pin routing (universe_lock.yml is a live required check pinning config/universe_v2.yaml per this file). Demote: the universe/endpoint choices.
- `LOCK-009.md` (mixed) — keep: human-only, auditable re-lock channel for the trading universe. Demote: universe contents.
- `LOCK-012.md` (mixed) — keep: sole-legal-writer and bucket-separation for the ORATS vendor mirror. Demote: bucket name/layout/universe pins (substrate facts).
- `LOCK-013.md` (mixed) — keep: sole-legal-writer over frac_diff blocks (CI trailer), read-only consumers, universe-version binding. Demote: ADF 0.01 / FFD 1e-5 / 41-point grid / min-obs 20.
- `LOCK-014.md` (mixed) — keep: sole-legal-writer and sha256 idempotency contract for the Massive historical prefix. Demote: layout/schema/rate details.
- `LOCK-016.md` (mixed) — keep: permanent ban on look-ahead/unverifiable indicators; the parity-test admission mechanism. Demote: the four criterion constants.
- `LOCK-017.md` (mixed) — keep: primary/meta-labeler separation (confluence outputs never primaries); feature-slot accounting. Demote: slot counts.
- `LOCK-018.md` (mixed) — keep: sole-source-of-truth + Board-ratification for threshold changes. Demote: the promotion-threshold numbers and grade-cap schedule.
- `LOCK-025_phase0_gate_hardening.md` (mixed) — keep: structural gate rules (sigma_SR scaling as method, power-guard existence, haircut reporting). Demote: the numeric thresholds.
- `LOCK-027_validation_recalibration.md` (mixed) — keep: single-source-gate rule (§7 — a gate constant is never a code literal). Demote: the four ship constants, window, and multiplicity numbers → config, all on the D4.5 under-review register.
- `LOCK-028.md` (mixed) — keep: cert-only hard-assert, credential hygiene, append-only activity log. Demote: operational parameters.
- `LOCK-032.md` (mixed) — keep: registry sole-writer for claude_models, operator-only flag flips, never-log-the-prompt. Demote: model names/retry counts.
- `LOCK-034_charter_v2.md` (mixed) — keep: mission, book-taxonomy governance, broker safety asserts, v1-closed/v2-open regime, D2 system-primaries doctrine, D7 recommendations-only branch. Demote: empirically chosen roster/sleeve contents (now config-tier per this LOCK).
- `LOCK-035_amendment_003_r5_payoff_transport.md` (mixed) — keep: one family / one trial / one increment rails; INCONCLUSIVE labelling; ratified-before-run. Demote: R5 study constants.
- `LOCK-035_generated_family_multiplicity.md` (mixed) — keep: n_study sourcing mechanism and ordering/separation invariants. Demote: the aggregation mode choice (config; under review).
- `LOCK-040_amendment_001_research_governance.md` (mixed) — keep: mandate lock-in, hypothesis-before-data, append-only files, idle-by-default. Demote: saturation numbers.
- `LOCK-040_amendment_002_fable5_reactivation.md` (mixed) — keep: amendment-gated model transitions, operator ratification, fallback logging. Demote: model identities.
- `LOCK-042_retire_guilds.md` (closure) — keep: D3 single-source-of-truth rule and D11 Sense-2 surface distinction (cited by live governance). Rest historical.
- `LOCK-045_amendment_002_vendor_mirror_bucket.md` (mixed) — keep: enumerated writers/readers, facade-never-reads-mirror, write-once immutability. Demote: bucket specifics.
- `LOCK-045_amendment_003_bucket_successor.md` (mixed) — keep: symbolic bucket access (constant-only references; lint-fail on literals) and no-LOCK-body-rewrite doctrine. Demote: bucket name.
- `LOCK-045_research_lake_substrate_and_facade.md` (mixed) — keep: facade-sole-entry for research-lake reads, RW/read-only IAM split, freshness-breach refuse-to-arm, operator-only writes. Demote: substrate specifics.
- `LOCK-048_amendment_001_cores_summaries_universe.md` (mixed) — keep: research-path data-ingress doctrine (S3 lake exclusively; no vendor API calls until paper/live) and iv_surface provenance rails. Demote: dataset windows.
- `LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md` (mixed) — keep: derived-dataset integrity rails (PIT joins, byte-stability, role-based multiplicity discipline, halt-on-overrun). Demote: column formula constants.
- `LOCK-048_amendment_003_publish_ceilings.md` (mixed) — keep: publish jobs HALT (never degrade) at operator-ratified ceilings. Demote: the ceiling numbers.
- `LOCK-048_amendment_004_realized_vol_family.md` (mixed) — keep: formula-is-the-pin amendment channel, no silent additions, operator-only lake writes. Demote: formula constants.
- `LOCK-048_amendment_005_df2_strikes_field_recovery.md` (mixed) — keep: never-rewrite-frozen-partitions rail, propose-vs-bind channel, pin-then-amend. Demote: field lists.
- `LOCK-048_quant_army_activation_and_strikes_universe.md` (mixed) — keep: predicate-derived (never hardcoded) strikes-chain membership; spawn-stamp identity. Demote: activation parameters.
- `LOCK-051_IND10_indicator_discovery_charter.md` (mixed) — keep: discovery-only status, no Board/promotion path, no campaign until P1–P9 ratified. Demote: study constants.
- `ORATS_AUDIT_2026-05-24.md` (mixed) — keep: the universal CI schema-drift gate as standing mechanism. Rest is point-in-time audit record.
- `PHASE0_RULINGS_2026-07-16.md` (closure) — keep: ruling 4 (a Stage-A grid mixing anti-correlated statistic families in one BH family needs a LOCK-027 amendment BEFORE it runs — found nowhere else). Rest historical.
- `SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12.md` (mixed) — keep: family-wise selection and trial-counting of the disclosed peek. Demote: the threshold grid.
- `STRATEGY_006_SLEEVE_A_BETA_ALPHA_2026-06-03.md` (closure) — keep: nothing mechanical, but note the trend-direction closure it announces is NOT in the cemetery (verifier finding) — if that family closure should bind, it needs a cemetery row, not this file.
- `SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10.md` (mixed) — keep: policy-not-roster prereg form; fail-LOUD no-fallback; live citation for three v2 etch pins. Demote: policy constants.
- `ZERO_DTE_DATA_EXPANSION_2026-06-04.md` (closure) — keep: the operator vendor rule (options data = ORATS only; Massive options declined). Rest historical.
- `ZERO_DTE_DATA_FOUNDATION_2026-06-04.md` (mixed) — keep: proxy data always flagged, never impersonates real SPX intraday. Demote: capture parameters.

### A.3 — HISTORICAL RECORD (no forward-binding force; preserved verbatim, hash-pinned)

- `INDICATOR_FRESH_REBUILD_2026-06-03.md`, `LOCK-010.md`, `LOCK-019.md`,
  `LOCK-020.md`, `LOCK-022.md`, `LOCK-023_amendment_001_strategy_005_card_reconciliation.md`,
  `LOCK-023_amendment_003_strategy_005_vrp_threshold_recal.md`,
  `LOCK-023_amendment_004_strategy_005_band_loosening.md`,
  `LOCK-023_closeout_all_30_strategies_etched.md`, `LOCK-024_decision_record.md`,
  `LOCK-026_strategy_005_deprecation.md`, `LOCK-038_folded_into_LOCK-040.md`,
  `LOCK-043_amendment_001_security_master_and_fundamentals.md`,
  `LOCK-043_intrinio_substrate_and_regime_service.md`,
  `PRICE_CHANNELS_INDICATOR_2026-06-10.md`, `SEQUENCE_NOTE_LOCK-021_reserved.md`,
  `SEQUENCE_NOTE_LOCK-033_vacated.md`, `SHIP_RULE_YAML_PIN_2026-07-17.md`,
  `SLEEVE_A_DATA_CORRECTION_RERUN_2026-06-03.md`,
  `STRATEGY_005_BAND_SENSITIVITY_2026-05-25.md`, `STRATEGY_005_BASE_EDGE_SWEEP_2026-05-26.md`,
  `STRATEGY_005_LOCK_018_GATE_2026-05-25.md`, `STRATEGY_005_LOCK_018_GATE_2026-05-25_LIVE.md`,
  `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_BANDS.md`,
  `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_L1WIRED.md`,
  `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_RECAL.md`,
  `STRATEGY_005_MANAGEMENT_KNOB_SWEEP_2026-05-26.md`,
  `STRATEGY_005_PRIMARY_RULE_SUBSET_AUDIT_2026-05-26.md`,
  `STRATEGY_005_REGIME_COVERAGE_2026-06-03.md`, `STRATEGY_005_UNHOLD_2026-05-24.md`,
  `STRATEGY_005_VRP_SENSITIVITY_2026-05-25.md`,
  `STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`,
  `STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`,
  `STRATEGY_006_SLEEVE_A_TREND_2026-06-03.md`,
  `STRATEGY_006_SLEEVE_A_UNDERLYING_DIAGNOSTIC_2026-06-03.md`,
  `TRENDSPIDER_INDICATORS_2026-06-04.md`, `UNIVERSE_LOCK_001_strategy_005_pilot_23.md`,
  `ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md`,
  `ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md`,
  `ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md`,
  `ZERO_DTE_DELTA1_MOMCONT_TRIAL_RESULTS_2026-06-05.md`,
  `ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md`,
  `ZERO_DTE_NEARMISS_OOS_RESULTS_2026-06-08.md`,
  `ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`,
  `ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md`

  These are prereg/results records, v1-strategy artifacts (whole charter set
  closed by LOCK-034 D5), superseded/vacated records, and one-shot build
  authorizations. Dead-hypothesis closures they announce continue to bind
  through `data/cemetery.parquet` — the enforcement mechanism — not through
  these files.

---

## Classification provenance

Produced 2026-07-29 by an 8-reader full-text classification of all 110 files in
`optionsr_logs/decisions/`, with every non-keep recommendation adversarially
re-verified against live enforcement surfaces (grep of `src/`, `scripts/`,
`.github/workflows/`, `.claude/hooks/`). 86 demotions checked; 3 corrected
toward keeping (LOCK-009-v2's CI pin; PHASE0 ruling 4; the STRATEGY_006 note),
all honored above. Merged classification data preserved at the session
scratchpad (`lock_classification.json`) and summarized here; the schedule above
is the ratified disposition.
