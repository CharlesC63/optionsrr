# OptionsRR — Independent Audit & Path-to-Profitable Plan
**Date:** 2026-05-29  ·  **Scope:** full codebase + project plan  ·  **Method:** 4-person read-only audit (2 quant, 2 dev) + lead synthesis
**Status of repo at audit:** `main @ fa5fbe4`, 0 open PRs, Strategy 005 = the entire active campaign.

---

## 1. Bottom line

The discipline is real; the conclusions built on top of it are not yet trustworthy, because **the measurement instrument is broken and the only validated strategy has no demonstrated edge.**

Three findings dominate everything else:

1. **The DSR advancement gate (`lib/afml/dsr.py`) is miscalibrated.** It returns ≈0 for *any* strategy searched over more than one trial, regardless of true skill, and only produces a non-degenerate number when `n_trials=1`. Every gate verdict that used this code is suspect.
2. **Strategy 005 has no demonstrated edge.** The faithful expiry-settled simulator returns Sharpe **−1.75**; the +1.16 that the campaign is built on comes only from an optimistic Black-Scholes-mid mark-to-market with 5 bps costs and no exit spread, on a 3-ETF universe hand-picked *after* the 23-ETF universe lost −1.89 with identical parameters, over a 2021–2026 window containing zero major vol spikes.
3. **The "autonomous hedge-fund" is ~15–20% built.** There is no execution, no risk sizing, no orchestrator, no broker connection, and no path from a backtest to a placed order. 10 of 12 strategy sleeves are empty stubs.

The proposed next step — the `n_trials=1` theory-rederive — should **not** be run. It is statistically indefensible (you cannot launder a 40-variant search into a single trial by re-citing literature after the fact), it would fail OOS anyway (p ≈ 0.08 even granting `n_trials=1`), and the gate runner can't even execute it as written (it hard-codes `N_TRIALS=40` and reads a parquet containing the *0.08/21/30* events, not the theory tuple).

What *is* genuinely valuable and worth preserving: the AFML library, the 6 signal-sleeve clients (ORATS + Unusual Whales), the regime model, the import-contract architecture, and the governance culture itself. The problem is not rigor — it's that the rigor has been pointed at the wrong layer.

---

## 2. Asset & liability ledger

| Genuinely built (keep) | Broken or absent (the gap) |
|---|---|
| AFML lib — bars, CPCV, frac-diff, importance, labels, PBO, weights (mypy-strict) | DSR gate miscalibrated (§3, CRITICAL) |
| 6 signal sleeves with real ORATS + UW client code (~3,800 LOC) | Two divergent DSR implementations that disagree |
| Regime model (HMM + LightGBM), trained, in S3, sha256-locked, `current_paper` | `ship-rule` CI check always skips → 4-metric rule never enforced in CI |
| Import-contract chain (agents→sleeves→signals→indicators→validation→data→lib), linter-enforced | Iron-condor sim is optimistic; faithful sim is −1.75 Sharpe |
| Pydantic contracts + `@stable_contract` discipline; 9 CI workflows | No execution / risk / orchestrator / broker (ib_async never imported) |
| Governance: LOCK chain, decision records, honest DOUBLE-RED | 10/12 strategy sleeves empty; `validation/` package empty |
| VRP signal is causal — no look-ahead (feature-lag audit holds) | Handoff doc contradicts the actual LOCK-024 numbers |

---

## 3. Critical findings (severity-tagged, with evidence)

