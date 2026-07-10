# ADS Alpha Mining + Web Scanner — OptionsRR Design (LOCK-034 D7/D8)

> **Universe supersession note (2026-07-10, P0.4):** references below to "the
> 22-ETF chain universe" are as-of this design's date. The universe is now
> predicate-derived (LOCK-048 D2, ratified 2026-07-10): 8,000+ chain-bearing
> tickers per the strikes coverage manifest. Historical text unchanged.

**Date:** 2026-06-10 · **Reference:** operator's private `optionspro-tradestation` repo
(uploaded 2026-06-10; `ads/` 17,023 lines / 40+ modules; `web_scanner/` 7-agent FastAPI
dashboard; `OptionsUltra/` 23,314-line trading bot — NOT in scope, see Exclusions).
**Status:** DESIGN — no build dispatched. Executes the Phase 8/9 slots of
`optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md` under LOCK-034 D7/D8.

---

## 1. What the reference repo contains (audit of relevant parts)

### 1.1 ADS — the alpha-discovery system

| Module | What it does | OptionsRR overlap |
|---|---|---|
| `alpha_miner.py` | DEAP genetic programming over feature columns; WorldQuant-style operator set (`operators.py`: rank, ts_mean/std/rank/argmax/delta/delay, decay_linear, correlation, skew/kurt...); fitness = walk-forward Spearman IC vs forward returns; seed-expression injection | NEW capability |
| `alpha_validator.py` | Sequential 6-gate pipeline: CPCV → DSR → PBO → White's Reality Check / Hansen SPA → walk-forward + regime segmentation → execution stress test; rejects on first failure | Gates 1/2/3 already exist in `lib/afml` (cpcv, dsr, minbtl, gates); 4/6 are NEW |
| `acceptance_gate.py` | Centralized TESTING → CONFIRMED criteria, single `evaluate()` | ≅ LOCK-027 single-source-gate doctrine (theirs, independently invented) |
| `research_ledger.py` | Immutable append-only JSONL of EVERY experiment attempt; status changes appended, never mutated | ≅ trial manifest + activity ledger + prereg discipline |
| `deflated_sharpe.py` | Tracks ALL GP trials; DSR vs E[max SR] under √(2·log N) null | ≅ `lib/afml/dsr.py` — but theirs counts every GP individual as a trial (correct!) |
| `continuous_miner.py` | Scheduled orchestrator: features → candidates → validation → independence check → lifecycle (candidate → validated → promoted → retired) | ≅ research loop shape |
| `decay_monitor.py` | IC-by-lag, hit-rate half-life, PnL-by-entry-delay, PSI feature drift → retirement | NEW; complements Monitor Agent CUSUM family |
| `meta_learner.py` | XGBoost/LGBM ensemble, walk-forward purge+embargo, shallow trees | ≅ manual §5.7 meta-labeler |
| `recommendation_writer.py` + `signal_aggregator.py` | Validated signals → `data/ads_signals/latest.json`, lifecycle active/quarantined/archived; rule-based aggregation | the dashboard hand-off seam |

### 1.2 Web scanner — the discretionary companion

7 async agents + FastAPI WebSocket + vanilla JS, localhost, **"No auto-execution. All
trades are discretionary."** (their README — identical posture to LOCK-034 D7):
`market_data` (Polygon OHLCV/chains/IV-rank) · `technical` (TTM Squeeze + B3 via an
incremental LiveIndicatorEngine) · `flow` (UW flow + dark pool) · `macro` (FRED + VIX term
structure) · `setup` (IV-rank-conditioned trade cards + live Greeks) · `sizer` (Kelly-VIX +
Black-Scholes P&L scenarios) · `orchestrator` (30s loop, WS diff push) · `ads_reader`
(consumes `ads_signals/latest.json`) · **`radar.py` — already replicates the SqueezeUltra
Radar Screen** (26 watchlist groups, three SQZU squeeze tiers, RS%ile, 52W range, regime,
morning briefing).

