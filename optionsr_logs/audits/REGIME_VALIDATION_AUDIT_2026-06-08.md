# Regime Validation Audit — `regime_v0_1_0` (HMM + LightGBM twin) — 2026-06-08

**Verdict: AMBER** — usable as a research-loop conditioner *with caveats and one required
serving fix*. The look-ahead concern that motivated this audit is **refuted**; a real
**train/serve mismatch** is **confirmed** and must be addressed before the loop relies on
the served regime label at fine granularity.

Two independent passes (a causal-decode CPCV re-run + a from-scratch replication subagent)
agree on every headline number.

---

## The three concerns — confirmed / refuted / corrected

### Concern 1 — "global full-sequence Viterbi labels → look-ahead in the target" → **REFUTED (and mis-stated)**

- **Mis-stated as "global."** The CPCV does **not** use global Viterbi. `train.py:205-207`
  refits the HMM **per fold on train only** (`model_4 = fit_4state_hmm(X_train_std)`) and
  decodes the test fold separately (`viterbi_test_seq = model_4.predict(X_test_std)`). The
  global full-sequence decode (`train.py:570-571`) is used only to ship the final served
  model, **not** to build the CPCV fold labels that produced 0.724.
- **The residual look-ahead (per-fold Viterbi *smoothing*) is negligible.** Replacing the
  test-fold Viterbi with a proper causal **online forward filter** (state at `t` uses only
  bars `≤ t`) and rebuilding the labels barely moves the metric:

  | Twin target (28 folds, matrix 3603 rows) | Mean AUC |
  |---|---|
  | baseline — full-sequence Viterbi (reproduces recorded 0.724) | **0.739** |
  | causal — online forward-filter labels | **0.749** |
  | causal_fit — twin retrained *and* scored on forward-filter labels | 0.761 |

  Forward-filter and Viterbi state sequences agree **98.3%** (flicker 0.017). The
  replication subagent independently measured joint-sequence vs test-block-alone Viterbi at
  **99.91%** agreement (AUC Δ = +0.0016). **Look-ahead did not inflate the metric.**
- **Provenance is exact.** Recorded `lightgbm_auc = 0.7240908451543279` equals the mean of
  the 24 surviving per-fold `lgb_auc` values in `cpcv_results.parquet` to 0.0. The skill is
  real and is carried by the backward-looking 5-bar rolling features (`build_lgb_features`),
  not by smoothing.

### Concern 2 — "train/serve mismatch" → **CONFIRMED and material**

The served decoder (`agents/regime.py::_run_inference:364-369`) classifies each bar as a
**1-bar sequence** → `predict`/`predict_proba` reduce to a **memoryless single-observation
argmax** that uses *neither* the transition matrix *nor* any temporal context. The validated
metric characterizes the smoothed Viterbi twin, not this decoder.

- **Flicker:** the served single-obs state disagrees with Viterbi on **19.0%** of bars
  (vs 1.7% for the causal forward filter).
- **The served twin-label AUC drops to 0.667** (predicting the single-obs change labels)
  vs 0.739 for Viterbi.
- **Served-decode degeneracy (the smoking gun):** decoded over the full matrix, the served
  decoder almost never emits `trend_up`:

  | State (label) | Viterbi count | **Served** count | Served share | fwd 5-bar vol | fwd 5-bar ret |
  |---|---|---|---|---|---|
  | 0 chop | 1570 | 2056 | 57.1% | 0.0062 | +0.00066 |
  | 1 high_vol | 1336 | 1336 | 37.1% | 0.0092 | +0.00052 |
  | 2 **trend_up** | 505 | **19** | **0.5%** | 0.0046 | +0.00146 |
  | 3 trend_down | 192 | 192 | 5.3% | 0.0091 | −0.00049 |

  Under the served decoder `trend_up` collapses from 14% (Viterbi) to 0.5% — it is
  effectively unreachable in production.

### Concern 3 — "agreement circularity" → **CONFIRMED (structural)**

`hmm_lgb_agreement = 0.779` compares the LightGBM-binary prediction to the per-fold Viterbi
state-change series — the same Viterbi the twin's labels are built from (`train.py:231`,
`build_regime_change_labels`). It is partly circular and is not independent evidence of skill.

---

## OOS / economic distinctness (Task 3)

States carry **modest** economic distinctness: `high_vol` and `trend_down` have ~50% higher
forward realized vol (≈0.0092) than `chop`/`trend_up` (≈0.005–0.006), and the directional
states separate on forward return (`trend_up` +0.0015 vs `trend_down` −0.0005). But under the
served decode `trend_up` is too rare (0.5%) to be useful, and `chop` is over-assigned (57%).
`spec.yaml` already flags state 1/high_vol as partly the pre-2012 GEX-missing manifold and
defers `crisis` to v0.2.0 — consistent with the observed skew.

## Independent replication (Task 4)

A second pass (subagent, own code, no `train` reuse): provenance exact (mean = 0.724 to 0.0);
from-scratch single-split baseline 0.749–0.785 with `sklearn.roc_auc_score` and a different
classifier; joint-vs-causal Viterbi 99.91% agreement (AUC Δ +0.0016). Corroborates every
headline number above.

---

## Verdict & required actions

**AMBER.** The model and its recorded metric are sound — *not* look-ahead-inflated, provenance-
exact, reproducible. **No re-fit is required.** But the **served decode is wrong**: it is a
memoryless single-observation argmax (19% flicker, degenerate `trend_up`), not the causal
decode the validation implies.

1. **Required serving fix (Runtime lane, separate PR — this audit is read-only on `agents/`):**
   switch `agents/regime.py::_run_inference` from single-observation argmax to **online
   forward-filtering** — `optionsr.sleeves._regime.causal_decode.forward_filter_states`,
   which is **causal (no look-ahead)** *and* **98.3% faithful to the validated Viterbi**.
   This resolves the train/serve mismatch and the `trend_up` degeneracy without touching the
   weights or the registry. A corrective handoff is written:
   `optionsr_logs/handoffs/PR-Regime-Serve-Decoder-Fix_Lead_prompt.md`.
2. **Research-loop guidance until the serving fix lands:** the loop **may** condition on
   regime (AMBER, not RED), but only at **coarse granularity where the decoders agree** —
   e.g. `high_vol` vs not (Viterbi/served counts identical there) — and must **not** rely on
   `trend_up` from the served decoder. Fine-grained 4-state conditioning should wait for the
   forward-filter serving fix.
3. **No registry change.** `regime_v0_1_0` stays `current_paper`. Any promotion remains
   operator + LOCK-006 amendment (promote.py only).

---

*Method: `scripts/regime_validation/causal_audit.py` (causal-decode CPCV re-run, 28 folds) +
`src/optionsr/sleeves/_regime/causal_decode.py` (forward-filter / single-obs decoders, unit-
tested) + an independent replication subagent. Reads via the boto3 `optionsrr` profile.
Read-only on the model, `agents/`, and `models/registry.yaml`.*
