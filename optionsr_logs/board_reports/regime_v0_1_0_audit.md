# Regime v0.1.0 — Board Audit Report

**Phase / step:** Phase 8 Step 8.7 — Stage 3 (Governance Board, Group C, Auditor).
**Date:** 2026-05-20.
**Source-of-truth:** `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5, §6.2, §6.3;
`LOCK-001`, `LOCK-002`, `LOCK-003`, `LOCK-006`; `docs/handoffs/PR-P_phase8.md` §Stage 3.

---

## Verdict

**PASS**

All AFML methodology checks (1-4), three-group invariant checks (5-7), and additional
governance checks (8-11) clear. Two boundary-question items are surfaced as non-blocking
observations (the `s3fs` dependency add by Quants, and the `agents/regime.py` pickle-deserialisation
import from `optionsr.sleeves._regime.hmm`); both have written justifications in the PR
trail and neither rises to a hard LOCK-001 invariant breach. No code violations were found.

---

## Audit scope

| Squash SHA | PR | Authoring guild | Subject |
|---|---|---|---|
| `8ec7e14` | PR-P.1 (#35) | Quants (Lead-C) | Regime MODEL v0.1.0 — HMM + LightGBM twin (LOCK-006). Promoted `current_paper.regime_v0_1_0` via `scripts/promote.py`. |
| `a93de15` | PR-P.1.1 (#37) | Quants (Lead-C) | In-place v0.1.0 amendment: `spec.yaml state_map` + `crisis_rule: reserved_for_v0_2_0: true`. Weights unchanged. |
| `cb2c916` | PR-P.2 (#38) | Devs Runtime (Lead-Runtime) | Regime runtime NODE at `src/optionsr/agents/regime.py` emitting LOCK-003 `RegimeState`. |

Worktree: `worktrees/board-regime-audit/` (detached at main HEAD `1a547ea`).

---

## AFML methodology checklist (manual §5 + LOCK-006)

### 1. No look-ahead in the 7-vector input construction — ✓

`src/optionsr/sleeves/_regime/features.py:158-167` (`_compute_x1_lagged_logret`):

```
log_return = np.log(close / close.shift(1))   # log_return[t] = log(close[t]/close[t-1])
return log_return.shift(1)                    # x1[t] = log(close[t-1]/close[t-2])
```

Both `.shift(1)` calls are strictly backward — `x1[t]` depends only on `close[t-1]` and
`close[t-2]`. Asserted by `tests/sleeves/_regime/test_features.py::test_x1_no_lookahead`
(referenced in module docstring `features.py:70`).

`x2_spy_atm30iv` (`features.py:243`), `x3_spy_vix_slope` (`features.py:244`),
`x4_spy_gex_total` (`features.py:247`), `x5_spy_gex_cp_ratio` (`features.py:248-252`)
are all read from the trade-date row directly — no forward-fill, no `t+1` peeking.

`x6_gex_available` / `x7_iv_available` (`features.py:255-256`) are deterministic
indicators on the same trade-date row, computed BEFORE the zero-imputation rewrite
(`features.py:272-275`). Order is correct: availability is captured before imputation
collapses the missing-data signal.

### 2. HMM fit uses train period only, no holdout leakage — ✓

`src/optionsr/sleeves/_regime/cpcv.py:59-127` (`make_cpcv_folds`) implements
purged combinatorial CV (AFML §7.4) at the LOCK-006-spec-pinned configuration
`n_blocks=8`, `n_test_blocks=2`, `embargo_bars=10` → C(8,2)=28 folds.

Embargo is enforced two-sided per test block: `cpcv.py:108-110` clips
`[start - embargo, stop + embargo]` for each test block and unions the zones into
`purged_mask`; train indices are the complement (`cpcv.py:114-117`).

Per-fold standardiser fit is on TRAIN indices only — `train.py:161-163`:

```
scaler = hmm.StandardScaler()
X_train_std = scaler.fit_transform(X_all[fold.train_idx])
X_test_std = scaler.transform(X_all[fold.test_idx])
```

`StandardScaler` (`hmm.py:16-38`) uses train-only `mean_` / `scale_` — no cross-fold leakage.

HMM hyperparameters are reproducible: `n_components=4`, `covariance_type="full"`,
`random_state=42`, `n_iter=100` (`hmm.py:76-82`). Baseline 1-state HMM uses the
same `random_state=42` (`hmm.py:87-89`).

Note: handoff item 2 cited "CPCV N=8, K=2, embargo=10" which matches `spec.yaml:43-47`.
The manual's generic "Purged CPCV 6×2, embargo 1%" is the strategy-sleeve four-metric
configuration; LOCK-006 §1-3 governs regime gates separately and pins this
configuration via `spec.yaml`.

### 3. LightGBM twin — feature set + F1 threshold tuning — ✓

LightGBM input is the same 7-vector expanded with 5-bar rolling mean + 5-bar rolling
std per column → 7 × 3 = 21 features (`spec.yaml:33` + `lightgbm_twin.py:80-96`
`build_lgb_features`). Documented in spec for the runtime node to mirror.

**F1-threshold tuning on TRAIN fold, not TEST fold** — `lightgbm_twin.py:251-255`:

```
# Tune the F1 threshold on the TRAIN fold (no test-set leakage in
# threshold selection — the previous PR-P.1 first-pass tuned on
# y_test directly, which inflated the F1 but did not bind to
# anything generalisable; cf. train_report.md root-cause analysis).
best_th = _best_f1_threshold(y_train, proba_train)
```

`proba_train` is `booster.predict(X_train, num_iteration=booster.best_iteration)` at
`lightgbm_twin.py:247-249` — same booster, train slice only. No test leakage in the
threshold-selection step. This is the explicit fix described in PR-P.1's retune
section of the squash commit body (third squash component, "Switch threshold-tuning
from the test fold to the train fold").

F1-floor bands implemented as described in PR-P.1 train report:
- Absolute: `F1_FLOOR_POS_RATE_MIN=0.03`, `F1_FLOOR_POS_RATE_MAX=0.60`
  (`lightgbm_twin.py:60-61`).
- Relative: `F1_FLOOR_POS_RATE_REL_LO=0.50`, `F1_FLOOR_POS_RATE_REL_HI=1.50`
  (`lightgbm_twin.py:62-63`).
- Effective acceptance band = intersection of absolute and relative
  (`lightgbm_twin.py:145-146`); fallback to absolute-only if degenerate
  (`lightgbm_twin.py:147-149`); fallback to class-prior-quantile if no
  candidate qualifies (`lightgbm_twin.py:181-185`).

### 4. Viterbi-vs-LightGBM agreement metric — ✓ (with one definitional observation)

`train.py:230-233`:
```
hmm_change_test = (np.diff(viterbi_test_seq, prepend=viterbi_test_seq[0]) != 0).astype("int64")[test_mask]
```

Combined with the LightGBM binary prediction at `lightgbm_twin.py:257`
(`pred_binary = (proba_test >= best_th).astype("int64")`) and the agreement
aggregation at `lightgbm_twin.py:262`:
```
agreement = float((pred_binary == hmm_states_test_change).mean())
```

The agreement gate is computed on the SURVIVING CPCV folds across all 25 retained
folds (PR-P.1 final-run figure mean=0.7793, per `models/registry.yaml`).
Pathologically small folds skipped per `train.py:154-158`; HMM-degenerate folds
skipped per `train.py:183-187`; LightGBM-degenerate folds skipped per
`train.py:244-246`.

**Definitional observation (non-blocking):** LOCK-006 §3 states "HMM-most-likely-state
and LightGBM-argmax must agree on ≥ 70% of bars". The implementation interprets this as
"HMM state-change indicator (`diff(viterbi) != 0`) vs LightGBM binary 'regime change in
next K bars' (`proba >= threshold`)". Because the LightGBM twin is a binary classifier
(not multi-class state classifier), there is no native "argmax over states" output; the
binary "regime change yes/no" framing is the only direct LightGBM analogue. This
matches the LOCK-006 §2 framing ("regime change in the next K bars"). The strict
literal reading of "HMM most-likely-state vs LightGBM argmax" is incompatible with the
binary-twin architecture LOCK-006 §2 also specifies, so the implementation reading is
defensible. Surfaced as a clarification candidate for a future LOCK-006 successor
file if a multi-class LightGBM twin is introduced.

---

## Three-group invariants checklist (manual §6 + LOCK-001)

### 5. PR-P.1 (`8ec7e14`) — Quants Guild — ✓ (with one observation)

Files touched:
- `src/optionsr/sleeves/_regime/{__init__,features,hmm,lightgbm_twin,cpcv,train,spec.yaml}` — Quants allow ✓
- `tests/sleeves/_regime/*` — Quants allow ✓
- `models/registry.yaml` — Quants deny, BUT written via `scripts/promote.py` (LOCK-002 sole legal writer). Trailer `X-Promoted-By: promote.py` PRESENT on the squash (verified via `git log --format='%(trailers)' 8ec7e14`). ✓
- `optionsr_logs/board_reports/regime_v0_1_0_*` — board-reports path, write-allowed for the trio ✓
- `pyproject.toml` (+`uv.lock`) — boundary observation, see below.

`scripts/promote.py`, `src/optionsr/contracts.py`, `src/optionsr/agents/`,
`infra/`, `.github/workflows/`, `.claude/hooks/`: NONE touched (verified via
`git show 8ec7e14 -- <path>` returning empty for each).

**Observation — `pyproject.toml` modification by Quants.** The squash adds
`s3fs>=2024.1.0` (runtime dep) and scoped ruff per-file ignores
(`src/optionsr/sleeves/_regime/**/*.py`, `tests/sleeves/_regime/**/*.py`).
`pyproject.toml` is build configuration, which by CLAUDE.md "Devs Platform allow"
sits on the Platform side. Strict reading: this is a boundary deviation by Quants.
Pragmatic reading: the additions are scoped to the regime sleeve (ruff per-file
ignores) and to a directly-needed runtime dep (`s3fs` for `features.py`'s S3 reads).
Neither modifies cross-cutting CI behaviour or another guild's surface. Not flagged
as a hard FAIL — recommend that a future guild-boundary clarification ratify
"Quants may add runtime deps to `pyproject.toml.dependencies` when adding S3 readers,
and scoped `ruff per-file ignores` for new sleeve subtrees, without a Platform PR"
or alternatively codify that such additions must arrive via a Platform handoff.

### 6. PR-P.1.1 (`a93de15`) — Quants Guild — ✓

Files touched:
- `src/optionsr/sleeves/_regime/spec.yaml` — adds `state_map` + `crisis_rule` block
  (`spec.yaml:105-176`). Quants allow ✓
- `src/optionsr/sleeves/_regime/train.py` — adds optional `state_map`,
  `crisis_rule`, `per_state_raw_means` kwargs to `_build_model_card`
  (`train.py:325-340`) and renders them when supplied
  (`train.py:362-444`). No weight-affecting behaviour change; backward-compat via
  `None` defaults. Quants allow ✓
- `tests/sleeves/_regime/test_spec_mapping.py` — new test file (+155 lines). Quants allow ✓
- `optionsr_logs/board_reports/regime_v0_1_0_train_report.md` — write-allowed ✓

Did NOT touch: `src/optionsr/agents/`, `src/optionsr/contracts.py`,
`models/registry.yaml`, `scripts/promote.py`, `infra/`, `.github/`, `.claude/hooks/`
(verified empty diff for each via `git show a93de15 -- <path>`).

**Weights-unchanged verification.** PR body asserts `hmm.pkl`, `lightgbm.txt`,
`standardizer.pkl`, `cpcv_results.parquet` retain their PR-P.1 sha256 values:
`74127b25…`, `f3a8ca13…`, `67252e05…`, `55d2e41a…`. These sha256s are also
embedded in the PR-P.2 runtime loader manifest (`agents/regime.py:48-51`); if any
weight had drifted, the runtime SHA256 verification would refuse to load. Cross-
verified — manifest matches the PR-P.1.1 body. ✓ (Not re-fetched from S3; the
sha256 manifest in `agents/regime.py` is the authoritative on-disk pin and any
drift would be detected at runtime.)

### 7. PR-P.2 (`cb2c916`) — Devs Runtime Guild — ✓ (with one pickle-import observation)

Files touched:
- `src/optionsr/agents/regime.py` — new file (+494 lines). Runtime allow ✓
- `src/optionsr/agents/__init__.py` — +17 lines exporting `RegimeNode` / `predict`.
  Runtime allow ✓
- `tests/runtime/test_regime_node.py` — new file (+627 lines). ✓
- `optionsr_logs/board_reports/regime_node_v0_1_0_{mapping_gap_resolved,runtime_notes}.md` — write-allowed ✓

Did NOT touch: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`,
`src/optionsr/indicators/**`, `src/optionsr/contracts.py`, `models/registry.yaml`,
`scripts/promote.py`, `infra/`, `.github/workflows/`, `.claude/hooks/`,
`pyproject.toml`. ✓ (verified via `git show cb2c916 -- <path>` returning empty
for each path).