| # | Sev | Finding | Evidence |
|---|---|---|---|
| F1 | **CRITICAL** | DSR hurdle is dimensionally wrong. `(1−γ)Φ⁻¹(1−1/N)+γΦ⁻¹(1−1/Ne)` is used with σ_SR≡1, then subtracted from a per-bar Sharpe (~0.1) over sr_std (~0.04). At N=40 hurdle≈2.19 → DSR≈0 for any multi-trial strategy; N=1 zeroes the hurdle. Gate is unusable as-is. | `src/optionsr/lib/afml/dsr.py:99-118` (verified by hand) |
| F2 | **CRITICAL** | Two divergent DSR implementations. Production gate uses `lib/afml/dsr.py`; the DOUBLE-RED actually ran a *different* re-implementation. They disagree by orders of magnitude. | `lib/afml/dsr.py` vs `strategies/strategy_005_vrp_ic_index/lock_018_gate.py:117` |
| F3 | **CRITICAL** | The four-metric ship rule never runs in CI — the workflow bails when `data/_features/` is absent (it always is). The primary correctness gate is theater. | `.github/workflows/ship-rule.yml` (`::warning:: ... skipping`) |
| F4 | **HIGH** | Strategy 005 edge is a sim+universe+regime artifact. Faithful sim −1.75; profitable variant uses BS-mid MTM, 5 bps, no exit spread. Same params: +1.16 on 3 ETFs, −1.89 on 23 ETFs. | `strategies/.../base_edge_sweep.py:5-8`, `iron_condor_sim.py:235-352`; `LOCK-024_decision_record.md:76-88` |
| F5 | **HIGH** | `n_trials=1` theory-rederive is p-hacking and also non-executable. Even granting it, OOS p≈0.08 (FAIL). Runner hard-codes `N_TRIALS=40`, reads 0.08/21/30 events. | `scripts/strategy_005/run_lock_018_gate_rerun.py:65`; handoff §10 |
| F6 | **HIGH** | No tail/stress test. In-sample 2021-12→2026-04 excludes Feb-2018 and Mar-2020 — the exact shocks that blow up short condors. 82% win rate masks the rare large loss. | `walk_forward.py:336`; no stress harness in repo |
| F7 | **HIGH** | Autonomous runtime ~15-20% complete. Only Regime (built) + Monitor (partial stub) exist; no Orchestrator/Hypothesis/Signal-Research/Risk/Execution, no LangGraph graph, no IBKR. | `src/optionsr/agents/` = 732 LOC; `ib_async` in deps, never imported |
| F8 | **MED** | Doc/governance drift. Handoff §3 claims LOCK-024 locked 0.10/45/close_at_50pct; the actual record locks 0.08/21/close_at_30pct. The theory tuple has never been walk-forward tested. | handoff §3 vs `LOCK-024_decision_record.md:20-24` |
| F9 | **MED** | Repo hygiene. macOS collision files (`* 2.py`, `LOCK-015 2.md`) in tracked paths — landmines for `pytest`/`git add`. Stale worktrees. Audit `.parquet` committed (not gitignored). LOCK-021 missing; 3 LOCKs absent from manifest. | `tests/strategies/strategy_005/test_lock_018_gate 2.py`, etc. |
| F10 | **MED** | `registry_guard` / `trial_manifest_guard` are honor-system commit-trailer checks — forgeable by hand, no tooling link. | `.github/workflows/registry_guard.yml`, `trial_manifest_guard.yml` |

---

## 4. Strategic diagnosis — why the current plan is backwards

The campaign has spent ~30 PRs grinding one strategy through an elaborate gate, plus months building governance scaffolding, **before establishing two prerequisites that everything depends on:**

- **Is the ruler accurate?** No. F1/F2 mean the gate has been giving readings that are at best inconsistent and at worst auto-zero. You cannot make a promote/deprecate decision with a broken instrument — including the decision to deprecate Strategy 005 "because DSR failed."
- **Does *any* edge exist to measure?** Unknown, because the sim that found the edge is the optimistic one (F4) and there's no stress test (F6).

Layering a multi-agent autonomous trading runtime on top of an unvalidated strategy measured by a broken gate is building floors 3–5 of a house whose foundation hasn't been poured. The fix is to **re-order the work: instrument → edge → machine.** The good news is that this is mostly *correcting and re-pointing* existing high-quality work, not starting over.

---

## 5. The plan

