# PR-CLEAN-004 IMPACT SCOPE PROBE — forensic report

- **Repo:** ~/Documents/Projects/optionsrr, main @ `f498da4f6c4e9a2a1c16a5d3cabc3cfbd9a3054f`
- **Probe date:** 2026-07-09 (evening ET)
- **Method:** all prescriptive bucket probes run inline (raw output retained); judgment layer via
  22-agent read-only classification workflow (12 classifiers → 9 adversarial verifiers → 1
  completeness critic; `wf_15c8233a-155`, 0 errors, 472 tool calls). Read-only throughout —
  zero repo writes, zero git/CI touches.
- **HALT check:** **No halt-grade evidence.** All 12 classifiers returned empty
  `halt_grade_evidence` — no *working* live-production consumer contradicts any stated
  retirement. Every S005-dependent surface is BROKEN-LATENT (fails when exercised), not
  working-live. However, the probe's single most important structural finding is directly
  below, because it reshapes PR-CLEAN-004 from "delete sweep" to "rehome + delete sweep."

---

## ⚠ Headline finding — S005 hid two shared utilities; live code still needs them

The S005 package deletion (PR-CLEAN-002) removed two modules that were **de-facto shared
infrastructure**, not strategy code:

1. **`massive_loader.py`** (`load_massive_panel`, `MassiveLoadError`) — the canonical
   RAW-bars panel loader. Live-tree code that still imports it from the deleted path:
   - `src/optionsr/data/adjusted.py:50` (TOP-LEVEL → whole module unimportable today; verified by execution: `ModuleNotFoundError` at line 50)
   - `src/optionsr/agents/research/campaign_runner.py:950` (lazy; live research loop — instantiated with no injected loaders at `scripts/research/run_loop_cycle.py:507`; comment at :948 documents the deliberate RAW-not-adjusted spot invariant)
   - `src/optionsr/sleeves/_bars.py:65` (lazy; the PR-SYS-CORE-042 daily-bars seam consumed top-level by fixed-roster H-book primaries: `H2/weekly_wires/primary_model.py:41`, `H2/raf_full/primary_model.py:39`, `H3/squeeze_ultra/primary_model.py:35`)
   - `scripts/audit_research_lake.py:55` (lazy; documented operator tool, `docs/architecture/data_dictionary.md:11,137`)
   - `tests/data/test_lake_conventions.py:66` (ungated, CI-skipped live-S3 test)
   The only surviving copy is `optionsr_logs/archaeology/strategy_005/src_strategy_005_vrp_ic_index/massive_loader.py`
   (336 lines). Relocation is clean: its only intra-repo imports are `optionsr.ingest.massive.paths`
   and `optionsr.ingest.massive.schemas`, both alive.
2. **`iron_condor_sim.py`** (`simulate_iron_condor_pnl`) — the short-premium simulator.
   `campaign_runner.py:966` (`_default_ic_sim`) imports it from the deleted path, and it is
   wired into the live loop via the sim dispatch: `campaign_runner.py:75:
   "iron_condor": ("_ic_sim", "_default_ic_sim")`. `tests/agents/research/test_dispatch_table.py:39`
   asserts `iron_condor` is present. Doctrine still advertises it:
   `docs/architecture/autonomous_loop.md:130` ("reusing the proven simulators — `iron_condor_sim` …").
   Only copy: archaeology. **Rehoming `massive_loader` does NOT fix this** — it is a separate module.

**Consequence:** PR-CLEAN-004 must pick ONE rehome target for `load_massive_panel`/`MassiveLoadError`
(e.g. `src/optionsr/data/massive_loader.py`; `campaign_runner.py:949` explicitly rules out
`optionsr.data.massive`, the vendor HTTP client) and decide the iron-condor fate (rehome the sim
vs retire the structure from `_SIM_DISPATCH`). A single `adjusted.py` repair transitively heals
7 of the 12 revive-candidate gated tests in one stroke. Do NOT substitute
`massive_bars_lake.load_raw_bars` — different lake, different contract (that swap is the
PR-UNIVERSE-EXPAND-038 migration, not this un-break).

---

## Bucket 1 — S005 (strategy_005_vrp_ic_index)

