# PR-Sleeve-A-Trend-MetaLabel — Lead Prompt (PRE-REGISTERED DESIGN, v2)

**Branch:** `feat/sleeve-A-trend-metalabel`
**Goal:** Test — honestly, in one low-N trial — whether the **trend regime + the historically-available signal/indicator layer** carry directional edge once expressed as **modeled option P&L** and filtered by an ML meta-labeler. The predictive *structure is discovered by the model + cross-validated feature importance*, not hand-picked.

> Everything below the line is **pre-registered**: freeze it before you look at any result. This is the now-trustworthy gate (LOCK-025). The point is a clean, data-driven, honest test — not a search.

---

## Why this campaign (M-A4 diagnosis, 2026-06-03)

M-A4 tested three **arbitrary raw indicator triggers** as side-models (`squeeze==±1`, `ready_aim_fire state==±3`, `hi_lo_pro band==±2`); all failed. The diagnosis: the failure was **design, not proven absence of edge** — (1) no meta-labeler; (2) judged on **underlying price**, never modeled option P&L (no directional sim exists — only `iron_condor_sim.py`); (3) thin signal layer; (4) no stored baseline (`cemetery.parquet` is empty).

**v2 redesign decision (operator, 2026-06-03):** deviate from catalog §3.4's literal "re-run the same three triggers." Hand-tuned triggers are arbitrary *and* are the exact things that failed. Instead: use the **simplest threshold-free theory-true primary** for *side*, and let the **meta-labeler + MDA/SFI feature importance discover the predictive structure**. The indicators become features, not the rule.

Data reality: only **S-IV (ORATS) + self-computed GEX (ORATS, `orats_gex_real.py`)** are historically available — Unusual Whales has **no history**, so S-FLOW/NETP/DP/SM are out of scope (forward-only, separate future track).

---

## PRE-REGISTERED PARAMETERS (freeze before any result)

