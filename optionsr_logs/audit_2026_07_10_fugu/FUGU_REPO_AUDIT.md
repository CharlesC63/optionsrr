# FUGU Repository Completion & Cleanup Audit

Date: 2026-07-10  
Repo: `/Users/charleslyding/Documents/Projects/optionsrr`  
Scope: full repository audit against Master Plan v2 + Architecture 2a/2b + operator-fixed doctrine.  
Role: auditor only; no commits; no deletes; retirement actions emitted only as `git mv` plan lines.

## Executive answer

### DELETE / RETIRE
The repo still carries multiple retired substrates that conflict with current doctrine:

1. **IBKR / `ib_async` remnants** in contracts/docs/config/manual/Claude-agent prompts despite LOCK-028 retirement: examples include `src/optionsr/contracts.py:198`, `config/costs.yaml:13`, `docs/manual/OptionsRR_CLAUDE_MANUAL.md:452`, `.claude/agents/lead-runtime.md:3`; LOCK proof: `optionsr_logs/decisions/LOCK-028.md:23`, `optionsr_logs/decisions/LOCK-028.md:26`.
2. **Strategy 005 / iron-condor substrate** is still a live dependency of the research runner: `src/optionsr/agents/research/campaign_runner.py:950`, `src/optionsr/agents/research/campaign_runner.py:966`, while MP says strategy_005 is archaeology: `docs/master_plan/MASTER_PLAN_v2.md:1940`.
3. **Legacy sleeves** (`A`, `A2`, `A_195`, `B1`, `B3`, `D`, `I39`, `I78`, `M`, `MR`, `QB`, `_0DTE`, `S_FLOW_meta`) remain physically present under `src/optionsr/sleeves/`; LOCK-034 retires that roster: `optionsr_logs/decisions/LOCK-034_charter_v2.md:37`, `optionsr_logs/decisions/LOCK-034_charter_v2.md:58`.
4. **0DTE study and zero-DTE scripts/docs/tests** remain and are still referenced by the production loop charter path: `scripts/research/run_loop_cycle.py:57`, `docs/master_plan/MASTER_PLAN_v2.md:429`, `docs/master_plan/MASTER_PLAN_v2.md:431`.
5. **Runtime guild/swarm orchestration** remains in `src/optionsr/agents/swarm/`, `scripts/swarm/`, `tests/swarm/`, and `optionsr_logs/work_orders/`; LOCK-042 retires guild-as-research-authority and runtime guild orchestration: `optionsr_logs/decisions/LOCK-042_retire_guilds.md:1`, `optionsr_logs/decisions/LOCK-042_retire_guilds.md:178`.
6. **Intrinio/stale-bucket docs and legacy lake paths** remain in docs and code; MP D56 says Intrinio is permanently retired and bucket successor is `optionsrr-703-research-569016464204`: `docs/master_plan/MASTER_PLAN_v2.md:2505`, `optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:34`.
7. **UW imports in research/backtest-reachable surfaces** exist in TrendSpider flow/dark-pool indicators and historical signal clients: `src/optionsr/indicators/tsp/flow_panel.py:98`, `src/optionsr/indicators/tsp/dark_pool_levels.py:99`, `src/optionsr/signals/S_FLOW/client.py:33`. Operator doctrine says UW is live-only; TrendSpider `flow_panel.py` and `dark_pool_levels.py` are explicitly excluded.
8. **Local duplicate/stale datasets and caches** are large and mixed: `data/cache/intraday_massive/...` and `data/cache/orats_lake/...` were found in Stage 1/4; bucket-canonical data is in S3 and local caches need governance, not blind retention.

### BUILD
The project is not done. The critical missing build items are:

1. **Instantiate `quants/hermes/` with per-quant charter and family assignment.** Registry says hermes is active (`quants/_registry.yaml:3`, `quants/_registry.yaml:7`), but `find quants` shows only `_registry.yaml` and `_template/*` — no `quants/hermes/` directory or charter.
2. **Replace hardcoded zero-DTE charter/backlog with H1/H2/H3 book charters and quant-family routing.** Production loop still binds `_CHARTER_PATH` to `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`: `scripts/research/run_loop_cycle.py:57`; MP states H1/H2/H3 charters are unbuilt: `docs/master_plan/MASTER_PLAN_v2.md:455`, `docs/master_plan/MASTER_PLAN_v2.md:456`, `docs/master_plan/MASTER_PLAN_v2.md:457`.
3. **Make the autonomous loop truly zero-operator-input.** `run_loop_cycle.py` ships disabled, requires an enable flag, and generative mode is a separate operator flag: `scripts/research/run_loop_cycle.py:2`, `scripts/research/run_loop_cycle.py:5`, `scripts/research/run_loop_cycle.py:8`, `scripts/research/run_loop_cycle.py:280`, `scripts/research/run_loop_cycle.py:283`.
4. **Rewire campaign/backtest to a generic, MP-v2-compliant simulator stack.** Current runner imports retired Strategy 005 + legacy Sleeve A sims: `src/optionsr/agents/research/campaign_runner.py:950`, `src/optionsr/agents/research/campaign_runner.py:966`, `src/optionsr/agents/research/campaign_runner.py:973`.
5. **Reconcile current research-lake read paths.** Current S3 top-level contains `_manifests/`, `massive-stocks/`, `massive/`, `orats/`, but `orats_lake.py` still documents/reads `historical/` month partitions (`src/optionsr/data/orats_lake.py:8`, `src/optionsr/data/orats_lake.py:81`). `query_lake.py` claims to be the sole facade (`src/optionsr/data/query_lake.py:2`, `src/optionsr/data/query_lake.py:4`) and expects `orats-strikes/by-ticker/` (`src/optionsr/data/query_lake.py:73`, `src/optionsr/data/query_lake.py:316`); those surfaces need a single current contract.
6. **Integrate memo composer/critique/empirics into the live cycle.** Memo modules exist, but `run_cycle` only writes prereg/report and never calls composer/critique/empirics; `LoopConfig.report_fn` comments show report-only path (`src/optionsr/agents/research/loop.py:57`-`src/optionsr/agents/research/loop.py:60`).
7. **Clarify Board model doctrine drift.** Loop/board comments still say “three-Opus” (`scripts/research/run_loop_cycle.py:20`, `src/optionsr/agents/research/board.py:1`), while LOCK-040 am-002 says Board roles are Fable 5 primary (`optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:34`, `optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:39`, `optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:42`).
8. **Build A1/A2 reporting under `agents/broker/reporting.py` or reconcile ownership.** Research `reports.py` writes edge reports (`src/optionsr/agents/research/reports.py:3`, `src/optionsr/agents/research/reports.py:58`); LOCK-029 expects A1 at `optionsr_logs/reports/promotion/<strategy>/A1.md` (`optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:180`), but no `src/optionsr/agents/broker/reporting.py` was found.
9. **Finish and orchestrate L1→L6 paper ladder.** Architecture 2b marks L1 unbuilt, L2 partial, L3 mismatch, L6 partial (`docs/architecture/optionsrr_arch_2b_live.dot:20`-`docs/architecture/optionsrr_arch_2b_live.dot:25`); code has pieces but no end-to-end runner from current_paper → L1→L6→Alpaca paper.
10. **Empty/archive state hygiene queues before first real cycle.** `data/cemetery.parquet` exists with 18 rows (probe), `EDGE_BACKLOG.md` is 257 lines and zero-DTE/legacy flavored, and retest/discovery state exists. First cycle should start with intentionally archived cemetery/retest/backlog, not accidental stale queues.

### LOOP
**Verdict: BROKEN for the requested zero-typing hermes cycle.** The repo can import core modules with `PYTHONPATH=src`, and the disabled loop exits safely, but hermes cannot autonomously invent → memo → backtest → gate → Board → A1 → paper trade without operator typing because:

- hermes is registered but not physically instantiated (`quants/_registry.yaml:3`; no `quants/hermes/` from `find quants`);
- the loop self-disables and generative mode is off by default (`scripts/research/run_loop_cycle.py:2`, `scripts/research/run_loop_cycle.py:283`);
- the production charter path is still zero-DTE (`scripts/research/run_loop_cycle.py:57`);
- the backtest runner depends on retired Strategy 005 / iron condor / Sleeve A (`src/optionsr/agents/research/campaign_runner.py:950`, `src/optionsr/agents/research/campaign_runner.py:966`, `src/optionsr/agents/research/campaign_runner.py:973`);
- A1 ownership is not implemented in broker reporting (`src/optionsr/agents/research/reports.py:3`, `optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:180`);
- L1→L6 has no verified end-to-end orchestrator into Alpaca paper, even though adapters exist (`docs/architecture/optionsrr_arch_2b_live.dot:20`-`docs/architecture/optionsrr_arch_2b_live.dot:25`).

