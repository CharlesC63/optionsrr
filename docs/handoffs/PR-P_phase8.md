# PR-P — Phase 8 Regime Agent end-to-end

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Scope:** manual §10 Phase 8 (Steps 8.1 through 8.8). Two PRs, one Board audit, both PRs gated on user "merge it" before squash.

**Goal:** prove the Group A → registry → Group B handoff works on a real model. The Regime Agent is the lowest-stakes target — it's a classifier, not a strategy (LOCK-006).

**Total effort:** ~120 min agent time across 2 sequential PRs + 1 read-only audit.

---

## Sequencing — RULE

These three subagents must run in this order. Do **not** parallelize.

1. **Stage 1 (Step 8.1)** — Quants `lead-c` builds the Regime MODEL → PR opened → CI green → STOP and ask Charles "merge it"
2. **Stage 2 (Step 8.4)** — Devs `lead-runtime` builds the runtime NODE (reads from registry, so Stage 1 must be on main first) → PR opened → CI green → STOP and ask Charles "merge it"
3. **Stage 3 (Step 8.7)** — `auditor` read-only review of both merged PRs → writes board report → no PR

Do not start Stage 2 until Stage 1 squash-merges. Do not start Stage 3 until Stage 2 squash-merges.

After Stage 3: append the Step 8.8 one-line to MASTER_LOG (`Phase 8 complete; Regime Agent live, A→B handoff exercised`).

---

## Stage 1 — Lead-C spawn (Step 8.1)

Spawn the `lead-c` subagent with this objective verbatim:

> You are Lead-C (Quants Guild, Trend & continuation lead also owning the Regime model per LOCK-006). Build the Regime Agent MODEL in worktree `worktrees/regime-model/`.
>
> **Branch:** `feat/phase8-regime-model`
>
> **Implementation target:** `src/optionsr/sleeves/_regime/`
>
> **Required components:**
> - 4-state HMM via `hmmlearn` on the 6-vector regime input:
>   - `gex_sign`
>   - `gex_distance`
>   - `term_structure` — from ORATS `Summaries.iv90d - iv30d`
>   - `tide_z`
>   - `iv_percentile_1y` — from ORATS `Cores.ivPctile1y`
>   - `dp_share`
> - LightGBM twin classifier on the same 6-vector for cross-check.
> - Fit on 2010–2023 SPY + VIX historical data.
> - MLflow log the run (params, metrics, artifacts).
> - S3 artifact upload: `s3://optionsrr-models-569016464204/_regime/v0.1.0/{model.joblib, schema.json, config.yaml}`.
> - Registry write via `scripts/promote.py` to `current_paper.regime_v0_1_0` — never edit `models/registry.yaml` directly.
>
> **Validation (LOCK-006 verbatim — NOT the four-metric ship rule):**
> 1. **HMM-likelihood gate.** Out-of-fold log-likelihood improvement vs a single-state baseline on a CPCV split of the 6-vector regime input must be **≥ 0.10 nats per bar**, walk-forward.
> 2. **LightGBM-AUC gate.** LightGBM twin must achieve out-of-fold **AUC ≥ 0.60** on the binary task "regime change in the next K bars" (K=5 default).
> 3. **Agreement gate.** HMM-most-likely-state and LightGBM-argmax must agree on **≥ 70% of bars** on the held-out fold.
>
> **Test coverage:**
> - `tests/sleeves/_regime/test_train.py` — fit-on-synthetic-data + reproduce metrics.
> - `tests/sleeves/_regime/test_artifacts.py` — joblib loads cleanly, schema matches contracts.
>
> **LOCK references in the PR body:** LOCK-001 (three-group invariants), LOCK-006 (regime validation path).
>
> **Tasks (in order):**
> 1. `git checkout main && git pull origin main`
> 2. `git worktree add worktrees/regime-model -b feat/phase8-regime-model`
> 3. `cd worktrees/regime-model`
> 4. Implement the model under `src/optionsr/sleeves/_regime/` per the spec above.
> 5. Add tests under `tests/sleeves/_regime/`.
> 6. Run `pytest -x tests/sleeves/_regime/` until green.
> 7. Train the model end-to-end against 2010–2023 SPY+VIX (use the existing ORATS data path; the user has tokens at `~/.optionsrr/.env`).
> 8. Upload artifacts to S3. AWS profile `optionsrr`, account `569016464204`, region `us-east-1`, bucket `optionsrr-models-569016464204`. Profile is already configured in `~/.aws/credentials`.
> 9. Invoke `scripts/promote.py` to write `current_paper.regime_v0_1_0` to `models/registry.yaml`.
> 10. Run full `pytest -x` from the repo root — verify the 612 + 7 baseline holds (or grows).
> 11. `git add -A && git commit -m "feat(phase8): Regime model v0.1.0 — HMM + LightGBM twin (LOCK-006)"`
>     — no `Co-Authored-By`, no `🤖 Generated with Claude Code` lines.
> 12. `git push -u origin feat/phase8-regime-model`
> 13. Open PR: `gh pr create --title "PR-P.1 — Regime model v0.1.0 (Phase 8 Step 8.1)" --body "<verbatim body below>"`
> 14. Wait for all 8 required checks green via `gh pr checks <num>`.
> 15. **STOP. Report PR URL, all metrics (HMM log-lik, LightGBM AUC, Viterbi-vs-argmax agreement), S3 URI, registry diff. Wait for Charles to say "merge it".**
>
> **PR body template:**
> ```
> ## Summary
>
> Phase 8 Step 8.1 — Regime Agent MODEL. 4-state HMM (hmmlearn) + LightGBM twin classifier on the 6-vector regime input.
>
> ## Inputs
>
> 6-vector: gex_sign, gex_distance, term_structure (ORATS iv90d-iv30d), tide_z, iv_percentile_1y (ORATS ivPctile1y), dp_share.
> Training: 2010–2023 SPY + VIX.
>
> ## Validation (LOCK-006 — NOT four-metric ship rule)
>
> | Metric | Threshold | Achieved |
> |---|---|---|
> | HMM log-lik vs single-state baseline (nats/bar) | ≥ 0.10 | <Y> |
> | LightGBM AUC on "regime change in next K=5 bars" | ≥ 0.60 | <Z> |
> | HMM-most-likely-state vs LightGBM-argmax agreement | ≥ 70% | <W>% |
>
> ## Artifacts
>
> - S3: `s3://optionsrr-models-569016464204/_regime/v0.1.0/{model.joblib, schema.json, config.yaml}`
> - Registry: `current_paper.regime_v0_1_0` (written via `scripts/promote.py`)
> - MLflow run: `<run_id>`
>
> ## References
>
> - LOCK-001 (three-group invariants)
> - LOCK-006 (regime validation path uses HMM-likelihood + LightGBM-AUC, not the four-metric ship rule)
> - Manual §10 Phase 8 Step 8.1
> ```

After Lead-C reports STOP, ask Charles: "Stage 1 Regime model PR open and green. Squash-merge?"

On "merge it":

```bash
gh pr merge <num> --squash --delete-branch
git fetch origin --prune && git checkout main && git pull origin main
git worktree remove worktrees/regime-model
```

Then append to MASTER_LOG (one line, direct to main, then commit + push):
```
2026-05-19 | PR-P.1 squash <sha> | Phase 8 Step 8.1 — Regime model v0.1.0 (HMM + LightGBM twin) | registry current_paper.regime_v0_1_0
```

---

## Stage 2 — Lead-Runtime spawn (Step 8.4)

**Precondition:** Stage 1 squash-merged on main. `models/registry.yaml.current_paper.regime_v0_1_0` populated.

Spawn the `lead-runtime` subagent with this objective verbatim:

> You are Lead-Runtime (Devs Guild). Build the Regime Agent runtime NODE in worktree `worktrees/regime-runtime/`.
>
> **Branch:** `feat/phase8-regime-runtime`
>
> **Implementation target:** `src/optionsr/agents/regime.py`
>
> **Required behavior:**
> - At node startup, load the artifact URI from `models/registry.yaml.current_paper.regime_v0_1_0`. **Never** hard-code S3 paths.
> - Materialize the model from S3 via the URI on first `predict` call (lazy load, cached for node lifetime).
> - Implement `predict(state: MarketState) -> RegimeState` where:
>   - Input `MarketState` carries the 6-vector regime input (see contracts.py).
>   - Output `RegimeState` is one of 4 HMM states + a confidence scalar in [0, 1].
> - Use the HMM Viterbi state as primary; LightGBM as cross-check only (log disagreements as a metric, do not override).
>
> **Test coverage:**
> - `tests/runtime/test_regime_node.py` — mocked artifact + fixture state → asserts correct `RegimeState` shape and that all 4 state values are reachable on representative fixtures.
> - Tests must NOT hit S3 or the network. Mock the artifact load.
>
> **LOCK references in PR body:** LOCK-001 (three-group invariants), LOCK-002 (RegimeState contract).
>
> **Tasks (in order):**
> 1. `git checkout main && git pull origin main`
> 2. `git worktree add worktrees/regime-runtime -b feat/phase8-regime-runtime`
> 3. `cd worktrees/regime-runtime`
> 4. Verify `current_paper.regime_v0_1_0` is in `models/registry.yaml` — fail loudly if not.
> 5. Implement `src/optionsr/agents/regime.py`.
> 6. Add `tests/runtime/test_regime_node.py` with mocked artifact.
> 7. Run `pytest -x tests/runtime/test_regime_node.py` until green.
> 8. Run full `pytest -x` from repo root — must stay green.
> 9. `git add -A && git commit -m "feat(phase8): Regime runtime node (LangGraph) — Step 8.4 (LOCK-001, LOCK-002)"`
>     — no `Co-Authored-By`, no `🤖 Generated with Claude Code`.
> 10. `git push -u origin feat/phase8-regime-runtime`
> 11. `gh pr create --title "PR-P.2 — Regime runtime node (Phase 8 Step 8.4)" --body "<verbatim body below>"`
> 12. Wait for all 8 required checks green, including `contract-compat` (RegimeState was locked from Phase 4).
> 13. **STOP. Report PR URL, test count delta, contract-compat status. Wait for Charles to say "merge it".**
>
> **PR body template:**
> ```
> ## Summary
>
> Phase 8 Step 8.4 — Regime Agent runtime node. Loads `current_paper.regime_v0_1_0` from `models/registry.yaml` at node startup and exposes `predict(state: MarketState) -> RegimeState`.
>
> ## Contract
>
> - Input: `MarketState` (existing, from contracts.py).
> - Output: `RegimeState` — one of 4 HMM states + confidence ∈ [0, 1].
>
> ## Tests
>
> - `tests/runtime/test_regime_node.py` — mocked artifact, fixture states, asserts shape + 4-state reachability.
> - Full pytest: <N> passed, 7 skipped (was 612 + 7 before this PR).
>
> ## References
>
> - LOCK-001 (three-group invariants)
> - LOCK-002 (RegimeState contract — locked in Phase 4)
> - Manual §10 Phase 8 Step 8.4
> ```

On "merge it":

```bash
gh pr merge <num> --squash --delete-branch
git fetch origin --prune && git checkout main && git pull origin main
git worktree remove worktrees/regime-runtime
```

Append to MASTER_LOG:
```
2026-05-19 | PR-P.2 squash <sha> | Phase 8 Step 8.4 — Regime runtime node | contract-compat green (RegimeState)
```

---

## Stage 3 — Auditor spawn (Step 8.7)

**Precondition:** Stage 1 AND Stage 2 squash-merged on main.

Spawn the `auditor` subagent with this objective verbatim:

> You are Auditor (Governance Board, Group C). Read-only review of the two merged Phase 8 PRs in worktree `worktrees/board-regime-audit/`.
>
> **Tasks:**
> 1. `git worktree add worktrees/board-regime-audit main`
> 2. `cd worktrees/board-regime-audit`
> 3. Identify the two squash commits from Stages 1 and 2 on main (recent PR-P.1 and PR-P.2 entries in MASTER_LOG).
> 4. For each commit: read the full diff line-by-line.
> 5. AFML methodology checklist (per manual §5):
>    - No look-ahead in the 6-vector input construction.
>    - HMM fit uses train period only (2010–2023 SPY+VIX), no holdout leakage.
>    - LightGBM twin uses the same feature set, no extra features.
>    - Viterbi-vs-argmax cross-check is correctly defined.
> 6. Three-group invariants checklist (per manual §6 and LOCK-001):
>    - PR-P.1 (Quants) edits only `src/optionsr/sleeves/_regime/`, `feature_registry/`, `notebooks/research/`. Did NOT touch `agents/`, `infra/`, or `models/registry.yaml` directly (registry write must be via `scripts/promote.py`).
>    - PR-P.2 (Devs Runtime) edits only `src/optionsr/agents/regime.py` + `tests/runtime/`. Did NOT touch sleeves, signals, indicators, or contracts.
>    - No strategy-sleeve-to-strategy-sleeve imports (N/A here, but check the regime module's imports).
>    - `RegimeState` contract unchanged (no new LOCK file needed unless it was modified).
> 7. Write a structured report to `optionsr_logs/board_reports/regime_v0_1_0_audit.md` with:
>    - **Verdict:** PASS or FAIL.
>    - **AFML checklist:** each item ✓ or ✗ with reasoning.
>    - **Three-group checklist:** each item ✓ or ✗ with reasoning.
>    - **Violations:** bulleted list with file:line for any concrete issue.
>    - **Required fixes:** if FAIL, list minimum changes for PASS.
> 8. **Do NOT push code. Do NOT open PRs.** Comments only.
> 9. Commit the board report direct to main (it's a read-only artifact in a write-allowed path):
>    `git add optionsr_logs/board_reports/regime_v0_1_0_audit.md && git commit -m "audit(phase8): Regime v0.1.0 board report — <PASS|FAIL>" && git push origin main`
> 10. Report: verdict, violation count, report path.
>
> If FAIL: STOP. Charles decides whether to revert PR-P.1, PR-P.2, or open a fix PR.

---

## Stage 8.8 — Phase 8 closeout

After Auditor PASS:

```bash
# Append to MASTER_LOG, direct to main
echo "2026-05-19 | Phase 8 complete | Regime Agent live, A→B handoff exercised | Auditor PASS (regime_v0_1_0_audit.md)" >> optionsr_logs/MASTER_LOG.md
git add optionsr_logs/MASTER_LOG.md
git commit -m "docs(master-log): Phase 8 complete"
git push origin main
```

Update PROGRESS.md with a Phase 8 closeout section (the `progress-required.sh` hook will demand it).

Report Phase 8 complete to Charles. Next workstream: Phase 9 — Sleeve A end-to-end via `lead-a` persona in `worktrees/sleeve-A-v0.1.0/`.

---

## PR-P.0.7 — Real OI-weighted GEX + VIX term-structure slope (LOCK-006 5-vector)

PR-P.0.6's proxy backfill returned 502 in practice (auth-header / URL bug
under diagnosis). The endpoint itself is reachable: a curl with token in
the query string against `/datav2/hist/strikes?token=…&ticker=SPY&tradeDate=2023-01-03`
returns 200 with full strike-level gamma + OI + stockPrice. PR-P.0.7
ships `orats_gex_real.py` using that proven URL pattern.

At the same time the LOCK-006 input is **redefined from 6-vector to
5-vector**, dropping dark-pool (no historical depth available from either
UW or ORATS) and replacing it with VIX term-structure slope (a textbook
regime indicator, computable from data already backfilled).

### LOCK-006 5-vector

1. spot return (from orats_cores)
2. ATM IV level (from orats_cores)
3. IV term-structure slope (`vix_slope` — replaces dark-pool)
4. GEX total (`orats_gex_real`)
5. GEX call/put ratio (`orats_gex_real`)

LOCK-006 gates UNCHANGED: HMM ≥ 0.10 nats/bar, LightGBM AUC ≥ 0.60
(binary, K=5), HMM-vs-LightGBM agreement ≥ 70%.

### Why dark-pool dropped

- Unusual Whales historical Greek-Exposure + Dark-Pool endpoints return
  403 for pre-2022 trade dates (verified by Charles on 2026-05-19).
- ORATS exposes no dark-pool endpoint.
- VIX term-structure slope is a textbook regime indicator (well-known
  contango / backwardation flip), uses already-backfilled VIX cores
  parquet, and adds zero new API spend.

### Stage 1 prerequisites (revised)

- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_cores_summaries_*.parquet`
- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_gex_real_*.parquet`
- `s3://optionsrr-data-569016464204/historical/VIX/vix_slope_*.parquet`
- Verify: `python -m optionsr.data.historical verify s3://optionsrr-data-569016464204/historical/`

