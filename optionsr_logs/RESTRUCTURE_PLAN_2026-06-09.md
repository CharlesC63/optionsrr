# OptionsRR Restructure Plan — 2026-06-09 (PLANNING ONLY — nothing dispatched)

> **Universe supersession note (2026-07-10, P0.4):** references below to "the
> 22-ETF chain universe" are as-of this plan's date. The universe is now
> predicate-derived (LOCK-048 D2, ratified 2026-07-10): 8,000+ chain-bearing
> tickers per the strikes coverage manifest. Historical text unchanged.

**Companion docs:** `optionsr_logs/audits/TOS_INDICATOR_IMPORT_AUDIT_AND_RESTRUCTURE_PROPOSAL_2026-06-09.md`
(the audit + rationale), `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md` (fund audit),
`optionsr_logs/OptionsRR_MasterPlan_2026-06-09.md` (superseded by this plan where they conflict).

## Operator decisions recorded (2026-06-09)

1. **Sleeve taxonomy → 4 holding-period books** (0DTE / 2–4 day / weekly / position).
2. **Deck systems as primary side models** — confirmed as the approach after discussion,
   with the score-column refinement: each system emits a continuous composite score; the
   campaign trigger is `system_score > threshold` with the threshold gridded under BH-FDR.
   Sub-parts (225) remain meta-labeler confirmation features only.
3. **EmaFibStack parameterized with two named presets:** `zone_8_13_21` (the Squeeze Ultra
   entry-zone ribbon) and `fib_full` = 8/13/21/34/55/89 (current implementation). The RAF
   deck's 8/21/34/55/89 stack is recorded as a third candidate preset, inactive until the
   operator confirms it matters.
4. **Plan only for now** — no PR dispatched, no LOCK written, no code changed by this session.

---

## Phase 0 — Hygiene preconditions (from the FABLE5 audit; blocks unattended autonomy)

| PR | What | Size |
|---|---|---|
| PR-PERSIST-034 | Off-machine mirror of `reports/`, `cemetery.parquet`, `activity/`; auto-push prereg commits | M |
| PR-AUDIT-DURABILITY | Crash/reset-proof trial increments + prereg commits (dedicated branch or immediate push) | M |
| PR-CEMETERY-CAL | NYSE-holiday-aware moratorium dates (fixes sustained FAIL S5-V1) + short LOCK | S |
| PR-LAKE-COVERAGE | Backfill `summaries` 2025-05..06; coverage tripwire in `_derive_monies_forecast` | M |
| PR-CYCLE-TOMBSTONE | `research.cycle_error` ledger event on unhandled `run_cycle` exceptions | S |

Remaining audit Top-10 items (FABLE5-KNOBS, COST-GUARD, BROKER-FENCE, CEMETERY-HYGIENE,
GOV-RECONCILE) queue behind these.

## Phase 1 — LOCK-033: Charter v2 (re-charter, not an amendment)

**Revised 2026-06-09 after operator discussion.** The old 12 sleeves are artifacts of
discretionary chart-timeframe viewing, so they are **RETIRED, not mapped**. Forcing each
old id into a new book would perpetuate the artifact. What replaces the mapping table:

- **The four books and their fixed system rosters** (defined fresh, from systems):
  **H0** 0DTE (0DTE-Dir, 0DTE-PC, MOMO-intraday*, TM-expert*) · **H1** 2–4 day (Layups,
  Monster MOMO*, RAF-fast, mean-reversion) · **H2** weekly (Weekly Wires L1/L2, RAF-full,
  dip-buy) · **H3** position (Squeeze Ultra, True Momentum, VRP condors, trend
  continuation + macro overlay). `*` = blocked on data/source.
- **Retired-alias table only** (provenance, not semantics): A, A-195, A2, B1, B3, MR, QB,
  I39, I78, 0DTE, D, M recorded `RETIRED-BY-LOCK-033`. Bookkeeping-safe because nothing
  live depends on the old ids: cemetery moratoria attach to **edge/signal ids**
  (taxonomy-independent — they keep blocking re-proposals unchanged), the trial manifest
  is a global count (N=5, taxonomy-free), and every feature-registry card has empty
  `production_strategies` at RESEARCH-RESTART.
