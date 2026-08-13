# ORATS GRID MINING + OPTIMIZER/TRADE-IDEAS SYNTHESIS (2026-08-13, ~02:15 ET)

**Operator directives (verbatim):** "spawn a team of experts and research the
backtest and validation methodology and take a look at the backtests they
have listed to perhaps inspire the loop quants. they have over 1m backtests"
· "please also spawn a teacm of experts to understand the optimizer …and
trade ideas… and find out how that can help with this project" · "this page
should help with backtest https://dashboard.orats.com/backtesting/custom"

**Method:** two workflows, nine agents, ~1.03M tokens. Wave 2: browser
capture of five grid views + full vocabulary lists, a public-docs
methodology deep-dive, two grid-pattern miners, a governance gatekeeper.
Wave 3: browser capture of Trade Ideas + the Optimizer's full data-set menu
+ TWO LIVE PREVIEW RUNS on their Custom Backtester, then mechanics /
meta-labeler / charter assessors. Raw agent returns:
`ORATS_GRID_MINING_2026-08-13_raw.jsonl`,
`ORATS_TOOLS_WAVE3_2026-08-13_raw.jsonl`; every page capture preserved under
`orats_captures_2026-08-13/`. Everything below is PROPOSAL — operator
ratifies; the SESSION-27 change/dispatch freeze binds throughout.

---

## 1. METHODOLOGY — now essentially fully documented

- **Marks:** quotes 14 min before close (3:46 PM ET — the same vendor
  snapshot our lake mirrors). Exits are checked ONCE PER DAY at those
  marks: their realized stops gap past nominal levels (same EOD honesty
  problem R1 §2.1 discloses — now with commercial company).
- **Fills:** Buy = Bid + (Ask−Bid)×slip%; Sell = Ask − (Ask−Bid)×slip%.
  Slippage ladder by leg count (EOD): 1 leg 75%, 2 legs 66%, 3 legs 56%,
  4 legs 53% (intraday quotes 55% for 3-leg — documented discrepancy).
- **Commissions:** $1.00/contract + $0.01/share documented for the custom
  engine; the curated-grid trade logs state $0.01/contract — a second
  documented discrepancy. Worthless expiry pays ENTRY-side costs only
  (flatters short premium held to expiry).
- **Overlap:** one entry per qualifying day, ≤10 concurrent. Statistics
  still treat overlapping trades as independent (no HAC) — anticonservative.
- **P-VALUE (found):** 3,000-run "modified Monte Carlo" permutation test,
  p<0.05 threshold. Present on curated strategies AND as the Optimizer's
  explicit "Permutation p-value".
- **Grid scale:** 300M+ pre-computed backtests; per-family per-symbol counts
  from the strategy dropdown: calendars 4.18M, Long Call/Put 2.37M, spreads
  1.2–2.2M, IC 1.65M, straddles 403k–942k (15 strategies). Ranking: 12
  single metrics + 3 composite algorithms with published weight formulas
  ("Best return on risk" = P&L%/day ÷ −avg(worst month, worst year,
  MaxDD)). Exit vocabulary: stops {−25,−50,−75} × targets
  {+25,+50,+75,+100,+150,+300}.
- **Still undocumented:** margin formula, dividend/assignment handling,
  permutation-null construction details, any train/test split (there is
  none in evidence), risk-free basis.

## 2. THE GOVERNANCE VERDICT ON GRID MINING (gatekeeper, worked arithmetic)

Charging the SPY/IC grid's own 1.65M-config search through
`minbtl.false_strategy_min_backtest_length` at our ship-rule SR*=1.0 demands
**24.7 years of data — more than the whole 2007–2026 lake.** Therefore: a
grid-TOP-ranked configuration can NEVER be admitted as a direct strategy
candidate under honest multiplicity. Only two shapes survive admission:
(a) **feature/conditioning derivations** (columns, not strategies — no
trial), and (b) **mechanism-first candidates** where the grid inspired a
phenomenon we test on our own prereg terms. Five-stage pipeline written
(deflation template → verbatim provenance block → four-probe collision
check incl. cemetery moratoria → landing rules (static seed vs generated
registry, both operator-gated) → freeze reminder). Full text in the raw
jsonl; lands in the loop's protocol docs on operator word.

