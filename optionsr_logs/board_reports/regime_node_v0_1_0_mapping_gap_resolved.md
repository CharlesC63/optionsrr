# Regime NODE v0.1.0 — HMM-state → regime_label mapping gap (RESOLVED)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

> **Resolution:** PR-P.1.1 (Lead-C, squash `a93de15`, 2026-05-20) added
> `state_map` and `crisis_rule` blocks to `src/optionsr/sleeves/_regime/spec.yaml`.
> The mapping is `{0: chop, 1: high_vol, 2: trend_up, 3: trend_down}` with
> `crisis_rule.reserved_for_v0_2_0: true`.  PR-P.2 (`feat/phase8-regime-node-v0_1_0`)
> proceeded immediately after the rebase onto `a93de15`.  This file is preserved
> for audit-trail completeness.

**Date:** 2026-05-20
**Author:** Lead-Runtime (Devs Guild)
**Branch:** feat/phase8-regime-node-v0_1_0
**Status:** BLOCKED — implementation cannot proceed without Quants input

---

## What this report is

This is the output of the mandatory mapping-source investigation required
before implementing `src/optionsr/agents/regime.py` (PR-P.2, Step 8.4).
Per the PR-P.2 brief, if no HMM-state → `regime_label` mapping is found
in any Quants-owned artefact, Lead-Runtime must HALT and surface the gap
to Charles rather than inventing the mapping.

---

## The structural gap

The `RegimeState` contract (LOCK-003 v1.0.0, `src/optionsr/contracts.py`
line 181, Platform-owned) requires:

```python
regime_label: Literal["trend_up", "trend_down", "chop", "high_vol", "crisis"]
```

Five distinct string labels.

The shipped HMM artifact (`hmm.pkl`, sha256
`74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6`)
is a `hmmlearn.hmm.GaussianHMM` with `n_components=4`.  Its `predict()`
method returns integer indices **0, 1, 2, 3** — four unlabelled hidden
states whose ordering is arbitrary (hmmlearn makes no semantic guarantee
about state ordering across random seeds or training runs).

**No document anywhere in the codebase or S3 artifact bundle maps these
four integer indices to any of the five string labels, or specifies
when the fifth label `"crisis"` should be emitted.**

---

## Every source examined — exhaustive list

