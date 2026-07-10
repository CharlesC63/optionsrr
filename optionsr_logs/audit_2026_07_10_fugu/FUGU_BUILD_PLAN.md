# FUGU Build Plan — Missing / Partial Items

Each card maps to a blocker or partial verdict in the audit. Sizes: S/M/L.

## B1 — Hermes quant instantiation

- **What:** Create physical `quants/hermes/` from template with `charter.yaml`, detailed name, assigned research family, write scope, memo/soft-signal/strategy subdirs.
- **Paths:** `quants/hermes/charter.yaml`, `quants/hermes/memos/`, `quants/hermes/soft_signals/`, `quants/hermes/strategies/`, `quants/_registry.yaml`.
- **Governing doctrine:** LOCK-040, LOCK-041; operator doctrine “first quant: hermes”.
- **Dependencies:** none.
- **Acceptance:** `scripts/lint_quant_registry.py` and quant charter hook pass; `find quants/hermes -type f` shows charter; charter names family and authority class.
- **Size:** S.

## B2 — H1/H2/H3 charters and zero-DTE charter deprecation

- **What:** Build book/family charter system for H1/H2/H3 and route loop by quant family/book instead of `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`.
- **Paths:** `docs/charters/EDGE_CHARTER_H1_2_4day.md`, `docs/charters/EDGE_CHARTER_H2_weekly.md`, `docs/charters/EDGE_CHARTER_H3_position.md`, `scripts/research/run_loop_cycle.py`, `src/optionsr/agents/research/hypothesis.py`.
- **Governing doctrine:** MP v2 §4/§5, LOCK-034, LOCK-040.
- **Dependencies:** B1.
- **Acceptance:** no production code points to `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`; hermes receives correct charter; tests assert H0 data-blocked, H1/H2/H3 research-active.
- **Size:** M.

## B3 — Autonomous arming policy for zero-typing cycle

- **What:** Replace manual per-cycle arming with policy-controlled scheduler/governor mode that can run hermes without operator typing while still respecting kill/cap/fail-closed controls.
- **Paths:** `scripts/research/run_loop_cycle.py`, `scripts/research/autoroute_daemon.py`, launchd plist, `src/optionsr/agents/research/controls.py`, config policy file.
- **Governing doctrine:** MP v2 goal state; autonomous_loop.md; LOCK-030 controls.
- **Dependencies:** B1, B2.
- **Acceptance:** one command or scheduled daemon can run a cycle without touching `ENABLED`; kill file/cap still halt; `HYPOTHESIS_GENERATIVE` is governed by config/charter, not ad hoc operator flag.
- **Size:** M.

## B4 — Current lake facade unification

- **What:** Make `QueryLake` the only research read path and reconcile it with actual current S3 layout (`_manifests/`, `massive-stocks/`, `massive/`, `orats/`). Replace or deprecate `orats_lake.py` historical month-partition reader.
- **Paths:** `src/optionsr/data/query_lake.py`, `src/optionsr/data/orats_lake.py`, `src/optionsr/ingest/orats/paths.py`, tests under `tests/data/`.
- **Governing doctrine:** LOCK-045 + am-003; operator bucket canon.
- **Dependencies:** S3 layout decision: exact current ORATS normalized prefix.
- **Acceptance:** `grep -R "s3://.*historical/" src/optionsr/data src/optionsr/ingest scripts tests` only returns historical docs or intentionally migrated tests; live `QueryLake` can load ORATS strikes + Massive stocks + Massive indices from canonical bucket.
- **Size:** L.

## B5 — Generic H1/H2/H3 backtest/simulator layer

- **What:** Replace campaign runner’s Strategy 005 and legacy Sleeve A imports with generic simulator interfaces for MP-v2 structures, using current lake facade.
- **Paths:** `src/optionsr/agents/research/campaign_runner.py`, new `src/optionsr/sleeves/H*/...` sims, `src/optionsr/sleeves/_common/`, tests under `tests/agents/research/` and `tests/sleeves/`.
- **Governing doctrine:** LOCK-034, MP §5 gate, Strategy 005 retired doctrine.
- **Dependencies:** B4.
- **Acceptance:** no imports of `optionsr.strategies.strategy_005_vrp_ic_index` or `optionsr.sleeves.A` from research runner; generated/curated H1/H2/H3 edge can backtest from current lake; retired S005 tests moved/archived.
- **Size:** L.

## B6 — Memo chain integration