- Invariants preserved: fixed roster per book, no silent additions, rename only via LOCK;
  four-metric ship rule untouched; per-event √(events/yr) annualization is *defined by
  book* (each book declares its expected events/yr band).
- H0 stays data-blocked until intraday options data lands; the book exists so the 0DTE
  capture store and gamma dashboard have a home.
- Directory re-layout `src/optionsr/sleeves/{H0,H1,H2,H3}/<system>/`; registry re-keying
  via `promote.py`.

**Scope upgrade: ONE consolidated Charter v2 LOCK, not piecemeal amendments.** The operator
asked whether the charters should be re-done given the path to completion — yes. The
manual's contingent parts have all drifted from the destination: §1 (timeframe sleeve
roster), §2 (signal-sleeve wording), §6.2 (runtime table still names `ib_async`/IBKR —
retired by LOCK-028), broker scope (tastytrade live + Alpaca paper), the data universe
(expanding now), and there are no chapters for trader agents, the dashboard/scanner branch,
or alpha mining. Charter v2 = a new manual version + LOCK-033 superseding the roster
portions of LOCK-023, **explicitly carrying forward what earned its keep**: the §0 four
invariants (three groups / three interfaces; mechanical four-metric gate incl. LOCK-027
recalibration; zero-trading-authority Hypothesis agent; AFML primitives), append-only LOCK
governance, live capital human-gated (LOCK-029 stays reserved), and the standing loop
controls (kill file / cap / anomaly). Near-free at N=5; only gets more expensive.

## Phase 2 — Indicator gap closure (4 small PRs + 1 doc fix)

1. `QuantPivots` aggregation parameter: WEEK | MONTH | QUARTER (Weekly Wires needs M+Q).
2. New plainly-named indicator: rolling 21d/252d price channels + channel-% (layupSAT).
3. Monster MOMO: **operator uploads the MOMO ThinkScript source** for a clean-room port,
   else we spec a plainly-named equivalent from the deck rules (volume surge + rising EMA8
   persistence, MTF 30/60m). Decision needed at build time.
4. `EmaFibStack` presets per operator decision above.
5. Catalog drift fix: 224 → 225 sub-parts (TrueMomentumScore 38).

## Phase 3 — System primaries (one PR per system, through the existing loop)

Each system ships as: `system_score` composite column + spec.yaml (entry zone, exit policy,
structure menu, book) + mechanism statement + prereg. First wave (highest specification
completeness from the decks): **Weekly Wires** (H2), **Squeeze Ultra** (H3), **RAF
exhaustion** (H1/H2). Second wave: True Momentum (H3), Layups (H1), MOMO (H1, after Phase 2.3).
10x ships as a shared breakout-quality filter feature, not a sleeve. The campaign engine
needs no change: score column + threshold is exactly the `dataset.column > threshold` shape
it already runs. MTF confirmation = higher-TF indicator pass joined as-of trade date (causal).

## Phase 4 — Options-conditioning (the division-of-labor architecture)

**Why this is the right shape (operator discussion 2026-06-09):** the Simpler Trading
systems read **stock action**, which is why they trade directionally well — and why they
struggle: direction is the hardest thing to predict, and expressing direction in options
means paying the variance risk premium, so you can be right on direction and still lose on
vol. The six signal sleeves are all **options-data** (S-IV ORATS; S-FLOW/S-GEX/S-NETP/
S-DP/S-SM Unusual Whales). The synthesis is a strict division of labor:

| Layer | Data | Decides |
|---|---|---|
| System primary (deck) | stock action | **WHERE/WHEN** — the directional trigger + entry zone |
| Meta-labeler + signal sleeves | options data | **IF** — take or skip this trigger (IV rank/percentile, term slope, skew, GEX regime, flow) |
| Structure policy | options data | **HOW** — cheap IV → long premium / debit; rich IV → spreads / credit; strike deltas; DTE |
| Bet sizing | both | **HOW MUCH** — fractional Kelly on meta-labeler probability |

No seventh "stock-technical signal sleeve" is needed — the indicators already are the
stock-action feature layer; the 6 options sleeves stay what they are. Work items:
S-IV/S-GEX features into each system's meta-labeler; IV-conditioned structure selection
gridded per event and gate-adjudicated; ORATS/Massive data buys for the expanding universe
(operator is doing this now).

