# OptionsRR Completion Plan v2 (AUDITED) — 2026-07-30

Supersedes the v1 draft (session scratchpad). v1 was adversarially audited by five
hostile lenses (sequencing, effort-realism, unnamed-risk, professional-practice,
TOS-fidelity) + two surface audits + a completeness critic (workflow
wf_6c3ed3c4-009), and re-based on the $10k-account risk research
(wf_f10c23a4-649). Operator rulings of 2026-07-30 are incorporated: Charter v3
COMMITTED (2551807 — ratified); live account = $10,000 at tastytrade; research
universe = ALL ORATS chain-bearing tickers; ORATS top-up + live API deferred;
full autonomy granted, LOCK-040 D6.1 preserved (numbers below are PROPOSALS the
operator ratifies by committing the corresponding config).

## Structure: two parallel tracks + an operator decision packet

The audit's central sequencing finding: the fill track has near-zero dependency
on the research track. Run them in parallel from day 1.

### TRACK A — the fill (target: first paper fill ~week 4-5)
Honest recalibration per the effort-realism audit: build ≈1-2 weeks (the driver
is NOT pure wiring — IntentBatch drops the strategy_id/tier that L2/L3 require;
async adapter bridge; sizing config; staging CLI) + 10 CLEAN shadow trading
days (irreducible ≈2 calendar weeks, restart-on-unclean) + paper time-box.

A1. Alpaca paper account + API keys — DOES NOT EXIST (no ALPACA_PAPER_* vars
    anywhere; resolver needs env/.env). Operator provisions; then run
    scripts/broker/verify_sandbox.py as the live probe (also settles XSP mleg
    acceptance empirically instead of by doctrine).
A2. LOCK-029 am-002 — the canary tier (BLOCKER fix). L1 only reads allowlisted
    ids; promote.py is the sole chartered writer and hard-refuses non-ship-rule
    manifests; the canary by design never passes. Amendment creates a bounded
    canary channel: paper-only, 1-lot cap, named expiry date, promote.py
    --canary path exempt from the ship-rule assert. Draft ready for operator
    ratification before the shadow clock starts.
A3. Driver build: run_paper_cycle.py + IntentBatch v2 (carry per-order
    strategy_id/tier — broker-internal change, avoids a LOCK-028 contract bump)
    + strategy_id -> sizing-rule config + intents staging CLI + init state.db +
    reconciliation driver + fill/TCA ledger.
A4. TCA ledger is REPORT-ONLY and venue-tagged (BLOCKER fix): Alpaca paper
    fills are simulated/optimistic; paper-venue slippage NEVER writes into
    config/costs.yaml (LOCK-005 single-source feeds every gate). costs.yaml
    updates only from live-venue fills or vendor evidence, operator-committed.
A5. Canary = SPY (mature adapter path; AlpacaAdapter HARD-REJECTS SPX/SPXW by
    inscribed routing doctrine — the v1 SPX recommendation was wrong). XSP
    canary allowed after the A1 probe passes. 2 legs before 4.
A6. risk_limits.yaml: operator ratifies the 7 required values (proposals in §Risk).
A7. Phase A-incubation (the missing stage): after the canary proves plumbing,
    the FIRST REAL strategy (a system primary — see B4) runs paper incubation
    with paper_protocol_kill wired into the reconciliation driver as an
    automated halt at n=50/n=100, a pre-registered slippage-vs-model tripwire,
    and FIXED 1-lot sizing (no P(win)-scaled sizing until a measured
    calibration curve exists — the kelly path also has a defect, §Risk).

### TRACK B — research engine + TOS breadth (parallel, weeks 1-6)
B0. Preconditions for ANY campaign adjudication (BLOCKER fix): disposition PR
    #313 (its own measurements show the current gate passes pure noise on the
    Sharpe leg; it collides with gates.py/campaign_runner edits — ratify the
    staged LOCK-027 am-001 after fixing its four content blockers, or close
    with rationale) AND confirm model knowledge cutoffs (config/
    model_knowledge_cutoffs.yaml both confirmed:false — the contamination
    probe is fail-closed inoperable). Also close-or-rebase PR #166.
