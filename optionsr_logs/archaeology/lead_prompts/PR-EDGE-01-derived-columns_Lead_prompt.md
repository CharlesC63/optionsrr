# PR-EDGE-01-derived-columns — unblock the autonomous loop's first real edge

**Branch:** `feat/edge01-derived-columns`
**Lane:** Devs-Platform (`src/optionsr/data/orats_lake.py`) + Devs-Infra (audit doc + tests).
**Off current `smoke/loop-first-cycle`** (already ahead of `main` with the autonomous-loop wiring), isolated worktree. PR vs `main`. Operator-merged (you don't self-merge).
**Run order:** PR-Autonomous-Research-Loop (already in main as of `390e5a0`) — this PR is the **first derived-column enrichment** on top of the loop.
**Authority:** Loop is wired and demonstrably writes reports on every terminal outcome (verified by two `smoke_one_cycle.py` cycles at 2026-06-08 18:51 and 19:33, both produced `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-08.md` correctly identifying the blocker). This PR unblocks the trigger so the loop progresses past `blocked_on_data` and the deterministic four-metric gate finally evaluates a real campaign.

---

## The problem (verified)

`src/optionsr/agents/research/edge_backlog.py:131-148` declares EDGE-01 with:
- `dataset="monies_forecast"`
- `trigger_column="iv_fcst_ratio"`
- `trigger_op=">", trigger_threshold=1.30`

`iv_fcst_ratio` **does not exist** in any lake parquet. `monies_forecast` carries `iv_forecast` per `(trade_date, ticker, tenor_days, moneyness)`. The ratio component (implied IV at the same horizon) lives in **`summaries.iv_30d_smv`** (snake_case after `load_iv` normalization) or **`cores.atm_iv_30d`** (vendor percent, normalized to decimal by `_normalize_cores_iv`).

Until the trigger column is materialized, every autonomous cycle returns `blocked_on_data` and the loop never reaches the gate, never produces a survivor, never promotes.

## The fix (no schema change, no backfill, no engine change)

Compute `iv_fcst_ratio` as a **derived column attached at read time inside `load_iv("monies_forecast", ...)`**.

The campaign_runner already reads triggers via `load_iv(ticker, spec.dataset, start, end)` (verified at `campaign_runner.py:277-282`). If `load_iv` returns a `monies_forecast` dataframe with a new `iv_fcst_ratio` column, `_build_triggers` resolves it via the existing single-column path (`campaign_runner.py:283-291`) — zero engine change.

### Derived column 1 (binding): `iv_fcst_ratio`

For each `(trade_date, ticker)` in the returned `monies_forecast` frame, attach `iv_fcst_ratio` defined as:

```
iv_fcst_ratio(t, ticker) = iv_30d_implied(t, ticker) / iv_forecast_atm_20d(t, ticker)
```

where:
- **`iv_30d_implied`** = `summaries.iv_30d_smv` for the same `(t, ticker)`, loaded via `load_iv(ticker, "summaries", start=t, end=t)`. This is already a decimal IV at the 30-day ATM tenor.
- **`iv_forecast_atm_20d`** = the row in the same `monies_forecast` frame for that `(t, ticker)` with `tenor_days == 20` and `moneyness == 1.0` (ATM). Probe of `data/cache/orats_lake/historical/SPY/monies_forecast/yyyy=2025/mm=03/SPY_monies_forecast_2025-03.parquet` confirms both fields are present (cols: `['trade_date', 'ticker', 'tenor_days', 'moneyness', 'iv_forecast', 'yyyy', 'mm']`; `tenor_days` range 0-1088; `moneyness` range 0.0-100.0).

**Tenor mismatch is deliberate.** The market quotes the 30-day implied IV; ORATS publishes a forecast at the 20-day horizon (this is the canonical `orFcst20d` field they reference in their blog). The ratio is a stretched-vs-expected gauge; the 10-day stagger is an accepted feature of the methodology and matches the EDGE-01 mechanism doc the hypothesis agent already wrote (see prior run report).

**ATM rule:** select the `monies_forecast` row where `moneyness == 1.0` exactly. If absent, fall back to the row minimizing `abs(moneyness - 1.0)`; if that distance > 0.05, set `iv_fcst_ratio = NaN` for that day and emit a structured log at WARN level (`"orats_lake.iv_fcst_ratio.no_atm"`).

**Broadcasting:** the ratio is a per-`(date, ticker)` scalar, but the returned frame is per-`(date, ticker, tenor_days, moneyness)`. Attach the same scalar to every row sharing that `(date, ticker)`. The campaign_runner's `_build_triggers` thresholds the column, then dedupes by `(ticker, trade_date)`; broadcasting does not double-count.

### Derived column 2 (companion): `iv_fcst_ratio_pctile_1y`

Same shape as `cores.iv_pctile_1y` (0-100). For each `(t, ticker)` compute the percentile rank of `iv_fcst_ratio(t)` within the trailing 252 trading days of `iv_fcst_ratio` for that ticker. Use `pandas.Series.rolling(252).rank(pct=True) * 100`. NaN for the first 252 days.

Enables percentile-band variants (`iv_fcst_ratio_pctile_1y > 85`) without engine change. Not yet referenced by EDGE-01, but is a one-line addition while the joining infrastructure is hot, and the hypothesis agent's mechanism doc already calls it out as a robustness control.

---

## Implementation

### Files to touch

1. **`src/optionsr/data/orats_lake.py`** — add derivation step inside `load_iv` for `dataset == "monies_forecast"`:

```python
def _derive_monies_forecast(df: pd.DataFrame, ticker: str, start: date, end: date) -> pd.DataFrame:
    """Attach iv_fcst_ratio and iv_fcst_ratio_pctile_1y to a monies_forecast frame.

    iv_fcst_ratio = summaries.iv_30d_smv / monies_forecast.iv_forecast(tenor_days=20, ATM).
    Broadcasts the per-(date, ticker) scalar to every row sharing that key.
    """
    if len(df) == 0:
        return df.assign(iv_fcst_ratio=pd.Series(dtype="float64"),
                          iv_fcst_ratio_pctile_1y=pd.Series(dtype="float64"))

    # 1. ATM-20 forecast slice
    atm_mask = (df["tenor_days"] == 20) & (df["moneyness"].between(0.95, 1.05))
    atm = (df.loc[atm_mask]
             .assign(_d=lambda x: (x["moneyness"] - 1.0).abs())
             .sort_values(["trade_date", "_d"])
             .drop_duplicates("trade_date", keep="first")
             [["trade_date", "iv_forecast"]]
             .rename(columns={"iv_forecast": "_fcst_atm20"}))

    # 2. Implied IV from summaries for the same window
    summaries = load_iv(ticker, "summaries", start=start, end=end)  # recursive call OK; cache hits
    if len(summaries) == 0 or "iv_30d_smv" not in summaries.columns:
        return df.assign(iv_fcst_ratio=pd.NA, iv_fcst_ratio_pctile_1y=pd.NA)

    joined = atm.merge(summaries[["trade_date", "iv_30d_smv"]], on="trade_date", how="inner")
    joined["iv_fcst_ratio"] = joined["iv_30d_smv"] / joined["_fcst_atm20"].replace(0, pd.NA)
    joined["iv_fcst_ratio_pctile_1y"] = (
        joined["iv_fcst_ratio"]
            .rolling(window=252, min_periods=63)
            .rank(pct=True) * 100.0
    )

    # 3. Broadcast back to the full frame
    out = df.merge(
        joined[["trade_date", "iv_fcst_ratio", "iv_fcst_ratio_pctile_1y"]],
        on="trade_date",
        how="left",
    )
    return out
```

Hook it into `load_iv` immediately after `_normalize_cores_iv`:
```python
if dataset == "monies_forecast":
    df = _derive_monies_forecast(df, ticker, start, end)
```

2. **`src/optionsr/ingest/orats/schemas.py`** — extend `_MONIES_FORECAST.dtype_map` with `"iv_fcst_ratio": "float64", "iv_fcst_ratio_pctile_1y": "float64"`. Keep them OUT of `required_columns` (derived, not source-of-truth). This keeps the integrity audit (`scripts/audit_research_lake.py`) green for any month partition written before this PR.

3. **`docs/architecture/data_dictionary.md`** — add a "Derived columns" subsection under `monies_forecast` documenting the two new fields, the tenor mismatch rationale, the ATM fallback, the 252-day rank window, and that they are **read-time enrichments** (NOT in the parquet on S3).

4. **`tests/data/test_orats_lake_derived.py`** (new) — three hermetic tests against a synthetic in-memory frame:
   - **`test_iv_fcst_ratio_basic`**: build a 3-day frame, expect `iv_fcst_ratio = iv_30d_smv / iv_forecast_at_t20_atm` to within `1e-9`.
   - **`test_iv_fcst_ratio_no_atm`**: zero rows with `moneyness ∈ [0.95, 1.05]` → all NaN, log emitted.
   - **`test_iv_fcst_ratio_pctile_1y`**: 300 days of synthetic ratios drawn from `Uniform(0.8, 1.5)`, assert the percentile is between 0 and 100 and that the rank-of-max equals 100.
   Mock the recursive `load_iv("summaries", ...)` call so the test stays hermetic and CI-safe.

5. **`tests/agents/research/test_edge01_unblocked.py`** (new) — one integration test against `data/cache/orats_lake/historical/SPY/`:
   - Skip if cache absent (mark `@pytest.mark.requires_lake`).
   - Load 6 months of SPY `monies_forecast` via `load_iv`.
   - Assert `iv_fcst_ratio` column present, ≥80% non-NaN over the window, and the campaign_runner's `_build_triggers(EDGE_SPECS["EDGE-01-ivfcst-revert-short"], ...)` returns `missing_col == False`.

### Hard constraints

- **Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`** (operator standing rule).
- **Do NOT rewrite parquet partitions.** This is a read-time enrichment; the on-disk lake is unchanged. Backfill is unnecessary and forbidden in this PR.
- **Do NOT change `campaign_runner._build_triggers`.** Engine stays untouched; the change surface is `orats_lake.py` only.
- **Do NOT change EDGE-01's `EdgeSpec` fields.** The spec already names `iv_fcst_ratio` — this PR makes that name resolve.
- **No new dependencies.** Pure pandas.
- **Cemetery guard stays.** This PR adds no edge, removes none.
- **Ship-rule check stays green.** No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`, no 8-letter word starting with "promo" in commit body (write "advancement gate" or "LOCK-018 gate" if needed).

### Definition of done

1. `uv run pytest tests/data/test_orats_lake_derived.py tests/agents/research/test_edge01_unblocked.py -v` green locally.
2. Full hermetic suite green: `uv run pytest tests/ -x --ignore=tests/integration`.
3. **Smoke proof:** operator runs `PYTHONPATH=src .venv/bin/python scripts/research/smoke_one_cycle.py` and the cycle returns `stage="gate_fail"`, `stage="gate_underpowered"`, `stage="board_blocked"`, or `stage="promoted"` — **anything except `stage="blocked"`**. The edge report at `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_<date>.md` must show a populated gate section (AUC, path-IC, DSR, Sharpe), not the "BLOCKED — trigger data not in the historical store" status from the prior two cycles.
4. Audit doc updated; PR description includes a one-line note that derived columns are read-time enrichments and the integrity audit is unaffected.
5. No git history rewrites; one squash-merge commit body with `Co-Authored-By: Charles Lyding <charleslyding97@gmail.com>` only.

---

## Hook-safe kickoff (paste verbatim into a Claude Code session in the repo)

```
Read and execute the file at optionsr_logs/handoffs/PR-EDGE-01-derived-columns_Lead_prompt.md end-to-end now.
```
