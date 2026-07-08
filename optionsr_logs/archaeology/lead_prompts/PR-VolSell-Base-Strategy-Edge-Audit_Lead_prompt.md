# PR-VolSell-Base-Strategy-Edge-Audit — Lead prompt

**Branch:** `feat/strategy-005-base-edge-audit`
**Parent:** `main` (HEAD after PR #92 iron-condor-sim merge)
**Scope:** Structural parameter sweep of the iron-condor base strategy on the 775 primary-rule-triggered days, with **no meta-labeler in the loop**. Answer one question: **does any iron-condor structural variant produce positive base-Sharpe on the VRP+IV+Term triggered subset?**

This is **diagnostic 3.5** — inserted ahead of the original diagnostic 4 (L2/regime stack) because PR #92 revealed the bottleneck is the base strategy's edge, not the meta-features. The IC sim showed 55.9% win rate on the triggered subset vs 70–85% expected for rich-VRP days. Meta-labeling cannot rescue a base strategy with no edge — it can only amplify or attenuate an edge that already exists. Diagnostic 4 (L2/regime feature stack) is now **gated on this PR finding at least one variant with positive base-Sharpe**.

If no variant clears base-Sharpe > 0 with acceptable drawdown, the VRP-IC-Index thesis itself is the issue and Vol-Sell pauses for a thesis-revision PR.

---

## Hard constraints

- **NO `Co-Authored-By: Claude`** in commits/PR body
- **NO `🤖 Generated with Claude Code`** in commits/PR body
- **Never write the 8-letter word starting with "promo"** anywhere (`.claude/hooks/ship-rule-check.sh` blocks it). Use "advancement gate" or "LOCK-018 gate"
- ORATS for options; never Polygon/ThetaData
- Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Charter immutability: this PR MUST NOT touch `feature_registry/strategy_charter/`. If you find yourself there, stop.
- No band changes. V=1.00, I=[0.20, 0.90], T=[0.90, 1.15] — locked. Two-recal ceiling already hit.
- No L1 indicator code changes. No primary-rule changes. No new data source.
- Stubs `gex_net_sign` and `oscillator_state` remain zero (out of scope).
- Pilot universe stays at 23 ETFs. Training universe stays SPY/QQQ/IWM.
- No LOCK-018 gate run in this PR — this is structural audit, not a gate verdict. The gate is run *after* a winning variant is identified, in a separate PR.
- Use the sys.path shim pattern for any new standalone script.
- AWS access: `AWS_PROFILE=optionsrr` for S3 reads.
- Do not "fix" pre-existing formatter drift on main.

---

## Sweep specification

Reuse `simulate_iron_condor_pnl` from PR #92. The sweep varies three structural knobs:

**Wing width (Δ of long strikes):** 16Δ (PR #92 default), 12Δ, 8Δ
**Target DTE:** 30 (band 25–45), 21 (band 18–28), 15 (band 12–20)
**Management style:**
- `hold_to_expiry` (PR #92 default) — settle at expiry close on underlying
- `close_at_25pct` — exit when mark-to-market PnL ≥ 25% of entry credit, else hold to expiry
- `close_at_50pct` — exit when mark-to-market PnL ≥ 50% of entry credit, else hold to expiry

3 × 3 × 3 = **27 variants**. Each variant runs on all 775 triggered events.

For the `close_at_*` management variants, mark-to-market requires intra-trade option prices. Use the ORATS daily snapshots already cached. For each trade day between entry and expiry, compute the current MTM credit (sum of bid/ask midpoints for short legs minus midpoints for long legs); fire the exit on the first day MTM ≥ threshold. If a chain is missing for an intermediate day, hold through (do not skip the event for missing intermediate chains — only skip on missing entry chain or missing settlement, same as PR #92).

---

## What to build

### 1. Sweep engine

File: `src/optionsr/strategies/strategy_005_vrp_ic_index/base_edge_sweep.py`

```python
def sweep_base_edge(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader,
    underlying_loader,
    wing_deltas: tuple[float, ...] = (0.16, 0.12, 0.08),
    target_dtes: tuple[int, ...] = (30, 21, 15),
    management_styles: tuple[str, ...] = ("hold_to_expiry", "close_at_25pct", "close_at_50pct"),
    cost_bps: float = 5.0,
) -> pd.DataFrame:
    """Returns per-variant summary stats. One row per variant.
       Columns: wing_delta, target_dte, management_style, n_events,
       n_skips, win_rate, mean_pnl, median_pnl, std_pnl, total_pnl,
       max_drawdown, base_sharpe, sortino, profit_factor.
    """
```

Internally calls `simulate_iron_condor_pnl` with the appropriate knob settings. The management styles require a thin wrapper that handles intra-trade MTM exits — keep that wrapper in the same file.

### 2. Per-event output

File: `src/optionsr/strategies/strategy_005_vrp_ic_index/base_edge_sweep.py` (same module)

Also return the per-event PnL for every variant (long-format DataFrame: variant_id, ticker, trade_date, expiry, exit_date, exit_reason, pnl_dollars, net_pnl). Save to `optionsr_logs/audits/strategy_005_base_edge_sweep_events_2026-05-26.parquet`. This lets diagnostic 4 work off the winning variant's per-event labels without re-running the sweep.

### 3. Summary parquet

Save the 27-row summary to `optionsr_logs/audits/strategy_005_base_edge_sweep_summary_2026-05-26.parquet`.

### 4. Decision record

File: `optionsr_logs/decisions/STRATEGY_005_BASE_EDGE_SWEEP_2026-05-26.md`

Mirror the structure of prior decision records. Required sections:

- Header (date, sleeve, branch, SHA, panel rows, trigger count = 775)
- Verdict line at top: **Outcome A / B / C** (defined below)
- Full 27-row summary table sorted by `base_sharpe` descending
- A second table: top-5 variants by `base_sharpe`, top-5 by `total_pnl`, top-5 by `profit_factor` (with overlap noted)
- A third table: PR #92 baseline (16Δ/30DTE/hold) as reference row; mark improvement vs baseline on every metric
- 1-paragraph interpretation tied to the outcome
- Suggested next-PR direction

### 5. Outcome classification

- **Outcome A — Profitable variant found:** At least one variant has `base_sharpe ≥ 0.5` AND `win_rate ≥ 0.65` AND `max_drawdown` within 2× the baseline. **Next-PR direction:** lock that variant as the new IC structure (LOCK-024 amendment) and proceed to diagnostic 4 (L2/regime feature stack) with the winning variant's labels.
- **Outcome B — Marginal:** At least one variant has `base_sharpe ∈ (0, 0.5)` OR `win_rate ∈ (0.60, 0.65)`. Some structural sensitivity exists but no clearly profitable variant. **Next-PR direction:** narrow sweep with tighter parameter grid around the best region, plus a separate exit-rule audit (time stops, delta-adjusted exits).
- **Outcome C — No edge anywhere:** All 27 variants have `base_sharpe ≤ 0` or `win_rate < 0.60`. **Next-PR direction:** pause the build-out, draft a thesis-revision memo. The VRP-IC-Index regime selector is not picking high-edge sell-vol days regardless of structure. Either the bands are wrong (but ceiling reached), the underlying universe is wrong (sector ETFs may not respect VRP the way SPY does), or the thesis itself needs replacement.

### 6. Memo

File: `optionsr_logs/memos/PR-VolSell-Base-Edge-Audit_summary.md`

Short 1-page summary: Outcome letter, top-3 variants table, baseline-vs-best comparison, recommended next PR. Linked from lock_manifest.

### 7. Lock manifest

Append:
```
PR-VolSell-Base-Edge-Audit | LOCK-018 gate | structural-sweep | <commit-sha>
```

---

## Verification

- Unit tests: `tests/strategies/strategy_005/test_base_edge_sweep.py`
  - **Sweep dimensionality:** sweep over a 2×2×2 mini-grid returns 8 rows with correct unique (wing_delta, target_dte, management_style) tuples
  - **Hold-to-expiry replay:** the (0.16, 30, hold_to_expiry) variant on the same 775 triggers must reproduce PR #92's iron-condor sim summary within numerical noise (sanity check)
  - **`close_at_25pct` exit:** synthetic 3-day trade where day-1 MTM = 30% of credit must exit on day 1 with PnL = 0.25 × entry_credit × 100 − cost (allow tolerance for the actual exit-threshold logic)
  - **No-data day:** if intermediate MTM data is missing for one day but available for the next, the exit fires on the next available day (not the missing one)

- Smoke: dry run with `wing_deltas=(0.16,), target_dtes=(30,), management_styles=("hold_to_expiry",)` — 1 variant, 775 events — must complete in < 2 min and match PR #92.

- Full run: 27 variants × 775 events. Expect ~5–10 min total given ORATS chain cache is warm.

---

## Commit / PR hygiene

- Commit 1: sweep engine + unit tests
- Commit 2: audit parquets + decision record + memo + lock_manifest
- PR title: `feat(strategy-005): base-strategy edge audit — diagnostic 3.5`
- PR body: paste verdict block + 27-row summary table + outcome letter. No emoji. No Claude attribution.
- Branch: `feat/strategy-005-base-edge-audit`.

---

## Done criteria

1. Branch pushed, PR opened against `main`
2. 27-row summary parquet committed under `optionsr_logs/audits/`
3. Per-event parquet (all 27 variants) committed under `optionsr_logs/audits/`
4. Decision record committed under `optionsr_logs/decisions/`
5. Summary memo committed under `optionsr_logs/memos/`
6. `lock_manifest.txt` appended
7. All 4 unit tests pass
8. Hold-to-expiry / 16Δ / 30DTE replay matches PR #92 within noise
9. Decision record carries explicit Outcome A / B / C classification at top
10. Skip rate < 15% for every variant (no variant should drop more than 15% of the 775 events)

Report back with: PR URL, top-5 variants by base_sharpe, the Outcome letter, the recommended next PR, and whether the win-rate ceiling moved above 65% for any variant.