### Package/scripts dirs
ALREADY-GONE from live tree; archived copies exist:
```
ls src/optionsr/strategies/strategy_005_vrp_ic_index/  → No such file or directory
ls scripts/strategy_005/                               → No such file or directory
find src/optionsr/strategies -name "*strategy_005*" -o -name "*vrp_ic*"  → (empty)
```
`ls src/optionsr/strategies/` → only `__init__.py` (0 lines) + `validator.py`. Archive:
`optionsr_logs/archaeology/strategy_005/{src_,tests_,scripts_,optionsr_logs_}strategy_005*`.
K46 four-probe complete (exact path, basename find, dir find, symbol grep — symbol grep hits only
archaeology + the live-tree importers below).

### Non-test importers (live tree; all BROKEN today; excludes archaeology)
| File:line | Import level | Liveness | Classification |
|---|---|---|---|
| `src/optionsr/data/adjusted.py:50` | TOP-LEVEL | BROKEN-LATENT (module unimportable) | SURGICAL |
| `src/optionsr/agents/research/campaign_runner.py:950` | function (`_default_underlying_loader`) | LIVE loop, breaks at call | SURGICAL |
| `src/optionsr/agents/research/campaign_runner.py:966` | function (`_default_ic_sim`) | LIVE loop, breaks at sim time | SURGICAL |
| `src/optionsr/sleeves/_bars.py:65` | function (`_default_panel_loader`) | BROKEN-LATENT (H2/H3 primaries) | SURGICAL |
| `scripts/audit_research_lake.py:55` | function (`main`) | BROKEN-LATENT operator tool | SURGICAL |
| `scripts/eod_backtester_greenlight.py:73,78,81,84,87` | TOP-LEVEL ×5 | DEAD (one-shot PR-3 harness, GH #121; deliverable memo persisted `optionsr_logs/audits/EOD_BACKTESTER_GREENLIGHT_2026-06-08.md`) | **DELETE** (verified: no consumers anywhere) |
| `scripts/sleeve_A/prewarm_chains.py:25` | TOP-LEVEL | DEAD | **DELETE** (verified) |
| `scripts/sleeve_A/build_events.py:17` | TOP-LEVEL | DEAD | **DELETE** (verified) |
| `scripts/sleeve_A/run_campaign.py:25-27` | TOP-LEVEL | DEAD | **DELETE** (verified) |
| `scripts/sleeve_A/run_underlying_diagnostic.py:48` | TOP-LEVEL | DEAD | **DELETE** (verified) |
| `scripts/sleeve_A/run_beta_alpha_diagnostic.py:51` | TOP-LEVEL | DEAD | **DELETE** (verified) |

Classifier disagreement, disclosed: the `adjusted.py` classifier tangentially marked
`scripts/sleeve_A/` KEEP+FLAG (they consume `data.adjusted`); the **dedicated** sleeve_A
classifier said DELETE ×5 and its adversarial verifier **upheld all five** after an exhaustive
consumer hunt (only references: `optionsr_logs/sleeve_A_trend_metalabel/REPORT*.md`
reproduction recipes — historical records). Dedicated+verified verdict stands; repo precedent
favors archive-move over plain delete. NOTE: `scripts/sleeve_A/backfill_gex.py` (79 lines,
imports only live `orats_gex_real`) is NOT S005-broken — needs its own verdict before the
directory can be removed wholesale; `__init__.py` rides along.

### Test importers
26 gated in `conftest.py:24-51` + 1 ungated (`tests/data/test_lake_conventions.py:66`,
masked on CI by the AWS-profile `skipif` at :55-58). Cross-reference (all vectors verified,
17/17 upheld by adversarial verifier):

| Gated file | Vector | CLEAN-004 disposition |
|---|---|---|
| 14× `tests/strategies/test_strategy_005_*.py` (3,801 − 2,167 lines… see sizes below) | DIRECT-S005 | **DELETE** (tests only archived code) |
| `tests/data/test_adjusted.py` | via-adjusted | UNGATE after rehome |
| `tests/data/test_lake_audit.py` | via-adjusted | UNGATE after rehome |
| `tests/data/historical/test_corporate_actions_universe.py` | via-adjusted | UNGATE after rehome |
| `tests/dashboard/test_app_smoke.py` | via-dashboard (main→scan:14→market_data:35→adjusted:50) | UNGATE after rehome |
| `tests/dashboard/test_market_data.py` | via-dashboard | UNGATE after rehome |
| `tests/dashboard/test_radar.py` | via-dashboard | UNGATE after rehome |
| `tests/dashboard/test_import_boundary.py` | via-dashboard (verifier EXECUTED it: 1 failed 2 passed today) | SURGICAL (stale comment :65-70) + UNGATE |
| `tests/agents/research/test_dispatch_table.py` | via-campaign_runner | SURGICAL/UNGATE — depends on iron_condor decision (:39 asserts the structure) |
| `tests/sleeves/test_bars.py` | via-_bars | UNGATE after rehome (mostly passes today; 1 runtime test hits default loader) |
| `tests/sleeves/H2/test_raf_full_spec.py`, `H2/test_weekly_wires_spec.py`, `H3/test_squeeze_ultra_spec.py` | via-_bars | UNGATE after rehome (same — interim xfail option restores H-book CI coverage early) |

Special case: `tests/strategies/test_strategy_005_massive_loader.py` (317 lines) — the
crossref classifier says DELETE with the other 13, but the adjusted.py classifier proposes
**retargeting it to the rehomed loader** (it is the only test coverage the rescued module has).
Operator choice; retarget recommended.

### Config/YAML/workflow mentions
- `config/feature_slots.yml:66-78` — S005 block. File is LIVE (`strategies/validator.py:21`),
  block is DEAD (validator does per-id lookup, no all-keys iteration; deleting the block breaks
  nothing — verifier upheld). SURGICAL: remove block.
- `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` + `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml`
  — **KEEP untouched**: LOCK-034 "30 LOCK-023 v1 charters CLOSED as historical (still hash-pinned, untouched)";
  charter references LOCK-026 deprecation at :164.
- `.github/workflows/universe_lock.yml:68,74-81` — merge-blocking required check (ruleset
  16496621), GREEN on main (run 29054855290 at f498da4); the S005 path at :76 is comment-only.
  SURGICAL comment refresh (lead-platform turf).
- `pyproject.toml:292-296` — import-linter Contract 7 comment describes the now-deleted
  runtime chain. SURGICAL comment refresh.
- `optionsr_logs/decisions/lock_manifest.txt:76-102` — pins ~14 S005 audit parquets under
  `optionsr_logs/audits/`; spot-check: first 5 all exist on disk. Informational (D40 —
  operator-only file); full `ls` recommended before any manifest-touching PR.

### Verdict lists (Bucket 1)
- **DELETE (20 files, ~3,801 lines measured):** `scripts/eod_backtester_greenlight.py` (889),
  5× `scripts/sleeve_A/` runners (855), 14× `tests/strategies/test_strategy_005_*.py` (2,057).
- **SURGICAL (9 code/config files):** `data/adjusted.py`, `campaign_runner.py` (:950 + :966 +
  docstring :8/:949/:1047), `sleeves/_bars.py` (:65 + docstring :7-9),
  `scripts/audit_research_lake.py` (:55 + docstring :5), `config/feature_slots.yml` (:66-78),
  `.github/workflows/universe_lock.yml` (comments), `pyproject.toml` (:292-296 comment),
  `tests/dashboard/test_import_boundary.py` (:65-70 comment), `tests/data/test_lake_conventions.py` (:66 repoint).
- **REHOME (additions):** `massive_loader.py` (336 lines, archaeology → `optionsr.data`),
  `iron_condor_sim.py` (archaeology → e.g. `sleeves/A/`, beside `debit_vertical_sim` which
  `_default_dv_sim` imports live — OR retire the structure; operator decision).
- **Heal-for-free (0 edits):** `src/optionsr/data/lake_audit.py`,
  `src/optionsr/dashboard/backend/agents/market_data.py` (docstring refresh only at :14/:54 —
  its `:35-40` imports work IF adjusted.py preserves the `MassiveLoadError`/`load_massive_panel`
  re-exports in `__all__` :58/:67; also preserve the `_is_not_found`-style NoSuchKey→partition-absent
  classification or the dashboard cache-only miss path hard-fails).

## Bucket 2 — Intrinio (D56: LOCK-043 RETIRED, am-1 VOIDED)

**Code: ALREADY-GONE — fully clean.** All probes empty:
`src/optionsr/data/intrinio/` and `src/optionsr/ingest/intrinio/` missing; `find src -path '*intrinio*'`
empty; `find scripts -iname '*intrinio*'` empty; config grep empty; non-test source grep
(`(from|import).*intrinio|INTRINIO_`) empty; tests grep empty; `pyproject.toml`/`uv.lock` empty.
The flagged backfill/query scripts and `compute_regime_state.py` **never existed** (confirmed
also by `optionsr_logs/memos/OptionsRR_BuildCampaign_RESCOPE_v2.md:56`).

**Doc residue (SURGICAL, small):**
- `.cursorrules:23` — "Intrinio is PAUSED (LOCK-043 D39)" → stale; D56 made it RETIRED-permanent.
- `docs/master_plan/MASTER_PLAN_v2.md:251` ("Intrinio: PAUSED") and `:1333` (ledger row "PAUSED
  2026-06-24 indefinitely") contradict `:2505` (D56 "Intrinio perm[anent]") — internal
  inconsistency in MP v2 (docs/, not decisions/ — flaggable, but MP edits have been
  operator-mediated by convention).
- `docs/architecture/optionsrr_arch_2a_research.dot:18` — diagram node "Intrinio … LOCK-043 (paused)".

## Bucket 3 — UW research residue (doctrine: live/capture-only)

**Strongest finding — a live UW HISTORICAL research path exists:**
- `src/optionsr/data/historical/uw_gex.py` (17,220 bytes) is a UW historical backfill client
  ("historical client for Phase 8 backfill"), and `src/optionsr/data/historical/cli.py` still
  accepts it un-deprecated: `cli.py:67` `"uw_gex"` in `ALL_SOURCES`; `cli.py:74`
  `DEPRECATED_SOURCES = frozenset(("uw_darkpool", "orats_darkpool_proxy", "orats_gex_proxy"))`
  omits it; `cli.py:224-225` dispatches to `fetch_uw_gex`, writing into the research bucket.
  Direct conflict with "UW live-only / no historical API." → KEEP+FLAG: add `uw_gex` to
  `DEPRECATED_SOURCES` (mirroring the `uw_darkpool` banner) or remove the source.
- `src/optionsr/agents/research/edge_backlog.py:511,528,548,565,640` — research hypotheses
  `dataset="uw_gex"`, `blocked_on_data` "until uw_gex history lands" — which can never land
  under doctrine. Backlog consumer treats blocked entries as inert (no retry), so no runtime
  harm, but they are permanently-stuck research intents. → operator re-disposition: cemetery
  vs re-dataset to `orats_gex_real`.
- `intraday.py` retains a `source='uw'` OHLC fallback + `fetch_uw_ohlc` (zero callers) while
  naming the Massive store "the candles source of record" → KEEP+FLAG.

**Live/capture surfaces (KEEP, doctrine-compliant):** `data/uw.py` (the capture client;
grandfathered S3 baseline), `scripts/zero_dte/capture_spx.py:42`, 5 signal-sleeve clients
(`S_DP/S_FLOW/S_NETP/S_GEX/S_SM/client.py` — capture clients, currently test-only wiring, no
production scheduler yet per Manual §10 Phase 7), `indicators/tsp/flow_panel.py:98,679` +
`dark_pool_levels.py:99,376` (lazy `*_from_uw` live adapters, currently uncalled),
`sims/zero_dte_study/tier_f.py:951` (uncalled UW adapter in a research dir — placement flag).
- **Coupling flag:** `data/massive.py:35` imports PRIVATE `_load_dotfile_value` from `data/uw.py`
  — canonical-bars vendor depends on UW module internals; hoist to a neutral shared module.

**3.3 tiering probe:** 100 raw hits (>50 → truncated sample retained in session transcript) —
ALL are `config/universe.yaml:206-233`-style per-ticker signal applicability flags, NOT
substrate tiering. **No `live_only` key exists anywhere** (`grep -RHn 'live_only\|live-only'
config/ src/optionsr/signals/ docs/signals/` → empty): the UW live-only doctrine is not
encoded in any config surface. Not a stale entry — a missing encoding (operator question).

**3.4:** `src/optionsr/agents/research/dispatch*.py` does not exist (K46 four-probe: exact ls
missing; basename find hits only `swarm/dispatch.py`; parent dirs exist; symbol grep hits only
unrelated `auto_dispatch` in `autoroute.py`). The "dispatch table" is `campaign_runner.py`'s
default-factory/SIM_ATTRS mapping — covered in Bucket 1.

## Bucket 4 — Retired-lock residue

- **4.1 corrected census:** the spec's regex (`Status:\s*(VOIDED|…)`) returns ZERO because the
  repo uses markdown bold. Actual (K46-corrected):
  `LOCK-043_intrinio_substrate_and_regime_service.md:8` `**Status:** RETIRED (permanent, no
  revival path; superseded by D56 on 2026-07-08)`;
  `LOCK-043_amendment_001_security_master_and_fundamentals.md:3` `**Status:** VOIDED`.
  No other LOCK carries a VOIDED/RETIRED/SUPERSEDED status line.
- **4.2 code refs to retired locks:** ZERO hits outside `optionsr_logs/decisions/` (py/yaml
  sweep for `LOCK-043|regime_service|intrinio_substrate`). Clean.

## Bucket 5 — General retirement signals

- **5.1 TODO/FIXME/DEPRECATED markers on retired surfaces:** zero hits.
- **5.2 one-off scripts:** `scripts/compute_regime_state*`, `scripts/backfill_intrinio*`,
  `scripts/query_intrinio*` — none exist (never did).
- **Critic-found residue the buckets missed:**
  - `src/optionsr/sleeves/A/debit_vertical_sim.py:4-5,12` — LIVE module docstring points to the
    deleted `iron_condor_sim.py` path (SURGICAL docstring).
  - `docs/architecture/autonomous_loop.md:130`, `docs/architecture/data_dictionary.md:62`,
    `docs/architecture/RESEARCH_DATA_LAKE.md:53` — doc references to deleted S005 modules/paths.
  - `.claude/agents/lead-infra.md:23` — "Data vendors: ORATS + Unusual Whales **only**. Never
    Polygon, **Massive**, or ThetaData … IBKR via `ib_async`" — contradicts THREE current
    doctrines (Massive is canonical bars; tastytrade is live broker; ib_async retired). Highest
    agent-confusion risk found. `lead-runtime.md:3,17,20` (ib_async/IBKR) and
    `lead-a/b/c.md` (retired 12-sleeve rosters) same class.
  - Build entry points: CLEAN NEGATIVE (no Makefile/justfile/[project.scripts] referencing deleted scripts).
  - `docs/sleeves/catalog.md`, `docs/signals/catalog.md`, `docs/manual/OptionsRR_CLAUDE_MANUAL.md`:
    CLEAN (no S005 module references).

## Master delete/edit table

| Path | Bucket | Verdict | Reason |
|---|---|---|---|
| `scripts/eod_backtester_greenlight.py` | 1 | DELETE (archive-move) | One-shot PR-3 harness; 5 top-level S005 imports; deliverable memo persisted; zero consumers (verified) |
| `scripts/sleeve_A/build_events.py` | 1 | DELETE (archive-move) | Top-level S005 universe import; closed 006 campaign; repro recipes preserved in REPORT*.md (verified) |
| `scripts/sleeve_A/prewarm_chains.py` | 1 | DELETE (archive-move) | Sole purpose = deleted S005 chain_loader (verified) |
| `scripts/sleeve_A/run_beta_alpha_diagnostic.py` | 1 | DELETE (archive-move) | Top-level S005 + adjusted imports; closed campaign (verified) |
| `scripts/sleeve_A/run_campaign.py` | 1 | DELETE (archive-move) | Triple S005 import; closed campaign (verified) |
| `scripts/sleeve_A/run_underlying_diagnostic.py` | 1 | DELETE (archive-move) | Top-level S005 + adjusted imports; closed campaign (verified) |
| 14× `tests/strategies/test_strategy_005_*.py` | 1 | DELETE | DIRECT-S005; test only archived code (all upheld; overrides conftest "parked for revival" comment — operator sign-off) |
| `src/optionsr/data/adjusted.py` | 1 | SURGICAL | Repoint :50-53 to rehomed loader; PRESERVE `__all__` re-exports :58/:67; docstrings :20/:298 |
| `src/optionsr/agents/research/campaign_runner.py` | 1 | SURGICAL | Repoint :950; resolve :966 iron_condor_sim (rehome or retire structure); docstring :8, comments :949/:1047 |
| `src/optionsr/sleeves/_bars.py` | 1 | SURGICAL | Repoint :65 (MassiveLoadError); docstring :7-9; heals H2/H3 spec tests |
| `scripts/audit_research_lake.py` | 1 | SURGICAL | Repoint :55-56; docstring :5 |
| `config/feature_slots.yml` | 1 | SURGICAL | Remove dead S005 block :66-78 (validator does per-id lookup — safe, verified) |
| `.github/workflows/universe_lock.yml` | 1 | SURGICAL | Comment-only S005 refs :68,:74-81; workflow LIVE + required — lead-platform |
| `pyproject.toml` | 1/5 | SURGICAL | Stale Contract-7 comment :292-296 |
| `tests/dashboard/test_import_boundary.py` | 1 | SURGICAL+UNGATE | Stale comment :65-70; FAILING today (verifier executed); heals via adjusted repair |
| `tests/data/test_lake_conventions.py` | 1 | SURGICAL | Repoint :66 (ungated file; CI-masked by s3 skipif) |
| `tests/strategies/test_strategy_005_massive_loader.py` | 1 | DELETE **or** RETARGET | Retarget to rehomed loader = its only test coverage (recommended) |
| `src/optionsr/sleeves/A/debit_vertical_sim.py` | 5 | SURGICAL (docstring) | :4-5,:12 point to deleted iron_condor_sim path |
| 12 remaining gated tests (adjusted/dashboard/_bars/campaign_runner vectors) | 1 | UNGATE after rehome | See crossref table; 3 sleeve specs + test_bars mostly pass today (interim xfail option) |
| `src/optionsr/data/lake_audit.py` | 1 | KEEP | Heals transitively, zero edits |
| `src/optionsr/dashboard/backend/agents/market_data.py` | 1 | KEEP+FLAG | Heals transitively IF re-exports preserved; docstring :14/:54; dashboard cannot start today |
| `scripts/sleeve_A/backfill_gex.py` (+`__init__.py`) | 1 | KEEP+FLAG | NOT S005-broken (imports live orats_gex_real); needs own verdict before whole-dir removal |
| `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml` | 1 | KEEP | LOCK-034: v1 charters CLOSED-historical, hash-pinned, untouched |
| `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` | 1 | KEEP | Same |
| `optionsr_logs/decisions/UNIVERSE_LOCK_001_strategy_005_pilot_23.md` | 1 | KEEP+FLAG | D40 operator-only; supersession-note decision |
| `.cursorrules` | 2 | SURGICAL | :23 "PAUSED" → RETIRED (D56) |
| `docs/master_plan/MASTER_PLAN_v2.md` | 2 | KEEP+FLAG | :251/:1333 PAUSED vs :2505 D56 RETIRED — internal contradiction |
| `docs/architecture/optionsrr_arch_2a_research.dot` | 2 | SURGICAL | :18 Intrinio "paused" node |
| `src/optionsr/data/historical/uw_gex.py` + `cli.py` | 3 | KEEP+FLAG | UW historical backfill un-deprecated (cli.py:67 vs :74) — doctrine conflict; add to DEPRECATED_SOURCES or remove |
| `src/optionsr/agents/research/edge_backlog.py` | 3 | KEEP+FLAG | 5 uw_gex blocked_on_data hypotheses (:511-:640) permanently stuck; cemetery vs re-dataset |
| `src/optionsr/data/intraday.py` | 3 | KEEP+FLAG | 'uw' fallback + zero-caller fetch_uw_ohlc vs Massive source-of-record |
| `src/optionsr/data/massive.py` | 3 | KEEP+FLAG | :35 private-symbol coupling to uw.py — hoist `_load_dotfile_value` |
| `src/optionsr/sims/zero_dte_study/tier_f.py` | 3 | KEEP+FLAG | Uncalled UW adapter in research dir — placement |
| 5× `src/optionsr/signals/S_*/client.py`, `indicators/tsp/{flow_panel,dark_pool_levels}.py`, `scripts/zero_dte/capture_spx.py`, `src/optionsr/data/uw.py` | 3 | KEEP | Live/capture surfaces, doctrine-compliant |
| `docs/architecture/{autonomous_loop.md:130, data_dictionary.md:62, RESEARCH_DATA_LAKE.md:53}` | 5 | SURGICAL (docs) | Reference deleted S005 modules |
| `.claude/agents/{lead-infra,lead-runtime,lead-a,lead-b,lead-c,risk-reviewer}.md` | 5 | KEEP+FLAG | Stale vendor/broker/sleeve doctrine (lead-infra worst: "never Massive", ib_async) |
| `src/optionsr/strategies/strategy_005_vrp_ic_index/`, `scripts/strategy_005/`, all Intrinio code | 1/2 | ALREADY-GONE | Verified by four-probe |

## Estimated PR-CLEAN-004 diff size

- **Files to delete: 20** (1 harness 889 + 5 sleeve_A 855 + 14 tests 2,057) — measured **3,801 lines removed**
  (+ sleeve_A `__init__.py` if whole-dir; +backfill_gex.py verdict pending).
- **Files to edit surgically: ~16** (9 core code/config + `debit_vertical_sim` docstring +
  `.cursorrules` + arch .dot + 3 docs/architecture + market_data docstrings) — roughly **60–120 lines churned**.
- **Files added (rehome): 1–2** — `massive_loader.py` (336 lines) + optionally `iron_condor_sim.py` (~similar).
- **Net: ≈ −3,500 to −3,800 lines.**
- **conftest.py `collect_ignore_glob` entries removable: 14 immediately** (with the test deletions);
  **remaining 12 after the rehome lands** (7 of 12 from the adjusted.py repair alone; 4 more via
  `_bars.py:65`; `test_dispatch_table` pends the iron_condor decision). End state: empty list, delete the block.

## Open questions for operator

1. **Rehome target + guild ownership** for `massive_loader` (suggest `src/optionsr/data/massive_loader.py`).
   `data/**` is not in any quant-guild allowlist; platform owns `lib/**` only, infra owns `infra/**` —
   likely an operator PR. Same question doubled for `iron_condor_sim` (runtime guild owns
   `agents/**` but the sim belongs beside `sleeves/A/debit_vertical_sim.py` — quant turf: no
   single guild covers both halves of the campaign_runner fix).
2. **Iron-condor structure fate**: rehome the simulator, or retire `iron_condor` from
   `_SIM_DISPATCH` (campaign_runner.py:75)? `test_dispatch_table.py:39` asserts its presence;
   4 RUNNABLE backlog edges use `structure='iron_condor'`. This gates the dispatch-table test revival.
3. **Delete vs conftest parking intent**: deleting the 14 DIRECT-S005 tests overrides the
   `conftest.py:19-23` "gated (not deleted) so a future revival PR can restore them" rationale.
   Operator confirmed S005 is not coming back — but the override needs explicit sign-off.
   Also: archive-move (repo precedent) vs plain `git rm`?
4. **`test_strategy_005_massive_loader.py`**: delete with the other 13, or retarget as the
   rehomed loader's test suite (recommended — otherwise the rescued 336-line module lands uncovered)?
5. **UW historical gap**: add `uw_gex` to `DEPRECATED_SOURCES` (cli.py:74) or delete
   `uw_gex.py` outright? And re-disposition the 5 `blocked_on_data` uw_gex backlog edges
   (cemetery with what moratorium date, vs re-dataset to `orats_gex_real`)?
6. **Encode UW live-only doctrine**: no `live_only` key exists anywhere; should PR-CLEAN-004
   (or a follow-up) add a substrate-tier field, and/or remove the `gex_history_available`
   injection seam (campaign_runner.py:106,136)?
7. **`feature_slots.yml` S005 block removal**: hygiene commit citing LOCK-026, or does
   LOCK-017 governance require an amendment note? (File not hash-pinned; CI checks internal
   consistency only.)
8. **UNIVERSE_LOCK_001** (D40): append a LOCK-026 supersession note (triggers §4 manifest
   re-pin) or leave as closed historical record?
9. **Interim CI coverage**: ungate `test_bars.py` + 3 H2/H3 spec tests NOW with the single
   default-loader runtime test xfail'd — restores fixed-roster H-book test coverage weeks
   before the rehome lands. Worth a mini-PR?
10. **`.claude/agents/lead-infra.md`** (and lead-runtime/a/b/c): stale vendor/broker/sleeve
    doctrine — highest agent-confusion risk found. Refresh in CLEAN-004 or separate hygiene PR?
11. **Dashboard operational note**: any fresh `run_dashboard.sh` start crashes at import today
    (chain: main.py:32 → scan.py:14 → market_data.py:35 → adjusted.py:50). If a dashboard is
    currently serving, it's a stale pre-deletion process that will not survive a restart.
12. **`scripts/sleeve_A/backfill_gex.py`**: not S005-broken but serves the closed 006 campaign —
    include in the sleeve_A archive-move or keep?