## 3. GRID-MINED CANDIDATES (9 — full details in raw jsonl)

**No-trial feature proposals (the actionable tier):**
- **CAND-B1 slope_pctile_1y** on iv_surface (their most load-bearing
  conditioning dimension, top pairs of ALL five views; we hold
  term_slope_30_90, lack the percentile transform — parallel to the
  existing iv_pctile_1y build).
- **CAND-B2 SMA-trend-state + RSI-14** bars-derived underlying_features
  columns (four-probe verified absent repo-wide) — meta-labeler
  confirmation features per LOCK-034 D2, never triggers.
- **CAND-B3** iv_pctile_1y LOW-bucket membership as a short-premium
  confirmation feature (ORATS bucket edge 33 = PROPOSED default,
  operator sets).

**Mechanism-first edge candidates (each: mechanism + OPERATOR-SETS blanks +
provenance + deflation bill + collision check):**
- **CAND-A1** low-IVP long-dated IC with +25% early profit-take (84/100 top
  QQQ rows; recurs SPY).
- **CAND-A2** momentum-conditioned put credit spread — sell puts into
  strength (RSI-overbought dominates IWM top-100; needs CAND-B2 first).
- **CAND-A3** steep-skew + low-IVP put spread (top SPY pair 32/100; needs
  CAND-B1 first).
- **CAND-A4** moderate-IVP band short premium — the anti-extreme cell.
  **Externally corroborates our cemetery:** IVP-HIGH short premium appears
  in 0/100 IWM, 0/100 SPY, 3/100 QQQ top rows; our buried
  GEN-ivstress-pcs-01 sold exactly the >95th-percentile cell.
- **CAND-A5** exit-policy hypothesis: +25%-of-credit targets on DTE≥75
  short premium (feeds R1's P-family value menu).
- **CAND-B4** vol-floor + steep-slope long calendar — the first long-vol
  candidate (an 18/6-DTE cell tops the 4.18M calendar grid UNCONDITIONED,
  Sharpe 1.08 — structural convexity, not trigger selection;
  blocked_on_engine: no calendar sim wired).

**Demoted patterns:** Sharpe-ranked far-OTM condors (87/100 one delta
shape, no exits, 90%+ win rates — canonical unpriced-left-tail selection);
DTE-111 clustering (grid-density artifact). **Standing warnings:** the
five views are correlated, not independent replications; "Best return on
risk" structurally favors unrealized tails (its denominator is realized
in-sample pain — smallest exactly where the true tail is least
represented); ranking-direction quirk (Ascending returned worst-first
under Sharpe) noted in the capture headers.

## 4. TRADE IDEAS — two layers, opposite rulings

Mechanics: a four-channel funnel (Backtest Finder over the precomputed
grid; Curated = ORATS's own optimizer output "balancing avg profit/day
while maintaining low p-values"; My Strategies auto-scan; Option Scans),
each row a LIVE tradable structure (strikes, price, POP%, reward:risk)
joined to its backtest lineage — literally our composite-trigger →
staged-intent → route seam, productized, minus governance.
**Ruling:** the BACKTEST layer behind each row is grid-equivalent
hypothesis material (admissible under the adoption-8 protocol with the
FULL underlying search universe charged — the page is the argmax of their
ranking, not 48 independent ideas). The LIVE-SCAN layer (today's strikes/
prices/POP) is **VOID for every fund purpose** — a hand-picked-trade feed,
contrary to the charter's "operator never hand-picks trades" mission line;
its only legitimate reader is the operator-as-private-trader, outside the
fund's record.

## 5. OPTIMIZER — a production P2 meta-labeler, teaching by counterexample

Mechanics captured in full: 3-step workflow; the "Add data set" menu IS
ORATS'S OWN COMPLETED SEARCH — ~75 indicators (8 Popular, 15 Ratios, ~57
All), every one PRE-SCORED against the chosen strategy (best-of-three SMA
smoothing, avg %/day uplift, p-value, correlation) ≈ **~450 effective
trials per strategy**, displayed with zero family-wise correction. Overlay
signals gate entries via indicator-vs-own-SMA crossovers with AND/OR
composition; "Improve backtest stats" renders a 20-metric Original-vs-
Modified table ending in the permutation p-value; "Apply slippage"
honestly shrinks uplifts (TLT demo: 0.012→0.009 %/day, p 0.14→0.30).
**The tool's own numbers are the deflation counterexample to cite in P2's
prereg:** after searching the whole menu, the TLT demo's best overlay is
INSIGNIFICANT by their own test with slippage on (p=0.30) — while the
equity stats look transformative (Sharpe 0.31→0.76, MaxDD 12.79→2.68).
Reading the pre-scored menu = browsing a completed search; the six-part
admission rule (provenance → re-derive on our lake → mechanism → ~450+
trial charge → confirmation-feature-only per D2 → operator word) is the
only path from "their overlay X improved Y" to a P2 feature hypothesis.