---

## Stage 0 — Provenance

- Start HEAD: `f498da4` (`stage0_provenance_raw.txt`).
- Dirty tree at start: `PROGRESS.md` modified; eight untracked memo files under `optionsr_logs/memos/` (`stage0_provenance_raw.txt`). This is a finding: uncommitted operator/build work must be triaged before retirement/build PRs.
- Audit output directory created: `optionsr_logs/audit_2026_07_10_fugu/`.
- End HEAD verified later in Stage 6.

## Anchor proof-of-read

Representative `grep -Hn` proof lines; full proof is in `anchor_proof_greps.txt` and `anchors_full_read.txt`.

| Anchor | Proof line |
|---|---|
| Master Plan v2 | `docs/master_plan/MASTER_PLAN_v2.md:47:## §1 — Thesis` |
| Quant Army Charter | `docs/master_plan/QuantArmyCharter_v1_1.md:1:# OptionsRR — Quant Army Charter` |
| Arch 2a | `docs/architecture/optionsrr_arch_2a_research.dot:3:  label=<<B>Diagram 2a — Research &amp; Approve side (Quant Army)</B>...` |
| Arch 2b | `docs/architecture/optionsrr_arch_2b_live.dot:3:  label=<<B>Diagram 2b — Commit &amp; Run side</B>...` |
| Autonomous loop | `docs/architecture/autonomous_loop.md:1:# Autonomous research loop (LOCK-030)` |
| Broker | `docs/architecture/broker.md:1:# Broker integration — tastytrade (LOCK-028)` |
| Three groups retired context | `docs/architecture/three_groups.md:31:| **Lead-Runtime** | ... IBKR retired ... |` |
| LOCK-028 | `optionsr_logs/decisions/LOCK-028.md:23:### D1 — Broker change to tastytrade; IBKR/\`ib_async\` retired` |
| LOCK-029 + am-001 | `optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:46:| **L1 Intent** | deterministic | unbuilt |` |
| LOCK-034 | `optionsr_logs/decisions/LOCK-034_charter_v2.md:37:## D1 — Sleeve taxonomy v2: four holding-period books; the chart-timeframe roster is RETIRED` |
| LOCK-036 | `optionsr_logs/decisions/LOCK-036_generated_manifest_durability.md:1:# LOCK-036 — The generated-family counter must be git-durable, monotonic, and fail-closed` |
| LOCK-038 | `optionsr_logs/decisions/LOCK-038_folded_into_LOCK-040.md:1:# LOCK-038 — folded into LOCK-040` |
| LOCK-040 | `optionsr_logs/decisions/LOCK-040_per_quant_charter.md:1:# LOCK-040 — Per-quant charter rule (and LLM authority boundary, folded)` |
| LOCK-040 am-001 | `optionsr_logs/decisions/LOCK-040_amendment_001_research_governance.md:7:**Authority:** Master Plan v2 §4 ...` |
| LOCK-040 am-002 | `optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:1:# LOCK-040 Amendment 002 — Fable 5 Reactivation...` |
| LOCK-041 | `optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:1:# LOCK-041 — Quant army infrastructure (git worktree per quant)` |
| LOCK-042 | `optionsr_logs/decisions/LOCK-042_retire_guilds.md:1:# LOCK-042 — Retire guild-as-org-unit` |
| LOCK-043 | `optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8:**Status:** RETIRED ...` |
| LOCK-045 | `optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:34:1. **Canonical bucket name:** \`optionsrr-703-research-569016464204\`.` |
| LOCK-046 | `optionsr_logs/decisions/LOCK-046_regime_feature_surface.md:20:Regime Feature Surface (Role 2)...` |
| Bucket SOT | `src/optionsr/lib/buckets.py:13:    "optionsrr-703-research-569016464204",` |

