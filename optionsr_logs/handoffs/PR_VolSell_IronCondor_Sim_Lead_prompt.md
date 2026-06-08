# PR-VolSell-IronCondor-Sim — Lead-Strategy handoff

**Branch:** `feat/strategy-005-iron-condor-pnl-sim`
**Depends on:** PR-VolSell-ORATS-Load merged on `main` (need real ORATS option chains)
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-4 of N)
**Output:** Replace the 5-day short-straddle PnL proxy with a real iron-condor simulator + re-run `--live` LOCK-018 gate

---

## Objective

PR #82 (AFML Run) used a **5-day short-straddle proxy** for triple-barrier PnL labeling because the iron-condor simulator wasn't built yet. The proxy preserves sign + ordering but **understates positive theta in stable regimes** — exactly the regime Strategy 005 targets. This PR replaces the proxy with a real iron-condor PnL simulator using ORATS strike-level data, then re-runs the `--live` LOCK-018 gate.

Strategy 005 trade structure (from the card):
- **30–45 DTE iron condor** on SPY/QQQ/IWM
- **Short strikes ~20-delta** each side
- **Long wings 5 points further** out
- **Credit target = 30% of width**
- **Held 5 trading days** (matches `k_ahead=5` in the AFML training matrix)

The simulator must mark-to-market the condor daily and produce a realized PnL series the triple-barrier labeler can chew on.

---

## Deliverables

### 1. Iron-condor structure builder

`src/optionsr/strategies/strategy_005_vrp_ic_index/iron_condor.py`

```python
@dataclass(frozen=True)
class IronCondor:
    ticker: str
    entry_date: date
    expiry_date: date            # 30–45 DTE from entry
    underlying_at_entry: float
    short_call_strike: float     # ~20-delta call
    long_call_strike: float      # short_call + 5
    short_put_strike: float      # ~20-delta put
    long_put_strike: float       # short_put - 5
    credit_received: float       # net premium (positive = received)
    width: float                 # long_call - short_call (== short_put - long_put)


def build_iron_condor(
    ticker: str,
    entry_date: date,
    underlying: float,
    chain: pd.DataFrame,         # ORATS strike-level chain for that (ticker, date)
    *,
    target_dte: tuple[int, int] = (30, 45),
    target_short_delta: float = 0.20,
    wing_width: float = 5.0,
    credit_target_pct_width: float = 0.30,
) -> IronCondor | None:
    """
    Picks the closest-expiry-in-[30,45]-DTE, then for that expiry picks
    short strikes whose delta is closest to ±target_short_delta. Long wings
    are short ± wing_width. Returns None if no qualifying expiry exists
    or the credit target can't be met.
    """
```

Use ORATS `hist-eod-strikes` (per-row chain) — `callBidPrice`, `callAskPrice`, `putBidPrice`, `putAskPrice`, `delta`, `expirDate`. Per the ORATS skill: strikes endpoints return both call + put on each row.

### 2. Iron-condor PnL marker

```python
def mark_iron_condor(
    condor: IronCondor,
    chain_at_t: pd.DataFrame,
    underlying_at_t: float,
) -> float:
    """
    Returns the realized PnL of the condor (per 1 contract, no multiplier)
    at time t given the chain snapshot at t.

      pnl_t = condor.credit_received - (cost to close all 4 legs at t mid)
            = condor.credit_received
              - (short_call_mid_at_t - long_call_mid_at_t)   # call-spread debit to close
              - (short_put_mid_at_t  - long_put_mid_at_t)    # put-spread debit to close

    If expiry has passed (t >= condor.expiry_date), settle to intrinsic.
    If a leg is missing from chain_at_t, raise — do not silently zero.
    """
```

### 3. Path simulator

```python
def simulate_condor_path(
    condor: IronCondor,
    chains_by_date: dict[date, pd.DataFrame],
    underlying_by_date: dict[date, float],
    *,
    horizon_days: int = 5,
) -> pd.Series:
    """
    Returns a per-trading-day pnl series starting at entry_date+1 day,
    for `horizon_days` trading days (or until expiry, whichever sooner).
    Index = trade_date (timezone-aware UTC); values = mark-to-market PnL per contract.
    """
```

### 4. Wire into the training matrix

`src/optionsr/strategies/strategy_005_vrp_ic_index/training_matrix.py`

Replace the 5-day short-straddle proxy. New signature:

```python
def build_training_matrix(
    panel: pd.DataFrame,
    trigger: pd.Series,                        # primary-model boolean trigger
    chains_by_date: dict[date, pd.DataFrame],  # NEW — ORATS strike chains
    underlying_by_date: dict[date, float],     # NEW — close prices for the underlying
    k_ahead: int = 5,
    pt_sl: tuple[float, float] = (1.25, 1.0),
) -> TrainingMatrix:
    """
    Same return shape as before. Internally:
      - For each trigger day, build an iron condor via build_iron_condor()
      - Simulate the condor path via simulate_condor_path()
      - Feed that PnL path into the triple-barrier labeler
      - Sample weights via AFML lib (uniqueness + sigma_t scaled)
    Triggers where no condor can be built are dropped from the matrix.
    """
```

Deprecate `synthesize_straddle_paths()` — keep it for backward-compatibility in tests but emit a `DeprecationWarning`.

### 5. Wire chains into `run_lock_018_gate.py`

The `--live` branch already calls `build_feature_panel(source="orats")` (from PR-3). Now it also needs to pull strike-level chains for the training universe:

```python
chains_by_date = load_orats_chains(
    tickers=TRAINING_UNIVERSE_3,   # SPY, QQQ, IWM only
    start=args.start,
    end=args.end,
    cache_dir=Path("data/cache/orats"),
)
underlying_by_date = panel.groupby(["ticker", "trade_date"])["close"].first().unstack(0).to_dict()
```

