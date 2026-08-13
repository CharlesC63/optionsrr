# B4 BEFORE/AFTER MEASUREMENT — the mid-fill convention, measured (2026-08-13)

**Task:** R1 stage B4 (SESSION-27 add.18 B-queue; audit finding: sims filled
sells at BID / buys at ASK — the full spread crossed — AND charged
`CostModel.leg_cost`, which already includes `half_spread_dollars`, per leg:
the spread was paid ~1.5x). B4 converts all seven Sleeve-A sims to the
convention `config/costs.yaml` documents: **every leg fills at its own bid/ask
MID; `leg_cost` (fees + half-spread) is charged on top.** This memo is the
measured before/after for the PR record.

**How measured (not inferred):** one harness
(`b4_measurement/harness.py`) ran the seven sims over IDENTICAL hand-built
fixture frames twice —

- BEFORE: `PYTHONPATH=<main>/src`, main @ `e92ffdb` (docs-only ahead of the
  branch fork point `6b7f095`; sims byte-identical to it) → `before.json`
- AFTER: `PYTHONPATH=<worktree>/src`, `r1/b4-mid-fill-convention` @ `ae5ce32`
  → `after.json`

Both runs used `CostModel.from_yaml()` against byte-identical
`config/costs.yaml` (sha256 `3cd35a87…f379` in both trees). Raw JSONs +
harness + assembler preserved in `b4_measurement/`.

**POPULATION (the cardinal rule):** every number below describes HAND-BUILT
FIXTURE FRAMES chosen to exercise the convention arithmetic and its edge
cases — the smoke-test five-strike chain plus targeted mutations. Nothing
here estimates how OFTEN each case occurs in the lake. Lake-population
effects (how many real events shift priced→skip, and the aggregate P&L
delta) surface only when campaigns re-run — the first will be the ruled
EDGE-13/15 managed re-runs post-R1.

---

## 1. Priced-in-both scenarios (per-event deltas, 1 contract)

| scenario | entry pre | entry post | Δ entry | cost pre $ | cost post $ | Δ cost $ | net pre $ | net post $ | Δ net $ | note |
|---|---|---|---|---|---|---|---|---|---|---|
| call_credit_vertical_maxloss_S120 | 1.45 | 1.625 | +0.1750 | 4.0400 | 4.0403 | +0.0003 | -359.04 | -341.54 | +17.50 |  |
| call_credit_vertical_otm_S100 | 1.45 | 1.625 | +0.1750 | 4.0400 | 4.0403 | +0.0003 | 140.96 | 158.46 | +17.50 |  |
| debit_vertical_exit_mtm | 2.20 | 2.00 | -0.2000 | 8.0916 | 8.0923 | +0.0007 | 51.91 | 101.91 | +50.00 |  |
| debit_vertical_hold_itm_S110 | 2.20 | 2.00 | -0.2000 | 4.0400 | 4.0403 | +0.0003 | 275.96 | 295.96 | +20.00 |  |
| debit_vertical_hold_otm_S95 | 2.20 | 2.00 | -0.2000 | 4.0400 | 4.0403 | +0.0003 | -224.04 | -204.04 | +20.00 |  |
| iron_condor_call_breach_S120 | 1.63 | 1.835 | +0.2050 | 7.1930 | 7.2033 | +0.0103 | -344.19 | -323.70 | +20.49 |  |
| iron_condor_inside_S100 | 1.63 | 1.835 | +0.2050 | 7.1930 | 7.2033 | +0.0103 | 155.81 | 176.30 | +20.49 |  |
| iron_condor_put_breach_S85 | 1.63 | 1.835 | +0.2050 | 7.1930 | 7.2033 | +0.0103 | -344.19 | -323.70 | +20.49 |  |
| long_call_itm_S120 | 3.00 | 2.90 | -0.1000 | 1.9900 | 1.9900 | +0.0000 | 1198.01 | 1208.01 | +10.00 |  |
| long_call_otm_S100 | 3.00 | 2.90 | -0.1000 | 1.9900 | 1.9900 | +0.0000 | -301.99 | -291.99 | +10.00 |  |
| long_put_itm_S80 | 0.34 | 0.32 | -0.0200 | 1.6800 | 1.6600 | -0.0200 | 1464.32 | 1466.34 | +2.02 |  |
| long_put_otm_S100 | 0.34 | 0.32 | -0.0200 | 1.6800 | 1.6600 | -0.0200 | -35.68 | -33.66 | +2.02 |  |
| put_credit_vertical_maxgain_S100 | 0.18 | 0.21 | +0.0300 | 3.1530 | 3.1631 | +0.0101 | 14.85 | 17.84 | +2.99 |  |
| put_credit_vertical_maxloss_S85 | 0.18 | 0.21 | +0.0300 | 3.1530 | 3.1631 | +0.0101 | -485.15 | -482.16 | +2.99 |  |
| put_debit_vertical_maxgain_S80 | 0.24 | 0.21 | -0.0300 | 3.1725 | 3.1625 | -0.0100 | 472.83 | 475.84 | +3.01 |  |
| put_debit_vertical_maxloss_S100 | 0.24 | 0.21 | -0.0300 | 3.1725 | 3.1625 | -0.0100 | -27.17 | -24.16 | +3.01 |  |
| EDGE_dv_exit_one_sided | 2.20 | 2.00 | -0.2000 | 8.0916 | 4.0403 | -4.0514 | 51.91 | 195.96 | +144.05 | settle mtm_chain→intrinsic_exit |

