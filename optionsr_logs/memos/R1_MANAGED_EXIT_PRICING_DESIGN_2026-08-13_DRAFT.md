# R1 — MANAGED-EXIT PRICING CAPABILITY: DESIGN PACKET (DRAFT, session-authored 2026-08-13 ~00:00 ET)

**Status:** PROPOSAL. Session drafts; the operator ratifies the design and
sets every value (LOCK-040 D6.1 — exit parameters become gate-scored
features). Nothing here builds until ratified. Authored under the SESSION-27
addendum-12 plan (panel P6: the R1 build is blocked by no ruling; only
`landed: true` and the managed re-runs wait).

**What R1 is:** a pricing engine for PRE-REGISTERED exit policies, so the
campaign runner can price each system's taught management instead of
hold-to-settlement. **What R1 is not:** a rescue. It is the falsification
test of the taught systems' managed expression — with entry AUC ≈ 0.50, the
roster may fail honestly, and that outcome would be worth every hour spent
(panel methodology lens, do-not #5).

---

## 1. Rule taxonomy (three primitive families; policies compose them)

Every taught exit rule observed in the etchings decomposes into:

- **P — profit-target rules.** "GTC buyback at 80% of max profit"
  (weekly_wires, deck March 2022). Fires when the EOD mark of the structure
  reaches the target fraction of entry credit/debit. Requires option MARKS
  during the hold.
- **T — time/calendar rules.** "Out by Wednesday of expiry week" / "never
  hold to expiration" (weekly_wires). Fires on a rule-derived DATE. Requires
  only the calendar (+ a marked chain on the exit day to price the close).
- **S — underlying-state rules.** "Scale out 1/3 at +1.5× ATR(14) and 1/3 at
  +2.5× ATR(14); remainder exits on a break of the 8/13/21 EMA stack"
  (squeeze_ultra, deck 2026-02-28). Fires on bars-derived conditions;
  supports FRACTIONAL tranches. Requires bars (already survivorship-clean in
  the lake) + a marked chain on the fire day to price the exit.

A **policy** is an ordered set of primitive rules with per-rule tranche
fractions; first-triggered rule exits its tranche; residual tranches
continue. Every rule resolves per-trade deterministically from observables
(the credit, the entry ATR, the expiry calendar) — per-trade adaptivity
through the rule, zero per-trade discretion.

## 2. Marking basis and honesty constraints (the load-bearing section)

1. **EOD marks only.** ORATS SMV is end-of-day. Intraday GTC semantics are
   APPROXIMATED at EOD: a position that touches 80% intraday and fades
   shows as not-exited. Direction of bias: fewer/later exits than live GTC
   (pessimistic for profit-taking rules). This approximation is DISCLOSED
   verbatim in every managed memo (the UNPRICED-MANAGEMENT flag's
   successor: PRICED-AT-EOD-MARKS). [OPERATOR ratifies acceptance.]
2. **Exit fill convention.** Exits cross the spread against the trader
   (buy-to-close at the ask side per leg, sell-to-close at bid), plus
   CostModel leg costs at the EXIT chain snapshot. PREREQUISITE: B4 (the
   entry double-count fix) lands first, or exit pricing inherits and
   compounds the defect. [Convention itself: OPERATOR-SETS.]
3. **Mid-hold missing marks, fail-honest ladder:** (a) chain absent on a
   non-exit day → P-rules skip that day (no false trigger), S/T-rules still
   evaluable from bars/calendar; (b) chain absent on a rule-fire day → exit
   DEFERRED to the next marked day, deferral counted and reported per
   event; (c) chain absent through expiry (DDS-class) → the event is
   reported in its own population bucket, never silently blended.
   Registered gaps (e.g. orats-strikes-dds-post-2023-05) make these
   populations auditable in advance.
4. **Delisting mid-hold** (the audit's censoring-direction finding): the
   terminal-value convention is [OPERATOR-SETS] — options: price at last
   marked day; intrinsic at the corporate-action terminal price; or exclude
   with its own population line. The current silent drop ends with R1.
5. **Tranche accounting.** Fractional exits (1/3 scale-outs) price as
   separate exit events on the same position; per-event output carries per-
   tranche exit reason, date, and PnL. Contract-count mapping for a 1-lot
   vertical: [OPERATOR-SETS — see §5 squeeze_ultra mapping question.]

## 3. Data access and cost of computation

Pricing exits needs the chain for EVERY day of every hold (P-rules) or at
fire days (S/T-rules). Post-tonight the local lake cache is warm for the
ruled windows (~21 GB); marginal S3 reads are the unwarmed months only.
Estimated volume for an EDGE-15-scale re-run: ~31k priced events × mean
hold ≤ 21 trading days, bounded by per-(ticker,month) files already cached
— expected wall-clock same order as tonight's warm cells (~20-30 min per
cell), not the cold 2.5 h.

## 4. Record integration (the audit's B-items land INSIDE R1)

- **B4 first** (cost double-count, output-identity review bar, before/after
  measured on the frozen EDGE-13/15 artifacts as fixtures).
- **B3 second**: artifact schema gains per-event trigger scores, ticker
  labels, exit reason/date per tranche, and the per-event feature snapshot
  (thin schema change, NOT a feature store) — this is also the P2
  meta-labeler's future training substrate, baked in now so no
  re-simulation is ever needed.
- **B2 third**: prereg round-trips the FULL priced object for curated
  seeds — deltas/DTE/windows AND the exit policy verbatim + its hash.
  Managed campaigns must be un-HARKable on their exit parameters.
- **B1/B5 before any managed verdict is READ**: population lines
  (triggered/priced/skipped/deferred/censored per phase per cell) in every
  memo; the LOCK-027 drift-aware null wired into grid selection.
- **Unmanaged path**: byte-identical, golden-pinned (output-identity bar);
  the managed series is NEW ("net_managed"), the "oos_net_stopfill" honest
  alias retires.

## 5. OPERATOR-SETS blanks (named, deliberately unfilled — D6.1)

**weekly_wires** (deck: March 2022; etched exit_policy quoted verbatim in
`src/optionsr/sleeves/H2/weekly_wires/spec.yaml`):
- profit-target fraction: [OPERATOR-SETS] (deck prose: 80% of max profit)
- time exit: [OPERATOR-SETS] (deck prose: Wednesday of expiry week — define
  the holiday convention: calendar Wednesday vs N trading days pre-expiry)
- tranche: [OPERATOR-SETS] (deck implies full exit)

**squeeze_ultra** (deck 2026-02-28; etched in
`src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml`):
- ATR period: [OPERATOR-SETS] (deck prose: ATR(14))
- scale-out multiples and fractions: [OPERATOR-SETS] (deck prose: 1/3 at
  +1.5×ATR, 1/3 at +2.5×ATR)
- conditions-stop: [OPERATOR-SETS] — the deck's "break of the 8/13/21 EMA
  stack" needs a precise, deterministic definition (which close, below
  which EMA(s), stack-order loss vs single-EMA break)
