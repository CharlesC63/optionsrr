# ORATS TRADER-TOOL ASSESSMENT — validation-methodology improvements, gaps, and adoptions (2026-08-13)

**Operator directive (verbatim):** "please get a team of experts and explore
ORATS trader tool on https://dashboard.orats.com/backtesting/all-backtests…
please determine how to improve our validation methodology (even use AFML?
current setup?) what gaps we have. Please explore the site and see if parts
can help with our project"

**Method:** the session drove the operator's logged-in browser through the
dashboard (Browse Backtests, Saved Backtests, Custom Backtester EOD +
intraday, Optimizer, a curated backtest detail with trade log); captured
verbatim into `ORATS_DASHBOARD_DOSSIER_2026-08-13.md`; then a four-expert
panel (AFML methodologist, R1 engine comparator, charter-fit integrator,
two-way gap auditor; wf_a76d17b2-dc4, ~177k tokens, every claim cited to
dossier or file:line) produced the analysis synthesized here. Raw returns:
`ORATS_TOOL_ASSESSMENT_2026-08-13_raw.jsonl`. All items below are PROPOSALS
— operator ratifies; zero session-set numbers.

## The organizing insight (all four lenses converged)

The ORATS dashboard runs on the SAME SMV data our lake mirrors. Therefore:
it can NEVER statistically confirm a lake result (same data twice is not
independent evidence — a category error to avoid), **but it is uniquely
valuable as an independent IMPLEMENTATION on identical data**: their EOD
backtester pointed at OUR entry signals (the "Upload signal CSV" feature)
isolates OUR engine's transformations — strike selection, fill convention,
cost application, censoring — with data differences ruled out. Our pricing
engine has NEVER been validated against any external oracle (its
correctness rests on internal review, and the audit found a real cost
double-count). This is the #1 adoption.

A second organizing fact: ORATS and we fail in OPPOSITE directions. They
have execution/portfolio realism we lack (managed exits, margin-based
returns, regime splits, earnings filters, trade-log transparency); we have
inference discipline they lack (pre-registration, monotonic trial ledger,
HAC/DSR deflation, BH-FDR, embargoed OOS, append-only cemetery,
fail-closed coverage). Their "overlapping trades ensure statistical
validity" claim is half-right: the overlap design marginalizes entry-date
luck, but their statistics then treat overlapping trades as independent —
no HAC anywhere in evidence — so every Sharpe/Sortino/p-value on their
surfaces is anticonservative BEFORE the 1.65M-backtest selection funnel.
E[max SR] over 1.65M null trials on ~19 years is roughly annual Sharpe
1.0–1.1: the top of their grid is reachable by pure noise.

## VALIDATION-METHODOLOGY IMPROVEMENTS (ranked adoptions)

1. **Signal-CSV cross-engine validation (X1/E1)** — operator-run,
   LOCK-048-clean (browser act, not research path): export EDGE-15's
   priced SPY-tier OOS events into their CSV template, configure their EOD
   engine to the ruled structure, download their per-leg trade log, diff
   per-trade. Agreement validates our pricing chain; disagreement localizes
   defects (the B4 fix's before/after gets an external check). Prereq:
   X3/E3 mark-basis + slippage-semantics calibration runs first (their
   14-min-before-close marks and "Trade % Slippage" semantics
   reverse-engineered on a handful of trades before tolerances are set).
2. **EOD-vs-intraday exit-bias measurement (E2)** — their 1-minute engine
   (Oct 2020+, covers our windows) runs the identical put-credit-vertical
   + 80%-profit-target spec twice (intraday exits vs EOD-checked exits).
   The delta IS R1 §2.1's approximation bias, measured instead of
   disclosed-unknown. Feeds the R1 ratification directly.
3. **R1 draft corrections before ratification** (engine lens): (a) the P
   family generalizes to SIGNED Exit P/L% — stop-loss AND profit-target
   (the draft wrote profit-target-only; ORATS grammar and the taught
   systems both need stops); (b) "Exit DTE Days" becomes the canonical
   T-rule form — it resolves the weekly_wires Wednesday holiday-convention
   blank by construction; (c) Max Hold Days joins T as a representable
   blank; (d) explicit non-goals list names adjustments/rolls, delta
   hedging, leg-touch re-entry as deliberately excluded v1 scope; (e) R1
   §2.1 documents the mark capture time (~15:46 ET vendor snapshot — the
   same basis ORATS cites for quote quality).
4. **Report-only diagnostics in campaign memos** (AFML lens;
   D4.5-compatible, no gate changes): bear/bull regime-split PnL
   (operator-set regime definition), Sortino, max-DD + drawdown-days,
   time-in-market, margin-normalized return. Backfillable on the frozen
   EDGE-13/15 artifacts. Rationale: single whole-window HAC Sharpe
   compresses kurtosis-68 asymmetry into one number; these show WHERE a
   FAIL lives.
5. **Uniqueness-weighted verdict diagnostics** (AFML lens; post-B3):
   average-uniqueness weights EXIST in `lib/afml/weights.py:47` but are
   consumed only by `pipeline/stitch.py:211` — never by the campaign gate.
   Same-day cross-sectional clustering (weekly_wires firing across
   correlated names in one week) is uncorrected in our per-event means.
   After B3 persists ticker labels + hold spans: report weighted vs
   unweighted mean PnL + block-bootstrap CI per memo. Answers "is the FAIL
   broad or three bad weeks" — decisive for the parked retests.
6. **CPCV prototype** (AFML lens): `lib/afml/cpcv.py` exists and
   `ship_rule.yaml`'s cpcv block is parsed only on the promote path — a
   PurgedCPCV read of the frozen artifacts is a report-only prototype that
   feeds the operator's windows-bundle ruling (the refuse-only-gate fix
   options).