LOCK-044 is absent as a file. Four-probe evidence is in the ACK/pre-run captures and `stage2_k46_probes.txt`; content references mention LOCK-044 only as provisional/future.

## Stage 1 — Full-tree inventory

Raw inventory: `stage1_inventory.txt` (1,105 lines).  
Size/capture inventory: `stage1_du.txt`.

Notable folder counts (`stage4_folder_inventory.txt`):

| Folder | File count | Verdict |
|---|---:|---|
| `src/optionsr/data` | 59 | REFACTOR: current lake facade vs older historical/orats paths conflict. |
| `src/optionsr/indicators` | 168 | REFACTOR: keep ToS/TSP except UW-touching TSP files; traditional TA catalog lacks generated code. |
| `src/optionsr/signals` | 96 | DISCUSS/REFACTOR: many UW live-only clients; must not be research/backtest reachable. |
| `src/optionsr/sleeves` | 106 | MIXED: keep H0/H1/H2/H3 scaffolds, `_common`, `_regime`; retire legacy sleeves. |
| `src/optionsr/strategies` | 6 | RETIRE strategy_005 implementation/archaeology once runner is refactored. |
| `src/optionsr/sims` | 34 | RETIRE zero-DTE study substrate. |
| `scripts` | 122 | MIXED: retire `strategy_005`, `zero_dte`, `swarm`; refactor lake scripts. |
| `tests` | 947 | MIXED: tests for retired code retire/archive with code; current broker/research tests stay. |

Duplicate-data probe: no exact duplicate basename+size surfaced in bounded roots; large local caches are concentrated under `data/cache/intraday_massive/SPY/1m/...` and `data/cache/orats_lake/historical/SPY/strikes/...` (`stage_duplicate_bounded.txt`). Treat local caches as DISCUSS/ARCHIVE, not canonical source.

## Stage 2 — Retired-substrate sweep tables

Raw grep table: `stage2_sweeps_raw.txt`; K46 four-probe table: `stage2_k46_probes.txt`.

| Sweep | Hit count (approx raw lines) | Classification | Examples |
|---|---:|---|---|
| IBKR / `ib_async` / Interactive Brokers | 55 | RETIRE/REFACTOR | `src/optionsr/contracts.py:198`, `config/costs.yaml:17`, `docs/manual/OptionsRR_CLAUDE_MANUAL.md:452`, `.claude/agents/lead-runtime.md:3`. Keep only historical doctrine citations. |
| Intrinio | 52 | RETIRE docs/scripts references unless preserved as historical doctrine | MP D56 says permanent retirement: `docs/master_plan/MASTER_PLAN_v2.md:2505`; stale implementation references in historical docs/code need cleanup. |
| Stale buckets `optionsrr-research-lake` / `optionsrr-data-*` | 102 | REFACTOR/RETIRE | LOCK-045 am-003 canonical bucket line: `optionsr_logs/decisions/LOCK-045_amendment_003_bucket_successor.md:34`; code/docs still mention old buckets. |
| Strategy 005 / VRP IC / iron condor | 143 | RETIRE after replacing imports | Live runner imports S005: `src/optionsr/agents/research/campaign_runner.py:950`, `src/optionsr/agents/research/campaign_runner.py:966`. |
| UW imports/calls in src/scripts | 34 | CRITICAL REFACTOR/RETIRE if research/backtest-reachable | TSP flow/dark pool and `signals/S_*` import `optionsr.data.uw`; UW is live-only. |
| Guild runtime substrate | 160 | RETIRE runtime swarm; relabel build-time doctrine only | `src/optionsr/agents/swarm/queue.py:12`; LOCK-042 retirement lines. |
| zero_dte / 0DTE excluding sims | 161 | RETIRE/ARCHIVE study + scripts + tests; keep H0 as data-blocked book only | Production loop still points at zero-DTE charter: `scripts/research/run_loop_cycle.py:57`. |

## Stage 3 — Autonomous loop trace

### Spawn — BROKEN for zero typing

