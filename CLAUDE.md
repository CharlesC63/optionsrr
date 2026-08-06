# OptionsRR — Session Brief (Charter v3, LOCK-052)

**Mission:** an autonomous quantitative options hedge fund of one. LLM agents do
the quant research; the operator governs (ratifies, clears halts, reads reports)
and never hand-picks trades. **The near-term success criterion is ONE honest
paper fill** — ten weeks of prior work produced 651 commits and zero trades by
inverting this ordering, so every task is judged by whether it moves toward a
fill (LOCK-052 D5).

Before doing anything in this repo, read in order:

1. `~/optionsrr_tranche2_bundles/WHAT_OPTIONSRR_IS.md` — the intent, the six
   architectural errors, what the research established (§4/§4a — do not
   re-litigate), and the §8a provenance discipline.
2. `optionsr_logs/decisions/LOCK-052_charter_v3_rebasing.md` — what binds, what
   is config, what is history (Appendix A is the complete disposition of all
   prior decision files).
3. The tail of `PROGRESS.md` — where the last session stopped.

Then summarise in three sentences: what is live/paper/research, what the loop
state is, and what the last session changed.

---

## WHAT EXISTS (verified 2026-08-06, operator-directed correction pass per
CLAUDE_MD_CORRECTIONS_PROPOSAL_2026-08-03.md — re-verify before relying; this section
describes reality, it binds nothing)

- **Data lake** (S3; bucket name only via `src/optionsr/lib/buckets.py`):
  ORATS SMV strikes 2007-01-03 → 2026-06-24 (~181 GB, 12,252 chain-bearing
  tickers, predicate-derived membership); derived `iv_surface` **v1**
  (validation-gated, full window); Massive bars minute+daily 2016-07 → 2026-07.
  **In flight:** `iv_surface` **v2** alpha columns (publish ~90% as of
  2026-08-06; the `orats-iv-surface-v2-underived` gap closes only via its C-4
  evidence PR). **Not done:** `strikes_ext` (underived), `hvs` (ends 2025-06,
  SPY-only; bars-derived hv_5d/10d/20d/60d substitutes exist in
  `underlying_features` — re-keys pending ratification), `ivrank` (ends
  2024-06, SPY-only; `iv_pctile_1y` on the v2 surface is the covered
  substitute), summaries/monies (end 2025-04/06, vendor top-up only). Known
  gaps are REGISTERED in `config/data_coverage.yaml` — check it before
  proposing any experiment.
- **Research engine:** `campaign_runner` (7 structure sims off real ORATS
  chains; iron-condor cost path FIXED 2026-07-30 at `ccc381f` — per-leg
  CostModel schedule, runner-seam pin `46067ea`; condor Sharpe/DSR artifacts
  priced BEFORE 2026-07-30 remain void as ranking inputs), Stage-A screen +
  gates
  (`src/optionsr/lib/afml/gates.py`), the 0DTE study line, 21 clean-room
  indicators (13 TOS / 225 sub-parts + 8 TSP / 112; look-ahead-free by CI),
  6 of 7 operator systems encoded as composite-score primaries
  (`squeeze_ultra`, `raf_full`, `weekly_wires`, `true_momentum`,
  `monster_momo`, `tenx` (third-bar trigger per RULING amendment 2026-08-04);
  `layup` holds for the RvolByTime-based arming trigger — LOCK-034 D2 doctrine:
  system primaries trigger; indicator sub-parts are meta-labeler confirmation
  features only, never standalone triggers).
- **Broker stack:** Alpaca paper adapter (mleg 1–4 legs, paper-endpoint
  hard-assert; SPX/SPXW live in Alpaca paper since 2026-07-23), tastytrade
  cert-only adapter. **The execution seam EXISTS end-to-end but has never
  routed:** `config/runtime/strategy_allowlist.yaml` carries exactly one
  `canary:` entry (`canary-spy-vertical-01`, expires 2026-09-15, VOID after);
  `config/runtime/risk_limits.yaml` carries operator-committed L3 limits;
  intents are staged daily by the paper-shadow launchd cycle (Mon-Fri 15:45;
  shadow mode structurally cannot route). Zero orders have ever been placed,
  paper or live; the fill waits on the clean-shadow-day bar plus the
  operator-run `--route` invocation (`scripts/broker/**` is operator
  authority, LOCK-029 D5).
- **Research loop:** HARD-PAUSED (`optionsr_logs/research/KILL` — do not touch
  it or the launchd job; it lifts on the operator's A1 conditions). The
  June–July 2026 generated batch is adjudicated: 27 trials vacated at
  gate-read, `GEN-ivstress-pcs-01` re-dispositioned FAIL-PROVISIONAL with a
  condition-gated lift (LOCK-052 D2/D3).

## WHAT IS BINDING (authority + invariants; the full schedule is LOCK-052
Appendix A — everything not listed there as binding is config or history)

## Authority & write_scope

