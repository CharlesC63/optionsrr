# Data-Sufficiency Audit — 2026-07-18 (adversarially hardened)

**Question:** does OptionsRR have enough data?
**Verdict: INSUFFICIENT-UNTIL-FIXED.**
**Provenance:** SESSION-15 orchestrated workflow (`wf_ed197b6e-2da`, 21 agents: 6 repo
ground-truth auditors + 6 academic-literature verifiers (Consensus/alphaXiv) → draft →
adversarial refutation → synthesis; 18/21 completed — 3 adversarial rebuttal agents hit
the structured-output retry cap; synthesis used the rebuttals that landed). Repo state:
main @ `4151514`. Independent cross-checks (payoff-transport silence, survivorship
magnitude, DSR anchors) run separately in-session on Consensus + alphaXiv.

The shortfalls are concrete and addressable. The adversarial pass moved the answer in one
important direction: **the draft's single genuine positive — "the 19-year chain leg is
usable for honest research today" — was REFUTED as stated.** The 19.47y is real, on disk,
and quality-certified, but the DSR gate does not run on 19.47y as-wired.

---

## 0. Adversarial downgrade log (what the refutation pass changed)

| Draft claim | Verdict | What survives / what was cut |
|---|---|---|
| Chain 19.47y clears 17.9y with ~1.6y slack, "PASS-at-median" | **REFUTED** | Data length HOLDS (19.47y, 12,252 tickers, audited). The *gate does not run on it*: (a) default loop is **bars-floored** — a real campaign ran an **8.61y** discovery window (hard fail); (b) even a decoupled chain-only run reserves 495d OOS+embargo (→18.12y) then loses ~1y to the `iv_pctile_1y` 252-obs warm-up → **~17.1y < 17.9y**; (c) a **second binding hurdle** — delta-1 OOS DSR>0.95 on the ~365d OOS window; (d) the 17.9y threshold itself assumes the **unmeasured** σ_trial=0.23. Slack is ≤0.22y or negative, not 1.6y. |
| Bars 10y → true-Sharpe-1.0 edge "FAILS the deflated gate" | **WEAKENED** | Length shortfall (9.99y vs 19y) is **robust and un-reconstructable** from owned data (Massive vendor floor 2016-07-05; ORATS `smv_strikes` carries no spot column; dailies/cores absent bucket-wide). But "FAILS" is **conditional**: the gate deflates on **n_study** (per-study variant count, `gates.py:473`), not a fixed N=100; at low n_study the 10y MDE is 0.53 (N=1) / 1.04 (N=10), so a Sharpe-1.0 edge is *above detection* for a tightly pre-registered anchor. Also `correl_spy_252d` is a conditioner ("never a standalone alpha trial") — it cannot fail a DSR trial; only `idio_vol_21d` and `ret_21d` are gate-facing. |
| σ_trial is UNMEASURED (the viability decider) | **HOLDS** | Fully verified. n=4 pathological trials (std 68.12; the committed SIGMA_TRIAL_BASELINE doc records n=2 → 71.53 — artifact discrepancy noted, both agree UNMEASURED); empirical `trial_sharpes`→DSR path coded (`dsr.py:46`) but **not wired** into any live gate call (`gates.py:473/565` pass no `trial_sharpes`); campaign_runner defers it to backlog E1 "behind its own LOCK." No decision/memo asserts a measured value. |
| Data QUALITY certified (PASS 34/34) | **HOLDS** | Verified: `verdicts.json` = {PASS:34}, `exceptions.parquet` = exactly 1,555 disclosed rows, greeks 0.0423% vs 0.1%, recon 0.1457% vs 0.25%, no adjustment leak. One un-conceded thinness: "IV-surface validated by MAD+correlation" is really a **2-ticker (QQQ/SPY) spot check** with SPY `iv_pctile_1y` passing at r=0.4735 (<0.5). |
| Payoff-transport gap silent in literature | **HOLDS** | Verified by adversarial Consensus + arXiv q-fin search: zero cross-sectional × signal-sorted × US single-name × defined-risk-spread return studies. Label fix: Neuhierl-Roussanov-Varneskov predicts STOCK returns (trades the underlying), not delta-hedged options — this **widens** the gap. Falsification path already staged (`LOCK-035-am-DRAFT-r5`). |
| Net-of-cost/margin survival "not demonstrated in-gate" | **WEAKENED** | **Cost-haircut leg REFUTED**: costs *are* charged in-gate, conservatively — both legs cross to the far touch (short@bid, long@ask), plus leg_cost half-spread + commissions + SEC/ORF/TAF, and every metric runs on `net_pnl`; `spread_stress.py` re-prices past full spread. **Still open**: capital-at-risk accounting absent (`pnl_pct = net_pnl/premium_notional` = return-on-**premium**, the inflated basis — verified), borrow is a placeholder wired into no sim, and *nothing has cleared the gate net-of-cost* because all v2 systems are RESEARCH with stalled panels. |
| Universe incomplete (8.6% derived; UW zero historical) | **HOLDS** (with the UW framing later superseded) | Exact on-disk counts verified: `underlying_features` 1,056 / 12,252 chain universe (=8.6%; vs its own ~23,452 bars roster ≈4.5%); config still `pending-first-derivation`; iv_surface **v2 columns** not yet derived (`--derivation-version 3` pending). **UW note — superseded by the operator ruling 2026-07-19:** UW is a *paper/live-side* source only (≈2y partial-endpoint history at best; subscription currently canceled). UW absence is therefore NOT a research-side data gap at all — the research panel never depends on it. |