- Actual entry: `scripts/research/run_loop_cycle.py` (651 lines).
- It ships disabled and requires operator arming: `scripts/research/run_loop_cycle.py:2`, `scripts/research/run_loop_cycle.py:5`, `scripts/research/run_loop_cycle.py:8`.
- It also requires Anthropic credentials when armed: `scripts/research/run_loop_cycle.py:27`.
- Proper import/run requires `PYTHONPATH=src`; direct mandated uv invocation without PYTHONPATH failed (`stage_smoke_imports.txt`), but `PYTHONPATH=src ~/.local/bin/uv run --no-sync python scripts/research/run_loop_cycle.py` exits cleanly disabled (`stage_smoke_imports_with_path.txt`).

Verdict: **BROKEN** for mission wording “ZERO operator typing.” Build an always-scheduled-but-governed autonomous runner with policy-based arming, or define a one-time operator arming ceremony outside the first cycle requirement.

### Invent — PARTIAL/BROKEN

- `ClaudeHypothesisAgent` supports generative mode: `src/optionsr/agents/research/hypothesis.py:118`, `src/optionsr/agents/research/hypothesis.py:123`, `src/optionsr/agents/research/hypothesis.py:227`.
- Generative mode only fires when explicitly enabled and after curated backlog logic: `scripts/research/run_loop_cycle.py:277`, `scripts/research/run_loop_cycle.py:283`; `src/optionsr/agents/research/hypothesis.py:240`, `src/optionsr/agents/research/hypothesis.py:244`.
- `generated_hypothesis.py` validates against inventory and strict schema: `src/optionsr/agents/research/generated_hypothesis.py:685`, `src/optionsr/agents/research/generated_hypothesis.py:704`, `src/optionsr/agents/research/generated_hypothesis.py:1046`.
- But hermes physical identity is missing: `quants/_registry.yaml:3`, `quants/_registry.yaml:7`; `find quants` has no `quants/hermes/`.

Verdict: **BROKEN** for hermes. The machinery is partial, but hermes cannot act as an autonomous quant with detailed name/family charter.

### Memo — PARTIAL/MISSING integration

- Memo modules exist under `src/optionsr/agents/research/memo/` (composer, critique, empirics, literature, charts), captured in `stage3_file_map.txt` and `stage3_full_reads.txt`.
- The live `run_cycle` does prereg → campaign → gate → board/report; it does not call memo composer/critique/empirics before gate. The report function is merely `report_fn` (`src/optionsr/agents/research/loop.py:57`-`src/optionsr/agents/research/loop.py:60`) and production binds `write_edge_report` (`scripts/research/run_loop_cycle.py:462`, `scripts/research/run_loop_cycle.py:525`).

Verdict: **PARTIAL**: code exists, but memo chain is not the binding cycle stage requested.

### Backtest — BROKEN

- Runner dispatch has finite structures (`src/optionsr/agents/research/campaign_runner.py:74`-`src/optionsr/agents/research/campaign_runner.py:83`), not a generic strategy fabric.
- It imports retired Strategy 005 massive loader and iron-condor sim: `src/optionsr/agents/research/campaign_runner.py:950`, `src/optionsr/agents/research/campaign_runner.py:966`.
- It imports legacy Sleeve A sims: `src/optionsr/agents/research/campaign_runner.py:973`, `src/optionsr/agents/research/campaign_runner.py:978`, `src/optionsr/agents/research/campaign_runner.py:983`, `src/optionsr/agents/research/campaign_runner.py:988`, `src/optionsr/agents/research/campaign_runner.py:993`, `src/optionsr/agents/research/campaign_runner.py:998`.
- `orats_lake.py` reads old `historical/` shape: `src/optionsr/data/orats_lake.py:8`, `src/optionsr/data/orats_lake.py:81`, while current bucket listing showed `_manifests/`, `massive-stocks/`, `massive/`, `orats/` (`stage_s3_probe.txt`).
- `query_lake.py` claims sole read path: `src/optionsr/data/query_lake.py:2`, `src/optionsr/data/query_lake.py:4`.

Verdict: **BROKEN** until simulator/data interfaces are rebuilt over the current bucket and H1/H2/H3 structures.

### Gate — READY/PARTIAL

- Gate centralizes thresholds in AFML: `src/optionsr/lib/afml/gates.py:77`; research gate imports display thresholds from lib: `src/optionsr/agents/research/gate.py:25`.
- Generated-family fail-closed counter is wired: `scripts/research/run_loop_cycle.py:220`, `scripts/research/run_loop_cycle.py:235`, `scripts/research/run_loop_cycle.py:246`, and `src/optionsr/agents/research/generated_manifest.py:258`-`src/optionsr/agents/research/generated_manifest.py:260`.

