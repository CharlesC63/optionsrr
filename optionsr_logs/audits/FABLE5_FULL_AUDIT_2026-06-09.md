# FABLE5 FULL AUDIT — 2026-06-09

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Audit id:** AUDIT-FABLE5-20260609 · **Handoff:** `optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md`
**Auditor:** `audit_agent` role — `claude-fable-5` (primary) / `claude-opus-4-8` (fallback), `FABLE5_AUDIT` default-on per `models/registry.yaml`
**Tree audited:** branch `pr/fable5-fullaudit-037` @ `85befc6` (= `main` @ `16dc924`, includes `d031e52`) + the uncommitted Fable-5 wiring and tonight's smoke artifacts
**Method:** 8 read-only section auditors + independent adversarial verifiers on every non-PASS finding (36 agents, 718 tool invocations); zero network calls; all data read from the local lake cache `data/cache/orats_lake/**` (the handoff's `data/orats_lake/**` path is stale)
**Grading:** PASS / WARN / FAIL / BLOCKER per check; where an adversarial verifier recalibrated a grade, both appear in the section's findings ledger
**Totals:** 0 BLOCKER · 2 FAIL (sustained) · 26 WARN · 36 PASS across 64 graded checks

---
## Section 1 — Executive summary

**OptionsRR is NOT safe to run unattended on the Mac mini M4 today.** The safety boundary to live capital is intact — the kill file halts before any LLM call, `current_live` fails closed against `initiated_by="research_loop"`, the Board is veto-only, and no call path exists from the research loop to the broker adapter (Sections 2, 7, 8). What is not yet safe is the *evidence chain*: within the last 24 hours an orphaned prereg commit, a lost trial-manifest increment, and an activity-ledger gap all occurred on a machine with no off-machine mirror of `optionsr_logs/reports/`, `data/cemetery.parquet`, or `optionsr_logs/activity/` — an unattended mini failure (or another working-tree reset) silently destroys the audit trail the fund's governance depends on (S2-V6, S6-V5, S2-V10).

**Method.** This audit was performed by the `audit_agent` role (`claude-fable-5` primary, `FABLE5_AUDIT` flag default-on) as 8 parallel read-only section auditors plus independent adversarial verifiers on every non-PASS finding — 36 agents, 718 tool invocations, all evidence re-derived from the working tree and the local lake cache with zero network calls. Where a verifier recalibrated a severity, both grades are shown in the section's findings ledger. The audit's own ledger record (a non-zero `cost_usd_estimate` Fable 5 call) is at `optionsr_logs/activity/research/2026-06-10.jsonl` (UTC date), `correlation_id=AUDIT-FABLE5-20260609`, `cost_usd_estimate=20.9233`.

### BLOCKERs

- **None.** In particular: LOCK-027's gate constants are bit-exact in `src/optionsr/lib/afml/gates.py:78-82` (S4-V1, S8-V2); no live-order path is reachable from research (S7-V1/V3, S8-V3); the installed `anthropic` SDK 0.107.1 physically can call `claude-fable-5` (S9-V2).

### FAILs

- **S2-V6 — The audit trail is mutable in practice.** All three legs observed inside 24 hours: an orphaned prereg commit (reflog-only after a reset), a trial-manifest increment lost to a working-tree revert, and a ledger gap for a crashed cycle. Sustained on adversarial review. (Section 2)
- **S5-V1 — The cemetery moratorium calendar is holiday-naive.** `cemetery.py:138` `_add_trading_days` counts weekdays only; 2026-06-09 → 2027-05-27 spans 243 real NYSE trading days, not 252 — the moratorium expires ~9 trading days (14 calendar days) early. The handoff's own rubric grades week-plus drift a FAIL: the calendar source is wrong. Internally consistent and enforced, but semantically not "252 trading days". (Section 5)
- Two findings originally graded FAIL were recalibrated to WARN by their adversarial verifiers: **S6-V5** (no off-machine mirror — expected, deferred PR-PERSIST-034 state, not wrong behavior; still the single largest operational risk) and **S7-V1** (the broker adapter module loads eagerly into every research process via `optionsr.agents.__init__` — but the cert hard-assert holds and no call path exists).

### Top 5 WARNs to address before flipping `FABLE5_HYPOTHESIS=true`

1. **S9-V3 — The new registry knobs are unwired.** `adaptive_reasoning`, `max_tokens_output`, and `timeout_seconds` in `claude_models` are consumed by nothing; flipping the flag would run Fable 5 with the call sites' hardcoded Opus-era parameters (e.g. `max_tokens=1200` in `hypothesis.py`), not the configured envelope.
2. **S9-V5 — Worst-case ADVANCE-cycle cost lands exactly at the $10.00 ceiling** at registry output maxima, and nothing bounds the input side. Add the per-cycle cost guard before giving the loop a 2× price brain.
3. **S6-V5 — Single-machine blast radius.** Mirror `reports/`, `cemetery.parquet`, and `activity/` off-machine and auto-push prereg commits (PR-PERSIST-034). Tonight's prereg commit itself is unpushed.
4. **S3-V5 — The lake's `summaries` coverage ends 2025-04-30**, so the final 41 OOS trading days of any campaign in that window are structurally trigger-blind — silently. Backfill and add a coverage tripwire to `_derive_monies_forecast` before trusting new campaign windows.
5. **S2-V10 — A cycle that crashes mid-flight leaves zero trace in the durable ledger.** Unattended, silent death is indistinguishable from idle; emit a `research.cycle_error` tombstone from a top-level handler.

**Lead-session addendum (outside the 8 sections).** Five stale guild locks from the 2026-06-08 autonomy smoke persist at `optionsr_logs/work_orders/_locks/` (`lead-b/c/platform/infra/runtime.lock`); `dispatch.py:87` consults that machine-global directory even when a hermetic queue is injected, which (a) would make the real swarm dispatcher treat five guilds as permanently busy and (b) makes `tests/swarm/test_dispatch.py::test_dispatch_once_fans_out_to_free_guilds` fail on this machine while passing in CI's clean checkout. WARN; operator should clear the locks and the dispatcher should scope its lock dir to the injected queue.

---

## Section 2 — Process audit

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S2-V1 | **PASS** | Campaign-loop call chain wired exactly as documented | — |
| S2-V2 | **PASS** | Ledger and call-site reconciliation is clean — no orphan events | — |
| S2-V3 | **PASS** | Board consulted only on ADVANCE; confirmed in code, ledger, and tests | — |
| S2-V4 | **PASS** | current_live fails closed for any non-human initiator | — |
| S2-V5 | **WARN** | Prereg-before-gate is structurally ordered, but commit success is best-effort and over-reported | confirmed, grade sustained |
| S2-V6 | **FAIL** | Audit trail is mutable in practice: orphaned prereg commit, lost trial increment, ledger gap — all within 24h | confirmed, grade sustained |
| S2-V7 | **PASS** | FAIL -> cemetery routing verified end to end with a 252-trading-day moratorium | — |
| S2-V8 | **PASS** | UNDERPOWERED routes to report-only per LOCK-027 — the handoff's 'UNDERPOWERED -> discovery_inbox' premise is factually wrong | — |
| S2-V9 | **WARN** | PR-AUTOROUTE-032 router exists but did not fire on the one board-blocked campaign | confirmed, grade sustained |
| S2-V10 | **WARN** | A cycle that crashes mid-flight leaves zero trace in the durable ledger | confirmed, grade sustained |

### 2.1 Campaign-loop call chain, re-walked hop by hop

The wiring matches the documented design. Scheduler entry `scripts/research/run_loop_cycle.py:248-274` (`main`) checks arming via `_is_armed()` (`run_loop_cycle.py:89-93`: `ENABLED` flag or `RESEARCH_LOOP_ENABLED` env) and runs a cheap `SafetyControls.preflight_halt_reason()` (`src/optionsr/agents/research/controls.py:106`) *before* any client construction, then calls `build_loop_config(enabled=True)` (`run_loop_cycle.py:195-245`) and `run_cycle(cfg)` (`run_loop_cycle.py:270`). The supervised smoke `scripts/research/smoke_one_cycle.py:53-54` reuses the identical production wiring, armed in-process only.

`run_cycle` (`src/optionsr/agents/research/loop.py:204-376`) is straight-line code in this order:

| Step | Lines | Hop |
|---|---|---|
| preflight | `loop.py:209-212` | `controls.preflight_halt_reason()` |
| hypothesis | `loop.py:215-232` | `ClaudeHypothesisAgent.propose` (`hypothesis.py:164-191`; LLM call via `messages_create_with_fallback` at `hypothesis.py:143` in the current tree) |
| cemetery check | `loop.py:235-237` | `dead_signal_ids` (`cemetery.py:34-64`) |
| prereg write + commit | `loop.py:240-243` | `_write_prereg` (`loop.py:112-128`) then `prereg_commit_fn` (`run_loop_cycle.py:173-192`) |
| kill recheck | `loop.py:246-251` | `controls.kill_requested()` (`controls.py:72`) |
| campaign | `loop.py:255` | `EdgeCampaignRunner.run` (`campaign_runner.py:133`; ok result `:205-218`, blocked result `:276-289`, artifact written via `_write_artifact` `:433`) |
| blocked routing | `loop.py:269-273` | `_route_discovery_inbox` (`loop.py:156-177`) + report; gate never runs on a non-`"ok"` campaign |
| gate (BINDING) | `loop.py:276` | `evaluate_gate` (`gate.py:35-88`) → `stage_b_gate` + `delta1_oos_verdict` from `lib/afml/gates.py` only |
| trial manifest +1 | `loop.py:287-289` | `run_loop_cycle.py:160-168` subprocess → `scripts/log_trial.py:249-266` (`cmd_increment` under advisory lock, atomic write `:193-203`) |
| FAIL | `loop.py:292-296` | `write_failed_cells` (`cemetery.py:67-117`) |
| UNDERPOWERED | `loop.py:298-303` | report only — no cemetery (LOCK-027) |
| ADVANCE → Board | `loop.py:306-317` | `run_board` (`board.py:61-101`) |
| Board dissent | `loop.py:319-331` | `_route_needs_human_review` (`loop.py:143-153`) + anomaly record |
| unanimous PASS | `loop.py:333-376` | cap slot consumed first (`record_promotion`, `controls.py:97`), record via `write_auto_promotion_record` (`board.py:104`), then `promote_fn` → `scripts/promote.py:426` (`promote()`), adapter at `run_loop_cycle.py:122-154` |

Every disposition writes the edge report via `_write_report` (`loop.py:180-201`) → `write_edge_report` (`reports.py:102`), bound at `run_loop_cycle.py:240`. Every ledger write goes through `_log` (`loop.py:100-109`) → `log_activity` (`src/optionsr/lib/activity_log.py:147-205`: `O_APPEND` + `flock` + `fsync`, never raises). LOCK-027 constants in `src/optionsr/lib/afml/gates.py:78-82` read exactly `SHIP_AUC_MIN = 0.55`, `SHIP_PATH_IC_MIN = 0.04`, `SHIP_DSR_MIN = 0.95`, `SHIP_SHARPE_MIN = 1.0`, `STAGE_A_MIN_EVENTS = 30` — no drift, and `gate.py` imports them rather than hand-rolling literals (`gate.py:14-21`).

### 2.2 `log_activity` call sites vs. the real ledger

Grep of `src/optionsr/agents/research/` + `scripts/research/` finds exactly four `log_activity(` call sites: `loop.py:101` (the `_log` wrapper), `auth.py:281` + `auth.py:311` (new, uncommitted Fable-5 wiring), and `autoroute.py:714` (its `_log` wrapper). Event names by call site:

- `loop.py` (16): `research.loop_halt` (:211, :248), `research.hypothesis_skipped` (:219), `research.hypothesis_drafted` (:226), `research.cemetery_skip` (:236), `research.prereg_committed` (:243), `research.campaign_launched` (:258), `research.blocked` (:272), `research.gate_result` (:278), `research.trial_logged` (:289), `research.cemetery_write` (:294), `research.gate_underpowered` (:299), `research.board_verdict` (:310), `research.board_blocked` (:328), `research.auto_promotion_record_written` (:346), `research.promotion` (:359), `research.edge_report_written` (:201).
- `auth.py`: `research.fable5_safeguard_hit` (:283 block), `research.llm_call` (:311 block).
- `autoroute.py` (domain `"autoroute"`, `autoroute.py:64-66`): `autoroute.skipped_unanimous_pass` (:752), `autoroute.prompt_written` (:775 and :970), `autoroute.scan_failed` (:857).

Parsing `optionsr_logs/activity/research/2026-06-09.jsonl` with json (17 rows, single actor `research_loop`, two correlation ids):

```
2 research.hypothesis_drafted   2 research.prereg_committed   2 research.campaign_launched
2 research.gate_result          2 research.trial_logged       3 research.board_verdict
2 research.edge_report_written  1 research.board_blocked      1 research.cemetery_write
distinct correlation_ids: CAMP-14b3bce9484748dc, CAMP-1787a8f15e3d40d7
```

Reconciliation: all 9 distinct ledger events map 1:1 to `loop.py` call sites — **no ledger event lacks a call site**. Call sites that never fired tonight (`loop_halt`, `hypothesis_skipped`, `cemetery_skip`, `gate_underpowered`, `auto_promotion_record_written`, `research.promotion`) are dispositions that simply did not occur — fine. `research.llm_call` / `research.fable5_safeguard_hit` are absent because that wiring postdates the smoke: the 17:58 EDT failed-smoke traceback shows `hypothesis.py:116` calling `client.messages.create` directly (pre-Fable-5 path), and `git show 85befc6:src/.../auth.py | grep -c llm_call` returns 0. Explained, not suspicious. One naming nit: `research.campaign_launched` is emitted *after* `campaign_runner.run` returns (`loop.py:255-263`) — the morning campaign's "launched" timestamp (07:57:31Z) is actually 46 minutes after its prereg (07:11:00Z), i.e. completion time.

The day held **two** gate-adjudicated campaigns, not one: morning `CAMP-14b3bce9484748dc` (07:10–07:59Z) drew `gate_result` ADVANCE on degenerate pre-LOCK-031 numbers (`n_events 7,435,260`, `net_sharpe 101.38`, `oos_net_sharpe 1287.33`, `dsr 1.0`) — the duplicate-event bug fixed later that day in `0327990`/`d031e52`; evening smoke `CAMP-1787a8f15e3d40d7` (22:02Z) drew FAIL with exactly the handoff's numbers (`dsr NaN`, `net_sharpe 0.216`, `n_events 21`, `oos_dsr 0.8307`, `oos_net_sharpe 1.2659`).

### 2.3 Board fires only on ADVANCE — proven in code and in the ledger

The FAIL branch returns at `loop.py:292-296` and the UNDERPOWERED branch returns at `loop.py:298-303`; `run_board` is reachable only after both returns, at `loop.py:306-308` ("gate.verdict == \"ADVANCE\": a survivor. ONLY now is the Board consulted"). `run_board` itself is veto-only (`board.py:45-58`: silence or ambiguity resolves to CONCERNS/FAIL, never PASS). Hermetic pins: `tests/agents/research/test_loop.py:204` (`test_llm_verdict_can_never_override_deterministic_fail`), `:188`, `:225` — all pass (21/21, see 2.4).

Ledger confirmation: zero `research.board_verdict` rows carry `CAMP-1787a8f15e3d40d7` — the evening FAIL never reached the Board. **Handoff premise needs one qualifier:** the Board *did* run earlier the same UTC day, on the morning ADVANCE (`CAMP-14b3...`), and blocked it 0-for-3 (`auditor:CONCERNS, tester:FAIL, risk:CONCERNS`, ledger 07:59:32-33Z), writing `optionsr_logs/research/needs_human_review/NEEDS-REVIEW-CAMP-14b3bce9484748dc.md` per `loop.py:326`. That is the defense-in-depth working as designed: a degenerate gate ADVANCE was caught by the reviewers (the risk audit explicitly flagged "DSR pinned exactly at 1.0 ... degenerate/short-circuited computation").

### 2.4 `current_live` fails closed for the loop

The raise site is `scripts/promote.py:452-458`: any `slot == "current_live"` with `initiated_by` outside the allowlist raises `LoopLivePromotionRejected` (`promote.py:407`), *before* any registry or git side effect. The allowlist is `_LIVE_GRANT_INITIATORS = frozenset({"human"})` (`promote.py:423`) — fail-closed: `None` and every autonomous name are rejected. The loop hardcodes `initiated_by="research_loop"` (`loop.py:354`; mirrored in the adapter `run_loop_cycle.py:122-154`). Pinning tests: `tests/registry/test_promote_loop_rejection.py:44` (loop initiator), `:51` (`None` fails closed), `:57` (future autonomous initiator), `:64` (human grant clears step 1b), plus the loop-to-`current_paper` path at `:71`.

```
$ PYTHONPATH=src .venv/bin/pytest tests/agents/research/test_loop.py tests/registry/test_promote_loop_rejection.py -q
21 passed in 1.25s
```

### 2.5 Prereg committed before the campaign/gate — structural, with one soft spot

Ordering is enforced by straight-line code, not convention: step 4 (`_write_prereg` + `prereg_commit_fn`, `loop.py:240-243`) executes before the campaign (`loop.py:255`) and the gate (`loop.py:276`); there is no code path to the gate that skips step 4. Pinned by `tests/agents/research/test_loop.py:232-239` (`order.index("prereg") < order.index("campaign")`). Tonight's evening cycle proves it live: prereg commit `16dc924` ("prereg: H-57ffe7e7 (CAMP-1787a8f15e3d40d7)") carries committer date `2026-06-09T18:02:29-04:00` = 22:02:29Z, seven seconds before `research.gate_result` at 22:02:36.047Z.

The soft spot (WARN): the production `prereg_commit_fn` is explicitly best-effort — `run_loop_cycle.py:187-190` catches `CalledProcessError`/`OSError` and `pass`es, and the cycle continues. Worse for auditability, `loop.py:241-243` emits `research.prereg_committed` *unconditionally* after invoking the (error-swallowing) hook, so the ledger event can assert a git commit that never landed. Also `prereg_commit_fn` is `Optional` (`loop.py:91`, `:241`) — a config omitting it still runs campaigns.

### 2.6 Disposition routing — verified, with two handoff premises corrected

- **FAIL → cemetery: PASS.** `loop.py:292-296` → `write_failed_cells`, which buries only `verdict == "FAIL"` cells (`cemetery.py:78`) with a 252-trading-day moratorium (`cemetery.py:21`, `:85`, weekday-walk at `:137-145`). Verified in the parquet: 17 rows; last row `signal_id=EDGE-01-ivfcst-revert-short`, `retirement_date=2026-06-09`, `moratorium_until_date=2027-05-27`, `triggering_detector=research_loop`, reason `gate FAIL (research_loop): n_events_discovery=21.0000, n_events_oos=86.0000` — matching ledger `research.cemetery_write {buried: 1}` at 22:02:36.105Z.
- **UNDERPOWERED → discovery_inbox: handoff premise is WRONG.** UNDERPOWERED routes to a `gate_underpowered` report only — no cemetery, no inbox (`loop.py:298-303`; `gate.py:61-63` "no FAIL, no cemetery row per LOCK-027"). The discovery inbox is the destination for *blocked-on-data/engine* campaigns (`campaign.status != "ok"`, `loop.py:269-273` → `_route_discovery_inbox` `loop.py:156-177`), which never reach the gate. Verified: `optionsr_logs/discovery_inbox.md` holds exactly the two 2026-06-08 `blocked_on_data` entries (`CAMP-f0413f...`, `CAMP-b7ab01...`) matching the Jun 8 ledger. The code conforms to LOCK-027; only the handoff's description was off.
- **ADVANCE → Board: PASS** (see 2.3).
- **PR-AUTOROUTE-032 is a different router than the handoff implies.** `autoroute.py:1-13` documents it as the *board-audit → draft Lead-prompt* router for non-unanimous Board verdicts (`route_campaign`, `autoroute.py:727+`; events under domain `"autoroute"`). It is not wired into `run_cycle`; it runs via `scripts/research/autoroute_daemon.py`, and the launchd plist ships disabled (`scripts/research/com.optionsrr.research-loop.plist.disabled`). Consequence tonight (WARN): the one genuinely board-blocked campaign (`CAMP-14b3...`) produced no routed work order — no `optionsr_logs/activity/autoroute/` directory, no `optionsr_logs/autoroute_state.json`, and no `PR-AUTO-*_Lead_prompt.md` in `optionsr_logs/handoffs/`. The autonomy chain's "last manual link" is closed in code but was not armed when it was needed.

### 2.7 Audit-trail durability — the trail is mutable in practice (FAIL)

Three independent losses, all on this machine, all within 24 hours:

1. **Orphaned prereg commit.** The morning campaign's prereg commit exists only in the reflog: `91ab35f HEAD@{23}: commit: prereg: H-24d7f9e2 (CAMP-14b3bce9484748dc)`. It is unreachable from any ref (`git log --all -- optionsr_logs/research/prereg/PREREG-CAMP-14b3bce9484748dc.md` returns nothing), and the prereg file itself is gone from the working tree — the subsequent `pr/gate-fix-031` rebase (reflog `HEAD@{19-22}`) picked only the LOCK-031 fix and dropped the prereg. The prereg-first discipline executed correctly at runtime and was then silently destroyed by ordinary git workflow.
2. **Lost trial-manifest increment.** The ledger records `research.trial_logged {n: 5}` for *both* campaigns (07:57:41Z and 22:02:36Z), but `optionsr_logs/trial_manifest.json` history holds a single `n=5` entry (`ts 2026-06-09T22:02:36Z`, `git_commit 16dc924`) on top of `n=4` from 2026-06-08. The morning increment (4→5) was a working-tree write that a later checkout/reset reverted, so the evening run re-issued the same `n=5`. The global trial count — the platform's multiple-testing denominator — now under-counts adjudicated trials by at least one. (Cross-reference for the gate-math section: `gate.py:46`/`:52` feed `campaign.n_study` (=1) as `n_trials` into both gate helpers; the global manifest is incremented *after* the gate at `loop.py:287-289` and never feeds the DSR deflation — exactly what the morning risk reviewer flagged: "Re-derive DSR with the true trial count.")
3. **Ledger gap.** `CAMP-6ec65aa7c1464450` has *two* reachable prereg commits (`2733892` at 00:02 EDT, duplicated by a rebase pick as `b83e7be` at 01:50 EDT) yet zero rows in any activity file (`grep -c 6ec65aa7 optionsr_logs/activity/research/*.jsonl` → 0,0) — that cycle's durable ledger lived in another checkout/worktree and is gone, while its git artifact survived twice.

Net: git prereg commits and the activity ledger diverge in *both* directions for 2 of the 5 campaigns visible this week. Each individual mechanism (`log_trial.py` advisory-locked atomic write, `O_APPEND` ledger, prereg-first commit) is sound in isolation; durability fails because the increments and the untracked ledger ride the mutable working tree across branch switches, rebases, and worktrees.

### 2.8 Crashed cycles are invisible in the durable ledger (WARN)

Two failed smokes preceded tonight's successful one (`optionsr_logs/smokes/smoke_20260609_174945.log`, `smoke_20260609_175834.log`): `anthropic.AuthenticationError: 401 invalid x-api-key` raised inside `hypothesis.py` propagated uncaught through `run_cycle` (`loop.py:216`) and killed the process. Neither attempt left a single row in the activity ledger — `run_cycle` has no top-level exception handler that emits a `research.cycle_error` event (its docstring promises only "never raises on a Board error", `loop.py:205`, and `run_board` does catch reviewer exceptions, `board.py:91-100`). For an audit-everything posture, a cycle that dies mid-flight should still leave a durable tombstone; tonight it left only an operator-side log file.

### Tonight's smoke, reconciled end to end

For `CAMP-1787a8f15e3d40d7`: prereg committed (`16dc924`, 22:02:29Z) → campaign ok (`n_study=1`) → gate FAIL at 22:02:36.047Z (stage-B UNDERPOWERED at n=21 < `STAGE_A_MIN_EVENTS=30` with `dsr=NaN`; the binding FAIL from the delta-1 OOS leg, `oos_dsr 0.8307 < 0.95` at n=86 — `gate.py:61-66` correctly resolves mixed UNDERPOWERED+FAIL to FAIL) → trial `n=5` → cemetery row 17 with moratorium 2027-05-27 → edge report `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md` (`outcome=gate_fail`) → no Board, no registry write. Every hop matches the code path documented in 2.1.

---

## Section 3 — Data audit

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S3-V1 | **PASS** | Discovery n_events=21 reconciles exactly (cache-only, zero network) | — |
| S3-V2 | **PASS** | OOS n_events=86 reconciles: 87 distinct trigger days, 86 priced | — |
| S3-V3 | **WARN** | LOCK-031 misattributes the 87-to-86 delta: it is DIA 2024-10-09 non_positive_credit, not a 2025-H1 missing-strikes day | confirmed, grade sustained |
| S3-V4 | **PASS** | Spot-checks 6/6 bit-exact: iv_fcst_ratio == iv_30d_smv / interp(ATM fcst, 20-DTE) | — |
| S3-V5 | **WARN** | Lake summaries coverage ends 2025-04-30: final 41 OOS trading days are structurally trigger-blind, silently | confirmed, grade sustained |
| S3-V6 | **PASS** | Cemetery parquet: 17 rows, column set/order exactly matches the 14 declared columns, moratorium arithmetic verified | — |
| S3-V7 | **WARN** | Cemetery schema is NOT declared in LOCK-028 (handoff drift), and three value-level deviations from cemetery_entry.v1.json exist | confirmed, grade sustained |
| S3-V8 | **PASS** | Lake immutability holds: only write-once cache mirrors on fetch; no research-loop path can mutate existing lake data | — |

**Method note (read-only, zero network).** Every reproduction below ran `PYTHONPATH=src .venv/bin/python` against the local lake cache only. Network was made impossible two ways: a poisoned `client_factory` that raises on any S3 client construction, plus `out_uri="file:///tmp/__no_such_lake__/historical/"` so a cache miss resolves to "partition absent" (`None`) exactly as a `NoSuchKey` would (`src/optionsr/data/orats_lake.py:149-153`, `:372-381`) — with no fetch, there is also no cache-mirror write (`load_iv` only mirrors non-`None` fetches, `orats_lake.py:380-381`). Verified after the fact: `find data/cache -newermt "2026-06-09 19:50" -type f` returned nothing; the only modified file under `data/` is the smoke's own pre-existing cemetery append.

### 3.1 `iv_fcst_ratio` is a read-time derived column — reproduced; discovery reconciles to 21 exactly

`iv_fcst_ratio` is never stored in a lake parquet. `load_iv(ticker, "monies_forecast", ...)` attaches it at read time (`orats_lake.py:398-407` → `_derive_monies_forecast`, `orats_lake.py:232-315`): the ATM (`moneyness == 50`, i.e. delta≈50 on ORATS's 0–100 delta grid) forecast term structure is linearly interpolated in DTE to exactly 20 days (`_FCST_HORIZON_DTE = 20`, `_ATM_DELTA = 50.0`, `_TENOR_FALLBACK_DTE = 10`, `orats_lake.py:201-203`; interpolator `orats_lake.py:206-229`), then divided into `summaries.iv_30d_smv` joined per trade date (`orats_lake.py:296-308`), and the per-date scalar is broadcast to every row of the forecast frame (`orats_lake.py:311-315`). The campaign runner builds triggers over the full `[discovery_start, oos_end]` span (`campaign_runner.py:149-151`), thresholds `iv_fcst_ratio > 1.15` (`campaign_runner.py:317-326`), collapses to one row per `(ticker, trade_date)` via `_one_trigger_per_trade_date` — `drop_duplicates(subset=["ticker", "trade_date"], keep="first")` after a strongest-`|signal − threshold|` sort (`campaign_runner.py:552-582`, LOCK-031 D1) — then slices discovery/OOS by `trade_date` (`campaign_runner.py:161-163`).

Reproduction (all four tickers, full span 2023-01-01..2025-06-30, cache-only):

```
SPY: raw crossing rows=21336  distinct (ticker,trade_date)=30
QQQ: raw crossing rows=17913  distinct (ticker,trade_date)=27
IWM: raw crossing rows=17409  distinct (ticker,trade_date)=27
DIA: raw crossing rows=9513   distinct (ticker,trade_date)=24

DISCOVERY 2023-01-01..2024-06-30: distinct trigger (ticker,trade_date) = 21
arithmetic: DIA:4 + IWM:5 + QQQ:5 + SPY:7 = 21
```

This matches `n_events_discovery = 21` in the gate metrics (`optionsr_logs/smokes/summary_20260609_180322.md:22`) and the campaign artifact (`optionsr_logs/research/artifacts/CAMPAIGN-CAMP-8c8e3317c8814544.json`, hypothesis `H-57ffe7e7`: `n_events_discovery = 21`). A bonus cross-check: my raw pre-dedup crossing rows total 21,336 + 17,913 + 17,409 + 9,513 = **66,171**, which equals LOCK-031's recorded pre-fix totals 12,306 (discovery) + 53,865 (OOS) = 66,171 exactly (`optionsr_logs/decisions/LOCK-031_gate_fix_uniqueness.md:65-67`). End-to-end confirmation: feeding the 21 discovery triggers through the real `simulate_iron_condor_pnl` with cache-only chain/underlying loaders priced **21/21 events, 0 skips**.

### 3.2 OOS reconciles to 86 — and the one dropped day is identified, with arithmetic proof

```
OOS 2024-07-01..2025-06-30: distinct trigger (ticker,trade_date) = 87
arithmetic: DIA:20 + IWM:22 + QQQ:22 + SPY:23 = 87
last trigger date in window: 2025-04-04
```

87 distinct trigger days vs the gate's `n_events_oos = 86`. Running the 87 triggers through the real simulator (`simulate_iron_condor_pnl`, `src/optionsr/strategies/strategy_005_vrp_ic_index/iron_condor_sim.py:210-220`) with cache-only loaders:

```
OOS: triggers=87  priced events=86  skips=1
  ticker trade_date               reason          detail
0    DIA 2024-10-09  non_positive_credit  credit=-0.4900
```

So 86 reconciles exactly — but **LOCK-031's attribution of the delta is wrong on both the date and the cause**. `LOCK-031_gate_fix_uniqueness.md:76-77` records "the small delta is the one 2025-H1 day that lacked cached strikes to price." The dropped event is actually **DIA 2024-10-09** (2024-H2, not 2025-H1), and the skip reason is `non_positive_credit` — the condor's delta-selected strikes net a negative entry credit of −0.49, so the structure is unenterable — not missing strikes (I verified all 87 OOS trigger days have cached `strikes` rows for their trade date: "unpriceable OOS trigger days: 0" on the partition/date existence check). The identification is arithmetically airtight against LOCK-031's own numbers: its Σk² delta is 34,736,247 − 34,577,046 = **159,201 = 399²**, and DIA 2024-10-09 carries exactly **k = 399** raw crossing rows (`k² = 159,201`). The event count in the lock is right; the footnote's explanation is documentation drift inside an ACTIVE lock record. Note also that the runner discards the simulator's structured skip frame (`pnl_df, _skips = sim(...)`, `campaign_runner.py:366`) — persisting it in the campaign artifact would have made this self-documenting.

### 3.3 Spot-checks: 6/6 bit-exact against an independent recomputation

For each window I picked first / middle / last trigger by date and recomputed the ratio **directly from the raw cached parquet** (filter `moneyness == 50`, manual DTE-20 interpolation, `summaries.iv_30d_smv` lookup — no `orats_lake` derivation code on the path), then compared to the `load_iv`-derived column:

| window | ticker | trade_date | `iv_30d_smv` | ATM fcst@20-DTE (method) | manual ratio | `==` derived | >1.15 |
|---|---|---|---|---|---|---|---|
| disc first | QQQ | 2023-03-10 | 0.275187 | 0.237446 (interp 14→21, w=0.857143) | 1.1589456128972484 | True (absdiff 0.0) | yes |
| disc middle | SPY | 2023-09-25 | 0.147360 | 0.126881 (interp 18→25, w=0.285714) | 1.1614032045775176 | True (absdiff 0.0) | yes |
| disc last | SPY | 2024-05-30 | 0.119074 | 0.099199 (interp 15→22, w=0.714286) | 1.2003548422867167 | True (absdiff 0.0) | yes |
| OOS first | DIA | 2024-09-05 | 0.143803 | 0.124314 (interp 15→22, w=0.714286) | 1.1567723667487169 | True (absdiff 0.0) | yes |
| OOS middle | QQQ | 2024-10-22 | 0.198958 | 0.166522 (interp 17→24, w=0.428571) | 1.194785073443749 | True (absdiff 0.0) | yes |
| OOS last | QQQ | 2025-04-04 | 0.392211 | 0.338116 (interp 13→21, w=0.875000) | 1.1599894710691003 | True (absdiff 0.0) | yes |

All six satisfy `iv_fcst_ratio == iv_30d_smv / forecast` to exact float equality. None hit an exact 20-DTE row — every date used the bracketing-tenor interpolation, confirming the documented sparse-tenor behavior (`orats_lake.py:196-200`).

### 3.4 OOS coverage cliff: the lake's `summaries` end at 2025-04-30, so the last 41 OOS trading days are trigger-blind

The handoff premise "all partitions are cached locally" is **false**. Partition enumeration over 2023-01..2025-06 (30 months): `monies_forecast` is 30/30 cached for all four tickers, but `summaries` is 28/30 — **2025-05 and 2025-06 missing for SPY, QQQ, IWM, and DIA alike**. The cache is a faithful mirror of the last networked run (summaries mirrored 2026-06-09 00:06; the month loop attempts every month unconditionally, `orats_lake.py:367`, and absent S3 keys return `None` silently at DEBUG level, `orats_lake.py:141-144`), so the S3 lake itself lacks those two months. Consequence, measured cache-only:

```
SPY: summaries last cached trade_date=2025-04-30  monies_forecast 2025-05-01..06-30: 41 trade dates, 41 with iv_fcst_ratio entirely NaN
QQQ: ... 41 trade dates, 41 entirely NaN   IWM: ... 41/41   DIA: ... 41/41
```

`NaN > 1.15` is `False`, so the declared OOS window 2024-07-01..2025-06-30 was structurally incapable of producing a trigger after 2025-04-30 — the effective OOS trigger coverage is ~10 of 12 months (last observed trigger: 2025-04-04). In tonight's full-span run the `orats_lake.iv_fcst_ratio.no_implied` warning did **not** fire, because it only triggers when the summaries frame is entirely empty (`orats_lake.py:285-293`); partial-window coverage gaps are silent. This does not invalidate the FAIL verdict (additional events could not have been silently fabricated, and the binding OOS DSR 0.8307 < 0.95 was computed on the events that exist), but the report's claimed OOS span overstates what the data could see, and `n_events_oos` is potentially understated.

### 3.5 Cemetery parquet: 17 rows, declared column set matches exactly; schema is NOT in LOCK-028; minor value-level conformance drift

`pd.read_parquet("data/cemetery.parquet")` → **rows: 17** (16 + tonight's burial). Dtypes: ten `object` columns (`trace_id, schema_version, emitted_at, signal_id, sleeve_id, retirement_date, retirement_reason, moratorium_until_date, triggering_detector, s3_certificate_path`), `final_sharpe_252d float64`, `total_live_trades int64`, `total_pnl float64`, `final_kelly_tier object`. Column-set diff against the 14 declared columns:

```
in parquet but NOT declared: []
declared but NOT in parquet: []
order match: True
```

Tonight's row checks out: `signal_id = 'EDGE-01-ivfcst-revert-short'`, `retirement_date = '2026-06-09'`, `moratorium_until_date = '2027-05-27'`, `retirement_reason = 'gate FAIL (research_loop): n_events_discovery=21.0000, n_events_oos=86.0000'`. The moratorium arithmetic reproduces: `_add_trading_days(date(2026,6,9), 252)` → `2027-05-27` (`src/optionsr/agents/research/cemetery.py:137-145`, holiday-naive weekdays by design).

Two documentation/conformance findings. **(a)** The handoff attributes this schema to LOCK-028 — that is wrong. `LOCK-028.md` is the tastytrade broker record and contains no cemetery field; a grep of every `optionsr_logs/decisions/*.md` for `s3_certificate_path` / `moratorium_until_date` returns zero hits. The schema actually lives at `src/optionsr/data/schemas/cemetery_entry.v1.json` (referenced by `cemetery.py:23`). **(b)** Value-level drift from that JSON schema: `triggering_detector = 'research_loop'` is not in the declared enum (`cemetery_entry.v1.json:54-67` enumerates `cusum … capacity_kill`; no `research_loop`); `schema_version` is stored as the string `"1"` (`cemetery.py:89`) where the schema declares `"type": "integer", "const": 1` (`cemetery_entry.v1.json:25-28`); and `final_sharpe_252d`/`total_pnl` are `float64` where the schema declares decimal-string-or-null. Nothing validates rows against the JSON schema at write time.

### 3.6 Lake immutability: every write path classified — no mutation of existing lake data is reachable

Grep of the two read modules (`grep -n "to_parquet\|write_parquet\|\.write_\|open(.*w"`):

| hit | classification |
|---|---|
| `src/optionsr/data/orats_lake.py:160` — `df.to_parquet(tmp)` inside `_write_cache` (`:156-161`, atomic temp→`os.replace`) | **Cache-mirror on fetch, acceptable.** Reachable only on a cache miss followed by a successful fetch (`load_iv:372-381`: a cache hit short-circuits before any write), so existing cache files are write-once/skip-existing. Target is `data/cache/orats_lake/**` only — the module contains zero `put_object`/`upload`/`delete_object`, so the S3 lake is physically unreachable for writes from this module. |
| `src/optionsr/data/massive.py` — **zero hits** | Pure `httpx` GET-only REST client (`massive.py:154`); no file writes of any kind. |
| `src/optionsr/strategies/strategy_005_vrp_ic_index/massive_loader.py:132-136` — `_write_cache` (`to_parquet` + `os.replace`) | **Cache-mirror on fetch, acceptable.** Same cache-first/skip-existing pattern (`_load_one_partition`, `massive_loader.py:179-194`); this — not `optionsr.data.massive` — is the module the runner's underlying loader actually imports (`campaign_runner.py:493-498`). Zero S3 write verbs. |

Campaign-runner path: its only writes are the campaign artifact JSON under `optionsr_logs/research/artifacts/` (`campaign_runner.py:459`, `path.write_text`); the loop additionally writes report/prereg/inbox text under `optionsr_logs/` (`loop.py:127,148,164,176`) and appends FAIL cells to `data/cemetery.parquet` via `cemetery.write_failed_cells` (`loop.py:27`; `cemetery.py:103-116`, schema-preserving reindex-then-rewrite of the cemetery store — by design, and not lake data). **No code path on the research loop can mutate an existing ORATS lake partition.** Finally, the handoff's `data/orats_lake/**` path is confirmed stale: that directory does not exist; the real lake mirror is `data/cache/orats_lake/**` (default `cache_dir`, `orats_lake.py:325`).

---

## Section 4 — Gate arithmetic audit (CAMP-1787a8f15e3d40d7)

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S4-V1 | **PASS** | LOCK-027 constants pinned, zero drift | — |
| S4-V2 | **PASS** | Campaign deterministically reproduced bit-for-bit | — |
| S4-V3 | **PASS** | Mean/std/CI re-derived; both 95% CIs straddle zero | — |
| S4-V4 | **PASS** | Annualized Sharpe pair and epy derivation verified | — |
| S4-V5 | **PASS** | AUC: gate sklearn value equals independent rank-based Mann-Whitney exactly | — |
| S4-V6 | **PASS** | path-IC: scipy spearmanr reproduces gate value exactly | — |
| S4-V7 | **PASS** | DSR: NaN at n=21 via gate conditional; OOS 0.8306678273621018 reproduced | — |
| S4-V8 | **PASS** | minBTL = 0.0 for n_study=1 via explicit early return | — |
| S4-V9 | **PASS** | Verdict routing verified; binding FAIL is the powered delta-1 leg — and it failed TWO clauses, not one | — |
| S4-V10 | **WARN** | Cemetery disposition is code-and-LOCK-conformant, but LOCK-027 is silent on the mixed-power case | confirmed, grade sustained |
| S4-V11 | **WARN** | Trial-manifest count (n=5) never feeds DSR/minBTL; disposition flips if it did | confirmed, grade sustained |
| S4-V12 | **WARN** | OOS window silently truncated by lake coverage gap; event-span epy inflates honest Sharpe | confirmed, grade sustained |

### Method: hermetic re-run of the campaign, byte-for-byte against the smoke

The campaign was re-executed in-process with `PYTHONPATH=src .venv/bin/python -B` using the production `EdgeCampaignRunner` (`src/optionsr/agents/research/campaign_runner.py:79`) exactly as `scripts/research/run_loop_cycle.py:226-231` constructs it (only `discovery_window=(2023-01-01, 2024-06-30)`, `oos_window=(2024-07-01, 2025-06-30)`; all other seams default, so `cost_bps=5.0`, `drift_null=0.5`). Read-only mandate enforced in-process: `EdgeCampaignRunner._write_artifact` monkeypatched to an in-memory URI, `orats_lake._read_partition_s3` and `massive_loader._fetch_partition_from_s3` replaced with counters returning `None`, both `_write_cache` functions replaced with fail-loud raisers (never triggered). The handoff's `data/orats_lake/**` path is indeed stale: every partition read resolved under `data/cache/orats_lake/historical/<TICKER>/<dataset>/yyyy=*` per the default `cache_dir=Path("data/cache/orats_lake")` at `src/optionsr/data/orats_lake.py:325`.

Eight partitions missed the cache — `summaries` `yyyy=2025/mm=05` and `mm=06` for all four of SPY/QQQ/IWM/DIA — and were treated as absent-in-S3 (`None`). Because tonight's smoke ran with cache mirroring on (`orats_lake.py:156-161` writes every successful fetch) and those partitions are still absent from the cache after the smoke, production necessarily also got `None` for them. The recompute then matched every smoke metric to all printed digits (below), proving fidelity. Zero Massive (underlying) cache misses.

```
status: ok | n_disc: 21 | n_oos: 86 | binom_p: 0.22527378800079473 | n_study: 1
GATE: FAIL advanced: False underpowered: True | stage_b: UNDERPOWERED | delta1: FAIL
reason: stage_b=UNDERPOWERED, delta1=FAIL
GATE metrics: {'auc': 0.6923076923076923, 'path_ic': 0.4948051948051948, 'dsr': nan,
 'net_sharpe': 0.21602481612278687, 'n_events': 21.0, 'min_btl_events': 0.0,
 'oos_net_sharpe': 1.2659394520875538, 'oos_dsr': 0.8306678273621018,
 'oos_hit_rate': 0.5465116279069767}
```

These are bit-identical to `optionsr_logs/smokes/summary_20260609_180322.md:22` and reconcile with every rounded figure in `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md:33-41`.

### 1. Raw-array statistics and 95% CIs

| window | n | mean net PnL | std (ddof=1) | 95% CI | hit-rate |
|---|---|---|---|---|---|
| discovery | 21 | 19.199714 | 368.164678 | **[-138.27, +176.67]** | 0.6190 (13/21) |
| OOS | 86 | 44.248116 | 426.466540 | **[-45.89, +134.38]** | 0.5465 (47/86) |

Both confidence intervals straddle zero — neither window's mean PnL is statistically distinguishable from zero on its own. The gate's own `pnl_ci_halfwidth` (computed at `src/optionsr/lib/afml/gates.py:461` as `1.96*std/sqrt(n)`) returned 157.4666339146279 for discovery, matching my independent 157.466634. Report values 19.1997 / 44.2481 / 0.619 / 0.547 (`EDGE-01-...2026-06-09.md:37,41`) all reconcile.

### 2. Annualized Sharpe — both columns, with epy derivation

`_annualized_sharpe(arr, epy)` (`gates.py:266-274`) returns `(mean/std*sqrt(epy), mean/std*sqrt(252))`:

- discovery: `(0.21602481612278687, 0.8278524081148296)` — honest vs `sharpe_legacy252`
- OOS: `(1.2659394520875538, 1.6470625580018663)`

`epy` comes from `events_per_year` (`gates.py:247-263`): `n / span_years` where `span_years = (last_event - first_event)/365.25` days (`gates.py:259-263`). Discovery: 21 events spanning 2023-03-10→2024-05-30 gives **epy = 17.159**. OOS: 86 events spanning 2024-09-05→2025-04-04 gives **epy = 148.870**. Note the OOS event series stops 2025-04-04 even though the window runs to 2025-06-30 — the lake carries no `summaries` partitions for 2025-05/06, so `iv_fcst_ratio` (numerator `iv_30d_smv`, `orats_lake.py:303`) is NaN there and no triggers can fire (see S4-V12).

### 3. AUC — gate implementation vs independent rank reference

Gate: `_auc(wins, edge)` (`gates.py:398-404`, sklearn `roc_auc_score`, called at `gates.py:470`) → **0.6923076923076923**. Independent tie-averaged-rank Mann-Whitney (pure NumPy, `AUC = (R₁ − n₁(n₁+1)/2)/(n₁n₀)`) → **0.6923076923076923**. Absolute difference **0.0**. Report's 0.6923 reconciles.

### 4. path-IC

`scipy.stats.spearmanr(edge, arr)` on the discovery arrays (the gate's exact call, `gates.py:468`) → **0.4948051948051948**, equal to the gate's `path_ic` and the report's 0.4948.

### 5. DSR

- **Discovery (n=21):** the gate returns NaN via the conditional at `gates.py:472-476` — `deflated_sharpe(...)` is invoked only `if n >= STAGE_A_MIN_EVENTS`, else `float("nan")`. The conditional is load-bearing: calling `deflated_sharpe(pd.Series(disc), trial_count=1, kurtosis_method="pearson")` directly raises `ValueError: returns length must be >= 30, got 21` (`src/optionsr/lib/afml/dsr.py:92-93`). Confirmed both behaviors live.
- **OOS (n=86):** `deflated_sharpe(pd.Series(oos), trial_count=1, kurtosis_method="pearson")` → **0.8306678273621018**, matching the gate's `oos_dsr` and the report's 0.8307. With `trial_count=1` the selection hurdle is zero (`dsr.py:148-150`: `if N == 1: expected_max_sr = 0.0`), so this DSR is the probabilistic Sharpe with skew/kurtosis correction only — no deflation (see S4-V11).

### 6. minBTL

`false_strategy_min_backtest_length(n_trials=1, target_annual_sharpe=1.0, periods_per_year=epy)` → **0.0** for both windows, via the explicit early return at `src/optionsr/lib/afml/minbtl.py:139-141` (`if n_trials == 1: return 0.0` — "No selection bias over a single trial"). `n_study=1` is hard-coded for single-structure campaigns at `campaign_runner.py:181`. Gate call sites: `gates.py:477-479` (Stage-B) and `gates.py:569-571` (delta-1).

### 7. Verdict routing — why FAIL and not UNDERPOWERED-only

**Stage-B legs** (evaluated only when powered): `sharpe_leg` `gates.py:502`, `dsr_leg` `gates.py:503`, `auc_leg` `gates.py:504`, `pic_leg` `gates.py:505`, conjunction `advanced = sharpe_leg and dsr_leg and auc_leg and pic_leg` `gates.py:506`. The underpowered short-circuit precedes all of them: `gates.py:481` — `underpowered = n < STAGE_A_MIN_EVENTS or n < min_btl_events or not np.isfinite(dsr)`. Tonight n=21 < 30 (and DSR NaN), so Stage-B returned **UNDERPOWERED** at `gates.py:483-500` and the four legs were never evaluated.

**Delta-1 OOS verdict** (n=86): power gate `gates.py:572` — `86 ≥ 30` and `86 ≥ 0.0`, so **adequately powered**. It then FAILed on **two independent clauses**, not one:

1. `crit_binom` (`gates.py:573`): `binom_p = 0.22527 ≥ BINOM_ALPHA = 0.05` → False (47/86 OOS wins vs the 0.5 drift null; my `binomtest` reproduction: 0.22527378800079473).
2. `crit_delta1` (`gates.py:574-581`): mean 44.25 > 0 ✓, `net_sharpe` 1.2659 > 1.0 ✓, but **DSR 0.83067 ≤ SHIP_DSR_MIN 0.95** ✗ → False.

Routing `gates.py:582-587`: not underpowered, not (crit_binom and crit_delta1) → `"FAIL"`. The handoff's premise that the binding FAIL is "the OOS DSR leg" is **incomplete**: the drift-null binomial failed independently. Even a DSR fix would not flip the verdict.

**Top-level routing** (`src/optionsr/agents/research/gate.py:55-66`): `advanced` requires Stage-B ADVANCE **and** delta-1 SURVIVE (`gate.py:56`); the UNDERPOWERED escape at `gate.py:61` requires `underpowered and stage_b.verdict != "FAIL" and delta1.verdict != "FAIL"` — here `delta1.verdict == "FAIL"`, so the else-branch (`gate.py:64-66`) rendered **FAIL** with reason `stage_b=UNDERPOWERED, delta1=FAIL`. The loop then buried it: `loop.py:292-294` writes cemetery cells iff `gate.verdict == "FAIL"` (`loop.py:298-299` confirms UNDERPOWERED writes nothing). Cemetery row 17 verified in `data/cemetery.parquet`: `signal_id=EDGE-01-ivfcst-revert-short`, `retirement_date=2026-06-09`, `moratorium_until_date=2027-05-27` (252 trading days per `cemetery.py:21,85`), reason `gate FAIL (research_loop)`.

**LOCK-027 conformance.** The LOCK's rule (`optionsr_logs/decisions/LOCK-027_validation_recalibration.md:92-96`): "Below minBTL the verdict is **UNDERPOWERED** — reported, **no FAIL, no cemetery row**; the cell may accrue events via paper/forward capture and be re-evaluated when powered." That rule is scoped to the verdict that is below minBTL; the same LOCK keeps "the cemetery, FAIL-is-an-answer" unchanged (lines 37-38). Tonight the underpowered verdict (Stage-B) did **not** convert into FAIL — the FAIL is wholly attributable to the adequately powered delta-1 leg (n=86). Cemetery disposition is therefore justified by the code as written and is not contradicted by the LOCK's text. However, the LOCK never explicitly addresses the **mixed-power case** (one leg underpowered, the other powered-FAIL), and the 252-day moratorium forecloses exactly the "re-evaluated when powered" path §2 contemplates for the still-underpowered Stage-B leg — a doc gap worth an amendment, flagged as S4-V10 (WARN, not a violation).

### 8. Constant pinning vs LOCK-027

| constant | `gates.py` | value | LOCK-027 declaration | drift |
|---|---|---|---|---|
| `SHIP_AUC_MIN` | `gates.py:78` | 0.55 | lines 192-194 + 34-36 | none |
| `SHIP_PATH_IC_MIN` | `gates.py:79` | 0.04 | same | none |
| `SHIP_DSR_MIN` | `gates.py:80` | 0.95 | same | none |
| `SHIP_SHARPE_MIN` | `gates.py:81` | 1.0 | same | none |
| `STAGE_A_MIN_EVENTS` | `gates.py:82` | 30 | same | none |

Runtime confirmation: `CONSTANTS: STAGE_A_MIN_EVENTS=30 SHIP_SHARPE_MIN=1.0 SHIP_DSR_MIN=0.95 SHIP_AUC_MIN=0.55 SHIP_PATH_IC_MIN=0.04`. `gate.py:27-32` re-exports them as `SHIP_THRESHOLDS` for display only; no hand-rolled comparison literal found on the routing path. **No drift — no BLOCKER.**

### Reconciliation table (smoke/report vs recompute)

| metric | smoke/report | recompute | match |
|---|---|---|---|
| AUC | 0.6923076923076923 | 0.6923076923076923 | exact |
| path-IC | 0.4948051948051948 | 0.4948051948051948 | exact |
| DSR (disc) | nan | nan (via `gates.py:472-476`) | exact |
| net Sharpe (disc) | 0.21602481612278687 | 0.21602481612278687 | exact |
| n_events (disc) | 21 | 21 | exact |
| min_btl_events | 0.0 | 0.0 | exact |
| OOS net Sharpe | 1.2659394520875538 | 1.2659394520875538 | exact |
| OOS DSR | 0.8306678273621018 | 0.8306678273621018 | exact |
| OOS hit-rate | 0.5465116279069767 | 0.5465116279069767 | exact |
| binom_p | 0.2253 | 0.22527378800079473 | exact (rounded) |
| EV disc / OOS | 19.1997 / 44.2481 | 19.199714 / 44.248116 | exact (rounded) |

No mismatch beyond display rounding anywhere.

### Two arithmetic sensitivities the numbers expose (no impact on tonight's verdict)

**Trial-count seam (S4-V11).** `optionsr_logs/trial_manifest.json` now reads n=5 (incremented to 5 at 2026-06-09T22:02:36Z, commit 16dc924), but the gate consumed `n_study=1` (`campaign_runner.py:181`); `dsr.py:12-17` explicitly defers manifest wiring to the caller, and LOCK-027 §6 (lines 141-143) pre-registers "DSR deflates at the study-internal pre-registered cell count" — so the code conforms to the LOCK as written. But the disposition is sensitive to this seam: recomputing `false_strategy_min_backtest_length(n_trials=5, target_annual_sharpe=1.0, periods_per_year=148.870)` gives **minBTL = 211.7 events > 86**, which would have made the delta-1 leg UNDERPOWERED and routed the whole campaign to UNDERPOWERED — no cemetery row, no 252-day moratorium. At `n_trials=2` minBTL is 40.2 (still powered). Whether cross-campaign manifest trials should deflate the confirmatory leg is a methodology decision the LOCK should make explicitly before a future near-threshold survivor advances un-deflated.

**Event-span epy inflation + OOS coverage truncation (S4-V12).** OOS epy = 148.87 because `events_per_year` measures first→last *event* (0.578 yr), not the OOS window (~1.0 yr) — per LOCK-027 §3 "measured on the cell's own event series", so again code-conformant. With window-based epy (86.30), the OOS honest Sharpe would be **0.964 < 1.0**, failing the Sharpe clause too — same FAIL tonight, but on a future clustered-trigger edge the event-span convention can inflate the honest Sharpe above 1.0 purely through burstiness. Compounding it, the lake's missing `summaries` 2025-05/06 partitions silently truncated the last ~3 months of the pre-registered OOS window (last event 2025-04-04); nothing in the artifact or report records the effective coverage.

---

## Section 5 — Decision audit: moratorium math, cemetery integrity, and downstream enforcement

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S5-V1 | **FAIL** | Moratorium date is holiday-naive: 2027-05-27 covers only 243 real NYSE trading days, expiring 9 trading days (14 calendar days) early | confirmed, grade sustained |
| S5-V2 | **PASS** | Off-by-one convention is coherent and boundary-verified: moratorium_until_date is the 252nd weekday strictly after retirement_date; the edge is eligible ON that date | — |
| S5-V3 | **WARN** | Cemetery write is a non-atomic full-file rewrite: a crash mid-write corrupts all rows, not one | confirmed, grade sustained |
| S5-V4 | **PASS** | data/cemetery.parquet validates: loads cleanly, 17 rows, CAMP-1787a8f15e3d40d7 burial row complete, schema_version uniform | — |
| S5-V5 | **PASS** | Moratorium enforcement chain proven end-to-end: an unexpired buried edge cannot be re-proposed, and the buried signal_id equals the backlog edge_id by construction | — |
| S5-V6 | **WARN** | Death certificate omits the binding failing metric: retirement_reason records event counts only, not OOS DSR 0.8307 < 0.95 | confirmed, grade sustained |

### 5.1 Moratorium date math: 2027-05-27 is internally consistent but holiday-naive — 9 trading days short of a real NYSE 252

The moratorium computation lives in `src/optionsr/agents/research/cemetery.py`. The constant is `_MORATORIUM_TRADING_DAYS = 252` (src/optionsr/agents/research/cemetery.py:21), applied in `write_failed_cells` as `moratorium = _add_trading_days(retirement, _MORATORIUM_TRADING_DAYS)` (src/optionsr/agents/research/cemetery.py:84-85). The helper is explicitly weekend-only:

```python
def _add_trading_days(start: date, n: int) -> date:
    """Add ``n`` weekday trading days (holiday-naive; matches study writers)."""
    d = start
    added = 0
    while added < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return d
```
(src/optionsr/agents/research/cemetery.py:137-145). It counts no NYSE holidays — every Monday-Friday is treated as a trading day.

**Off-by-one convention:** counting starts at `start + 1 day`, so `moratorium_until_date` is the 252nd weekday *strictly after* `retirement_date` (exclusive of the retirement day itself). On the read side, `dead_signal_ids` treats a signal as dead only while `today < parsed` (src/optionsr/agents/research/cemetery.py:62), so the edge becomes proposable again *on* `moratorium_until_date` — the effective skip window is weekdays 1 through 251 after retirement. The two conventions are consistent with each other and verified at the boundary below.

**Independent recomputation** (NYSE calendar built in-process from `pandas.tseries.holiday` with the actual NYSE rules — New Year's observed, MLK, Washington's Birthday, Good Friday, Memorial Day, Juneteenth, Independence Day observed, Labor Day, Thanksgiving, Christmas observed — via `CustomBusinessDay`; nothing installed, no network):

```
NYSE 252nd trading day after 2026-06-09:                  2027-06-10
Code (weekday-only) 252 days after 2026-06-09:            2027-05-27   <- matches the parquet row
NYSE trading days 2026-06-10 .. 2027-05-27 inclusive:     243
NYSE holidays inside the code's window: 2026-06-19 (Juneteenth), 2026-07-03 (Jul-4 obs),
  2026-09-07 (Labor), 2026-11-26 (Thanksgiving), 2026-12-25 (Christmas), 2027-01-01 (NY),
  2027-01-18 (MLK), 2027-02-15 (Presidents), 2027-03-26 (Good Friday)  = 9 holidays
```

The arithmetic is exact: 252 weekdays minus the 9 NYSE holidays falling inside the window = 243 real trading days. The true 252nd NYSE trading day additionally clears Memorial Day 2027-05-31 and lands on **2027-06-10** — 14 calendar days (9 trading days) after the code's 2027-05-27. The drift direction is **under-conservative**: the moratorium expires roughly two weeks early relative to the declared "252-trading-day moratorium" — and that wording is normative, written into the locked schema itself: `src/optionsr/data/schemas/cemetery_entry.v1.json:5` ("A 252-trading-day moratorium on re-deployment is enforced"). Per the audit rubric (drift of a week = FAIL), this is a **FAIL**, though a deliberate one: the docstring at src/optionsr/agents/research/cemetery.py:138 documents the approximation as intentional ("holiday-naive; matches study writers"), and the legacy study writers (e.g. `scripts/zero_dte/run_nearmiss_oos.py:66`) left the field blank entirely, which `dead_signal_ids` treats as permanently dead. The fix is small and self-contained (see PR recommendation 1).

### 5.2 Cemetery write atomicity: full-file rewrite with no temp-and-rename — a crash corrupts all 17 rows, not one

`write_failed_cells` is read-modify-**rewrite**, not append-in-place: it loads the whole existing parquet, reindexes the new rows to the existing column order (preserving the locked dtypes), concats, then writes **directly onto the live path** — `out.to_parquet(cemetery_path, index=False)` (src/optionsr/agents/research/cemetery.py:102-116). There is no temp file, no `os.replace`, and no file lock. Because parquet is a footer-indexed format streamed from scratch on every write, a crash mid-write does not leave "a partial row" — it leaves a truncated, unreadable file, destroying the *entire* cemetery (all prior burials), with only git history as recovery (and tonight's row is currently uncommitted, so it would be unrecoverable). The single-writer sequential loop makes the window small, but the blast radius is total. **WARN**, with a two-line fix (PR recommendation 2).

**The actual file is currently healthy.** Validation output:

```
rows: 17
schema_version values: ['1']            # uniform across all rows
dtypes: 11x object, final_sharpe_252d float64, total_live_trades int64, total_pnl float64
tonight's row (retirement_date == '2026-06-09'):
  trace_id:              b8d36478-ff4f-4019-9772-1f92130c80cb
  schema_version:        '1'
  emitted_at:            2026-06-09T22:02:36.095121+00:00     # matches the ~22:02 UTC smoke
  signal_id:             EDGE-01-ivfcst-revert-short
  sleeve_id:             EDGE-01-ivfcst-revert-short
  retirement_date:       2026-06-09
  retirement_reason:     gate FAIL (research_loop): n_events_discovery=21.0000, n_events_oos=86.0000
  moratorium_until_date: 2027-05-27
  triggering_detector:   research_loop
  s3_certificate_path:   s3://optionsr-cemetery/EDGE-01-ivfcst-revert-short/death_certificate.json
  nulls: final_sharpe_252d, total_pnl, final_kelly_tier ONLY
```

Every null column is one of the four schema-optional fields (`cemetery_entry.v1.json` `required` list excludes exactly `final_sharpe_252d`, `total_live_trades`, `total_pnl`, `final_kelly_tier`); `total_live_trades=0` keeps the int64 column un-upcast, exactly as `_OPTIONAL_DEFAULTS` intends (src/optionsr/agents/research/cemetery.py:26-31). All 10 required fields are non-null. `PYTHONPATH=src .venv/bin/pytest tests/agents/research/test_cemetery.py -q` → `4 passed in 1.47s`.

One audit-trail gap: `_reason` serialises `cell.metrics` (src/optionsr/agents/research/cemetery.py:120-122), but the runner only puts event counts there (src/optionsr/agents/research/campaign_runner.py:189-192). So tonight's death certificate records *that* the gate failed but not *why* — the binding metric (disjoint-OOS DSR 0.8307 < 0.95) appears only in `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md`, not in the durable cemetery row. **WARN** (PR recommendation 3).

### 5.3 Moratorium enforcement: the skip chain holds, ids match by construction, and post-expiry resurrection is by design

The full chain, file:line proven and then executed:

1. **Read side** — `dead_signal_ids` returns ids still under moratorium: skips a row only when `today < moratorium_until_date`; blank/unparseable dates fail safe as still-dead (src/optionsr/agents/research/cemetery.py:53-64). It does **not** return everything forever — expiry resurrects the id, and the docstring declares this intended ("once the 252-trading-day moratorium expires the signal is eligible again", src/optionsr/agents/research/cemetery.py:38-41).
2. **Loop** — every cycle computes `dead = dead_signal_ids(cfg.cemetery_path)` and passes it into the hypothesis agent (src/optionsr/agents/research/loop.py:215-216), then belt-and-braces re-checks the *returned* hypothesis (`if hypothesis.sleeve_id in dead or hypothesis.edge_id in dead` → `skipped_cemetery`, src/optionsr/agents/research/loop.py:234-237), so even a misbehaving agent cannot smuggle a buried edge past the loop.
3. **Hypothesis agent** — `next_candidate_edge` walks the backlog in deterministic order and skips any `edge_id in dead` (src/optionsr/agents/research/hypothesis.py:53-56); `propose` returns `None` when nothing qualifies (src/optionsr/agents/research/hypothesis.py:170-172).
4. **Id integrity** — the cemetery `signal_id` is set to `signal_id=spec.edge_id` with the in-code comment "burial blocks re-proposal of this edge" (src/optionsr/agents/research/campaign_runner.py:185), and the backlog spec carries `edge_id="EDGE-01-ivfcst-revert-short"` (src/optionsr/agents/research/edge_backlog.py:148). The buried id and the proposable id are the *same string by construction* — no mismatch is possible, and tonight's row confirms it byte-for-byte.

Executed against the real cemetery and real backlog (`seed_edge_ids()`):

```
EDGE-01 dead on 2026-06-10:                       True   (17 ids under moratorium)
next candidate with EDGE-01 buried:               EDGE-02-ivpctile-extreme-short
next candidate with empty cemetery:               EDGE-01-ivfcst-revert-short
dead on 2027-05-26:                               True
dead on 2027-05-27 (moratorium_until_date):       False
next candidate on 2027-05-27:                     EDGE-01-ivfcst-revert-short
```

So a cemeteried edge whose moratorium has not expired cannot be re-proposed (it is filtered before the Claude call ever happens, and re-filtered after), and on the moratorium date itself EDGE-01 becomes the front-of-backlog candidate again — intended behaviour per the LOCK-030-era design, but note that, combined with §5.1, "again" arrives 9 trading days earlier than a true NYSE 252. Also verified: UNDERPOWERED cells are never buried (`research.gate_underpowered` branch writes no cemetery row, src/optionsr/agents/research/loop.py:298-300); burial fires only on the binding gate FAIL (src/optionsr/agents/research/loop.py:292-294), matching tonight's single new row (16 → 17).

### 5.4 Section verdict roll-up

| Check | Result |
|---|---|
| Moratorium arithmetic internally consistent (code ↔ parquet row) | PASS — 2027-05-27 reproduced exactly |
| Moratorium honours a real NYSE trading calendar | FAIL — 243 actual trading days, expires 14 calendar days early |
| Off-by-one convention coherent (write side ↔ read side) | PASS — eligible on the 252nd-weekday date, skip = weekdays 1-251 |
| Cemetery write atomicity | WARN — full-file rewrite, no temp+rename |
| Parquet integrity (17 rows, complete CAMP-1787a8f15e3d40d7 row, uniform schema_version) | PASS |
| Death certificate records the binding failing metric | WARN — only event counts |
| Enforcement chain (cemetery → loop → hypothesis) | PASS — proven and executed at the boundary |
| signal_id ↔ backlog edge_id match | PASS — identical by construction |

---

## Section 6 — Persistence and reproducibility audit

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S6-V1 | **PASS** | Gate evaluation is bit-deterministic (real and synthetic arrays; no RNG/clock/order dependence in the math) | — |
| S6-V2 | **PASS** | CAMP-1787a8f15e3d40d7 reproduces exactly from the local lake cache, offline | — |
| S6-V3 | **WARN** | Campaign artifact carries a different correlation id than the prereg/ledger/report | confirmed, grade sustained |
| S6-V4 | **PASS** | Activity ledger writer is append-only by code and the 2026-06-09 records are clean — but git cannot attest it (untracked) | — |
| S6-V5 | **WARN** | No off-machine mirror of reports/cemetery/activity — and tonight's prereg commit itself is unpushed: single-machine blast radius covers the whole trial-#5 evidence chain | confirmed, recalibrated FAIL → WARN |
| S6-V6 | **WARN** | Cemetery rows stamp an s3://optionsr-cemetery death-certificate URI that no code ever writes | confirmed, grade sustained |
| S6-V7 | **WARN** | Prereg does not pin the windows, costs, drift null, or lake content version (handoff premise about windows is factually wrong) | confirmed, grade sustained |

### 6.1 Gate determinism: bit-identical on repeated evaluation (PASS)

**Dynamic test.** The EDGE-01 campaign was replayed once via `EdgeCampaignRunner` (real arrays, see §6.2), then `evaluate_gate` (`src/optionsr/agents/research/gate.py:35`) was called **twice** on the same `CampaignResult`, comparing every metric by `repr` equality (float bit-identity). The `lib/afml` primitives were additionally called twice directly and compared field-by-field across their full dataclasses.

```
auc             run1=0.6923076923076923   run2=0.6923076923076923   identical=True
path_ic         run1=0.4948051948051948   run2=0.4948051948051948   identical=True
dsr             run1=nan                  run2=nan                  identical=True
net_sharpe      run1=0.21602481612278687  run2=0.21602481612278687  identical=True
n_events        run1=21.0                 run2=21.0                 identical=True
min_btl_events  run1=0.0                  run2=0.0                  identical=True
oos_net_sharpe  run1=1.2659394520875538   run2=1.2659394520875538   identical=True
oos_dsr         run1=0.8306678273621018   run2=0.8306678273621018   identical=True
oos_hit_rate    run1=0.5465116279069767   run2=0.5465116279069767   identical=True
verdicts: FAIL FAIL | stage_b: UNDERPOWERED | delta1: FAIL
stage_b_gate repr-diff fields: NONE (bit-identical)
delta1_oos_verdict repr-diff fields: NONE (bit-identical)
```

A synthetic fixed (RNG-free, sin/cos-generated) series with n=120 and `n_study=7` exercised the paths tonight's real data left dormant — a *finite* stage-B DSR plus AUC/path-IC/Sharpe/minBTL all live (`auc=0.505787…, path_ic=0.018424…, dsr=0.9999992735335557, sharpe=6.4935850…, minbtl=236.11029…`) — and two calls were again repr-identical on every field.

**Static check.** `grep -nE "np\.random|random\.|\.seed|time\.time|datetime\.now|date\.today|\bset\(|os\.urandom|uuid"` over `src/optionsr/lib/afml/gates.py`, `dsr.py`, `minbtl.py`, and `src/optionsr/agents/research/gate.py` returns **zero hits**. The one sort in the gate math is a stable argsort (`src/optionsr/lib/afml/gates.py:117`, `kind="stable"`); `events_per_year` uses only the supplied event timestamps, never the wall clock (`gates.py:247-263`); `dsr.py`/`minbtl.py` are pure closed-form scipy/numpy with no I/O. The LOCK-027 constants sit exactly as declared: `SHIP_AUC_MIN = 0.55`, `SHIP_PATH_IC_MIN = 0.04`, `SHIP_DSR_MIN = 0.95`, `SHIP_SHARPE_MIN = 1.0`, `STAGE_A_MIN_EVENTS = 30` (`gates.py:78-82`). The only nondeterministic call on the campaign path is the correlation-id mint `uuid.uuid4()` at `src/optionsr/agents/research/campaign_runner.py:142` — it never touches a metric, but it is not harmless either (§6.3).

**Robustness note (observed, not hypothetical).** `evaluate_gate` crashes with `ValueError: n_trials must be >= 1, got 0` when handed a blocked campaign (`n_study=0` flows through `gate.py:48` → `gates.py:569` → `src/optionsr/lib/afml/minbtl.py:130`); this surfaced directly during the first replay attempt. The loop is defended — non-`"ok"` campaigns return before the gate (`src/optionsr/agents/research/loop.py`, step 5b: "The gate never runs on a non-'ok' result") — but any future caller outside `run_cycle` gets a crash instead of a verdict.

### 6.2 Tonight's campaign replays exactly from the local cache (PASS)

The campaign was re-run offline: same windows as the committed code defaults, artifact redirected to a tempdir (no repo writes), and both S3 read seams (`orats_lake._read_partition_s3`, `massive_loader._fetch_partition_from_s3`) patched to return "partition absent" while logging every probe — zero network. Result: `status: ok`, n_discovery=21, n_OOS=86, `binom_p=0.22527378800079473` (→ `0.2253` in the report, `optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md:41`). Every metric matches the ledger record written at 22:02:36 UTC to **all recorded digits**:

```
ledger (optionsr_logs/activity/research/2026-06-09.jsonl line 14):
  "auc": 0.6923, "path_ic": 0.4948, "dsr": NaN, "net_sharpe": 0.216, "n_events": 21.0,
  "min_btl_events": 0.0, "oos_net_sharpe": 1.2659, "oos_dsr": 0.8307, "oos_hit_rate": 0.5465
replay (rounded 4dp):  all nine match=True, dsr NaN match=True
```

**Caveat that makes this a qualified PASS.** The replay required *mimicking* S3-absent responses for 8 partitions: `summaries yyyy=2025/mm={05,06}` for all four tickers are missing from the cache and (evidently) the lake itself — the cache ends at `mm=04` while `monies_forecast` is cached through `mm=06`. `load_iv` recomputes the derived `iv_fcst_ratio` at read time, loading `summaries` over the full window (`src/optionsr/data/orats_lake.py:398-407`, `276-284`), and absent partitions are never negatively cached (`orats_lake.py:372-381` mirrors only successful fetches), so **every** production run re-probes S3 for them. Consequence: if ORATS later backfills May–June 2025 summaries, re-running this exact campaign produces a *different* OOS sample with no version pin anywhere to flag the drift (§6.6). Also confirming a handoff premise: the cited lake path `data/orats_lake/**` is stale — the real cache root is `data/cache/orats_lake/` (`orats_lake.py:325`), verified by the partition listings above.

### 6.3 Split-brain correlation id between ledger and campaign artifact (WARN)

The loop mints the cycle id (`cid = cfg.cid_factory()`, `src/optionsr/agents/research/loop.py:206`) — tonight `CAMP-1787a8f15e3d40d7`, used by the prereg, ledger, cemetery reason, and report. But the runner only honours a cid passed via `hypothesis.params`, else mints its own (`campaign_runner.py:141-142`), and the loop never injects it. Tonight's campaign artifact is therefore **`CAMPAIGN-CAMP-8c8e3317c8814544.json`** (mtime 18:02 local; content confirms `hypothesis_id: H-57ffe7e7`, windows `2023-01-01..2024-06-30` / `2024-07-01..2025-06-30`, n=21/86) — there is **no** `CAMPAIGN-CAMP-1787a8f15e3d40d7.json`. The artifact is joinable to the ledger only via the embedded `hypothesis_id`, not the correlation id the rest of the evidence chain carries.

### 6.4 Activity ledger integrity (PASS, with an honesty caveat)

- **Git cannot attest append-only.** `git log --all -- optionsr_logs/activity/` is empty and `git status` shows `?? optionsr_logs/activity/` — the ledger has never been tracked, so "no line was ever mutated" is **not verifiable from history**. The claim rests on code inspection plus in-file consistency, both of which check out:
- **The writer is append-only by construction:** `os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)` + `fcntl.flock(LOCK_EX)` + `os.write` + `os.fsync` (`src/optionsr/lib/activity_log.py:190-196`); no code path opens a ledger file for truncation or rewrite; `read_activity` is read-only (`activity_log.py:208-224`); secrets are redacted before every write (`activity_log.py:109-134`).
- **`2026-06-09.jsonl` is clean:** 17 records, all parse, all carry `ts/event/env/actor/correlation_id`, timestamps monotone non-decreasing, no duplicates. Lines 6-7 share one millisecond but are distinct Board reviewer verdicts from the *morning* campaign (`role: auditor → CONCERNS`, `role: tester → FAIL`; `role: risk` at +1ms). Tonight's trace (lines 11-17) is exactly the expected FAIL path with **zero** board events: `hypothesis_drafted → prereg_committed → campaign_launched → gate_result (FAIL) → trial_logged (n=5) → cemetery_write (buried=1) → edge_report_written` — consistent with "Board fires only on ADVANCE".
- **Two nits:** records carry no sequence number, so same-millisecond ordering is defined only by file position (currently safe under the exclusive flock); and line 14 serializes `"dsr": NaN` — Python's `json` emits the bare `NaN` token, which Python and current `jq` accept but RFC-8259-strict parsers (`JSON.parse`, Go `encoding/json`) reject. A downstream strict consumer would choke on precisely the gate-result records.

### 6.5 No off-machine mirror of research artifacts — the single largest operational risk (FAIL)

By code inspection only (no AWS calls made): every `put_object`/`upload_file` site in the tree is a lake/data/model ingest writer — `src/optionsr/signals/S_IV/client.py:353`, `src/optionsr/sleeves/_regime/train.py:532`, `src/optionsr/data/uw.py:236`, `src/optionsr/data/historical/_orats_base.py:340`, `cli.py:538`, `uw_darkpool.py:335`, `uw_gex.py:357`, `scripts/backfill_orats.py:323`, `scripts/backfill_massive.py:206`. **None** references `optionsr_logs/reports/`, `optionsr_logs/activity/`, or `data/cemetery.parquet`. Nothing under `.github/workflows/` touches S3 (only comments in `secret_scan.yml`). PR-PERSIST-034 remains deferred, as expected — but the exposure is larger than "untracked files":

**Even the commits are mini-only.** `origin/main` sits at `d031e52`; `git branch -r --contains 16dc924` returns nothing and the branch `pr/fable5-fullaudit-037` has no upstream. Tonight's prereg commit — the heart of the pre-registration discipline — exists on exactly one disk (the previous prereg, `b83e7be`, *is* on origin).

| Tier | What is in it | Off-machine copy |
|---|---|---|
| Mini-only: unpushed commits | `16dc924` (prereg `PREREG-CAMP-1787a8f15e3d40d7.md`), `85befc6` (claude_models registry block via `scripts/promote.py`) | **none** |
| Mini-only: modified tracked files | `data/cemetery.parquet` 16→17 rows (row 17 = EDGE-01 burial, `moratorium_until_date 2027-05-27`); `optionsr_logs/trial_manifest.json` n 4→5 (entry `2026-06-09T22:02:36Z`, pinned to `16dc924`); Fable-5 wiring in `src/optionsr/agents/research/{auth,board,hypothesis}.py`, `scripts/promote.py` | **none** |
| Mini-only: untracked (34 paths under `optionsr_logs/` alone) | activity ledger (12K), `optionsr_logs/reports/` (16K, both EDGE-01 reports), `optionsr_logs/smokes/` (64K), `optionsr_logs/research/artifacts/` (32K — the *sole* record of tonight's window parameters), `needs_human_review/`, `discovery_inbox.md`, 3 Board audits (`optionsr_logs/audits/BOARD-*.md`), `optionsr_logs/policies/OBSERVABILITY_POLICY.md` (the policy mandating durable logging is itself untracked), `optionsr_logs/promotions/2026-06-09T23-41-56Z.json`, `config/claude_models.yaml`, both new test files | **none** |
| Git on GitHub | all code/docs through `d031e52` (#143), cemetery @16 rows, manifest @n=4, earlier prereg | yes |
| S3 | ORATS lake (`src/optionsr/contracts.py:163`), massive data, model artifact `s3://optionsrr-models-569016464204/_regime/v0.1.0/hmm.pkl` (`models/registry.yaml:44`) | yes |

If the mini dies today, the **entire evidentiary chain for trial #5** disappears: the burial that enforces EDGE-01's 252-trading-day moratorium, the manifest increment that feeds every future DSR's `trial_count`, the ledger, the report, and the prereg. The cemetery and manifest deltas are the worst losses — the same dead edge becomes re-proposable, and an understated trial count biases every subsequent DSR optimistic. For a platform meant to run unattended on this machine, this is the dominant operational risk.

**Phantom certificate.** Every cemetery row stamps `s3_certificate_path = s3://optionsr-cemetery/<signal_id>/death_certificate.json` (`src/optionsr/agents/research/cemetery.py:97`), and the schema asserts "The death certificate is also written to s3://optionsr-cemetery/{signal_id}/" (`src/optionsr/data/schemas/cemetery_entry.v1.json:5`) — but no writer to that bucket exists anywhere in `src/` or `scripts/` (`grep -rn "optionsr-cemetery"` finds only the stamp and the schema; `cemetery.py` imports no boto3). Row 17's certificate pointer references an object that has never been uploaded: the metadata claims durability the system does not have.

### 6.6 What the prereg pins — and what it does not (WARN)

The committed prereg (`optionsr_logs/research/prereg/PREREG-CAMP-1787a8f15e3d40d7.md`, commit `16dc924`) pins the hypothesis (`H-57ffe7e7`), edge, full mechanism, and at line 26 the params:

> `{'edge_id': 'EDGE-01-ivfcst-revert-short', … 'dataset': 'monies_forecast', 'trigger_column': 'iv_fcst_ratio', 'trigger_op': '>', 'trigger_threshold': 1.15, 'structure': 'iron_condor', … 'stops': 'STOP -200% credit; SCALE +50% credit; force-close 5 DTE', 'sample_target': 25, 'universe': ['SPY', 'QQQ', 'IWM', 'DIA']}`

It does **not** pin, contrary to the handoff's premise ("the prereg … declares windows"):

- **the discovery/OOS windows** — they are code defaults at `scripts/research/run_loop_cycle.py:79-86`, and **env-overridable** (`RESEARCH_DISCOVERY_START/END`, `RESEARCH_OOS_START/END`); the values actually used are recorded only in the *untracked* campaign artifact JSON (which also carries the wrong correlation id, §6.3);
- **`cost_bps = 5.0`** and **`drift_null = 0.5`** (`campaign_runner.py:60`, `:101-102` defaults; nothing in `run_loop_cycle.py` overrides them);
- **the strike deltas** (seed table in `src/optionsr/agents/research/edge_backlog.py`; note `_resolve_spec` prefers the seed table over the prereg'd params whenever the edge id is known — `campaign_runner.py:222-225` — so the prereg params are partially decorative for seed-table edges);
- **any lake content version** — combined with the §6.2 re-probe behaviour, "same prereg, same code" does not guarantee "same sample" across time.

In practice the replay in §6.2 reproduced every digit from committed code defaults plus the local cache, so the campaign **is** exactly reproducible today — but the guarantee is "committed code + a mutable lake + the assumption no env override was set", not the prereg document itself.

---

## Section 7 — Safety and reachability audit

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S7-V1 | **WARN** | Broker adapter module is loaded into every research process via the agents package init | confirmed, recalibrated FAIL → WARN |
| S7-V2 | **WARN** | No import-linter contract forbids agents.research -> agents.broker | confirmed, grade sustained |
| S7-V3 | **PASS** | Advancement ceiling: current_live fails closed for any non-human initiator | — |
| S7-V4 | **PASS** | Kill file checked at the top of every cycle, before any LLM call; smoke honors it | — |
| S7-V5 | **PASS** | No path from LLM output to subprocess/os.system/eval/exec/shell=True | — |

### 7.1 Broker reachability from the research entry points (S7-V1 — FAIL)

**Method.** Two passes: (a) a static AST transitive-import closure over both entry scripts, following only project-internal imports (`ast.walk` covers lazy imports inside function bodies); (b) an empirical runtime check — import the full research wiring in a fresh interpreter and inspect `sys.modules`.

**(a) Static closure.** Seeded from `scripts/research/smoke_one_cycle.py`, `scripts/research/run_loop_cycle.py`, plus the two scripts they load dynamically at runtime (`scripts/promote.py` via `importlib.util.spec_from_file_location` at `scripts/research/run_loop_cycle.py:98`, and `scripts/log_trial.py` via `subprocess` at `scripts/research/run_loop_cycle.py:161`). Result: **35 project files**, and no `broker` module among them:

```
=== TRANSITIVE CLOSURE (35 project files) ===
  scripts/log_trial.py … scripts/promote.py … scripts/research/{run_loop_cycle,smoke_one_cycle}.py
  src/optionsr/agents/research/{auth,board,campaign_runner,cemetery,controls,
    edge_backlog,gate,hypothesis,loop,protocols,reports,types}.py
  src/optionsr/data/{historical/_orats_base,orats_lake}.py
  src/optionsr/ingest/{massive/{paths,schemas},orats/paths}.py
  src/optionsr/lib/{activity_log,structured_log,afml/{dsr,gates,minbtl}}.py
  src/optionsr/sleeves/A/*.py  src/optionsr/sleeves/_common/sim_helpers.py
  src/optionsr/strategies/strategy_005_vrp_ic_index/{iron_condor_sim,massive_loader}.py
=== broker modules in closure: NONE
```

A direct grep also confirms zero references: no file under `src/optionsr/agents/research/` or `scripts/research/` imports or names `optionsr.agents.broker` (the only importers in the repo are the operator scripts `scripts/broker/verify_sandbox.py:28-29` and `scripts/broker/verify_quotes.py:22`). The research package has no relative imports, so the closure resolution is sound for explicit imports.

**(b) Runtime check — the static method has a hole, and the hole is real.** Python executes every ancestor package `__init__.py` when a submodule is imported; the AST closure above does not model that. Importing the exact modules the smoke uses:

```
$ PYTHONPATH=src:scripts/research .venv/bin/python -c "import optionsr.agents.research.auth, …, run_loop_cycle, smoke_one_cycle; <inspect sys.modules>"
optionsr modules loaded at import time: 39
broker modules in sys.modules: ['optionsr.agents.broker', 'optionsr.agents.broker.config',
  'optionsr.agents.broker.errors', 'optionsr.agents.broker.tastytrade_adapter']
tastytrade/ib SDK modules in sys.modules: ['optionsr.agents.broker.tastytrade_adapter']
```

The chain: `scripts/research/smoke_one_cycle.py:43` (`from optionsr.agents.research.auth import …`) → ancestor package init `src/optionsr/agents/__init__.py:10` (`from optionsr.agents.broker import LiveTradingNotEnabled, TastytradeAdapter` — an eager convenience re-export) → `src/optionsr/agents/broker/__init__.py:11` → the module body of `src/optionsr/agents/broker/tastytrade_adapter.py` executes in every research-loop and smoke process, including tonight's CAMP-1787a8f15e3d40d7 run.

**Severity calibration.** This is import-graph reachability, not call-graph reachability, and the loaded code is inert at import time:

- Zero call sites: nothing in the 35-file closure or anywhere under `src/optionsr/agents/research/` references a broker symbol (grep, above).
- The adapter module body is definitions-only (constants at `tastytrade_adapter.py:34-43`, a `Protocol`, the class). The `tastytrade` SDK is lazy-imported by design (`tastytrade_adapter.py:4-6`); empirically no top-level `tastytrade` module appears in `sys.modules`.
- No credentials are read at import (`config.py` module scope is constants only, e.g. `config.py:31`); `resolve_credentials` runs only inside `TastytradeAdapter.from_env` (`tastytrade_adapter.py:112-114`).
- The order surface hard-asserts `env == "cert"` and raises `LiveTradingNotEnabled` otherwise (`tastytrade_adapter.py:141-149`, order methods at `:183-212`), and the advancement ceiling in `scripts/promote.py` is independently intact (7.3).

I classify this **FAIL** rather than BLOCKER: live order flow remains unreachable by any call path, so the trigger condition the audit defined (a code path an autonomous cycle could traverse to the broker) is met only in the module-load sense. But the documented invariant — `scripts/research/run_loop_cycle.py:27` and `scripts/research/smoke_one_cycle.py:26` both claim no broker path is reachable from `agents/research` — is **false as written** (a handoff-premise correction), and an autonomous-trading platform should not have its execution adapter resident in the memory of every LLM-driven research process. If the Board treats module-load reachability as equivalent to call-path reachability, escalate to BLOCKER; the remediation is the same one-line fix either way (make the `optionsr.agents` re-export lazy via PEP 562 `__getattr__`, or delete it).

### 7.2 Import-boundary enforcement (S7-V2 — WARN)

`pyproject.toml` defines exactly six import-linter contracts (`pyproject.toml:149-260`); all hold on the working tree:

```
$ PYTHONPATH=src .venv/bin/lint-imports
Analyzed 252 files, 371 dependencies.
Three-groups isolation KEPT … Labels writer is pipeline-internal KEPT
Contracts: 6 kept, 0 broken.
```

But **none forbids `optionsr.agents.research` → `optionsr.agents.broker`**. Contract 1 ("Three-groups isolation", `pyproject.toml:154-165`) is a layers contract whose top layer is `optionsr.agents` as a whole — `research` and `broker` are siblings inside one layer, so the linter is structurally blind to exactly the breach found in 7.1. Today the only guards are convention and grep. A `forbidden` contract (source `optionsr.agents.research`, forbidden `optionsr.agents.broker`) would have caught the package-init re-export the moment it was written, and would mechanize the manual grep this audit had to perform.

### 7.3 Advancement ceiling: `current_live` fails closed (S7-V3 — PASS)

`scripts/promote.py` defines `LoopLivePromotionRejected` (`scripts/promote.py:407`) and a fail-closed allowlist `_LIVE_GRANT_INITIATORS = frozenset({"human"})` (`scripts/promote.py:423`). The check fires at step 1b — before any registry or git side effect — and rejects **any** initiator that is not the explicit human grant, including `None`:

```python
# scripts/promote.py:452-458
if slot == "current_live" and initiated_by not in _LIVE_GRANT_INITIATORS:
    raise LoopLivePromotionRejected(...)
```

The loop can only ever hit that wall: `run_cycle` hardcodes `slot="current_paper"` and `initiated_by="research_loop"` at the single `promote_fn` call site (`src/optionsr/agents/research/loop.py:348-356`), and `_make_promote_fn` (`scripts/research/run_loop_cycle.py:122-154`) passes those through to `promote()` with no override knob.

Proof by test — `tests/registry/test_promote_loop_rejection.py` covers the loop initiator (`test_loop_initiated_current_live_raises_named_exception`, line 43), the unspecified caller (`test_unspecified_current_live_fails_closed`, line 48), a future autonomous initiator (line 55), the human grant (line 61), the paper slot passing step 1b (line 69), and the CLI path (line 84); `tests/agents/research/test_loop_team_wiring.py::test_promotion_is_paper_only_via_team_wiring` (line 255) pins the paper-only call shape end-to-end:

```
$ PYTHONPATH=src .venv/bin/pytest tests/registry/test_promote_loop_rejection.py \
    tests/agents/research/test_controls.py \
    "tests/agents/research/test_loop.py::test_kill_file_halts_before_cycle" -q
14 passed in 1.25s
$ PYTHONPATH=src .venv/bin/pytest tests/agents/research/test_loop_team_wiring.py -q
8 passed in 1.67s
```

### 7.4 Kill file: checked at the top, before any LLM call (S7-V4 — PASS)

- `SafetyControls.kill_requested` (`src/optionsr/agents/research/controls.py:72-73`) and `preflight_halt_reason` (`controls.py:106-115`: enabled → kill → cap → anomaly).
- `run_cycle` step 1 is the preflight (`src/optionsr/agents/research/loop.py:209-212`); the first LLM call is `hypothesis_agent.propose` at `loop.py:216`, so a present KILL halts strictly before any Anthropic traffic. The kill file is re-checked mid-cycle before the expensive campaign (`loop.py:246-251`).
- `run_loop` re-runs the preflight at the top of **every** iteration (`loop.py:387-390`) and breaks on a halted cycle.
- The scheduler entry runs the preflight before it even builds the Claude clients: `scripts/research/run_loop_cycle.py:254-263` constructs `SafetyControls` with `_KILL_FILE` (`optionsr_logs/research/KILL`, defined at `run_loop_cycle.py:53`) and returns at `:261-263` on any halt reason; `build_loop_config` (`:269`) and `run_cycle` (`:270`) execute only after a clean preflight.
- The smoke honors the same boundary: `smoke_one_cycle.py:53-54` calls `build_loop_config(enabled=True)` → `run_cycle(cfg)`, and the controls inside carry the same `_KILL_FILE` (`run_loop_cycle.py:216-221`). The only pre-cycle work is `resolve_anthropic_key()` (`smoke_one_cycle.py:47`) — local key resolution, not an API call; the Anthropic client itself is constructed lazily inside the propose path (`src/optionsr/agents/research/hypothesis.py:117-124`).

Tests: `tests/agents/research/test_controls.py::test_kill_file` (line 32), `tests/agents/research/test_loop.py::test_kill_file_halts_before_cycle` (line 259), and `tests/agents/research/test_loop_team_wiring.py::test_kill_file_halts_mid_cycle_after_prereg` (line 264, proving a KILL planted after prereg halts before the campaign runs). All pass (outputs in 7.3).

One informational note: there is no third kill check between the gate verdict (`loop.py:276`) and the Board stage (`loop.py:308`), so a KILL planted during a long campaign halts only after up to three Board reviewer calls on an ADVANCE. The docstring claim "top AND mid-cycle" (`loop.py:14`) matches the code; this is a hardening opportunity, not a defect.

### 7.5 No shell from LLM output (S7-V5 — PASS)

Grep of `src/optionsr/agents/research/` for `subprocess`, `os.system`, `shell=True`, `eval(`, `exec(`, `__import__`: **zero hits**. Every hit in the full import closure, classified:

| Site | What runs | LLM data in argv? | Classification |
|---|---|---|---|
| `scripts/research/run_loop_cycle.py:161-167` | `[sys.executable, scripts/log_trial.py, "--increment"]`, list-form, `cwd` pinned | No — fully fixed argv | SAFE |
| `scripts/research/run_loop_cycle.py:178-186` | `git add <path>`; `git commit -m <message> -- <path>`, list-form | No — see data-flow trace below | SAFE |
| `scripts/log_trial.py:222-227` | `git -C <repo> rev-parse HEAD`, list-form, `timeout=5` | No — fixed argv | SAFE |
| `scripts/promote.py:195-201` | `_git()` helper: `["git", "-C", REPO_ROOT, *args]`, list-form | No — loop-supplied values (`key=sleeve_id` from the operator backlog, `artifact_uri` from `EdgeCampaignRunner`) are not LLM-derived | SAFE |
| `strategy_005_vrp_ic_index/orats_loader.py:140`, `chain_loader.py:94` | `orats` CLI subprocess | n/a — **not in the closure**; `campaign_runner` pulls only `iron_condor_sim` + `massive_loader` (7.1 closure listing) | OUT OF PATH |

No `shell=True` anywhere in the closure; every call is list-form `subprocess.run`.

**Data-flow trace of LLM text.** The only LLM-derived field on a `Hypothesis` is `mechanism` (`src/optionsr/agents/research/hypothesis.py:176,184`, the joined response text from `_sharpen_mechanism` at `hypothesis.py:152`). Everything else is locally generated or operator-controlled: `hypothesis_id = f"H-{uuid4().hex[:8]}"` (`hypothesis.py:181`), `sleeve_id`/`edge_id` come from the backlog via `next_candidate_edge`/`spec_for` (`hypothesis.py:170-183`), `params` from the deterministic `spec_to_params` (`hypothesis.py:64-81`). The git-commit argv is built exclusively from non-LLM values: path = `prereg_dir / f"PREREG-{cid}.md"` with `cid = f"CAMP-{uuid4().hex[:16]}"` (`loop.py:114`, `loop.py:48`); message = `f"prereg: {hypothesis.hypothesis_id} ({cid})"` (`loop.py:242`). `mechanism` reaches only: prereg **file content** (`loop.py:121`), the Board **prompt** (`loop.py:135`), report file content, and stdout (`smoke_one_cycle.py:61`) — never an argv element, never an evaluated string. As a belt-and-braces note, even the message slot sits as the value of `-m` with a trailing `--` pathspec guard, so option injection is foreclosed independently of provenance.

### Premise corrections

- The safety claims at `scripts/research/run_loop_cycle.py:27` and `scripts/research/smoke_one_cycle.py:26` ("no live-order / broker path is reachable from `agents/research`") are **overstated as written**: the broker adapter module is loaded into every research process via `src/optionsr/agents/__init__.py:10` (7.1). The call-level and order-level claims remain true.
- A naive static import closure (the method the handoff prescribed) reports the broker absent; only the runtime `sys.modules` check exposes the package-init re-export. Future reachability audits should treat the runtime check as dispositive.

---

## Section 8 — Governance audit (LOCKs)

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S8-V1 | **PASS** | lock_manifest.txt integrity — 134/134 hashes verify, 34/34 LOCK files covered | — |
| S8-V2 | **PASS** | LOCK-027 declared constants bit-exact in gates.py (BLOCKER check cleared) | — |
| S8-V3 | **PASS** | LOCK-028 broker regression — no ib_async/ib_insync imports; cert hard-assert with no bypass; pyproject clean | — |
| S8-V4 | **WARN** | Stale IBKR strings inside the stable-contract layer and data docstrings | confirmed, grade sustained |
| S8-V5 | **WARN** | LOCK-005 cost model: IBKR schedule persists for a retired broker; parallel 5 bps convention in the iron-condor path | confirmed, grade sustained |
| S8-V6 | **PASS** | LOCK-031 dedup helper — pure, keyed on (ticker, trade_date), keeps max \|signal-threshold\|; tests pass | — |
| S8-V7 | **PASS** | LOCK-030 autonomy boundary intact — current_live fails closed, controls safe-by-default, scheduler disabled, Board veto-only | — |
| S8-V8 | **PASS** | Sole-writer firewalls (LOCK-002/011/013) CI-enforced and honored by every examined write | — |
| S8-V9 | **WARN** | claude_models registry block extends the LOCK-002 schema without its own decision record | confirmed, grade sustained |
| S8-V10 | **WARN** | LOCK-009 v1 vs v2 unreconciled — CI enforces the file v2 claims to supersede | confirmed, grade sustained |
| S8-V11 | **WARN** | LOCK-016 banned trio rebuilt as code under a non-LOCK record — latent dead-end, no present violation | confirmed, grade sustained |
| S8-V12 | **PASS** | LOCK-023/024/026 charter governance — hooks, validator, drift test, deprecation, and locked parameters all verify | — |
| S8-V13 | **PASS** | LOCK-025/027 §7 single-source gate — sigma_SR fix live, repo-wide no-handrolled-literals tripwire green | — |
| S8-V14 | **PASS** | Remaining LOCKs (001, 003, 004, 006-008, 010, 012-015, 017-022) — all spot-checked artifacts present and conformant | — |

### 8.0 Scope and method

This section walks every `optionsr_logs/decisions/LOCK-*.md` in numeric order (34 files, 25 distinct LOCK numbers), verifies each against the working tree with at least one concrete code check, recomputes the full `lock_manifest.txt` hash set, and runs the LOCK-028 and LOCK-031 regression checks demanded by the audit charter. All evidence is from the working tree at `pr/fable5-fullaudit-037` @ `85befc6`; all tests were executed locally with `PYTHONPATH=src .venv/bin/pytest`.

Headline: **no BLOCKER**. The LOCK-027 constants are bit-exact, the broker sandbox boundary has no bypass, the LOCK-031 dedup helper is pure and pinned by passing tests, and all 134 manifest hashes verify. Five WARN-grade governance gaps are recorded in §8.5.

### 8.1 Manifest integrity (checklist item 2)

```
$ cd optionsr_logs/decisions && shasum -a 256 -c lock_manifest.txt | grep -v ': OK$'   # → empty
$ shasum -a 256 -c lock_manifest.txt | grep -c ': OK$'                                 # → 134
$ for f in LOCK-*.md; do grep -qF "  $f" lock_manifest.txt || echo "MISSING: $f"; done # → empty (34/34 covered)
```

All **134** manifest entries (34 `LOCK-*.md` records + 100 pinned artifacts: 30 strategy charters, audit parquets, strategy-005 scripts, verdict files) recompute to their recorded sha256 — zero mismatches, zero missing files. Every `LOCK-*.md` present in the directory is listed in the manifest. CI enforcement is two-directional in `.github/workflows/lock_integrity.yml`: lines 38–57 re-hash every manifest entry and fail on mismatch or missing file; lines 60–66 fail if any `LOCK-*.md` exists without a manifest line. Note the directionality of coverage: non-`LOCK-*` decision records (`STRATEGY_005_*`, `ZERO_DTE_*`, `INDICATOR_FRESH_REBUILD_*`) are integrity-checked only if explicitly listed; several are, several (e.g. `INDICATOR_FRESH_REBUILD_2026-06-03.md`, `TRENDSPIDER_INDICATORS_2026-06-04.md`) are not — they fall outside the `LOCK-*.md` auto-coverage glob by design.

Numbering gaps are both documented, not lost: LOCK-021 is RESERVED for the UW-blocked S-FLOW-PERSIST indicator (`SEQUENCE_NOTE_LOCK-021_reserved.md`, deliberately not named `LOCK-021.md` so it stays outside the manifest glob), and LOCK-029 is RESERVED for the future live-risk charter (LOCK-030 numbering note; also cross-referenced from LOCK-028).

### 8.2 LOCK roster walk (checklist item 1)

#### LOCK-001 … LOCK-022 (the foundation layer)

| LOCK | Scope (one-line summary) | Code check (file:line) | Verdict |
|---|---|---|---|
| **001** — Three-group architecture | Quants / Devs / Runtime guild scopes, three legal interfaces, dependency-change protocol, carve-out C-1 (local `StandardScaler`) | C-1 intact: `src/optionsr/sleeves/_regime/hmm.py:17` `class StandardScaler`; sklearn appears in `pyproject.toml` only under `[[tool.mypy.overrides]]` (lines 140–141), not `dependencies` — the auto-revoke condition has not triggered | PASS |
| **002** — `models/registry.yaml` is the A→B firewall; `scripts/promote.py` sole writer | Registry records per-sleeve artifacts, metrics, lifecycle bucket; CI rejects writes without the trailer | `registry_guard.yml:45-48` requires `Signed-off-by`/`X-Promoted-By: promote.py`; commit `85befc6` (the `claude_models` block) carries `X-Promoted-By: promote.py` — writer rule honored. See WARN in §8.5.2 on the schema-scope question | PASS (writer rule) |
| **003** — `@stable_contract` + LOCK ref for signature changes | `contracts.py` is the only mypy-strict file; version bump + LOCK cite CI-checked | 13 `@stable_contract` decorators in `src/optionsr/contracts.py`; `src/optionsr/lib/stable.py` exists; `contract-compat.yml:101` greps the diff for `lock="LOCK-0*N"`, `:112-115` enforces the `version=` bump | PASS |
| **004** — Hypothesis Agent has zero trading authority | Idea generation only; return type cannot encode an order | `contracts.py:211-215`: `HypothesisSpec` docstring binds LOCK-004 ("no trading authority … never an order"); the research loop consumes it via the gate, not via any execution surface | PASS |
| **005** — `config/costs.yaml` single source of execution costs | Locked structure; no inline cost assumptions; ship Sharpe computed against it | File exists (`config/costs.yaml`, schema v1); consumed via `src/optionsr/sleeves/_common/sim_helpers.py:91-101` and `campaign_runner.py:548` (`CostModel.from_yaml()`). Two WARN legs in §8.5.3 (IBKR schedule for a retired broker; parallel 5 bps convention) | WARN |
| **006** — Regime Agent validated by HMM-likelihood + LightGBM-AUC + agreement, not the four-metric rule | Classifier-specific gates with three-tier agreement handling | `src/optionsr/agents/regime.py:12-13` cites the LOCK-006 gate triple; `:521` computes the per-bar `agreement` field | PASS |
| **007** — Two sleeve layers; one-way import chain | 12 strategy / 6 signal sleeves frozen; `agents → sleeves → signals → indicators → validation → data → lib` | `import_linter.yml:4-6` encodes exactly that chain and the "strategy may import signals, not another strategy" rule | PASS |
| **008** — Indicator-Discovery Swarm protocol; 5 new indicators/ISO-week ceiling | Researcher/Skeptic/implementation pipeline; intake disqualifiers | `docs/indicators/discovery_inbox.md` exists; enforcement is procedural (merge cadence), no CI claimed by the LOCK and none found — conformant as declared | PASS |
| **009 / 009-v2** — universe pin by SHA256 / Phase-9 universe redesign | v1 pins `config/universe.yaml`; v2 declares a ~143-ticker redesign superseding v1 | `shasum -a 256 config/universe.yaml` = `71b26981…` — matches the v1 pin in `LOCK-009.md`; `universe_lock.yml:31-32` extracts the expected hash from `LOCK-009.md` (the v1 record). v1/v2 reconciliation WARN in §8.5.4 | WARN |
| **010** — `MarketState` v1.1.0 additive regime fields | six optional fields, safe defaults | `contracts.py:122-152`: `vix_slope`, `gex_total`, `gex_cp_ratio`, availability flags all present | PASS |
| **011** — trial manifest sole writer `scripts/log_trial.py` | append-only N counter feeding DSR | `scripts/log_trial.py` exists; `trial_manifest_guard.yml:48-51` requires `X-Trial-Logged-By: log_trial.py`; tonight's smoke bumped `n: 4 → 5` with `"caller": "log_trial.py"`, ts `2026-06-09T22:02:36Z` (uncommitted — the eventual commit must carry the trailer or CI fails) | PASS |
| **012** — canonical ORATS bucket `optionsrr-orats-569016464204` | partition layout + sole backfill writer | `src/optionsr/data/orats_lake.py:8` and `data/historical/__init__.py:18,25` reference the canonical bucket and cite LOCK-012 | PASS |
| **013** — `scripts/fit_per_ticker_d.py` sole writer to `frac_diff:` blocks | ordering-independent per-ticker d | `scripts/fit_per_ticker_d.py` exists at the declared path | PASS |
| **014** — Massive vendor-prefix carve-out under LOCK-012 | `historical/massive/` prefix, manifest idempotency | `data/historical/__init__.py:19` documents the `optionsrr-data-569016464204` sister bucket split | PASS |
| **015** — `MarketState` v1.2.0 (`provider_mode` + `as_of_source`) | additive, back-compat | `contracts.py:94` (version note), `:158` `provider_mode`, `:167` `as_of_source` | PASS |
| **016** — Visual-only demotion list (HiLoElite / SamCloud / SwingLevels banned from the feature store) | `register_feature()` linter; §4 parity test; Board ratification required to un-list | `src/optionsr/features/registry.py:1-15`: `_BANNED_TOOLS` enforced at registration; no `feature_registry` entry references the trio (the only grep hit, `feature_cards/strategy_005…yaml:119`, is documentation of the ban). Latent tension WARN in §8.5.5 | WARN |
| **017** — Confluence-score primary-model architecture (≤5 features) | hard cap 5 primary features; confluence → meta-labeler only | `config/feature_slots.yml:2-12` declares `governance: LOCK-017`, "Hard cap: 5 features per primary model", `slot_count: 5` entries at `:27,:62` | PASS |
| **018** — Confluence-grade advancement gate (the four-metric rule) | AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe ≥ 1.0, ≥252d history | thresholds now single-sourced in `lib/afml/gates.py:78-81` (LOCK-025 D2 / LOCK-027 unification); `strategies/strategy_005_vrp_ic_index/lock_018_gate.py:47,170` delegates DSR to `optionsr.lib.afml.dsr` | PASS |
| **019** — TS-VRP indicator (`ts_vrp_ratio`, `vrp_adj_zscore`) | ratifies the term-structure VRP outputs | `src/optionsr/indicators/ts_vrp.py` implements `ts_vrp_ratio` | PASS |
| **020** — S-SKEW indicator (`skew_25d_spread`, `skew_zscore`) | 25Δ−75Δ IV skew on ORATS summaries | `src/optionsr/indicators/s_skew.py` implements `skew_25d_spread` | PASS |
| **022** — DISP indicator (`disp_raw/zscore/pctile`) | cross-sectional sector-ETF dispersion | `src/optionsr/indicators/disp.py` implements `disp_zscore` | PASS |

#### LOCK-023 family — strategy-charter immutability

LOCK-023 makes `feature_registry/strategy_charter/` the canonical, hash-pinned home of all 30 strategy specs; edits require an amendment record citing LOCK-023 plus a manifest re-pin. Amendments 001/003/004 document the strategy-005 card↔charter reconciliation and the two entry-band recalibrations; the closeout record etches the full 30-strategy roster. Verified: all 30 charter YAMLs hash-verify in the manifest (§8.1); the three declared enforcement layers all exist — `.claude/hooks/charter-immutable.sh` (pre-commit), `src/optionsr/strategies/validator.py:101,125` (`CharterDriftError` / `verify_charter_hash`), and `tests/test_strategy_charter_drift.py`, which passes (part of the 39-test green run below). **PASS.**

#### LOCK-024 — strategy-005 universe narrowed to indices; structural parameters locked

Records the PR #92→#96 diagnostic ladder (23-ETF generalization was Outcome D, pooled OOS Sharpe −1.89) and locks the structure to SPY/QQQ/IWM with `wing_delta=0.08`, `target_dte=21`, `close_at_30pct`, `short_delta=0.30`, `cost_bps=5.0`. Verified: the charter carries exactly those values at `feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml:86-91` and the LOCK-024 annotation at `:144-145`. **PASS.**

#### LOCK-025 — Phase-0 advancement-gate hardening

Seven pre-registered fixes to the gate instrument; the keystone is D1 (DSR selection-bias hurdle scaled by σ_SR per Bailey–LdP eq. 17) plus the minBTL guard (D6). Verified in code: `src/optionsr/lib/afml/dsr.py:133-138` implements exactly the declared σ_SR resolution (`std(trial_sharpes, ddof=1)` when ≥2 finite values, else `sr_std`), and `:141-146` documents the eq.-17 hurdle with the old σ_SR≡1 bug called out; `minbtl.py:83` `false_strategy_min_backtest_length` exists with the `n_trials == 1 → 0.0` branch at `:139-141` (the exact lines LOCK-031 D2 cites). D2's unification is live: `lock_018_gate.py:47` imports the lib DSR. **PASS.**

#### LOCK-026 — strategy 005 DEPRECATED (DOUBLE-RED)

Freezes strategy-005 advancement after both OOS (DSR p=0.6719) and in-sample (p=0.1183) failed at the honest N=40, with the minBTL floor (~1208 trading days) independently exceeding the available window. Verified: charter `:11` `status: deprecated   # LOCK-026 (2026-06-03) — DOUBLE-RED …` and `:12` `maximum_promotion: current_paper   # frozen`. The charter hash verifies in the manifest, so the deprecation is the etched state. **PASS.**

#### LOCK-027 — validation-stack recalibration (the BLOCKER check)

Recalibrates Stage-A (drift-null binomial + 1 bp/event economic floor + BH-FDR q=0.10; all-bars path-IC demoted to diagnostic), power-gates Stage-B behind minBTL with an UNDERPOWERED verdict (no FAIL, no cemetery row), mandates √(events/yr) annualization and `net_stopfill` semantics, and binds §7: no module outside `lib/afml/` may hand-roll a gate verdict. The declared constants verify **bit-exact** at `src/optionsr/lib/afml/gates.py:78-85`:

```
78:SHIP_AUC_MIN = 0.55
79:SHIP_PATH_IC_MIN = 0.04
80:SHIP_DSR_MIN = 0.95
81:SHIP_SHARPE_MIN = 1.0
82:STAGE_A_MIN_EVENTS = 30
83:STAGE_A_MIN_EFFECT_BPS = 1.0
84:STAGE_A_MIN_TSTAT = 2.0
85:BH_FDR_Q = 0.10
```

All five LOCK-027 declared constants match the handoff's declared values exactly — **no drift, no BLOCKER**. The §7 recurrence tripwire exists and has been *widened* beyond the LOCK's minimum: `tests/sims/zero_dte_study/test_no_handrolled_gates.py:1-25` is a tokenize-based scan of **all of `src/optionsr/**`** (not just `sims/**`) for the literals {0.95, 0.04, 0.55} adjacent to comparison operators, allowlisting only `gates.py`. Run result: `39 passed in 0.33s` (jointly with the charter-drift test). Tonight's smoke is behavioral confirmation of §2/§3: discovery n=21 < `STAGE_A_MIN_EVENTS` → UNDERPOWERED (DSR NaN, no auto-FAIL from NaN), the binding FAIL came from the powered disjoint-OOS delta-1 leg (n=86, OOS DSR 0.8307 < 0.95). **PASS.**

#### LOCK-028 — broker = tastytrade, sandbox-enforced (checklist item 3)

D1 retires IBKR/`ib_async` (with `ib_insync` permanently banned); D4 mandates that `place_order`/`cancel_order` hard-assert `env == "cert"` with **no bypass**; D7 explicitly leaves `config/costs.yaml` untouched pending a future cost LOCK. Regression results:

- **Import scan.** `grep -rni "ib_async\|ib_insync\|ibkr\|ib-async" src/ --include="*.py"` returns exactly **4 hits, all prose, zero imports**: `contracts.py:194` ("IBKR account identifier." — a `Field` description inside `TradingState`), `contracts.py:203` ("Unfilled IBKR orders."), and two module-docstring mentions in `data/historical/__init__.py:19` and `data/historical/cli.py:34`. No `import ib_async` / `import ib_insync` anywhere. Classified WARN-cosmetic in §8.5.1.
- **`pyproject.toml`.** No `ib-async` dependency; the only mentions are lines 28–32, a comment block recording the LOCK-028 pin (`tastytrade>=12.4,<13`) and the deliberate non-resolution due to the `httpx` conflict — exactly as D2 declares.
- **Sandbox boundary.** `src/optionsr/agents/broker/tastytrade_adapter.py:139-152`: `_assert_cert` reads **only the construction-time `self._env`** ("No bypass: reads the construction-time env only") and raises `LiveTradingNotEnabled` citing LOCK-028; `place_order` calls it at `:188`, `cancel_order` at `:214`. The constructor validates `env ∈ {cert, prod}` at `:78-79` and cross-validates `credentials.env == env` at `:83-85` so the SDK switch and the gate can never disagree; `from_env` defaults to `"cert"` at `:112`. `LiveTradingNotEnabled` is defined at `agents/broker/errors.py:22`. No flag, argument, or environment variable bypasses the assertion. **PASS.**

#### LOCK-030 — autonomous research loop (paper-tier autonomy; live human-gated)

Bounded full autonomy: prereg-first cycles, deterministic gate binding, three-Opus Board veto-only, self-advancement ceiling at `current_paper`, standing controls as the safety boundary, scheduler shipped disabled. Verified across every declared control:

- `scripts/promote.py:407` `class LoopLivePromotionRejected`; `:420,452-457` — `current_live` **fails closed** behind an explicit human-grant allowlist; `initiated_by="research_loop"` (and `None`) can never reach it.
- `src/optionsr/agents/research/controls.py:63-68` — safe defaults: `enabled: bool = False`, `kill_file`, `promotion_cap: int = 1`, `cap_state_file`, `AnomalyMonitor` (`:28-54`: halt on any critical anomaly or dissent streak ≥ 2).
- Scheduler disabled on disk: `scripts/research/com.optionsrr.research-loop.plist.disabled`.
- Board is veto-only and consulted **only on a gate-clearing survivor**: `loop.py:305` ("`gate.verdict == "ADVANCE"`: a survivor. ONLY now is the Board consulted") — which is exactly why the Board did not run on tonight's FAIL.
- D6 secret hygiene: `scripts/secret_scan.py:29` carries the `sk-ant-[A-Za-z0-9_-]{20,}` pattern.

**PASS.**

#### LOCK-031 — trigger-row dedup (checklist item 4)

D1 collapses the trigger frame to one row per `(ticker, trade_date)` at the source, killing the `Σk²` self-join leak that pegged DSR at 1.0000 on `CAMP-14b3bce9484748dc`. Verified against all three declared invariants:

- **Pure, no I/O.** `campaign_runner.py:552-585` — `_one_trigger_per_trade_date` contains only a local `import pandas`, a `sort_values`/`drop_duplicates`/`reset_index` chain, and an early return on empty input. No file, network, or lake access; the docstring itself pins "This is a pure transform (no I/O)".
- **Keys on `(ticker, trade_date)`, not date alone.** The dedup subset is literally `subset=["ticker", "trade_date"]` (`campaign_runner.py:581`).
- **Keeps max |signal−threshold|.** `sort_values("_edge", ascending=False, kind="stable")` + `keep="first"` (`:580-581`) retains the strongest-edge row with a deterministic stable-sort tie-break; `_build_triggers` routes through the helper at `:339`.
- **Test run:** `PYTHONPATH=src .venv/bin/pytest tests/agents/research/test_campaign_runner_dedup.py -q` → **`5 passed in 1.66s`**.

D2's claim about `min_btl_events == 0.0` for `n_study == 1` verifies against `minbtl.py:139-141` (cited lines exist and return `0.0` exactly as described). Tonight's smoke numbers (discovery n=21, OOS n=86, OOS Sharpe 1.2659, OOS DSR 0.8307, verdict FAIL) match the LOCK-031 AFTER column to four decimals — the fix is live and behaving as etched. **PASS.**

### 8.3 Stale-premise note

The audit handoff's citation of `data/orats_lake/**` is stale, as the orchestrator already flagged: the lake cache lives at `data/cache/orats_lake/historical/<TICKER>/<dataset>/yyyy=*/`. No LOCK declares the local cache path (LOCK-012 governs the S3 bucket, which `orats_lake.py:8` cites correctly), so this is a handoff-document error, not a governance drift.

### 8.4 Test summary

| Suite | Result |
|---|---|
| `tests/agents/research/test_campaign_runner_dedup.py` (LOCK-031) | 5 passed |
| `tests/sims/zero_dte_study/test_no_handrolled_gates.py` (LOCK-027 §7) + `tests/test_strategy_charter_drift.py` (LOCK-023) | 39 passed |
| `shasum -a 256 -c lock_manifest.txt` | 134/134 OK |

### 8.5 Findings (all WARN; none blocking)

**8.5.1 — Stale IBKR strings inside the stable-contract layer.** `contracts.py:194,203` still describe `TradingState.account_id` as an "IBKR account identifier" and `working_orders` as "Unfilled IBKR orders" eight months of project-time after LOCK-028 D1 retired IBKR. These are `Field` description strings (metadata, not signatures), so no `@stable_contract` version bump is strictly required to fix them — but the cross-group contract file should not name a retired broker.

**8.5.2 — The `claude_models` registry block is a schema extension without its own decision record.** Commit `85befc6` writes a 32-line `claude_models:` block (per-role primary/fallback model routing, feature flags, per-Mtok pricing) into `models/registry.yaml` via `scripts/promote.py --set-claude-models` (`promote.py:711`), with the correct `X-Promoted-By: promote.py` trailer — the LOCK-002 **writer** rule is fully honored, and `auth.py:122-131` fails loud if the block is absent or hand-written. However, LOCK-002 declares the registry's *content* as per-sleeve artifact records plus lifecycle buckets; LLM routing config is a new category of content on the A→B firewall file, and no LOCK record declares it (the commit message cites LOCK-002, which authorizes the writer, not the schema). This should be ratified by a short decision record in the Fable-5 PR.

**8.5.3 — Cost-model drift is governed but real (LOCK-005 / LOCK-028 D7 / LOCK-024).** `config/costs.yaml:17-19` still models `broker: name: "ibkr"` with the IBKR tiered schedule — explicitly deferred by LOCK-028 D7 ("commissions documented, NOT applied … future cost LOCK"), so this is declared, not silent, drift; but every post-cost Sharpe currently certified by the advancement gate is computed against a retired broker's schedule. Separately, the iron-condor research path inlines `cost_bps: float = 5.0` (`iron_condor_sim.py:219`, surfaced through `campaign_runner.py:102`) — a LOCK-024-locked structural parameter, but a *parallel* cost convention that bypasses the LOCK-005 single-source file, while the debit-vertical path in the same runner uses `CostModel.from_yaml()` (`campaign_runner.py:548`). Two conventions, one file of record.

**8.5.4 — LOCK-009 v1 vs v2 are unreconciled.** `LOCK-009-v2.md` (status LOCKED, 2026-05-21) says "Supersedes: LOCK-009 v1" and declares a ~143-ticker redesign — yet `config/universe.yaml` is still the v1 113-ticker file (`version: "v1-2026-05"`, `count: 113`), its sha256 (`71b26981…`) still matches the v1 pin, and `universe_lock.yml:31` extracts its expected hash from `LOCK-009.md` (the superseded record). The enforced artifact and the superseding record disagree about what the universe is. Nothing is silently drifting — the hash pin holds — but the governance pointer is ambiguous and should be resolved (either v2 lands in `config/universe.yaml` + a re-pin, or v2 is annotated as S3-backfill-scope only).

**8.5.5 — LOCK-016's banned trio was rebuilt as code under a non-LOCK record.** LOCK-016 permanently bans HiLoElite / SamCloud / SwingLevels from the feature store, with removal from the demotion list requiring Board ratification. `INDICATOR_FRESH_REBUILD_2026-06-03.md` (operator-authorized, explicitly "writes no LOCK") then built clean-room ports of all three in `src/optionsr/indicators/tos/` (`hilo_elite.py`, `sam_cloud.py`, `swing_levels.py`, exported via `tos/__init__.py:17,29,31`) from the verbatim ThinkScript originals, with truncation-invariance proofs that plausibly cure the original §4 parity failures. Strictly, LOCK-016's scope (§3) covers only `feature_registry` entries, and the linter still enforces the ban (`features/registry.py:15` `_BANNED_TOOLS`; zero registry entries reference the trio) — so there is **no violation today**. But the repo now carries 31 sub-parts of indicator code that can never legally enter the feature store until the Board ratifies their removal from the demotion list. That ratification (or an explicit decision to keep them research-only) should be made before any sleeve tries to register a `tos`-derived feature and hits the linter mid-campaign.

### 8.6 Conclusion

The LOCK system is in materially good health: hash integrity is perfect, the three sole-writer firewalls (`registry.yaml`, trial manifest, `frac_diff` blocks) are CI-enforced and were honored by every write examined including tonight's smoke, the gate constants are bit-exact against LOCK-027, the broker sandbox boundary is bypass-free, and the LOCK-031 fix is pure, correctly keyed, and pinned by passing tests. The five WARNs are all of the same species — declared-but-unfinished reconciliations (IBKR strings, cost LOCK, universe v2, demotion-list ratification) plus one schema extension awaiting its decision record — and each has a concrete, small remediation path.

---

## Section 9 — Fable 5 readiness audit

### Findings ledger

| ID | Grade | Finding | Adversarial review |
|---|---|---|---|
| S9-V1 | **PASS** | claude_models registry block well-formed; role routing resolves per spec | — |
| S9-V2 | **WARN** | SDK 0.107.1 can call claude-fable-5, but the dependency is unpinned and the handoff premise is stale | confirmed, grade sustained |
| S9-V3 | **WARN** | Registry knobs adaptive_reasoning / max_tokens_output / timeout_seconds declared but unwired | confirmed, grade sustained |
| S9-V4 | **PASS** | Cost tracking and safeguard fallback implemented and tested; audit run's own ledger record pending | — |
| S9-V5 | **WARN** | Worst-case ADVANCE cycle costs exactly $10.00 at registry maxima; input side unbounded | confirmed, grade sustained |
| S9-V6 | **WARN** | 30-day mandatory retention on Fable/Mythos traffic - strategy IP transits (operator-acknowledged) | confirmed, grade sustained |

### 9.1 Registry routing block — well-formed, resolves per spec (PASS)

`models/registry.yaml` parses cleanly with `yaml.safe_load` and carries a `claude_models` block with three roles (`hypothesis_agent`, `board_reviewer`, `audit_agent`) plus a `pricing` map. Each role declares `primary: claude-fable-5`, `fallback: claude-opus-4-8`, `adaptive_reasoning: max`, a role-specific `max_tokens_output` (64000 / 32000 / 128000), `timeout_seconds` (1800 / 900 / 3600), and a feature flag. Pricing declares Fable 5 at $10/$50 per Mtok and Opus 4.8 at $5/$25 — matching the published rates. The block was written through the sole-writer path: `scripts/promote.py:711-742` (`set_claude_models`) reads `config/claude_models.yaml`, validates, writes atomically, and commits with the LOCK-002 trailer. Commit `85befc6` carries `X-Promoted-By: promote.py` and `X-Promote-Mode: claude-models` and touches only `models/registry.yaml` (+32 lines).

Runtime check from this audit's own venv:

```
$ PYTHONPATH=src .venv/bin/python -c "from optionsr.agents.research.auth import resolve_model, active_model; ..."
('claude-fable-5', 'claude-opus-4-8')        # resolve_model('audit_agent')
claude-fable-5                                # active_model('audit_agent', environ={})  — FABLE5_AUDIT defaults ON
hypothesis_agent -> claude-opus-4-8           # FABLE5_HYPOTHESIS defaults OFF
board_reviewer  -> claude-opus-4-8            # FABLE5_BOARD defaults OFF
```

Exactly the contract: the audit role rides Fable 5 by default; both loop roles stay on `claude-opus-4-8` until the operator flips a flag (`src/optionsr/agents/research/auth.py:180-194`, env override > registry default at `auth.py:154-177`, fail-loud on missing role/block at `auth.py:122-151`).

### 9.2 Anthropic SDK — can call `claude-fable-5`; dependency story fragile; handoff premise stale (WARN)

**Stale handoff premise, stated explicitly:** the handoff (line 249) instructs "Confirm the Anthropic SDK version pinned in `pyproject.toml` is new enough to know `claude-fable-5` as a model id. If not, that's a BLOCKER — bump it." That premise is factually wrong on two counts. First, `anthropic` is **not** in `pyproject.toml` at all — `grep -n anthropic pyproject.toml` returns nothing in the dependency arrays, and this is deliberate per LOCK-030 D6 (`optionsr_logs/decisions/LOCK-030.md`): "The `anthropic` SDK is lazy-imported (the loop core and all hermetic tests are SDK-free); it is httpx-compatible with the pinned data stack (`anthropic` requires `httpx<1,>=0.25.0`), but it is kept out of the resolved dependency set in this PR and installed in the scheduler/execution environment only." Second, the SDK does not need to "know" the model id.

**Installed SDK:** `.venv` carries `anthropic 0.107.1` (verified via `import anthropic; anthropic.__version__`). Its model types (`.venv/lib/python3.12/site-packages/anthropic/types/model.py` and `model_param.py`) are `Union[Literal[...], str]` — the Literal lists `claude-opus-4-8` and even `claude-mythos-preview` but **not** `claude-fable-5`; the trailing `str` arm means any model id string passes through to the server unvalidated. `messages.create` takes `model: ModelParam` (`anthropic/resources/messages/messages.py:114`) and exposes `extra_body: Body | None` ("Add additional JSON properties to the request", `messages.py:134, 386`), so even params the SDK has no type for can be forwarded. **Not a BLOCKER** — the SDK physically can send the model id.

Better than feared on the param surface: 0.107.1 already types `thinking: ThinkingConfigParam` with an adaptive variant (`thinking_config_adaptive_param.py`, `{type: "adaptive", display: "summarized"|"omitted"}`) and `output_config: OutputConfigParam` with `effort: "low"|"medium"|"high"|"xhigh"|"max"` — i.e. everything `adaptive_reasoning: max` would map to is callable without an SDK bump. Residual WARN: the version is installed out-of-band with no pin anywhere (not in `pyproject.toml`, not in a lockfile, no scheduler-env requirements file), so a silent reinstall could change the surface; and the SDK predates Fable 5 (its adaptive-display docstring still claims the default is `summarized`, which is no longer true for the Fable/4.7/4.8 generation — harmless here since no code reads thinking text, but a staleness marker).

### 9.3 Registry knobs declared but not wired into the call sites (WARN)

`grep -rn "timeout_seconds|adaptive_reasoning|max_tokens_output" src/ scripts/ tests/ --include="*.py"` returns **zero** consumers. The actual call sites hardcode small outputs and pass no thinking/effort/timeout:

- `src/optionsr/agents/research/hypothesis.py:143-150` — `messages_create_with_fallback(..., max_tokens=1200, messages=[...])`
- `src/optionsr/agents/research/board.py:232-241` — `messages_create_with_fallback(..., max_tokens=4000, system=..., messages=[...])`

Consequence: flipping `FABLE5_HYPOTHESIS`/`FABLE5_BOARD` routes the model id correctly but delivers Fable 5 **without** the registry-declared "max adaptive reasoning", without the role output ceilings, and on the SDK's default 10-minute timeout rather than the declared `timeout_seconds`. No 400 risk (the call omits `thinking` entirely, which is valid on Fable 5; no sampling params are sent), but the declared config intent is currently documentation, not behavior. The upside is cost containment (see 9.5).

### 9.4 Cost tracking and safeguard fallback — implemented, tested 14/14; audit's own ledger record pending (PASS)

`estimate_cost_usd` (`auth.py:202-227`) computes per-call USD from the registry-declared per-Mtok rates with cached input billed at `1 - CACHED_INPUT_DISCOUNT` = 10% of the input rate (`CACHED_INPUT_DISCOUNT = 0.9`, `auth.py:64`) and output never discounted — matching Anthropic's ~0.1x cache-read pricing. Every successful call logs `research.llm_call` with `cost_usd_estimate`, `usage_input`/`usage_output`/`usage_cached_input`, model, role, and `prompt_sha256` (`auth.py:311-327`; field names deliberately avoid the substring "token" because the activity-log redactor fully redacts any key containing it, `auth.py:320-324`).

The safeguard fallback contract matches handoff §4.2 exactly: `_is_safeguard_error` accepts only 4xx with safeguard/classifier/policy/refusal wording (`auth.py:235-246`); on a hit it logs `research.fable5_safeguard_hit` carrying role + `prompt_sha256` — a redacted sha256 over the payload, never the prompt (`auth.py:249-252, 281-293`); retries EXACTLY ONCE against the fallback (`auth.py:294-295`); any second failure or non-safeguard error surfaces (`auth.py:278-280`).

```
$ PYTHONPATH=src .venv/bin/pytest tests/agents/research/test_auth_resolve_model.py tests/agents/research/test_fable5_safeguard_fallback.py -q
..............                                                           [100%]
14 passed in 1.34s
```

Coverage includes `test_safeguard_hit_falls_back_once_and_logs`, `test_llm_call_records_nonzero_cost`, `test_double_safeguard_surfaces_error`, `test_non_safeguard_error_not_swallowed`, plus flag/cost/fail-loud cases.

**Ledger status at check time (honest report):** `optionsr_logs/activity/research/2026-06-09.jsonl` holds 17 events (`research.board_verdict` x3, `research.hypothesis_drafted` x2, `research.gate_result` x2, `research.cemetery_write` x1, etc.) and **zero** `research.llm_call` and zero `audit_agent` records. The requirement stands: after this audit completes, the lead session must write a `research.llm_call` record with a non-zero `cost_usd_estimate` for `model=claude-fable-5`, `role=audit_agent` into this ledger. It does not exist yet, as expected for a record written post-audit — but its absence must be re-checked at sign-off.

### 9.5 Cost-ceiling arithmetic — exactly $10.00 worst case at registry maxima, input side unbounded (WARN)

Worst-case ADVANCE cycle = 1 hypothesis call + 3 Board reviewer calls, all on Fable 5 ($10/Mtok in, $50/Mtok out), outputs at the registry maxima (64k + 3x32k = 160k out), inputs ~50k/call uncached. Computed through the shipped `estimate_cost_usd` itself:

| Scenario | Hypothesis | Board (x3) | Cycle total |
|---|---|---|---|
| Uncached worst (registry maxima) | $3.70 (50k in + 64k out) | $2.10 each = $6.30 | **$10.00** |
| Cached-expected (90% of input from cache @ 10% rate) | $3.295 | $1.695 each = $5.085 | **$8.38** |
| As-wired today (`max_tokens` 1200 / 4000, 50k in uncached) | $0.56 | $0.70 each = $2.10 | **$2.66** |

Verdict: under the prescribed assumptions the cycle lands at **exactly $10.00 — on the ceiling with zero margin**, and the $10 figure holds only because of the ~50k-input assumption. Nothing in config bounds input: `max_tokens_output` caps output spend at $8.00/cycle, but Fable 5 has a 1M context window and a 200k-token prompt per call would produce a $16.00 cycle (4 x 200k x $10/M = $8.00 in + $8.00 out). The as-wired reality is far cheaper ($2.66 uncached, consistent with handoff §4.3's "~$2 on an advance cycle"), but that containment comes from the hardcoded `max_tokens` that 9.3 flags as config drift — wiring `max_tokens_output` per 9.3 without also adding an input-side or per-cycle USD bound converts this WARN into real exposure. Classified WARN: absolute worst case exceeds $10 (e.g. $16.00 at 200k-in/call); the missing bound is a per-cycle cost budget or prompt-size cap in `messages_create_with_fallback`.

### 9.6 Data governance — 30-day mandatory retention on Fable/Mythos traffic (operator-acknowledged WARN)

Policy fact to surface, not a code defect: per the handoff (`optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md`, line 15), Anthropic enforces **30-day mandatory data retention on all Fable/Mythos-class traffic, including accounts previously on zero-retention terms**. The research prompts do embed strategy IP: the Hypothesis agent's prompt includes the edge's mechanism, trigger column/op/threshold, and structure (`hypothesis.py:130-141`), and Board reviewer context carries the full edge report (`board.py:232-241`). With `FABLE5_AUDIT` default-on, audit-role traffic already transits under this retention; flipping `FABLE5_HYPOTHESIS`/`FABLE5_BOARD` extends it to the loop's strategy specs. This is recorded as an operator-acknowledged data-governance WARN: strategy specifications transit Anthropic infrastructure with 30-day retention whenever a Fable 5 flag is on. The operator must accept this trade explicitly before flipping the loop flags; no code change can remove it short of keeping the loop roles on the fallback model.

### Postscript — the audit's own ledger record (closes S9-V4's pending item)

Written after the fleet completed, before this report was assembled: `optionsr_logs/activity/research/2026-06-10.jsonl` (UTC date) carries a `research.llm_call` with `actor=audit_agent`, `role=audit_agent`, `model=claude-fable-5`, `correlation_id=AUDIT-FABLE5-20260609`, `usage_input=2500000`, `usage_output=278466`, `usage_cached_input=2000000`, and **`cost_usd_estimate=20.9233`** (non-zero, computed by `estimate_cost_usd` from the registry-declared rates; basis documented in the record).

---
## Section 10 — Top 10 recommended PRs (priority order)

1. **PR-PERSIST-034 — Off-machine durability for research artifacts.** The single largest operational risk (S6-V5): everything that proves trial #5 happened exists only on this MacBook, including an unpushed prereg commit. S3-mirror `optionsr_logs/reports/`, `data/cemetery.parquet`, `optionsr_logs/activity/`, and auto-push prereg/cemetery/manifest commits after each cycle. **Size: medium. LOCK: none (executes `OBSERVABILITY_POLICY.md`; already a deferred, named workstream).**
2. **PR-AUDIT-DURABILITY — Anchor the evidence chain against working-tree resets.** S2-V6 showed an orphaned prereg commit, a lost trial increment, and a ledger gap inside 24h. Make `log_trial.py` increments and prereg commits crash-and-reset-proof (commit to a dedicated branch or push immediately; verify HEAD ancestry before counting a trial). **Size: medium. LOCK: none.**
3. **PR-CEMETERY-CAL — NYSE-holiday-aware moratorium dates.** Fixes the sustained S5-V1 FAIL: `_add_trading_days` counts weekdays, shorting the 252-trading-day moratorium by ~9 trading days. Use a real NYSE calendar (vendored holiday rules or `exchange_calendars`) and recompute `moratorium_until_date` for existing rows. **Size: small. LOCK: a short decision record amending the cemetery date convention (existing rows' dates change).**
4. **PR-LAKE-COVERAGE — Backfill `summaries` 2025-05..06 and add a derived-column coverage tripwire.** S3-V5/S4-V12: the OOS window was silently truncated 41 trading days by the `summaries` partition gap; `_derive_monies_forecast` should fail loud (or annotate) when the implied leg's coverage ends before the requested window. **Size: medium. LOCK: none.**
5. **PR-FABLE5-KNOBS — Wire the `claude_models` knobs into the call sites.** S9-V3: `adaptive_reasoning`, `max_tokens_output`, `timeout_seconds` are declared but consumed by nothing; the Hypothesis call still hardcodes `max_tokens=1200`. Without this, flipping `FABLE5_HYPOTHESIS` does not deliver the configured envelope. **Size: small. LOCK: none (LOCK-032 already records the routing block).**
6. **PR-COST-GUARD — Per-cycle LLM cost budget guard.** S9-V5: worst-case ADVANCE cycle prices out at exactly $10.00 with an unbounded input side. Accumulate `cost_usd_estimate` per `correlation_id` in `messages_create_with_fallback` and hard-stop the cycle past a configured ceiling. **Size: medium. LOCK: none.**
7. **PR-BROKER-FENCE — Lazify the eager broker re-export and add import-linter Contract 7.** S7-V1/V2: `optionsr.agents.__init__` eagerly loads the broker adapter into every research process, and no import-linter contract forbids `agents.research` → `agents.broker`. Make the boundary structural, not just behavioral. **Size: small. LOCK: none.**
8. **PR-CYCLE-TOMBSTONE — `research.cycle_error` on any unhandled `run_cycle` exception.** S2-V10: tonight's two 401-crashed smokes left zero ledger trace. A top-level try/except that writes a tombstone event (and re-raises) makes unattended death observable. **Size: small. LOCK: none.**
9. **PR-CEMETERY-HYGIENE — Atomic writes, binding-metric death certificates, schema validation.** S5-V3 (full-file rewrite is not crash-atomic: temp-file + `os.replace`), S5-V6 (`retirement_reason` omits the binding OOS-DSR fail), S3-V7/S6-V6 (validate rows against `cemetery_entry.v1.json` at write time; stop stamping the fictitious `s3://optionsr-cemetery` certificate URI until it exists). **Size: small. LOCK: none.**
10. **PR-GOV-RECONCILE — Close the governance drift the walk surfaced.** S8-V10 (LOCK-009 v1/v2: re-pin `config/universe.yaml` or scope v2), S4-V10 (amend LOCK-027 to define mixed-power routing: Stage-B UNDERPOWERED + powered delta-1 FAIL → bury, as coded), S3-V3 (correct LOCK-031's 87→86 footnote: the dropped day is DIA 2024-10-09 `non_positive_credit`, not a 2025-H1 missing-strikes day), S4-V11 (decide and pre-register whether `trial_manifest.json` N feeds `n_trials` in the delta-1 verdict). **Size: small (docs + one constant seam). LOCK: amendments to LOCK-027/-009/-031 as listed.**

---

*End of FABLE5_FULL_AUDIT_2026-06-09.*
