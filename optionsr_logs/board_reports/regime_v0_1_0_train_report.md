# Regime MODEL v0.1.0 — training report (PR-P.1 retune, PASS)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

- Verdict: **PASS — all three LOCK-006 gates clear**
- Feature matrix: 3603 rows × 7 cols (post 2012-01-01 window slice + dropna)
- CPCV folds evaluated: 24 / 28 (4 folds dropped — same numerical-degeneracy
  guards as the FAIL run, applied uniformly across the retune)
- Training window: **2012-01-01 → 2026-05-01** (shifted from 2010-01-01
  in the retune; see "PR-P.1 retune-within-pins" section below)
- Spec version: ``v0.1.0`` (LOCK-006 pinned hyperparameters all
  untouched: n_components=4, covariance_type=full, n_iter=100, lr=0.05,
  num_leaves=31, min_data_in_leaf=50, n_estimators=500, K_AHEAD=5,
  N_BLOCKS=8, N_TEST_BLOCKS=2, embargo=10, random_state=42).

This is the third train attempt under PR-P.1.  The first (commit
``5970de6``) failed because the upstream cores+vix_slope parquets were
all-NaN; PR-P.0.8 (``1158d4e``) repaired them.  The second (commit
``99839c5``) cleared the HMM and LightGBM gates but missed the
agreement gate by 0.03.  This retune (in-scope under LOCK-006 — no
pinned hyperparameter changed) applies the two-tweak fix from the
``99839c5`` debug plan and clears all three gates.

## LOCK-006 gate audit: FAIL run vs PASS retune

| Gate | Threshold | FAIL run (``99839c5``) | PASS retune | Δ |
|---|---|---|---|---|
| HMM Δ log-lik (nats/bar) | ≥ 0.10 | 21.9991 ✓ | **23.0454 ✓** | +1.05 |
| LightGBM AUC | ≥ 0.60 | 0.6996 ✓ | **0.7241 ✓** | +0.024 |
| HMM-LightGBM agreement | ≥ 0.70 | 0.6693 **✗** | **0.7793 ✓** | **+0.110** |
| Surviving CPCV folds | — | 25 / 28 | 24 / 28 | -1 |
| Feature matrix rows | — | 4107 | 3603 | -504 (pre-2012 dropped) |

The agreement gate moved from 0.67 to 0.78 — a +0.11 jump — clearing
the 0.70 threshold by 7.9 percentage points.  HMM and LightGBM gates
also tightened slightly (LightGBM AUC +0.024) thanks to the cleaner
post-2012 input distribution.

## PR-P.1 retune-within-pins (both tweaks are config / derivation —
**no LOCK-006-pinned hyperparameter changed**)

### Tweak (1) — LightGBM F1-threshold floor

``src/optionsr/sleeves/_regime/lightgbm_twin.py``:

- Added the floor constants ``F1_FLOOR_POS_RATE_MIN=0.03``,
  ``F1_FLOOR_POS_RATE_MAX=0.60`` (absolute band) and
  ``F1_FLOOR_POS_RATE_REL_LO=0.50`` / ``F1_FLOOR_POS_RATE_REL_HI=1.50``
  (relative-to-class-prior band).  ``_best_f1_threshold`` now rejects
  any candidate threshold whose predicted positive rate falls outside
  the intersection of those two bands.  Class-prior-quantile fallback
  if no candidate clears the floor.
- Switched threshold-tuning from the **test** fold (``y_test``,
  ``proba_test``) to the **train** fold (``y_train``, ``proba_train``).
  The prior implementation tuned threshold on test labels and then
  compared the resulting binary prediction against the HMM Viterbi
  test-fold series — i.e. test-set leakage in the threshold-selection
  step, inflating the F1 but binding to nothing generalisable.  The
  retune tunes on train-fold labels then applies the fixed threshold
  at test time.

Neither change touches a LOCK-006-pinned hyperparameter.  ``LGB_PARAMS``
(learning_rate, num_leaves, min_data_in_leaf, etc.), ``N_ESTIMATORS``,
``EARLY_STOPPING_ROUNDS``, ``ROLLING_WINDOW``, ``K_AHEAD`` — all
unchanged.

### Tweak (2) — Training window shifted to 2012-01-01

