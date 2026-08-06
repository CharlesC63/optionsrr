# RETEST DISPATCH PACKET — GEN-ivstress-pcs-01 at $0 LLM, dry-guard root cause, turn-budget facts, refuel decision menu

**Date:** 2026-08-06
**Status:** operator decision packet (synthesis of three read-only investigations; every claim cited; four-probe run for every absence claim; commands cross-checked by `--help`/dry-run where one exists)
**State at write time:** CREDIT_HALT standing (`optionsr_logs/research/CREDIT_HALT`, stamped 2026-08-06T18:49:13Z, operator-delete only); KILL removed; ENABLED present; launchd tick firing every 600 s and writing one `CREDIT-*` / HALTED-CREDIT ledger row per tick (rows at 18:59:19Z and 19:09:30Z already in `optionsr_logs/research/CYCLES_LEDGER.md` — the halt is loud, not silent).

---

## 1. THE ANSWER

**Yes — the GEN-ivstress-pcs-01 retest can run today for $0 LLM spend, but only via an operator-run dispatch; no in-loop path can ever reach it, at any spend level.**

**Why no in-loop path exists.** The retest is RE-ARMED (gap `orats-iv-surface-v2-underived` is `status: closed` in `config/data_coverage.yaml:507-512`, closed 2026-08-06 by the C-4 evidence PR; executing the real predicates confirms GEN-ivstress-pcs-01 has dropped out of both `pending_retest_edge_ids` and `dead_signal_ids`). But the retest queue is only ever a SKIP set, never a dispatch queue: `loop.py:706-711` builds it solely to exclude proposals, and the only campaign consumer is the hypothesis the agent proposes this cycle (`loop.py:712` → `loop.py:780`). Worse, a re-proposal is mechanically impossible: the army's `memo_submit` runs `validate_generated_proposal` (`quant_tools.py:553-571`), which rejects the same edge_id as `edge_id_collision` (`generated_hypothesis.py:749-753`) and any fresh id on the (iv_surface, iv_pctile_1y, >=) trigger as `moratorium_overlap` — "every admitted generated edge ... occupies its trigger permanently" (`generated_hypothesis.py:591-615, 866-875`). LOCK-052 D3.4's "re-runs happen through the retest queue under the SAME edge_id" is doctrine with **no implementing dispatcher** (four-probe: no `run_campaign.py`/`run_generated.py`/`dispatch_campaign.py` under `scripts/research/`; no `def main` in `campaign_runner.py`; only archaeology and swarm-build hits elsewhere). Clearing CREDIT_HALT and refueling would burn ~$15.7 per army cycle (two measured zero-admission precedents) and still never reach this campaign.