## 1. The crux the draft blurred: N=100 vs n_study

- **"17.9y at N=100"** is the *programme-aggregate honesty budget* — panel length needed if
  ~100–150 clustered trials are honestly accounted across the programme.
- **The mechanical gate deflates on `n_study`** (per-study variants searched; `gates.py:473`,
  `dsr.py:53`) — single-to-low-double digits for a tightly pre-registered anchor.

Two-edged: (1) at low n_study the MDE collapses (10y: 0.53 at N=1, 1.04 at N=10; ~17y chain
clears comfortably) — a true Sharpe-1.0 edge can be above detection even on the short legs
*if* trial discipline is genuinely tight AND σ_trial ≈ 0.23; (2) if the programme runs
100–150 clustered trials while each gate call sees a handful, **the gate under-penalizes true
multiplicity.** Honest fix: an explicit n_study policy — at which point the 17.9y requirement
binds again. Both conditions currently unverified. → operator decision + R2.

## 2. The three thresholds

- **(A) Enough for the RESEARCH gate to run honestly?** QUALIFIED YES — only for a
  purpose-built, chain-only (iv_surface+strikes-bound) campaign, which is **not wired
  today** (default loop binds on bars → 2016-07 floor), and even decoupled it lands
  ~17.1y < 17.9y with the delta-1 OOS DSR hurdle on top. Startable, without margin.
- **(B) Enough to EXPECT A SURVIVOR?** NO — chain leg: median-power (~50–57%), zero slack;
  bars leg: robustly short, pass conditional on unmeasured inputs; transport: untested.
- **(C) Enough for INSTITUTIONAL-GRADE / LIVE?** NO — hard blockers: σ_trial unmeasured +
  unwired; payoff-transport unproven in-house; capital-at-risk & borrow accounting absent;
  derived-feature universe incomplete; the gate cannot see the 19y asset as-wired.

## 3. Per-dimension verdicts (post-rebuttal)

| Dimension | Verdict |
|---|---|
| Chain/IV-surface length **into the gate** | **INSUFFICIENT-AS-WIRED** |
| Bars-derived length | **INSUFFICIENT on length; "fails gate" CONDITIONAL** |
| σ_trial (viability decider) | **UNKNOWN-UNTIL-MEASURED** |
| Data QUALITY certification | **SUFFICIENT-WITH-CAVEATS** |
| Payoff-transport (delta-hedged → vertical/condor) | **INSUFFICIENT** |
| Net-of-cost & margin survival | **PARTIAL** (costs charged; capital-at-risk/borrow absent) |
| Derived-feature completeness | **INSUFFICIENT** (8.6%; am-003 resume authorized, un-run) |
| Survivorship / regime coverage | **PARTIAL** (delisted-underlier retention unverified) |