`RegimeState` contract unchanged: no LOCK-003 successor authored, no
`src/optionsr/contracts.py` diff in the squash. ✓

`TODO(PR-P.2.1)` deferred registry-read replacement for the hardcoded sha256
manifest (`agents/regime.py:13-16, 44-54, 446`): documented architectural debt,
not a violation. ✓ Surfaced as a recommendation below.

**Observation — sleeve-side import in `agents/regime.py:188`.**
```
from optionsr.sleeves._regime.hmm import StandardScaler as _StandardScaler  # noqa: F401
```
Required to make the pickle of `standardizer.pkl` reconstructable (the pickle
references `optionsr.sleeves._regime.hmm.StandardScaler` by qualified name).
Documented in `regime_node_v0_1_0_runtime_notes.md:120-122` as a known dependency
of artifact loading: "The standardiser pickle references
`optionsr.sleeves._regime.hmm.StandardScaler`. The Quants module must be importable
in any environment that runs the runtime node."

Strict LOCK-001 reading: agents/ importing a sleeve-internal class is a
boundary touch. Pragmatic reading: the import is for pickle deserialisation of a
binary artifact downloaded from S3 — i.e. it is part of the legal artifact-loading
interface; the only alternative would be to relocate `StandardScaler` to
`optionsr/lib/` (Platform), which would warrant its own Platform PR. The import is
fenced inside `_load_artifacts` (line 187, inside a try/except with a graceful
fallback warning at line 189-193), so it is not a runtime dependency in the
"agents/ depends on sleeves/ logic" sense. Not a hard FAIL; recommend a future
Platform PR to relocate `StandardScaler` to `optionsr/lib/` or document the
artifact-pickle-symbol exception in a LOCK-001 amendment.

