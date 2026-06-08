# PR-VolSell-L1-Indicators-Wire — Lead-Strategy handoff

**Branch:** `feat/strategy-005-l1-indicators-wire`
**Depends on:** PR #88 (Massive read-side loader, merged at `1f65e8a`) on `main`. PR #87 (amendment 004 multi-knob bands + first four-metric verdict) already merged at `54b6d95`.
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3.10 of N — replace 9 stub-zero L1 meta features with real indicator outputs, then re-run --live for second real four-metric verdict)
**Output:** Wire the 9 L1 indicator-sleeve features into `live_panel.py` (replacing the deterministic stub-zero block), re-run the LOCK-018 `--live` gate over the 23-ticker pilot universe, and produce the second real four-metric verdict — this time with real meta-labeler inputs.

---

## Objective

PR #87 produced **the first real four-metric verdict** on Strategy 005:
- AUC 0.4457 (FAIL, threshold ≥0.55)
- path-IC -0.0389 (FAIL, threshold ≥0.04)
- DSR 1.0000 (artifact, flat-path injection)
- post-cost Sharpe 12.5635 (artifact, same cause)

The honest reading from PR #87's decision record: **9 of 10 meta-labeler features are stubbed at 0.0** in `live_panel.py::_stub_l1_features_panel`. The meta-labeler has nothing to learn — sub-random AUC and negative path-IC are the predictable consequence of feeding zeros into a classifier and asking it to discriminate.

This PR replaces the stubs with real L1 indicator outputs. The 9 indicator modules already exist in `src/optionsr/indicators/`:

| Stub column | Source module | Notes |
|---|---|---|
| `ema_fib_stack__bull_aligned`     | `src/optionsr/indicators/ema_fib_stack.py`         | Boolean → cast to float |
| `b3_ensemble__ensemble_score`     | `src/optionsr/indicators/b3_ensemble.py`           | Numeric score |
| `squeeze_on`                       | `src/optionsr/indicators/squeeze_ultra.py`         | Boolean → cast to float |
| `hi_lo_pro__stoch_full_14`        | `src/optionsr/indicators/hi_lo_pro.py`             | Numeric oscillator |
| `momentum_continuation__score`    | `src/optionsr/indicators/momentum_continuation.py` | Numeric score |
| `quant_pivots__pivot_state`       | `src/optionsr/indicators/quant_pivots.py`          | Integer state → cast to float |
| `ready_aim_fire__signal`           | `src/optionsr/indicators/ready_aim_fire.py`        | Signal value |
| `reversal_signals__score`          | `src/optionsr/indicators/reversal_signals.py`      | Numeric score |
| `ten_x_bars__signal`               | `src/optionsr/indicators/ten_x_bars.py`            | Signal value |

The 10th meta feature (`dlt25Iv30d`) is already real ORATS data — no change.

The `oscillator_state` integer (L1 NEUTRAL gate) stays stubbed at 0 for this PR — it's a primary-rule gate, not a meta feature, and changing it would alter the entry-rule conjunction. Address it in a separate PR if needed; this PR is meta-features only.

`gex_net_sign` stays stubbed at +1 — UW-backed, blocked by LOCK-017/018/022 per Charter-3. Out of scope.

---

## Pre-flight: confirm indicator module signatures

Each L1 indicator module has its own input contract. Before wiring, run:

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
for f in ema_fib_stack b3_ensemble squeeze_ultra hi_lo_pro momentum_continuation \
         quant_pivots ready_aim_fire reversal_signals ten_x_bars; do
  echo "=== $f ==="
  .venv/bin/python -c "import optionsr.indicators.$f as m; print([a for a in dir(m) if not a.startswith('_')])"
done
```

Common patterns to look for:
- A public `compute(df) -> pd.DataFrame` or `apply(df) -> pd.Series` entry point
- Required OHLCV columns (open, high, low, close, volume)
- Per-ticker invocation expected (use `groupby('ticker').apply(...)`)

**OHLCV source:** Use `load_massive_panel` from PR #88:

```python
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import load_massive_panel
```

Backfill coverage verified at 100% across the 23-ETF pilot universe (1,242 partitions, Dec 2021 → May 2026). No backfill action required.

**Runtime plumbing requirements (learned from PR #88 operator run):**
- `.venv` does not have an editable install; standalone scripts must be invoked with `PYTHONPATH=src` OR include a `sys.path` shim at top of file. **Prefer the shim** so the script is invocable without env tweaks. Pattern:
  ```python
  import sys, pathlib
  _SRC = pathlib.Path(__file__).resolve().parents[2] / "src"
  if str(_SRC) not in sys.path:
      sys.path.insert(0, str(_SRC))
  ```
- S3 reads require `AWS_PROFILE=optionsrr` (creds in `~/.aws/credentials`). The loader picks this up automatically via boto3 default chain — no code change needed, but mention in PR description that operators must `export AWS_PROFILE=optionsrr` before any script that touches S3.

---

## Deliverables

### 1. L1 features panel builder

Add a new module (or extend `live_panel.py`) with:

```python
def _build_l1_features_panel(
    index: pd.MultiIndex,
    *,
    ohlcv: pd.DataFrame,  # MultiIndex (trade_date, ticker), cols=open/high/low/close/volume
) -> pd.DataFrame:
    """Compute 9 real L1 meta features + stubbed oscillator_state on the panel index."""