### Deprecated modules (kept for history)

- `orats_gex_proxy.py` — superseded by `orats_gex_real.py` (502 in production).
- `orats_darkpool_proxy.py` — dropped from LOCK-006 input.
- `uw_darkpool.py` — UW historical unavailable pre-2022.

---

## PR-P.0.7.1 — Backfill resilience hot-fix

PR-P.0.7's backfill ran to completion but two of four `orats_gex_real`
tasks failed at the very end:

- SPY × orats_gex_real: empty-body JSON parse error mid-run, killed
  the task before its in-memory rows could be written.
- VIX × orats_gex_real: botocore `endpoints.json` lazy-load race
  during the final S3 write, after 80k+ HTTP calls in the session.

PR-P.0.7.1 ships:

- `orats_gex_real.py` — skips days with empty bodies / missing
  `data` keys / empty `data` arrays, logging WARNINGs instead of
  raising.
- `_orats_base.py` — writes parquet locally first
  (`/tmp/optionsrr-backfill/...`) before uploading to S3, with
  3-attempt exponential-backoff retry and a non-raising recovery
  path. Caches the boto3 Session/S3 client at module level to
  dodge the endpoints race.
- `cli.py` — new `upload <LOCAL_ROOT> <S3_URI>` subcommand to
  recover partial backfills.