### Phase 0 — Fix the instrument (this week, ~3–5 days)
The highest-leverage work in the entire project. Until this is done, no strategy verdict means anything.
- **Fix the DSR (F1).** Estimate σ_SR as the empirical std of the trial Sharpes (or a defensible proxy), scale the hurdle by it, and add a unit test that reproduces Bailey & López de Prado (2014)'s published worked example. Delete the duplicate implementation (F2); one DSR, imported everywhere.
- **Make the gate runnable in CI (F3).** Commit small synthetic fixtures to `data/_features/` (or a `--fixture` mode) so the four-metric rule actually executes on every PR.
- **Remove the flat-path injection** that produced the meaningless DSR=1.0 / Sharpe=12.58 "LIVE" reports, so gate output is real.
- **Repo hygiene (F9):** delete `* 2` collision files, `git worktree prune`, gitignore `optionsr_logs/**/*.parquet`, reconcile the LOCK manifest, and correct the handoff doc's LOCK-024 numbers (F8).

### Phase 1 — Re-decide the edge honestly (1–2 weeks)
- **Rebuild sim realism (F4):** faithful expiry settlement, bid/ask (or mid−slippage) exits, credible 4-leg costs (commissions + per-leg half-spread, wings included). Re-baseline Strategy 005 with the corrected sim **and** corrected gate.
- **Add a stress harness (F6):** replay or synthesize a 2018/2020-style vol shock; report max drawdown and tail loss, not just Sharpe.
- **Make the call on Strategy 005.** Most-likely outcome on current evidence: deprecate (write the deprecation LOCK honestly). If you want to keep vol-sell alive, the only legitimate route is **pre-registered** parameters + a **held-out universe** + the corrected gate — no post-hoc universe selection.
- **Cheap edge triage:** before committing to any single sleeve, run the corrected gate over a few of the dormant theses (trend/`A`, mean-reversion/`MR`, the existing signal sleeves) to find where edge actually lives. One good week here is worth more than another month on 005.

### Phase 2 — MVP: one validated strategy live, with risk controls (~3–4 months, *gated on a strategy clearing the corrected gate*)
Build only after Phase 1 yields a strategy that passes an honest gate.
- Risk Agent: fractional-Kelly sizing + per-trade and portfolio caps.
- Execution Agent: `ib_async` → IBKR **paper** account, option order routing, fill handling.
- Orchestrator: deterministic event loop wiring Regime → Signal → Risk → Execution.
- Position/P&L tracking + drawdown monitor; real CUSUM/SPRT drift detection in the Monitor.
- Run on paper for a pre-committed window before any real capital.

### Phase 3 — Scale toward the 12-sleeve vision (multi-quarter to multi-year)
Each additional sleeve is a full research campaign. Treat "12 sleeves complete" as a research program with a roadmap, not an engineering sprint. Build the Hypothesis / Signal-Research agents and the Group A/C orchestration only once 2–3 sleeves are live and the MVP loop is proven.

---

## 6. This-week punch list (Phase 0)

1. Patch `lib/afml/dsr.py` σ_SR scaling + BLdP unit test.  *(unblocks every future verdict)*
2. Collapse to one DSR implementation; delete `lock_018_gate.py`'s copy.
3. Add `data/_features/` fixtures so `ship-rule.yml` runs for real.
4. Strip the flat-path injection from the live gate path.
5. Hygiene sweep: collision files, worktrees, parquet gitignore, LOCK manifest, handoff-doc number fix.
6. **Do not run the theory-rederive.**

---

## 7. The decision in front of you

This is your project and the call is yours. On the evidence, the honest path is: **fix the gate (Phase 0), then re-baseline and most likely deprecate Strategy 005 honestly (Phase 1), then build the MVP only once something passes a gate you can trust.** The alternative — proceed to the theory-rederive — buys nothing but a worse audit trail.

*Auditors: quant-methodology, quant-strategy/data, platform/code-quality, runtime/roadmap (read-only). Lead independently verified F1, F2, F3, F8.*