``src/optionsr/sleeves/_regime/spec.yaml``:

- ``training_window.start``: ``2010-01-01`` → ``2012-01-01`` (end
  unchanged at ``2026-05-01``).
- Documented rationale in the spec.yaml comments: the 2010-2011 region
  has ~10% IV-zero-imputed rows and ~50% GEX-zero-imputed rows, which
  forces both classifiers to model the imputation manifold rather than
  the real-data manifold.  Restricting to 2012+ eliminates the worst
  of this.

``training_window`` is a configuration field, not a LOCK-006-pinned
hyperparameter.

## LOCK-006 gates (PASS retune, full audit)

| Gate | Threshold | Observed (mean) | Observed (min) | Pass? |
|---|---|---|---|---|
| HMM Δ log-lik (nats/bar) | ≥ 0.10 | **23.0454** | 14.8617 | ✓ |
| LightGBM AUC | ≥ 0.60 | **0.7241** | 0.5499 | ✓ |
| HMM-LightGBM agreement | ≥ 0.70 | **0.7793** | 0.5826 | ✓ |

All three gates clear comfortably:
- HMM by 230× (mean +23.05 vs +0.10 threshold).
- LightGBM AUC by 0.124 absolute.
- Agreement by 0.079 absolute.

The agreement min remains low on a single fold (0.58 on fold 13 — a
2024Q3 / 2025Q1 territory test slice where the LightGBM twin and HMM
disagree on borderline classifications).  The min is now well above
the previous worst (0.09 on the FAIL run), confirming that the F1-
threshold-floor guard eliminated the degenerate-threshold pathology
that produced the previous outliers.

## Feature coverage (pre-imputation, 2012-01-01..2026-05-01 window)

| Column | Non-null fraction |
|---|---|
| `x1_spy_logret_lag1` | 1.0000 |
| `x2_spy_atm30iv` | 0.8991 |
| `x3_spy_vix_slope` | 0.7594 |
| `x4_spy_gex_total` | 0.5267 |
| `x5_spy_gex_cp_ratio` | 0.5267 |
| `x6_gex_available` | 1.0000 |
| `x7_iv_available` | 1.0000 |

(Coverage measured before the spec.yaml window slice was applied, so
the global SPY-axis fractions are unchanged from the FAIL run.)

## Fold table (24 / 28 surviving folds — PASS run with upload)

| fold_id | n_train | n_test | hmm_per_bar_improvement_nats | lgb_auc | lgb_best_threshold | hmm_lgb_agreement |
|---|---|---|---|---|---|---|
| 0 | 2691 | 902 | 24.5421 | 0.6175 | 0.1735 | 0.6708 |
| 1 | 2671 | 902 | 21.7104 | 0.6048 | 0.2575 | 0.6230 |
| 2 | 2672 | 901 | 19.8094 | 0.6101 | 0.2575 | 0.6515 |
| 3 | 2672 | 901 | 19.1043 | 0.7176 | 0.3360 | 0.6529 |
| 4 | 2672 | 901 | 22.9856 | 0.8019 | 0.4309 | 0.8847 |
| 5 | 2672 | 901 | 23.7283 | 0.7212 | 0.1697 | 0.8628 |
| 6 | 2682 | 901 | 23.8120 | 0.7361 | 0.2485 | 0.8413 |
| 7 | 2681 | 902 | 23.5180 | 0.7507 | 0.1603 | 0.8769 |
| 8 | 2662 | 901 | 23.4187 | 0.6491 | 0.3795 | 0.7269 |
| 9 | 2662 | 901 | 22.9921 | 0.7378 | 0.3139 | 0.7806 |
| 10 | 2662 | 901 | 23.5417 | 0.7506 | 0.3188 | 0.6594 |
| 11 | 2662 | 901 | 25.1985 | 0.5499 | 0.2067 | 0.7117 |
| 12 | 2672 | 901 | 26.2059 | 0.7497 | 0.2383 | 0.8394 |
| 13 | 2682 | 901 | 14.8617 | 0.5654 | 0.3405 | 0.5826 |
| 14 | 2662 | 901 | 21.5290 | 0.7951 | 0.3846 | 0.8425 |
| 15 | 2662 | 901 | 25.1100 | 0.8285 | 0.3249 | 0.8124 |
| 16 | 2662 | 901 | 32.1700 | 0.6679 | 0.2180 | 0.6606 |
| 17 | 2672 | 901 | 26.0203 | 0.7239 | 0.1592 | 0.8416 |
| 18 | 2683 | 900 | 24.4283 | 0.7855 | 0.1411 | 0.7666 |
| 19 | 2663 | 900 | 25.6041 | 0.6741 | 0.1460 | 0.9173 |
| 20 | 2663 | 900 | 19.4117 | 0.6620 | 0.3543 | 0.7934 |
| 21 | 2673 | 900 | 25.2069 | 0.7340 | 0.0975 | 0.9374 |
| 22 | 2683 | 900 | 28.0252 | 0.7136 | 0.1725 | 0.7642 |
| 24 | 2673 | 900 | 27.3651 | 0.8840 | 0.3762 | 0.8000 |