**Delta arithmetic verifies exactly.** In every priced scenario the entry
delta equals the sum of the entered legs' quoted half-spreads, signed by
structure (credits richer, debits cheaper): CCV +0.175 = 0.100(K105) +
0.075(K110); condor +0.205 = 0.020(P95) + 0.100(C105) + 0.010(P90) +
0.075(C110); PCV +0.03 = 0.020(P95) + 0.010(P90); DV −0.20 = 0.100(C100) +
0.100(C105); LC −0.10; LP −0.02; PDV −0.03. That is the un-double-counted
half-spread — `leg_cost` still charges the CONFIG half-spread on top, once,
as documented. Net P&L per event improves by (|Δ entry| × 100) ∓ Δ cost in
EVERY scenario, gain and loss branches symmetrically — the convention change
shifts the level, not the shape.

**Δ cost is basis-points noise, not the fix.** Only the price-dependent
cost components move (SEC §31 notional fee on sells, the commission cap):
≤ $0.0103 across all scenarios. The economic fix is in the fill price, by
design.

**The exit crossing too:** `debit_vertical_exit_mtm` gains +$50.00 =
+$20.00 entry (debit 2.20→2.00) + $30.00 exit (mtm value clip(long−short):
bid/ask 7.00−4.20 = 2.80 → mids 7.15−4.05 = 3.10). This is the seam R1's
managed exits will price through.

## 2. Population / taxonomy shifts (the edge battery)

| scenario | transition | detail |
|---|---|---|
| EDGE_pcv_zero_ask_long_wing | PRICED → SKIP | pre-B4 `_require_quote` allows 0: the long put wing priced as FREE, credit 0.30, net +$26.97 fantasy; B4 skips `missing_quote_side` |
| EDGE_ic_zero_ask_put_wing | PRICED → SKIP | same defect in the condor's own validation (`v < 0` allowed 0): wing free, credit 1.75, net +$167.93 fantasy; B4 skips `missing_quote_side` |
| EDGE_pcv_crossed_short_leg | PRICED → SKIP | pre-B4 sold at the crossed 0.40 bid (ask 0.30), net +$24.75; B4 skips `crossed_quote` |
| EDGE_lc_negative_ask | SKIP → SKIP | reason label only: `missing_quote` → `missing_quote_side` |
| EDGE_dv_exit_one_sided | PRICED → PRICED | exit chain missing the short leg's bid: pre-B4 marked `mtm_chain` off long-bid/short-ask; B4's both-sides requirement routes the TOLERANT intrinsic fallback (`intrinsic_exit`) — preserved by design |

Three honest-direction consequences worth naming:

1. **Two classes of fantasy pricing END.** A zero/absent quote side and a
   crossed market both priced silently pre-B4 (the zero-ask case priced a
   long leg as literally free money, inflating credits). The R5 liquidity
   gate does NOT catch either (bid>0 passes; rel_spread goes negative), so
   B4's both-sides validation is the only guard. Both now skip loudly.
2. **The one-sided-EXIT case gets MORE tolerant, not less:** it falls back
   to intrinsic (the pre-existing DV convention) rather than dying — but
   note the intrinsic fallback charges NO exit transaction cost (Δ cost
   −4.05 in the table: the pre-B4 path charged an mtm exit crossing, the
   fallback charges entry legs only). That is the pre-existing fallback
   convention, unchanged by B4 — flagged as an input to R1's exit-pricing
   design, where exits become first-class.
3. **Skip-frequency is unknown until re-run.** How much of the lake's
   trigger population shifts priced→skip is NOT measurable on fixtures;
   the EDGE-13/15 managed re-runs will carry the first honest count in
   their sim-skip attrition tables (the EDGE-15 artifact pattern).
4. **Condor skip-label split (deliberate, retained).** The condor keeps
   its pre-B4 admission rail (all four price fields present/non-negative
   on every leg, skips labeled `missing_quote`) so B4 changes ONLY the
   fill convention, never the condor's admitted population beyond the
   both-sides/crossed checks — whose skips carry the shared
   `missing_quote_side` / `crossed_quote` labels. Consequence: a
   NaN/negative side skips as `missing_quote` in the condor but
   `missing_quote_side` elsewhere; a ZERO side is `missing_quote_side`
   everywhere. Attrition-table readers should treat the two labels as
   one physical class for condors; unifying them is a B3/R1-era cleanup.

## 3. Defect the measurement caught (fixed in `ae5ce32`)

