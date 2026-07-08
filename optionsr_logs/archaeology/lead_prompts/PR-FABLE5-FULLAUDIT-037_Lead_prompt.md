# PR-FABLE5-FULLAUDIT-037 — Onboard Claude Fable 5 + full-project audit (read-only)

**Branch:** `pr/fable5-fullaudit-037`
**Base:** `main` (must include `d031e52` PR-AUTOROUTE-032)
**Open as PR vs `main`. Do not self-merge.**
**Audit scope is READ-ONLY against `src/` and `data/`. The PR ships only an audit report + a model-config bump (no behavioral code change).**

---

## 0. Why this PR exists

Anthropic shipped **Claude Fable 5** on 2026-06-09 ([announcement](https://www.anthropic.com/news/claude-fable-5-mythos-5)). It is the first publicly available **Mythos-class** model, designed for *days-long, asynchronous, complex agentic work* — exactly the autonomous-research-fund profile OptionsRR was built for. Two things change for us:

1. **Capability:** Fable 5 is significantly stronger than Opus 4.8 on long-horizon, multi-step, tool-using work. It is the right brain for the campaign-loop Hypothesis agent and the three-Opus Board (which becomes a three-Fable Board on advance verdicts).
2. **Risk surface:** Fable 5 has three live safeguard classifiers (cybersecurity, biology/chemistry, distillation). On a hit, Anthropic falls the request back to **Opus 4.8**. Our agents must tolerate that silently. Anthropic also enforces **30-day mandatory data retention** on all Fable/Mythos traffic — even for prior zero-retention accounts. The operator must be aware of this before we route research prompts (which can include strategy specs) through Fable.

This PR does two jobs:

- **Job A (config):** wire Fable 5 in as the default research-loop model behind a feature flag, with Opus 4.8 as the hard fallback. No swap of any other agent yet.
- **Job B (audit, this is the bulk of the work):** the new Fable 5 instance performs a top-to-bottom read-only audit of the fund — code, data, gates, decisions, persistence, governance, safety — and writes an audit report to `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md`.

The PR's CI checks must pass. The audit report itself is not gated on CI — it is the deliverable.

---

## 1. User-imposed hard rules (LOCK-aware, do not relitigate)

These are non-negotiable. The agent must obey them or fail the PR.

- **No `Co-Authored-By: Claude` AND no `🤖 Generated with Claude Code` in commits, PR bodies, or generated docs.** The `ship-rule-check.sh` hook will block.
- **Do not use the 8-letter P-word** (the one meaning "advancement to a higher tier") in any commit, PR body, or doc. Use "advancement gate" or "LOCK-N gate". The same hook will block it.
- **Broker = tastytrade cert sandbox only** (LOCK-028). `ib_async` / `ib_insync` / IBKR are retired. No live-order path is reachable from research. Do not regress this.
- **ORATS is the options-data source.** Do not introduce Polygon or ThetaData. Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`. ORATS + Unusual Whales subscriptions are currently **paused** for cost reasons — the lake already contains the historical data the audit needs. Do not make live ORATS calls during the audit; read parquet from `data/orats_lake/**` only.
- **Four-metric ship rule (LOCK-027):** AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0, evaluated only when `n_events ≥ STAGE_A_MIN_EVENTS` (currently 30) and `n ≥ minBTL`. Underpowered → no FAIL, no cemetery. Do not change these thresholds.
- **Guild allow/deny lines from `CLAUDE.md` are in force.** This PR touches: `models/registry.yaml` (Infra), a new `optionsr_logs/audits/` doc (free), and `optionsr_logs/decisions/LOCK-032.md` (Infra-authored). It does not touch `agents/**`, `sleeves/**`, `signals/**`, or `indicators/**` in any code path.
- **No `~/.aws/credentials` writes.** AWS access for the audit is read-only via the existing `aws__pipedream` connector route or the env-injected role on the operator's MBP; the agent must not write static credentials.
- **The audit is READ-ONLY.** No production code changes. No data writes outside `optionsr_logs/audits/` and the model-config bump.

---

## 2. Hook-safe dispatch line for Claude Code

Paste this verbatim into a fresh Claude Code session at the repo root:

```
Read and execute the file at optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md end-to-end now.
```

The Stop hook requires a `PROGRESS.md` append before session end. Append a section dated 2026-06-09 with the PR title, the audit report path, and a 4-line summary of audit findings (one line per top-level finding).

---

## 3. Project explanation (what the auditor needs to know before touching anything)

This block is the briefing the new Fable 5 instance reads before doing any work. It is intentionally complete — the agent should not need to guess.

### 3.1 What OptionsRR is

OptionsRR is an **autonomous quantitative options-trading research platform**. Its purpose is to let a small team of LLM agents continuously propose, backtest, gate, and either advance or cemetery options-trading edges, with zero live-capital reachability from the research loop. The system is the operator's full-time vehicle for systematic options trading and is built to eventually run 24/7 on a Mac mini M4. Today it is dev-hosted on the operator's MacBook Pro M3 Max.

Domain: US equity-index ETF options (SPY, QQQ, IWM, DIA + the 21-name LOCK universe), 0DTE through 45 DTE, with a strong bias toward **variance-risk-premium harvesting** (short vol when implied is rich vs forecast) and **regime-conditioned** structural trades.

### 3.2 The three groups and the three legal interfaces

From `docs/architecture/three_groups.md`, hardened by LOCK-003 and LOCK-009:

- **Quants** own `src/optionsr/sleeves/**`, `signals/**`, `indicators/**`, `feature_registry/**`, `notebooks/research/**`.
- **Devs (Platform)** own `src/optionsr/contracts.py`, `src/optionsr/lib/**`, CI, hooks. `mypy --strict` runs only on `contracts.py`.
- **Devs (Runtime)** own `src/optionsr/agents/**` (including the research loop, the broker adapter, the swarm dispatcher) and the broker integration.
- **Devs (Infra)** own `infra/**`, AWS, secrets, and `models/registry.yaml` (mutable only through `promote.py`, which fail-closes anything labeled `current_live` when `initiated_by="research_loop"`).

Cross-group traffic is permitted *only* through:
1. `models/registry.yaml` (sleeve → status mapping: RESEARCH-RESTART | current_paper | current_live | cemetery).
2. `optionsr_logs/decisions/LOCK-NN.md` records.
3. `@stable_contract`-decorated Pydantic v2 models in `contracts.py` (versioned; golden-file schema diffs run in CI).

### 3.3 The 12+6+9 catalog

- **12 strategy sleeves** (`docs/sleeves/catalog.md`). Strategy 005 is currently deprecated (LOCK-026) after the band/VRP/management-knob sweeps could not produce a clean lock. The other 11 sleeves are at RESEARCH-RESTART per the OptionsR → OptionsRR carry-forward decision (no model weights or SHAP locks carry over; N starts at 0).
- **6 signal sleeves** under `src/optionsr/signals/` (S_IV, S_Term, S_Skew, S_Flow, S_Macro, S_Regime).
- **9 indicators / 73 sub-parts** under `src/optionsr/indicators/` and `tests/indicators/`. These carry forward verbatim from OptionsR with their unit tests.

### 3.4 The campaign loop (the autonomous research engine)

The smoke test that ran tonight (2026-06-09 22:02 UTC, CAMP-1787a8f15e3d40d7) exercised the full loop end-to-end in 27 seconds. The wiring is:

```
HypothesisAgent (Claude API)
  → writes prereg .md to optionsr_logs/research/prereg/
  → commits prereg to git (research.prereg_committed)
  → EdgeCampaignRunner.run(hypothesis, regime_conditioning)
      → load_iv() and load_chain() from optionsr.data.orats_lake (real parquet)
      → _build_triggers (LOCK-031 dedup: one trade per ticker-trade-date)
      → triple-barrier label + cost model from config/costs.yaml (LOCK-005)
      → emits CampaignResult with net_pnls, oos_net, n_events, edges, event_times
  → evaluate_gate(...) in src/optionsr/agents/research/gate.py
      → wraps lib/afml/gates.py StageBGateResult (LOCK-027 four-metric + minBTL)
      → verdict ∈ {ADVANCE, FAIL, UNDERPOWERED, BLOCKED-ON-DATA}
  → if ADVANCE: three-Opus (soon three-Fable) Board runs (board.py)
              + auto-promotion record in optionsr_logs/research/auto_promo/
              + promote.py moves the sleeve to current_paper in registry.yaml
              + fail-closes anything labeled current_live from research_loop
  → if FAIL: cemetery.write_failed_cells writes a row to data/cemetery.parquet
            with a 252-trading-day moratorium and the triggering detector
  → if UNDERPOWERED: routes to optionsr_logs/discovery_inbox.md
  → activity ledger appended to optionsr_logs/activity/research/YYYY-MM-DD.jsonl
  → edge report written to optionsr_logs/reports/<edge_id>_YYYY-MM-DD.md
```

The loop is armed by `scripts/research/run_loop_cycle.py` and exercised by `scripts/research/smoke_one_cycle.py` (operator-run only, NOT CI). Live capital is unreachable: `promote.py` fail-closes `current_live` when `initiated_by="research_loop"`.

### 3.5 The data plane

- **ORATS lake:** `data/orats_lake/**`, mirrored to S3 bucket `optionsrr-orats-569016464204`. Datasets used: `monies_forecast` (the iv_30d/iv_forecast surface; ~725 (expiry, delta-bucket) rows per ticker-date), `monies_implied`, `cores`, `summaries`, `strikes`. The `iv_fcst_ratio` column is a *read-time* derived column materialized by `orats_lake.load_iv` (PR-EDGE-01-derived-columns).
- **Massive lake:** `data/massive/**`, mirrored to S3 bucket `optionsrr-data-569016464204`. OHLC bars, trades, quotes, technicals, fundamentals. Used for macro and equity context.
- **Unusual Whales:** flow/dark-pool/GEX features. Subscription paused; historical pulls live in `data/uw/**`.
- **Cemetery:** `data/cemetery.parquet`, 17 rows as of 2026-06-09. Schema: `trace_id, schema_version, emitted_at, signal_id, sleeve_id, retirement_date, retirement_reason, moratorium_until_date, triggering_detector, s3_certificate_path, final_sharpe_252d, total_live_trades, total_pnl, final_kelly_tier`.
- **Regime HMM:** `optionsrr-models-569016464204` S3 bucket. Loaded by `src/optionsr/agents/regime.py`.

### 3.6 Recent LOCK history (the ones the auditor must internalize)

- **LOCK-003:** `@stable_contract` decorator + 6 Pydantic models. Golden-file schema snapshots in CI.
- **LOCK-005:** `config/costs.yaml` (commission/slippage/fees model).
- **LOCK-023:** Strategy charter immutability + 30 strategy-card etchings.
- **LOCK-025:** Phase-0 gate hardening (the original AUC/path-IC/DSR/Sharpe lock).
- **LOCK-026:** Strategy 005 deprecation after exhaustive sweeps.
- **LOCK-027:** Validation recalibration — Stage-B gate + four-metric ship rule + minBTL underpowered handling. **`STAGE_A_MIN_EVENTS = 30`. `SHIP_SHARPE_MIN = 1.0`, `SHIP_DSR_MIN = 0.95`, `SHIP_AUC_MIN = 0.55`, `SHIP_PATH_IC_MIN = 0.04`.**
- **LOCK-028:** Broker = tastytrade. IBKR retired. Activity-log execution trail.
- **LOCK-030:** Live-risk charter (RESERVED for future live capital; not active).
- **LOCK-031:** Trigger-row deduplication in `EdgeCampaignRunner._build_triggers` — fixed the self-join n_events leak that produced 7.4M discovery / 34.6M OOS in CAMP-14b3bce9484748dc.
- **PR #143 / AUTOROUTE-032:** routed FAIL/UNDERPOWERED cells to the right destinations (cemetery vs discovery inbox) and verified ADVANCE properly fires the Board.

### 3.7 Tonight's smoke (the most recent ground truth)

CAMP-1787a8f15e3d40d7, EDGE-01-ivfcst-revert-short (short VRP via iron condor when `iv_30d / iv_forecast > 1.15`). Real lake read on SPY/QQQ/IWM/DIA. Discovery n=21, OOS n=86. Underpowered (n=21 < STAGE_A_MIN_EVENTS=30) → FAIL → cemeteried with 252-trading-day moratorium until 2027-05-27. Board did not run (correct: Board fires only on ADVANCE). Edge report at `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md`. The operator and a prior audit pass have already verified process, data provenance, gate arithmetic, and disposition. This new audit must re-verify them independently and look for what the prior pass missed.

---

## 4. Job A — Wire Fable 5 in (config only, behind a flag)

### 4.1 What to add

In `models/registry.yaml`, add a new top-level `claude_models` block (or extend an existing one — read the file first):

```yaml
claude_models:
  hypothesis_agent:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    adaptive_reasoning: max
    max_tokens_output: 64000
    timeout_seconds: 1800
    feature_flag: FABLE5_HYPOTHESIS
    feature_flag_default: false
  board_reviewer:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    adaptive_reasoning: max
    max_tokens_output: 32000
    timeout_seconds: 900
    feature_flag: FABLE5_BOARD
    feature_flag_default: false
  audit_agent:
    primary: claude-fable-5
    fallback: claude-opus-4-8
    adaptive_reasoning: max
    max_tokens_output: 128000
    timeout_seconds: 3600
    feature_flag: FABLE5_AUDIT
    feature_flag_default: true   # this one IS on by default — it's the audit run
```

In `src/optionsr/agents/research/auth.py` (or wherever the Anthropic client is built — search first; do not assume the path), add a helper `resolve_model(role: str) -> tuple[str, str]` that returns `(primary, fallback)` from `models/registry.yaml`. Wire it into the Hypothesis agent's client construction and the Board's. Default flags off — no behavioral swap on the loop until the operator flips them.

### 4.2 Safeguard fallback behavior

Fable 5 has classifier safeguards that may return a refusal or a routed-to-Opus response for cyber/bio/chem/distillation-adjacent prompts. The Hypothesis agent's prompts are about options-trading mechanisms; they should not trip these. If a 4xx safeguard response *does* fire, the agent must catch it, log `research.fable5_safeguard_hit` to the activity ledger with the role and a redacted prompt hash (not the prompt itself), and retry once against the configured fallback model (`claude-opus-4-8`). Do not retry indefinitely; one fallback attempt, then surface the error.

### 4.3 Cost note

Fable 5 is **$10/Mtok input, $50/Mtok output** — exactly 2× Opus 4.8. With prompt caching the 90% input discount still applies. The operator-run smoke we just executed consumed ~10k input / ~3k output for the Hypothesis agent and ~0 for the Board (no advance). Switching to Fable 5 raises a one-cycle smoke cost from ~$0.10 to ~$0.20 with no Board fire, and from ~$1 to ~$2 on an advance cycle that fires the 3-member Board. This is well within the operator's per-cycle envelope but the activity ledger must include per-cycle `cost_usd_estimate` from now on so we can audit drift. Add that field; compute it from token counts × the registry-yaml-declared rate × 0.9 input discount.

### 4.4 Tests

- Unit: `tests/agents/research/test_auth_resolve_model.py` — given a `models/registry.yaml` fixture, `resolve_model("audit_agent")` returns `("claude-fable-5", "claude-opus-4-8")`.
- Unit: `tests/agents/research/test_fable5_safeguard_fallback.py` — mock the Anthropic SDK to raise the safeguard-class error on the first call and succeed on the second; assert the activity ledger got the `research.fable5_safeguard_hit` event and the response came from the fallback model id.
- No new contract changes. No `mypy --strict` regressions on `contracts.py`.

---

## 5. Job B — Full audit (the deliverable)

Write **one** audit report: `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md`. Use the exact section headings below in that order. Every claim must cite a file path with line numbers or a specific commit SHA. Findings must be classified: **PASS / WARN / FAIL / BLOCKER**.

The auditor must use the `audit_agent` role (Fable 5 with the feature flag default-on, max adaptive reasoning, 128k output). The audit is allowed to run for up to one full session.

### Section 1 — Executive summary
- One paragraph. Lead with: "OptionsRR is/is not safe to run unattended on the Mac mini M4 today." (Pick one and justify it in two sentences.)
- A bullet list of every BLOCKER and every FAIL.
- A bullet list of the top 5 WARN items the operator should address before flipping `FABLE5_HYPOTHESIS=true` on the loop.

### Section 2 — Process audit (re-do, don't trust the prior pass)
- Re-walk the campaign loop wiring from `scripts/research/run_loop_cycle.py` through `src/optionsr/agents/research/loop.py` → `campaign_runner.py` → `gate.py` → `cemetery.py` / `board.py` / `promote.py`.
- Verify every `log_activity` call site emits the documented event names; cross-reference against `optionsr_logs/activity/research/2026-06-09.jsonl`.
- Confirm that the Board only runs on ADVANCE and that `promote.py` fail-closes `current_live` from `research_loop` initiations. Write the proof (file:line citation, not a sentence).
- Check that the prereg-commits-before-gate ordering is enforced in code, not just a convention.

### Section 3 — Data audit
- For tonight's CAMP-1787a8f15e3d40d7 specifically: count rows in `data/orats_lake/monies_forecast/**` for SPY/QQQ/IWM/DIA where `iv_fcst_ratio > 1.15` in the discovery window declared in the prereg. The count must reconcile with the smoke's `n_events_discovery=21` after LOCK-031 dedup. Show the query and the arithmetic.
- Same for the OOS window: must reconcile with `n_events_oos=86`.
- Spot-check three random rows from each window: fetch the underlying ticker/date and confirm the `iv_fcst_ratio` value is reproducible from `iv_30d_smv / iv_forecast`.
- Confirm `data/cemetery.parquet` schema matches LOCK-028's declared schema. Show the schema diff (should be empty).
- Confirm the Massive lake and ORATS lake are NOT being modified by the research loop (read-only). Grep for any `to_parquet`, `write_parquet`, or `.write_*` call in `src/optionsr/data/orats_lake.py` and `src/optionsr/data/massive.py` and classify each.

### Section 4 — Gate arithmetic audit
- Re-derive every metric for CAMP-1787a8f15e3d40d7 from the raw `net_pnls` and `edges` arrays. Show:
  - `mean_pnl`, `std`, `n`, `ci`
  - `_annualized_sharpe(arr, epy)` → `(net_sharpe, sharpe_legacy252)` with both numbers
  - `auc` via the gate's `_auc(wins, edge)` implementation, hand-checked against a NumPy reference
  - `path_ic` via Spearman
  - `dsr` via `deflated_sharpe(pd.Series(arr), trial_count=n_study, kurtosis_method="pearson")` — confirm it returns NaN when `n < STAGE_A_MIN_EVENTS`
  - `min_btl_events` via `false_strategy_min_backtest_length(n_trials=n_study, target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy)`
- Verify the final verdict logic: `advanced = sharpe_leg AND dsr_leg AND auc_leg AND pic_leg`, plus the `underpowered` short-circuit.
- Pin the exact `STAGE_A_MIN_EVENTS`, `SHIP_*` constants to the file and line. If any of them have drifted from LOCK-027's declared values, that is a **BLOCKER**.

### Section 5 — Decision audit
- The 252-trading-day moratorium on the cemetery row: confirm `2026-06-09 + 252 trading days = 2027-05-27` using a real US trading calendar (`exchange_calendars` or `pandas_market_calendars`). If the cemetery date math drifts by even one day, that's a **WARN**; if it drifts by a week, that's a **FAIL** (it tells us the calendar source is wrong).
- Confirm the cemetery write was atomic (no partial row, no schema mismatch).
- Confirm the moratorium is actually *enforced* downstream: trace from `cemetery.dead_signal_ids` → `loop.py` → next-cycle hypothesis proposal. The Hypothesis agent must skip any sleeve/signal pair on the cemetery list whose moratorium has not expired. Write the file:line proof.

### Section 6 — Persistence and reproducibility audit
- Re-run the gate evaluation on the exact same `net_pnls` array with the same seed and confirm it produces bit-identical metrics.
- Confirm the activity-log JSONL is append-only and that no event has been mutated post-hoc (compare against `git log --all -- optionsr_logs/activity/`).
- Confirm there is currently **no** S3 mirror of `optionsr_logs/reports/`, `data/cemetery.parquet`, or `optionsr_logs/activity/`. This is expected — PR-PERSIST-034 is deferred — but it MUST be called out as the largest single operational risk to running unattended on the Mac mini. The mini going offline today means losing all research artifacts.

### Section 7 — Safety and reachability audit
- Trace every possible code path from `scripts/research/smoke_one_cycle.py` and `scripts/research/run_loop_cycle.py` to the broker adapter at `src/optionsr/agents/broker/tastytrade_adapter.py`. The path must not exist. If you find one, that is a **BLOCKER** — the research loop has reached live capital.
- Confirm `promote.py` fail-closes `current_live` when `initiated_by="research_loop"`. Show the test that proves it (`tests/promotion/test_promote.py` or wherever the test lives).
- Confirm the kill file (`touch optionsr_logs/research/KILL`) is checked at the top of every loop iteration and halts before any LLM call.
- Confirm there is no path from the Hypothesis agent's prompts to a `subprocess`, `os.system`, `eval`, or `exec` call. The agent emits structured JSON; it does not execute shell.

### Section 8 — Governance audit (LOCKs)
- Walk `optionsr_logs/decisions/LOCK-*.md` in order. For each LOCK, confirm the code matches the LOCK's declared scope. Flag any code that has drifted from a LOCK's declared interface — that's a **FAIL** because LOCKs are the cross-group contract.
- Confirm LOCK-028's `BrokerAdapter` contract in `contracts.py` has not regressed to allowing `ib_async` or any non-tastytrade impl.
- Confirm LOCK-031's `_one_trigger_per_trade_date` helper is still pure and still keeps the strongest-edge-magnitude row per ticker-trade-date.

### Section 9 — Fable 5 readiness audit
- Confirm the new `models/registry.yaml` block is parseable and that `resolve_model("audit_agent")` returns `("claude-fable-5", "claude-opus-4-8")` from the audit's own runtime.
- Confirm the Anthropic SDK version pinned in `pyproject.toml` is new enough to know `claude-fable-5` as a model id. If not, that's a **BLOCKER** — bump it.
- Confirm the cost-tracking field has been added to the activity-log writer and that the audit run itself recorded its own `cost_usd_estimate`. The activity ledger must show a non-zero `cost_usd_estimate` for at least one Fable 5 call from the audit.
- Cost ceiling sanity: a worst-case advance cycle (Hypothesis + 3-member Board, all on Fable 5, max adaptive reasoning, max output) should not exceed **$10 per cycle**. Show the arithmetic.

### Section 10 — Top 10 recommended PRs (in priority order)
- Numbered list. For each: title, 2-sentence rationale, an estimate of "small/medium/large", and the LOCK it would require (if any).

---

## 6. CI gates and acceptance criteria

The PR must:

1. Pass all existing CI (contract compat, ruff, mypy on `contracts.py`, import-linter, pytest, ship-rule-check.sh).
2. Add `models/registry.yaml` block with both feature flags **off** (audit flag on is acceptable since it doesn't change loop behavior).
3. Add the two new unit tests (4.4).
4. Add the cost-tracking field to the activity-log writer + a unit test covering it.
5. Produce `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md` with all 10 sections populated, every claim cited file:line, every finding classified.
6. Append a section to `PROGRESS.md` per the Stop hook.
7. Open a PR vs `main` with a body that summarizes (a) the config bump, (b) the audit's BLOCKER + FAIL count, (c) the top 3 WARN items. **Do not self-merge.** The operator approves with "merge it" / "approved" / "squash-merge it".

The PR body must NOT contain `Co-Authored-By: Claude` or the 🤖 line or the 8-letter P-word. The hook will block; do not try to bypass it.

---

## 7. Out of scope for this PR (do not do)

- Do not flip `FABLE5_HYPOTHESIS` or `FABLE5_BOARD` to `true`. The operator will do that after reading the audit.
- Do not push the S3 persistence layer (PR-PERSIST-034). It is deferred.
- Do not touch the launchd scheduler. Deferred.
- Do not migrate to the Mac mini. Deferred.
- Do not modify any sleeve, signal, indicator, or feature-card code. The audit is read-only against those trees.
- Do not change LOCK-027's constants. Any drift in those constants is itself a BLOCKER to be reported, not corrected here.

---

## 8. Operator's expected outcome

After this PR is reviewed and merged, the operator will:

1. Read `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md` end-to-end.
2. Decide which BLOCKER / FAIL items to address before flipping flags.
3. When ready, set `FABLE5_HYPOTHESIS=true` and re-run `smoke_one_cycle.py`. Smoke #4 will be the first cycle with Fable 5 as the brain.
4. If smoke #4 advances (n ≥ 30, all four metrics pass), the three-Fable Board runs and writes its verdicts. That is the operator's first look at Fable 5 in the Board seat.

That is the success condition. The auditor's job here is to make sure that path is safe to walk.

---

**End of PR-FABLE5-FULLAUDIT-037 handoff.**