**The exact $0 route.** An operator-run one-cycle driver using two already-chartered seams together: the `smoke_one_cycle.py` operator-runs-one-real-cycle pattern ("The OPERATOR runs this ONCE, by hand", `smoke_one_cycle.py:1-14`; `build_loop_config`'s docstring: "The operator smoke passes enabled=True explicitly", `run_loop_cycle.py:1122-1123`) and the `PrebuiltHypothesisAgent` seam the army itself uses ("Feeding an army hypothesis through loop.run_cycle keeps EVERY governance invariant", `quant_runner.py:161-163`; `run_loop_cycle.py:1616-1627` is the exact production pattern). The Hypothesis is rebuilt **verbatim** from the committed 2026-07-17 prereg — `git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md` (verified recoverable; full Params dict including short_delta 0.25 / long_delta 0.1 / target_dte 5 band 3-7 / sample_target 800 / 20-ticker universe / generated: True / book H1, plus the complete mechanism text). Run from the MAIN checkout, repo root:

```
RESEARCH_DISCOVERY_START=2016-07-05 RESEARCH_DISCOVERY_END=2025-02-14 \
RESEARCH_OOS_START=2025-04-21 RESEARCH_OOS_END=2026-04-20 \
PYTHONPATH=src .venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "scripts/research")
from run_loop_cycle import build_loop_config
from optionsr.agents.research.loop import run_cycle
from optionsr.agents.research.quant_runner import PrebuiltHypothesisAgent
from optionsr.agents.research.types import Hypothesis
# params/mechanism VERBATIM from:
#   git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md
hyp = Hypothesis(hypothesis_id="H-d2342ed2-RETEST", sleeve_id="GEN-ivstress-pcs-01",
                 edge_id="GEN-ivstress-pcs-01", mechanism=<prereg mechanism text>,
                 params=<prereg Params dict>)
outcome = run_cycle(build_loop_config(enabled=True, hypothesis_agent=PrebuiltHypothesisAgent(hyp)))
print(outcome.stage, outcome.correlation_id)
PY
```

The window env-override is mandatory: today's auto-derived windows differ (discovery would end 2023-02-15); the recorded retest windows from `data/cemetery_lifts.yaml:56-63` / `retest_queue.md:109-141` were validated to resolve cleanly under `RESEARCH_*` overrides (`windows.py:393-396`, source='env-override', R10 inequalities pass with coverage_end 2026-06-24, horizon 65). Running with `ANTHROPIC_API_KEY` unset guarantees zero API attempts on every non-ADVANCE path.

**Why it is $0.** The hypothesis is prebuilt (no proposer call). The Board fires only on ADVANCE (`loop.py:1101-1104`); with no working key, a raising reviewer records as an errored FAIL → outcome `board_blocked` + a NEEDS-REVIEW file (`board.py:80-92`, `loop.py:1115-1135`) — an honest park, never a fabricated PASS. The memo chain's single literature call degrades to `weak_empty_note()` — "never fabricate: a failed call is a weak prior" (`memo/literature.py:113-122`) — and the memo does not gate the campaign artifact, which is written inside the runner (`campaign_runner.py:723/869`; `_write_memo` contains any exception, `loop.py:653`). Everything else in the cycle is deterministic: EdgeCampaignRunner ("Deterministic edge-campaign engine", `campaign_runner.py:1`), the gate (`loop.py:928-929` → `lib/afml/gates`), falsification audit (in-memory synthetic nulls), replication, all record writers.

**What it produces.** (1) A prereg committed FIRST on main (`loop.py:738-756` git-order discipline); (2) `optionsr_logs/research/artifacts/CAMPAIGN-CAMP-<new cid>.json` with grid block, per-trial series, coverage, PBO; (3) a fresh deterministic gate verdict with **effective n_study = 4** — verified by executing `generated_manifest.family_count_including(..., grid_size=4)` → 4 (raw aggregate 27, LOCK-052 vacation subtracts 27, current grid adds 4; `generated_manifest.py:313-322`, `config/generated_multiplicity.yaml` vacations list); (4) +1 global trial via `scripts/log_trial.py` (only legal writer, `run_loop_cycle.py:562-594`); (5) a NEW generated-manifest row (step 7b, `loop.py:960-966`) — raw monotonic counter 27→31, LOCK-036 guard untouched; (6) an edge report via `write_edge_report` (`loop.py:172`); (7) memos, deterministic at $0. Cemetery/queue hygiene needs NO writes: the lift is consumed by `dead_signal_ids` READING `data/cemetery_lifts.yaml` (`cemetery.py:50-65`), and the queue entry retires by "the re-run campaign's own report" (`retest_queue.py` `_HEADER`). If the fresh gate FAILs on now-covered data, the burial is FINAL (retirement_date 2026-08-xx > `burials_on_or_before: 2026-07-17` → the lift no longer applies).

**Code-change scope + ceremony.** Zero library changes. Either the REPL heredoc above (nothing lands in the repo except the records the cycle itself writes) or a ~20-line committed driver, proposed name `scripts/research/run_retest_campaign.py` (verified absent), doing exactly the heredoc plus (i) the ECONSCR-style worktree guard requiring the main checkout and one `log_activity` disclosure at run start (`run_economics_screen.py:1-22` precedent), and (ii) optionally taking the cycle flock + appending a CYCLES_LEDGER row to mirror `main()`'s tick hygiene. LLM-boundary (LOCK-040 §D6.1) is satisfied: every number is the operator-reproduced, already-preregistered 2026-07-17 record — no LLM sets anything. Ceremony: ordinary PR for the driver (scripts/ is in ordinary scope); disclose the run in `PROGRESS.md` + `MASTER_LOG.md` per carry-forward mechanics. **Two open sub-decisions are flagged in the menu (§4a): running under the standing CREDIT_HALT marker, and whether to also land the memo_submit occupied-set exemption so D3.4 ever becomes executable in-loop.**

**Cost/duration.** LLM $0. Wall clock: the identical 2026-07-17 campaign ran prereg-commit → edge-report in ~8m12s (22:10:40Z → 22:18:52Z, warm mirror; `EDGE_GEN-ivstress-pcs-01_2026-07-17.md`). The local iv_surface cache is purged (verified: `data/cache/orats_lake/historical/SPY/` has no iv_surface subtree — which also closes the stale-dv1-shadowing risk), so first reads go S3-direct via `load_iv`'s built-in fallback and re-mirror (`orats_lake.py:454-484`); population-stated estimate **~10-60 min** (~2,400 iv_surface partitions for 20 tickers × ~119 months, vs ECONSCR's measured 89 partition-reads/s local at 373,631 reads / 4,215 s; not a measurement).