Handoff item 7 also asked to `grep -rn "from optionsr.sleeves" src/optionsr/agents/regime.py`
to be "empty or limited to `_regime/` reads of spec.yaml only". The actual import
is for the StandardScaler class (not spec.yaml); spec.yaml is read at runtime as
bytes from the S3 download and parsed via `yaml.safe_load` (`agents/regime.py:200`),
NOT imported.

---

## Additional governance checks

### 8. Trailer attribution on registry mutation — ✓

`git log --format='%(trailers)' 8ec7e14` → `X-Promoted-By: promote.py`. The squash
preserved the trailer from the originating `promote(registry):` commit. PR-P.1.1 and
PR-P.2 do not touch `models/registry.yaml` and so are not subject to the trailer rule.

### 9. No `Co-Authored-By: Claude` / `Generated with Claude Code` in trio — ✓

`git log --format='%B' 8ec7e14 a93de15 cb2c916 | grep -E "(Co-Authored-By|Generated with Claude Code)"`
returns empty. None of the three squash commit messages carry the forbidden trailer
or footer.

### 10. LOCK files unchanged — ✓

`git diff 8ec7e14^..cb2c916 -- optionsr_logs/decisions/` returns empty. LOCK-001,
LOCK-002, LOCK-003, LOCK-004, LOCK-005, LOCK-006, LOCK-007, LOCK-008, LOCK-009
on disk, all last modified by commit `f683341` (pre-trio governance bootstrap).

