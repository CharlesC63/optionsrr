# OptionsRR — Robust & Profitable Plan
**Date:** 2026-05-29 · **Basis:** two full dev+quant audits + academic literature (Consensus) + a verified gate fix
**Companion docs:** `AUDIT_AND_PLAN_2026-05-29.md` (first audit), `outputs/verify_dsr2.py` (numerical proof), `DSR_FIX_DECISION_RECORD_DRAFT_2026-05-29.md` (governance draft)

---

## 0. What changed this session (done + verified)

**The keystone gate bug is fixed.** `src/optionsr/lib/afml/dsr.py::deflated_sharpe` — the canonical DSR used by `promotion/gate.py` and `pipeline/ship_metrics.py` — was computing the selection-bias hurdle without the σ_SR scale factor (implicitly σ_SR = 1). At the project's realistic per-event Sharpe (~0.1) that made the hurdle ≈ 2.19 in Sharpe units and drove DSR → 0 for **any** strategy searched over more than one trial, regardless of true skill. Fixed: the hurdle now scales by σ_SR (empirical cross-trial dispersion when supplied via the new `trial_sharpes` arg, else `sr_std`), matching Bailey & López de Prado (2014).

Verified independently (numbers reproduced by a second auditor):

| per-event SR | N | DSR (buggy) | DSR (fixed) |
|---|---|---|---|
| 0.12 (modest) | 1 | 0.997 | 0.997 |
| 0.12 | 5 | **0.000** | 0.943 |
| 0.12 | 40 | **0.000** | 0.720 |
| 0.12 | 1000 | **0.000** | 0.315 |
| 0.30 (strong) | 40 | **0.000** | **1.000** (passes) |

A strong, genuine edge now *passes* at N=40; junk still fails; deflation is smooth and monotone in N. The fixed lib matches the strategy-local gate to ~1e-3 and the closed-form PSR exactly at N=1. Six regression tests added to `tests/afml/test_dsr.py` (the key one fails loudly if σ_SR=1 ever returns).

**Status:** edits are on the working tree only. The sandbox can't write git (`.git/index.lock` permission) and your governance has the user drive commits — so this needs a feature branch + commit + a LOCK ratification (draft provided). Because this corrects the *production* gate, **any prior advancement-gate verdict computed via `promotion/gate.py` should be re-run.** The Strategy 005 DOUBLE-RED used the strategy-local gate (which was already ~correct), so the deprecation conclusion below is unaffected.

---

## 1. The diagnosis in one line

Rigor was real, but pointed at the wrong layer: an elaborate gate + one strategy, while **the gate's own math was broken** and **the strategy had no edge**. Fix the instrument → re-decide the edge → build the machine. The instrument is now mostly fixed; this plan finishes it and lays the profitable path.

---

## 2. Finish hardening the instrument (Phase 0 — ~1 week)

All items below are now specified to the file and line by the re-audit.