**Safety mutual-exclusion.** The launchd tick refuses at `_credit_halt_reason()` before any client build (`run_loop_cycle.py:1729-1752`) so there is no race with the operator run while CREDIT_HALT stands. `loop.run_cycle`'s own preflight (`controls.py:133-146`) checks enabled/kill/rails — it does NOT read CREDIT_HALT, so the dispatch is not blocked by the marker (see decision (a) for whether that is acceptable to you). `scripts/research/replicate_campaign.py --rerun` was cross-checked (`--help` verified): read-only by construction, writes only a reproducibility report to a scratch `--out-dir` — useful as a pre-flight validator of the sim path, non-compliant as the retest itself.

---

## 2. The dry-guard finding: why ~$31 mined the same coverage event twice (and would again)

**This is designed fail-open behavior, not a timestamp bug.**

The guard compares registry coverage STAMPS, not mtimes: `dry_guard.py:112-148` reads `config/data_coverage.yaml` datasets into `{name: (coverage_start, coverage_end)}`; `coverage_advanced()` (`dry_guard.py:178-192`) is True when any current dataset is absent from the recorded baseline or extends past it. The recorded baseline is the newest **token-bearing, non-HALTED** ledger row — a row counts only if its detail cell has both `coverage_asof=` and `novel_admits=` tokens (`dry_guard.py:231-234`) and its disposition is not in `_NEVER_COMPLETED = {SKIPPED_LOCKED, SKIPPED_DRY, CRASHED, HALTED}` (`dry_guard.py:83`, verified in file).

The causal chain on 2026-08-06:

1. The only token-bearing completed row in the entire ledger is `CYCLES_LEDGER.md:7` — ARMY-20260717T224358Z, `coverage_asof=bars:...,iv_surface:...,strikes:...; novel_admits=3` (verified in file).
2. Today's registry adds three datasets absent from that token: `underlying_features` (stamped 2026-07-24), `cores` and `dailies` (operator-applied 2026-08-06). → `coverage_advanced=True` via the `name not in recorded` branch → RUN.
3. The 17:58 army HALTED (all 3 quants, halts=3, outcomes={}). By design a HALTED army row is written **token-less**: `run_loop_cycle.py:1680` `disposition = "PROMOTED" if promoted else ("HALTED" if halts else "COMPLETED")`; `:1685` `completed = disposition != "HALTED"`; `:1698-1699` write empty tokens when not completed — in-code rationale at `:1681-1683`: "a HALTED army did not complete its research ... (conservative -> the dry streak breaks toward RUN)" (all three lines verified in file).
4. So at 18:27 the baseline was STILL the 2026-07-17 row → identical evaluation → identical RUN → identical $15.79 zero-admission halt. The 18:49 third tick ran again and died mid-army on AnthropicCreditExhaustedError at $45.25 known spend.

**What stops it: nothing short of success or death.** SKIPPED_DRY requires BOTH no-coverage-advance AND `DRY_CYCLES_REQUIRED = 3` (`dry_guard.py:66`, verified) consecutive completed zero-novel cycles whose `coverage_asof` string-equals today's token. From today's state that needs ≥1 non-HALTED army to rebase the fingerprint, then 3 completed zero-novel armies (~$15.7 each) — and an army that deterministically halts (as now) never reaches terminal. The only brakes are the $200/month rail (`RESEARCH_LLM_MONTHLY_CEILING_USD`, `run_loop_cycle.py:1307-1313`) and vendor credit death. No cool-down or attempt-cap knob exists — four-probe complete (no `config/army_cadence.yaml`; `*cadence*` finds only the generative-proposer throttle `generation_cadence.json` and a runbook; `*cooldown*` empty; grep over src/scripts/config only unrelated hits). Tick cadence is launchd `StartInterval 600`.