Verdict: **READY as a deterministic gate**, but dependent on backtest/campaign correctness.

### Board — PARTIAL / doctrine drift

- Three reviewers are wired as auditor/tester/risk: `scripts/research/run_loop_cycle.py:475`-`scripts/research/run_loop_cycle.py:477`.
- Board writes hash-log records: `src/optionsr/agents/research/board.py:113`, `src/optionsr/agents/research/board.py:163`, `src/optionsr/agents/research/board.py:164`.
- Board still describes “three-Opus” (`src/optionsr/agents/research/board.py:1`; `scripts/research/run_loop_cycle.py:20`) while Fable 5 primary is doctrine: `optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:34`, `optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:42`.

Verdict: **PARTIAL**. Functional skeleton exists; labels/config must be Fable 5-correct and first-cycle prompts must map to Fable-5 Board roles.

### Report / A1 — BROKEN

- Research reports write `optionsr_logs/reports/<edge>_<date>.md`: `src/optionsr/agents/research/reports.py:3`, `src/optionsr/agents/research/reports.py:58`.
- LOCK-029 expects A1 under `optionsr_logs/reports/promotion/<strategy>/A1.md`: `optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:180`.
- No `src/optionsr/agents/broker/reporting.py` present in file map.

Verdict: **BROKEN** for A1 report emission.

### Promote — PARTIAL / side-effect concern

- Research loop calls `promote.py` in-process: `scripts/research/run_loop_cycle.py:150`-`scripts/research/run_loop_cycle.py:158`, `scripts/research/run_loop_cycle.py:170`-`scripts/research/run_loop_cycle.py:180`.
- `promote.py` commits registry updates: `scripts/promote.py:513`, `scripts/promote.py:518`, `scripts/promote.py:731`-`scripts/promote.py:734`.
- This is compatible with existing loop design, but conflicts with auditor D55 only if an auditor runs it; the system itself may need a post-D55 review of autonomous commits vs operator-hand-commit doctrine.

Verdict: **PARTIAL/DISCUSS**. For first autonomous cycle, clarify whether loop may commit evidence/registry or must emit operator-merge artifacts only.

### Paper — PARTIAL/BROKEN end-to-end

- Architecture 2b says L1 unbuilt, L2 partial, L3 “does not exist”/unbuilt, L4 built, L5 built, L6 partial: `docs/architecture/optionsrr_arch_2b_live.dot:20`-`docs/architecture/optionsrr_arch_2b_live.dot:25`.
- Current code has L1/L2/L3/L4/L5/L6 files and Alpaca paper adapter (`src/optionsr/agents/broker/alpaca_adapter.py:1`, `src/optionsr/agents/broker/intent.py:1`, `src/optionsr/agents/broker/risk.py:1`, `src/optionsr/agents/broker/monitor.py:1`), so docs are stale in places.
- Still missing: a verified orchestrator that takes `models/registry.yaml current_paper` → `config/runtime/strategy_allowlist.yaml paper:` → L1→L2→L3→L4 Alpaca paper → L5 reconciliation → L6 monitor.

Verdict: **PARTIAL/BROKEN end-to-end**.

### State hygiene — BLOCKING

- `data/cemetery.parquet` exists and probe read 18 rows (`stage_cemetery_probe.txt`).
- `data/cemetery_lifts.yaml` contains operator-owned lifts (`stage_state_files.txt`).
- `optionsr_logs/research/EDGE_BACKLOG.md` is 257 lines and still mentions 0DTE/UW/iron-condor structures (`stage_state_files.txt`).

Verdict: **BLOCKING** for a clean first real cycle. Archive/empty queues intentionally first.

## Stage 4 — Per-folder verdicts