```

Contract:
- Input `index` is the `(trade_date, ticker)` MultiIndex from `build_live_feature_panel`.
- Input `ohlcv` is OHLCV bars covering the same span + a warmup buffer (e.g. 250 bars) per ticker for indicator initialization.
- For each ticker, slice OHLCV, run each indicator, extract the target column, align back to the panel index.
- Return DataFrame with columns: `oscillator_state` (still stubbed at 0), plus the 9 indicator columns named exactly per the table above (preserve the existing column names — extractors and downstream code key on them).
- NaN handling: indicators have warmup periods; left-pad NaNs are acceptable. Document that the extractor's NaN-drop on primary subset already handles row exclusion. Downstream meta-labeler receives `fillna(0.0)` only as a last resort and only if AFML methodology permits — prefer dropping rows over imputing zeros.

### 2. Wire builder into `build_live_feature_panel`

Replace this block in `live_panel.py`:

```python
gex_panel = _stub_gex_panel(orats_summaries.index)
l1_features_panel = _stub_l1_features_panel(orats_summaries.index)
```

with:

```python
gex_panel = _stub_gex_panel(orats_summaries.index)  # GEX still stubbed — UW blocked
ohlcv = load_ohlcv_panel(tickers, start=start, end=end, cache_dir=...)  # warmup-padded
l1_features_panel = _build_l1_features_panel(orats_summaries.index, ohlcv=ohlcv)
```

Keep the `_stub_l1_features_panel` function but rename it `_stub_l1_features_panel_legacy` and add a deprecation note — DO NOT delete it; tests may reference it as the previous baseline. (Or delete + adjust tests; either is acceptable as long as test fixtures are coherent.)

### 3. OHLCV loader — already exists (PR #88)

Use `load_massive_panel(tickers, start, end, asset_class="equities", cache_dir=Path("data/cache/massive"))`. Returns MultiIndex `(trade_date, ticker)` DataFrame with columns: `open, high, low, close, volume, vwap, n_trades`. Parquet-cached locally on first pull. Reindexed onto the full business-day × ticker cartesian (NaN where partitions are missing — should not happen given verified 100% coverage).

**Do NOT modify `massive_loader.py`** unless you find a real bug. If you do, that's a separate hotfix PR.

### 4. Re-run --live gate

```bash
.venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live --start 2021-12-01
```

Expected:
- Same ~775 joint triggers (bands unchanged from PR #87)
- Meta-labeler now sees real (non-zero) feature variance across the 9 wired indicators
- AUC and path-IC should move meaningfully — direction is the test signal
- Flat-path injection still present (DSR/Sharpe still likely artifacts until iron-condor sim lands)

Decision record: `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_L1WIRED.md`

Must include:
- Four-metric verdict snapshot
- Comparison row vs PR #87 (`_LIVE_BANDS`) — AUC delta, path-IC delta
- Which 9 features are now real, which (`oscillator_state`, `gex_net_sign`) remain stubbed
- Sample sizes per fold (positive count + total)
- PASS/FAIL per metric vs LOCK-018 thresholds
- Raw `ShipMetricsReport` JSON appendix
- Note: AUC/path-IC are the truthful read; DSR/Sharpe still flat-path artifacts

Hash-pin the record.

### 5. Lock manifest re-pin

```bash
cd optionsr_logs/decisions
H_LIVE_PANEL=$(shasum -a 256 ../../src/optionsr/strategies/strategy_005_vrp_ic_index/live_panel.py | awk '{print $1}')
H_VERDICT=$(shasum -a 256 STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_L1WIRED.md | awk '{print $1}')
```

Pin both. If new OHLCV loader added, pin it too. Manifest grows 71 → ~73.

### 6. PROGRESS.md update

Append entry:
- L1 indicators wired (9 of 10 meta features now real)
- New `--live` verdict snapshot (four metrics, PASS/FAIL)
- Comparison vs PR #87: AUC X → Y, path-IC X → Y
- Manifest growth
- Note: second real four-metric verdict on disk; iron-condor sim PR remains the natural closer for DSR/Sharpe artifact resolution

---

## Acceptance criteria

1. `_build_l1_features_panel` (or equivalent) implemented and unit-tested.
2. `build_live_feature_panel` wires real indicator outputs; stub-zero block removed from the live path.
3. OHLCV loader path resolved (option A reuse OR option B close-only fallback documented).
4. No new equity-data source introduced (Polygon/ThetaData forbidden; new source requires its own decision record).
5. Tests:
   - New tests for `_build_l1_features_panel` (deterministic on a fixed OHLCV fixture).
   - `tests/strategies/test_strategy_005_*` updated where they assert against stub-zero values.
   - Full `pytest tests/` green except the same 5 pre-existing failures on `tests/scripts/test_compute_ship_metrics.py`.
6. `--live` re-run completes end-to-end with ~775 joint triggers (no INSUFFICIENT_TRIGGERS).
7. New decision record `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_L1WIRED.md` on disk + pinned.
8. `lock_manifest.txt` — all entries `shasum -c` verify.
9. PR description includes:
   - 9-feature wire table (stub → real)
   - Four-metric verdict comparison (PR #87 → this PR)
   - AUC/path-IC delta with directional interpretation
   - Which features remain stubbed and why
10. **`ORATS_BASE_URL` untouched.**
11. **No `Co-Authored-By: Claude` / `🤖 Generated with Claude Code` trailers.**
12. No charter / card YAML changes (this is implementation, not governance).
13. No new LOCK contract; no amendment record (bands unchanged).
14. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #87 merged.
2. Branch `feat/strategy-005-l1-indicators-wire`.
3. Run pre-flight indicator signature discovery (see Pre-flight section). Document findings inline if signatures are non-obvious.
4. Run OHLCV loader discovery. If option A unavailable, **STOP and report** — do NOT introduce new data infra without operator sign-off.
5. Implement `_build_l1_features_panel`. Commit:
   - `strategy-005: implement _build_l1_features_panel (9 L1 meta features from indicators sleeve)`
6. Wire into `build_live_feature_panel`. Commit:
   - `strategy-005: wire real L1 meta features into live_panel (replaces stub-zero block)`
7. Add/update tests. Commit:
   - `strategy-005: tests — L1 features panel deterministic + live_panel integration`
8. Run `pytest tests/` — confirm green.
9. Run `--live` gate:
   ```bash
   .venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live --start 2021-12-01
   ```
10. Inspect the verdict. Write decision record. Hash-pin in manifest. Commit:
    - `strategy-005: --live LOCK-018 verdict on wired L1 features (second real four-metric verdict)`
11. Update `PROGRESS.md`. Commit:
    - `strategy-005: PROGRESS.md — Vol-Sell PR-3.9 (L1 indicators wired + second four-metric verdict)`
12. Pre-flight: trailer check.
13. Push branch.
14. `gh pr create --draft --title "PR-VolSell-L1-Indicators-Wire: replace 9 stub-zero meta features with real indicators + re-run --live"`.
15. Monitor CI. All 9 green required.
16. Report PR URL + four-metric verdict table + AUC/path-IC delta vs PR #87. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No NEW LOCK contract; no LOCK-023 amendment (bands stay)
- No charter or card YAML edits
- `config/ship_rule.yaml` untouched
- Pre-existing ~50-file formatter drift on `main` left alone
- ORATS exclusively for options data; `ORATS_BASE_URL` untouched
- ORATS cache reused
- **NO new equity-data source.** If OHLCV requires one, STOP and report.
- The "advancement gate" / "LOCK-018 gate" language replaces the 8-letter forbidden word
- Pre-existing 5 test failures on `tests/scripts/test_compute_ship_metrics.py` left alone

---

## Notes on expected verdict

This is the **second real four-metric verdict** — the diagnostic test of whether the AFML meta-labeler can learn from real indicator features.

**Outcome A — AUC moves above 0.55 + path-IC above 0.04 (PASS on real metrics):**
- The meta-labeler is doing its job. Strategy 005 earned its AFML stamp on real meta features.
- DSR/Sharpe will still be flat-path artifacts; iron-condor sim PR is the closer.
- Next PR: iron-condor sim (real PnL → real DSR/Sharpe → full verdict).

**Outcome B — AUC moves above 0.55 but path-IC still negative (mixed):**
- Classifier discriminates but ordering is poor. Possible causes: triple-barrier label noise, feature lag mismatch, primary-rule timing.
- Next PR: investigation — fixture sweep on label horizons, primary-rule timing audit.

**Outcome C — AUC still below 0.55 (FAIL on real features):**
- Real features did not help. Three diagnostic paths:
  - Feature lag (indicators computed at trade_date+0 but should be t-1).
  - Primary-rule selecting rows where these indicators are uninformative.
  - L1 sleeve is genuinely uninformative for Strategy 005's regime — abandon and try the L2 / regime-aware features from charter Bucket D/E.
- Next PR: lag audit first, then feature-set reconsideration.

**Outcome D — Performance worse than stub-zero (AUC drops further):**
- Indicators are introducing harmful noise — possible look-ahead bias, scale issues, or label-correlated leakage.
- Next PR: feature audit, lag fix, or rollback to stub baseline pending investigation.

**Whatever the verdict, this PR ships it.** Document, ship, let the next PR address what the verdict reveals.