## Phase 5 — Alpaca paper venue (short LOCK amending LOCK-028 scope)

tastytrade remains the live-execution charter (cert sandbox = order plumbing only). Alpaca
becomes the **paper-protocol venue**: `alpaca_adapter.py` implementing the same
`BrokerAdapter` `@stable_contract`, paper keys only, no live path, same activity-ledger
discipline. Pre-work: verify Alpaca paper supports multi-leg options (condors/verticals) at
the account's option level. Trader agents (Phase 7) execute here.

## Phase 6 — Unusual Whales: deep research + forward capture

UW has no historical API, so: (a) deep-research pass mapping UW endpoints (flow alerts, GEX
walls, dark pool, net premium) to books H0–H3 with mechanism hypotheses; (b) design the
forward-capture store (0DTE capture-store pattern) so history accumulates from the day the
subscription resumes. Output: a research memo + capture spec, no spend until approved.

## Phase 7 — Trader agents (post-autonomy)

Runtime agents executing the decks' *management* rules on Alpaca paper: GTC entry ladders in
the buy zone, scale-outs at 1.5/2.5 ATR, 80%-max-profit credit buybacks, Wednesday-of-expiry
exits, "conditions still true?" stops. Paper-only; same kill-file/cap/anomaly controls;
live stays behind the reserved LOCK-029 live-risk charter.

## Phase 8 — Discretionary dashboard + scanner (SpotGamma/UW hybrid, trade-recommending)

Operator spec (2026-06-09): a hybrid of **SpotGamma / Unusual Whales-style dealer-positioning
views** and the existing scanner, that ends in a **recommended trade**, not just a screen hit.
Three panels:

1. **Positioning panel** (SpotGamma/UW style): GEX by strike/expiry, call/put walls, zero-
   gamma level, max pain, net premium tide — seeded from the existing SPX 0DTE gamma
   dashboard artifact; UW feeds light up when the subscription resumes (Massive/ORATS
   approximations where possible until then).
2. **System scanner**: the tos systems across the 22-ETF chain universe + watchlist —
   squeeze state incl. `ideal_squeeze`, TM TotalScore, MOMO state, RAF Ready/Aim/arrow,
   channel-%, pivot proximity (W/M/Q after Phase 2.1).
3. **Trade card**: for any hit, the deck checklist auto-evaluated + a recommended structure
   chosen by the Phase-4 policy (IV-conditioned debit vs credit, deltas, DTE), with entry
   zone (EMA-zone ladder), exits (1.5/2.5 ATR or 80%-max-profit), and sizing suggestion.
   Recommendations only — discretionary execution stays with the operator.

## Phase 9 — Alpha mining system

Systematized candidate generation feeding the existing prereg→campaign→gate loop: grids over
(system × threshold × structure × book), BH-FDR family-wise control (already in `gates.py`),
cemetery-aware, trial-manifest-honest. **Reference: `github.com/CharlesC63/optionspro-tradestation`
(private)** plus the Options Ultra Scanner / ADS mining systems it contains — UNBLOCKED 2026-06-10: operator uploaded the repo. Design doc:
`docs/design/ADS_ALPHA_MINING_AND_SCANNER_DESIGN_2026-06-10.md` (6-PR build split
MINE-01..03 + DASH-01..03, mechanism-rule + single-gate + no-Polygon adaptations).

## Sequencing

```
Phase 0 (hygiene)  ──────────────►  unattended-autonomy trust
Phase 1 (LOCK-033) ──► Phase 2 (gaps) ──► Phase 3 (system sleeves) ──► Phase 4 (options conditioning)
Phase 5 (Alpaca LOCK+adapter) ────────► Phase 7 (trader agents)
Phase 6 (UW research)  — independent, anytime
Phase 8 (dashboard)    — independent, after Phase 2 helps
Phase 9 (alpha mining) — after Phase 3 proves the system-sleeve shape; needs repo access
```

Operator actions needed before the relevant phases: MOMO ThinkScript upload (2.3) ·
Alpaca paper account + keys (5) · GitHub repo access (9) · future ORATS/Massive data buys (4)
· UW subscription resume decision (6).

*Nothing in this plan has been executed. Next concrete step on approval: draft LOCK-033 +
the Phase 0 hand-off prompts.*