- `.github/**`, `.claude/**`, `CLAUDE.md`, `optionsr_logs/decisions/**` are
  operator-only (LOCK-040 am-003). Per-quant authority and `write_scope` come
  from `quants/<id>/charter.yaml`, enforced by pre-commit hook + CI
  (LOCK-040/041). Build-time PR scope for swarm Lead sessions is a separate
  surface whose canonical list lives in `.claude/guild_allowlists.yaml`
  (LOCK-042 §D3 forbids mirroring it here). `scripts/promote.py` is the sole
  writer of `models/registry.yaml` and (LOCK-029 am-002) of the canary
  allowlist tier.
- **LLM boundary (LOCK-040 §D6.1, unchanged by the re-basing):** no LLM may set
  a number that becomes an OrderSpec field, a sizing multiplier, a risk limit,
  a gate threshold, or a gate-scored feature. Derive and propose; the operator
  sets values.
- **Broker safety:** live = tastytrade via the pinned SDK, cert hard-assert,
  **no live-order path without a new ratified charter** (LOCK-029). Paper =
  Alpaca paper venue, paper-endpoint hard-assert (LOCK-034 D4). Never
  `ib_insync`; never Polygon/ThetaData.
- **Data ingress:** research reads the S3 lake EXCLUSIVELY — no vendor API
  calls on the research path; vendor data enters only via operator-run bulk
  mirrors (LOCK-048 am-001). Strikes-chain membership is predicate-derived
  from the coverage manifest, never a hardcoded roster (LOCK-048 D2).
- **Statistical record:** trial counters are monotonic high-water marks
  (LOCK-011/036); trial vacations only via ratified LOCK naming data evidence
  (LOCK-052 D3); cemetery rows are append-only; the loop may never lift a
  moratorium — lifts exist only in operator-merged `data/cemetery_lifts.yaml`
  and arm only when the retest condition is covered; coverage-blind FAILs
  route to the retest queue, and re-arm fails closed (a gap must be REGISTERED
  in `config/data_coverage.yaml` before it can ever re-arm anything).
- **Evidence:** indicator layers stay look-ahead-free by CI; every positive
  repo claim needs a `grep -Hn` citation; every negative (absence) claim needs
  the four-probe protocol below.

## WHAT IS UNDER REVIEW (LOCK-052 D4.5 — no session may treat these as settled,
and no LLM may resolve them)

- The four-metric ship rule (AUC/path-IC/DSR/Sharpe) as a production
  conjunction — candidate replacement: a ranking function for a fixed-slot
  tournament, with a deterministic survivability gate as the hard bar.
- The 1-year confirmatory window and the multiplicity aggregation mode.
- The gate's question itself — candidate: "can this position, at this size,
  hurt me more than I have pre-committed to lose?" (WHAT_OPTIONSRR_IS §4).
- The roster's per-structure economics (gross expectancy vs $8–48 four-leg
  friction) — the standing economics screen answers it from the lake.
- Current parameter values live in config (`config/ship_rule.yaml`,
  `config/generated_multiplicity.yaml`, `config/costs.yaml`, window constants)
  and change by ordinary PR with a measured before/after — operator sets the
  numbers.

## Verification protocol (K46 / D48 — four-probe)

Before declaring any repo path, file, or symbol absent, run ALL FOUR and
confirm all four return empty. One narrow negative is not sufficient.

1. Exact path: `ls -la <exact-path>`
2. Broad basename: `find . -name <basename> -not -path './.git/*'`
3. Broad parent-dir: `find . -name <parent-dir> -type d -not -path './.git/*'`
4. Symbol grep: `grep -RHn "<exported-symbol>" src/ tests/ scripts/ docs/`

When the agent and an external claim disagree on a repo fact, the external
claim is presumed correct until the four-probe negative is complete. Any
verdict later revised after four-probe verification invalidates whatever was
drafted on the original verdict — redraft, no partial patches.

## Priority doctrine (LOCK-052 D5)

1. The economics screen (gross P&L per structure/tier/DTE, vendor-calibrated
   friction overlay) — it decides whether the roster is worth building for.
2. Fix the condor cost model (`CostModel.from_yaml()`, matching the other
   sims). No condor campaign runs before this lands.
3. One strategy end-to-end to a paper fill — the fill is an operational test
   of the plumbing, not a scientific claim.
4. A portfolio layer before a second strategy.
5. Feedback: realized fills, slippage, and costs flow back into research.
   Governance work only for authority/invariants, never ahead of (1)–(3).

**Do not:** write a new master plan (~15,000 lines already exist; amend
`WHAT_OPTIONSRR_IS.md` when evidence changes it — `docs/master_plan/
MASTER_PLAN_v2.md` stays only because two required CI checks reference its
path); re-litigate WHAT_OPTIONSRR_IS §4/§4a; propose an experiment without
checking `data/cemetery.parquet` AND the gap registry; use any number without
stating what population it describes — every retracted claim in this project's
history had correct arithmetic and an unchecked population.

## Carry-forward mechanics

- `config/costs.yaml` is the single source of every cost assumption (no inline
  cost numbers anywhere).
- `mypy --strict` runs only on `src/optionsr/contracts.py`.
- Session end: append a section to `PROGRESS.md` and a summary section to
  `optionsr_logs/MASTER_LOG.md` (code changed, feature_registry changed,
  discovery-inbox state, hypotheses in queue).