| Folder / surface | Verdict | Evidence |
|---|---|---|
| `src/optionsr/data/` | REFACTOR | `query_lake.py` sole facade (`src/optionsr/data/query_lake.py:2`) conflicts with older `orats_lake.py` historical read shape (`src/optionsr/data/orats_lake.py:8`). |
| `src/optionsr/data/historical/` | DISCUSS/REFACTOR | Contains old historical writers/proxies; many still point to `/historical/`; must align with current bucket and vendor doctrine. |
| `src/optionsr/indicators/tos/` | KEEP | Research vendors include ToS indicators; no retirement finding in sweeps. |
| `src/optionsr/indicators/tsp/` | MIXED | Keep TrendSpider non-UW indicators; RETIRE/ISOLATE `flow_panel.py` and `dark_pool_levels.py` because they import UW (`src/optionsr/indicators/tsp/flow_panel.py:98`, `src/optionsr/indicators/tsp/dark_pool_levels.py:99`). |
| Traditional TA catalog | BUILD | Operator doctrine says catalog exists but code not generated; no complete H1/H2/H3 use. |
| `src/optionsr/signals/` | REFACTOR | Signal clients import UW; live-only wall needed (`src/optionsr/signals/S_FLOW/client.py:33`). |
| `src/optionsr/sleeves/H0/H1/H2/H3` | KEEP/BUILD | LOCK-034 canonical books (`optionsr_logs/decisions/LOCK-034_charter_v2.md:47`-`optionsr_logs/decisions/LOCK-034_charter_v2.md:50`); H1/H2/H3 need charters and generated code. |
| `src/optionsr/sleeves/_regime` | BUILD/KEEP | LOCK-046 regime surface; incomplete custom classifier per operator. |
| `src/optionsr/sleeves/A*`, `B*`, `D`, `I*`, `M*`, `QB`, `_0DTE`, `S_FLOW_meta` | RETIRE | LOCK-034 roster retired (`optionsr_logs/decisions/LOCK-034_charter_v2.md:58`); physical dirs listed in Stage 4. |
| `src/optionsr/strategies/strategy_005_vrp_ic_index` | RETIRE after refactor | MP treats as archaeology (`docs/master_plan/MASTER_PLAN_v2.md:1940`); campaign runner still imports it (`src/optionsr/agents/research/campaign_runner.py:950`). |
| `src/optionsr/agents/research/` | REFACTOR/BUILD | Loop skeleton exists; hardcoded zero-DTE, generative off, memo/A1 missing. |
| `src/optionsr/agents/broker/` | BUILD | Many pieces exist; no verified L1→L6 paper orchestrator/reporting. |
| `src/optionsr/agents/swarm/` | RETIRE | Runtime guild orchestration retired; Stage 2 guild hits. |
| `src/optionsr/sims/` | RETIRE | Zero-DTE study retired; Stage 2 zero_dte hits. |
| `scripts/research/` | REFACTOR | `run_loop_cycle.py` is core but disabled and zero-DTE-bound. |
| `scripts/strategy_005/` | RETIRE | Tests/scripts tied to retired S005. |
| `scripts/zero_dte/` | RETIRE | Retired 0DTE capture/study scripts. |
| `scripts/swarm/` | RETIRE | Retired runtime guild orchestration. |
| `scripts/broker/` | KEEP/BUILD | Broker verification useful; ensure no IBKR references. |
| `tests/strategies/test_strategy_005_*` | RETIRE with S005 | Stage 2 hit table. |
| `tests/sims`, `tests/zero_dte` | RETIRE with 0DTE | Stage 4 zero-DTE exact evidence. |
| `tests/swarm` | RETIRE with swarm | Stage 4 swarm file list. |
| `config/runtime/strategy_allowlist.yaml` | KEEP/BUILD | Required for paper ladder; currently needs first strategy population. |
| `config/costs.yaml` | KEEP/REFACTOR | LOCK-005 SOT; IBKR labels stale but cost model needed. |
| `.claude/agents/*.md` | REFACTOR | Lead prompts still mention guild/IBKR; relabel build-time quants and remove IBKR. |
| `.claude/guild_allowlists.yaml` | DISCUSS/REFACTOR | Build-time allowlists may remain but relabel per doctrine. |
| `models/` | KEEP/BUILD | Registry is promotion SOT; no live strategies yet. |
| `feature_registry/` | MIXED | Retire S005 cards; keep H0-H3 strategy charter v2 and current cards. |
| `worktrees/` | DISCUSS/ARCHIVE | Shallow inventory only; large/opaque. Needs operator triage. |
| `docs/manual`, old architecture/design/handoffs | REFACTOR/ARCHIVE | Many stale IBKR/Intrinio/guild/0DTE references; keep LOCK history immutable. |

