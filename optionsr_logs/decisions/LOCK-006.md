# LOCK-006 · Regime Agent validation path uses HMM-likelihood + LightGBM-AUC, not the four-metric ship rule
Date: 2026-05-16
Status: ACTIVE

## Decision

The Regime Agent (Group B, runtime) is a **classifier**, not a strategy. It does not generate trades. It produces a regime label (a discrete state) consumed by strategy sleeves as a feature or as a gate.

Therefore the Regime Agent is NOT subject to the four-metric ship rule (AUC, path-IC, DSR, Sharpe). Applying that rule to a classifier produces nonsense: there is no PnL to compute Sharpe on, no path of forecasts to compute path-IC against, and no trial-manifest interpretation of DSR.

**The Regime Agent's validation path.**

1. **HMM-likelihood gate.** The HMM component (`hmmlearn`) must show out-of-fold log-likelihood improvement vs a single-state baseline on a CPCV split of the 6-vector regime input. Threshold: ≥ 0.10 nats per bar improvement, walk-forward.
2. **LightGBM-AUC gate.** The LightGBM twin must achieve out-of-fold AUC ≥ 0.60 on the binary task "regime change in the next K bars" (K = sleeve-dependent, default 5).
3. **Agreement gate.** HMM-most-likely-state and LightGBM-argmax must agree on ≥ 70% of bars on the held-out fold.

   **Disagreement handling — three tiers:**

   - **≥ 70% agreement** (gate PASS): promotion proceeds normally.
   - **60–69% agreement** (SOFT fail): promotion to paper is permitted;
     promotion to live is blocked until Quants either (a) retrains both
     twins on a longer fold and re-clears 70%, or (b) authors a LOCK
     successor justifying a lower threshold for this regime artifact.
     The Monitor Agent emits a structured log event
     `regime_agreement_soft_fail{artifact_version, agreement_pct,
     fold_id}` on every paper-trade bar where the live artifact's last
     CPCV fold agreement is in this range.
   - **< 60% agreement** (HARD fail): promotion to paper AND live is
     blocked. Artifact is quarantined in the registry with
     `status: quarantined` and the `quarantine_reason` field set to
     `regime_agreement_hard_fail`. Quants must retrain and re-promote.

   "Monitor Agent inspection" means the Monitor Agent reads the per-fold
   agreement values from the registry's `regime_v*.agreement_pct_by_fold`
   list at runtime and emits the SOFT-tier log event above. It does NOT
   imply human paging or GitHub issue creation; on-call escalation is
   governed separately by LOCK-008 (if/when authored).

A Regime Agent change that touches the HMM specification, the LightGBM features, or any of the three gates above requires its own LOCK file.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §6.2.
- General principle: ML validation metrics must match the loss the model is being optimised against. The four-metric ship rule was designed for sleeves that produce trades; applying it to a regime classifier was a category error in OptionsR and is not repeated here.

## Conditions (revoke if X happens)

Revoke only if the Regime Agent is replaced by a strategy-style component that produces trades directly. In that case, a successor LOCK is authored and the new component is brought under the four-metric ship rule.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
