# PR-Regime-Serve-Decoder-Fix — switch the served regime decode from memoryless single-obs argmax to causal forward-filtering

**Branch:** `feat/regime-serve-decoder-fix`
**Lane:** Devs-Runtime (`src/optionsr/agents/regime.py`). NOT a model re-fit; NOT a registry
change; weights/`hmm.pkl`/`lightgbm.txt`/`spec.yaml`/`models/registry.yaml` all UNCHANGED.
**Origin:** `REGIME_VALIDATION_AUDIT_2026-06-08.md` verdict AMBER — the validation is sound
(no look-ahead inflation) but the *served* decoder is wrong.

## The problem (from the audit)

`agents/regime.py::_run_inference` classifies each bar as a **1-bar sequence**, so
`hmm_model.predict(x_std)` / `predict_proba(x_std)` reduce to a **memoryless single-observation
argmax** — it uses neither the HMM transition matrix nor any temporal context. Measured
consequences over 2012-2026:
- 19.0% flicker vs the validated Viterbi decode (the forward filter flickers only 1.7%);
- `trend_up` collapses to 0.5% of bars served (vs 14% under Viterbi) — effectively unreachable;
- the LOCK-006 metrics characterize the smoothed Viterbi twin, not this served decoder.

## The fix

Serve an **online forward filter** — the filtered posterior `P(state_t | obs_0..obs_t)` argmax —
which is **causal (no look-ahead)** AND **98.3% faithful to the validated Viterbi**. The tested
implementation already exists: `optionsr.sleeves._regime.causal_decode.forward_filter_states`
(landed by the validation audit, with `tests/sleeves/_regime/test_causal_decode.py`).

The Monitor/Regime node is a streaming classifier, so it must carry **filter state across bars**
(the prior `α_{t-1}`) rather than re-deciding each bar from scratch:

1. Add a small causal-filter state to the regime runtime: keep the log-posterior `log_alpha`
   between classifications. On bar `t`: `predicted = logsumexp(log_alpha[:,None] + log_transmat,
   axis=0); log_alpha = predicted + framelogprob_t; log_alpha -= logsumexp(log_alpha);
   state_t = argmax(log_alpha)`. (Factor the per-step update out of `forward_filter_states` so
   both batch and streaming callers share it.)
2. On cold start (no prior bar) the first step uses `startprob` — identical to the current
   single-obs result, so day-one behavior is unchanged; the temporal smoothing accrues from bar 2.
3. The emitted `RegimeState` contract (LOCK-003 v1.0.0) is UNCHANGED — same fields, same labels,
   same `crisis` invariant; only the state-selection rule changes. `predict_proba`-derived
   `probabilities` should become the filtered posterior (document the change in the model card's
   runtime notes, not the spec weights).
4. Keep the LightGBM twin call as-is (it's a cross-check, not the decoder).

## Tests (hermetic, CI)
- Streaming filter equals the batch `forward_filter_states` over the same sequence (feed bars
  one at a time → identical state path).
- Cold-start bar 0 equals the single-obs argmax (back-compat on day one).
- A sticky-HMM sequence where the served single-obs argmax flickers but the filter holds state
  (regression guard for the 19%-flicker defect).
- Contract conformance unchanged; `crisis` still never emitted.

## Hard constraints
Runtime lane only; no weights/registry/LOCK/spec change (this is a decode-rule fix, not a
re-fit); RegimeState v1.0.0 contract untouched; no Claude trailers; advancement-gate terminology;
deterministic; 9/9 CI green; PR vs `main`, operator merges.

## Done means
Served decode is the causal forward filter (stateful across bars); flicker-regression test
green; contract unchanged; model card runtime-notes updated; the regime validation verdict can be
revisited GREEN once the served decoder matches the validated decode. Then the research loop may
condition on the full 4-state regime.
