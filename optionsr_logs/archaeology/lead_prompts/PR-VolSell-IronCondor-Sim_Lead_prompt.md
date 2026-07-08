# PR-VolSell-IronCondor-Sim — Lead prompt

**Branch:** `feat/strategy-005-iron-condor-sim`
**Parent:** `main` (HEAD after PR #91 subset-audit merge)
**Scope:** Replace the 5-day straddle PnL proxy + 30% flat-path injection with a real iron-condor PnL simulator. Re-run the LOCK-018 gate with the new label. This is **diagnostic 3 of 4** per the L1WIRED Outcome C verdict, and now also the **canonical next step** after PR #90 + PR #91 both came back Outcome C (label, not features, is the suspect). Diagnostic 4 (L2/regime stack) is gated on this result.

The hypothesis: the 5-day straddle proxy + 30% flat injection is so noisy that no meta feature — L1 or otherwise — can show meaningful AUC against it. A real iron-condor PnL simulator priced off the same ORATS chains the gate already loads should produce a label with real per-event variance, restoring DSR/Sharpe as informative metrics and giving the meta-labeler something genuine to learn against.

---

## Hard constraints

- **NO `Co-Authored-By: Claude`** in commits/PR body
- **NO `🤖 Generated with Claude Code`** in commits/PR body
- **Never write the 8-letter word starting with "promo"** anywhere (`.claude/hooks/ship-rule-check.sh` blocks it). Use "advancement gate" or "LOCK-018 gate"
- ORATS for options; never Polygon/ThetaData
- Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Charter immutability: this PR MUST NOT touch `feature_registry/strategy_charter/`. If you find yourself there, stop.
- No band changes. V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] — locked. Two-recal ceiling already hit.
- No L1 indicator code changes. No primary-rule changes.
- Stubs `gex_net_sign` and `oscillator_state` remain zero (out of scope).
- Pilot universe stays at 23 ETFs. Training universe stays SPY/QQQ/IWM.
- Use the sys.path shim pattern for any new standalone script.
- AWS access: `AWS_PROFILE=optionsrr` for S3 reads.
- Do not "fix" pre-existing formatter drift on main.
- The 30% flat-path injection is removed by this PR — XGBoost `num_class=3` workaround must be replaced with `num_class=2` (binary win/loss) or whatever the real PnL distribution actually demands. Document the choice in the memo.

---

## Iron-condor specification

Use the canonical 16-delta-wing / 30-delta-short strikes structure. Per-event sim flow:

1. **Entry date** = trigger date T. Load the ORATS chain at T for the trigger ticker.
2. **Expiry** = first standard monthly expiry ≥ T + 25 calendar days and ≤ T + 45 calendar days (target ~30 DTE). If no monthly expiry exists in that window, skip the event and log it.
3. **Strike selection (per ORATS deltas at T):**
   - Short put = strike with absolute delta closest to 0.30 on the put side
   - Long put = strike with absolute delta closest to 0.16 on the put side, strictly below short-put strike
   - Short call = strike with absolute delta closest to 0.30 on the call side
   - Long call = strike with absolute delta closest to 0.16 on the call side, strictly above short-call strike
4. **Entry credit** = (short_put_bid + short_call_bid) − (long_put_ask + long_call_ask), one contract per leg.
5. **Hold to expiry.** Settle at expiry using the underlying's close on the expiry date (already in the Massive OHLCV cache).
6. **Per-event PnL** = entry_credit − max(0, short_put_strike − underlying_close) − max(0, underlying_close − short_call_strike) + max(0, long_put_strike − underlying_close) + max(0, underlying_close − long_call_strike). Multiply by 100 (contract multiplier).
7. **Cost** = the existing `cost_bps = 5.0` applied to entry_credit (round trip).

Edge cases:
- Missing chain at T: skip event, log to `optionsr_logs/audits/strategy_005_ic_sim_skips.parquet`
- Wing strikes too close (long ≥ short): skip event, log reason
- Bid/ask cross or zero credit: skip event, log reason
- Underlying close missing at expiry: skip event, log reason

Expected skip rate: aim for < 5% of the 775 triggers. If > 15% skipped, **stop and flag** — that's a chain-coverage issue worth its own PR.

---

## What to build

### 1. Sim engine

File: `src/optionsr/strategies/strategy_005_vrp_ic_index/iron_condor_sim.py`

Single function:
```python
def simulate_iron_condor_pnl(
    triggers: pd.DataFrame,        # at minimum: ticker, trade_date
    *,
    orats_chain_loader,             # callable returning the chain at (ticker, date)
    underlying_loader,              # callable returning close at (ticker, date)
    target_dte_low: int = 25,
    target_dte_high: int = 45,
    short_delta: float = 0.30,
    wing_delta: float = 0.16,
    cost_bps: float = 5.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (pnl_df, skips_df). pnl_df has columns:
       ticker, trade_date, expiry, short_put_K, long_put_K, short_call_K, long_call_K,
       entry_credit, settlement, pnl_dollars, pnl_pct_credit, cost_dollars, net_pnl.
    """
```

Use the existing ORATS loader paths (`src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py`) and Massive loader (`massive_loader.py`) — do not introduce a new data source.