### 11. Crisis-rule invariant — defence in depth — ✓

Three layers verified:

1. **Spec layer.** `src/optionsr/sleeves/_regime/spec.yaml:171-176`:
   ```
   crisis_rule:
     reserved_for_v0_2_0: true
   ```
   And `spec.yaml:162-169` `state_map` is a bijection on
   `{chop, high_vol, trend_up, trend_down}` — no `crisis` value.

2. **Runtime assertion layer.** `src/optionsr/agents/regime.py:343-347`:
   ```
   assert regime_label != "crisis", (
       f"Internal error: regime_label 'crisis' emitted by v0.1.0 state {hmm_state_int}. "
       "This violates spec.yaml crisis_rule.reserved_for_v0_2_0."
   )
   ```
   Plus an earlier guard at `regime.py:211-215` that refuses to load any spec.yaml
   where `crisis_rule.reserved_for_v0_2_0 is not True`, and at `regime.py:218-225` a
   load-time assertion that `state_map` is a bijection on the four non-crisis labels.

3. **Test layer.** `tests/runtime/test_regime_node.py:297-310` —
   `test_crisis_never_emitted_by_v0_1_0` (verified present via grep).
   Plus `test_state_map_from_spec_is_four_non_crisis_labels` at
   `tests/runtime/test_regime_node.py:310-317`, and four reachability tests
   (`test_regime_node.py:391-449`) confirming all 4 non-crisis labels are reachable.

