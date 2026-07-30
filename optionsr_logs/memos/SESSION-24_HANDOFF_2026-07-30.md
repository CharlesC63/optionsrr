# SESSION-24 → SESSION-25 HANDOFF (2026-07-30)

**Start a fresh session with:** read this file, then `CLAUDE.md` (Charter v3
brief — it routes the rest of the reading). Everything below is verified and
PUSHED: main = `937c298`, CI 13/13 green, no unpushed work. The operator holds
a standing full-authority grant over operator/LOCK territory (LOCK-052
ratification record) — but ratifications this session each followed an explicit
in-session directive; keep that pattern.

## What is now LAW (all ratified + merged this session)

- **Charter v3** — LOCK-052 (`2551807`): 110-file governance re-basing
  (24 BINDING / 41 SPLIT / 45 HISTORICAL, Appendix A), fill-first doctrine,
  trial vacations (27 configs of the July GEN batch, gate-read subtraction),
  GEN-ivstress FAIL-PROVISIONAL + condition-gated lift. `CLAUDE.md` rewritten.
- **The gate is repaired, three amendments deep**: am-001 (#313 `a3e2966`,
  daily-HAC Sharpe leg + FAIL→UNDERPOWERED-with-PARK for <30 trade dates),
  am-003 (#316 `4c484ee`, DSR on the same daily-HAC basis), am-002 (#315
  `55c2842`, confirmatory window config-resited AND flipped 365→1095).
  Measured pure-noise SURVIVE at fund geometry: **41.5% → ~19% → ~6.5%**;
  power@SR1.5 0.42→0.83; minBTL now admits 13 configs (cliff N=14).
  NOTE: the flip is NOT retroactively clean for pre-flip hypotheses (inscribed
  in am-002); prereg h_max divergence now fails loud.
- **LOCK-029 am-002** (`a2b4e59`): the canary allowlist tier (one unexpired
  canary fund-wide, 1-lot, SPY/XSP, 2-leg defined-risk, hard expiry,
  ship-rule-exempt via promote.py --canary, plumbing-evidence quarantine).
- **LOCK-052 am-001** (`84664a6`): EDGE-13 retest re-keyed to [strikes, bars];
  strikes pause-tail + bars vendor-floor gaps registered (9 registry gaps).
- **Risk limits SET** (`8f18c12`): aggressive-laddered profile for the $10k
  account — live 3%→5% max-loss/trade on a 50-fill evidence ladder, paper 5%
  from day one, 4-6 positions, heat ≤20%, BP ≤60%; L3 caps: position 4,
  orders/strategy 3, package 2, notional $800, working 8. PDT rule is GONE
  (FINRA 26-10, eff. 2026-06-04) — no $25k day-trade constraint.

## Live operational state

- **Alpaca paper**: account PA3APD001RR1, $10,000, options level 3. Credentials
  in the gitignored repo-root `.env` (ALPACA_PAPER_API_KEY/SECRET). NEVER
  commit; a test-isolation fixture guards the resolver tests.