### 1.3 Exclusions

`OptionsUltra/` (the live-trading bot: brokers, exit monitor, fill simulation) is **out of
scope** — OptionsRR's execution path is chartered separately (tastytrade live / Alpaca
paper, LOCK-028/-034 D4) and nothing from a non-audited bot enters it. The scanner's
Polygon client is **banned** (charter: Massive = canonical bars, ORATS = IV surface; never
Polygon). Concepts are ported clean-room into OptionsRR's contracts; no wholesale vendoring.

---

## 2. Alpha mining in OptionsRR (Phase 9 build spec)

### 2.1 Where mining sits in the governance (the two hard constraints)

1. **Mechanism rule.** OptionsRR's charter: "No mechanism statement → no campaign." GP
   expressions are mechanism-free by construction. Therefore mined alphas DO NOT become
   campaigns or systems directly. Two legal destinations:
   - **Default: meta-labeler feature candidates** (LOCK-034 D2: features confirm, never
     originate). Mined expressions land in `docs/indicators/discovery_inbox.md` and run
     the manual §4 discovery pipeline (≤5/week, non-redundant, non-leaky, 19-test pattern).
   - **Exception: system-candidate elevation.** A mined alpha may be proposed as a trigger
     only inside an existing book/system family AND only with an operator-or-Hypothesis-
     agent-authored mechanism statement. No mechanism → it stays a feature.