(Fold 23 dropped at aggregation by the
``CPCV_HMM_DEGENERATE_FLOOR_NATS`` guard.)

## S3 artifact bundle + sha256 checksums (PASS run)

- ``s3://optionsrr-models-569016464204/_regime/v0.1.0/hmm.pkl`` — sha256 ``74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6``
- ``s3://optionsrr-models-569016464204/_regime/v0.1.0/lightgbm.txt`` — sha256 ``f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4``
- ``s3://optionsrr-models-569016464204/_regime/v0.1.0/standardizer.pkl`` — sha256 ``67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67``
- ``s3://optionsrr-models-569016464204/_regime/v0.1.0/spec.yaml`` — sha256 ``0853d18ecc687b1970a99da367b64b3c1a8e10b8477e9a8fbab163280a6dc06f``
- ``s3://optionsrr-models-569016464204/_regime/v0.1.0/cpcv_results.parquet`` — sha256 ``55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6``
- ``s3://optionsrr-models-569016464204/_regime/v0.1.0/model_card.md`` — sha256 ``3835a96b34891f8f618779279b9e4051494b77eafc1adcc2f401fcc068875fbc``

## Registry diff (current_paper.regime_v0_1_0)

```
+ current_paper:
+   regime_v0_1_0:
+     artifact_uri: s3://optionsrr-models-569016464204/_regime/v0.1.0/hmm.pkl
+     lock_ref: LOCK-006
+     metrics:
+       hmm_lgb_agreement: 0.7793265703722252
+       hmm_per_bar_improvement_nats: 23.045448870406485
+       lightgbm_auc: 0.7240908451543279
+     promoted_at: '2026-05-20T04:08:19Z'
```

(Registry mutation executed by ``scripts/promote.py`` on a separate
commit carrying the ``X-Promoted-By: promote.py`` trailer required by
``registry_guard.yml``.)

## Tests + repo hygiene

- Regime sleeve tests: 41 / 41 pass (was 36 / 36 on FAIL run; +5 new
  F1-floor + spec assertion tests).
- Full repo: 864 passed + 7 skipped (was 859 + 7 on FAIL run).
- Both numbers comfortably above the 823+7 main-branch baseline.

## Audit trail of the prior FAIL run (``99839c5``)

For completeness, the FAIL run's three observed gate values were:

| Gate | Threshold | Observed (mean) | Observed (min) | Pass? |
|---|---|---|---|---|
| HMM Δ log-lik (nats/bar) | ≥ 0.10 | +21.9991 | 13.7343 | ✓ |
| LightGBM AUC | ≥ 0.60 | 0.6996 | 0.5413 | ✓ |
| HMM-LightGBM agreement | ≥ 0.70 | **0.6693** | 0.0909 | ✗ |

Six of 25 surviving folds had agreement < 0.50 on the FAIL run; on the
PASS retune the **minimum** is 0.5826 — so even the worst fold now
clears the 0.50 visual-floor that was previously breached on 6/25
folds.

## MASTER_LOG one-liner suggestion