- **Thesis (sleeve A, trend continuation, long-only this PR):** *the trend regime plus the indicator+IV+GEX feature layer carry take/pass edge on directional ETF options.* The bearish A2 mirror is a separate later trial.
- **Primary / side model (FROZEN, ZERO tuned thresholds):** `ema_fib_stack__bull_aligned == 1` ⇒ candidate long event (i.e., EMA ribbon 8>13>21>34>55>89 ascending). That is the *definition* of the up-trend regime, not a fitted rule. It only proposes candidate long events; it does not size or filter.
- **Meta-labeler (FROZEN architecture — this is where discovery happens):** XGBoost binary take/pass, modeled exactly on `src/optionsr/sleeves/S_FLOW_meta/model.py` + `config.yaml`. **Hyperparameters frozen to that config — do NOT tune them on this data (tuning = extra trials).** Feature set = **all 73 indicator sub-parts** (RAF, squeeze, hi_lo_pro, quant_pivots, etc. all enter here as features) **+ S-IV f1–f5e** **+ (H2) self-computed GEX**. **Feature importance (MDA/SFI, `lib/afml/importance.py`) computed INSIDE each CPCV fold — never on the full sample (leakage).** The importance ranking *is* the discovered thesis: report it.
- **Labels (FROZEN, AFML-locked M-A4 params):** `triple_barrier_labels(pt=1.25, sl=1.0, vert=20, vol=ewma_100)`.
- **CV (FROZEN):** `PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01)`.
- **Universe (FROZEN — no post-hoc selection, the PR #96 lesson):** all 23 pilot ETFs (`PILOT_UNIVERSE_23`).
- **Option structure (FROZEN):** debit **call vertical**, long ~0.50Δ / short ~0.30Δ, **DTE band 18–28** (the strikes data already cached for all 23 ETFs). Do not switch DTE/structure to chase a result.
- **Hypotheses = trial budget:**
  - **H0 (control, not a promotable trial):** take *every* `bull_aligned` event (no meta-labeler) → measures the raw trend-side edge = the "before."
  - **H1:** meta-labeler over **[73 indicators + S-IV]**. *No new data.*
  - **H2:** meta-labeler over **[73 indicators + S-IV + GEX]**. *Needs the GEX backfill (Task 1b).*
  - **Declared N = 2** promotable trials (H1, H2). DSR/minBTL deflate at N=2. **Do not test beyond H1/H2, do not tune, do not re-pick the primary — no iterate-until-pass.** Both fail = the honest answer; write it and stop.
- **Success (FROZEN):** H1 or H2 clears the full LOCK-025 gate OOS (AUC ≥ 0.55, path-IC ≥ 0.04 or documented exemption, DSR > 0.95 at N=2, post-cost Sharpe ≥ 1.0, **and** the minBTL history guard) **and** shows a clear lift over H0.

---

## Tasks (in order)

1. **Build the directional option sim** (`debit_vertical_sim.py`, mirror `iron_condor_sim.py`): entry from the cached `hist-eod-strikes` (`delta`, `callBidPrice/callAskPrice`, `expirDate`, `dte`), debit = `long_call_ask − short_call_bid`, hold to the triple-barrier exit, settle off the chain at exit (intrinsic at expiry), apply `config/costs.yaml` + per-leg half-spread. Unit tests with hand-computed P&L. **No new data** (reuses the strikes cache).
   - **1b (H2 only):** run `orats_gex_real.py` over the 23 ETFs to backfill GEX (gamma + open_interest pull). Bounded — same 23 tickers. H1 doesn't need it; run H1 while 1b backfills.
2. **H0 baseline:** all-`bull_aligned` events → debit-vertical sim → labels/CPCV → four-metric gate. Record the "before" numbers (the control §3.4 promised but never stored).
3. **Wire the sleeve-A meta-labeler** (reuse `pipeline/walk_forward.py` + the `S_FLOW_meta` pattern; feature selection in-fold). Run **H1 once** through the gate. Report the MDA/SFI feature importance (the discovered structure).
4. **Run H2 once** (after 1b). Two trials total; stop.
5. **Write `REPORT.md`** (H0/H1/H2 verdict matrix + lift + feature importance) + a **decision record** (`optionsr_logs/decisions/SLEEVE_A_TREND_<date>.md`, pre-registering this design + recording the outcome + §9-style next action); update `PROGRESS.md` + `MASTER_LOG.md`. Charter advancement, if it passes, is a **separate** Board-reviewed LOCK PR.

## Outcome decision tree
- **Pass (H1/H2 clears gate + beats H0):** first validated edge → follow-up LOCK PR to advance sleeve A to `current_paper`; queue MR/A2 as separate pre-registered trials.
- **Marginal:** report; do **not** retrofit; operator decides if a structure/GEX variant is worth incrementing N.
- **Fail:** honest deprecation of trend-via-indicators on this data; the "signal layer too thin without UW" finding stands → next move is the forward-UW-capture track or a different family.

## Hard constraints
- **Pre-register; N = 2; feature selection in-fold only; meta-labeler hyperparameters frozen; primary not re-picked. No iterate-until-pass** — the exact behavior LOCK-025's minBTL/DSR punish.
- Judge on **modeled option P&L**, never underlying price.
- `ib_async` only; ORATS only; do not modify `S_IV/client.py` `ORATS_BASE_URL`.
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate", not the 8-letter word.
- Reuse: `pipeline/{walk_forward,labels,ship_metrics}.py`, `lib/afml/*`, `promotion/gate.py`, `sleeves/S_FLOW_meta`, `orats_gex_real.py`. Build new only: the directional sim + the sleeve-A meta-labeler wiring.

## Done means
Branch pushed, PR opened vs `main`, 9/9 CI green, `REPORT.md` + decision record + log entries committed, awaiting operator merge. The verdict — pass or fail — plus the feature-importance ranking is the deliverable.

---
*Origin: Cowork M-A4 diagnosis + universe/data audit, 2026-06-03 (v2 redesign: threshold-free primary + model-discovered structure). Companion: `ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md`.*