B1. Phase-0 hygiene (~2 days): fail-open NaN fix in promotion/gate.py
    (verified: gate.py:215 NaN<x==False passes legs) mirrored leg-for-leg to
    gates.py boundaries; cost-tier assignment rule incl. XSP tier entry;
    credit-balance guard + notify helper (also generalize to launchd health —
    the zerodte capture has been dying silently on UW 401s since 2026-06-09);
    test-ledger isolation; scanner columns (RAF stage, channel-%,
    pivot-proximity) pulled forward — hours each, operator-visible immediately.
B2. Economics screen, DISCOVERY WINDOW ONLY (MAJOR fix: restricting to the
    discovery span keeps it from being an uncounted peek at the confirmatory
    window; recorded as a disclosed screen in the activity ledger). Population
    honesty: runs on strikes through 2026-06-24 with the 35 disclosed
    month-holes — sufficient for structure/tier/DTE economics; refreshes when
    the operator tops up. Universe: ALL chain-bearing tickers (operator ruling)
    with per-tier friction overlays.
C3. Cost fix (condor cost_bps -> CostModel) — before any condor campaign.
B3. Lake completion, realistic budgets (MAJOR fix): disk pre-flight first
    (purge/relocate the 156G local mirror; machine was 94% full), then
    iv_surface v2 at 3-6 days per clean pass (NOT "~2 days" — the v1 shallow
    run is the wrong reference class), then strikes_ext SERIALLY after its
    resume/state-machine hardening (3 audited defects) + ceiling amendment.
    Readiness precondition (no trial charge on empty columns) lands before the
    loop restarts. KILL lift = the four A1 conditions incl. credit refuel.
B4. TOS engine (the point of the fund — BLOCKER fix: v1 scheduled no
    system-primary fills at all): 337-sub-part feature builder -> meta-labeler
    on the v2 campaign path (with the pro-practice corrections: purge by label
    interval / group CPCV folds by trade_date; option-P&L win/loss as the
    meta-label for premium structures, triple-barrier for directional;
    PRE-REGISTERED trial accounting — the filtered leg is THE charged trial,
    H0 control is a reported diagnostic; both run() and _run_grid() insertion
    points) -> RE-RUN EDGE-13/14/15 through it -> best gate survivor becomes
    the Track-A incubation strategy. Encode True Momentum, Layups, RAF-fast
    (days each, verified against the squeeze_ultra PR history); the decks'
    own SHORT-SIDE MIRRORS as candidate encodings (not `<` fades — fidelity
    to the operator's systems, not LLM inverses); Monster MOMO on deck receipt.
B5. EDGE-13 retest-condition amendment (MAJOR fix): its queue entry keys on
    [monies_forecast, summaries] coverage that will never exist under the
    no-backfill ruling — rewrite (append-only) to the datasets the campaign
    actually consumes, else the flagship system stays orphaned forever.

### Later (unchanged from v1, unexamined-by-audit flagged honestly)
Validation redesign report-only with a PRE-REGISTERED shadow window and
decision tables; portfolio layer before strategy #2 (audit re-confirmed: no
allocator/correlation/book-greeks code exists; per-sleeve P&L ledger feeds
paper_protocol_kill). Phases 5-6 effort estimates are the least audited part
of this plan.

## Risk framework for the $10,000 account (PROPOSALS — operator ratifies)

Regulatory ground truth (verified, primary sources): FINRA PDT rule ELIMINATED
2026-06-04 (Notice 26-10; intraday-margin-deficit regime; tastytrade + Alpaca
adopted day one) — no $25k/3-in-5 constraint. Binding instead: $2,000 min
equity for margin; margin account REQUIRED at tastytrade for any multi-leg
spread; intraday deficits must be cured (90-day freeze otherwise).

