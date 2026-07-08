# PR-VolSell-Feature-Lag-Audit — Lead prompt

**Branch:** `feat/strategy-005-feature-lag-audit`
**Parent:** `main` (HEAD after PR #89 merge; should include `1f65e8a` Massive Loader + L1 indicators wire)
**Scope:** Diagnostic-only. Single-knob test: shift OHLCV by 1 trading day per ticker before feature panel construction. Re-run LOCK-018 gate. Compare AUC / path-IC / triggered count to PR #89 baseline (AUC 0.4500, path-IC -0.0359, 775 triggers).

This is **diagnostic 1 of 4** per the L1WIRED Outcome C verdict. The hypothesis: sub-0.50 AUC with negative path-IC is look-ahead-bias inversion — features computed on day T are being aligned with labels that already incorporate day-T moves. A one-day lag on the OHLCV feed before indicator computation should either (a) restore AUC ≥ 0.55 (bug confirmed and fixed) or (b) leave AUC ≈ 0.45 (rules out lag, moves us to diagnostic 2).

---

## Hard constraints

- **NO `Co-Authored-By: Claude`** in commits/PR body
- **NO `🤖 Generated with Claude Code`** in commits/PR body
- **Never write the 8-letter word starting with "promo"** anywhere (`.claude/hooks/ship-rule-check.sh` blocks it). Use "advancement gate" or "LOCK-018 gate"
- ORATS for options; never Polygon/ThetaData
- Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Charter immutability: this PR MUST NOT touch `feature_registry/strategy_charter/`. If you find yourself there, stop.
- Pilot universe stays at 23 ETFs (tier 1+2+3). Training universe stays SPY/QQQ/IWM.
- Bands stay locked: V=1.00, I=[0.20, 0.90], T=[0.90, 1.15]. Two-recal ceiling already hit; do not re-tune.
- Stubs `gex_net_sign` and `oscillator_state` remain zero (out of scope).
- Use `PYTHONPATH=src` or the sys.path shim pattern for any new standalone script:
  ```python
  import sys, pathlib
  _SRC = pathlib.Path(__file__).resolve().parents[2] / "src"
  if str(_SRC) not in sys.path:
      sys.path.insert(0, str(_SRC))
  ```
- AWS access: `AWS_PROFILE=optionsrr` for S3 reads (account 569016464204, user `optionsrr`).
- Do not "fix" the pre-existing ~50-file formatter drift on main.

---

## What to change

### 1. Single behavior change in `_build_l1_features_panel`

File: `src/optionsr/strategies/strategy_005_vrp_ic_index/live_panel.py`

Locate `_build_l1_features_panel` (the function PR #89 wired up). Before any indicator is computed on the OHLCV frame, insert a per-ticker one-row lag and gate it behind a flag:

```python
def _build_l1_features_panel(
    ohlcv: pd.DataFrame,
    *,
    lag_features: bool = False,
    ...,
) -> pd.DataFrame:
    if lag_features:
        ohlcv = (
            ohlcv.sort_values(["ticker", "date"])
                 .groupby("ticker", group_keys=False)
                 .apply(lambda g: g.assign(
                     open=g["open"].shift(1),
                     high=g["high"].shift(1),
                     low=g["low"].shift(1),
                     close=g["close"].shift(1),
                     volume=g["volume"].shift(1),
                 ))
                 .dropna(subset=["close"])
        )
    # ... existing indicator computation unchanged ...
```

Default `False` so existing call sites are unaffected. Wire `lag_features` up through any intermediate helper so the gate runner can pass it.

### 2. Gate runner flag

File: `scripts/strategy_005/run_lock_018_gate.py`

Add `--lag-features` flag (default off). When set, pass `lag_features=True` into `_build_l1_features_panel`. No other behavior changes — same universe, same bands, same labels, same XGBoost config.

### 3. Run both modes back-to-back

Generate two verdict records under `optionsr_logs/verdicts/`:
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_LAG0.md` — baseline replay (no `--lag-features`)
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_LAG1.md` — lagged (`--lag-features`)

LAG0 must reproduce PR #89's numbers (AUC 0.4500, path-IC -0.0359, 775 triggers) within numerical noise. If it doesn't, **stop and flag** — something else moved on main.

### 4. Diff memo

Write `optionsr_logs/memos/PR-VolSell-Feature-Lag-Audit_diff.md` with this table:

| Metric | LAG0 (replay) | LAG1 (shifted) | Δ | Threshold | Pass? |
|---|---:|---:|---:|---:|---|
| AUC | … | … | … | ≥0.55 | … |
| path-IC | … | … | … | ≥0.04 | … |
| DSR | … | … | … | >0.95 | artifact |
| Sharpe | … | … | … | ≥1.0 | artifact |
| Triggered count | 775 | … | … | n/a | sanity |

Plus a 1-paragraph verdict block at the top:
- **Outcome A — Bug confirmed:** LAG1 AUC ≥ 0.55 and path-IC ≥ 0.04. Lag was the issue; promote the fix to default in a follow-up PR.
- **Outcome B — Partial:** LAG1 AUC ∈ [0.50, 0.55). Look-ahead exists but isn't the whole story; proceed to diagnostic 2 (primary-rule subset audit).
- **Outcome C — Ruled out:** LAG1 AUC < 0.50. Lag isn't the issue. Proceed to diagnostic 2.

### 5. Lock manifest

Append one row to `lock_manifest.txt`:
```
PR-VolSell-Feature-Lag-Audit | LOCK-018 gate | diagnostic | <commit-sha>
```

---

## Tests / verification

- Unit test: `tests/strategies/strategy_005/test_live_panel_lag.py`
  - Build a tiny 2-ticker × 10-day synthetic OHLCV frame
  - Assert that with `lag_features=True`, the first row per ticker is dropped and row N's `close` equals row N-1's `close` from the unlagged frame
  - Assert that with `lag_features=False`, the frame is byte-identical to input through indicator entry

- Smoke: run both gates on 3-ticker subset (SPY/QQQ/IWM only) before the full 23-ticker run, to catch obvious breakage in <2 minutes.

- Full run: `AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live` (LAG0) then add `--lag-features` (LAG1). Both must complete cleanly.

---

## Commit / PR hygiene

- One commit for the code change + flag + test
- One commit for the two verdict records + diff memo + lock_manifest entry
- PR title: `feat(strategy-005): feature lag audit — diagnostic 1 of 4`
- PR body: paste the diff memo verdict block + table verbatim. No emoji. No Claude attribution.
- Branch name MUST be `feat/strategy-005-feature-lag-audit`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. Both verdict records committed under `optionsr_logs/verdicts/`
3. Diff memo committed under `optionsr_logs/memos/`
4. `lock_manifest.txt` appended
5. Unit test passes
6. LAG0 reproduces PR #89 numbers (AUC 0.4500 ± 0.005, 775 triggers exact)
7. Verdict block at top of diff memo classifies as Outcome A / B / C

Report back with: PR URL, the filled-in diff table, and the Outcome classification.