The AFTER run's condor edge case skipped with reason **`internal_error`**:
`IronCondorSimSkip` predates and does NOT subclass `OptionSimSkip`, so
`mid_fill_price`'s bare base-class raise fell through the condor loop's
structured catch into the generic handler — fail-closed (the event still
skipped) but taxonomy-polluting. Fix: `mid_fill_price` carries the same
`skip_exc` seam as `r5_leg_liquidity_gate`; the condor passes its own class
at all eight call sites. Failing-first
(`TestCondorSkipTaxonomy` red on `internal_error` → green on
`missing_quote_side`); measurement re-run confirms the structured reason.
This is the measurement earning its place in the ceremony: 155/155 green had
not caught it.

## 3a. Dual-review round (post-measurement)

Both lenses returned MERGE, zero blocking. One CONFIRMED major (fixed in the
review-fix commit): the condor's normative REALISM SPEC block and the DV
module docstring still pinned the retired crossed-fill convention — the spec
a future sim would be cloned from said the opposite of the code. Amended
in-place with the history marked. Verified minors fixed: this memo's condor
half-spread itemization typo (0.010→0.020 on P95); an inert collateral edit
in the DV test fixture reverted (putAsk 2.20 restored); harness UP038;
unreachable single-leg `non_positive_debit` guards marked defensive-only;
the condor label split documented above (§2.4).

## 3b. Independent-verifier round (post-review-fix)

The verifier (wf_89eda135, 13 executable probe batteries) confirmed all six
review fixes CLOSED and earned its place again — **six new defects, one
BLOCKING**, all fixed in the verifier-round commit:

1. **BLOCKING — 3 condor cost tests failed outside the sleeve-A tree:**
   `tests/agents/research/test_campaign_runner_costs.py`'s
   `_expected_four_leg_cost` still computed expected costs at bid/ask while
   the runner's condor dispatch prices mids. The ceremony had only run
   `tests/sleeves/A/`. Converted to per-leg mids (mirroring
   `test_iron_condor_costs.py`'s `_leg_mid`), delta documented in-docstring.
2. **MAJOR — economics screen stamped a now-false basis:** the module BASIS
   NOTE and the per-artifact "BASIS: the sims fill at CROSSED quotes…"
   string asserted gross embeds the spread concession. Amended to the
   mid-fill basis (gross embeds NO concession; friction charged once in
   `lock005_cost`). Adjacent factual sweep in the same emit block: the
   "registered understatement defect" line updated — that defect was FIXED
   2026-07-30 at `ccc381f` (CLAUDE.md); pre-2026-07-30 condor artifacts
   remain void as ranking inputs.
3. DV `_settle` mode-list docstring converted (was "sell long at bid, buy
   short at ask") and the crossed-exit-quote → intrinsic fallback now
   documented everywhere (probe confirmed the behavior: crossed exit →
   `intrinsic_exit`, entry-legs-only cost).
4. `run_retest_campaign.py` cost-realism prose (stamped into the future
   GEN-ivstress-pcs-01 retest record, which arms only post-B4) updated to
   the mid convention — the ex-ante statement stays true when it runs.
5. R5 gate `float(pd.NA)` TypeError → `internal_error` on nullable/object
   dtype chains (pre-existing, B4-adjacent): pd.isna-guarded, failing-first
   test pins the structured `leg_liquidity` skip.
6. **DEFERRED to the operator (charter surface, not session-editable by
   spirit):** `docs/charters/EDGE_CHARTER_H2_weekly.md:19` and
   `EDGE_CHARTER_H3_position.md:22` still say "entry credit at crossed
   spread" — one-line amendments to the mid+leg_cost convention needed;
   listed in the operator residue.

Verifier's full-tree sweep inventory (for the record): the only
branch-caused failures anywhere in `tests/` were the 3 condor cost tests
(fixed above); `test_retest_queue` (date-dependent),
`test_run_loop_cycle_dry_guard` (2), and `test_strategy_charter_drift` fail
identically on main (pre-existing); `test_retired_vendor_imports_banned`'s
non-vacuity probe is an environment artifact of worktrees living under
`.claude/` (passes on a normal checkout). Probes also confirmed: zero-width
markets price sanely with the config half-spread still charged; near-zero
uncrossed quotes produce no float pathology; committed harness reproduces
`after.json` byte-identically at HEAD.

## 4. Hygiene verification vs origin/main

Sleeves-tree ruff findings: worktree 25 == main 25 (the handoff's
"pre-existing docstring unicode-minus debt" plus N806/N803/N818 naming in
untouched lines — DEFERRED explicitly, not B4's to sweep). B4 itself had
introduced 5 findings, all fixed in `ae5ce32`: 4 orphaned `_require_quote`
imports (F401) + 1 unicode minus in the new test docstring. Sleeve-A battery
156/156 (155 carried + the new taxonomy pin).

## 5. Reproduce

```
PYTHONPATH=<tree>/src .venv/bin/python optionsr_logs/memos/b4_measurement/harness.py > out.json
.venv/bin/python optionsr_logs/memos/b4_measurement/assemble.py   # reads before.json/after.json beside it
```