| Item | Location | Fix | Status |
|---|---|---|---|
| DSR σ_SR scaling | `lib/afml/dsr.py` | Scale hurdle by σ_SR | **DONE + verified** |
| Collapse duplicate DSR | `strategies/strategy_005_vrp_ic_index/lock_018_gate.py` | Delegate to lib: `dsr=deflated_sharpe(pd.Series(arr), trial_count=n); pvalue=1-dsr`; keep `DSRResult` fields from local `sr_std`. (~3 lines; won't break `tests/strategies/strategy_005/test_lock_018_gate.py`.) lib's `(raw_kurt-1)/4` is AFML-correct; lock_018's `excess/4` is slightly anti-conservative. | Pending |
| Flat-path injection | `scripts/strategy_005/run_lock_018_gate.py:262-269` and `:692-696` | Remove the 30% `flat_mask` blocks that force label=0 (the source of the bogus DSR=1.0 / Sharpe=12.58 LIVE reports); default `label_source` to `iron_condor`. | Pending |
| path-IC is mislabeled | `pipeline/ship_metrics.py:193-218` | It computes one overall Spearman, not true per-path IC — the 0.04 gate is applied to a weaker statistic. Either implement per-path IC or explicitly mark it documented/exempt until done. | Pending |
| ship-rule CI is theater | `.github/workflows/ship-rule.yml` | It skips when `data/_features/` is absent (always). Commit a minimal synthetic fixture (`data/_features/...` + `data/_labels/...`, hive-partitioned parquet, ≥30 rows) + a `scripts/fixtures/generate_ship_ci_fixture.py`, so the four-metric rule actually runs every PR. | Pending |
| Repo hygiene | repo-wide | `rm` 12 untracked macOS collision files (`* 2.py`, `* 2.md`, `* 2.parquet` in tests/scripts/optionsr_logs); `git rm --cached optionsr_logs/**/*.parquet` (16 tracked) + gitignore; investigate missing `LOCK-021`. | Pending |
| Gate hardening (literature) | new | Drop the single-strategy PBO (degenerates to ~0.5, no information) → replace with a label-permutation null; add a Harvey-Liu multiple-testing haircut and a minBTL / False-Strategy-Theorem check (both consume the trial counter); evaluate adopting the 2026 López de Prado "Sharpe Ratio Inference" standard. | Pending |

---

## 3. The profitable track — strategy (Phase 1, ~2–4 weeks, on the fixed gate)

**Deprecate Strategy 005 honestly.** It earns only in a benign 2021–2026 window on 3 liquid ETFs, loses on a broader universe with identical params, and the faithful expiry-settled sim is negative. Write the deprecation LOCK (handoff §9 Outcome C/D). Do **not** run the `n_trials=1` theory-rederive — it is p-hacking, fails OOS even if granted, and the runner can't execute it as written.

**The VRP is real but is crash-risk compensation, not free alpha** (put-writing Sharpe ~0.65; the premium pays for the left tail — Volmageddon 2018, COVID 2020). So the next candidates are chosen for *robustness and bot-fitness*, and each is tested fresh through the now-trustworthy gate with pre-registered parameters, a held-out universe, realistic fills (ORATS mid, not last-sale; full 4-leg friction), and a 2018/2020 stress replay.

Ranked candidates (from the literature re-audit):

1. **Post-earnings IV-crush (defined-risk, event-driven) — top pick.** Structural, repeatable, pre-scheduled events; ~72% of events see actual move < straddle price; ~38% average IV crush; no exotic data (ORATS covers earnings IV). *Spec:* S&P 500 mid/large caps, IV-rank > 50 and implied move > 1.1× 5-yr average actual move; short iron condor, wings ~1.5× implied move, ~7 DTE entered 1 session pre-earnings; size 1–2% NLV/event, Kelly floored at 0.25; exit at 50% max profit or 1 DTE; ≤3 concurrent, skip when VIX > 30; key risk = idiosyncratic gap (M&A/restatement). ~200 trades/yr gives enough events for the gate.
2. **VRP + systematic tail hedge (VXTH-style) + vol-targeted sizing** — the only legitimate evolution of the vol-selling research; a *new* strategy, not a rescue of 005. Long OTM SPX puts / VIX calls sized 1–2% notional + size-down as realized vol rises.
3. **VIX-futures roll-down with a contango kill-switch** — real (~3–7%/mo roll in contango ~80% of the time) but IBKR margin on short VIX futures is punishing at small scale and backwardation blow-ups are severe. Third.
4. **Dispersion (index vs single-name vol)** — real edge but too capital- and operationally-intensive for a small bot. Deprioritize.

Constraint that killed 005 and must be respected: **fill quality, not capacity, is the binding limit.** Any candidate must clear the gate net of realistic 4-leg friction.

---

## 4. The machine — live MVP (Phase 2, ~8–12 weeks, gated on a strategy passing the fixed gate)

Today the runtime is ~15–20% built: Regime agent (real) + a Monitor stub; **no** orchestrator, risk, execution, broker, order/position tracking. Build the minimal robust loop to trade **one** validated strategy on **IBKR paper**, keeping all LLM reasoning out of the execution path.

Dependency-ordered build (one engineer):

1. **`ib_async` broker adapter** (critical-path root) — TWS paper connect, quote stream, order submit/cancel. ~2–3 wk.
2. **Position ledger** — single source of truth for legs, P&L, Greeks; reconcile to IBKR. ~1 wk.
3. **PostgresSaver + bare StateGraph** — durable checkpoints first (crash safety). ~3–5 d.
4. **Risk agent (pre-trade)** — fractional-Kelly + per-trade max-loss + portfolio-heat + kill-switch. ~1 wk.
5. **Execution agent (thin, deterministic)** — approved signal → idempotent limit order keyed on `event_id`. ~2 wk.
6. **Orchestrator** — deterministic Regime→Signal→Risk→Execution loop (no LLM). ~2–3 wk.
7. **Reconciliation job** (5-min) + **CUSUM drift monitor** (finish the stub). ~1–2 wk.

**Non-negotiable risk controls before any paper trade:** (1) per-trade max-loss gate, (2) portfolio-heat cap, (3) file/env kill-switch checked every tick, (4) idempotent order handling (`event_id` persisted before submit — the #1 way to blow up on reconnect), (5) 5-minute ledger-vs-IBKR reconciliation alarm.

**Explicitly defer** until the MVP loop is proven: the Hypothesis agent, the other 11 strategy sleeves, the Group A/C research swarm, any LLM in the execution path, the full CUSUM/Page-Hinkley/SPRT trio, and Postgres HA.

---

## 5. Phased roadmap

| Phase | Goal | Effort | Exit criterion |
|---|---|---|---|
| **0 — Instrument** | Finish gate fixes (§2) | ~1 week | Gate trustworthy end-to-end; ship-rule runs in CI; LOCK ratified |
| **1 — Edge** | Deprecate 005; validate 1 new candidate (§3) on the fixed gate | ~2–4 weeks | A strategy clears all four metrics honestly (pre-registered, held-out, stressed) |
| **2 — Machine** | Live-MVP paper trading one validated strategy (§4) | ~8–12 weeks | 30+ days clean paper trading with risk controls + reconciliation |
| **3 — Scale** | Add sleeves / agents incrementally | multi-quarter | Each new sleeve clears the gate before any execution is built for it |

"Profitable" is gated on Phase 1 producing a real edge; "complete (autonomous)" is Phase 2. The full 12-sleeve vision is a multi-year research program, not a sprint — scope expectations accordingly.

---

## 6. This-week punch list

1. Branch + commit the DSR fix; open it for review; ratify the LOCK (draft provided).
2. Re-run any advancement-gate verdict that used `promotion/gate.py` (production gate) under the fixed DSR.
3. Collapse the duplicate DSR (`lock_018_gate.py` → delegate to lib).
4. Remove the flat-path injection; default to the iron-condor label source.
5. Decide path-IC: implement per-path IC or mark exempt.
6. Repo hygiene sweep (collision files, parquet gitignore, LOCK-021).
7. Write the Strategy 005 deprecation LOCK. **Do not run the theory-rederive.**

---

## Appendix A — DSR verification evidence
`outputs/verify_dsr2.py` reproduces the table in §0 standalone (loads the patched module directly; numpy/scipy only). Re-audit reproduced the same numbers independently and confirmed the fix is correct and complete.

## Appendix B — Key sources
Bailey & López de Prado, *The Deflated Sharpe Ratio* (2014). Arian et al., *Backtest Overfitting in the ML Era* (2024, CPCV superiority). Harvey & Liu, *Backtesting* (2015, multiple-testing haircut). López de Prado, *The False Strategy Theorem* / minBTL. López de Prado et al., *Sharpe Ratio Inference* (2026). Bakshi & Kapadia (2003) and Andersen et al. (2019) on the VRP as tail-risk compensation. Augustin et al., *Volmageddon* (2021). CBOE VXTH methodology.