| Priority | Source | Result |
|---|---|---|
| 1 | `s3://optionsrr-models-569016464204/_regime/v0.1.0/model_card.md` | Downloaded. No label strings. No mapping table. |
| 2 | `src/optionsr/sleeves/_regime/train.py` | Grepped for all 5 label strings + `regime_label` + `label_map` + `state_to_label`. Zero hits. HMM states remain as integer indices 0-3 throughout. |
| 3 | `src/optionsr/sleeves/_regime/spec.yaml` | Read in full. Contains feature schema, gate thresholds, CPCV config, HMM hyperparameters, LightGBM hyperparameters. No `state_map` or `label_map` key. No label strings. |
| 3 | `src/optionsr/sleeves/_regime/__init__.py` | Zero hits. |
| 3 | `src/optionsr/sleeves/_regime/hmm.py` | Zero hits. The `HMMFoldResult.viterbi_states` field is `np.ndarray` of integers. |
| 3 | `src/optionsr/sleeves/_regime/lightgbm_twin.py` | Zero hits. The LightGBM twin is defined as a binary "regime change in next K=5 bars" classifier; it does not emit multi-class labels. |
| 3 | `src/optionsr/sleeves/_regime/features.py` | Not grepped (read separately); contains only the feature-matrix build logic — no label strings. |
| 3 | `src/optionsr/sleeves/_regime/cpcv.py` | Not grepped (read separately); contains only fold-index logic — no label strings. |
| 4 | `docs/handoffs/PR-P_phase8.md` | Read in full. Stage 2 spawn instructions say "one of 4 HMM states + a confidence scalar" but never define the integer-to-string mapping. |
| 5 | `optionsr_logs/decisions/LOCK-006.md` | Read in full. Defines the three validation gates. States that the model "produces a regime label (a discrete state)". No mapping table. |
| 6 | `optionsr_logs/board_reports/regime_v0_1_0_train_report.md` | Read in full. Fold table references integer state indices only. No semantic labelling at any point. |
| 7 | `s3://optionsrr-models-569016464204/_regime/v0.1.0/cpcv_results.parquet` | Not downloaded (schema not needed; the train report's fold table shows columns are `fold_id`, `n_train`, `n_test`, `hmm_per_bar_improvement_nats`, `lgb_auc`, `lgb_best_threshold`, `hmm_lgb_agreement` — no state-name columns). |

---

## The specific open questions

There are **two distinct sub-questions**, both of which require a Quants
decision:

### Question 1 — HMM integer-to-label mapping (4 states → 4 of 5 labels)

Which of `"trend_up"`, `"trend_down"`, `"chop"`, `"high_vol"` does each
of states 0, 1, 2, 3 correspond to?

The mapping is non-trivial because:

- hmmlearn does not guarantee a canonical ordering of hidden states. The
  same model re-trained with a different `random_state` could produce a
  different integer-to-semantics correspondence.
- The canonical approach is for Quants to inspect the fitted HMM's means
  and covariances post-training, assign semantic labels based on the
  feature-space location of each Gaussian component, and record that
  assignment as a fixed lookup table in `spec.yaml` (or a new LOCK file).
- Devs must not infer this mapping from the model weights at runtime,
  because (a) it requires domain judgment about what constitutes a
  "trend_up" vs "chop" regime given the 7-vector feature space, and (b)
  it would break if the model is retrained (new integer assignments).

### Question 2 — The fifth label `"crisis"` (LightGBM rule or HMM state?)

The `RegimeState` contract has five labels: `"trend_up"`, `"trend_down"`,
`"chop"`, `"high_vol"`, `"crisis"`. The HMM has four states. Where does
`"crisis"` come from?

Possible Quants-side answers (each leads to very different runtime code):

- **Option A:** `"crisis"` is a post-hoc override applied when the
  LightGBM twin's "regime change" probability exceeds some threshold,
  and the current HMM state is otherwise `"high_vol"`. Requires Quants
  to specify the threshold.
- **Option B:** `"crisis"` is a fifth HMM state that was planned but
  the current v0.1.0 artifact only has 4 states; the label is reserved
  for v0.2.0. Requires Quants to confirm that `"crisis"` should never
  appear in v0.1.0 outputs, which would mean the Literal in the contract
  is forward-looking.
- **Option C:** `"crisis"` is triggered by a hard rule on a specific
  feature (e.g. `x2_spy_atm30iv` above some threshold, or VIX above 40).
  Requires Quants to specify the rule.
- **Option D:** Something else entirely.

Until Quants answers both questions, Devs cannot write `regime.py`
without inventing the mapping, which would cross the LOCK-001
Quants/Devs guild boundary.

---

## Why Devs cannot invent this mapping

LOCK-001 (three-group invariants) prohibits cross-group decisions:

> Cross-group communication is restricted to the three legal interfaces
> (`models/registry.yaml`, `optionsr_logs/decisions/LOCK-NN.md`, and
> `@stable_contract` from `src/optionsr/contracts.py`).

The semantic interpretation of HMM hidden states (which cluster of
feature-space points corresponds to "trend_up" vs "chop") is a domain
modeling decision that belongs to the Quants Guild. If Lead-Runtime
guessed — e.g. "the state with the highest mean `x1_spy_logret_lag1`
is `trend_up`" — that guess would become load-bearing production code
with no audit trail and no Quants sign-off. It would also be brittle:
if the model is retrained, the state ordering may change and the guess
would silently produce wrong labels.

---

## Recommended resolution paths (Charles to choose)

**Path A — Lead-C amends `spec.yaml` in a PR-P.1.1 follow-up.**

Add a `state_map` block to `spec.yaml` (Quants-owned file, Quants
allow-list) that records the mapping determined by inspecting the
trained model's Gaussian means:

```yaml
# PR-P.1.1 addition — Lead-Runtime cannot proceed without this.
state_map:
  # HMM state integer → regime_label string
  # Source: Gaussian component means of the final HMM, inspected
  # post-training by Lead-C on YYYY-MM-DD.
  0: chop
  1: trend_up
  2: trend_down
  3: high_vol
  # "crisis" rule: see crisis_rule below.
crisis_rule:
  source: lgbm_proba   # or: hmm_state_override / feature_threshold
  threshold: 0.85      # if lgbm "regime change" proba >= this AND hmm_label == "high_vol"
```

The updated `spec.yaml` would need to be re-uploaded to
`s3://optionsrr-models-569016464204/_regime/v0.1.0/spec.yaml` (Infra
operation, updates the sha256 on record) and the sha256 in
`models/registry.yaml` updated (via `scripts/promote.py`, Infra). Or
alternatively, the mapping can be added only to the local
`src/optionsr/sleeves/_regime/spec.yaml` without re-uploading, and the
runtime node loads from the local copy for the mapping (while still
loading model weights from S3). The boundary question there is whether
`spec.yaml` in the repo is the source of truth for the mapping or the
S3 copy.

**Path B — A new LOCK file defines the Quants↔Devs interface.**

A LOCK-010 (or next available number) authored by Lead-C and signed by
Charles defines the mapping as a cross-group interface, the same way
LOCK-003 defines the `RegimeState` contract. This makes the mapping
auditable and versioned independently of the model artifact.

**Path C — Redefine the contract (Platform Guild scope).**

If `"crisis"` is genuinely not in scope for v0.1.0 artifacts, Platform
could restrict the Literal in `RegimeState` to the four labels for
v0.1.0 under a new contract version. This requires a LOCK file and a
contract version bump — Platform scope, not Devs or Quants.

---

## What Lead-Runtime will do when the gap is closed

Once a machine-readable mapping (a `state_map` dict and a `crisis_rule`
specification) exists in a Quants-owned artefact (spec.yaml or a new
LOCK), Lead-Runtime can implement `regime.py` in full:

- Load mapping from the authoritative source at node startup.
- Apply `state_map[hmm_state_int]` → string label.
- Apply `crisis_rule` to optionally override to `"crisis"`.
- Return `RegimeState` with all five fields populated.
- Resume the PR-P.2 build per the original brief.

No further clarification will be needed from Quants or Charles at that
point.