- **What:** Wire memo composer → empirics → critique → final memo into `run_cycle` before/around backtest/gate as doctrine requires.
- **Paths:** `src/optionsr/agents/research/loop.py`, `src/optionsr/agents/research/memo/*.py`, `scripts/research/run_loop_cycle.py`, report writer.
- **Governing doctrine:** MP v2 autonomous loop; Fable 5 Board/research roles.
- **Dependencies:** B1/B2; model config.
- **Acceptance:** cycle output includes memo artifact before gate; tests assert composer/empirics/critique called; no operator input required.
- **Size:** M.

## B7 — Fable 5 Board correction

- **What:** Align comments/config/report labels from “three-Opus” to Fable 5 primary with permitted fallback; ensure model resolver is defaulting correctly.
- **Paths:** `src/optionsr/agents/research/board.py`, `scripts/research/run_loop_cycle.py`, `config/claude_models.yaml`, `models/registry.yaml`, board prompt files under `.claude/agents/`.
- **Governing doctrine:** LOCK-040 am-002.
- **Dependencies:** none.
- **Acceptance:** grep for “three-Opus” in live code returns none except archived history; smoke test records active model role and fallback reason if used.
- **Size:** S.

## B8 — A1 report owner and implementation

- **What:** Implement broker/promotion A1 report at `optionsr_logs/reports/promotion/<strategy>/A1.md`, fed by gate, Board, prereg, campaign artifacts, and memo.
- **Paths:** new `src/optionsr/agents/broker/reporting.py` or reconciled `src/optionsr/agents/research/reports.py`, `scripts/research/run_loop_cycle.py`, tests.
- **Governing doctrine:** LOCK-029 am-001 A9; MP 2b.
- **Dependencies:** B6; promotion path.
- **Acceptance:** ADVANCE+Board PASS emits A1 in required path; report includes artifact hashes and paper authorization; tests fail if only thin edge report exists.
- **Size:** M.

## B9 — L1→L6 paper orchestrator

- **What:** Build command/daemon that drains `current_paper`/allowlist into L1→L2→L3→L4 Alpaca paper → L5 reconciliation → L6 monitor.
- **Paths:** `src/optionsr/agents/broker/`, `scripts/broker/`, `config/runtime/strategy_allowlist.yaml`, `models/registry.yaml`.
- **Governing doctrine:** LOCK-029 + am-001, LOCK-034 paper trading.
- **Dependencies:** B8 and at least one verified strategy.
- **Acceptance:** dry-run integration test over fake adapter; paper smoke with Alpaca paper creds; L5 state.db records fills; L6 reads state and can emit exit queue; no live Alpaca path.
- **Size:** L.

## B10 — State hygiene archive/reset

- **What:** Archive/empty cemetery, retest queue, edge backlog, generated registry/rejections/discovery inbox for first real cycle, preserving history under `optionsr_logs/archive/...`.
- **Paths:** `data/cemetery.parquet`, `data/cemetery_lifts.yaml`, `optionsr_logs/research/EDGE_BACKLOG.md`, `optionsr_logs/research/retest_queue.md`, `optionsr_logs/discovery_inbox.md`, generated registries.
- **Governing doctrine:** operator directive; D40 operator-only write for decisions/LOCKs; no rm, git mv/archive.
- **Dependencies:** operator ACK; build replacement seed policy.
- **Acceptance:** first-cycle preflight reports empty/intentional state; old state archived; no direct deletion.
- **Size:** M.

## B11 — UW live-only boundary

- **What:** Isolate UW clients/signals from research/backtest import graph; keep only live-side if needed.
- **Paths:** `src/optionsr/indicators/tsp/flow_panel.py`, `src/optionsr/indicators/tsp/dark_pool_levels.py`, `src/optionsr/signals/S_*`, import-linter config/tests.
- **Governing doctrine:** operator doctrine UW live-only.
- **Dependencies:** L1 live/paper signal architecture.
- **Acceptance:** `grep -R "optionsr.data.uw" src/optionsr/agents/research src/optionsr/indicators/tsp scripts/research` returns none; import-linter prevents UW in research.
- **Size:** M.

## B12 — Documentation and prompt cleanup

- **What:** Rewrite/retire stale IBKR/Intrinio/guild/0DTE docs and `.claude` prompts; relabel build-time guilds as Build-Time Quants if retained.
- **Paths:** `.claude/agents/*.md`, `.claude/guild_allowlists.yaml`, docs/manual, docs/architecture stale plans.
- **Governing doctrine:** LOCK-028, LOCK-042, LOCK-045 am-003, D56.
- **Dependencies:** retirement plan phases.
- **Acceptance:** Stage-2 sweeps produce only KEEP historical doctrine hits and archive hits; live prompts no longer tell agents to use IBKR or runtime guilds.
- **Size:** M.
