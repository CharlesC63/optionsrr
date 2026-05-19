# PR-M — Phase 8 S_FLOW_meta sleeve (proof-of-concept meta-labeler)

> **Inheritance.** PR-G..PR-L landed all five Phase-8 pipeline
> primitives. PR-M is the first end-to-end consumer of the chain.
> The "meta" in `S_FLOW_meta` is **meta-features** — f8 and f9 are
> already sleeve-level summary statistics over raw UW alerts — not
> AFML §3.5 meta-labeling (deferred to a phase-9 ticket; see §13.1
> lock). Phase8.md §10 is the source of truth for the sleeve's
> shape; §13 below records every supersession of that section.

## 0. Pre-flight (Claude Code: run these first)

```
git checkout main && git pull origin main
git log --oneline -1   # expect: cdb5a7d docs(progress) OR newer
uv run pytest -q       # expect: 589 passed, 7 skipped (true baseline)
```

If pytest fails on `ModuleNotFoundError: No module named 'vcr'`, run
the standard fix (per Issue #23):

```
rm -rf .venv && uv sync --extra dev && xattr -dr com.apple.quarantine .venv
uv run pytest -q
```

If 589 ≠ baseline, **stop and ping** — something landed between PR-L
and PR-M kickoff that needs review. Verify `git log --oneline -3`
shows PR-L's squash commit as recent history.

Pre-existing directories to verify present:

```
ls src/optionsr/signals/S_FLOW/      # expect: client.py, features.py, f8.py, f9.py
ls src/optionsr/sleeves/             # expect: A, A2, ..., M, MR, QB, _0DTE, _regime (no S_FLOW_meta yet)
ls tests/sleeves/                    # expect: __init__.py only (no S_FLOW_meta yet)
```

## 1. Branch + scope

- Branch: `feat/phase8-s-flow-meta`
- Forked from `main` at PR-L's squash commit (`88ea4ba`) or later.
- Scaffolding-only PR. **No S3 reads. No live `SFlowClient`. No real
  backfill run.** Synthetic-fixture exercise of the PR-G..PR-L chain
  is the only proof; PR-M2 (deferred) lands the real-data run.
- **No `.github/workflows/` edits.** SOFT-MODE bring-up of
  `ship-rule.yml` is PR-N's job (phase8.md §11).

## 2. Files this PR touches

```
src/optionsr/sleeves/S_FLOW_meta/__init__.py             # NEW — package init + re-exports
src/optionsr/sleeves/S_FLOW_meta/model.py                # NEW — XGBoost wrapper (~120 LOC)
src/optionsr/sleeves/S_FLOW_meta/config.yaml             # NEW — frozen hyperparams (per §10)
src/optionsr/sleeves/S_FLOW_meta/universe.py             # NEW — ALL_S_FLOW_ELIGIBLE resolver (~80 LOC)
src/optionsr/pipeline/backfill.py                        # MOD — add UWReplayClient Protocol
tests/sleeves/S_FLOW_meta/__init__.py                    # NEW — empty
tests/sleeves/S_FLOW_meta/conftest.py                    # NEW — SyntheticUWReplayClient fixture (~120 LOC)
tests/sleeves/S_FLOW_meta/test_model.py                  # NEW — XGBoost unit tests (~80 LOC)
tests/sleeves/S_FLOW_meta/test_integration.py            # NEW — end-to-end chain (~180 LOC)
PROGRESS.md                                              # MOD — this PR's entry
```

**Untouched** (do not edit, do not reorder, do not add fields to):

- `src/optionsr/pipeline/{models,backfill,labels,stitch,walk_forward,ship_metrics}.py`
  — PR-G..PR-L frozen. **EXCEPTION**: `backfill.py` gets one new
  Protocol class (`UWReplayClient`); the existing
  `backfill_feature` function stays unchanged.
- `src/optionsr/signals/S_FLOW/**` — PR-E frozen.
- `src/optionsr/io/{per_ticker_writer,labels_writer}.py` — PR-E/PR-I
  frozen.
- `src/optionsr/lib/afml/**` — math primitives, frozen.
- `pyproject.toml` import-linter contracts — kept at 6. Contract 5's
  ignore (`optionsr.sleeves.S_FLOW_meta -> optionsr.pipeline`) was
  pre-emptively added in PR-G with
  `unmatched_ignore_imports_alerting = "none"`; PR-M makes that
  ignore *active* (S_FLOW_meta now exists and DOES import from
  pipeline). The alerting flag should be left at `"none"` —
  removing it would now succeed but it's belt-and-suspenders for
  the next meta-labeler addition.
- `.github/workflows/**` — PR-N owns the ship-rule.yml SOFT-mode
  bring-up.
- `config/universe.yaml` — PR-M reads it; never modifies.

## 3. Public API

### 3.1 `sleeves/S_FLOW_meta/model.py`

```python
class SFlowMetaModel:
    """XGBoost meta-feature classifier over S_FLOW's f8 + f9.

    Wraps xgboost.XGBClassifier with phase-8 frozen hyperparams loaded
    from config.yaml.  Per PR-M.md §13.2, objective is
    ``multi:softprob`` with ``num_class=3`` (NOT phase8.md §10 line
    584's ``binary:logistic``, which is incompatible with PR-I's
    3-class triple-barrier labels).

    Interface matches PR-K's ``model_factory`` contract: instances are
    sklearn estimators with ``fit(X, y, sample_weight=None)`` and
    ``predict_proba(X) -> np.ndarray of shape (n, 3)``.  PR-K's
    ``_positive_class_proba`` helper extracts the +1-class column via
    ``model.classes_`` lookup — works unchanged.
    """

    def __init__(self, config: dict[str, Any] | None = None) -> None: ...
    def fit(self, X, y, sample_weight=None) -> "SFlowMetaModel": ...
    def predict_proba(self, X) -> np.ndarray: ...

    @property
    def classes_(self) -> np.ndarray:
        """Returns ORIGINAL class labels ``[-1, 0, +1]``, NOT the
        sklearn-canonical remapped ``[0, 1, 2]`` order that
        ``predict_proba`` columns follow.  ``predict_proba[:, i]``
        corresponds to original label ``classes_[i]`` via the
        ``np.searchsorted`` remapping in :meth:`fit`.  Downstream code
        that assumes sklearn convention (``classes_[i] === predict_proba
        column i`` index) will silently break — use this property only
        for label lookup, not column indexing.  PR-K's
        ``_positive_class_proba`` uses ``list(classes_).index(1)``
        which coincidentally returns ``2`` (matching the +1-class
        proba column) because the remapping is monotone-increasing.
        """
```

### 3.2 `sleeves/S_FLOW_meta/config.yaml`

Verbatim from phase8.md §10 lines 567–591 EXCEPT line 584 (objective
supersession — see §13.2):

```yaml
signal_sleeve: S_FLOW
features: [f8, f9]
label_name: tb_h30m_tp1.5sigma_sl1.0sigma
ticker_universe: ALL_S_FLOW_ELIGIBLE
walk_forward:
  n_groups: 6
  n_test_groups: 2
  embargo_pct: 0.01
cost_bps: 5.0      # hard-mode default; soft mode overrides via CLI --mode soft
n_trials: 1
model:
  library: xgboost
  objective: multi:softprob   # PR-M §13.2 supersedes phase8.md §10:584
  num_class: 3                # PR-M §13.2 addition (consistent with multi:softprob)
  learning_rate: 0.05
  max_depth: 4
  n_estimators: 200
  reg_alpha: 0.1
  reg_lambda: 1.0
  seed: 42
```

### 3.3 `sleeves/S_FLOW_meta/universe.py`

```python
def resolve_all_s_flow_eligible(
    *,
    universe_path: Path | None = None,
    feature_registry_root: Path | None = None,
) -> tuple[str, ...]:
    """Resolve ALL_S_FLOW_ELIGIBLE per phase8.md §10 line 593.

    Reads ``config/universe.yaml``'s flat ``tickers`` list, looks up
    each ticker's bucket, filters by
    ``signal_eligibility_defaults[bucket]["S_FLOW"]``, then applies
    per-ticker overrides from
    ``feature_registry/per_ticker/<TICKER>.yaml`` if present.

    MUST NOT cache (phase8.md §10 line 593) — re-evaluated each call
    so universe changes (gated by LOCK-009) propagate immediately.

    Returns the resolved ticker tuple sorted lexicographically for
    determinism in test snapshots.
    """
```

### 3.4 `pipeline/backfill.py` — new `UWReplayClient` Protocol

```python
@runtime_checkable
class UWReplayClient(Protocol):
    """Read-only typed interface for backfill-replay UW data sources.

    Adds an enumeration surface on top of PR-H's :class:`ReplayableClient`:
    callers need to know which (ticker, as_of) pairs the source can
    answer before calling ``backfill_feature``.

    PR-M ships:
      * SyntheticUWReplayClient (tests/sleeves/S_FLOW_meta/conftest.py)
        — in-memory deterministic payloads keyed on (ticker, as_of).
    PR-M2 ships (deferred):
      * S3UWReplayClient — reads s3://optionsr-uw/snapshots/...

    Both satisfy this Protocol structurally; SFlowClient (PR-E) also
    satisfies the inherited ReplayableClient half but does NOT yet
    expose ``list_tickers`` / ``list_as_ofs``.  PR-M2's S3 client gets
    those for free by wrapping a partition index; SFlowClient itself
    is unchanged in PR-M.
    """

    replay_mode: bool  # inherits PR-H's ReplayableClient contract

    def fetch_inputs(
        self, *, as_of: dt.datetime, ticker: str
    ) -> Mapping[str, Any]:
        """Dict the sleeve's compute(...) unpacks.
        For S_FLOW: {"payload": flow_alerts_response,
                     "spot_payload": spot_exposures_response}
        — the shape SFlowClient.fetch_* already produces today."""

    def list_tickers(self) -> Sequence[str]:
        """Tickers with at least one snapshot in this source."""

    def list_as_ofs(
        self, *, ticker: str,
        start: dt.datetime, end: dt.datetime, step: dt.timedelta,
    ) -> Sequence[dt.datetime]:
        """All available as_of times in [start, end) at step cadence
        for a ticker. Backfill harness enumerates sweeps from this."""
```

**Location rationale** (§13.4 lock): the Protocol lives next to the
function that consumes it (`backfill_feature`) rather than a parallel
file under `data/`. Avoids two-source-of-truth drift with the
existing sleeve client modules (`SFlowClient` etc.) which structurally
satisfy the `replay_mode + fetch_inputs` half today. If `backfill.py`
gets too fat (current ~210 LOC; new Protocol adds ~50), split into
`pipeline/_replay.py` as a sibling.

## 4. Step-by-step build order

This PR is order-sensitive because the integration test exercises
the full chain. Build bottom-up so each layer's tests pass before the
next is added:

1. **`UWReplayClient` Protocol in `backfill.py`** + structural-check
   assertion test. The test uses a **local 5-line stub class** (NOT
   `SyntheticUWReplayClient`, which is built in step 5) — it only
   needs to verify the Protocol matches its own attribute schema,
   not that the full fixture works. Forward-referencing step 5
   would create a cyclic build order. Sample stub:
   ```python
   class _ProtocolCheckStub:
       replay_mode = True
       def fetch_inputs(self, *, as_of, ticker): return {}
       def list_tickers(self): return ()
       def list_as_ofs(self, *, ticker, start, end, step): return ()
   ```
2. **`sleeves/S_FLOW_meta/__init__.py`** + **`config.yaml`**. Empty
   `__init__` (or minimal re-exports); config.yaml verbatim per §3.2.
3. **`sleeves/S_FLOW_meta/universe.py`**. Implement
   `resolve_all_s_flow_eligible`. Unit test in `test_integration.py`
   asserts the resolver returns ≥1 tickers from a fixture
   `universe.yaml` (do not hit `config/universe.yaml` in tests).
4. **`sleeves/S_FLOW_meta/model.py`**. Implement `SFlowMetaModel`.
   Unit test in `test_model.py` exercises fit/predict_proba on a
   tiny in-memory matrix (50 rows, 2 features, random ternary y).
   Independent of the pipeline chain (§13.7 lock).
5. **`conftest.py` SyntheticUWReplayClient**. Builds a 1440-event
   synthetic fixture per §13.D (2 tickers × 30 days × 15-min
   cadence). Returns deterministic payloads keyed on (ticker, as_of).
6. **`test_integration.py`**. One end-to-end test (§13.7 lock) that
   chains:
   - SyntheticUWReplayClient → backfill_feature (f8, f9, both tickers)
   - generate_labels (triple-barrier) against synthetic spot path
   - build_training_matrix (PR-J)
   - walk_forward (PR-K) with `model_factory=lambda: SFlowMetaModel()`
   - compute_ship_metrics (PR-L) → ShipMetricsReport
   Asserts: report.metrics has 4 finite floats; report.ship_rule.mode
   defaults to "hard"; report.ship_rule.passed is a bool (don't pin
   pass/fail — synthetic data noise dominates).

## 5. SFlowMetaModel implementation contract

```python
class SFlowMetaModel:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        if config is None:
            config = _load_default_config()  # reads config.yaml
        self._params = {
            "objective": config["model"]["objective"],          # "multi:softprob"
            "num_class": config["model"]["num_class"],          # 3
            "learning_rate": config["model"]["learning_rate"],
            "max_depth": config["model"]["max_depth"],
            "n_estimators": config["model"]["n_estimators"],
            "reg_alpha": config["model"]["reg_alpha"],
            "reg_lambda": config["model"]["reg_lambda"],
            "random_state": config["model"]["seed"],
        }
        self._clf: XGBClassifier | None = None
        self._classes: np.ndarray | None = None

    def fit(self, X, y, sample_weight=None) -> "SFlowMetaModel":
        # XGBoost requires non-negative integer labels for multiclass.
        # PR-I's triple-barrier labels are {-1, 0, +1} — remap to {0, 1, 2}.
        self._classes = np.array([-1, 0, 1], dtype="int64")
        y_remapped = np.searchsorted(self._classes, np.asarray(y))
        self._clf = XGBClassifier(**self._params)
        self._clf.fit(X, y_remapped, sample_weight=sample_weight)
        return self

    def predict_proba(self, X) -> np.ndarray:
        if self._clf is None:
            raise RuntimeError("call .fit() before .predict_proba()")
        return self._clf.predict_proba(X)

    @property
    def classes_(self) -> np.ndarray:
        """ORIGINAL class labels [-1, 0, +1], NOT sklearn-canonical.

        See §13.b ping 2 resolution + the docstring in §3.1.
        ``predict_proba[:, i]`` corresponds to original label
        ``classes_[i]`` via the searchsorted remapping in fit().
        Downstream code that assumes sklearn convention will silently
        break; the non-canonical-ness IS the trick that lets PR-K's
        ``_positive_class_proba`` find the +1 column without
        modification.  test_classes_is_non_canonical_documented
        guards against an accidental "fix" to sklearn convention.
        """
        if self._classes is None:
            raise RuntimeError("call .fit() before accessing .classes_")
        return self._classes
```

**Critical**: PR-K's `_positive_class_proba` uses `list(model.classes_).index(1)`
to find the +1-class column. Our `classes_` property returns
`[-1, 0, 1]` → `.index(1)` returns 2. XGB's `predict_proba` returns
columns in `[0, 1, 2]` order (the remapped labels). Since 2 maps
back to +1, column 2 of `predict_proba` IS the +1-class proba. ✓
This works mechanically without changing PR-K — see §13.2.

## 6. Hard guards

1. `_load_default_config()` rejects a config.yaml missing
   `model.objective == "multi:softprob"` (catch accidental
   regression to phase8.md §10:584's `binary:logistic`).
2. `_load_default_config()` rejects `model.num_class != 3`.
3. `SFlowMetaModel.fit` rejects `y` containing values outside
   `{-1, 0, +1}`.
4. `resolve_all_s_flow_eligible` returns ≥1 ticker; else
   `ValueError("ALL_S_FLOW_ELIGIBLE resolved to 0 tickers — "
   "check signal_eligibility_defaults for S_FLOW: true")`.
5. `SyntheticUWReplayClient.replay_mode is True` (else PR-H's
   `backfill_feature` rejects it).
6. Integration test asserts
   `isinstance(synth_client, UWReplayClient)` AND
   `isinstance(synth_client, ReplayableClient)` — both Protocols
   must hold for the synthetic client.  (Note: SFlowClient
   satisfies ReplayableClient only, not UWReplayClient — that
   asymmetry is intentional per §13b ping 1 resolution.)

## 7. Tests

### `tests/sleeves/S_FLOW_meta/test_model.py` (5 tests)

| # | Test | Pins |
|---|------|------|
| 1 | `test_fit_predict_proba_shape` | 50 rows × 2 features, random ternary y → `proba.shape == (50, 3)` |
| 2 | `test_classes_is_non_canonical_documented` | After fit: `np.array_equal(model.classes_, [-1, 0, 1])`; `proba.shape[1] == 3`; `list(model.classes_).index(1) == 2` (column-index coincidence per §13.b ping 2 resolution). Inline comment: "future regression to sklearn-canonical `classes_` (i.e. returning the remapped `[0, 1, 2]`) will trip this test — re-read PR-M.md §13.b ping 2 before 'fixing.'" |
| 3 | `test_positive_class_proba_column_is_index_2` | PR-K compatibility: `_positive_class_proba(model, X)` returns proba column index 2 verbatim. |
| 4 | `test_predict_proba_before_fit_raises` | `RuntimeError("call .fit()...")`. |
| 5 | `test_config_rejects_binary_logistic` | construct from a dict with `objective="binary:logistic"` → ValueError (catches §13.2 regression). |

### `tests/sleeves/S_FLOW_meta/test_integration.py` (4 tests)

| # | Test | Pins |
|---|------|------|
| 1 | `test_end_to_end_synthetic_chain` | Build 1440-event synthetic fixture; run backfill → labels → stitch → walk_forward → ship_metrics; assert ShipMetricsReport returns; `metrics` has 4 finite floats. |
| 2 | `test_universe_resolver_filters_s_flow_ineligible_buckets` | Fixture universe.yaml with optionsrr_macro tickers (TLT, UUP); resolver excludes them. |
| 3 | `test_synthetic_client_satisfies_uw_replay_protocol` | `isinstance(synth, UWReplayClient)` AND `isinstance(synth, ReplayableClient)` both True. |
| 4 | `test_synthetic_fixture_has_balanced_nonzero_classes` | After stitch with the default seed (20260519), `(y == 1).sum() >= 30` AND `(y == -1).sum() >= 30`. Guards against any future seed change producing degenerate AUC folds that fire PR-K's `auc=0.5` sentinel on the chain test. |

### Backfill protocol test in `tests/pipeline/test_backfill.py` (extend)

| # | Test | Pins |
|---|------|------|
| (new) | `test_uw_replay_client_protocol_check` | Build a local 5-line stub class (NOT `SyntheticUWReplayClient` — see §4 step 1), assert structural `isinstance` against `UWReplayClient`; also verify `SFlowClient` satisfies `ReplayableClient` (existing PR-H test) but NOT `UWReplayClient` (it lacks `list_tickers` / `list_as_ofs`). |

Total new tests: **10** (5 model + 4 integration + 1 protocol). Test
count delta: **+10 net** (no stub removals; PR-G's pipeline stubs are
all landed). Expected post-PR-M: **599 passed, 7 skipped**.

## 8. Synthetic fixture shape (per §13.5 lock)

`SyntheticUWReplayClient` is parameterized at construction:

```python
@dataclass
class SyntheticUWReplayClient:
    tickers: tuple[str, ...] = ("AAPL", "MSFT")
    start: dt.datetime = dt.datetime(2025, 1, 6, 14, 30, tzinfo=dt.UTC)
    days: int = 30
    cadence: dt.timedelta = dt.timedelta(minutes=15)
    seed: int = 20260519
    replay_mode: bool = True
```

Generates payloads deterministically from `(ticker, as_of, seed)`.
Spot path: geometric Brownian motion with μ=0, σ=0.02 (annualised).
Flow alerts: Poisson process with rate 4/min, premium ~ LogNormal,
side ~ Bernoulli(0.55) for AAPL / Bernoulli(0.45) for MSFT (gives
the model ticker-conditioned signal).

Row counts: 2 tickers × 30 days × (6.5h / 15min) = 2 × 30 × 26 =
**1560 raw events**; after PR-I's 30-min horizon drop: **1440 usable
events**. Clears all PR-G..PR-L guards (n_groups=6, T≥30 DSR, AUC
non-zero events) by ≥10×.

## 9. Pre-flight gates (must all pass before pushing)

```
uv run ruff check src/optionsr/sleeves/S_FLOW_meta/ \
                  src/optionsr/pipeline/backfill.py \
                  tests/sleeves/S_FLOW_meta/
uv run ruff format --check src/optionsr/sleeves/S_FLOW_meta/ \
                           src/optionsr/pipeline/backfill.py \
                           tests/sleeves/S_FLOW_meta/
uv run pytest tests/sleeves/S_FLOW_meta/ -v          # expect 9 passed (5 model + 4 integration)
uv run pytest tests/pipeline/test_backfill.py -v     # expect 11 passed (10 existing + 1 new)
uv run pytest -q                                     # expect 599 passed, 7 skipped
uv run lint-imports                                  # 6 contracts kept
```

If `lint-imports` flags the `S_FLOW_meta -> pipeline` import as
unexpected, double-check that Contract 5's `ignore_imports` was
NOT removed when `unmatched_ignore_imports_alerting = "none"`
became active.

## 10. Commit message (final)

```
feat(sleeves): PR-M — Phase 8 S_FLOW_meta sleeve (synthetic PoC)

- New src/optionsr/sleeves/S_FLOW_meta/ package: model.py (XGBoost
  wrapper with frozen phase-8 hyperparams), config.yaml,
  universe.py (ALL_S_FLOW_ELIGIBLE resolver, non-caching).
- One pre-flight supersession of phase8.md §10:584:
  * objective: binary:logistic → multi:softprob (with num_class=3).
    Y from PR-I is 3-class {-1, 0, +1}; binary:logistic is
    incompatible. PR-K's _positive_class_proba helper still finds
    the +1-class column via model.classes_ lookup — mechanically
    compatible with no PR-K changes.
- New UWReplayClient Protocol in pipeline/backfill.py (Protocol
  lives next to its consumer; structural satisfaction by both
  SyntheticUWReplayClient and a future S3UWReplayClient).
- SyntheticUWReplayClient fixture in tests/ produces 1440-event
  PoC dataset (2 tickers × 30 days × 15-min cadence). Clears all
  PR-G..PR-L guards by ≥10×.
- 10 new tests: 5 model unit tests, 4 integration (end-to-end chain,
  universe resolver, Protocol satisfaction, fixture-balance sanity),
  1 backfill Protocol test.
- No S3 reads, no live SFlowClient calls, no .github/workflows/
  edits. PR-M2 (deferred) lands S3UWReplayClient impl. PR-N
  lands the ship-rule.yml SOFT-mode bring-up.

Refs docs/design/phase8.md §10, §11. Lands as PR-M of the Phase-8 PR plan.
```

## 11. PR body skeleton

Same shape as PR-L. Headers: Summary / What this PR DOES / What this
PR does NOT do / Implementation notes (5 items — the §13 supersession
chief among them) / CI / Refs. No `Co-Authored-By: Claude` trailer.
No `🤖 Generated with Claude Code` line.

## 12. Expected delta

- Baseline: **589 passed, 7 skipped**
- Post PR-M: **599 passed, 7 skipped** (`+10` net, no stub removals)
- 6 contracts kept (Contract 5's `S_FLOW_meta -> pipeline` ignore
  becomes active; the `unmatched_ignore_imports_alerting = "none"`
  flag stays so the same pattern works for future meta-labelers).
- ~620 LOC across 9 new files + ~50 LOC added to backfill.py
  (model docstring + 2 new tests bumped the original ~580 estimate).

## 13. LOCKED design decisions (do NOT re-ask)

### §13.1 LOCK: "Meta" means meta-features, not AFML §3.5

`S_FLOW_meta` is a 3-class XGBoost classifier of PR-I's triple-barrier
label using S_FLOW's f8 + f9 as features. The "meta" prefix refers to
the fact that f8/f9 are sleeve-level **summary statistics** over raw
UW alerts — meta-features in the Kaggle sense. It is NOT AFML §3.5
meta-labeling (which would predict whether to take a primary model's
bet from sign(_realised_pnl)).

phase8.md §10 line 570 specifies `label_name:
tb_h30m_tp1.5sigma_sl1.0sigma` — that's PR-I's raw triple-barrier
label (sign of barrier touch), confirming the §10 intent.

**Do NOT**: generate a new "sign-of-PnL" label inline; extend
generate_labels for a primary-model wrapper; re-derive y from
_realised_pnl. AFML §3.5 meta-labeling is a phase-9 ticket.

### §13.2 LOCK: phase8.md §10:584 SUPERSEDED — objective is multi:softprob

| phase8.md line | OLD value | NEW value | Reason |
|---|---|---|---|
| §10 line 584 | `objective: binary:logistic` | `objective: multi:softprob` | y from PR-I is 3-class {-1, 0, +1}; `binary:logistic` requires binary labels and would error or silently coerce |
| (§10 line 584+1, new) | (absent) | `num_class: 3` | required by XGBoost when `objective=multi:softprob` |

**Compatibility check with PR-K**: PR-K's
`_positive_class_proba(model, X_test)` does
`list(model.classes_).index(1)` to find the +1-class column.
SFlowMetaModel.classes_ returns `np.array([-1, 0, 1])`; `.index(1)`
returns 2; XGB's `predict_proba` columns are in remapped order
`[0, 1, 2]` corresponding to original labels `[-1, 0, 1]`; column 2
IS the +1-class proba. PR-K works unchanged.

**Do NOT**: leave `binary:logistic` in config.yaml; PR-M's guard #1
raises if it's there. Do not change PR-K's helper — the
compatibility is structural, not coincidental.

### §13.3 LOCK: SOFT-mode handling

PR-M does NOT modify `.github/workflows/ship-rule.yml`. The hand-run
ship-rule JSON attached to the PR body uses `mode="hard"` by default
(test fixture noise dominates; pass/fail not pinned). PR-N owns the
SOFT-MODE bring-up of the workflow itself per phase8.md §11 line
616.

**Do NOT**: invoke `compute_ship_metrics(..., mode="soft")` in PR-M's
integration test (would set a precedent that the soft override is a
runtime concern; phase8.md §11 keeps it at the CLI layer).

### §13.4 LOCK: UWReplayClient Protocol location

The Protocol lives in `src/optionsr/pipeline/backfill.py` (or a
sibling `pipeline/_replay.py` if backfill.py crosses ~300 LOC). It
does NOT get a parallel definition in `src/optionsr/data/`.

Reasoning: `SFlowClient` in `src/optionsr/signals/S_FLOW/client.py`
already structurally satisfies the `replay_mode + fetch_inputs` half
(via PR-H's `ReplayableClient`). Splitting the new typed surface into
`data/uw_replay.py` would create a two-source-of-truth drift with the
existing sleeve clients. Python `@runtime_checkable Protocol` is
structural — no inheritance required — so all four implementations
(SFlowClient, SyntheticUWReplayClient, future S3UWReplayClient, and
the 5 other sleeve clients post-PR-9) satisfy it the same way.

**Do NOT**: create `src/optionsr/data/uw_replay.py`. If `backfill.py`
exceeds 300 LOC after PR-M, create
`src/optionsr/pipeline/_replay.py` and re-export the Protocol from
`backfill.py` for backward compat.

### §13.5 LOCK: Synthetic fixture shape

2 tickers × 30 trading days × 15-min cadence = 1560 raw events;
after PR-I's 30-min horizon drop: 1440 usable. Sufficient for all
guards (n_groups=6, DSR T≥30, AUC ≥2 non-zero with both signs)
by ≥10×.

**Do NOT** scale up — bigger fixtures slow tests without adding
coverage. Do not scale down — 1 ticker × 30 days = 720 events would
clear guards but skips the group-by-ticker join logic in PR-J.

### §13.6 LOCK: ALL_S_FLOW_ELIGIBLE resolver is non-caching

Per phase8.md §10 line 593: "The resolver MUST NOT cache — it is
re-evaluated each run so universe changes (gated by LOCK-009)
propagate immediately."

`resolve_all_s_flow_eligible(*, universe_path, feature_registry_root)`
re-reads `universe.yaml` and the per-ticker overrides on every call.
No `@functools.lru_cache`; no module-level caching dict.

**Do NOT** memoize, lru_cache, or pre-compute at module import time.
The phase8.md design relies on universe edits propagating without a
process restart (relevant for CI runs that mutate the universe
fixture).

### §13.7 LOCK: Test scope — integration test + standalone model unit tests

`tests/sleeves/S_FLOW_meta/` ships TWO test files:

1. `test_model.py` — 5 unit tests exercising
   `SFlowMetaModel.fit/predict_proba/classes_` on a tiny in-memory
   matrix (50 rows × 2 features, random ternary y). Independent of
   the pipeline chain.
2. `test_integration.py` — 4 tests covering the end-to-end chain
   (synthetic → backfill → labels → stitch → walk_forward →
   ship_metrics), the universe resolver, the Protocol
   satisfaction, and the fixture-balance sanity guard (§13b
   ping 3).

Reasoning: if the XGBoost wrapper regresses for an unrelated reason
(API change, dependency bump), `test_integration.py` fails with a
confusing chain-level error; `test_model.py` localizes the failure to
the wrapper. phase8.md §2.7 line 104 already nominates
`tests/sleeves/S_FLOW_meta/test_model.py` as a deliverable.

**Do NOT**: collapse the two test files into one. The cost of two
files is trivial; the failure-localization value is real.

---

## 13b. Pre-flight ambiguities — ALL RESOLVED before draft

The three ambiguities below were surfaced during PR-M.md drafting
and resolved by Charles in-session.  They are documented here so the
implementing agent can see the rationale without re-asking; the
resolutions are also reflected in §3.1 / §5 / §7 / §12.

1. **`SFlowClient` does NOT satisfy `UWReplayClient`** (lacks
   `list_tickers` / `list_as_ofs`). **RESOLVED — INTENTIONAL.**
   Live HTTP clients are not replay sources. The structural-check
   test asserts non-satisfaction explicitly. PR-M2's
   `S3UWReplayClient` is the one that gets the enumeration surface.

2. **`SFlowMetaModel.classes_` returns `np.array([-1, 0, 1])` (original
   labels), not the sklearn-canonical remapped `[0, 1, 2]`.** This
   is the mechanism that lets PR-K's `_positive_class_proba`
   (`list(model.classes_).index(1)`) find the +1-class column
   without modification, but it diverges from sklearn convention —
   downstream code assuming `classes_[i] === predict_proba column i`
   will silently break. **RESOLVED — KEEP THE TRICK** for PR-M with
   two guardrails:
   - Docstring on `classes_` (in both §3.1 and §5) explicitly states
     the non-canonical-ness and lists the failure mode for downstream
     code.
   - `test_classes_is_non_canonical_documented` in `test_model.py`
     pins all three assertions (original labels, predict_proba 3
     columns, list-index trick) so any "fix" toward sklearn-canonical
     trips the test.

   Option (c) — adding an `original_classes_` attribute and making
   `classes_` canonical — is the cleaner long-term fix but expands
   PR-M's blast radius into PR-K. Deferred to a future cleanup PR
   if/when sklearn-convention friction surfaces.

3. **Synthetic fixture's seed-dependent label balance.** If a random
   seed produces degenerate folds (e.g., a test fold with only
   `y == 0`), PR-K's `auc=0.5` sentinel fires on the integration
   test. **RESOLVED — PIN SEED + ADD SANITY TEST.** Seed pinned at
   `20260519` in `SyntheticUWReplayClient.__init__`. New test
   `test_synthetic_fixture_has_balanced_nonzero_classes` in
   `test_integration.py` asserts `(y == 1).sum() >= 30` and
   `(y == -1).sum() >= 30` after stitch; future seed changes that
   produce degenerate fixtures trip this test before they reach the
   chain test.

If you encounter ambiguity that ISN'T covered by §13.1–§13.7 or this
§13b, ping before guessing — same rule as PR-G..PR-L.

## 14. Post-merge plan

PR-M baseline post-merge: **599 passed, 7 skipped**.

Launch PR-N (`docs/handoffs/PR-N.md` — not yet drafted) only after:
- PR-M squash-merged.
- `git pull origin main` shows the new HEAD.
- `uv run pytest -q` shows 599 baseline (rebuild venv if needed per
  Issue #23).

PR-N's scope per phase8.md §11:
- `scripts/compute_ship_metrics.py` CLI.
- `.github/workflows/ship-rule.yml` SOFT-MODE bring-up.
- Bonus (per Issue #23): add `pytest` as 8th required workflow +
  interpreter-version assertion.

PR-M2 (real-data, deferred) lands the `S3UWReplayClient` impl. Open
as a separate handoff after PR-N is green.
