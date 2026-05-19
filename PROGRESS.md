# PROGRESS

Append-only worktree journal. One section per session. The `progress-required.sh` Stop hook blocks session end if this file was not updated during the session.

---

## 2026-05-17 · Phase 4 bootstrap — pre-Claude-Code prep

- `.claude/settings.json` extended with `SessionStart` hook so `progress-required.sh` works correctly.
- `.claude/hooks/session-start-marker.sh` added (auto-writes `.claude/session_start_marker` on boot).
- `PROGRESS.md` seeded so the Stop hook does not block the first Claude Code session.
- `.claude/session_start_marker` added to `.gitignore`.

Next: Claude Code session 1 — implement `src/optionsr/contracts.py` and `src/optionsr/lib/stable.py` end-to-end per LOCK-003.

---

## 2026-05-17 · Devs Platform · contracts.py + lib/stable.py (LOCK-003)

Branch: `feat/contracts-lock-003` (worktree `worktrees/contracts/`).

- `src/optionsr/lib/stable.py` — new. `@stable_contract(version, lock)` decorator;
  attaches `__contract_version__` and `__contract_lock__` to the decorated class;
  no method wrapping, safe on Pydantic v2 `BaseModel`.
- `src/optionsr/contracts.py` — new. Six Pydantic v2 models, each decorated
  `@stable_contract(version="1.0.0", lock="LOCK-003")`:
  `AgentInput`, `AgentOutput`, `MarketState`, `TradingState`, `HypothesisSpec`,
  `RegimeState`. Five are `frozen=True`; `TradingState` is mutable because
  Risk/Execution agents mutate cash/positions in place.
- `tests/contracts/test_contracts.py` — new. Golden-file JSON-schema snapshots
  (first run writes + passes with warning; subsequent runs assert byte equality
  and emit a unified diff on drift) plus decorator-attribute assertions.
- `tests/contracts/golden/*.json` — generated initial snapshots checked in.
- `worktrees/contracts/PLAN.md` — design doc; per-model field spec + assumptions.

Gates (all green in worktree):
- `pytest tests/contracts/ -v` → 12 passed
- `mypy --strict src/optionsr/contracts.py` → Success
- `ruff check` on the three new files → all checks passed
- `lint-imports` (import-linter) → 3 contracts kept, 0 broken

Deviations from PLAN.md: none.

Cross-guild handoff flagged to reviewer: `.github/workflows/contract-compat.yml`
requires a NEW `LOCK-NNN.md` file in any PR that touches `contracts.py`.
Initial creation of the file is outside the LOCK-003 spec's "signature change"
case (rule 3 of LOCK-003 explicitly says new contracts do not need a new LOCK),
and `optionsr_logs/decisions/` is outside the Platform-Lead allow list.
CI will likely fail this PR; resolution belongs with the auditor (either
amend the workflow to exempt initial creation, or land a paired LOCK-009).
Platform Lead did not silently edit either path.

Next: depends on Auditor decision on the CI exception above. Once unblocked,
runtime LangGraph nodes can begin consuming `AgentInput` / `AgentOutput` and
the Hypothesis/Regime agents can begin emitting their typed outputs.

---

## 2026-05-17 · Devs Platform · contract-compat.yml: initial-creation exemption

Follow-up to the cross-guild handoff flagged in the previous section.
Re-reading `CLAUDE.md`: CI is in the Platform Lead allow list, so the fix
belongs here.

- Amended `.github/workflows/contract-compat.yml` step "Diff contracts.py vs
  base branch": added a `git cat-file -e` probe against the base ref. When
  `src/optionsr/contracts.py` does not exist on the base ref the step now
  short-circuits `changed=false`, exempting the initial-creation case.
  The modification case is unchanged: any edit to an existing
  `contracts.py` still requires a paired new LOCK + version bump.
- Authority: LOCK-003 rule 3 verbatim — *"Adding a new `@stable_contract`
  function does not require a new LOCK on its own — it requires citing the
  LOCK that authorised the new interface (commonly LOCK-001 for the
  initial roster)."* The previous heuristic implicitly conflated "new
  contract" with "modified contract"; this commit aligns the gate with the
  written policy.
- No LOCK-009 created. The whole point is that LOCK-003 already covers
  this case.

Next: monitor CI on PR #1; expect all six workflows green.

## 2026-05-17 · Devs Platform · Phase 6 AFML primitives (LOCK-003)

Branch: `feat/afml-primitives` (forked from `main` @ 0712446).

Landed nine AFML primitives under `src/optionsr/lib/afml/`, each with a
matching test module under `tests/afml/`:

- `bars.py`        / `test_bars.py`         — Ch 2: `dollar_bars`, `premium_imbalance_bars`
- `frac_diff.py`   / `test_frac_diff.py`    — Ch 5: `find_min_d`, `frac_diff_FFD`
- `labels.py`      / `test_labels.py`       — Ch 3: `triple_barrier_labels`, `filtered_triple_barrier`
- `weights.py`     / `test_weights.py`      — Ch 4: `time_decay`, `uniqueness_x_return`
- `cpcv.py`        / `test_cpcv.py`         — Ch 7: `PurgedCPCV`
- `pbo.py`         / `test_pbo.py`          — Ch 11: `compute_pbo`
- `dsr.py`         / `test_dsr.py`          — Ch 14: `deflated_sharpe`
- `minbtl.py`      / `test_minbtl.py`       — Ch 8: `min_backtest_length`  (this session)
- `importance.py`  / `test_importance.py`   — Ch 8.5: `mdi`, `mda`, `sfi`, `shap_importance` (this session)

`__init__.py` wires the public surface explicitly (`from .<module> import ...`
+ `__all__`). `pyproject.toml` extends `mypy --strict` to
`optionsr.lib.afml.*` and adds `per-file-ignores` for the AFML package /
tests covering `N802 N803 N806 RUF002 RUF003` — these guard López de
Prado's mathematical notation (`X` design matrices, `T` sample lengths,
`N` trial counts, `frac_diff_FFD`, Greek letters in equation comments)
which is intentional and scoped to the AFML paths only.

Intentional deviations from manual §10:

(i)  `frac_diff.py` does not write per-ticker `d` to
     `feature_registry/per_ticker/` — that directory does not exist and
     creating empty seeds would muddle LOCK-005. Phase 7 will wire the
     disk write.
(ii) `dsr.py` takes `trial_count` as a function parameter rather than
     reading `optionsr_logs/trial_manifest.json`. Math primitives must
     not touch disk; manifest wiring is Phase 8+.

Pre-flight gates (all green):

- `uv run pytest tests/afml/ -v` — 80 passed
- `uv run mypy --strict src/optionsr/lib/afml/` — 10 files, no issues
- `uv run ruff check src/optionsr/lib/afml/ tests/afml/` — all checks passed
- `uv run lint-imports --config pyproject.toml` — 3 contracts kept, 0 broken
- `uv run pytest tests/contracts/ tests/indicators/ tests/registry/ -q` — 121 passed, 7 skipped
- `uv run mypy --strict src/optionsr/contracts.py` — no issues

Next: Phase 7 — signal-sleeve clients.

## 2026-05-18 · Quants · PR-E: S-FLOW sleeve + per-ticker Parquet writer

Branch: `feat/signal-S_FLOW` (forked from `main` @ `fbb9ef4`).

### Endpoint shape verification (pre-coding)

Probed the live UW API against SPY with `UNUSUAL_WHALES_TOKEN` to lock
the actual response shape before writing a single extractor:

- `/api/option-trades/flow-alerts` returns **rule-aggregated alerts**
  (`RepeatedHits`, `FloorTradeSmallCap`, etc.), not a raw trade tape.
  Each row carries `created_at`, `ticker`, `total_premium`,
  `total_ask_side_prem`, `total_bid_side_prem`. No `is_aggressive`
  field. The handoff's per-trade f8 formula was redefined to alert
  level: `Σ (total_ask_side_prem - total_bid_side_prem) / Σ total_premium`,
  algebraically equivalent to `Σ (ask_perc - bid_perc) * premium` but
  computed directly off the pre-split totals.
- `/api/stock/{ticker}/spot-exposures` per-minute rows DO carry both
  `start_time` (minute-aligned ISO 8601 UTC) and `price` (decimal
  string), so a single endpoint covers f9's 1-min `dP` regression
  without adding a candles endpoint to the allow-list.
- `/api/stock/{ticker}/option-contracts` does not exist in the OpenAPI
  spec; the original handoff reference was dropped.

User reviewed and locked the redefinitions before coding began.

### Landed code

Sleeve:
- `src/optionsr/signals/S_FLOW/client.py` — `SFlowClient` with
  `ENDPOINTS = ["/api/option-trades/flow-alerts",
                "/api/stock/{ticker}/spot-exposures"]`.
- `src/optionsr/signals/S_FLOW/_common.py` — `extract_rows`,
  `parse_iso_utc` (raises on naive), `require_tz_aware`,
  `floor_to_minute`, `filter_alerts`, `aggregate_buckets`,
  `parse_spot_series`.
- `src/optionsr/signals/S_FLOW/f8.py` — `aggressive_flow.compute`.
- `src/optionsr/signals/S_FLOW/f9.py` — `vwks.compute` (sample
  ddof=1 stats; returns NaN if N<5 or var<1e-6).
- `src/optionsr/signals/S_FLOW/features.py` — public re-exports plus
  `compute_and_write_aggressive_flow` and `compute_and_write_vwks`
  that wire S_FLOW to the per-ticker Parquet writer.