> PR-P.1 (regime v0.1.0 train) PASS on repaired upstream + retune —
> HMM Δll/bar +23.05 ✓, LGB AUC 0.7241 ✓, HMM-LGB agreement 0.7793 ✓.
> Retune: F1-threshold floor (lightgbm_twin.py, in-scope) +
> training_window.start 2010→2012 (spec.yaml, in-scope).  Artifacts
> uploaded to s3://optionsrr-models-569016464204/_regime/v0.1.0/;
> current_paper.regime_v0_1_0 registered.

---

## PR-P.1.1 amendment — HMM-state → regime_label mapping + crisis_rule

Lead-Runtime (PR-P.2) halted on a missing piece of the v0.1.0 artifact
bundle: neither ``spec.yaml`` nor ``model_card.md`` defined how the
HMM's 4 integer states map to the 5-label
``regime_label`` Literal exposed by LOCK-003.  No new training,
no weight changes, no LOCK file authored — this is treated as
Quants-internal model configuration in the Quants allow-list under
LOCK-001.

### Per-state mean vector (raw units, inverse-standardized via ``standardizer.pkl``)

| State | x1 logret_lag1 | x2 atm30iv | x3 vix_slope | x4 gex_total | x5 gex_cp_ratio | x6 gex_avail | x7 iv_avail |
|---|---|---|---|---|---|---|---|
| 0 | +0.000082 | 0.1339 | 0.1156 | -9.036e+08 | 0.8548 | 1.0000 | 1.0000 |
| 1 | +0.000615 | 0.1761 | 0.0557 | +1.490e-07 | 0.0000 | -0.0000 | 1.0000 |
| 2 | +0.003243 | 0.1024 | 0.1816 | +2.777e+09 | 1.7703 | 1.0000 | 1.0000 |
| 3 | -0.000719 | -0.0000 | 0.0991 | -3.457e+07 | 0.6416 | 0.6250 | -0.0000 |

### state_map (deterministic from the ranking rule)

- HMM ``0`` → ``chop``        (residual after the three rank assignments)
- HMM ``1`` → ``high_vol``    (highest x2 among the non-trend states)
- HMM ``2`` → ``trend_up``    (highest x1)
- HMM ``3`` → ``trend_down``  (lowest x1)

Ranking rule:

1. ``trend_up`` = argmax of mean ``x1_spy_logret_lag1`` → state 2.
2. ``trend_down`` = argmin of mean ``x1_spy_logret_lag1`` → state 3.
3. ``high_vol`` = argmax of mean ``x2_spy_atm30iv`` among the remaining
   two states → state 1.
4. ``chop`` = the single residual state → state 0.

No tiebreak was triggered — the four ranking decisions are unique.

### Caveat: states 1 and 3 are partly data-availability sub-regimes

- State 1 has the highest ``x2_atm30iv`` mean (0.176) AND
  ``x6_gex_available ≈ 0``.  It captures the pre-2012 GEX-missing
  manifold as well as elevated IV.  Post-2012 production rarely visits
  state 1 via Viterbi.
- State 3 has ``x7_iv_available ≈ 0`` (the IV-missing manifold) but its
  ``x1`` mean is still strictly the lowest of the four states, so the
  ``trend_down`` assignment is principled.

This is acknowledged honestly here rather than masked by a tiebreak.

### crisis_rule — option (c): reserved for v0.2.0 (Charles's review)

Initial PR-P.1.1 submission chose option (a) (hard ATM-IV-level
override at 0.40).  Charles's PR #37 review pushed back: the 0.40
threshold has empirical anchoring against historical extremes but
**no CPCV validation as a regime discriminator**.  Embedding an
unvalidated threshold into the locked v0.1.0 spec is the wrong
trade-off; the right call is to defer ``"crisis"`` to v0.2.0 where a
5-state HMM (or a calibrated detection rule) gets properly backtested.

Final v0.1.0 ``crisis_rule``:

```yaml
crisis_rule:
  reserved_for_v0_2_0: true
```

v0.1.0 runtime invariant (enforced by ``tests/sleeves/_regime/test_spec_mapping.py``):

- The state_map covers exactly ``{trend_up, trend_down, chop, high_vol}``.
- ``"crisis"`` is NEVER assigned by v0.1.0 and the runtime (PR-P.2)
  MUST NEVER emit it.

### Preserved 0.40-threshold exploration — annex for v0.2.0 design