LOCK-006 gates and 5-vector definition unchanged.

---

## PR-P.0.6 — ORATS-derived proxy sources (UW replacement)

Today's backfill run found that Unusual Whales' historical Greek-Exposure
and Dark-Pool endpoints return 403 for pre-2022 dates, so PR-P.0.5's
`uw_gex.py` and `uw_darkpool.py` cannot cover the LOCK-006 training window
(2010-01-01 through 2026-05-01).

PR-P.0.6 ships two ORATS-derived replacements:

- `orats_gex_proxy.py` — per-trade-date GEX from ORATS strike-level greeks
  + open interest. Schema: `trade_date`, `ticker`, `gex_total`, `gex_call`,
  `gex_put`, `spot_gamma_strike`.
- `orats_darkpool_proxy.py` — block-size unusual-options-activity proxy
  (5x-avg volume + OI-change gate). Schema: `trade_date`, `ticker`,
  `block_flow_score`, `block_call_score`, `block_put_score`,
  `n_unusual_strikes`.

`uw_gex.py` and `uw_darkpool.py` are frozen as legacy in this PR and will
be deprecated separately. LOCK-006 gates unchanged; LOCK-007 untouched
(live S_IV client is not modified).

Stage 1 prerequisite list (revised):
- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_cores_*.parquet`
- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_gex_proxy_*.parquet`
- `s3://optionsrr-data-569016464204/historical/{SPY,VIX}/orats_darkpool_proxy_*.parquet`

---

## Stage 1 prerequisites (must be true before Lead-C resumes)

- `s3://optionsrr-data-569016464204/historical/SPY/` and `.../VIX/` carry the parquet files for ORATS cores+summaries, ORATS GEX proxy, and ORATS dark-pool proxy across 2010-01-01..2026-05-01.
- Verify via: `python -m optionsr.data.historical verify s3://optionsrr-data-569016464204/historical/`.
- Backfill is run manually by Charles (paid pulls) — not in CI, not by Lead-C.

---

## Hard constraints — apply across all 3 stages

- **Branch names:** flat, no extra slashes beyond `feat/`.
- **Commit messages:** no `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code` footers, ever.
- **Data vendors:** ORATS + Unusual Whales only. Never Polygon, Massive, ThetaData.
- **Broker (if any code path needs it):** `ib_async` only, never `ib_insync`.
- **Registry mutation:** only via `scripts/promote.py`. Direct edits to `models/registry.yaml` are a CI hard-fail.
- **Each stage stops before squash-merge and waits for Charles' "merge it".** Do not auto-merge.
- **PROGRESS.md hook:** if the `progress-required.sh` hook fires, append a section summarising what changed before exiting.