**Terminology trap for the operator reading the ledger:** ARMY-row "HALTED" means the army's own roll-up (≥1 spawn halted, here all 3 at max_turns/no_mechanism) — a different meaning from the same-worded preflight refusal rows (`run_loop_cycle.py:1777`). Only token presence disambiguates for the guard.

**Mechanism proposals (numbers OPERATOR-SETS; no LLM may set them — LOCK-040 §D6.1):**

- **(A) Stalled-attempt memory.** Write the current fingerprint on EVERY army row including HALTED, under a DISTINCT token (e.g. `coverage_attempt=`) so completed-cycle semantics are untouched; in the coverage-advanced RUN branch (`dry_guard.py:353-361`), count consecutive HALTED attempts at the same current fingerprint since the last completed row and park with a new operator-clearable disposition (e.g. SKIPPED_STALLED) once attempts ≥ **N = OPERATOR-SETS**. Preserves fail-open for transient halts up to the bound; a COMPLETED cycle or further coverage advance resets it. Under (A) with N=2, today's third funded attempt would have parked instead of running.
- **(B) Last-army-row cool-down.** Before RUN, read the newest ARMY-* row timestamp (any disposition) and park (e.g. SKIPPED_COOLDOWN) when now − last_army_ts < **T = OPERATOR-SETS**. Bounds spend RATE regardless of halt cause; simpler but never terminal alone — best combined with (A).

Either lands as an ordinary PR to `dry_guard.py` + the army ledger writer with a measured before/after; the constants belong in config with the other guard knobs, values operator-set.

---

## 3. Turn-budget fact base and where the $45.25 went

**Where the budgets live (all verified in-file):**

| Knob | Value | Where | Nature |
|---|---|---|---|
| Per-quant conversation turns | 16 | `quant_runner.py:73` `_MAX_TURNS = 16` (default at `:194`, loop at `:314`, halt at `:390`) | hardcoded constant — not config, not plist |
| Cycle-wide LLM calls | 120 | `run_loop_cycle.py:1574` `QUANT_ARMY_MAX_LLM_CALLS` | env default |
| Cycle-wide LLM tokens | 1,500,000 | `:1575` `QUANT_ARMY_MAX_LLM_TOKENS` | env default |
| Per-quant tool calls | 48 | `:1606` `QUANT_ARMY_MAX_TOOL_CALLS` | env default |
| Army size | 3 | `:1612` `QUANT_ARMY_N` | env default |
| Production plist | `QUANT_ARMY=1` only | `com.optionsrr.research-cycle.plist.template:48` | no budget overrides |

Binding constraints in practice: `_MAX_TURNS` per quant (3×16 = 48 calls, so the 120-call ceiling is unreachable) and the token ceiling cycle-wide (cycle 1 used 1.407M of 1.5M = 94%). The per-quant 48 TOOL-call ceiling never bound (14-22 used); the observed "48 calls" in cycle 1 is 48 LLM calls, coincidentally equal.

**Spend reconciliation — independently re-verified against `llm_spend_ledger.jsonl` during synthesis, exact to the cent:** 714 rows total; 137 rows calendar_month=2026-08 summing **$45.2547** (matches `CREDIT_HALT_NOTICE.md` known_usd=$45.25). Cycle 174022: 48 entries / $15.6993 (ledger row 15.69932 ✓). Cycle 180858: 47 / $15.7931 (15.793093 ✓). Partial cycle 183752: 42 / $13.7623 (credit death 18:49:13Z). All 137 are role=hypothesis_agent on claude-fable-5 across the nine Aug-6 quants — no other August spend exists. Costs are estimator values; the account died at ~$45 estimated because the vendor credit balance was low, NOT the internal $200 rail (unbreached).

