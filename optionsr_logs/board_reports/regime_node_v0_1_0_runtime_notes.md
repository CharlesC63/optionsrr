# Regime NODE v0.1.0 — Runtime Spec (PR-P.2, Step 8.4)

**Date:** 2026-05-20
**Author:** Lead-Runtime (Devs Guild)
**PR:** PR-P.2 — `feat/phase8-regime-node-v0_1_0`
**Mapping source:** PR-P.1.1 (Lead-C, squash `a93de15`) resolved the prior gap
  report (`regime_node_v0_1_0_mapping_gap.md`).  `state_map` and `crisis_rule`
  are now defined in `src/optionsr/sleeves/_regime/spec.yaml`.

---

## Inputs

`predict(state: MarketState) -> RegimeState`

`MarketState` is the LOCK-003 v1.0.0 Platform-owned contract.  The following
fields are used to assemble the 7-feature regime input vector (in the order
declared by `spec.yaml inputs:`):

| Feature | Source in `MarketState` v1.0.0 | Notes |
|---|---|---|
| `x1_spy_logret_lag1` | — (not present) | Zero-imputed; MarketState needs a `spy_logret_lag1` field (Platform follow-up TODO PR-P.2.1) |
| `x2_spy_atm30iv` | `vix_last / 100.0` | Approximation; valid when `vix_last > 0` |
| `x3_spy_vix_slope` | — (not present) | Zero-imputed; TODO PR-P.2.1 |
| `x4_spy_gex_total` | — (not present) | Zero-imputed; TODO PR-P.2.1 |
| `x5_spy_gex_cp_ratio` | — (not present) | Zero-imputed; TODO PR-P.2.1 |
| `x6_gex_available` | — | 0.0 (GEX not in `MarketState` v1.0.0) |
| `x7_iv_available` | `vix_last > 0` | 1.0 if VIX available, else 0.0 |

Feature ordering is driven by `spec.yaml inputs:` loaded at node startup — NOT
hardcoded in `regime.py`.

---

## Outputs

`RegimeState` (LOCK-003 v1.0.0, Platform-owned, `src/optionsr/contracts.py` line 170).

For v0.1.0, `regime_label` is drawn from `{"trend_up", "trend_down", "chop", "high_vol"}`.
**`"crisis"` is never emitted** (deferred to v0.2.0 per `spec.yaml crisis_rule`).

| Field | v0.1.0 derivation |
|---|---|
| `as_of` | Echoed from `MarketState.as_of` |
| `regime_label` | `state_map[hmm_viterbi_state]` from `spec.yaml` |
| `probabilities` | HMM posterior `P(state | observation)` for all 4 states, keyed by label |
| `hmm_likelihood` | `GaussianHMM.score(x_std)` — log-likelihood of the observation |
| `lgbm_auc` | Loaded from `models/registry.yaml current_paper.regime_v0_1_0.metrics.lightgbm_auc` |
| `agreement` | 1.0 if LightGBM "regime change" proba < 0.5, else 0.0 (HMM = stable, LightGBM = stable → agree) |

---

## HMM-state → regime_label mapping

Source: `src/optionsr/sleeves/_regime/spec.yaml state_map` (PR-P.1.1, Lead-C).
Loaded at node startup from the `spec.yaml` artifact in the S3 bundle — not hardcoded.

```
state 0 → chop
state 1 → high_vol
state 2 → trend_up
state 3 → trend_down
```

Assignment method (from spec.yaml comments, verbatim):
- Rank by `x1_spy_logret_lag1` mean (highest → `trend_up`, lowest → `trend_down`).
- Rank remaining two by `x2_spy_atm30iv` mean (higher → `high_vol`, residual → `chop`).

---

## Artifact loading + sha256 verification

At node startup (first `predict` call), `RegimeNode` / `predict()`:

1. Reads `current_paper.regime_v0_1_0.artifact_uri` from `models/registry.yaml`.
2. Downloads all 6 artifacts from the S3 prefix:
   `hmm.pkl`, `lightgbm.txt`, `standardizer.pkl`, `spec.yaml`, `model_card.md`,
   `cpcv_results.parquet`.
