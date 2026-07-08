# PR-Sleeve-A-Underlying-Diagnostic — Lead Prompt (DIAGNOSTIC, not an advancement trial)

**Branch:** `feat/sleeve-A-underlying-diagnostic`
**Goal:** Decompose the Strategy-006 FAIL — is the loss in the **signal** or the **option structure**? Re-run the exact 006 primary + features + meta-labeler, but measure the signal on the **frictionless underlying** (delta-1) over the same holds, to separate the meta-labeler's demonstrated ranking skill (AUC 0.656, path-IC 0.289) from the debit-vertical's theta/spread drag.

> **This is a diagnostic, not a strategy.** It advances nothing, mutates no charter/registry, writes no LOCK, and adds **0 promotable trials** to any sleeve's N — regardless of result. The project's rule "advancement is judged on modeled option P&L, never underlying price" stands; here the underlying is used only as a *measuring instrument* to find where the 006 failure lives. Pre-register everything below before looking at any number.

---

## Why (the 006 result)

Strategy-006 H1 (`ema_fib_stack.bull_aligned` onset, meta-labeler over 94 indicator sub-parts + 7 S-IV features) produced **AUC 0.656, path-IC 0.289, win-rate 34%→53%** — real ranking skill — but the taken subset still lost post-cost as an 18–28 DTE debit call vertical (**Sharpe −0.81, DSR 0.008**), because ~5-day triple-barrier exits pay full 4-leg spread + theta. The open question: does the signal have **tradeable directional edge** that a better instrument could capture, or does the AUC ranking mask a **negative-skew payoff** (small wins, big losers) that loses on *any* instrument?

---

## PRE-REGISTERED DESIGN (freeze before results)

**Reuse verbatim (do not rebuild):** `sleeves/A/events.py` (bull_aligned onset + triple-barrier exits), `sleeves/A/features.py` (the **H1 set only: 94 indicator sub-parts + 7 S-IV features** — **no GEX**; it added nothing in 006), `sleeves/A/meta_labeler.py`, `sleeves/A/campaign.py` (PurgedCPCV 6/2/0.01 + the LOCK-025 gate). Same 1,341 onset events, 23 ETFs.

**The one change — the economic instrument:**
- Per event, the return is the **realized long underlying return** from the onset-date close to the **triple-barrier exit-date close** (delta-1; reuse the exit dates `events.py` already computes — this is the `meta_ret`-style underlying return, no option sim).
- **Meta-label = underlying win** (`underlying_return > 0`). **Re-train** the meta-labeler on this label — do **not** reuse the option-PnL-trained 006 model.
- **Costs (FROZEN):** apply a realistic ETF round-trip friction of **2 bps each way (4 bps round-trip)** so the number isn't fantasy-frictionless. Do not sweep this value.

**Two pre-registered diagnostic reads (both measurements, neither an advancement claim):**
- **(A) PRIMARY — same hold as 006:** underlying return to the triple-barrier exit. Apples-to-apples with the option result.
- **(B) HORIZON CHECK:** for the *same taken events*, the underlying return to the **full vertical barrier (vert=20 bars)** — tests whether the ~5-day pt/sl exits cut the trend short (i.e. a signal-horizon vs label-horizon mismatch). This is a different *measurement* on the same model/events, not a new strategy.

**Report for each read:** meta-labeler OOS AUC + path-IC (read A's AUC may differ from 006's option-win AUC — report both), taken-subset win rate, mean/median return, **Sharpe, DSR, skew**, and the full LOCK-025 gate metrics *for continuity only* (a "pass" here is **not** an advancement — a delta-1 ETF position isn't an options sleeve).

---

## Decision tree (diagnostic outcomes — none advance anything)

- **Underlying edge POSITIVE (read A Sharpe clearly > 0 net of 4 bps):** the 006 failure localizes to **option structure** → "right signal, wrong instrument." Next move (a *separate, freshly pre-registered* trial, new N): a cheaper/longer-DTE/single-leg option expression — or a strategic decision about trading the underlying/futures directly.
- **Underlying edge NEGATIVE even frictionless:** the meta-labeler **ranks direction (AUC > 0.55) but the payoff is negative-skew** (winners small, losers big) → the indicator-trend thesis has no tradeable edge on *any* instrument → deprecate the trend-direction family; pivot (forward-UW-capture track / different family). This is the higher-value finding if it's the answer — it tells you AUC was a mirage.
- **Read (B) materially beats (A):** the triple-barrier horizon is mismatched to the signal → a fresh pre-registered trial with horizon-matched labels.

---

## Hard constraints
- **Diagnostic only:** no LOCK, no charter/registry/feature-slot mutation, no advancement, **N unchanged** (006 stays the record). Do not present any gate "pass" as an advancement.
- **Pre-register the costs (4 bps r/t) and the two reads; do not sweep** cost or horizon values to find a positive number — that's the p-hack the gate exists to punish.
- Reuse the 006 modules; the only new code is the delta-1 return/label computation + a thin runner (`scripts/sleeve_A/run_underlying_diagnostic.py`).
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only.

## Done means
Branch pushed, PR opened vs `main`, 9/9 CI green, `optionsr_logs/sleeve_A_trend_metalabel/REPORT_underlying_diagnostic.md` written with the **signal-vs-structure verdict** + the recommended fork, a short decision-record note, `PROGRESS.md` + `MASTER_LOG.md` updated, awaiting operator merge. **The verdict — where the 006 failure lives — is the deliverable.**

---
*Origin: Cowork interpretation of the Strategy-006 FAIL (2026-06-03). Reuses the PR-Sleeve-A-Trend-MetaLabel machinery + directional-sim campaign infrastructure.*
