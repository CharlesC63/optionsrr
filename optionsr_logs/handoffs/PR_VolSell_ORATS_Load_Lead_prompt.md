# PR-VolSell-ORATS-Load — Lead-Strategy handoff

**Branch:** `feat/strategy-005-orats-panel-loader`
**Depends on:** PR #82 (Vol-Sell AFML Run) merged on `main`
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3 of N)
**Output:** Real ORATS-backed `build_feature_panel` + first `--live` LOCK-018 gate verdict on disk

---

## Objective

Wire `build_feature_panel()` (currently raises `NotImplementedError` on missing panels) to **auto-load real ORATS data** for the 23-ticker pilot universe (tier 1+2+3 ETFs). This unblocks `--live` mode on `scripts/strategy_005/run_lock_018_gate.py`. After this PR, the gate runner produces a **real AFML verdict** against real ORATS data — the first ever in the repo.

Strategy 005's underlying universe is `[SPY, QQQ, IWM]` (from `strategy_005_vrp_ic_index.yaml`). The **feature panel loader** must pull data for all 23 pilot ETFs for cross-sectional context (rank, percentile features may need the broader cohort). The model is still trained/evaluated on SPY/QQQ/IWM only — universe ≠ training universe.

---

## Pilot universe (locked — option B from prior session)

23 ETFs, tier 1+2+3. Pin this list in `src/optionsr/strategies/strategy_005_vrp_ic_index/universe.py` exactly as agreed in the universe-lock decision record (`optionsr_logs/decisions/UNIVERSE_LOCK_*.md`). If that file is missing, halt and ask the operator — do NOT invent tickers.

---

## Deliverables

### 1. Pilot-universe constants

`src/optionsr/strategies/strategy_005_vrp_ic_index/universe.py`

```python
PILOT_UNIVERSE_23: tuple[str, ...] = (...)  # 23 tier 1+2+3 ETFs from UNIVERSE_LOCK
TRAINING_UNIVERSE_3: tuple[str, ...] = ("SPY", "QQQ", "IWM")
```

### 2. ORATS panel loader

`src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py`

```python
def load_orats_panel(
    tickers: Sequence[str],
    start: date,
    end: date,
    *,
    cache_dir: Path | None = None,
) -> pd.DataFrame:
    """
    Pulls ORATS data needed by Strategy 005's feature extractors:

      cores (delayed-cores):       iv30d, orFcst20d, ivRank1y, slope, wksNextErn
      summaries (hist-eod-summaries): iv30d, exErnIv30d, contango, atmIv30d-equivalent
      monies-implied (hist-eod-monies-implied): vol25, vol50, vol75 (per-expiry skew)
      dailies (hist-eod-dailies):  clsPx, stockPrice for return computation

    Returns a tidy panel indexed by (ticker, trade_date) with one column per field.

    Implementation rules:
      - Use the `orats` CLI via subprocess OR the python client — match whatever
        existing src/optionsr/signals/S_IV/client.py uses. Do NOT modify
        ORATS_BASE_URL.
      - Date ranges: ORATS auto-fans parallel per weekday; cap 60 trading days per
        call (per ORATS skill). Chunk if (end - start) > 60 trading days.
      - Multi-ticker: `--ticker AAPL,TSLA,...` batched in groups of 10 by the CLI.
      - Cache: if `cache_dir` provided, write per-(ticker, endpoint, date-range)
        parquet files. Read cache before hitting the API. Cache key includes a
        content hash of the request params.
      - Rate limit: 1000 req/min — pace if multi-chunk pulls would exceed.
      - Use raw camelCase field names as in the card's data_signature.
    """
```

### 3. Wire into `build_feature_panel`

`src/optionsr/strategies/strategy_005_vrp_ic_index/feature_panel.py` (or wherever PR-1 placed it; the AFML Run PR documented this raised NotImplementedError on missing panels).

Replace the `NotImplementedError` branch with:

```python
def build_feature_panel(
    tickers: Sequence[str],
    start: date,
    end: date,
    *,
    source: Literal["orats", "synthetic"] = "orats",
) -> pd.DataFrame:
    if source == "orats":
        raw = load_orats_panel(tickers, start, end, cache_dir=Path("data/cache/orats"))
        # Apply each Strategy 005 extractor in order (already in repo from PR #77):
        panel = apply_extractors(raw)
        return panel
    elif source == "synthetic":
        # existing synthetic branch
        ...
```

`source="orats"` is the new default; `source="synthetic"` remains for tests/CI smoke.

### 4. Make `--live` mode actually run

`scripts/strategy_005/run_lock_018_gate.py`

Replace the `--live raises NotImplementedError` branch with:

```python
if args.live:
    panel = build_feature_panel(
        tickers=PILOT_UNIVERSE_23,
        start=args.start or default_start(),
        end=args.end or default_end(),
        source="orats",
    )
    # ... rest of the gate pipeline (training_matrix → meta_labeler → CPCV → ship_metrics)
```

Add `--start YYYY-MM-DD` and `--end YYYY-MM-DD` CLI args. Default range: last 252 trading days ending today (sensible 1-year lookback for the LOCK-018 gate).

### 5. Tests

`tests/strategies/test_strategy_005_orats_loader.py`

- 4 unit tests using a **mocked** orats CLI (subprocess monkeypatch):
  - happy path (1 ticker, 5 days) returns expected tidy panel
  - multi-ticker (3 tickers) merges correctly
  - date-range chunking (90-day range gets chunked into 2 calls)
  - cache hit: second call with same params reads from cache, no subprocess