3. Verifies sha256 of each artifact against `_REGIME_V0_1_0_ARTIFACT_SHA256` manifest
   hardcoded in `regime.py` (Charles-approved; TODO PR-P.2.1 to replace with registry read).
4. Raises `ValueError` on any sha256 mismatch.
5. Caches the bundle in `_get_artifacts` (LRU cache, keyed by URI).  All subsequent
   `predict` calls reuse the cached bundle — no repeated S3 downloads.

---

## Latency budget

| Metric | Target | Notes |
|---|---|---|
| Warm-cache median | < 5ms | CPU-bound HMM Viterbi + LightGBM predict (21-feature) |
| Cold (first call) | No target | S3 download + sha256 verify; happens once per process |
| Cache hit | ~ < 1ms | `lru_cache` lookup overhead |

---

## Failure modes

| Failure | Detection point | Behaviour |
|---|---|---|
| `models/registry.yaml` missing `current_paper.regime_v0_1_0` | `_registry_artifact_uri()` | Raises `KeyError` with diagnostic message |
| S3 artifact download failure | `boto3.client.get_object` | Propagates boto3 `ClientError` |
| sha256 mismatch on any artifact | `_verify_artifact()` | Raises `ValueError: SHA256 mismatch for artifact '<name>'` |
| NaN or inf in feature vector | `_validate_feature_vector()` | Raises `ValueError: contains NaN or inf` |
| Wrong feature count | `_validate_feature_vector()` | Raises `ValueError: shape` |
| Wrong dtype | `_validate_feature_vector()` | Raises `ValueError: dtype` |
| `spec.yaml` missing `state_map` | `_load_artifacts()` | Raises `KeyError` on spec parse |
| `crisis_rule.reserved_for_v0_2_0` not True | `_load_artifacts()` | Raises `ValueError` |
| Runtime emits `"crisis"` for v0.1.0 | `_run_inference()` | `AssertionError` (internal invariant) |
| Unknown HMM state integer | `_run_inference()` | `KeyError` from `state_map` lookup |

---

## Dependencies

All dependencies are present in the existing project (`pyproject.toml`):
`boto3`, `hmmlearn`, `lightgbm`, `pydantic`, `pyyaml`, `numpy`, `pandas`,
`langgraph`.  No new top-level dependencies added.

The standardiser pickle (`standardizer.pkl`) references
`optionsr.sleeves._regime.hmm.StandardScaler`.  The Quants module must be
importable in any environment that runs the runtime node.

---

## LOCK references

- **LOCK-001** — three-group invariants.  This node is in the Devs allow-list
  (`src/optionsr/agents/`); it reads from but does not write to the Quants
  allow-list (`src/optionsr/sleeves/_regime/`).
- **LOCK-003** — `RegimeState` v1.0.0 (Platform-owned, unchanged).  This node
  is the primary producer of `RegimeState` in the runtime.
- **LOCK-006** — Regime MODEL training gates (Quants-owned, unchanged).
  The `lgbm_auc` field in `RegimeState` echoes the LOCK-006 gate metric
  from the registry.

---

## v0.2.0 design notes

The following items are deferred to v0.2.0 (not blocking for v0.1.0):

1. **`"crisis"` emission** — spec.yaml `crisis_rule.reserved_for_v0_2_0: true`.
   The v0.2.0 approach: either a 5-state HMM or a calibrated hard-threshold
   rule with CPCV evidence (see `model_card.md` "Why crisis was deferred" annex).
2. **`MarketState` field gaps** — `spy_logret_lag1`, `vix_slope`, `gex_total`,
   `gex_cp_ratio` not yet in `MarketState` v1.0.0.  Platform PR needed.
3. **sha256 manifest in registry** — `scripts/promote.py` does not yet support
   `--artifact-sha256` block.  Lead-Infra follow-up (TODO PR-P.2.1).