**What the $45.25 bought: 74 memo_submit attempts, 0 acceptances.** Per-quant pattern (scratchpads `optionsr_logs/research/quant_scratchpads/quant-20260806T*/tool_log.jsonl`): 4-8 exploration calls (every quant DID run cemetery_search + retest_queue_check before proposing), then ~2-4 turns of schema trial-and-error (the band-format, missing-field, bad-edge-id, family-enum, and bad-op rejections — re-learned from zero every cycle), then every remaining idea into `moratorium_overlap` fences covering essentially the whole reachable feature surface (skew_30d, term_slope_30_90, atm_iv_30d, iv_fcst_ratio_pctile_1y, hv_5d/10d, volume, system scores). Two structural findings:

- **Below-threshold triggers are inexpressible**: the validator requires op in ['>', '>='], so cheap-vol / flat-skew / inverted-term hypotheses cannot be submitted at all; 5 of 9 quants hit this.
- **The fence is not queryable ex ante**: cemetery_search and retest_queue_check do not surface the alias-canonical column/op occupation map the validator applies, so diligent quants still collided.

Halt census: 16/16/16, 16/16/15 (the 15 an honest no_mechanism — all four of its distinct proposals fenced or inexpressible), 16/11/15 (last two cut by credit death). **Duplicate-work verdict: HEAVY** — cycle 2's H2 quant resubmitted two byte-identical edge_ids from cycle 1 (`GEN-h2-skewrich-pcs-01`, `GEN-h2-rvspike-condor-01`); the dip-buy family was re-proposed in all three cycles into the same rejections; ~$29.6 of the $45.25 re-purchased cycle 1's fence map because quants share no cross-cycle memory. **The binding constraint is not the 16-turn cap**: more turns would most plausibly have produced more fenced proposals, not admissions. The cheap completion path is (a) stating the submission schema up front (~4-6 turns/quant saved, ~30-40% of spend) and (b) exposing the moratorium occupation map at proposal time — both are prompt/tool-surface changes, not budget changes.

---

## 4. DECISION MENU (recommended order)

### (a) Dispatch the GEN-ivstress-pcs-01 retest via the sanctioned route — NOW, before any refuel

- **Needs from you:** (1) a ruling that running the dispatch while the CREDIT_HALT marker stands is acceptable — the marker's letter gates the launchd tick's vendor spend and this dispatch spends nothing (run with ANTHROPIC_API_KEY unset), but it is deliberately not a tick; if you prefer strict-letter compliance, restore minimal credits, delete the marker, and immediately re-create it after the run, or run with the plist unloaded; (2) choose REPL heredoc vs the ~20-line `scripts/research/run_retest_campaign.py` driver (ordinary PR); (3) run it yourself from the main checkout (operator-run is the chartered pattern — smoke_one_cycle precedent); (4) optional pre-flight: `replicate_campaign.py --rerun` against the July artifact to validate the sim path read-only first.
- **Unblocks:** the single re-armed retest in the system; a fresh deterministic verdict on the completed dv3 feature layer; either a FINAL burial (FAIL → lift expires by date semantics) or the project's first gate-survivor path (ADVANCE → parks honestly as board_blocked/NEEDS-REVIEW until credits exist for the Board). Also empirically re-validates the whole campaign path post-dv3 at $0.
- **Risk if skipped:** the re-arm rots — no in-loop path can ever consume it (§1), so waiting on refuel buys nothing; the retest condition's data ages and D3.4 stays a dead letter.

### (b) Approve a dry-guard fix mechanism — BEFORE deleting CREDIT_HALT or refueling

- **Needs from you:** pick mechanism (A), (B), or A+B (§2) and set the numbers (N attempts and/or T cool-down — OPERATOR-SETS); merge the ordinary PR; note the marker deletion itself remains yours alone regardless.
- **Unblocks:** safe refuel — without it, the moment credits exist and the marker is deleted, the very next 600 s tick re-runs the same fingerprint-advance at ~$15.7/army until either a non-HALTED completion or credit death, because the halting cause (fence + schema opacity, §3) is deterministic and untouched.
- **Risk if skipped:** a repeat of today at whatever refuel size you buy: the two zero-admission cycles are precedent that each funded tick burns ~$15.7 for zero information.

### (c) Turn-budget / harness changes — decide, but recognize the budget is not the problem