- `src/optionsr/signals/S_FLOW/spec.yaml` — sleeve manifest with the
  §13 pitfall audit (`p1_lookahead: APPLIES_HARD_GUARD`,
  `p2_retail_vs_institutional: APPLIES`,
  `p5_market_tide_calm: APPLIES_AT_STRATEGY`,
  `p5_nbbo_drift: APPLIES_HARD_GUARD`, `p7_never_mix_horizons: APPLIES`).
- `feature_registry/cards/f8.yaml`, `f9.yaml` — descriptions, lineage,
  and notes rewritten to match the redefinitions; `timeframe` updated
  from `1m` / `5m` to `30m` (the actual rolling lookback).

First per-ticker writer:
- `src/optionsr/io/per_ticker_writer.py` — `write_per_ticker(...)`
  with the handoff-locked layout
  `{root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet`,
  atomic `.tmp -> os.replace` write, idempotent overwrite at the
  one-second key, naive-datetime guard.

### Bucket-edge convention (locked)

Documented in `_common.py` docstring and `spec.yaml`:

- Alert retained iff `as_of - lookback <= created_at <= as_of`
  (both edges INCLUSIVE).
- Alert bucketed to `floor(created_at, '1min')` UTC.
- f9 bucket requires both `spot[b]` and `spot[b + 1min]` present;
  buckets missing either spot are SKIPPED (not zero-filled, not
  counted toward N or var/cov).

### Hand-computed fixture anchors

Locked in `tests/signals/S_FLOW/test_features_compute.py`:

- f8 expected = `7/120 ≈ 0.0583333333` (rel=1e-6).
- f9 expected = `5805 / 935_820_000 ≈ 6.20311598375e-06` (rel=1e-3).
- f9 with the 14:25 spot rows pruned = `38_750 / 6_520_000_000
  ≈ 5.94325153374e-06` (rel=1e-3) — proves missing-spot buckets are
  skipped, not zero-filled.

Fixtures include:
- A sub-cent price (`"599.5001"`) at 14:02 (no alert at that minute,
  so the f8/f9 anchors are unaffected) to exercise decimal-string
  parsing.
- A `total_premium=0` alert at 14:18 to prove the `premium > 0`
  filter drops it (otherwise an extra 14:18 bucket would flip f9).
- One pre-lookback row, one post-as_of row, and one QQQ row that
  must all be dropped by the filter.

### Pre-flight gates (all green)

- `uv run pytest tests/io/ tests/signals/S_FLOW/ -q` — 83 passed.
- `uv run pytest -q` — 525 passed, 7 skipped.
- `uv run ruff check src/optionsr/signals/S_FLOW/ src/optionsr/io/
   tests/signals/S_FLOW/ tests/io/` — all checks passed.
- `uv run python scripts/feature_card_lint.py` — 92 cards validated.
- `uv run python scripts/per_ticker_lint.py` — 113 per_ticker files
  validated.
- `uv run lint-imports --config pyproject.toml` — 3 contracts kept,
  0 broken.
- `uv run mypy --strict src/optionsr/contracts.py` — no issues.

Next: open PR `feat/signal-S_FLOW -> main`; expect all six required
CI checks green (`lock_integrity`, `contract-compat`, `import_linter`,
`registry_guard` no-op, `ship-rule` no-op, `per_ticker_guard`).

## 2026-05-18 · Devs Platform · PR-G: Phase 8 pipeline skeleton

Branch: `feat/phase8-pipeline-skeleton` (forked from `main` @ `db4e5f9`).

PR-G of the Phase-8 PR plan (`docs/design/phase8.md` §11). Pure
scaffolding — no business logic. Lands the `optionsr.pipeline` package
layout, the Pydantic report models that PR-H..PR-L will return, and the
two new import-linter contracts (§12) that wall `pipeline/` off from
`signals/`, `sleeves/`, `agents/`, `indicators/`.

### Spec deviations caught between `docs/handoffs/PR-G.md` and `docs/design/phase8.md`

The handoff paraphrased the design doc; phase8.md wins per the
handoff's own "trust phase8.md" clause. Six divergences, all resolved
in favour of phase8.md:

1. **`StitchReport`** — uses §6.2's four counters
   (`n_features_pre_join`, `n_labels_pre_join`, `n_inner_join_rows`,
   `n_after_nan_drop`). The handoff's `ticker / n_events /
   feature_columns / start / end / n_rows_dropped_for_nan` list is not
   in phase8.md.
2. **`TrainingMatrix`** — per §6.1 the container holds `X`, `y`, `w`,
   `events`, `report` (a `StitchReport`). No `ticker`, no `t1`, no
   `feature_columns`.
3. **`WalkForwardReport`** — per §7.3: `n_groups`, `n_test_groups`,
   `embargo_pct`, `fold_results: list[FoldResult]`, `paths`,
   `oos_predictions: pd.Series` (in-memory, not a path),
   `fold_sharpes`, `n_trials`.
4. **Stitch stub function name** — `build_training_matrix` per §6.1,
   not the handoff's `stitch_training_matrix`.
5. **`arbitrary_types_allowed`** — set per-class on **both**
   `TrainingMatrix` (holds DataFrame/Series) and `WalkForwardReport`
   (holds `pd.Series oos_predictions`). The handoff said
   `TrainingMatrix` only.
6. **`FoldResult`** — phase8.md §7.3 references the type without
   defining its fields. Ships in PR-G with a minimal shape
   (`fold_idx`, `n_train ≥ 1`, `n_test ≥ 1`, `auc ∈ [0, 1]`) and a
   docstring noting "extended by PR-K." Confirmed with Charles before
   landing.

### Files created

```
src/optionsr/pipeline/__init__.py       # re-exports the 9 model classes
src/optionsr/pipeline/models.py         # only real code in PR-G
src/optionsr/pipeline/backfill.py       # stub: raises NotImplementedError("PR-H")
src/optionsr/pipeline/labels.py         # stub: raises NotImplementedError("PR-I")
src/optionsr/pipeline/stitch.py         # stub: raises NotImplementedError("PR-J")
src/optionsr/pipeline/walk_forward.py   # stub: raises NotImplementedError("PR-K")
src/optionsr/pipeline/ship_metrics.py   # stub: raises NotImplementedError("PR-L")

tests/pipeline/__init__.py              # empty
tests/pipeline/test_models.py           # 13 model tests
tests/pipeline/test_stubs.py            # 5 stub-raises tests
```

### Files edited

- `pyproject.toml` — appended import-linter contracts 4
  ("Pipeline layer isolation") and 5
  ("Only S_FLOW_meta may import from pipeline"). Contract 5 sets
  `unmatched_ignore_imports_alerting = "none"` so the
  `S_FLOW_meta -> pipeline` ignore (the meta-labeler lands in PR-M)
  does not fail lint today.

### Models shipped (`pipeline/models.py`)

- `BackfillFailure` — `as_of` (tz-aware UTC), `exception_class`,
  `exception_message` (≤500 chars).
- `BackfillReport` — phase8.md §4.2. Includes a model validator that
  enforces
  `n_attempted == n_written + n_skipped_existing + n_failed + overflow_count`
  and a `failures` length cap of 100.
- `StitchReport` — phase8.md §6.2's four counters.
- `TrainingMatrix` — phase8.md §6.1 (in-memory only).
  `arbitrary_types_allowed=True` per-class.
- `FoldResult` — minimal nested helper (item 6 above).
- `WalkForwardReport` — phase8.md §7.3.
  `arbitrary_types_allowed=True` per-class. Model validator enforces
  `n_test_groups < n_groups`.
- `ShipRuleMetrics`, `ShipRuleDecision`, `ShipMetricsReport` —
  phase8.md §3.4 JSON shape. JSON round-trip test pins the exact key
  set so `ship-rule.yml` (PR-N) sees a stable parse target.

### Includes `.python-version` pin

Adds a `.python-version` file pinning the project to 3.12. Apple
Framework Python 3.14 was shadowing `uv`'s managed Python on PATH and
breaking the venv on a fresh checkout (`uv sync` reported clean but
`uv run pytest` could not import `vcr` because pytest resolved to the
3.14 binary outside the venv). Pinning forces `uv` to use its managed
3.12 interpreter and makes `rm -rf .venv && uv sync --extra dev`
reproducible across machines.

### Pre-flight gates (all green)

- `uv run ruff check src/optionsr/pipeline tests/pipeline` — clean.
- `uv run ruff format --check src/optionsr/pipeline tests/pipeline` —
  10 files already formatted.
- `uv run pytest tests/pipeline -v` — 18 passed.
- `uv run pytest -q` — 626 passed, 7 skipped (baseline was 608
  passed; delta +18).
- `uv run lint-imports` — 5 contracts kept, 0 broken (was 3 kept).

Test-count delta is 18 vs the handoff's "expect +10 to +14" guideline,
all in the models file: the JSON round-trip key-set assertion, the
tz-aware-vs-non-UTC-offset split, and the `WalkForwardReport`
`n_test_groups < n_groups` validator each picked up an extra test.
None of them introduces business logic — every test exercises a
Pydantic constraint declared in §3.4 / §4.2 / §6.2 / §7.3.

Next: open PR `feat/phase8-pipeline-skeleton -> main`; expect all seven
required CI checks green (`lock_integrity`, `contract-compat`,
`import_linter` with 5 contracts, `registry_guard` no-op, `ship-rule`
no-op, `per_ticker_guard`, `universe_lock`).
