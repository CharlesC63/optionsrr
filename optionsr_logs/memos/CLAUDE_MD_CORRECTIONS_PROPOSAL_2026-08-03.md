# CLAUDE.md Staleness Corrections — PROPOSAL (2026-08-03)

**Status:** proposal memo for the operator. CLAUDE.md is operator-only
(LOCK-040 am-003); no session may edit it. This memo discharges follow-up
item 7 of `optionsr_logs/memos/PAPER_FILL_GAP_MAP_2026-07-31.md:82`
("Propose CLAUDE.md staleness corrections for the operator ... a proposal
memo, not an edit"). Every correction below targets the **WHAT EXISTS**
section only — the section that "describes reality, it binds nothing" and
already instructs re-verification. Nothing here touches the binding
sections. Each item gives the current text verbatim, paste-ready
replacement text, and evidence.

---

## C1 — The execution seam (the load-bearing staleness)

**Current text (CLAUDE.md, Broker stack bullet):**
> **The execution seam does not exist:** nothing writes intents,
> `strategy_allowlist.yaml` is empty, `risk_limits.yaml` is a null
> scaffold. Zero orders have ever been placed, paper or live.

All three positive claims are false as of 2026-07-30; only the last
sentence remains true. Evidence:

- Seam is code-complete end-to-end: `scripts/broker/run_paper_cycle.py`
  allowlist → `FileStrategyLoader` → L1 `IntentNode` (`:431-437`) → L2
  `SizingNode` → L3 `RiskNode` → `_route_order` → `adapter.place_order`
  (`:225`) → `ReconciliationWriter`. Shadow mode structurally cannot route
  (`:588-589` — "NOTHING routes in shadow mode"; adapter never constructed
  outside route mode, `:466-468`). Source: gap map §seam, lines 18-19.
- The allowlist is NOT empty and NOT at the path CLAUDE.md implies:
  `config/runtime/strategy_allowlist.yaml` (not `config/`) carries one
  `canary:` entry — `canary-spy-vertical-01`, 1-lot, `[SPY]`,
  `[vertical]`, `expires: "2026-09-15"` (VOID after — the promote.py
  ceremony repeats if the window is missed). Bound by operator
  squash-merge PR #314, commit `305a382`, GPG-signed (LOCK-029 am-002
  D3.2 complete).
- `config/runtime/risk_limits.yaml` is NOT a null scaffold: operator
  committed L3 limits at `8f18c12`/`165e28d` (`max_position_quantity: 4`,
  `max_package_quantity: 2`, `max_order_notional: 800`,
  `per_trade_max_loss` enabled; greeks/VaR/heat/BP staged-disabled by
  design).
- Intents ARE written daily: `scripts/broker/stage_canary_intents.py` via
  launchd `com.optionsrr.paper-shadow-cycle` (Mon-Fri 15:45), files under
  `optionsr_logs/runtime/strategies/canary-spy-vertical-01/intents/`
  since 2026-07-30.

**Proposed replacement text:**
> **The execution seam EXISTS end-to-end but has never routed:** the
> allowlist (`config/runtime/strategy_allowlist.yaml`) carries exactly one
> `canary:` entry (`canary-spy-vertical-01`, expires 2026-09-15, VOID
> after); `config/runtime/risk_limits.yaml` carries operator-committed L3
> limits; intents are staged daily by the paper-shadow launchd cycle
> (Mon-Fri 15:45). Shadow mode structurally cannot route
> (`run_paper_cycle.py`). Zero orders have ever been placed, paper or
> live; the fill waits on the operator's clean-shadow-day bar plus the
> operator-run `--route` invocation (`scripts/broker/**` is operator
> authority, LOCK-029 D5).

## C2 — Encoded operator systems count

**Current text (Research engine bullet):**
> 3 of ~7 operator systems encoded as composite-score primaries
> (`squeeze_ultra`, `raf_full`, `weekly_wires` — ...)

**Reality:** 6 of 7 encoded, merged, and hash-pinned in
`optionsr_logs/decisions/lock_manifest.txt` (161/161 entries verify):
`squeeze_ultra` (H3), `raf_full` (H2), `weekly_wires` (H2),
`true_momentum` (H3, 2026-08-01), `monster_momo` (H1, 2026-08-02),
`tenx` (H2, 2026-08-02, RULING 2). Roster registered at
`src/optionsr/sleeves/registry.py:161-166`. Remaining: `layup` (awaiting
the operator's EOD-encoding-scope ruling).

**Proposed replacement:** update the count to "6 of ~7" and the list
accordingly; the LOCK-034 D2 doctrine sentence is unchanged and correct.

## C3 — iv_surface v2 status

**Current text (Data lake bullet, "Not done"):**
> `iv_surface` **v2** alpha columns (underived)

**Reality:** v2 (derivation_version 3) validation PASSED 2026-07-17
(`optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json`,
`passed: true`); full-window publish is RESUMED and in flight (4,989 of
12,252 tickers staged as of 2026-08-03 20:20 ET; 413,695 ticker-months in
the coverage manifest, reconciled clean). The
`orats-iv-surface-v2-underived` gap in `config/data_coverage.yaml` stays
OPEN until the run completes and its C-4 evidence PR re-stamps the
dataset (per the runbook,
`optionsr_logs/memos/IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md` §4).

**Proposed replacement:** "iv_surface v2 alpha columns (publish in
flight, ~40% as of 2026-08-03; gap closes only via the C-4 evidence PR)".

## C4 — Condor cost defect (RESOLVED — the clause is doubly stale)

**Current text (Research engine bullet):**
> iron-condor cost path has a known 37–220× understatement defect — fix
> before any condor campaign

**Reality:** the production fix landed 2026-07-30 at `ccc381f`
("fix(sim): iron-condor charges the chartered per-leg CostModel schedule
(LOCK-052 D5 #2)") — four `CostModel.leg_cost` charges at crossed fills,
sells at bids / buys at asks, sum-of-legs, no package discount, zero
`cost_bps` remaining on the condor path. This session added the missing
RUNNER-seam pin test + retired the economics_screen stale caveat at
`46067ea` (failing-first proven against `ccc381f~1`: proxy $0.051 vs
schedule $7.95 on the fixture, ~156×; dual adversarial MERGE; full suite
5,330 passed / 0 failed in the reviewer's clean worktree).

**Proposed replacement text:**
> iron-condor cost path fixed 2026-07-30 (`ccc381f`, per-leg
> CostModel.from_yaml() schedule; runner-seam pin `46067ea`). Condor
> Sharpe/DSR artifacts priced BEFORE 2026-07-30 (e.g.
> `strategy_005_iron_condor_pnl_2026-05-26.parquet`) remain void as
> ranking inputs.

**Consequence for the operator:** the "fix before any condor campaign"
precondition is SATISFIED — the two parked condor edges
(GEN-termslope-calm-condor-01, GEN-ivrankhigh-condor-01) are no longer
code-blocked; they remain gated only on the KILL lift + retest re-arm.
The GEN-termslope vacation row in `config/generated_multiplicity.yaml:78`
stays as-is (append-only record, LOCK-011/036).

## C5 — Verification stamp

Header "(verified 2026-07-29 — re-verify before relying...)" → re-stamp
to the date the operator applies these corrections.

---

*Sources: PAPER_FILL_GAP_MAP_2026-07-31.md (five-scout synthesis);
2026-08-03 six-probe status sweep + repair session (PROGRESS.md SESSION-26
addenda 13-15); reconcile log
`data/cache/iv_surface_v2_reconcile_20260803.log`. All `path:line`
citations verified against the working tree on their stated dates.*