### 2. Label wire-up

File: `src/optionsr/strategies/strategy_005_vrp_ic_index/live_panel.py`

Add a label-source flag to whatever function currently emits the 5-day straddle proxy label. Default to existing behavior; add `label_source="iron_condor"` option that calls `simulate_iron_condor_pnl` and returns the binary `net_pnl > 0` label (or terciles if your XGBoost setup needs 3 classes — document the choice).

Remove or gate the 30% flat-path injection. With a real PnL distribution there should be no need to force flat events.

### 3. Gate runner flag

File: `scripts/strategy_005/run_lock_018_gate.py`

Add `--label-source {straddle_proxy,iron_condor}` flag (default `straddle_proxy` to preserve existing call sites). When set to `iron_condor`, threads through to the panel builder.

### 4. Two verdict records

Run both modes back-to-back on the same 23-ETF universe, same bands:
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_STRADDLE.md` — baseline replay (must reproduce #89's 0.4500 AUC / 775 triggers within noise; sanity check)
- `STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_ICONDOR.md` — iron-condor labels

If the straddle replay diverges materially from PR #89, **stop and flag** — something else moved on main.

### 5. PnL distribution memo

File: `optionsr_logs/memos/PR-VolSell-IronCondor-Sim_pnl_dist.md`

Required content:
- Per-event PnL summary stats: mean, median, std, min, max, p5, p25, p75, p95
- Win rate (% events with net_pnl > 0) — expect 70–85% for iron-condors on rich-VRP days; if outside that band, sanity-check sim
- Skip count + skip reasons table
- Histogram saved as PNG: `optionsr_logs/memos/PR-VolSell-IronCondor-Sim_pnl_hist.png`
- Per-ticker breakdown for the 3 training tickers (SPY/QQQ/IWM)

### 6. Diff memo

File: `optionsr_logs/memos/PR-VolSell-IronCondor-Sim_diff.md`

Comparison table:

| Metric | STRADDLE replay | ICONDOR | Δ | Threshold | Pass? |
|---|---:|---:|---:|---:|---|
| AUC | … | … | … | ≥0.55 | … |
| path-IC | … | … | … | ≥0.04 | … |
| DSR | … | … | … | >0.95 | now informative |
| Sharpe | … | … | … | ≥1.0 | now informative |
| Triggered count | 775 | … | … | n/a | sanity |
| Win rate | n/a | … | n/a | n/a | sim sanity |

Verdict block at top:
- **Outcome A — PASS:** AUC ≥ 0.55 AND path-IC ≥ 0.04. Vol-Sell advances toward LOCK-018 pass.
- **Outcome B — Partial:** One of {AUC ≥ 0.55, path-IC ≥ 0.04} met; the other near threshold. Still failing but with directional signal → proceed to diagnostic 4 with optimism.
- **Outcome C — Both still missing:** AUC < 0.50 or both metrics still far below threshold even with real labels. L1 feature family is genuinely wrong for Vol-Sell → escalate to diagnostic 4 (L2/regime stack) and consider whether the strategy thesis itself needs revision.

### 7. Lock manifest

Append:
```
PR-VolSell-IronCondor-Sim | LOCK-018 gate | label-engine | <commit-sha>
```

---

## Verification

- Unit tests: `tests/strategies/strategy_005/test_iron_condor_sim.py`
  - **At-expiry inside both wings:** all strikes intact, settlement between short_put_K and short_call_K → PnL = entry_credit × 100 − cost
  - **Settlement below long put:** PnL = (entry_credit − (short_put_K − long_put_K)) × 100 − cost (max loss on put side)
  - **Settlement above long call:** symmetric max loss on call side
  - **Settlement between short put and long put:** partial put-side loss, correctly computed
  - **Skip cases:** missing chain, crossed strikes, missing underlying close — each returns skip with correct reason

- Smoke: 3-ticker dry run on SPY/QQQ/IWM only before full 23-ETF gate.

- Full run: both `--label-source` modes through `scripts/strategy_005/run_lock_018_gate.py --live`. Each must complete cleanly.

---

## Commit / PR hygiene

- Commit 1: sim engine + unit tests
- Commit 2: label wire-up in live_panel + gate runner flag
- Commit 3: verdict records + memos + lock_manifest
- PR title: `feat(strategy-005): iron-condor PnL sim — diagnostic 3 of 4`
- PR body: paste the verdict block + diff table + PnL summary stats. No emoji. No Claude attribution.
- Branch: `feat/strategy-005-iron-condor-sim`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. Both verdict records committed under `optionsr_logs/decisions/`
3. Both memos (PnL dist + diff) committed under `optionsr_logs/memos/`
4. PnL histogram PNG committed
5. `lock_manifest.txt` appended
6. Unit tests pass (all 5+ scenarios)
7. Skip rate < 15% on 775 triggers
8. STRADDLE replay reproduces PR #89 numbers (AUC 0.4500 ± 0.005, 775 triggers exact)
9. ICONDOR verdict classified as Outcome A / B / C at top of diff memo

Report back with: PR URL, the filled-in diff table, the PnL summary stats, the Outcome letter, and the recommended next move.