Instrument: SPY first (tightest spreads, mature adapter path; American-style —
assignment converts to ~$74k stock in a $10k account, so no short ITM legs
near ex-div and force-close discipline), XSP after probe (cash-settled
European, zero early-assignment/pin risk, $0 index fee under 10 contracts,
Section 1256; thinner book $0.05-0.15). SPX is out at this equity (~$500 risk
blocks acceptable but uncapped fees + adapter doctrine routes it to tastytrade).

RULED 2026-07-30 — the operator rejected the conservative 1-2% profile for an
aggressive-growth account and selected AGGRESSIVE-LADDERED:
- LIVE: risk per trade = STRUCTURE MAX LOSS at 3% of net liq ($300),
  escalating to 5% ($500) after 50 fills with positive cumulative net and
  slippage inside the model; de-escalate to 2% below the HALT rung, restore on
  a new equity high. Thorp bound: P(ever -50%) ~9% at 3%, ~31% at 5% — accepted
  as the price of growth-seeking, conditional on the edge being real.
- PAPER: full 5% profile from day one (nothing at risk; exercise intended scale).
- 4-6 concurrent positions; total open risk (heat) <= 20%; buying-power
  allocation <= 60%, reserve >= 40% (BPR can expand >200% in a stress move).
- Aggression expressed through WIDER structures where possible (per-leg fees
  fixed -> a 10-wide carries ~half the friction-per-dollar-of-risk of a 5-wide).
- Staged into config/runtime/risk_limits.yaml (uncommitted — the operator's
  commit supplies the numbers per the file's own D6.1 rule): kill/halt under
  optionsr_logs/runtime/, max_position_quantity 4, max_open_orders_per_strategy
  3, max_package_quantity 2, max_order_notional $800, max_working_orders 8.
- Drawdown ladder in SLEEVE-SIGMA units (not pod-shop %): ALERT 1.0σm /
  THROTTLE 1.5σm / HALT 2.0σm / KILL 3.0σm of measured monthly sleeve P&L std
  (worked example at f=2%, 8 trades/mo: $340/$510/$680/$1,020).
- SIZING DEFECT (must fix before any live sizing): kelly_capped sizes on
  PREMIUM NOTIONAL, not max loss — quarter-Kelly on $10k yields 16 packages =
  $5,600 = 56% of equity at risk. Fixed 1-lot until the max-loss-basis sizer
  lands and a calibration curve exists.
- risk_limits.yaml (7 keys, proposed): kill_file/halt_file = absolute paths in
  optionsr_logs/runtime/; max_position_quantity 5; max_open_orders_per_strategy
  2; max_package_quantity 1; max_order_notional $500; max_working_orders_account 5.
- Friction reality at $10k (LOCK-005 v1 constants): 2-leg XSP-scale round turn
  $8-14 = 5-9% of a $150 max profit (half that when cash-settled to expiry);
  4-leg large-cap $28 = 19%. Annual drag at 50 trades/yr: 4-14% of equity by
  structure/tier. The screen (B2) prices exactly this per structure.
- What $10k CAN prove: plumbing, fill quality, discipline, cost calibration.
  What it CANNOT prove: edge significance (the kill gate's null-kill rate at
  n=50 is ~44.5% — a no-edge sleeve survives more often than not). Say so in
  every report.

## Operator decision packet (one sitting)
1. LOCK-029 am-002 canary tier (draft supplied) — gates Track A.
2. PR #313 disposition; PR #166 close-or-rebase.
3. risk_limits values + tier assignments + XSP tier entry (proposals above).
4. Alpaca paper account + keys; then verify_sandbox probe.
5. UW subscription: renew or formally retire (unload the silently-failing plists).
6. Model knowledge cutoffs: confirm or pre-authorize --cutoff.
7. EDGE-13 retest-condition amendment.
8. Push policy for main (commits currently local) + pmset wake schedule for
   the single-machine runtime; Monster MOMO deck when available.
