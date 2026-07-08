# PR-Regime-Validation-Audit — independently validate the HMM regime classifier (regime_v0_1_0) for look-ahead before the research loop conditions on it

**Branch:** `feat/regime-validation-audit`
**Type:** validation audit (the 2026-06-07 false-negative-audit pattern, applied to the
regime model). May end in "verdict stands," "re-validate," or "re-fit." FAIL/AMBER is
an acceptable, reportable outcome. **Precondition for** any regime-conditional selection
in the autonomous research loop (PR-4 of the foundation chain) — a contaminated regime
label poisons every study that conditions on it.

## Why — the specific concern (verified by code read 2026-06-08)

`regime_v0_1_0` (LOCK-006, `current_paper`; lightgbm_auc 0.724, hmm_lgb_agreement 0.779,
hmm_per_bar_improvement 23.0 nats) is validated on its own terms (HMM-likelihood +
LightGBM-AUC + Viterbi-vs-argmax agreement), NOT the four-metric rule — that exemption
is correct (it's a classifier, not a strategy). The concern is **look-ahead in the
validation target + a train/serve mismatch**:

1. **Global full-sequence Viterbi labels.** `train.py:567-573` fits the final HMM on ALL
   data, then `final_hmm.predict(X_std)` Viterbi-decodes the WHOLE sequence at once, then
   `lightgbm_twin.build_regime_change_labels(viterbi)` builds the y-labels. Viterbi is a
   smoothing decode: the state at bar t depends on bars t+1…T. So every label is computed
   with future information **before** the CPCV split. `cpcv.py` (purged C(8,2), embargo
   10) correctly splits the twin's (X, y), but the y it splits is already globally
   contaminated. The 0.724 AUC therefore measures "can causal features predict a
   look-ahead-smoothed regime label," which is easier than the real-time task and
   **overstates served skill**.
2. **Train/serve mismatch.** The deployed `agents/regime.py::_infer` decodes CAUSALLY —
   single-observation posterior argmax (`post[0]`, one bar). That is the right (causal)
   behavior, but it was never the thing validated. The reported metrics characterize the
   smoothed-Viterbi twin, not the causal posterior decoder actually served.
3. **Agreement circularity.** `hmm_lgb_agreement 0.779` is LightGBM-argmax vs the same
   global Viterbi the twin was trained to mimic — partly circular; not independent
   evidence of skill.

## Tasks

0. **Cemetery/precondition check + read** `spec.yaml`, `train.py`, `hmm.py`,
   `lightgbm_twin.py`, `cpcv.py`, `agents/regime.py`, the model_card, and LOCK-006.
   Pull the artifact + `cpcv_results.parquet` from `s3://optionsrr-models-…/_regime/`
   (needs the `optionsrr` AWS profile). Confirm or correct the three concerns above
   against the actual code/results — do not take this handoff's read on faith.
1. **Causal re-decode validation (the core test).** Re-run the CPCV so that, within each
   fold, the HMM is fit on TRAIN only and the TEST fold is decoded **causally** (online
   filtering / forward algorithm one bar at a time, or the single-observation posterior
   the server uses) — NOT a full-sequence Viterbi over train+test. Rebuild labels from
   the causal decode. Re-score: HMM test-set log-likelihood improvement, the twin's AUC
   against causal labels, and Viterbi-vs-causal agreement. **Report the causal AUC beside
   the recorded 0.724.** A large drop ⇒ the LOCK-006 metrics were inflated by smoothing.
2. **Serve-decoder skill.** Characterize the ACTUAL served decoder (single-obs posterior
   argmax): regime-classification stability, transition frequency, and persistence vs the
   smoothed Viterbi. Quantify how often the causal label at t disagrees with the
   eventual smoothed label (the "flicker" the server will exhibit live).
3. **OOS regime stability.** On a holdout window disjoint from the fit window, measure
   regime persistence, transition counts, and whether the 4 states are economically
   distinct (per-state forward realized-vol / return distributions) — or whether some
   state is degenerate (spec.yaml already hints "crisis essentially never fires").
4. **Independent replication.** A second pass (subagent) recomputes one headline number
   (e.g., the twin AUC) from the artifact + raw features without reusing the training
   code path — the 2026-06-07 audit discipline.
5. **Verdict** → `optionsr_logs/audits/REGIME_VALIDATION_AUDIT_<date>.md`:
   GREEN (causal metrics hold — regime usable as a loop conditioner),
   AMBER (usable with caveats / reduced claims), or
   RED (look-ahead materially inflated the metrics → re-fit needed before any
   regime-conditioning). If RED, write a corrective re-fit handoff (causal labels, fit
   per fold) — do NOT silently re-promote; LOCK-006 amendment + operator sign-off
   required for any registry change (promote.py only).

## Hard constraints

Read-only on `models/registry.yaml` unless a promotion is operator-approved (promote.py
only); no LOCK/charter edits without sign-off; `ib_async` n/a; no Claude trailers;
"advancement gate" terminology; hermetic unit tests for any new validation code;
deterministic. The regime model stays in `current_paper` regardless — this audit gates
whether the autonomous loop may CONDITION on it, not any live use.

## Done means

The three concerns confirmed/refuted against code+results; causal-decode CPCV re-run
with causal AUC reported beside 0.724; served-decoder skill + OOS stability characterized;
independent replication done; GREEN/AMBER/RED verdict on disk; if RED, a causal re-fit
handoff written. Until GREEN/AMBER, the research loop must NOT use regime-conditional
selection (it falls back to regime-agnostic studies).

---
*Origin: operator 2026-06-08 — "make sure the hmm regime classifier in the system is
validated as well." Code read found causal inference (good) but global-Viterbi-labelled
validation (look-ahead risk) + train/serve mismatch; this audit settles it before the
loop relies on regime conditioning.*
