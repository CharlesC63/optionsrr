# LOCK-034 — Charter v2: mission, holding-period books, system primaries, paper venue, discretionary branch

**Date:** 2026-06-10
**Lock ID:** LOCK-034
**Status:** ACTIVE (ratified by operator squash-merge of PR #146, 2026-06-10)
**Scope:** the constitutional layer — `docs/manual/OptionsRR_CLAUDE_MANUAL.md` (amendment
banner), `CLAUDE.md`, `docs/sleeves/catalog.md`, `docs/signals/catalog.md`,
`docs/architecture/three_groups.md`, new `docs/architecture/discretionary_support.md`.
NO code, NO gate constants, NO contracts.py, NO registry slots, NO LOCK file edits.
**Tagline (commit):** LOCK-023 charter amendment per decision record
**Authority:** operator-directed re-charter sessions 2026-06-09/10: "the 12 sleeves need to
be reworked ... rather than those time frame charts we should re-work to how long we expect
the trades to last"; "for paper trading, I want it done on Alpaca"; "I want this to be a
professional autonomous quant trading hedgefund"; "I also want a section to support my
discretionary trading"; "Please correct or change any charters."
**Numbering note:** LOCK-033 is RESERVED for the in-flight universe-expansion record
(Massive-canonical-bars + 134-ticker tiers, per `OptionsRR_MasterPlan_2026-06-10.md`
Phase E Step 6). This record takes 034. LOCK-029 remains reserved for the live-risk charter.
**Companion analysis:** `optionsr_logs/audits/TOS_INDICATOR_IMPORT_AUDIT_AND_RESTRUCTURE_PROPOSAL_2026-06-09.md`,
`optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md`.

---

## D0 — Mission (the charter's first sentence, previously implicit)

OptionsRR is an **autonomous quantitative options hedge fund** with two chartered products:

1. **The fund pipeline:** research → hypothesis → pre-registration → backtest → deterministic
   four-metric gate → Board sign-off → **paper trading (Alpaca)** → eventually **live trading
   (tastytrade, human-gated behind the reserved LOCK-029 live-risk charter)** — running
   unattended, with the operator as governor, not operator-in-the-loop.
2. **The discretionary-support branch:** a dashboard + scanner that turns the same data and
   indicator stack into trade recommendations for the operator's own discretionary trading,
   and an **alpha-mining system** that feeds candidates to BOTH the fund's research loop and
   the operator's discretionary watchlist. Read-only; never wired to execution (D7).

## D1 — Sleeve taxonomy v2: four holding-period books; the chart-timeframe roster is RETIRED

The 12 sleeves (A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M) were keyed to visual
chart-bar timeframes from the operator's discretionary period. They are **RETIRED, not
mapped** — recorded in the alias table below for provenance only. The canonical taxonomy is
now four **holding-period books**, keyed to expected trade duration (which is what actually
determines structure, DTE, exits, and the gate's √(events/yr) annualization basis):

| Book | Expected hold | Fixed system roster (v2.0) | Status |
|---|---|---|---|
| **H0 — 0DTE** | intraday | 0DTE-Dir · 0DTE-PC · MOMO-intraday* · TM-expert* | data-blocked (intraday options data future) |
| **H1 — 2–4 day** | 1–4 days | Layups · Monster-MOMO* · RAF-fast · Mean-Reversion | RESEARCH |
| **H2 — weekly** | ~1–2 weeks | Weekly-Wires-L1L2 · RAF-full · Dip-Buy | RESEARCH |
| **H3 — position** | 2–8 weeks | Squeeze-Ultra · True-Momentum · VRP-Condors · Trend-Continuation + Macro-Overlay | RESEARCH |

`*` = blocked on data/source (MOMO ThinkScript not yet uploaded; intraday options data not
yet in the lake). Each book declares an `expected_events_per_year` band in its spec; the
canonical gate continues to annualize per-event Sharpe by √(events/yr) (LOCK-027 §3,
unchanged).

**Retired-alias table (provenance only, no semantic mapping):**
A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M → `RETIRED-BY-LOCK-034`. This is
bookkeeping-safe: cemetery moratoria attach to edge/signal ids (taxonomy-independent and
still enforced by `dead_signal_ids`), the trial manifest is a global count (N=5), and every
feature-registry card has empty `production_strategies` at RESEARCH-RESTART. Old reports and
cemetery rows remain interpretable via this table.

**Invariants preserved:** fixed roster per book; **no silent additions**; roster changes
only by LOCK; directory layout `src/optionsr/sleeves/{H0,H1,H2,H3}/<system>/`; registry
re-keying only via `scripts/promote.py`.

## D2 — System-primaries doctrine (how the imported indicators are used)

The operator's discretionary systems (Squeeze Ultra, RAF Pro, True Momentum, 10x, Monster
MOMO, Layups, Weekly Wires — lesson decks on file, import audit 2026-06-09) are encoded as
**deterministic rule-based primary side models**, one per system: a continuous composite
`system_score` column whose threshold is a gridded, BH-FDR-controlled campaign parameter.
The 225 TOS + 112 TSP indicator sub-parts are **meta-labeler confirmation features only** —
they size and filter system triggers, they never originate them. This *is* manual §5.7
("never a black-box for the primary side"), made concrete. Multi-timeframe confirmation
(the decks' "one timeframe down" rule) is implemented as a causal higher-TF indicator pass
joined as-of trade date. 10x ships as a shared breakout-quality filter feature, not a sleeve.

## D3 — Division of labor: stock action decides direction; options data decides everything else

The six signal sleeves keep their count and ownership but their chartered ROLE is restated:

| Layer | Data | Decides |
|---|---|---|
| System primary (D2) | stock action | **WHERE/WHEN** — directional trigger + entry zone |
| Meta-labeler + signal sleeves | options data (S-IV/S-FLOW/S-GEX/S-NETP/S-DP/S-SM) | **IF** — take or skip the trigger (IV rank, term slope, skew, GEX regime, flow) |
| Structure policy | options data | **HOW** — cheap IV → debit/long premium; rich IV → spreads/credit; deltas; DTE |
| Bet sizing (Ch 10) | both | **HOW MUCH** — fractional Kelly on meta-labeler probability |

No seventh stock-technical signal sleeve is created: the indicator layer already is the
stock-action feature surface. Unusual Whales has no historical API; when the subscription
resumes, **forward capture is mandatory from day one** (0DTE-capture-store pattern) so UW
features become backtestable with time.

## D4 — Paper venue = Alpaca; live venue = tastytrade (LOCK-028 narrowed, not revoked)

- **tastytrade remains the live-execution charter** exactly per LOCK-028: cert sandbox is
  order-plumbing verification only (24h resets, fake fills, never a paper-protocol record);
  the `env == "cert"` hard-assert and `LiveTradingNotEnabled` stand; LOCK-029 still gates
  any live order path.
- **Alpaca becomes the paper-protocol venue.** `src/optionsr/agents/broker/alpaca_adapter.py`
  implements the same `BrokerAdapter` `@stable_contract` (LOCK-028 v1.0.0, unchanged —
  a second implementation, not a contract change). Constraints: **paper keys only**
  (`ALPACA_PAPER_KEY_ID` / `ALPACA_PAPER_SECRET` via env/`~/.optionsrr/.env`, never
  committed, never logged); the adapter hard-asserts the paper endpoint
  (`paper-api.alpaca.markets`) the same way the tastytrade adapter hard-asserts cert; no
  flag/arg/env bypass. Paper-protocol records (the LOCK-027 §5 Wilson-kill counters) are
  produced ONLY from Alpaca paper fills. Pre-build verification: multi-leg options support
  on Alpaca paper at the account's options level.
- Trader agents (D6) execute on Alpaca paper only.

## D5 — Strategy charter v1 closed; v2 etchings open

The 30 strategies etched under LOCK-023 in `feature_registry/strategy_charter/` are
**CLOSED as the historical v1 charter set** — they remain hash-pinned, immutable, and
untouched (no manifest churn; the drift CI keeps enforcing them). The v2 charter home is
`feature_registry/strategy_charter_v2/{H0,H1,H2,H3}/<system>.yaml`, etched under the same
immutability discipline (hash-pin in `lock_manifest.txt`, amendment-by-decision-record,
LOCK-023's enforcement machinery extended to the new directory). v1 specs are candidate
INPUT material for v2 systems; nothing carries status forward.

## D6 — Trader agents (chartered, build-deferred)

After the pipeline runs unattended, **trader agents** are the runtime layer that manages
paper positions the way the source systems manage trades: GTC entry ladders in the entry
zone, scale-outs at 1.5/2.5 ATR targets, 80%-max-profit credit buybacks,
Wednesday-of-expiry-week exits, "conditions still true?" stops. Paper-only (D4); governed by
the same standing controls (kill file / cap / halt-on-anomaly); every action durably logged.
Live execution by trader agents requires LOCK-029 + human signatures + operator merge.

## D7 — Discretionary-support branch (chartered)

A first-class, chartered product — see `docs/architecture/discretionary_support.md`:

1. **Positioning panel** (SpotGamma/Unusual-Whales hybrid): GEX by strike/expiry, call/put
   walls, zero-gamma, max pain, net premium tide — seeded from the SPX 0DTE gamma dashboard.
2. **System scanner:** the D2 systems evaluated across the chain universe + watchlist
   (squeeze state incl. ideal-squeeze, TM TotalScore, MOMO state, RAF Ready/Aim/arrow,
   channel-%, pivot proximity).
3. **Trade card:** for any scanner hit, the system checklist auto-evaluated + a recommended
   structure from the D3 policy (IV-conditioned debit vs credit, deltas, DTE), entry ladder,
   exits, and sizing suggestion.

**Hard boundary:** recommendations only. The branch is read-only against the lakes and
indicator layer, has NO order entry, NO broker credentials, and NO write path into
`models/registry.yaml` or the research loop's dispositions.

## D8 — Alpha-mining system (chartered)

Systematized candidate generation serving BOTH products: grids over
(system × threshold × structure × book) feeding the existing prereg → campaign → gate loop
for the fund, and surfacing ranked candidates to the operator's watchlist for discretionary
use. Constraints: BH-FDR family-wise control across every grid (already canonical in
`lib/afml/gates.py`), cemetery-aware (never re-mine a cell under moratorium),
trial-manifest-honest (every adjudicated cell increments N). References: the operator's
`github.com/CharlesC63/optionspro-tradestation` (Options Ultra Scanner + ADS mining) —
design doc follows repo access.

## D9 — Indicator layer charter

The canonical indicator layer is `optionsr.indicators.tos` (13 indicators / 225 sub-parts)
+ `optionsr.indicators.tsp` (8 indicators / 112 sub-parts), clean-room, look-ahead-free
(truncation-invariance CI). Import audit 2026-06-09 verified deck-rule conformance, incl.
operator-supplied Squeeze Ultra source (verbatim match). Chartered gap-closure work:
QuantPivots aggregation parameter (WEEK|MONTH|QUARTER); a 21d/252d channel-% indicator
(Layups); Monster MOMO clean-room port pending source upload (else a plainly-named spec
equivalent); EmaFibStack presets `zone_8_13_21` + `fib_full` (+ candidate `raf_8_21_34_55_89`,
inactive); catalog count fix 224 → 225. The legacy 9-indicator OptionsR layer remains frozen
for dead-campaign consumers only.

## Invariants carried forward VERBATIM (the parts that earned their keep)

1. **Three groups, three legal interfaces** (`models/registry.yaml` via promote.py only;
   `LOCK-NN.md` append-only + hash manifest; `@stable_contract` in `contracts.py`).
2. **The ship rule is mechanical:** AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0,
   as operationalized by LOCK-027 (Stage-A/Stage-B, minBTL/UNDERPOWERED, √(events/yr),
   BH-FDR, disjoint-OOS delta-1). Constants live ONLY in `lib/afml/gates.py`.
3. **The Hypothesis agent has zero trading authority.** The deterministic gate is binding;
   the Board is veto-only (LOCK-030 D3).
4. **AFML primitives are not optional** (manual §5, as amended by LOCK-027).
5. **Live capital is human-gated:** `current_live` fails closed for any non-human initiator
   (LOCK-030); LOCK-029 reserved; no live path exists in the codebase (LOCK-028 D4).
6. **Standing controls:** kill file checked top-of-cycle and mid-cycle, per-period promotion
   cap, halt-on-anomaly; the scheduler never self-arms.
7. **Append-only evidence:** activity ledger, prereg-first commits, cemetery with
   moratoria, trial manifest as the DSR denominator.

## Manifest re-pins (governance)

This record is appended to `optionsr_logs/decisions/lock_manifest.txt` (sha256, two-space,
sha256sum-style) per `lock_integrity.yml`. The edited charter docs (`CLAUDE.md`, manual,
catalogs, `three_groups.md`) are NOT hash-pinned — no re-pin needed. No
`feature_registry/strategy_charter/` (v1, pinned) file is touched.

## Cross-references

LOCK-023 (+amendments, closeout) — v1 strategy charter, closed by D5 · LOCK-027 — gate
recalibration (binding, unchanged) · LOCK-028 — tastytrade broker (narrowed by D4 to the
live charter; cert-only assertion unchanged) · LOCK-029 — RESERVED live-risk charter ·
LOCK-030 — autonomous loop (unchanged) · LOCK-031 — trigger dedup (unchanged) · LOCK-032 —
Claude model routing (unchanged) · LOCK-033 — RESERVED universe expansion ·
`optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md` — the phased build plan this charter governs.

## Conditions (revoke / amend if)

- Any book roster change, book addition/removal, or system addition requires a new decision
  record citing LOCK-034.
- If Alpaca paper cannot execute the required multi-leg structures, D4's venue choice is
  re-opened by amendment (candidates: tastytrade paper-protocol simulation against live
  quotes, or another paper venue) — the paper-keys-only / no-live-path constraint is not
  negotiable regardless of venue.
- D6 trader agents and D8 alpha mining may not begin build before Phase 0 hygiene
  (PERSIST-034 / AUDIT-DURABILITY) lands — the evidence chain must be durable before more
  autonomous writers exist.
- If LOCK-033 (universe expansion) lands with tier constraints (T3 bars-only), book specs
  must declare per-tier feature availability; that amendment rides LOCK-033, not this record.

## Signatures (Group C Governance Board)

Constitutional PR — no sleeve advances, `models/registry.yaml` untouched. Per the §6.3
machinery-PR convention, Board review optional; **operator merge ratifies this charter**.
