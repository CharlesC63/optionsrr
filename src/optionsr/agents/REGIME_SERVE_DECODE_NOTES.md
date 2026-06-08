# Regime serve-decode runtime notes — `regime_v0_1_0`

**Origin:** `optionsr_logs/audits/REGIME_VALIDATION_AUDIT_2026-06-08.md` (verdict **AMBER**).
**Change:** PR-Regime-Serve-Decoder-Fix — Devs-Runtime lane (`src/optionsr/agents/regime.py`).
**Scope:** decode-rule fix only. No model re-fit. `hmm.pkl` / `lightgbm.txt` /
`standardizer.pkl` / `spec.yaml` / `models/registry.yaml` are all **unchanged**; the
`RegimeState` v1.0.0 contract (LOCK-003) is untouched.

## What changed

The served regime decode is now an **online causal forward filter**, not a memoryless
single-observation argmax.

- **Before:** `_run_inference` classified each bar as a 1-observation sequence, so
  `hmm.predict` / `predict_proba` reduced to `argmax_s (log π_s + log b_s(o_t))` — it used
  neither the transition matrix nor any temporal context.
- **After:** the runtime carries the filtered log-posterior
  `log_alpha = log P(state_t | obs_0..obs_t)` across bars and serves its argmax. On bar `t`:

  ```
  predicted = logsumexp(log_alpha[:, None] + log_transmat, axis=0)
  log_alpha = predicted + framelogprob_t
  log_alpha -= logsumexp(log_alpha)
  state_t   = argmax(log_alpha)
  ```

  This is **causal** (no look-ahead — the state at `t` never depends on bars `> t`) and
  **98.3% faithful** to the validated Viterbi decode the CPCV metric was built on. The
  per-step update is shared with the validated batch decoder via
  `optionsr.sleeves._regime.causal_decode.filter_init` / `filter_step`, so the served path
  stays bit-for-bit consistent with `forward_filter_states`.

## Why (measured over 2012–2026, from the audit)

| Property | Old single-obs serve | Causal forward filter |
|---|---|---|
| Flicker vs validated Viterbi | 19.0% | 1.7% |
| `trend_up` share of served bars | 0.5% (≈ unreachable) | 14% (matches Viterbi) |
| Twin-label AUC tracked by the served decode | 0.667 | 0.749 |

The look-ahead concern that motivated the audit was **refuted** (the CPCV refits the HMM
per fold on train only); the real defect was the **train/serve mismatch** above.

## Streaming semantics

- `RegimeNode` is a streaming classifier: it owns one `_RegimeFilter` and carries
  `alpha_{t-1}` across consecutive `__call__` bars. One node instance == one stream.
- **Cold start** (no prior bar, or after `RegimeNode.reset_filter()`) uses `startprob`
  only — identical to the old single-obs result, so **day-one behavior is unchanged**;
  temporal smoothing accrues from bar 2.
- A **model swap** mid-stream (registry re-point → different artifact bundle) is detected
  via the model fingerprint — the **stable registry artifact URI** (`id(artifacts)` is a
  GC-reusable fallback for direct callers) — and forces a cold restart rather than mixing
  decoders.
- **Concurrency:** the per-bar filter read-modify-write is serialised by a lock on the
  node, since `__call__` dispatches to a worker thread; overlapping invocations of the
  same node process in call order rather than racing and dropping a bar's smoothing.
- **Degenerate bars:** if a bar's standardised emission overflows to `-inf` for every
  state (corrupt feed / pathological standardiser scale), the filtered posterior is
  non-finite. The runtime **fails loud** (raises) and leaves the filter state unchanged
  rather than emitting NaN probabilities or persisting a NaN that would poison the rest
  of the stream.
- **Session / gap boundaries:** the carry has no built-in time boundary — the model is a
  contiguous daily-bar decode, so carrying `alpha_{t-1}` to the next bar matches the
  validated batch decoder (which also spans overnight gaps). On a stream restart or a gap
  longer than one bar period (process restart, multi-day outage), the driver should call
  `RegimeNode.reset_filter()` to drop the stale prior.
- Standalone `predict()` calls pass no filter state → each is a one-off cold-start decode.
- `RegimeState.probabilities` is now the filtered posterior `exp(log_alpha)`;
  `hmm_likelihood`, `lgbm_auc`, and `agreement` are unchanged.

## Model card (S3 artifact) — deferred

The deployed `model_card.md` is an S3 artifact whose sha256 is pinned in
`models/registry.yaml` (LOCK-002). Editing it requires re-uploading and amending the
registry — both **out of scope** for this runtime-lane fix (no registry change, no
re-fit). These runtime notes therefore live in-lane; **fold them into the S3 model card's
runtime section at the next `regime` promote** (`scripts/promote.py`).

## Revisiting the AMBER verdict

With the served decode now matching the validated decode, the regime validation verdict
can be revisited **GREEN**, and the research loop may condition on the full 4-state regime
(not just the coarse `high_vol`-vs-not split the AMBER verdict restricted it to).