- **Canary BOUND** (PR #314 `305a382`): `canary-spy-vertical-01`, expires
  2026-09-15. **SHADOW DAY 1 CLEAN (2026-07-30)** — first order in fund
  history through L1→L2→L3, exit 0. Evidence:
  `optionsr_logs/runtime/shadow/2026-07-30.jsonl`. state.db at schema v2.
- **Daily shadow routine** (each trading day; 10 CLEAN days total, restart on
  unclean; then operator confirms pricing → `--route` → first fill):
  ```
  PYTHONPATH=src .venv/bin/python scripts/broker/stage_canary_intents.py \
    --strategy-id canary-spy-vertical-01 --underlying SPY \
    --expiration 2026-08-21 --right P --direction credit \
    --strikes "665,660" --limit-price 0.35
  PYTHONPATH=src .venv/bin/python scripts/broker/run_paper_cycle.py
  ```
  Clean = exit 0 + a summary line with `"clean": true`. The intent pricing
  values are SHADOW FIXTURES — operator confirms before the first --route.
- **Research loop still HARD-PAUSED**: `optionsr_logs/research/KILL` stands
  (A1 conditions). Do not touch it or the launchd job.

## The fill path (built + adversarially reviewed this session, `0e83df7`)

`promote.py --canary/--canary-retire` (sole canary writer) · AttributedIntent
(strategy_id, tier end-to-end; contracts.py untouched) · L1 enforces am-002 D2
bounds at intent time · `scripts/broker/run_paper_cycle.py` (shadow default =
adapter never constructed; --route re-checks the 1-lot cap POST-sizing;
rejected placements/any exception = unclean; exit 0 only on clean) · TCA
`arrival_quotes` (schema v2; report-only; NEVER writes costs.yaml; rows tagged
venue=alpaca_paper_sim, tier=canary) · `stage_canary_intents.py`.

## IMMEDIATE QUEUE (doctrine order; operator approved the plan)

1. **Daily shadow cycles** (above). Optional: wire a launchd job ~3:45pm ET.
2. **Phase-0 hygiene batch — NOT YET BUILT** (hours each): fail-open NaN fix
   in `src/optionsr/promotion/gate.py` (verified: NaN<x==False passes legs at
   :215 — mirror gates.py boundaries); **cost-tier assignment rule** (CostModel
   maps 9 mega-cap tickers, defaults ALL else to large_cap 2.5c; mid_cap never
   assigned, small_cap never loaded — sim_helpers.py:160-171; also XSP needs a
   tier entry); Anthropic credit-balance guard + notify helper (the 415-crash
   class; also launchd health — zerodte capture 401-dying since 06-09);
   activity/spend test-ledger isolation fixture; scanner columns (RAF stage,
   channel-%, pivot proximity — indicators exist, unwired).
3. **Economics screen (Task 1)**: DISCOVERY WINDOW ONLY (avoid the peek),
   all ORATS chain-bearing tickers (operator universe ruling), per
   structure/tier/DTE gross expectancy, LOCK-005 + ORATS 53%-width overlays.
   NO pass/fail threshold — the distribution is the deliverable.
4. **Lake completion → KILL lift**: disk pre-flight (156G local mirror, was
   94% full) → fix PR #298 whole-run abort ratchet → iv_surface v2 derivation
   (3-6 days compute; validation harness already PASSED 07-17) → strikes_ext
   resume/state-machine hardening + ceiling amendment → readiness-precondition
   code (no trial charge on empty columns). Operator side: SMV zip top-up
   (upload_orats_bulk.py), UW renew-or-retire, confirm model cutoffs
   (config/model_knowledge_cutoffs.yaml both confirmed:false — probe
   inoperable).
5. **TOS engine**: 337-sub-part feature builder (~days; mirror retired
   sleeves/A/features.py) → meta-labeler onto v2 campaign path (~week; reuse
   SleeveAMetaLabeler + CPCV compute_oos_predictions + filtered_triple_barrier;
   PRE-REGISTER trial accounting: filtered leg = THE charged trial; purge by
   label interval, fold by trade_date; option-P&L labels for premium
   structures) → **re-run EDGE-13/14/15 under the repaired gate** → best
   survivor = first real strategy into paper incubation (fixed 1-lot;
   paper_protocol_kill wired as automated halt) → encode True Momentum (H3),
   Layups (H1), RAF-fast (H1) — days each, composition; Monster MOMO
   blocked-on-source (operator deck).
6. **Portfolio layer before strategy #2** (four-probed absent: no allocator/
   correlation budget/book greeks; sizing kelly path sizes on PREMIUM NOTIONAL
   not max loss — fix before any non-1-lot sizing).

## Open operator decisions (none block the shadow clock)

PR #166 (one-line answer: recurring bars top-up cadence? yes→re-author,
no→close) · UW subscription · model cutoffs · SMV zip top-up timing · Monster
MOMO deck · am-002 D3.4 aggregation-mode coherence proposal · default-h_max
policy for sparse holds · the D4.5 gate-QUESTION redesign (survivability
direction) · v1 charter unpin ceremony · whether to git-track the 7 GEN
campaign artifacts (still untracked) · shadow automation preference.

## Key documents

`optionsr_logs/decisions/LOCK-052_charter_v3_rebasing.md` (+ Appendix A) ·
`optionsr_logs/memos/COMPLETION_PLAN_2026-07-30_v2_audited.md` (the audited
plan; risk section has the operator's ruled profile) ·
`optionsr_logs/decisions/LOCK-027_amendment_00{1,2,3}*.md` (the gate) ·
`optionsr_logs/memos/PR313_DECISION_PACKET_2026-07-30.md` (historical) ·
`~/optionsrr_tranche2_bundles/WHAT_OPTIONSRR_IS.md` (intent + §8a provenance
discipline) · retest queue: 3 entries, all correctly parked · cemetery lifts:
EDGE-01 + GEN-ivstress, both condition-gated.

## Discipline carry-forward (the things that kept this session honest)

- **Population rule (§8a)**: before using ANY number, state what population it
  describes. Every retraction in this project had correct arithmetic and an
  unchecked population.
- **Four-probe** before declaring anything absent; `grep -Hn` for positives.
- **LOCK-040 §D6.1 unchanged**: no LLM sets a number that becomes an OrderSpec
  field/sizing/risk limit/gate threshold. Derive, propose, operator ratifies
  (the risk_limits/1095 pattern: operator selects in-session, agent stages,
  operator-directed commit ratifies).
- Paper TCA never writes costs.yaml. Canary fills are plumbing evidence only.
- Workflows died twice on session limits (~9:40pm, ~4:50am ET) — resume with
  `Workflow({scriptPath, resumeFromRunId})`; clean partial worktrees/branches
  first (`git worktree list`, remove wf_* leftovers, delete stub branches).

## Session-24 commit ledger (all on origin/main)

2551807 Charter v3 · 8584658 artifact-dir hygiene · e22b55b audited plan ·
cba4519 risk ruling · 8f18c12 risk limits · a2b4e59 LOCK-029 am-002 ·
bf3c39b ledger row · e09341f CI fixes · 0e83df7 fill path · 84664a6 LOCK-052
am-001 · 305a382 canary bound (#314) · a3e2966 am-001 gate (#313) · a4b1b9d
addendum · b5d8b98 addendum · 4c484ee am-003 (#316) · 55c2842 am-002+1095
(#315) · 937c298 addendum 10.
