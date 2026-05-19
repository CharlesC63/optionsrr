# Phase 8 — Design Spec

**Status:** DRAFT v2 (revised 2026-05-18 after Charles confirmed raw-data range and full-universe scope)
**Date:** 2026-05-18
**Author:** Charles Lyding (drafted with Computer; for Claude Code implementation)
**Predecessor:** Phase 7 (PR #14, `993c51c`) — 13 features (f1–f13) across 6 sleeves emitting per-ticker Parquet via `optionsr.io.per_ticker_writer.write_per_ticker`.
**Logging:** Each merged Phase-8 PR appends one section to `optionsr_logs/MASTER_LOG.md` (existing append-only convention, see Phase-3 / Phase-4 entries for format). This design doc lives at `docs/design/phase8.md` alongside `docs/handoffs/`, `docs/architecture/`, `docs/indicators/`.

---

## 0. Tl;dr

Phase 7 ships **features**. Phase 8 ships the **machinery that turns those features into a number the ship-rule CI gate can fail on.**

End state, in one paragraph: a backfill harness sweeps historic windows (2024-01-04 → 2026-05-07 raw data available, ~580 trading days), calls every Phase-7 feature compute, and writes scalars to per-ticker Parquet. A label generator reads the same window grid and writes triple-barrier labels using AFML primitives that already exist in `src/optionsr/lib/afml/`. A walk-forward backtester joins features ↔ labels, runs Combinatorial Purged k-fold (CPCV) using `lib/afml/cpcv.py`, fits a per-sleeve XGBoost meta-labeler, computes the four ship-rule metrics, and writes a JSON report. `scripts/compute_ship_metrics.py` — currently *missing* even though `ship-rule.yml` already invokes it — is the public CLI; on `--strict` it exits non-zero unless all four metrics clear. The ship-rule CI check is finally a real blocker.

**Ship rule (Phase-6 hard targets — final state):**
AUC ≥ 0.55 **AND** path-IC ≥ 0.04 **AND** DSR > 0.95 **AND** post-cost Sharpe > 1.0.

**Soft-mode bring-up (Phase-8 only, must be reverted):**
PR-N lands the ship-rule wiring with intentionally relaxed thresholds (`cost_bps=0`, `dsr_threshold=0.5`) just to prove the plumbing end-to-end without conflating "wiring is wrong" with "alpha is weak." **PR-O is a mandatory same-day follow-up that restores the Phase-6 hard targets.** See §11 and §15 — soft mode is a tracked-and-time-boxed regression; if PR-O is not merged within 7 days of PR-N, the ship-rule CI check is effectively decorative and the gate has failed.

**What is NOT in scope for Phase 8:**
- Live trading / IBKR wiring (Phase 9).
- New features (no f14+).
- Strategy sleeves consuming the meta-labeler (Phase 9+).
- Online learning (`river` is already in `pyproject.toml` for later).

---

## 1. Data availability (confirmed 2026-05-18)

- **Raw data window:** **2024-01-04 → 2026-05-07** (~580 trading days).
- **S3 bucket:** `s3://optionsr-research-raw-2026/` (`us-east-1`, account `569016464204`).
- **ORATS coverage:** 79 single-name tickers with snapshots from M-A3 (per `config/universe.yaml::data_status`).
- **OptionsRR-planned backfill gap:** 34 tickers in `config/universe.yaml::data_status.needs_orats_backfill` — tracked but **NOT required for PR-M**; PR-M trains on whatever subset of the 113-ticker universe has snapshots present.
- **UW coverage (S_FLOW, S_GEX, S_NETP, S_DP, S_SM):** snapshot history depends on the UW snapshot-replay layer; PR-H must read this directly from `s3://optionsr-uw/snapshots/{sleeve}/{ticker}/{trade_date}/...` per the S_FLOW spec, with a hard guard that refuses to fall back to live API.

**Implication for DSR.** With ~580 trading days × ~99 S_FLOW-eligible tickers × ~6.5 trading hours × intraday cadence, the event count is *not* the bottleneck for DSR. The risk is the opposite: too-correlated events across tickers and over time. The CPCV embargo (`embargo_pct=0.01` ≈ 5.8 trading days) plus AFML sample weights (`uniqueness_x_return × time_decay`) are the defenses.

---

## 2. Inventory — what's already there

### 2.1 AFML library (`src/optionsr/lib/afml/`)
**Status: PRESENT.** Public API:

| Module | Public symbols |
|---|---|
| `bars.py`        | (used by labels — dollar/tick bars) |
| `cpcv.py`        | `PurgedCPCV` |
| `dsr.py`         | `deflated_sharpe` |
| `frac_diff.py`   | (fractional differentiation; AFML §5.5) |
| `importance.py`  | `mda`, `mdi`, `sfi`, `shap_importance` |
| `labels.py`      | `triple_barrier_labels`, `filtered_triple_barrier` |
| `minbtl.py`      | `min_backtest_length` |
| `pbo.py`         | `compute_pbo` |
| `weights.py`     | `uniqueness_x_return`, `time_decay` |

Phase 8 **consumes** these — no edits to `lib/afml/`.

### 2.2 Feature emission (`src/optionsr/signals/`)
**Status: PRESENT** (13 features, S_IV / S_GEX / S_FLOW / S_NETP / S_DP / S_SM). Each feature exposes `compute(...) -> float` with documented input contract.

### 2.3 Per-ticker writer (`src/optionsr/io/per_ticker_writer.py`)
**Status: PRESENT.** Signature:
```python
write_per_ticker(*, sleeve: str, feature: str, ticker: str,
                 as_of: dt.datetime, value: float, root: Path) -> Path
```
Layout: `{root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet`. Atomic, tz-aware-only, idempotent.

### 2.4 Feature registry (`feature_registry/`)
**Status: PRESENT.**
- `feature_registry/per_ticker/<TICKER>.yaml` — one file per universe ticker (currently mostly empty: `frac_diff: {}`, `calibration: {}`, `regime_tags: {}`).
- `feature_registry/cards/<sub_part>.yaml` — per-feature cards consumed by `scripts/feature_card_lint.py`.

### 2.5 CI workflows
- `.github/workflows/ship-rule.yml` — **already invokes `uv run python scripts/compute_ship_metrics.py --sleeve $SLEEVE --strict --out ...` but the script does not exist.** Today the workflow is a silent no-op because the path-relevance filter exits the job before reaching the missing script. **Phase 8 must ship the script.**
- `.github/workflows/per_ticker_guard.yml` — runs `scripts/per_ticker_lint.py` against `feature_registry/per_ticker/**`.
- 7 required checks enforced via ruleset `16496621` (after the LOCK-009 PR added `universe_lock` and promoted `per_ticker_guard` to required).

### 2.6 Sleeve registry (`src/optionsr/sleeves/`)
**Status: PARTIAL.** Directories exist for `A`, `A2`, `A_195`, `B1`, `B3`, `D`, `I39`, `I78`, `M`, `MR`, `QB`, `_0DTE`, `_regime` — but these are **strategy** sleeves (consumers), not signal sleeves. Phase 8 ships the *meta-labeler*, which is a per-signal-sleeve concept, not a per-strategy-sleeve concept. The `ship-rule.yml` "detect which sleeves changed" step currently scans `src/optionsr/sleeves/*/` — Phase 8 must extend this to also scan `src/optionsr/signals/*/`, or pivot the meta-labeler under `src/optionsr/sleeves/`. **Recommended: ship the meta-labeler under `src/optionsr/sleeves/` per signal sleeve (e.g. `sleeves/S_FLOW_meta/`), so `ship-rule.yml`'s existing sleeve discovery works unchanged.**

### 2.7 What's missing (Phase 8 deliverables)
| Path | Purpose |
|---|---|
| `src/optionsr/pipeline/__init__.py`               | New package — Phase-8 orchestration only |
| `src/optionsr/pipeline/backfill.py`               | Backfill harness — sweep windows, call feature compute, write Parquet |
| `src/optionsr/pipeline/labels.py`                 | Label generator wrapping `lib/afml/labels.triple_barrier_labels` |
| `src/optionsr/pipeline/stitch.py`                 | Join per-ticker feature Parquet + labels into a training matrix |
| `src/optionsr/pipeline/walk_forward.py`           | CPCV-based walk-forward driver |
| `src/optionsr/pipeline/ship_metrics.py`           | Compute AUC / path-IC / DSR / Sharpe (the four-metric tuple) |
| `scripts/compute_ship_metrics.py`                 | CLI invoked by `ship-rule.yml` |
| `src/optionsr/sleeves/S_<X>_meta/__init__.py`     | One meta-labeler per signal sleeve (proof-of-concept: `S_FLOW_meta` only in Phase 8) |
| `src/optionsr/sleeves/S_<X>_meta/model.py`        | XGBoost wrapper with frozen hyperparams |
| `src/optionsr/sleeves/S_<X>_meta/config.yaml`     | Hyperparams, label horizon, ticker universe |
| `tests/pipeline/test_backfill.py`                 | Backfill correctness (idempotency, partition layout) |
| `tests/pipeline/test_labels.py`                   | Triple-barrier label correctness against fixtures |
| `tests/pipeline/test_stitch.py`                   | Feature ↔ label join correctness |
| `tests/pipeline/test_walk_forward.py`             | CPCV produces non-overlapping test folds; embargo enforced |
| `tests/pipeline/test_ship_metrics.py`             | Four-metric computation matches hand-computed values |
| `tests/sleeves/S_FLOW_meta/test_model.py`         | Meta-labeler fits & scores on a synthetic fixture |
| `docs/design/phase8.md`                           | THIS DOCUMENT |

---

## 3. Data contracts

### 3.1 Per-ticker feature store (input to Phase 8 — already produced by Phase 7)

```
{root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet
```

Each Parquet file is a single row:

| column   | dtype                          | notes                                |
|----------|--------------------------------|--------------------------------------|
| sleeve   | string                         | e.g. `"S_FLOW"`                      |
| feature  | string                         | e.g. `"f8"` or `"aggressive_flow"`   |
| ticker   | string                         | uppercased                           |
| as_of    | timestamp[ns, tz=UTC]          | unique key with (sleeve, feature, ticker) |
| value    | float64                        | feature value                        |

Phase 8 reads many such files via `pyarrow.dataset` with partition discovery.

### 3.2 Label store (Phase 8 emits)

Same partition convention, separate root:

```
{labels_root}/labels/{label_name}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet
```

Where `label_name ∈ {tb_h30m_tp1.5sigma_sl1.0sigma, tb_h60m_..., ...}` — the suffix names every barrier dimension explicitly so two configurations cannot collide on disk.

Each Parquet row:

| column          | dtype                          | notes                                          |
|-----------------|--------------------------------|------------------------------------------------|
| ticker          | string                         |                                                 |
| as_of           | timestamp[ns, tz=UTC]          | event time = entry bar timestamp                |
| t1              | timestamp[ns, tz=UTC]          | first-touch time                                |
| label           | int8                           | -1 / 0 / +1 (sl / vertical / tp)               |
| pt_touch        | float64                        | realized return if tp first touched, else NaN  |
| sl_touch        | float64                        | realized return if sl first touched, else NaN  |
| meta_ret        | float64                        | path return from as_of → t1 (always defined)   |
| sigma_t         | float64                        | volatility estimate used to scale barriers     |
| h_seconds       | int64                          | vertical-barrier horizon in seconds            |
| label_name      | string                         | matches the path partition                      |

### 3.3 Training matrix (in-memory only — not persisted)

A `pd.DataFrame` indexed by `(ticker, as_of)`:

- **Columns 1..N**: feature values from §3.1, one column per `(sleeve, feature)` pair, named `f8` / `f9` / etc. (the short `feature` field).
- **Column `y`**: the integer label from §3.2.
- **Column `w`**: AFML sample weight = `uniqueness_x_return(labels) * time_decay(...)`.

NaN policy: drop rows where ANY feature column is NaN (this is the conservative, leak-free default; alternative imputation strategies are explicitly OUT of scope for Phase 8).

### 3.4 Ship-rule report (Phase 8 emits)

JSON written to `optionsr_logs/ship_runs/{sleeve}-pr-{N}.json` (path matches the existing `ship-rule.yml` `--out`):

```json
{
  "sleeve": "S_FLOW_meta",
  "git_sha": "1b9821c…",
  "as_of": "2026-05-18T23:59:16Z",
  "n_train_events": 12345,
  "n_test_events": 4321,
  "cpcv_n_groups": 6,
  "cpcv_n_test_groups": 2,
  "embargo_pct": 0.01,
  "n_trials": 1,
  "metrics": {
    "auc": 0.582,
    "path_ic": 0.051,
    "dsr": 0.974,
    "sharpe_post_cost": 1.18
  },
  "ship_rule": {
    "mode": "hard",
    "auc_threshold": 0.55,
    "path_ic_threshold": 0.04,
    "dsr_threshold": 0.95,
    "sharpe_threshold": 1.0,
    "cost_bps": 5.0,
    "passed": true,
    "blocking_failures": []
  }
}
```

A `--strict` run exits 1 iff `ship_rule.passed == false`. Without `--strict`, the script still writes the report and exits 0 (useful for dashboards).

**Mode field is mandatory.** Every report records `ship_rule.mode ∈ {"soft", "hard"}` so a green PR can be unambiguously attributed to either "the gate is real and we cleared it" or "we deliberately relaxed the gate." Soft-mode PRs MUST cite PR-O (or its successor) in the PR description.

---

## 4. Backfill harness — `src/optionsr/pipeline/backfill.py`

### 4.1 Public API

```python
def backfill_feature(
    *,
    sleeve: str,
    feature: str,
    ticker: str,
    start: dt.datetime,        # tz-aware UTC
    end: dt.datetime,          # tz-aware UTC, exclusive
    step: dt.timedelta,        # e.g. timedelta(minutes=15)
    compute_fn: Callable[..., float],
    fetch_inputs_fn: Callable[..., Mapping[str, Any]],
    root: Path,
    skip_existing: bool = True,
) -> BackfillReport: ...
```

- `compute_fn` is the feature's `compute(**inputs) -> float` from `src/optionsr/signals/.../f{N}.py`.
- `fetch_inputs_fn(*, as_of, ticker) -> Mapping[str, Any]` is provided by the sleeve's client — backfill **does not know** what UW or ORATS endpoints it's calling. The sleeve client is responsible for replaying cached snapshots (`s3://optionsr-uw/snapshots/...`) rather than hitting the live API. This is enforced by a hard guard in `BackfillRunner` that refuses to run unless the client is in `replay_mode=True`.
- `step` is the as_of cadence. For Phase 8 PoC we use 15 min for S_FLOW (alert horizon dominated by the 30-min lookback).
- `skip_existing=True` checks for the Parquet file before recomputing; flip to `False` for forced reruns.

### 4.2 `BackfillReport` (Pydantic model)

```python
class BackfillReport(BaseModel):
    sleeve: str
    feature: str
    ticker: str
    start: datetime
    end: datetime
    step_seconds: int
    n_attempted: int
    n_written: int
    n_skipped_existing: int
    n_failed: int
    failures: list[BackfillFailure]   # bounded to 100; truncated with overflow_count
    elapsed_seconds: float
```

### 4.3 Hard guards

1. **`start.tzinfo is UTC` and `end.tzinfo is UTC`** — else `ValueError`. (Layered on top of the writer's tz check.)
2. **`end > start`** and **`(end - start) / step ≤ 100_000`** — else `ValueError`. Caps disk usage explosion.
3. **Replay mode** — sleeve client must expose `replay_mode: bool` property; backfill refuses if `False`. Catches "I forgot to seed snapshots and we just spent $400 of UW calls on a 6-month sweep."
4. **Out-of-universe ticker** — `ticker` MUST be in `config/universe.yaml`'s flat `tickers` list. Else `ValueError`. Cross-check enforced by reading the same YAML the `universe_lock` CI check pins.

### 4.4 Test anchors

`tests/pipeline/test_backfill.py` must include:

- `test_backfill_writes_one_file_per_step` — synthetic compute_fn returning `as_of.timestamp()`; backfill 1h with step=15min; assert 4 Parquet files exist at correct paths and contain the expected scalars (`tmp_path / "S_FLOW" / "f8" / "ticker=AAPL" / "asof_date=2024-01-15"`).
- `test_backfill_skip_existing_idempotent` — run twice with `skip_existing=True`; second run has `n_written == 0` and `n_skipped_existing == 4`; no `.tmp` files left over; file mtimes unchanged on second pass.
- `test_backfill_forced_rerun_overwrites_in_place` — run with `skip_existing=False`; same paths, but file mtimes advance; values match.
- `test_backfill_rejects_naive_datetime` — `pytest.raises(ValueError, match="tz-aware")`.
- `test_backfill_rejects_step_explosion` — 1 year window @ 1-second step → `ValueError, match="100_000"`.
- `test_backfill_rejects_live_client` — fake client with `replay_mode=False` → `ValueError, match="replay_mode"`.
- `test_backfill_rejects_out_of_universe_ticker` — `ticker="UNKNOWN"` against universe-fixture → `ValueError, match="universe"`.
- `test_backfill_compute_exception_recorded_not_raised` — compute_fn raises on `as_of[1]`; report has `n_failed=1`, `n_written=3`, and the failure has the offending timestamp and exception class.

---

## 5. Label generator — `src/optionsr/pipeline/labels.py`

### 5.1 Public API

```python
def generate_labels(
    *,
    ticker: str,
    events: pd.DataFrame,          # cols: as_of (UTC), close (float)
    horizon: dt.timedelta,         # vertical-barrier
    pt_sigma: float,               # take-profit multiple of sigma_t
    sl_sigma: float,               # stop-loss multiple of sigma_t
    sigma_window: int,             # bars for sigma_t EWMA
    labels_root: Path,
) -> LabelsReport: ...
```

This is a thin wrapper around `lib/afml/labels.triple_barrier_labels`:

1. Compute `sigma_t` as `close.pct_change().ewm(span=sigma_window).std()` (AFML §3.2, default).
2. Call `triple_barrier_labels(close=..., events=..., pt_sl=(pt_sigma, sl_sigma), num_bars=..., min_ret=0.0)` from the AFML lib.
3. Materialize the result into the schema from §3.2.
4. Write via `write_per_ticker(..., sleeve="labels", feature=label_name, ...)` — **reusing the existing writer** so the partition layout is identical to features.

### 5.2 Closing-price source

For Phase 8 PoC, `close` comes from the **same UW spot-exposures replay snapshots** S_FLOW already uses (`/api/stock/{ticker}/spot-exposures`'s `price` field at 1-min cadence). This avoids introducing a new vendor; if Phase 9 needs intraday from another vendor that swap is local to the label generator.

### 5.3 Hard guards

1. `events` MUST be sorted by `as_of` ascending; else `ValueError`. (Triple-barrier's path-walk assumes monotonic time.)
2. `events.as_of` and `close.index` MUST be tz-aware UTC.
3. **No look-ahead** — every event with `as_of + horizon > close.index.max()` is dropped with a log line. Otherwise t1 would silently clamp to the last available bar (= label leak).
4. `pt_sigma > 0` and `sl_sigma > 0`.

### 5.4 Test anchors

`tests/pipeline/test_labels.py`:

- `test_triple_barrier_synthetic_up` — flat then +3σ at t+10min; assert `label == +1`, `pt_touch == 0.03`, `t1` = touch bar.
- `test_triple_barrier_synthetic_down` — flat then -3σ at t+10min; `label == -1`, `sl_touch == -0.03`.
- `test_triple_barrier_vertical_only` — flat throughout; `label == 0`, both `pt_touch` and `sl_touch` are NaN, `meta_ret` ≈ 0.
- `test_label_drops_events_past_horizon_edge` — last event has no future bars; assert dropped with log; downstream Parquet has N-1 rows not N.
- `test_label_rejects_unsorted_events` — `pytest.raises(ValueError, match="sorted")`.
- `test_label_partition_layout` — files land at `{labels_root}/labels/{label_name}/ticker={TICKER}/asof_date=YYYY-MM-DD/part-HHMMSS.parquet`.

---

## 6. Stitch — `src/optionsr/pipeline/stitch.py`

### 6.1 Public API

```python
def build_training_matrix(
    *,
    sleeve: str,                    # e.g. "S_FLOW"
    features: Sequence[str],        # e.g. ("f8", "f9")
    label_name: str,                # e.g. "tb_h30m_tp1.5sigma_sl1.0sigma"
    tickers: Sequence[str] | None,  # None = all under partition; else filter
    asof_start: dt.datetime,
    asof_end: dt.datetime,
    features_root: Path,
    labels_root: Path,
) -> TrainingMatrix: ...
```

Returns a Pydantic-validated container with `.X (DataFrame)`, `.y (Series)`, `.w (Series)`, `.events (DataFrame)`, `.report (StitchReport)`.

### 6.2 Join logic

1. `pyarrow.dataset.dataset(features_root / sleeve, partitioning=...)` → filter by `(ticker, asof_date, as_of)` window. Pivot from long to wide on `feature`. One row per `(ticker, as_of)`.
2. Same for `labels_root / "labels" / label_name`.
3. **Inner join** on `(ticker, as_of)`. Drop any row where any feature is NaN. The stitch report records `n_features_pre_join`, `n_labels_pre_join`, `n_inner_join_rows`, `n_after_nan_drop` so we can diagnose silent shrinkage.
4. Compute sample weights `w = uniqueness_x_return(labels_df) * time_decay(w_uniq, c=0.5)` using the AFML lib.

### 6.3 Hard guards

1. `len(features) >= 1` and every name appears under `features_root / sleeve / {feature}/`.
2. Inner-join rows ≥ 1; else `ValueError("stitch produced 0 training rows — refusing to fit a model on nothing")`.
3. `y.value_counts()` covers at least two classes; else `ValueError("stitch produced single-class labels — meta-labeler cannot fit")`.

### 6.4 Test anchors

`tests/pipeline/test_stitch.py`:

- `test_stitch_inner_join_basic` — 5 feature rows, 4 label rows, 3 overlapping (ticker, as_of) → `X.shape == (3, F)` for F features.
- `test_stitch_drops_nan_rows` — inject NaN into one feature value; row dropped; report records it.
- `test_stitch_raises_on_empty_join` — disjoint time windows → `ValueError`.
- `test_stitch_raises_on_single_class` — all labels are 0 → `ValueError`.
- `test_stitch_sample_weights_sum_finite` — `w.sum()` is finite, positive, and `w.min() >= 0`.

---

## 7. Walk-forward driver — `src/optionsr/pipeline/walk_forward.py`

### 7.1 Public API

```python
def walk_forward(
    *,
    matrix: TrainingMatrix,
    model_factory: Callable[[], BaseEstimator],
    n_groups: int = 6,
    n_test_groups: int = 2,
    embargo_pct: float = 0.01,
) -> WalkForwardReport: ...
```

### 7.2 CPCV details

Uses `lib/afml/cpcv.PurgedCPCV` directly. With `n_groups=6, n_test_groups=2` we get C(6,2)=15 combinatorial test splits — enough to estimate path-IC and DSR without exploding compute.

**Embargo**: 1% of the matrix span, applied after each test fold (AFML §7.4.1 default). Configurable.

**Purging**: handled inside `PurgedCPCV` using event boundaries from `matrix.events.t1`.

### 7.3 Output

```python
class WalkForwardReport(BaseModel):
    n_groups: int
    n_test_groups: int
    embargo_pct: float
    fold_results: list[FoldResult]       # one per combinatorial split
    paths: list[list[int]]               # CPCV path → list of (fold_idx) covering each test row exactly once
    oos_predictions: pd.Series           # OOS proba for every train row (averaged across paths it appears in)
    fold_sharpes: list[float]            # per-path Sharpe, length = len(paths)
    n_trials: int                        # provenance for DSR (always 1 for Phase-8 PoC)
```

### 7.4 Hard guards

1. `n_groups >= 4`, `1 <= n_test_groups < n_groups`.
2. `0 < embargo_pct < 0.1`. Anything > 10% is almost certainly a typo.
3. `matrix.events.t1` MUST be present and tz-aware. Else `ValueError` (purging can't work without it).
4. `oos_predictions.notna().all()` — every training row was OOS-predicted at least once.

### 7.5 Test anchors

`tests/pipeline/test_walk_forward.py`:

- `test_cpcv_partitions_have_no_overlap` — for every fold, `train ∩ test == ∅`.
- `test_cpcv_embargo_excludes_t1_overlap` — synthetic events with t1 crossing a fold boundary; assert the overlap is NOT in train.
- `test_cpcv_paths_cover_every_test_row_exactly_once` — for each path, the union of its test indices == full row index; no duplicates.
- `test_walk_forward_returns_oos_for_every_row` — `report.oos_predictions.notna().all()`.
- `test_walk_forward_rejects_naive_t1` — `ValueError`.

---

## 8. Ship-rule metrics — `src/optionsr/pipeline/ship_metrics.py`

### 8.1 The four metrics

Implement as four standalone functions plus a `compute_all` aggregator.

#### AUC
```python
def auc_oos(y: pd.Series, oos_proba: pd.Series) -> float
```
Standard ROC-AUC of OOS predicted probability vs label. For 3-class triple-barrier labels, the "event happened either direction" binarization is `(y != 0).astype(int)`. Phase-8 PoC uses this single binarization; multi-class extension is Phase 9.

#### Path-IC
```python
def path_ic(y: pd.Series, oos_proba: pd.Series, fold_paths: Sequence[Sequence[int]]) -> float
```
Mean Spearman rank correlation of `oos_proba` vs `y` *within each CPCV path*, averaged across paths. AFML §11.4.

#### DSR (Deflated Sharpe Ratio)
```python
def dsr(fold_sharpes: Sequence[float], n_trials: int) -> float
```
Wraps `lib/afml/dsr.deflated_sharpe` directly. `n_trials` MUST come from the report; defaulting to 1 silently understates trial inflation.

#### Sharpe (post-cost)
```python
def sharpe_post_cost(
    oos_proba: pd.Series, events: pd.DataFrame, cost_bps: float = 5.0
) -> float
```
Sketch:
1. Convert `oos_proba` to a position: `pos = sign(oos_proba - 0.5) * (abs(oos_proba - 0.5) > 0.05)` — flat zone for low-confidence predictions.
2. Realized PnL per event: `pos * events.meta_ret - cost_bps * 1e-4 * (pos != 0)`.
3. Annualized Sharpe: `mean / std * sqrt(n_events_per_year)` where `n_events_per_year` is inferred from the event time density (median Δas_of × trading-second density).

`cost_bps=5.0` is the **hard-mode** Phase-8 default and Phase-6 spec. **Soft-mode (PR-N only) overrides to `cost_bps=0.0`.** Any post-Phase-8 change to this default requires a written justification in the PR description.

### 8.2 Aggregator

```python
def compute_ship_metrics(
    wf_report: WalkForwardReport,
    matrix: TrainingMatrix,
    n_trials: int = 1,
    cost_bps: float = 5.0,
    mode: Literal["hard", "soft"] = "hard",
) -> ShipMetricsReport
```

In `mode="soft"`, the aggregator overrides `dsr_threshold=0.5` and `cost_bps=0.0` and writes `ship_rule.mode = "soft"` to the report. Caller (CLI in §9) is responsible for picking the mode.

Returns the Pydantic model whose JSON serialization matches §3.4 exactly.

### 8.3 Hard guards

1. `wf_report.oos_predictions` shape matches `matrix.X` row count.
2. AUC computation rejects single-class binarization → `ValueError`. (This catches the silent "all-label-0 test fold" failure mode.)
3. `n_trials >= 1`. DSR with `n_trials=0` is mathematically undefined.
4. `cost_bps >= 0`. Anything else is a typo.
5. `mode in {"hard", "soft"}`. Else `ValueError`.

### 8.4 Test anchors (hand-computed)

`tests/pipeline/test_ship_metrics.py`:

- `test_auc_perfect_separation` — `y = [0,0,1,1]`, `proba = [.1,.2,.8,.9]` → AUC = 1.0.
- `test_auc_random` — `y = [0,1,0,1]`, `proba = [.5,.5,.5,.5]` → AUC = 0.5 (or ValueError if scikit-learn refuses; pin behavior).
- `test_path_ic_constant_proba_is_zero` — `proba = [0.5, 0.5, ...]` → `path_ic == 0.0` (constant ranks).
- `test_dsr_one_trial_matches_afml_lib` — known input → AFML `deflated_sharpe(...)` value.
- `test_sharpe_post_cost_zero_position_zero_sharpe` — `proba ∈ {0.5}` always → all positions flat → Sharpe = 0.
- `test_sharpe_post_cost_costs_eat_alpha` — synthetic series with `meta_ret = +1bp` constant and `cost_bps=5` → negative Sharpe.
- `test_soft_mode_relaxes_thresholds` — same input that fails hard-mode DSR=0.7 against 0.95 → passes soft-mode against 0.5; report records `mode == "soft"`.

---

## 9. The CLI — `scripts/compute_ship_metrics.py`

### 9.1 Behavior

```
usage: compute_ship_metrics.py [-h]
                               --sleeve SLEEVE
                               [--features FEATURES]
                               [--label-name LABEL_NAME]
                               [--tickers TICKERS]
                               [--asof-start ASOF_START]
                               [--asof-end ASOF_END]
                               [--features-root FEATURES_ROOT]
                               [--labels-root LABELS_ROOT]
                               [--config CONFIG]
                               [--out OUT]
                               [--strict]
                               [--mode {hard,soft}]
```

`--sleeve` is the only required argument (matches the way `ship-rule.yml` calls it). All others have defaults sourced from `src/optionsr/sleeves/{SLEEVE}/config.yaml` (see §10).

`--mode` defaults to `hard`. Soft mode is used **only during PR-N** and forces `cost_bps=0.0`, `dsr_threshold=0.5`. The chosen mode is recorded in `ship_rule.mode` in the output JSON. Soft mode is intentionally easy to grep for in CI logs.

### 9.2 Strictness contract

- Without `--strict`: write report, **always exit 0**. Useful for dashboards / nightly runs / preview environments.
- With `--strict`: write report; **exit 1** iff `ship_rule.passed == false`.
- On unexpected exception (any error before metric computation finishes): exit 2, write a minimal error JSON to `--out`, and re-raise to stderr. Distinguishes "code crashed" from "ship rule failed."

### 9.3 ship-rule.yml — minimum touch

The existing workflow already invokes the right command. Phase 8 changes:

**At PR-N (soft-mode bring-up):**
```yaml
uv run python scripts/compute_ship_metrics.py \
  --sleeve "$SLEEVE" \
  --strict \
  --mode soft \
  --out "optionsr_logs/ship_runs/${SLEEVE}-pr-${{ github.event.pull_request.number }}.json"
```

**At PR-O (hard-mode flip):**
Remove the `--mode soft` line. That's the entire PR's workflow change.

Phase 8 also patches the sleeve-discovery step to scan `src/optionsr/signals/*/` so signal-sleeve PRs trigger ship metrics:

```yaml
- name: Detect which sleeves changed
  id: sleeves
  run: |
    set -euo pipefail
    SLEEVES_STRAT="$(git diff --name-only "origin/${{ github.base_ref }}"...HEAD -- 'src/optionsr/sleeves/*' \
      | sed -E 's|src/optionsr/sleeves/([^/]+)/.*|\1|')"
    SLEEVES_SIG="$(git diff --name-only "origin/${{ github.base_ref }}"...HEAD -- 'src/optionsr/signals/*' \
      | sed -E 's|src/optionsr/signals/([^/]+)/.*|\1_meta|')"
    # _meta suffix because the meta-labeler lives in sleeves/S_FLOW_meta/ even when triggered by signals/S_FLOW/ changes
    CHANGED="$(echo -e "$SLEEVES_STRAT\n$SLEEVES_SIG" | sort -u | grep -v '^$' || true)"
    echo "list<<EOF" >> "$GITHUB_OUTPUT"
    echo "$CHANGED"  >> "$GITHUB_OUTPUT"
    echo "EOF"       >> "$GITHUB_OUTPUT"
```

---

## 10. The proof-of-concept meta-labeler — `src/optionsr/sleeves/S_FLOW_meta/`

Phase 8 ships exactly **one** end-to-end meta-labeler. The remaining five sleeves get their own PRs in Phase 9, each adopting the same pattern.

### 10.1 Files

- `model.py` — XGBoost wrapper. `fit(X, y, w) -> Self`; `predict_proba(X) -> np.ndarray`. Hyperparams loaded from `config.yaml`. Phase-8 hyperparams are intentionally conservative and **frozen** — no Optuna sweep in Phase 8, that's Phase 9. (Reason: every hyperparam search inflates `n_trials` and crushes DSR.)
- `config.yaml`:
  ```yaml
  signal_sleeve: S_FLOW
  features: [f8, f9]
  label_name: tb_h30m_tp1.5sigma_sl1.0sigma
  # Full 113-ticker universe; respect signal_eligibility_defaults from
  # config/universe.yaml. For S_FLOW this filters out
  # optionsrr_macro (TLT/UUP/GLD/USO), optionsrr_index_vol (VXX/UVXY),
  # leaving roughly 99 eligible tickers.
  ticker_universe: ALL_S_FLOW_ELIGIBLE
  walk_forward:
    n_groups: 6
    n_test_groups: 2
    embargo_pct: 0.01
  cost_bps: 5.0      # hard-mode default; soft mode overrides via CLI --mode soft
  n_trials: 1
  model:
    library: xgboost
    objective: binary:logistic
    learning_rate: 0.05
    max_depth: 4
    n_estimators: 200
    reg_alpha: 0.1
    reg_lambda: 1.0
    seed: 42
  ```

The `ALL_S_FLOW_ELIGIBLE` resolver reads `config/universe.yaml`'s `tickers` list and intersects with `signal_eligibility_defaults` for `S_FLOW: true`, then applies any per-ticker overrides from `feature_registry/per_ticker/<TICKER>.yaml`. **The resolver MUST NOT cache** — it is re-evaluated each run so universe changes (gated by LOCK-009) propagate immediately.

### 10.2 Why XGBoost and not a deeper model

- DSR penalty is severe for inflated trial counts; cheap-to-fit models let us stick to `n_trials=1`.
- Tree models tolerate the f8/f9 scale mismatch (`f8 ∈ [-1, +1]`, `f9` ≈ `1e-6`) without per-feature scaling.
- SHAP / MDI / MDA are well-defined for tree models (Phase 9 importance audit).

---

## 11. Implementation order (PR plan for Claude Code)

To match the PR-E pattern (one PR per sub-deliverable, each ≤ ~600 LOC), recommend splitting Phase 8 into:

| PR | Scope | Files | Triggers ship-rule? |
|---|---|---|---|
| **PR-G** | Pipeline package skeleton + Pydantic models | `src/optionsr/pipeline/__init__.py`, `models.py` (BackfillReport, StitchReport, WalkForwardReport, ShipMetricsReport, TrainingMatrix); empty-but-importable stubs for the rest | No |
| **PR-H** | Backfill harness + tests | `pipeline/backfill.py`, `tests/pipeline/test_backfill.py` | No |
| **PR-I** | Label generator + tests | `pipeline/labels.py`, `tests/pipeline/test_labels.py` | No |
| **PR-J** | Stitch + tests | `pipeline/stitch.py`, `tests/pipeline/test_stitch.py` | No |
| **PR-K** | Walk-forward + tests | `pipeline/walk_forward.py`, `tests/pipeline/test_walk_forward.py` | No |
| **PR-L** | Ship metrics + tests | `pipeline/ship_metrics.py`, `tests/pipeline/test_ship_metrics.py` | No |
| **PR-M** | S_FLOW_meta sleeve | `sleeves/S_FLOW_meta/*`, `tests/sleeves/S_FLOW_meta/*` | Yes — but ship-rule is still a no-op until PR-N lands the CLI |
| **PR-N** | CLI + ship-rule.yml patch — **SOFT-MODE bring-up** (`cost_bps=0`, `dsr>0.5`) | `scripts/compute_ship_metrics.py`, patch to `.github/workflows/ship-rule.yml` with `--mode soft` | Yes — soft mode only |
| **PR-O** | **HARD-MODE flip** — restore Phase-6 thresholds | One-line workflow edit: remove `--mode soft` from `ship-rule.yml` invocation; PR description verifies PR-M still passes under hard mode | Yes — first real hard-mode run |

**ship-rule.yml path-filter caveat.** §2.5 originally framed the workflow as "a silent no-op because the path-relevance filter exits the job before reaching the missing script." This is path-only, not path-AND-script-exists: any PR that adds a new `src/optionsr/sleeves/*/` directory triggers the filter, the workflow runs through, and the missing `scripts/compute_ship_metrics.py` fails with exit code 2. PR-M hit this and bridged the gap with a minimal no-op stub at the script path (commit `6442821`; the stub returns `{"ship": null, "reason": "stub-pending-PR-N"}` and exits 0). Future sleeve-introducing PRs landing before PR-N should follow the same stub pattern OR sequence themselves after PR-N's real CLI lands. PR-N replaces the stub.

PR-G through PR-L can be merged behind the ship-rule gate without firing it, because none of them touch `src/optionsr/sleeves/`, `signals/`, `indicators/`, `scripts/compute_ship_metrics.py`, or `.github/workflows/ship-rule.yml` (the path-relevance filter excludes them).

**PR-M lands the meta-labeler but ship-rule is still a no-op at this point** (the CLI doesn't exist yet). PR-M's PR description must include the *intended* ship-rule output (a hand-run JSON via `python -m optionsr.pipeline.ship_metrics ...`) so the eventual PR-N invocation has a reference value to match.

**PR-N is the gate-flip-on event, in soft mode.** With ~580 trading days × ~99 S_FLOW-eligible tickers × intraday cadence, the event count *should* be sufficient for hard-mode DSR > 0.95 if there's real signal in f8/f9. Soft mode in PR-N is a **plumbing-validation** step, not a permission to ship weak alpha — the threshold relaxation exists so that an integration bug (wrong column read, wrong index alignment, off-by-one in CPCV path indexing) doesn't auto-fail PR-N and mask whether the alpha itself is real.

**PR-O is mandatory** within 7 days of PR-N. PR-O must:
1. Remove `--mode soft` from `ship-rule.yml`.
2. Verify in the PR description that re-running PR-M's training under hard mode still produces `ship_rule.passed: true`. Attach the JSON.
3. If PR-M fails under hard mode after PR-N showed green, do NOT merge PR-O — return to PR-M iteration. Soft mode stays in place until alpha is real.

**Tracking soft mode.** Add an issue at PR-N merge time titled "Phase-8 soft-mode flip pending" assigned to Charles with due date PR-N+7 days. Also append a `## SOFT MODE ACTIVE` section to `optionsr_logs/MASTER_LOG.md` at PR-N merge, and **delete that section** at PR-O merge.

---

## 12. Import-linter rules

Phase 8 introduces a new layer. Update `.importlinter` (or wherever the contract lives) so:

```
optionsr.pipeline cannot import from:
    - optionsr.signals     (pipeline reads its OUTPUTS via Parquet, never its code)
    - optionsr.sleeves     (sleeves consume the pipeline, not the reverse)
    - optionsr.agents
    - optionsr.indicators

optionsr.pipeline CAN import from:
    - optionsr.lib.afml    (math primitives)
    - optionsr.io          (per_ticker_writer)
    - optionsr.contracts   (Pydantic models)

optionsr.sleeves.S_FLOW_meta CAN import from:
    - optionsr.pipeline    (full pipeline access)
    - optionsr.lib.afml    (math primitives)
```

The first time `import_linter` is run after Phase 8 lands, expect a one-line diff to the contracts file. Charles to confirm the layering before PR-G merges.

---

## 13. What this design intentionally does NOT do

- **No live data fetches in the pipeline.** Backfill is replay-only. Phase-9 introduces a "live mode" with rate-limit-aware fetches.
- **No multi-sleeve stacking.** Phase 8 fits ONE meta-labeler over ONE signal sleeve's features. Combining S_FLOW + S_GEX + S_NETP into a single meta-labeler is a Phase-9+ concern (and a path to over-fitting if done without an explicit DSR penalty for the extra trials).
- **No online learning.** `river` stays in `pyproject.toml` for later.
- **No alternative bar types.** Phase 8 uses calendar time (`as_of` cadence from the backfill step). Dollar / volume / tick bars (AFML §2) are a Phase 9 experiment.
- **No regime conditioning.** `src/optionsr/sleeves/_regime/` exists but Phase 8 ignores it. Adding regime gating multiplies trial counts.

---

## 14. Resolved (was "open questions") — 2026-05-18

1. **Backfill horizon.** ✅ Confirmed by Charles: raw data spans **2024-01-04 → 2026-05-07** (~580 trading days). DSR > 0.95 is realistic if signal is real.
2. **Label horizon.** ✅ Charles defers to spec recommendation: **30-minute vertical barrier**, matching S_FLOW's `timeframe: 30m`.
3. **Universe scope for PR-M.** ✅ **Full 113-ticker universe**, filtered by `signal_eligibility_defaults` from `config/universe.yaml`. For S_FLOW this is ~99 eligible tickers (excludes optionsrr_macro and optionsrr_index_vol buckets). The `ALL_S_FLOW_ELIGIBLE` resolver in `sleeves/S_FLOW_meta/config.yaml` does this lookup.
4. **Soft mode.** ✅ Charles approved: PR-N lands soft mode; **PR-O is mandatory** to restore hard mode (see §11).
5. **Logging location.** ✅ `docs/design/phase8.md` (this file) for the spec; `optionsr_logs/MASTER_LOG.md` for per-PR append entries (existing convention).

### Still open

6. **XGBoost vs. baseline.** Are XGBoost frozen-hyperparam defaults acceptable, or do you want a logistic-regression baseline run first as a sanity check (the AFML "simplest model that could possibly work" hygiene)? Recommend: spec keeps XGBoost as default; PR-M includes a `--baseline logistic` flag for one-off comparison runs that DON'T count toward `n_trials`.
7. **`n_trials` accounting.** PR-M = 1 trial. Each subsequent config edit on `S_FLOW_meta/config.yaml` increments `n_trials` if and only if the edit changes a hyperparam that affects fit (not e.g. `cost_bps`, which is post-fit). PR-O flipping to hard mode does NOT count as a trial — it's a threshold change, not a model change. The provenance is recorded per-PR in the ship-run JSON.

---

## 15. Definition of done

Phase 8 is shipped when **all** of:

- [ ] All PRs G–O merged on `main` (note: PR-O, not just PR-N).
- [ ] `ship-rule` CI check is no longer a no-op for sleeve / signal / pipeline PRs.
- [ ] At least one PR has been blocked AND unblocked by ship-rule (proving the gate is a real gate, not a green-stamp).
- [ ] `optionsr_logs/ship_runs/S_FLOW_meta-pr-*.json` exists for the merging PR-O and shows `ship_rule.passed: true` AND `ship_rule.mode == "hard"` AND `ship_rule.cost_bps == 5.0`.
- [ ] `tests/pipeline/` and `tests/sleeves/S_FLOW_meta/` together add ≥ 30 new tests; total `uv run pytest` count is ≥ 555.
- [ ] `docs/architecture.md` Phase-8 backlog section is collapsed into the live diagram (no more "NOT YET BUILT" labels for backfill / labels / walk-forward / ship-rule gate).
- [ ] No new LOCK files; LOCK-009 untouched; `lock_integrity` green.
- [ ] **`optionsr_logs/MASTER_LOG.md`** has one append-only section per merged PR-G through PR-O, dated, naming the PR number and merge SHA. The "SOFT MODE ACTIVE" section appended at PR-N is REMOVED in PR-O's MASTER_LOG entry.
- [ ] **No "SOFT MODE ACTIVE" section remains** anywhere in `optionsr_logs/MASTER_LOG.md` or in any active PR's `ship-rule.yml` invocation. (This is the deliberate canary that catches a forgotten soft-mode flip.)

---

## 16. Appendix — risk register

| Risk | Mitigation in this spec |
|---|---|
| Look-ahead via `end_time` instead of `created_at` (already burned us in PR-E) | Backfill is replay-only; labels drop events past horizon edge; CPCV embargoes t1 |
| Survivorship bias from universe drift | LOCK-009 pins the universe; backfill rejects out-of-universe tickers |
| Silent NaN propagation | Stitch hard-fails on empty join; tests assert OOS predictions cover every row |
| DSR inflation via undocumented retries | `n_trials` in the ship-rule JSON; per-config provenance trail |
| Cost model under-counts slippage | Default `cost_bps=5.0`; change requires explicit PR justification |
| `ship-rule.yml` silently no-ops if path-relevance filter regresses | PR-N is intentionally the first real invocation; QA the first run by hand |
| `lib/afml` math regression | No edits to `lib/afml` in Phase 8 — purely a consumer |
| Universe SHA drift | `universe_lock` CI check + LOCK-009 mutation procedure |
| **Soft mode never flipped to hard (silent gate-failure)** | PR-O is a mandatory blocker on Phase-8 DoD; MASTER_LOG canary section; CI logs grep-able for `"mode": "soft"` |
| Trial-count inflation across PR-M iterations | `n_trials` recorded per ship-run JSON; doc-line policy in §14 governs increments |