- **Needs from you:** a ruling on scope. The measured evidence says leave `_MAX_TURNS=16` alone and instead approve: (i) the submission schema stated in the quant prompt up front; (ii) a proposal-time view of the occupied column/op moratorium map (make cemetery_search/retest_queue_check honest about the fence the validator applies); (iii) a ruling on whether below-threshold ops ('<', '<=') should be expressible (this widens the hypothesis space and is a research-surface decision, not a bug fix); (iv) optionally cross-cycle memory of rejected proposals to kill the byte-identical resubmission failure mode. If you do want a turn number changed, it is a one-line constant at `quant_runner.py:73` — value OPERATOR-SETS.
- **Unblocks:** armies that can actually admit hypotheses, which is also the only path to a non-HALTED completion that lets the dry guard ever rebase and park (§2).
- **Risk if skipped:** every future army re-pays the ~$29.6-of-$45.25 duplicate-work tax; combined with (b) unfixed this is the full double-mine failure again.

### (d) Refuel size — set from the measured burn, after (a)-(c)

- **Needs from you:** a credit purchase sized against the measured unit economics: ~$15.7-15.8 per 3-quant army cycle at current defaults (94% of the token ceiling), 137 ledger entries per $45.25. E.g. each $50 of credit ≈ 3 army cycles at today's configuration; the internal rail is separately $200/month. Number OPERATOR-SETS. Note the dispatch in (a) needs NO refuel — sequencing (a) first converts the retest from a spend question into a done fact.
- **Unblocks:** resumption of the autonomous loop (after marker deletion, which is yours alone) with (b)'s bound preventing runaway re-mining and (c)'s fixes making the spend informative.
- **Risk if skipped:** the loop stays parked — acceptable indefinitely for (a), which needs no credits, but the discovery pipeline stays dead and each 600 s tick keeps appending a HALTED-CREDIT ledger row and a daily-rate-limited notification.

### 4a. Flagged open sub-decision (attaches to (a))

Whether to also land the small memo_submit occupied-set exemption so retest re-arms are ever consumable in-loop: without it, LOCK-052 D3.4's "re-runs happen through the retest queue" permanently has no executor and every future re-arm requires an operator dispatch like (a). This is a deliberate governance choice either way — operator-dispatch-only is defensible (retests are rare, high-ceremony events) — but it should be chosen, not defaulted. The `C4_EVIDENCE_PR_DRAFT_2026-08-04.md:315-330` expectation that "the NEXT LOOP CYCLE" consumes the lift was written before this blocker was checked and cannot fire as written.

---

## Appendix: synthesis-time cross-checks performed (all read-only, $0)

- `git cat-file -t f7de4f0` → commit; `git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-6b6a0dc05fcd4eca.md` → full prereg recovered (mechanism + complete Params dict quoted above from the actual blob).
- `replicate_campaign.py --help` → argparse confirms `--rerun`, read-only-by-construction, writes only to `--out-dir`.
- Line-cites re-read in-file: `quant_runner.py:73` (`_MAX_TURNS = 16`), `dry_guard.py:66` (`DRY_CYCLES_REQUIRED = 3`), `dry_guard.py:83` (`_NEVER_COMPLETED` incl. HALTED), `run_loop_cycle.py:1680/1685/1698-1699` (token-less HALTED rows + in-code rationale), `config/data_coverage.yaml:507-512` (`status: closed # CLOSED 2026-08-06`), `data/cemetery_lifts.yaml:42-63` (lift block + retest windows), CREDIT_HALT marker content ("Cleared ONLY by the operator deleting this file ... No code path removes it").
- Spend ledger independently re-summed: 714 total rows, 137 August rows = $45.2547; per-cycle 48/$15.6993, 47/$15.7931, 42/$13.7623; roles={hypothesis_agent}, models={claude-fable-5}. Matches all three cited ledger rows to the cent.
- Absence re-probes: `scripts/research/{run_retest_campaign,run_campaign,dispatch_campaign}.py` all absent; `scripts/research/` full listing contains no campaign CLI.
- Live-state delta vs the investigations: two `CREDIT-*` HALTED-CREDIT rows (18:59:19Z, 19:09:30Z) have now appeared in `CYCLES_LEDGER.md` — the predicted one-row-per-tick credit-halt behavior is confirmed operating.