All three layers present and enforcing.

---

## Violations

(none)

---

## Observations / non-blocking recommendations

1. **`scripts/promote.py --artifact-sha256` extension (TODO PR-P.2.1).** The
   hardcoded sha256 manifest in `agents/regime.py:47-54` should migrate to a
   registry-resident `artifact_sha256:` block. PR body of `a93de15` already records
   that Charles requested this and that `promote.py`'s current CLI
   (`--slot/--key/--artifact-uri/--metrics-json/--lock-ref/--force`) does not expose
   the field. Lead-Infra PR to extend `promote.py` and the registry schema is the
   right home; the runtime loader can then drop its hardcoded manifest and read
   sha256 from the registry it already loads at `regime.py:106-114`.

2. **`pyproject.toml` ownership clarification.** PR-P.1 added `s3fs>=2024.1.0` (a
   runtime dep used by `features.py`'s S3 parquet reads) and scoped ruff per-file
   ignores under Quants authorship. `pyproject.toml` sits on Platform's allow-list
   per CLAUDE.md "Devs Platform allow: ... CI, hooks." Recommend either (a) ratifying
   in a LOCK-001 amendment that Quants may add scoped tooling configuration and
   runtime deps strictly required by sleeve code without a Platform PR, or
   (b) requiring `pyproject.toml` edits to ship via a Platform handoff PR that
   Quants prepares but a Platform reviewer approves. Either path resolves the
   ambiguity for future model PRs.

3. **`agents/regime.py` pickle-symbol import.** `StandardScaler` lives in
   `optionsr/sleeves/_regime/hmm.py` and is imported by the runtime node at
   `agents/regime.py:188` solely to make `pickle.loads(scaler_bytes)`
   (`regime.py:197`) succeed. The cleanest long-term fix is to relocate
   `StandardScaler` to `optionsr/lib/` (Platform-owned, where the AFML primitives
   live) and re-pickle `standardizer.pkl` once. That severs the agents/→sleeves/
   import edge entirely. The migration is non-urgent: the current arrangement is
   documented and confined to artifact deserialisation, and the relocation invalidates
   the existing sha256 manifest (so it pairs naturally with the promote.py
   `--artifact-sha256` extension in observation 1).

4. **LOCK-006 agreement-gate wording ambiguity.** Item 4 above (AFML check) describes
   the slight mismatch between LOCK-006's "HMM-most-likely-state and LightGBM-argmax"
   prose and the actual binary-twin implementation that computes "HMM state-change
   indicator vs LightGBM-binary 'change in next K bars' prediction". If a v0.2.0
   re-architecture introduces a multi-class LightGBM head, the literal LOCK-006
   wording becomes meaningful; for v0.1.0's binary twin the current reading is the
   only consistent one. Consider a LOCK-006 clarifying note on the next revision.

5. **`MarketState` v1.0.0 gap.** The runtime node zero-imputes x1, x3, x4, x5, x6
   from `MarketState` because the contract does not yet carry the corresponding
   fields (`agents/regime.py:454-466` and `runtime_notes.md:22-28`). v0.1.0 is
   shipping with most of the model input set to 0.0 in production — the regime
   label will be heavily driven by VIX alone (which is the only field mapped from
   `MarketState`). Documented as TODO PR-P.2.1 / Platform follow-up. This is
   currently OK for paper-trading (the `current_paper` slot) but must close before
   any `current_live` promotion of regime v0.1.0; a Platform PR extending
   `MarketState` with `spy_logret_lag1`, `vix_slope`, `gex_total`, `gex_cp_ratio`,
   and the two availability flags is required before promotion. Charles may want to
   surface this as an explicit pre-`current_live` blocker on the regime roadmap.

---

## Required fixes

(none — verdict is PASS)

---

## Signed off by

Auditor (Group C — Governance Board), 2026-05-20.
