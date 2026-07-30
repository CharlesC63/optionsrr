# Cost-tier assignment — operator proposal (Phase-0 hygiene item 2)

Date: 2026-07-30
Status: **PROPOSAL — nothing in this memo is applied.** `config/costs.yaml` is
operator-owned (`config/costs.yaml:2-3` — "Owner: operator … edited only via PR
+ LOCK approval") and its values change only via a successor LOCK that records
old and new side-by-side (`optionsr_logs/decisions/LOCK-005.md:7`). Per
LOCK-040 §D6.1 this memo derives and proposes; the operator sets every value.

## 1. What the code change did (behavior-neutral; this session's commit)

`CostModel` (`src/optionsr/sleeves/_common/sim_helpers.py`) now has an explicit,
config-driven tier-resolution rule instead of a hardcoded "mega-cap membership,
else large_cap for everything":

- `small_cap_half_spread_cents` is loaded from `costs.yaml` (the `small_cap`
  tier at `config/costs.yaml:45-47` existed since v1 but was **never read** —
  dead config until now).
- Every slippage tier may declare an optional `tickers` membership list
  (`mega_cap` already does, `config/costs.yaml:35`); the slippage block may
  declare an optional `default_tier` for undeclared names.
- `CostModel.tier_for(ticker)` resolves: exact membership, else `default_tier`,
  else the historical `large_cap` fallback. A ticker in two tiers raises
  `ValueError` at load — membership is deterministic, never order-dependent.
- With today's `costs.yaml` unchanged, behavior is **identical** to before
  (pinned by `tests/sleeves/_common/test_cost_model_tiers.py`, including
  `test_real_costs_yaml_xsp_resolves_to_default_large_cap`, which pins the gap
  this memo asks the operator to close).

## 2. The population fact (why this matters now)

The 2.5c large-cap fallback was written for the **pilot sector-ETF
population** — the pre-change docstring said so explicitly: "everything else
defaults to the large-cap sector-ETF tier (2.5c) … most of the pilot ETFs are
broad sector ETFs" (`git show 4352705:src/optionsr/sleeves/_common/
sim_helpers.py`, lines 163-165). The economics screen (priority 1, LOCK-052
D5) runs over a different population: **all ORATS chain-bearing tickers —
12,252 names** (`config/data_coverage.yaml:46` — "Full window 2007-01 ->
2026-06 across all 12,252 chain-bearing tickers"; universe ruling at
`optionsr_logs/memos/SESSION-24_HANDOFF_2026-07-30.md:81-82`). For that
population a flat large-cap default prices the modal (illiquid) name at the
tier the file reserves for "S&P 100, top sector ETFs"
(`config/costs.yaml:37`) — a systematic friction understatement.

## 3. (a) Proposed costs.yaml diff — NOT applied

Two parts. Part 1 is behavior-neutral and recommended unconditionally: declare
the currently-implicit default so it is ratified rather than emergent. Part 2
is the XSP entry, where repo evidence brackets a range but does not pin a
single tier — both options are presented; **the operator picks one** (or
defers, see below).

**Part 1 — declare the implicit default (no behavior change):**

```diff
 slippage:
   model: "half_spread_crossed"            # alternative: "fixed_cents", "vwap_drift"
+  # Tier for any underlying not named in a tier's `tickers` list. large_cap
+  # reproduces the pre-2026-07-30 hardcoded fallback exactly.
+  default_tier: large_cap

   # Per-instrument tier; lookup by underlying symbol class.
   tiers:
```

**Part 2 — XSP tier entry (operator chooses Option A or B):**

XSP is a canary underlying (`scripts/promote.py:1073` —
`CANARY_ALLOWED_UNDERLYINGS: frozenset[str] = frozenset({"SPY", "XSP"})`;
mirrored at `src/optionsr/agents/broker/intent.py:91`), so it is on the
paper-fill path now. Repo evidence on its book:

- "XSP after probe (cash-settled European, zero early-assignment/pin risk, …
  **thinner book $0.05-0.15**)" —
  `optionsr_logs/memos/COMPLETION_PLAN_2026-07-30_v2_audited.md:117-119`.
  Population: the operator-audited completion-plan instrument note (a planning
  estimate, not measured from the lake). A $0.05–0.15 quoted width is a
  half-spread of $0.025–0.075/share = **2.5c–7.5c**, which straddles the
  operator's existing large_cap (2.5c, `config/costs.yaml:38`) and mid_cap
  (5.0c, `config/costs.yaml:42`) tiers.
- "Friction reality at $10k (LOCK-005 v1 constants): 2-leg XSP-scale round
  turn $8-14" — `COMPLETION_PLAN_2026-07-30_v2_audited.md:148-149`; that band
  was itself computed from the v1 mega/large constants, so it is circular for
  tier choice and is cited only for scale.
- No repo dataset measures XSP's realized half-spread: the 0DTE capture store
  calibrates from captured 0DTE chain snapshots on the SPX complex
  (`src/optionsr/sims/zero_dte_costs.py:3-5`; the tick floor at `:21` is "one
  SPX option tick"), and zero orders have ever been placed. The TCA
  `arrival_quotes` ledger (`SESSION-24_HANDOFF_2026-07-30.md:64-66`) will
  produce measured XSP quotes once canary shadow/paper cycles run.

Because the evidence brackets 2.5–7.5c and does not pin a tier, no number is
invented here (LOCK-040 §D6.1). The two options, both using constants the
operator already set:

```diff
     large_cap:                            # S&P 100, top sector ETFs
       half_spread_cents_per_contract: 2.5
       max_spread_cents: 5.0
+      # Option A: bottom of the observed XSP width band ($0.05 => 2.5c
+      # half-spread) — fill-optimistic within the evidence.
+      tickers: ["XSP"]

     mid_cap:                              # 150-200 spec-target universe baseline
       half_spread_cents_per_contract: 5.0
       max_spread_cents: 10.0
+      # Option B: middle of the observed XSP width band ($0.10 => 5.0c
+      # half-spread) — conservative within the evidence.
+      tickers: ["XSP"]
```

(Adopt exactly one of the two `tickers` hunks; adopting both would now fail at
load with `ValueError: ticker 'XSP' appears in both …`.)

A third legitimate disposition: **defer** — leave XSP on the declared
`default_tier: large_cap` (Part 1 makes that explicit rather than silent) and
revisit after N days of `arrival_quotes` rows exist, replacing a planning
estimate with measured quotes. The operator picks N.

## 4. (b) `default_tier` recommendation for the economics-screen universe

Population statement: the screen universe is the **12,252 ORATS chain-bearing
tickers** (`config/data_coverage.yaml:46`), screened per structure/tier/DTE
with "LOCK-005 + ORATS 53%-width overlays"
(`SESSION-24_HANDOFF_2026-07-30.md:80-83`). The file's own tier comments
describe the intended populations: large_cap = "S&P 100, top sector ETFs"
(`config/costs.yaml:37`), mid_cap = "150-200 spec-target universe baseline"
(`config/costs.yaml:41`), small_cap = "below spec target; should be excluded
by universe rules" (`config/costs.yaml:45`).

The direction is clear from those comments alone: the modal screen name is not
an S&P-100/top-ETF name, so a `large_cap` default prices most of the 12,252 at
a tier defined for roughly the 100 most liquid — the flat default should not
be MORE liquid than the file's own "universe baseline" tier. The specific
choice is the operator's:

- (i) `default_tier: large_cap` — behavior-neutral; accepts the known
  understatement for the screen tail and leans on the per-name ORATS
  53%-width overlay for empirical friction.
- (ii) `default_tier: mid_cap` — matches the file's own "universe baseline"
  label; conservative flat default for unknown names.
- (iii) `default_tier: small_cap` — most conservative; treats every undeclared
  name as below-spec-target.

Two consequences the ratifying PR must handle if the default moves off
`large_cap`:

1. **The pilot sector ETFs lose their pricing** unless explicitly listed:
   e.g. `falsification_audit` prices its bid-ask proxy off XLF
   (`src/optionsr/agents/research/falsification_audit.py:242` —
   `cost_model.half_spread_dollars("XLF")`). A non-large default requires
   adding the pilot ETF roster to `large_cap.tickers` to keep their tier, or
   accepting the re-price. The duplicate-membership load check makes any
   overlap loud.
2. **A measured before/after** must accompany the PR (CLAUDE.md: config values
   "change by ordinary PR with a measured before/after") — every non-mega,
   non-listed ticker in every sim re-prices.

Mitigating context: the screen's per-name ORATS width overlay (planned,
`SESSION-24_HANDOFF_2026-07-30.md:82`) is the empirically-grounded friction
path for the 12k population; the flat `default_tier` matters most for the sims
and any path that does NOT carry a per-name overlay.

## 5. (c) Ratification path

- `config/costs.yaml` header: "edited only via PR + LOCK approval (no Claude
  self-mutation)" (`config/costs.yaml:3`) — **ratification = an operator PR**
  editing the file; this memo intentionally applies nothing.
- LOCK-005 locks the file's *structure* and routes numeric changes through a
  successor LOCK (`optionsr_logs/decisions/LOCK-005.md:7`). The Part-1/Part-2
  diffs add keys (`default_tier`, per-tier `tickers`) without changing any
  numeric value; the ratifying PR should still carry a LOCK-005 amendment note
  since the slippage-block structure gains keys.
- The pinned-gap test (`tests/sleeves/_common/test_cost_model_tiers.py::
  test_real_costs_yaml_xsp_resolves_to_default_large_cap`) asserts today's
  behavior; the ratifying PR updates that assertion to the chosen tier in the
  same commit.