- **structure mapping ruling**: the deck teaches underlying-referenced
  scale-outs; a 1-lot defined-risk vertical cannot exit 1/3 of one
  contract. Options: price at N-lot reference size for the ladder; map
  ladder to a single full exit at the first-triggered rung; or price the
  ladder on a 3-lot reference. [OPERATOR-SETS — this ruling changes what
  "the taught system" means for the retest; flag prominently.]

**Global:** exit fill side convention (§2.2), delisting terminal convention
(§2.4), EOD-approximation acceptance (§2.1), and the remaining systems'
policies (raf_full, true_momentum, monster_momo, tenx, layup, system-8)
transcribed at their unblocks — same taxonomy, no new machinery expected.

## 6. Rulings required BEFORE `landed: true` (bundled per the panel critic)

1. **The windows bundle**: {OOS span ≥ 1.4223y or alternative, n_study /
   family definition, managed-re-run trial accounting} — ONE ruling; the
   span bar is computed at n_study=5 and moves if the family moves.
   Honest wording constraint: algebra-motivated (the audit's cancellation
   proof), prereg-locked before any managed dispatch; the extended OOS
   contains the observed unmanaged-FAIL year — never call it virgin.
2. **Post-landing disposition** of a re-run system FAIL (the dual-review
   livelock: parking-already-armed re-proposes every cycle). Options to
   rule: managed FAIL buries (now honest — the taught expression WAS
   priced); routes to human review; or parks on a NEW named condition.
3. **Trial accounting**: recommended — managed variants charge NEW
   monotonic trials; n=25/26 stand unvacated (LOCK-011/036 preserved).
4. **CODEOWNERS**: /config/capabilities.yaml line (operator-only surface).

## 7. Build plan (post-ratification; full ceremony)

Worktree + failing-first (marking engine, each rule family, the fail-honest
ladder, tranche accounting — red before implementation) + dual adversarial
review (record-integrity lens + pricing-correctness lens) + output-identity
proofs for the unmanaged path + independent verification. B4 → B3 → B2 →
R1 core, each its own reviewed merge. Estimated: a multi-day build done
right; nothing dispatches until the §6 bundle is ruled regardless.

## 8. Explicit non-goals

No intraday data, no discretion modeling, no meta-labeling (P2 waits for
R1's outputs), no new entry logic, no gate-constant changes (D4.5 stays
the operator's), no live-order surface of any kind.