## Summary tally

Approximate classification by major surfaces:

- KEEP: bucket SOT, AFML gate, cost SOT, broker adapters, H0-H3 shells, ToS indicators, non-UW TSP indicators, regime surface scaffolding, current research loop skeleton.
- REFACTOR: research loop, generated hypothesis routing, campaign runner, data lake readers, Board labels/model config, reports/A1 ownership, `.claude` build-time role docs, signal live-only walls.
- RETIRE/ARCHIVE: IBKR remnants, Strategy 005 and tests/scripts/cards, zero-DTE study/scripts/tests/docs, legacy sleeves, runtime swarm/guild orchestration, stale Intrinio/stale-bucket implementation docs.
- BUILD: hermes worktree/charter, H1/H2/H3 charters, generic sims/backtest layer, A1 reporting, L1→L6 paper orchestrator, state hygiene archive, traditional TA generated code, regime classifier completion.

## TOP 10 BLOCKERS to first autonomous hermes cycle

Every blocker below is grounded in Stage-3 loop/file evidence:

1. **Loop is not zero-operator:** ships disabled and requires `ENABLED`/env arming; generative requires `HYPOTHESIS_GENERATIVE`. Evidence: `scripts/research/run_loop_cycle.py:2`, `scripts/research/run_loop_cycle.py:5`, `scripts/research/run_loop_cycle.py:8`, `scripts/research/run_loop_cycle.py:283`.
2. **hermes has no physical quant home/charter:** registry active but no `quants/hermes/`. Evidence: `quants/_registry.yaml:3`, `quants/_registry.yaml:7`, `stage4_folder_evidence.txt` find output.
3. **Production charter is still zero-DTE:** loop binds `_CHARTER_PATH` to `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`. Evidence: `scripts/research/run_loop_cycle.py:57`; MP says H1/H2/H3 charters unbuilt at `docs/master_plan/MASTER_PLAN_v2.md:455`-`:457`.
4. **Backtest engine depends on retired S005/iron-condor/Sleeve A:** Evidence: `src/optionsr/agents/research/campaign_runner.py:950`, `src/optionsr/agents/research/campaign_runner.py:966`, `src/optionsr/agents/research/campaign_runner.py:973`.
5. **Data lake read paths are inconsistent with current bucket/layout:** Evidence: `src/optionsr/data/orats_lake.py:8`, `src/optionsr/data/orats_lake.py:81`, `src/optionsr/data/query_lake.py:2`, S3 listing in `stage_s3_probe.txt`.
6. **Memo chain is not wired into `run_cycle`:** Evidence: `src/optionsr/agents/research/loop.py:57`-`:60`, `scripts/research/run_loop_cycle.py:525`; memo modules are not called in cycle trace.
7. **A1 report emission missing:** Research report path is generic edge report (`src/optionsr/agents/research/reports.py:3`, `src/optionsr/agents/research/reports.py:58`); LOCK expects A1 path (`optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md:180`); no broker reporting file found.
8. **Board model/comments drift from Fable 5 doctrine:** Evidence: `scripts/research/run_loop_cycle.py:20`, `src/optionsr/agents/research/board.py:1`; Fable 5 doctrine `optionsr_logs/decisions/LOCK-040_amendment_002_fable5_reactivation.md:34`, `:42`.
9. **Paper ladder lacks verified end-to-end runner:** Architecture/code mismatch and no command path from promotion to Alpaca paper. Evidence: `docs/architecture/optionsrr_arch_2b_live.dot:20`-`:25`, broker code import map in `stage3_file_map.txt`.
10. **State hygiene is dirty:** cemetery/backlog/retest/discovery state not empty/archived. Evidence: `data/cemetery.parquet` probe in `stage_cemetery_probe.txt`; `optionsr_logs/research/EDGE_BACKLOG.md` in `stage_state_files.txt`; loop skips/retests/cemeteries from these paths (`src/optionsr/agents/research/loop.py:332`-`:338`).

## Stage 6 self-check

- TOP 10 re-read: all blockers have file:line or named raw-capture evidence.
- No source files, operator-only decision files, or root LOCK files were edited.
- No `git mv`, `rm`, or commit executed.
- End HEAD recorded in `stage6_self_check.txt`.