2. **Trial honesty.** Every GP individual evaluated is a trial. The miner reports its total
   evaluation count per run; that count feeds the DSR deflation of anything it surfaces
   (the reference repo's `deflated_sharpe.py` does exactly this — adopt the convention).
   Mining runs increment the OptionsRR trial manifest at the RUN level with the per-run
   trial count recorded in the ledger entry.

### 2.2 Architecture (new package `src/optionsr/mining/`, Quants-owned)

```
mining/
  operators.py        # clean-room port of the WorldQuant-style operator set (pure pandas)
  features.py         # feature matrix assembly: 225 tos + 112 tsp sub-parts,
                      #   S-IV ORATS features, Massive bar derivatives — ALL via the
                      #   existing causal layers; no new data paths
  miner.py            # DEAP GP engine (port of alpha_miner.py); seed-expression injection
                      #   from the deck systems' score components
  validator.py        # thin router into lib/afml (LOCK-027 §7: NO hand-rolled verdicts):
                      #   CPCV/DSR/minBTL/BH-FDR from lib/afml; walk-forward + regime
                      #   segmentation + White's RC/SPA added TO lib/afml under a
                      #   Platform-scope LOCK as reported diagnostics first
  ledger.py           # append-only JSONL mining ledger (mirrors research_ledger.py),
                      #   one entry per expression, status appended never mutated
  decay.py            # decay monitor port (IC-by-lag, PSI drift) — runs against
                      #   PROMOTED features and paper-tier systems
  surface.py          # outputs: discovery_inbox candidates + ranked watchlist JSON for
                      #   the dashboard (the ads_signals/latest.json pattern)
```

Runs are operator-scheduled (cron/launchd, ships disabled — same arming discipline as the
research loop). Cemetery-aware: expressions equivalent to a cemeteried edge id (or
correlated > threshold with one under moratorium) are auto-rejected and ledgered as such.

### 2.3 Build sequence (3 PRs)

1. **PR-MINE-01 (M):** `operators.py` + `features.py` + `ledger.py` + hermetic tests
   (operator math vs reference values; feature matrix causality via truncation invariance).
2. **PR-MINE-02 (M):** `miner.py` + `validator.py` routing into `lib/afml`; the White's
   RC/SPA + walk-forward additions to `lib/afml` ride a separate Platform LOCK
   (LOCK-027 §7 keeps gate math single-source).
3. **PR-MINE-03 (S):** `decay.py` + `surface.py` + discovery-inbox/watchlist wiring +
   scheduler entry (disabled) + run-level trial-manifest integration.

Dependencies: Phase-0 hygiene PRs land first (LOCK-034 condition — no new autonomous
writers before the evidence chain is durable). `deap` is a new dependency → LOCK-001
dependency-change protocol.

---

## 3. Discretionary dashboard + scanner (Phase 8 build spec)

**Adopt the reference architecture nearly whole** — it is the proven shape of exactly what
the operator asked for (SpotGamma/UW hybrid + scanner + recommended trades):

```
src/optionsr/dashboard/            # discretionary-support branch (LOCK-034 D7)
  backend/
    main.py                        # FastAPI + WebSocket, localhost only
    agents/
      market_data.py               # Massive lake reader (REPLACES Polygon) + ORATS IV-rank
      technical.py                 # tos/tsp indicators batch per scan cycle (the
                                   #   incremental engine is a later optimization)
      positioning.py               # GEX walls / zero-gamma / max-pain: UW when live,
                                   #   ORATS chain approximations until then
      flow.py                      # UW flow + dark pool (capture-dependent; dark until
                                   #   subscription resumes — and forward-captures per D3)
      macro.py                     # FRED + VIX term structure (port as-is)
      radar.py                     # SqueezeUltra radar port: squeeze tiers, ideal_squeeze,
                                   #   TM TotalScore, MOMO state, RAF Ready/Aim, channel-%,
                                   #   pivot proximity — ALL from optionsr.indicators
      trade_card.py                # setup.py + sizer.py merged: deck checklist auto-eval +
                                   #   D3 structure policy (IV-conditioned debit/credit,
                                   #   deltas, DTE) + entry ladder + exits + Kelly sizing
      mining_reader.py             # ads_reader port: consumes mining/surface.py watchlist
      orchestrator.py              # scan loop + WS diff push
  frontend/                        # vanilla JS, no build step (keep their choice)
```

**Boundary enforcement (D7, structural not just behavioral):** the `dashboard` package
imports only `optionsr.{data,indicators,signals,lib}` read paths — an import-linter
contract forbids `dashboard → agents.broker`, `dashboard → agents.research`, and any
write-capable module. No credentials beyond read-only data keys. Recommendations only.

**Build sequence (3 PRs):** PR-DASH-01 backend skeleton + market_data/technical/radar
agents (works today, lake-only) → PR-DASH-02 trade_card + positioning + macro →
PR-DASH-03 flow + mining_reader + frontend polish. Independent of the mini deployment;
runs on either machine.

---

## 4. What we deliberately do differently from the reference

1. **No Polygon, anywhere.** Massive bars + ORATS surface only (charter hard rule).
2. **One gate, not two.** The reference has its own 6-gate stack; OptionsRR routes every
   verdict through `lib/afml` (LOCK-027 §7). New statistical tests join `lib/afml` as
   diagnostics first, gates only by LOCK.
3. **Mechanism rule supremacy.** The reference promotes mechanism-free alphas to live
   signals; OptionsRR never does — feature-candidate by default, system-candidate only
   with a mechanism statement.
4. **No execution surface.** Their `OptionsUltra` bot, exit monitor, and broker layer are
   excluded wholesale; LOCK-028/-034 own execution.
5. **Lifecycle vocabulary mapped, not duplicated:** their candidate/validated/promoted/
   retired ≅ our discovery-inbox / gate-passed / registry / cemetery — one ledger
   (OptionsRR's), not two.

## 5. Operator decision points before dispatch

1. Approve the 6-PR build split (MINE-01..03, DASH-01..03) and their Phase-0 dependency.
2. `deap` dependency admission (LOCK-001 protocol).
3. White's Reality Check / Hansen SPA into `lib/afml` (Platform LOCK) — diagnostics first?
4. Scanner host + port conventions (their localhost:8765 default is fine).
5. Whether the radar's 26 preset watchlist groups port as-is or start with the 22-ETF
   chain universe + a custom watchlist.