`load_orats_chains` is a thin wrapper around the existing `load_orats_panel` infra from PR-3 — calls `orats data hist-eod-strikes --ticker ... --trade-date <range>` and caches.

### 6. Tests

`tests/strategies/test_strategy_005_iron_condor.py` (10 tests):
- `build_iron_condor` picks the right expiry given a synthetic chain spanning 25–60 DTE
- short-call delta is closest to 0.20 within the chosen expiry
- long wings are exactly `wing_width` out from short strikes
- returns `None` when no expiry falls in [30, 45]
- returns `None` when credit target can't be met
- `mark_iron_condor` computes correct PnL on a stable-tape day (positive theta decay)
- `mark_iron_condor` computes correct PnL on a vol-spike day (negative — both vertical spreads widen)
- `mark_iron_condor` settles to intrinsic at expiry
- `simulate_condor_path` returns 5 rows for a 5-day horizon
- `simulate_condor_path` truncates at expiry if expiry < horizon_days

`tests/strategies/test_strategy_005_training_matrix_v2.py` (4 tests):
- new signature accepts `chains_by_date` + `underlying_by_date`
- triggers without a buildable condor are dropped (not crashed on)
- `TrainingMatrix.y` distribution differs from the v1 straddle-proxy version (sanity: PnL series should differ)
- backward-compat: `synthesize_straddle_paths()` still importable, emits `DeprecationWarning`

### 7. Re-run `--live` verdict and write a new decision record

```bash
.venv/bin/python scripts/strategy_005/run_lock_018_gate.py --live
```

Writes `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE_IRONCONDOR.md` (new filename — the prior `_LIVE.md` stays as the straddle-proxy baseline for comparison).

Decision record must include:
- The 4-metric verdict snapshot (AUC / path-IC / DSR / post-cost Sharpe)
- **Comparison row vs the straddle-proxy verdict from PR-3** — same metrics, side-by-side
- Sample size, # triggers dropped (no buildable condor), # by ticker
- Raw `ShipMetricsReport` JSON appendix

Hash-pin the new record in `lock_manifest.txt`.

### 8. PROGRESS.md update

Append entry mirroring PR-3's structure.

---

## Path adaptations

- Strike chain cache: `data/cache/orats/strikes/` (extension of PR-3's cache layout)
- Decision record: `optionsr_logs/decisions/`
- `lock_manifest.txt`: `optionsr_logs/decisions/lock_manifest.txt` (existing 64 → 65 after this PR)

---

## Acceptance criteria

1. 4 new modules: `iron_condor.py`, updated `training_matrix.py`, updated `run_lock_018_gate.py`, helper `load_orats_chains`.
2. 14 new tests across 2 test files; all green.
3. Full `pytest tests/` green (same 5 pre-existing failures unchanged).
4. `--live` run completes end-to-end, writes `*_LIVE_IRONCONDOR.md` record.
5. New record hash-pinned; `shasum -c` verifies.
6. `PROGRESS.md` updated.
7. PR description includes the side-by-side verdict comparison (straddle-proxy vs iron-condor).
8. **`ORATS_BASE_URL` untouched.**
9. **No meta-labeler tuning in this PR.** If the iron-condor verdict differs from the straddle-proxy, log it; that's the signal — not a tuning trigger.
10. **No Claude trailers.**
11. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR-VolSell-ORATS-Load is merged.
2. Branch `feat/strategy-005-iron-condor-pnl-sim`.
3. Implement `iron_condor.py` (build + mark + simulate). Commit:
   - `strategy-005: iron-condor structure + mark + path simulator`
4. Add `load_orats_chains` helper (in `orats_loader.py` from PR-3). Commit:
   - `strategy-005: ORATS strike-chain loader with cache`
5. Rewire `training_matrix.py`. Commit:
   - `strategy-005: training matrix uses iron-condor PnL (replaces straddle proxy)`
6. Update `run_lock_018_gate.py` to pull chains in `--live`. Commit:
   - `strategy-005: --live gate pulls strike chains for condor sim`
7. Write the 14 tests. Commit:
   - `strategy-005: iron-condor + training-matrix-v2 tests`
8. Run `--live` gate. Inspect. Write decision record + hash-pin. Commit:
   - `strategy-005: --live LOCK-018 verdict on iron-condor PnL`
9. Update `PROGRESS.md`. Commit:
   - `strategy-005: PROGRESS.md — Vol-Sell PR-4 (iron-condor sim + verdict v2)`
10. Trailer check + push.
11. `gh pr create --draft --title "PR-VolSell-IronCondor-Sim: iron-condor PnL simulator + --live verdict v2"`.
12. Monitor CI. All 9 green required.
13. Report PR URL + side-by-side verdict table. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No LOCK modifications
- ORATS exclusively; `ORATS_BASE_URL` untouched
- Pre-existing formatter drift left alone
- Strike chain cache gitignored
- ORATS skill domain knowledge applies: `delta` on `hist-eod-strikes` is call-side; put delta = call_delta - 1. Pick puts whose `(call_delta - 1)` is closest to `-0.20` (i.e., call_delta ≈ 0.80).

---

## Notes on expected behavior

- **Iron-condor PnL should be LESS volatile than the straddle proxy** in stable regimes (the long wings cap tail loss). Expected: AUC and DSR move up, post-cost Sharpe more positive.
- **In vol-spike regimes, condor and straddle behave similarly** (both lose) — but the condor's max loss is bounded by `width - credit_received`.
- **If the iron-condor verdict is dramatically better than the straddle proxy**, that's the simulator working as intended — log it, don't second-guess the labeler.
- **If verdicts are similar**, that's also valuable — Strategy 005's edge is regime-dependent enough that the labeling proxy doesn't dominate.