**Feature map (their menu vs our lake):** ~1/3 ALREADY COVERED
(iv_pctile_1y, skew_30d/rr25/smile_curv, term_slope_30_90, vol_of_vol_30d,
borrow_30d, hv family…); ~1/3 DERIVABLE by arithmetic (all 15 ratios,
forward-variance algebra, rolling percentiles); ~1/3 NEEDS NEW DATA — the
entire ex-earnings (Xern) family blocks on an earnings-calendar ingest
(one operator-run mirror unlocks ~20 menu rows AND the audit's
earnings-tail gap), the ETF-relative family on ETF mapping. Their
FORECAST family (orFcst*, slopeFcst…) is NOT data to acquire — a learned
surface-state→future-vol mapping is precisely P2's job to build, not buy.
Assets WE hold that their menu lacks: dealer positioning (net_gamma_oi),
event structure, and the taught-system composites. **R1/P2 coordination
point:** their overlays implicitly EXIT when the signal deactivates
(% time-in-market halves) — indicator-conditioned exits sit exactly at
R1's S-family / P2 boundary; the ratification should assign ownership.

## 6. CUSTOM-BACKTESTER PREVIEW RUNS (X2 executed live — the wave-3 headline)

Two AI-specified runs on their EOD engine, SPY put credit spread, short
D50/long D30, 21 DTE, DAILY unconditioned entries, 2007–2026, their
slippage/commissions, ~3–4 min each:
- **Unmanaged (hold to expiry): Ann 1.73%, Sharpe 0.47, MaxDD 17.4%**
- **Managed (80% profit target): Ann 1.46%, Sharpe 0.38, MaxDD 17.44%**

**The naive 80% target made it WORSE on their engine** — with friendlier
fills than ours, on the same vendor data. Honest framing (charter
assessor): this tempers the managed-rescue prior EXACTLY where the R1
draft warns it is not a presumed rescue — but it tests ONLY the P-rule in
isolation: no Wednesday time-exit, no weekly_wires conditioning, SPY-only,
daily-overlap portfolio construction, and their daily-at-3:46 exit checks.
Legitimate uses: R1 ratification input + prereg-locked expectation-setting
before our managed runs. Never evidence in any gate or verdict.

## 7. OPERATOR MENU (top value-per-hour, all browser acts, zero trials)

1. **E2 exit-bias measurement** (~30–45 min): same spec on their 1-min
   INTRADAY engine, intraday-checked vs EOD-checked 80% target — measures
   R1 §2.1's approximation bias before you ratify it.
2. **X1/E1 signal-CSV cross-engine replication** (after E3 calibration):
   our EDGE-15 priced events through their engine — the external oracle.
3. **Earnings-calendar mirror decision** — one LOCK-048 ingest unlocks the
   Xern feature family + the audit's earnings-tail decomposition.
4. **X4 Ticker Lineage capture** for the IBIT/DDS identity rulings.
5. **X5 deflation-protocol rehearsal** on one grid row (governance drill).

## 8. STANDING PROTOCOL

Session-writable proposal to follow voluntarily pending ratification:
`EXTERNAL_SURFACE_PROTOCOL_2026-08-13.md` (five rules: operator-run
browser acts only; no external statistic is ever evidence; deflation
charge for any search-derived idea; provenance blocks mandatory;
execution-adjacent surfaces void). A six-line CLAUDE.md block is proposed
in the charter assessor's raw output for the operator to paste if ratified
(CLAUDE.md is operator-only).