## 4. Decisive unknowns (ranked)

1. **Empirical σ_trial** on ~100–150 comparable clustered trials, reconciled to one
   frequency and WIRED into the live DSR (`gates.py:473/565` currently pass no
   `trial_sharpes`). 0.23 ⇒ viable at N≈100–150; 0.5 ⇒ DSR bar unreachable everywhere
   including 19y. Dominates all other unknowns. Publish detection power alongside the
   point DSR; decide the n_study policy.
2. **Does any edge survive the truncated vertical/condor payoff?** Literature confirmed
   silent; only an in-house backtest on TRUE spread returns settles it (LOCK-035-am-DRAFT-r5).
3. **Capital-at-risk survival** — re-base on max-loss (width − credit); add the ~2/3
   borrow-fee haircut / HTB exclusion.
4. **Delisted-underlier retention** — short-gamma convexity makes survivorship worse for
   options than equities. Unverified this pass.

## 5. Fixes (dependency-ordered)

1. Wire the empirical `trial_sharpes`→DSR path into every live gate call; log empirical
   dispersion vs the √(1/T) floor; reconcile units first (per-period vs annualized).
2. Run ≥~100 comparable clustered trials to MEASURE σ_trial; publish detection power
   (honest ~55% at 19y); set the n_study policy.
3. Decouple a chain-only research campaign from the bars floor so the 19y asset can reach
   the gate; document the ~17.1y shortfall + delta-1 OOS hurdle explicitly.
4. Backtest one anchor (Cao-Han idio-vol) end-to-end on the ORATS options panel — same
   signal, both targets: delta-hedged control AND the actual vertical/condor payoff (R5);
   require the four-metric gate on the *spread* returns.
5. Add capital-at-risk return accounting (÷ max-loss, not premium) + HTB exclusion +
   per-name borrow rate before any promotion.
6. Complete the am-003 `underlying_features` + iv_surface-v2 derivations to full universe;
   re-run the audit at full-universe on the risky checks; verify delisted-underlier
   retention (Shumway-style conventions where returns are missing).

## 6. Known limitations of this audit

- 3 of 21 agents (adversarial rebuttal slots) failed on the structured-output retry cap;
  the synthesis incorporated the rebuttals that landed. The verdict does not hinge on the
  missing three.
- Detection-power percentages (~50–57% at 19y; ~16% at 10y) and the MDE table are
  transcribed from `DATA_EDGE_DECISION_claude_consensus_2026-07-16.md` (internally
  consistent) — NOT independently re-derived here.
- Payoff-transport "silence" is a negative-existence claim from adversarial search —
  strong evidence, not proof.
- "~17.1y after warm-up" assumes a genuinely bars-free campaign is constructible given
  system-score primaries need bars — asserted, not code-verified this pass.
- The "double-counted costs" reading (far-touch + additional leg half-spread) is
  directionally conservative but the exact degree was not reconciled.
- σ_trial artifact discrepancy: SIGMA_TRIAL_BASELINE doc n=2 vs re-run n=4 — both agree
  UNMEASURED.

**Bottom line.** The data owned is a genuine asset — 19 years of quality-certified
chain/IV-surface panel across 12,252 tickers, no adjustment leak, full exception
disclosure. The programme is sufficient to begin a narrowly-scoped, honestly-labeled
chain-only research run and to keep building the substrate — insufficient to expect a
survivor, and blocked from institutional/live until σ_trial is measured and wired, the
payoff-transport is demonstrated in-house on true spread returns, and capital-at-risk
survival is shown. None of the top blockers is "buy more data" — they are *measure, wire,
and validate what is already owned.*