7. **Mark-quality / CP-parity sanity flag** (engine+AFML): R5 gates
   liquidity but not mark QUALITY — a put-call-parity ratio filter
   (ORATS's "CP Diff / Stock Price") catches ghost/stale chains (the IBIT
   class) before they price. Proposed as an R1 fail-honest population
   bucket; thresholds operator-set.
8. **ORATS-hypothesis deflation protocol** (AFML lens; ratify BEFORE
   anyone browses their grid for ideas): any ORATS-derived candidate
   carries (a) a provenance line naming the surface it came from, (b) an
   effective-trials charge for THEIR search (grid size as n_trials in
   `minbtl.false_strategy_min_backtest_length`, `minbtl.py:83`), (c) zero
   imported statistics — full re-derivation on our lake at our costs,
   (d) operator-transcribed entry (D6.1). X5 runs the workflow once as a
   governance rehearsal on one grid row.

## GAPS IN OUR SETUP (ranked, deduplicated across lenses)

- **CRITICAL — no external-oracle validation ever performed** on the
  pricing engine (adoption 1 fixes).
- **CRITICAL — managed-exit grammar absent** (known; R1 is the fix; ORATS
  ships the whole grammar in production — independent proof the taxonomy
  is buildable and what traders need).
- **CRITICAL — refuse-only confirmatory gate** (known from the audit;
  CPCV prototype feeds the operator's fix).
- **MATERIAL — no margin/return-on-capital dimension anywhere**: sims
  price dollar PnL with no capital denominator — no return-on-margin, no
  %-of-capital sizing, no compounding. Defined-risk margin (width −
  credit) is computable from existing artifact fields → economics-screen
  overlay proposed.
- **MATERIAL — no earnings-calendar awareness in any sim**: entries fire
  through earnings prints unflagged; the loss tail cannot even be tested
  post-hoc for earnings-drivenness. Fix: per-event earnings-proximity
  flag, contingent on B3 + an operator-run earnings-calendar mirror
  (LOCK-048 bulk-mirror route).
- **MATERIAL — expiration-type (weekly/monthly) undeclared** in specs:
  the bare DTE window silently caused the ~25% calendar censoring and
  censored IS vs OOS differentially. Fix: expiration-type declaration +
  B1 population lines.
- **MATERIAL — no clustering/uniqueness correction** in verdict
  statistics (adoption 5).
- **MATERIAL — mark-basis unreconciled against any external fill record**
  (adoptions 1–2 + X3 fix); mark-quality unfiltered (adoption 7).
- **MATERIAL — AUC/path-IC not re-derivable; BH null vacuous** (audit
  B3/B5, already queued).
- **MINOR — high-vol cost-widening dead config** (`costs.yaml`
  iv_rank_adjustments applied by nothing — 2022 tails price at calm
  spreads); mark-capture-time undocumented (adoption 3e).

## WHAT WE HAVE THAT THEY LACK (the other column — why their numbers are never evidence)

Pre-registration before outcomes; monotonic trial ledger; DSR/deflation;
BH-FDR; 65-day embargoed disjoint OOS; append-only cemetery; fail-closed
coverage predicates; population/censoring accounting (post-audit);
look-ahead-free CI. Their absence on the ORATS side means: their p-values,
Sharpes, win rates, and grid rankings are NEVER imported as evidence —
vocabulary and machinery only.

## FORBIDDEN / BEWARE (unanimous)

- **Autotrade + Scan-to-trade: REJECT outright** (LOCK-029 broker
  allowlist; no conditional path).
- **Optimizer + the 1.65M grid as strategy sources: near-forbidden** —
  a HARKing channel into our trial ledger unless the deflation protocol
  (adoption 8) is ratified and followed; the Optimizer is post-hoc
  overlay search by construction.
- **Their statistics as evidence: REJECT** (anticonservative + selection).
- **Same-data confirmation: category error** — an ORATS backtest can
  never be "independent confirmation" of a lake result.
- **The signal-CSV workflow stays an operator-run browser act** — never
  scripted, never on the research path (LOCK-048).
- **Delayed-tier entitlements unverified** — the operator should confirm
  with ORATS support what the tier permits for the intraday engine and
  trade-log exports before scheduling X1/E2.
- Their AI backtest-generation and "Agent" surfaces: not part of any
  adopted workflow.

## Experiment queue (operator-run, ranked; session preps exports/analysis)

X3/E3 mark+slippage calibration → X1/E1 cross-engine FAIL replication →
E2 EOD-vs-intraday exit-bias (feeds R1 ratification) → E4 censoring-shape
probe via their width filters → X4 IBIT/DDS Ticker-Lineage evidence
capture (feeds B7) → margin-overlay + regime-split backfills on frozen
artifacts → X5 grid-seed deflation rehearsal (one candidate, governance
drill). None charges a trial; none touches the research path.

## ADDENDUM — documented methodology (fetched post-panel from orats.com/university/backtesting-methodology + docs.orats.io)

- **Pricing basis (documented):** "quotes from 14 minutes before the close"
  — chosen because closing quotes deteriorate; ~3:46 PM ET capture. This is
  the SAME snapshot our lake's SMV mirrors (skill: EOD snapshot ~3:46 PM),
  confirming engine-vs-engine comparisons share a mark basis and that R1
  §2.1's "EOD marks" should be documented as ~15:46 vendor-snapshot marks.
- **Slippage model (documented — NEW information):** "a slippage of 75% of
  bid ask width for single legs all the way to 53% for four leg spreads" —
  a LEG-COUNT-DEPENDENT %-of-width fill convention (multi-leg spreads
  assumed to fill closer to mid). Comparison: our sims currently fill at
  the full bid/ask cross (100% of width) PLUS half-spread cost again (the
  B4 double-count) ≈ 150% effective; post-B4 single-cross (100%) remains
  MORE conservative than ORATS's 53–75%. Implications: (a) the X1/E1
  cross-engine diffs now have PREDICTABLE direction and magnitude — their
  fills are 25–47% of width more favorable; (b) the B4 ruling could adopt
  a %-of-width knob (their "Trade % Slippage") with the operator setting
  the percentage — leg-count-dependence is a modeling idea the operator
  may weigh against our flat convention, informed by route-day realized
  fills (feedback seed #11's first real datapoint).
- **Overlapping trades (documented):** one trade/day when entry criteria
  met, up to 10 simultaneous — claimed to "eliminate statistical bias" of
  single-trade-at-a-time paths. The AFML critique stands: overlap without
  dependence-corrected statistics is anticonservative; the design point
  (marginalizing entry-date path luck) remains valid.
- **Return types (documented):** notional vs margin returns — confirming
  the margin-overlay gap finding.
- **P-value: NOT publicly documented anywhere** (neither University
  lessons nor the Backtest API docs define the test behind the dashboard's
  p-value column). An undefined statistical test is unverifiable —
  hardens the "never import their statistics as evidence" rule.
- University curriculum for operator reference: 301 methodology / 302
  input parameters / 303 measuring performance / 304 custom backtesting /
  305 optimizing.
