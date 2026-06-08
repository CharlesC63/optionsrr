# Validation-Stack False-Negative Audit — 2026-06-07

**Question:** are the three 0DTE FAIL verdicts (#110 option-structure, #112 confluence,
#113 delta-1 OOS) trustworthy, or is the backtest/forward-test/data stack producing
FALSE NEGATIVES — killing real edges via bugs, dirty data, or miscalibrated gates?

**Method:** three independent specialist audits run in parallel by the oversight layer
(Cowork), read-only against the repo + raw parquet, all computation standalone (no repo
code executed). (1) Statistical methodology & gate calibration. (2) Data hygiene across
all four minute stores. (3) Execution semantics + full mechanical replication.

---

## Headline verdict

**The code is correct, the data is clean, the execution semantics are honest — but the
gates were structurally miscalibrated in the false-negative direction.** Two of the
three FAILs survive the audit fully; one is partially a gate artifact.

| Study | Verdict on the verdict |
|---|---|
| #110 option-structure | **ROBUST FAIL at the cell level** — credit verticals lose gross even at ZERO cost; debit cells go positive only in a zero-cost fantasy and still fail every other gate. Caveat: the study-level claim is weaker than advertised — 8 Bonferroni-significant directional cells never reached Stage-B because the IC screen closed the funnel. |
| #112 confluence (0/320) | **PARTIALLY GATE-ARTIFACT** — the headline is substantially a property of the all-bars path-IC screen. 4 cells were directionally real beyond full-grid Bonferroni; 16 beyond p<0.01. None were Stage-B-adjudicated. |
| #113 delta-1 OOS | **BULLETPROOF** — reproduced bit-for-bit by independent code; failed the *binomial* (hit 50.4% vs 52.9% unconditional drift base rate — it underperformed always-long OOS); robust across every execution variant (true-stop-fill, no-stop, next-open entry). Family stays CLOSED. |

## The mechanical replication (anchor result)

Auditor 3 re-implemented loader → resampler → MomentumContinuation → Stage-A → events
→ delta-1 from raw parquet, zero repo code. Every number reproduced **exactly**: frame
counts (15m 12,986 / 5m 38,946 / 3m 64,906 / OOS 1m 724,770), MomCont@15m/OPEN/long
n=159 hit 0.616352 binom_p 0.002079, discovery Sharpe 2.1114164459 (bit-for-bit), OOS
−0.642120 / +0.009733. All 1,160 saved Stage-A CSV rows recompute (worst binomial-p
relative error 6e-13). **The engine computes what it claims to compute.**

## Finding 1 — Stage-B DSR gate is a calibrated rejection machine (CORE)

`deflated_sharpe` implementation is mathematically correct (matches Bailey–LdP to
<1e-12; σ_SR calibrates to MC at ratio 1.00). The problem is parameterization:
DSR>0.95 at trial_count=844 ⟺ per-event z ≥ 4.85 ⟺ implied family-wise error 5×10⁻⁴ —
**~100× stricter than conventional 5% FWER** (Bonferroni needs z=3.85). Required true
ann. Sharpe to pass at the n available: n=180→5.8, n=360→4.1, n=532→3.3, n=1000→2.4.
Monte Carlo: a genuinely tradeable edge (58% hit, +3 bps/event, ann SR≈3) passes with
probability **0.2% at n=180, 5.4% at n=360, 24.5% at n=532**. DSR is the only binding
metric — the "four-metric gate" is effectively a one-metric gate. The repo's own
`false_strategy_min_backtest_length` (lib/afml/minbtl.py, shipped LOCK-025) was never
wired in — the gate silently converts UNDERPOWERED into FAIL.

Also: 7–10 of the 21 triggers emit a CONSTANT edge value at fire bars → Stage-B yields
NaN path-IC/AUC → `advanced=False` unconditionally. Those families were auto-dead at
Stage-B regardless of PnL.

## Finding 2 — All-bars path-IC screen killed the bodies (highest-confidence FN mechanism)

`stage_a.py` computes path-IC over ALL in-window bars while strategies fire on
crossings (1.4–10% of bars). Simulation: a signal with PERFECT event-level correlation
but no off-event information produces all-bars IC = 0.000 ± 0.005; the actual strategy
class generates ≈ +0.004–0.006 vs the 0.04 bar (~8 noise-SDs above reach). Body count:
cells with binomial p<0.01, n≥100, killed solely by IC: **33 (study 1) + 16 (study 2)**.
Cells surviving FULL-GRID Bonferroni yet killed only by IC: **12 of 13 across both
studies.** Named victims: EmaFibStack/MIDDAY/h60 (n=952, 59.1%, p=9.4e-9, +1.9 bps),
MaLines/MIDDAY/h60 (n=946, p=1.6e-7), KdeSupportResistance/OPEN/h30 (n=180, 67.2%,
p=2.2e-6, +9.6 bps, path-IC −0.014 while its h60 sibling scored +0.045 on the SAME
events), C2-votes@3m/MIDDAY/h60 (n=1000, 57.6%, p=8.6e-7, IC 0.012). The killer value
for MomCont (0.0327) sat 0.28 standard errors below the threshold — a noise coin-flip.

## Finding 3 — Counterweights: four anti-conservative features (cut the other way)

1. **√252 per-event annualization** with 72–90 events/yr inflates |Sharpe| ~1.78×: the
   celebrated 2.11 discovery was ~1.19 honest; OOS −0.64 was honestly −0.34.
2. **Binomial tested vs 0.5** in a 0.53–0.54 drift tape: MomCont p 0.002 → **0.029**
   under the drift null; C2 8.6e-7 → 0.005. All 27 IC-killed study-2 near-misses were
   LONG. The conjunctive Stage-A gate was therefore roughly honest IN NET — one arm too
   strict, the other too loose.
3. **"Stop" exits at the breach bar's CLOSE**, capturing bounces a real stop forfeits:
   discovery cell 2.11 → **0.96** with a true stop-level fill. At 1-bar holds the stop
   is dead code entirely.
4. Scoreboard MFE uses the full hold window even when the level-exit fired earlier
   (descriptive tables only).

## Finding 4 — Data hygiene: HIGH TRUST, two bad I:SPX sessions

SPY stores: zero OHLC violations, zero zero-volume RTH bars, DST flawless (18/18
boundary sessions), resampler correct incl. half-days, no cross-session leakage, only
real-event gaps (COVID halts, 2 funeral closures). I:SPX: **2024-08-22 (second half
missing, 269 bars) and 2025-09-09 (morning missing, 208 bars)** — the ffill reindex
silently injects prior-session spot ⇒ near-zero returns for ~24 events total;
direction false-negative but magnitude ~Δpath-IC 0.007 worst case — cannot flip any
verdict. Half-days (20 sessions): CHARM/POWER windows correctly empty; ≤7.2% of MIDDAY
h60 events truncated, bias neutral. POWER window: 100% truncated at holds ≥30 and
16.7% of POWER bars are the session's last bar (fwd≡0 counted as a loss) — POWER cells
were structurally handicapped (no verdict hinged on them).

## Finding 5 — Paper-protocol kill rule kills real edges

"hit<55% OR cum net<0 at N≥30": exact binomial false-kill on a TRUE 60% edge = 28.6%
one-shot, **~51% if monitored continuously** to N=100; a true 58% edge: 37%/63%.
Replacement tested: Wilson-80% upper bound < 0.55 at N=50 → false-kill 5.7% (true 60%)
with 44.5% null-kill. ~5× fewer false kills at modest cost.

## Recommendations (→ LOCK-027 amendment + PR-Validation-Recalibration handoff)

1. Demote all-bars path-IC to a *diagnostic* for event triggers; Stage-A screen =
   cluster-robust binomial vs the **in-window drift null** + minimum economic effect
   (mean net ≥ 1 bp, t ≥ 2) + **BH-FDR q=0.10** across the grid.
2. Wire `minbtl` into Stage-B: n < minBTL ⇒ verdict **UNDERPOWERED** (not FAIL); the
   DSR>0.95 ship rule applies only at n ≥ minBTL. Fix NaN-edge auto-fail. Annualize by
   √(events/yr) (keep old column for comparability).
3. Delta-1 tables: report engine-exit AND true-stop-fill nets; gates evaluate the
   stop-fill (conservative) column.
4. I:SPX staleness guard + repair/re-ingest the 2 bad sessions + loader assertion;
   tag half-days; exclude last-bar POWER events.
5. Paper protocol: Wilson-80% UB < 0.55 evaluated at N=50 and N=100 (one-shot, not
   continuous).
6. Re-adjudicate the 12-cell familywise-significant near-miss backlog OUT-OF-SAMPLE
   (2017→2024-05, delta-1, corrected stats) — never on discovery data. Separate
   pre-registered campaign (#4).

**What does NOT change:** prereg-first, bounded grids, cemetery, FAIL-is-an-answer,
manifest accounting, the OOS quarantine discipline (#113 is the model), and the
four-metric ship rule for LIVE advancement (it simply now requires adequate n first).

*Full agent reports preserved in the session transcript; all magnitudes above are
computed, not estimated. Auditors: 3 independent agents, ~460k tokens, repo untouched.*