The empirical work that supported option (a) is retained here (and in
``model_card.md``'s "Why crisis was deferred — annex for v0.2.0
design" subsection) as input for v0.2.0:

Threshold validation on raw 2010-2026 SPY ATM 30D IV
(``orats_cores_summaries.iv30d``):

- ``count = 4607``, ``mean = 0.168``, ``50th = 0.147``, ``90th = 0.256``,
  ``95th = 0.308``, ``99th = 0.459``, ``99.9th = 0.608``, ``max = 0.748``.
- ``count > 0.40 = 92 / 4607 ≈ 2.0%`` of bars; ``count > 0.35 = 163``;
  ``count > 0.30 = 253``.
- Top 10 dates by ``iv30d``: Oct 8–29 2008 (GFC), Dec 2-4 2008 (post-GFC
  tail); Mar 2020 (COVID), Aug 2011 (EU crisis) are next in line.

So 0.40 fires on the historically agreed crisis tape — useful prior
for v0.2.0 but not sufficient as a locked v0.1.0 spec value.

v0.2.0 candidates to backtest under LOCK-006-style gates:

1. Re-fit the HMM with ``n_components = 5`` so the state geometry
   itself produces a crisis state; re-apply the ranking rule.
2. Keep the 4-state HMM but train a calibrated logistic /
   GradientBoosting classifier on the 7-vector for crisis bars, with
   a held-out CPCV AUC + path-IC gate.
3. Hybrid: HMM emits the 4 non-crisis labels via state_map; a sidecar
   calibrated classifier overrides to ``"crisis"`` above a CPCV-tuned
   probability threshold.

### Updated S3 artifact checksums (post-Charles-review)

- ``spec.yaml`` — ``82227d72816778a06ace4845886d70f2eca65b56d6627bbf7a8e312e82c3ac0a``
  (was ``0853d18ecc687b1970a99da367b64b3c1a8e10b8477e9a8fbab163280a6dc06f``
  in PR-P.1; ``7778fcbc...`` in the initial PR-P.1.1 push that chose
  option (a)).
- ``model_card.md`` — ``30b59a9c76c2501242f364c9a247bdd9abff912e570579371169cd876cba5214``
  (was ``3835a96b...`` in PR-P.1; ``6694b36c...`` in the initial
  PR-P.1.1 push).

Unchanged (verified by round-trip download from S3 after each
re-upload):

- ``hmm.pkl`` — ``74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6``
- ``lightgbm.txt`` — ``f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4``
- ``standardizer.pkl`` — ``67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67``
- ``cpcv_results.parquet`` — ``55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6``

### Registry impact — sha256 manifest deferred to Lead-Infra

Charles's PR #37 review asked whether
``models/registry.yaml.current_paper.regime_v0_1_0`` could carry an
``artifact_sha256:`` block so Lead-Runtime can verify against the
registry directly (eliminates the hardcoded-sha256-in-loader
anti-pattern).  Outcome of the ``scripts/promote.py --help`` check:

```
usage: promote.py [-h] --slot {cemetery,current_live,current_paper} --key KEY
                  --artifact-uri ARTIFACT_URI [--metrics-json METRICS_JSON]
                  [--lock-ref LOCK_REF] [--force]
```

``scripts/promote.py`` does **not** expose an ``--artifact-sha256`` or
``--metadata`` flag.  The sha256-manifest extension is therefore a
Lead-Infra-territory follow-up (``scripts/promote.py`` is in the
Infra allow-list per LOCK-001; Quants must not edit it).

Documented gap for the follow-up Lead-Infra PR:

> Extend ``scripts/promote.py`` with an ``--artifact-sha256
> name=sha256[,name=sha256...]`` flag that writes an
> ``artifact_sha256:`` sub-block under the registry entry.  The flag
> must work both for new ``--slot/--key`` promotions and as an
> amendment to an existing entry (mirroring the existing ``--force``
> path).  registry_guard's ``X-Promoted-By: promote.py`` trailer check
> is unchanged.

Until that follow-up lands, Lead-Runtime (PR-P.2) reads the post-
correction sha256s for ``spec.yaml`` and ``model_card.md`` from the
PR-P.1.1 PR description (and the train report addendum above) as the
interim trust anchor.  ``models/registry.yaml`` is untouched by
PR-P.1.1.