- 1 integration test marked `@pytest.mark.live` (skipped by default):
  - real ORATS call for SPY, last 5 trading days. Assert shape + non-null cores fields.

`tests/strategies/test_strategy_005_feature_panel_live.py`

- 2 unit tests:
  - `build_feature_panel(source="orats")` calls `load_orats_panel` then `apply_extractors` and returns a panel with the 5 primary features in `card.primary_features`
  - `build_feature_panel(source="synthetic")` still works (regression)

### 6. Run a real `--live` verdict and write the decision record

After tests pass, run:

```bash
.venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live
```

This will:
- Pull ORATS data for 23 tickers, ~1y range
- Build training matrix on SPY/QQQ/IWM only (Strategy 005's universe)
- Run CPCV walk-forward
- Compute AUC, path-IC, DSR, post-cost Sharpe
- Write `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE.md`

Whether PASS or FAIL, the verdict IS the deliverable. Do NOT tune the meta-labeler in this PR.

**Hash-pin the new decision record** in `optionsr_logs/decisions/lock_manifest.txt`. Verify with `shasum -c`.

### 7. PROGRESS.md update

Append entry: `## 2026-MM-DD · Lead-Strategy · PR-VolSell-ORATS-Load — real ORATS panel loader + first --live verdict — OPEN`. Mirror the structure of the PR-Charter-4 entry (sections: What shipped, Verdict snapshot, Gate verification, Hygiene).

---

## Path adaptations (sandbox prompt → local)

- Sandbox `/home/user/workspace/charter_drafts/` is irrelevant for this PR.
- ORATS data cache: `data/cache/orats/` (gitignored; add to `.gitignore` if not already).
- Decision record path: `optionsr_logs/decisions/` (existing).
- `lock_manifest.txt`: `optionsr_logs/decisions/lock_manifest.txt` (existing 63 entries → 64 after this PR).

---

## Acceptance criteria

1. New modules: `universe.py`, `orats_loader.py`, updated `feature_panel.py`, updated `run_lock_018_gate.py`.
2. 6+ new tests across 2 new test files; all green.
3. Full `pytest tests/` green (no regressions; same 5 pre-existing failures on `tests/scripts/test_compute_ship_metrics.py` are unrelated).
4. `--live` run completes end-to-end against real ORATS, writes a `*_LIVE.md` decision record.
5. New decision record hash-pinned in `lock_manifest.txt`; `shasum -c` verifies.
6. `PROGRESS.md` updated.
7. PR description includes the verdict snapshot table (AUC / path-IC / DSR / post-cost Sharpe, with thresholds + PASS/FAIL marks).
8. **Do NOT modify `ORATS_BASE_URL`** in `src/optionsr/signals/S_IV/client.py`.
9. **Do NOT tune the meta-labeler.** If the gate FAILs, that's the verdict — log it. Tuning is a separate PR/LOCK.
10. **No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.**
11. Draft PR; do NOT auto-merge. Stop after CI green and await operator approval.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #82 is merged.
2. Branch `feat/strategy-005-orats-panel-loader`.
3. Read `optionsr_logs/decisions/UNIVERSE_LOCK_*.md` to get the locked 23-ticker list. If absent, halt.
4. Implement `universe.py`. Commit.
5. Implement `orats_loader.py` (with mocked-subprocess tests). Commit.
6. Wire `build_feature_panel`. Commit.
7. Wire `--live` mode in `run_lock_018_gate.py`. Commit.
8. Write the 6+ tests. Commit.
9. Run the `--live` gate end-to-end. Inspect output. Write decision record + hash-pin. Commit:
   - `strategy-005: first --live LOCK-018 verdict on real ORATS data`
10. Update `PROGRESS.md`. Commit:
   - `strategy-005: PROGRESS.md — Vol-Sell PR-3 (ORATS loader + live verdict)`
11. Pre-flight check:
    ```bash
    git log main..HEAD --pretty=format:'%B' | /usr/bin/grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK trailer check"
    ```
12. Push branch. `gh pr create --draft --title "PR-VolSell-ORATS-Load: real ORATS panel loader + first --live LOCK-018 verdict"`.
13. Monitor CI. All 9 checks must pass.
14. Report PR URL + verdict table. **STOP for operator approval before merge.**

---

## Hygiene

- `.venv/bin/python` (3.12.12) for all runs
- No existing LOCK contract modified
- No existing test or `config/ship_rule.yaml` modified
- Pre-existing ~50-file formatter drift on `main` left alone
- ORATS exclusively; `ORATS_BASE_URL` untouched
- ORATS skill domain knowledge: cores units = pct points; summaries/monies = decimals; `iv30d / orFcst20d > 1.15` = overpriced (Strategy 005 entry threshold is 1.10 per card)
- Cache dir `data/cache/orats/` is gitignored — do NOT commit cached parquet files

---

## Notes on real-data expectations

The synthetic verdict was FAIL (AUC=0.50, path-IC=0.00) — expected for random data. The real verdict could go either way:

- **If real PASS**: Strategy 005 just earned its first AFML stamp. Card stays `status: paper` (advancement is a separate gate); decision record reflects the PASS.
- **If real FAIL**: That's a meaningful negative result on real market data. Decision record documents which thresholds missed. **Do NOT tune to fix it in this PR.** The next PR (meta-labeler tuning) is gated on this real FAIL existing on disk.

Either way, the deliverable is the verdict + the wiring. Ship it.
