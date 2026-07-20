# HANDOFF — 2026-07-10 autonomous-loop build (context-window transition)

**For the next session/window: read this file first, then WORKLOG.md +
GATE_REPORT.md in this directory. Everything below is durable-on-disk truth;
do not trust memory of the prior conversation over these files.**

## THE ONE PENDING ACTION

Waiting on the operator to reply **`proceed GATE 2`** (re-confirmation after
the first arming budget-halted; §7 >50%-overrun rule). When received:

1. Credits: operator CONFIRMED topped up (2026-07-10, end of prior session).
   Optionally re-verify with a 1-token smoke (operator said they were topping up
   console.anthropic.com). A 1-token smoke: see `b1_live_call_transcript.txt`
   for the exact snippet (uses `resolve_anthropic_key` + `resolve_model`).
2. Re-arm ONCE (R6 — this re-arm is the operator-authorized second and final
   arming; never self-re-arm afterwards):
   `bash optionsr_logs/build_2026_07_10/arm_d1_once.sh >> optionsr_logs/build_2026_07_10/d1_cycle_transcript.log 2>&1`
   (run detached / in background; takes 30min–3h; NO supervisor — a restart
   would be a second cycle).
   - Before arming, refresh the window envs in arm_d1_once.sh ONLY if strikes
     coverage moved materially (check `python3 -c` sidecar snippet below);
     current windows: discovery 2023-01-01→2023-12-31, OOS 2024-01-01→2024-07-31.
3. After the cycle: D-2 capture (memos at optionsr_logs/research/memos/,
   prereg, gate verdicts + board votes in the transcript + activity log,
   A1 at optionsr_logs/reports/promotion/<sleeve>/A1.md, quant scratchpads
   at optionsr_logs/research/quant_scratchpads/<quant-id>/ incl. spawn_stamp.json
   + tool_log.jsonl with result_preview).
4. D-3: write FIRST_CYCLE_EVIDENCE.md (paths + sha256 + git SHAs; MUST include
   the survivorship caveat: working window 2022+ = currently-optionable names
   only until O-3 lands).
5. Write COMPLETION_REPORT.md: the six DONE-LINE items, EACH with literal
   embedded machine output (R1) — see "DONE-LINE proof map" below.
6. Append PROGRESS.md session section (stop-hook requires it) + MASTER_LOG.md,
   commit logs to main, STOP (R6).

## DONE-LINE proof map (R1 — embed literal transcripts)

1. anthropic import + live call → `b1_live_call_transcript.txt` (done).
2. 7 sims dispatch + IC vs transcoded lake → CI smoke test
   `tests/agents/research/test_sim_import_smoke.py` (pytest tail) +
   `o15_ic_smoke_transcript.txt` (4 AAPL condors; done).
3. Charter path resolves → live exec proof in PR #206 body; re-run:
   `PYTHONPATH=src .venv/bin/python -c "import importlib.util as iu; spec=iu.spec_from_file_location('r','scripts/research/run_loop_cycle.py'); m=iu.module_from_spec(spec); spec.loader.exec_module(m); print(m._CHARTER_PATH, m._CHARTER_PATH.exists())"`
   + `grep -rn "docs/zero_dte" scripts/research/ src/optionsr/agents/research/` (0 hits).
4. ORATS 2022→2026 transcoded + predicate universe → sidecar count snippet
   below + `optionsr_logs/research/liquid_universe.json` (1,246 tickers) +
   PR #210/#214 evidence; NonChainTickerError tests in
   `tests/data/test_orats_lake_universe.py`.
5. Quant Runner N=3 + memo chain + Fable-5 Board → PR #211/#208/#207 test
   tails + the cycle transcript (needs the re-armed cycle for the live proof).
6. ONE zero-seed cycle end-to-end → the re-armed cycle transcript +
   FIRST_CYCLE_EVIDENCE.md (pending the re-arm).

## RUNNING DAEMONS (detached, survive session end)

- **O-2 strikes 2022-01→2026-07**: supervised (`SUP_NAME=o2_supervisor`),
  log `o2_transcode.log`. Progress check:
  `python3 -c "import json,pathlib; d=sorted(json.loads(p.read_text())['month'] for p in pathlib.Path('data/cache/orats_transcode_staging').glob('*/sidecar.json') if json.loads(p.read_text()).get('complete')); print(len(d), d[0], '->', d[-1])"`
- **O-3 strikes 2007→2021**: chain-waiter (`SUP_NAME=o3_waiter`) launches it
  automatically when O-2's "done. final budget" appears (serialized because
  both merge the universe manifest). Log `o3_transcode.log`. Forbid-window
  guard active (cannot write 2022+).
- **Bars deep 2016-06-20→2021-12-31**: supervised (`SUP_NAME=bars_deep`),
  log `bars_deep_backfill.log`.
- Idempotent relaunchers (safe anytime): `launch_o2_o1b.sh`,
  `launch_deep_backfills.sh` (both in this directory). All jobs resume from
  sidecars / year done-markers; kills lose nothing.
- Runner worktree: `/Users/charleslyding/Documents/Projects/optionsrr-runner`
  (detached checkout; `git -C ... checkout $(git rev-parse origin/main)` to
  update before long runs so main-checkout branch switches can't break them).

## COMPLETED THIS SESSION (all merged, PRs #198–#215)

See GATE_REPORT.md table + WORKLOG.md. Highlights: research loop un-rotted
(B-2/B-2b), SMV strikes transcoder with R3/R4 rails (+3 live fixes: sidecar
scope, truncated-mirror days_failed, OPRA-root re-keying), five-file charters,
memo chain wired, Board labels, A1 generator, Quant Army + six-tool harness
(allowlist enforced, budgets, redaction), R5 leg-liquidity gate + realism spec,
predicate universe (1,246 liquid names), bars lake rebuilt 2022→2026 (50,435
partitions, verified live), token-efficiency fixes after the first arming
halted (prompt caching, weighted budget, trimmed tools, auditable rejections).

## GOTCHAS / STANDING FACTS

- LOCK-048 RATIFIED + hand-committed by the operator (b11201e, 2026-07-10;
  manifest hash appended). GATE 1 fully closed. `quants/hermes/charter.yaml`
  still uncreated (operator tool scripts/new_quant.sh).
- ~80 truncated SMV mirror days (2022–2026) are recorded as `days_failed` in
  month sidecars; they heal automatically on a transcode resume after the
  operator re-mirrors those days from ORATS.
- Never re-stage months with pre-OPRA-fix staging (all such staging purged;
  current staging is all post-fix). Legacy 22-ETF strikes partitions are
  listed and skipped by the transcoder (never overwritten).
- Commits: `git -c commit.gpgSign=false commit`; NO Co-Authored-By/Generated
  footers. Python: `PYTHONPATH=src ~/.local/bin/uv run --no-sync python`.
  Log-artifact commits go direct to main; code via PR + squash-merge (checks
  need up-to-date branches; use `gh pr update-branch` then merge).
- The stop hook requires a PROGRESS.md append every session.
- LLM ceilings: 120 calls / 1.5M weighted tokens per cycle
  (QUANT_ARMY_MAX_LLM_CALLS/_TOKENS envs); revised projection 350–700k.

---

## RESOLVED (2026-07-10 ~12:45 EDT, fresh session)

`proceed GATE 2` was received and executed: the second-and-final arming ran
12:27:58→12:40:57 EDT (rc=0). Outcome: 1 admitted hypothesis
(H-42dc821f / GEN-h3-elevated-iv-downdrift-pdv, H3) → prereg → campaign
CAMP-54e484f5a8b54505 → BLOCKED-ON-DATA (single-name cores not in the lake) →
discovery_inbox. Budget 42 calls / 786k tokens. See FIRST_CYCLE_EVIDENCE.md +
COMPLETION_REPORT.md (this directory). Loop DISARMED (R6). The ONE PENDING
ACTION above is closed; daemons continue; next data seam = single-name
cores/summaries transcode (would unblock the admitted hypothesis verbatim).

---

# SESSION-3 HANDOFF (2026-07-10 ~15:10 EDT) — RESEARCH_COMPLETE directive APPROVED

**Bootstrap for the fresh session:**
`Read optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md (the APPROVED binding
directive) and this HANDOFF section, then begin P0. Do the CLAUDE.md
session-start reads first.`

## What was approved
The operator approved `optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md` v2
(red-team-hardened, 24 findings folded; findings JSON at
`build_2026_07_10/plan_redteam_findings.json`). Sequence: P0 foundations →
P1 data+audit (P1.5 institutional AFML audit gates GATE 4) → P2 station-⑤
bridge → P3 standing loop → GATE 5 (operator squash-merge = research side
DONE). Rails R1–R11 binding. Universe = 8,008 chain-bearing strikes-lake
tickers; bucket-only data (R8: no vendor endpoints on the research path).

## Operator items outstanding (from the approved plan)
1. Merge **PR #216** (promotion hold; checks green) — P0.2.
2. Hand-commit `_staging/LOCK-048_amendment_001_DRAFT_cores_summaries_universe.md`
   (v3) + later the P2.1-staged LOCK-030_amendment_001 → `proceed GATE 3`.
3. Branch-protection enablement on main (P2.1 will hand you exact settings).
4. Mirror top-up cadence (strikes mirror edge 2026-06-24) + re-mirror the 80
   truncated 2022–2026 strike zips (list: BUCKET_STUDY.md §3).
5. `proceed GATE 4 <cadence>` after the P1.5 audit PASS.

## Live state at handoff
- **O-3 deep strikes transcode RUNNING** (supervisor `o3_supervisor`, runs
  from the RUNNER checkout /Users/charleslyding/Documents/Projects/optionsrr-runner
  — MUST `git -C ... checkout $(git rev-parse origin/main)` before any bounce,
  per P1.2 protocol). Status ~15:00: publishing thin months around 2021
  (~4,500–4,700 tickers on the few modern-header days); 3,625+ days recorded
  failed on the 37-col vintage header — O-3b (P1.2) heals them via sidecar
  retry. Log: `build_2026_07_10/o3_transcode.log`.
- **bars_deep STOPPED** (operator no-vendor-S3 order, 13:42:34; resume-safe).
  Raw 2020/2021 day files ARE on the bucket (`massive/us_stocks_sip/`,
  gap-free 2016-07-05→2026-07-02); P1.1 repoints the driver to the own-bucket
  mirror and finishes by-ticker 2020 (from ticker FENC) + 2021 + markers.
- **O-2 COMPLETE** (55/55 months; final budget 347,858 req / 79.5 GB).
- **PR #216 OPEN** (promotion hold), checks green, operator merge pending —
  the classifier correctly blocks the agent from merging its own PR.
- **Research loop DISARMED** (R6 of FINAL_BUILD closed; standing cadence is
  GATE 4 of the new plan). First-cycle artifacts + COMPLETION_REPORT.md +
  FIRST_CYCLE_EVIDENCE.md all committed earlier today.
- Tasks #26/#27/#28 in the tracker == plan units P2.1 / P1.1 / P1.2.

## Key file map for the fresh session
- Binding directive: `optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md`
- Predecessor (completed): `optionsr_logs/CLAUDE_CODE_FINAL_BUILD.md`
- Bucket ground truth: `build_2026_07_10/BUCKET_STUDY.md`
- GATE 3 data plan detail: `build_2026_07_10/GATE3_CORES_SUMMARIES_PLAN.md` (v3 section)
- Staged amendment: `decisions/_staging/LOCK-048_amendment_001_DRAFT_cores_summaries_universe.md` (v3)
- Red-team findings: `build_2026_07_10/plan_redteam_findings.json`
- Gotchas that still bite: commits `git -c commit.gpgSign=false`, no AI
  trailers; `*.log` gitignored; `optionsr_logs/research/**` + `reports/` +
  `discovery_inbox.md` are local-only via `.git/info/exclude`; stop-hook
  requires a PROGRESS.md append every session; ORATS datav2 403 is EXPECTED
  (no live API — doctrine); `orats` CLI exists but is retired from the
  research path (R8).

---

# SESSION-4 HANDOFF (2026-07-12 ~03:45 EDT) — P0 CLOSED, P1 nearly done

**Bootstrap for the fresh session:**
`Read optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md (the binding directive)
and this HANDOFF §SESSION-4, then continue P1. Do the CLAUDE.md session-start
reads first.`

## Plan position (RESEARCH_COMPLETE sequence)

- **P0: CLOSED.** All merged (#216 hold, #217 P0.4 fail-LOUD/ETF retirement,
  #218 charter re-etch = SYSTEM_UNIVERSE_POLICY_AMENDMENT ratified, ledger
  row d174a9d). GATE 3 **part (a)** ratified by operator hand-commit
  (`ae49d36`, LOCK-048_amendment_001; status header fixed RATIFIED in #221).
  Part (b) = LOCK-030_amendment_001, staged WITH P2.1 (not built yet).
- **P1.1: COMPLETE + evidence** (RESEARCH_COMPLETE_EVIDENCE.md §P1.1):
  markers 2016-2025 all present, per-year counts continuous, FENC/ZTS heal
  proven. Bars pipeline is own-mirror only (#219).
- **P1.2/O-3b: COMPLETE** (rc=0, 1.39M req/182.7GB): SMV_HEADER_V1 (#220)
  healed the 3,629 vintage-header days 2007→mid-2021. Residual: **35 months /
  83 truncated-zip days** — heal automatically on any transcode re-run AFTER
  the operator re-mirrors them (BUCKET_STUDY §3 list; month gate now
  auto-reopens failure months, so no special flags).
- **P1.3: code MERGED (#221 + #222 criteria-v2), derivation v1 RUNNING**
  (`SUP_NAME=p13_iv_surface`, log p13_iv_surface_derive.log): working window
  2022-01→2026-07, was 4,700/12,252 tickers. Overnight rc=1 crashes =
  transient DNS during Mac sleep; the supervisor (20 attempts, 5 used)
  relaunches and done-records resume; a `caffeinate -i -w <pid>` is now
  attached. If attempts exhaust: relaunch the same command block from
  PROGRESS/this file — fully idempotent.
- **P1.4 / P1.5: NOT STARTED** (next work). P2/P3 not started.

## Next actions, in order

1. **When v1 derivation completes (rc=0):** append P1.3 evidence (coverage
   counts from `orats/_manifests/iv_surface_universe.parquet` + validation
   JSON + sha256) to RESEARCH_COMPLETE_EVIDENCE.md; stamp the coverage window
   in config/data_coverage.yaml via a small PR; run the C-4 dry probe (an
   `iv_surface.atm_iv_30d` spec passes `_blocked_reason` — NO cycle re-arm).
2. **Deep-window derivation v2** (2007-01→2021-12, `--derivation-version 2`):
   ONLY after v1 exits (both merge the iv_surface universe manifest —
   single-writer). Same launcher pattern, budget ×3. This matures every
   iv_pctile_1y baseline (the criteria-v2 revision note).
3. **P1.4:** coverage registry (real windows into config/data_coverage.yaml)
   + ALIAS registry (`cores.atm_iv_30d ≡ iv_surface.atm_iv_30d` + 60/90d
   twins) wherever cemetery/dedup key on (dataset, column, op) — grep
   `cemetery` + `dedup` in agents/research for the key sites.
4. **P1.5:** extend scripts/audit_research_lake.py into the six-dimension
   audit harness (directive P1.5 spec) — NOTE: it has a broken strategy_005
   import (pre-existing); the archaeologized module is at
   optionsr_logs/archaeology/strategy_005/. Audit PASS gates GATE 4.
5. **P2.1** (bridge; stages LOCK-030_amendment_001 = GATE 3 part b), then
   P2.2-2.5, P3 rails, GATE 4.

## Session-4 gotchas (new; all learned the hard way)

- **Worktrees lack data/cache/** (gitignored) — validation/derivation runs
  only from the main checkout. Agent-built code: run its data-touching
  checks yourself from main.
- The ruff PostToolUse hook STRIPS imports added before their usages —
  add usages first, or re-add the import after.
- Piped pytest (`| tail`) swallows exit codes in && chains — check
  explicitly.
- Stacked PRs: only pytest runs vs a non-main base; after the base
  squash-merges, `gh pr edit --base main` + resolve conflicts locally with
  `git merge origin/main -X ours` ONLY when the branch is a verified content
  superset (`git diff origin/main..HEAD --name-only` must show exactly your
  changeset).
- lock-ledger-disk-sync requires a MASTER_PLAN_v2.md §6 row per LOCK file;
  lock-ratification-completeness rejects bare-`DRAFT` Status headers on
  manifested decisions files — hand-committed amendments need their status
  line updated (ride the next PR + manifest re-pin, LOCK-046 precedent).
- trial manifest **N = 16**; log_trial's ancestry guard now tolerates
  evidence-ref-durable commits; origin/research-evidence carries a lineage
  JOIN commit; evidence-push failures WARN loudly now.
- Pre-existing main failures (NOT ours): test_lake_conventions SMH live test
  + tests/data/test_lake_audit.py collection (strategy_005 archaeology).
- Amendment status headers, schema bible (`scripts/audit/build_schema_bible.py`
  — run it IN the branch that changes schemas.py), and the iv_surface
  validation gate all bit us once each; they are all green now.

## Operator standing items

1. Re-mirror the **83 truncated strike-day zips** (was ~80; list in
   BUCKET_STUDY §3 + live truth in the month sidecars) — they heal on the
   next transcode run automatically.
2. Strikes mirror top-up cadence (edge still 2026-06-24; the no-new-data
   guard will SKIP loop ticks until fresh OOS data lands).
3. GATE 3 part (b) hand-commit when P2.1 stages LOCK-030_amendment_001.
4. `proceed GATE 4 <cadence>` after the P1.5 audit PASS + P3.3 + P2.1 merged
   + branch protection enabled.

---

# SESSION-5 HANDOFF (2026-07-13) — P1 CLOSED (pending 2 merges), P2.1 WIP, CREDIT LIMIT → transition to Sakana Fugu

**Bootstrap for the next session (any harness):**
`Read optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md (the binding directive)
and this HANDOFF §SESSION-5, then continue P2.1. Do the CLAUDE.md
session-start reads first.`

## Why this handoff exists
The Anthropic monthly spend limit tripped 2026-07-13 ~00:0x EDT, killing the
four P2.1 build agents mid-task. All state is durable on disk/origin; the
operator continues on Sakana Fugu.

## Plan position
- **P0, P1.1, P1.2, P1.3, P1.4: DONE.** P1.4 merged as #223 (alias registry
  cores.atm_iv_* ≡ iv_surface.atm_iv_* at the two generated_hypothesis choke
  points + serialized registry append + coverage stamps + K49 debt row).
  P1.3 v1 evidence in RESEARCH_COMPLETE_EVIDENCE.md §P1.3 (17b3bd9); C-4 dry
  probe PASSED (_blocked_reason -> None, NO cycle armed).
- **MERGED 2026-07-13:** PR #225 (P1.5 six-dimension
  audit harness, 24 review findings remediated, 121 new tests; supersedes
  auto-closed #224) and PR #226 (iv_surface v1 coverage stamp 2022-01-03 ->
  2026-06-24). Merge #225 then #226 (order irrelevant — disjoint files).
- **P1.5 live run: NOT YET RUN** — run after v2 derivation lands + #225
  merges: `PYTHONPATH=src python scripts/audit_research_lake.py` (full run,
  exit 0 required; exit 2 = PASS-WITH-SKIPS ≠ GATE 4). PASS gates GATE 4.
- **P2.1: WIP, UNVERIFIED** — branch `p2.1-operator-approval-bridge` (pushed).
  COMPLETE: src/optionsr/agents/research/promotion_manifest.py (pinned
  contract), decisions/_staging/LOCK-030_amendment_001_DRAFT_*.md (GATE 3
  part b), P21_BUILD_AGENT_SPECS.js (this dir — the full 4-agent build spec).
  PARTIAL (agents died; verify-or-redo each): promote.py --from-merged-manifest,
  promotion_bridge.py, run_loop_cycle.py R6' removal + bridge wiring,
  promo_branch_guard.yml + scripts/ci/, some tests. MISSING:
  test_promotion_bridge.py, test_promotion_manifest_parity.py,
  docs/architecture/promotion_flow.md. Next: re-run/finish the four specs,
  full pytest, adversarial review, PR to main.

## RUNNING DAEMON (local — no LLM credits involved; survives everything)
- **iv_surface v2 DEEP derivation** (2007-01→2021-12, --derivation-version 2,
  budget 4.5M req / 90 GB): supervisor `SUP_NAME=p13b_iv_surface_v2`
  (pid at launch 44553, python 44558, caffeinate attached), log
  `p13b_iv_surface_v2_derive.log`. Validation gate re-ran at launch: PASSED
  (soft warning atm_support_low_rate 0.558 < 0.6 hard-fail). Progress is SLOW
  on vintage months (~500/12,252 after 8h) — days, not hours. Resume-safe
  (done-records); relaunch block = same pattern as v1 (PROGRESS/this file).
  When it completes (rc=0): append v2 evidence + re-stamp
  config/data_coverage.yaml coverage_start (2007-01-03), commit the
  regenerated iv_surface_validation.json (currently uncommitted-modified in
  the tree — belongs to the v2 evidence commit), then run the FULL P1.5 audit.

## Operator items (in order)
1. ~~Squash-merge PR #225, then #226~~ DONE 2026-07-13 (8a32010, 2194ee4).
2. ~~LOCK-030_amendment_001 hand-commit~~ DONE 2026-07-13 (5515207, on
   explicit operator instruction; PR #227 merged e4c89fe; promo_branch_guard
   added as 9th required check in ruleset 16496621). GATE 3 fully closed.
3. Re-mirror the 83 truncated strike-day zips (config/truncated_strike_days.txt
   is now the committed disclosure — the P1.5 audit reconciles against it, so
   re-stamp that file in the same PR that heals them).
4. Strikes mirror top-up (edge 2026-06-24), then `proceed GATE 4 <cadence>`
   after: P1.5 audit PASS + P3.3 monthly rail + P2.1 merged + branch
   protection verified (docs/architecture/promotion_flow.md will carry the
   exact settings once written).

## Session-5 gotchas (new)
- gh auto-closes a stacked PR when its base branch is deleted by squash-merge
  (#224 -> reopened as #225 from the same branch; reopen is impossible).
- The permission classifier blocks the agent merging its own PR; the operator
  either merges themselves or explicitly instructs the agent in-session.
- claude-mem checkpoint CLI is gone (CLAUDE.md fixed, 3fb6397).
- iv_surface_validation.json gets REGENERATED by every derivation launch —
  never sweep it into an unrelated PR; it rides the matching evidence commit.

## Harness-portability note (added after transition verification, 2026-07-13)

The repo doctrine (CLAUDE.md, LOCKs, four-probe protocol) is harness-agnostic,
but FOUR pieces of enforcement are Claude-Code-specific and will NOT fire in
another harness — the successor must self-enforce them:
1. **`.claude/hooks` do not apply**: no auto-`ruff` after edits (run
   `.venv/bin/ruff check` + `ruff format` manually before every commit), no
   Stop-hook forcing the PROGRESS.md session append (do it by discipline), no
   ship-rule prompt guard.
2. **claude-mem does not capture non-Claude sessions** — by design OK: the
   durable-on-disk truth (HANDOFF/PROGRESS/MASTER_LOG/evidence files) is the
   only state that matters across sessions.
3. **`P21_BUILD_AGENT_SPECS.js` is a Claude Workflow script — do NOT try to
   execute it.** Read it as FOUR self-contained build-prompt specs (the
   `agent(...)` string literals labelled A/B/C/D) plus the shared `contract`
   preamble; implement them in whatever way the successor harness works.
4. Still-active regardless of harness: the git pre-commit write_scope hook,
   every GitHub Actions check, gh auth (operator keyring), AWS `optionsrr`
   profile, and `~/.optionsrr/.env` secrets (never echo).

Unrelated standing PR #166 (bars-lake write parallelization) predates this
plan and is NOT part of the P1/P2 sequence — leave it to the operator.

---

# SESSION-6 HANDOFF (2026-07-13) — P2.2 merged; P2.3 is the next unit

**Bootstrap:** read CLAUDE.md session-start items 1-7, then
CLAUDE_CODE_RESEARCH_COMPLETE.md, then THIS section (§SESSION-5's
harness-portability note still applies to non-Claude harnesses).

## Position
P0 ✓ · P1 ✓ (two event-driven items pending below) · P2.1 ✓ (#227, e4c89fe;
LOCK-030_amendment_001 RATIFIED 5515207 — GATE 3 FULLY CLOSED; promo_branch_guard
is the 9th required check in ruleset 16496621) · P2.2 ✓ (#228, 2f0617b —
complete §3.7 A1 memo). Working tree: the ONLY intentional local modification
is optionsr_logs/build_2026_07_10/iv_surface_validation.json (rides the v2
evidence commit — never stage it into a PR).

## NEXT UNIT — P2.3 (one PR, operator merges)
1. Fix the query_lake inventory serialization bug: quants currently receive
   `repr(Inventory)[:150]` (grep quant_tools/query_lake for the seam).
2. Generalize the SPY-only column sampler to representative-ticker-per-dataset.
3. Rebuild optionsr_logs/research/column_stats.json — reads the lake: LOCAL
   mirror first (data/cache/orats_lake, data/cache/massive_bars), minimal S3.
   iv_surface now has real v1 data (2022-01→2026-06): its stats populate for
   the FIRST time (previously an empty dict — quants could not see the new
   trigger vocabulary).
4. ruff + affected tests + PROGRESS.md append + PR. Stop at the PR.

## Then, in order
P2.4 (scripts/research/watch_cycle.sh) → P2.5 (window/embargo auto-derivation
from the coverage registry, code-checked R9/R10 inequalities, t+1 shift,
fail-LOUD) → P3.3 + P3.5 (MUST merge before any arming) → P3 rest. NEVER arm:
GATE 4 needs the P1.5 audit PASS + operator's explicit `proceed GATE 4`.

## Event-driven (either session type handles it when it fires)
When the p13b_iv_surface_v2 deep derivation (supervisor SUP_NAME=p13b_iv_surface_v2,
log optionsr_logs/build_2026_07_10/p13b_iv_surface_v2_derive.log) exits rc=0:
v2 evidence append to RESEARCH_COMPLETE_EVIDENCE.md + re-stamp
config/data_coverage.yaml iv_surface coverage_start to 2007-01-03 + commit the
regenerated iv_surface_validation.json, THEN run the FULL P1.5 audit:
`PYTHONPATH=src python scripts/audit_research_lake.py` — exit 0 (not 2) is the
GATE 4 prerequisite. Do not disturb the running derivation.

---

# SESSION-7 HANDOFF (2026-07-13) — P2 COMPLETE; the full remaining plan to GATE 5

**Bootstrap for any fresh session:** CLAUDE.md session-start reads (items 1-7)
→ optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md → THIS section. §SESSION-5's
harness-portability note applies to non-Claude harnesses (manual ruff,
PROGRESS.md by discipline, P21_BUILD_AGENT_SPECS.js is a read-only spec).

## Position
P0 ✓ · P1 ✓ (two event-driven items below) · **P2 ✓ COMPLETE**: P2.1 #227,
P2.2 #228, P2.3 #229, P2.4 #230, P2.5 #231 all squash-merged; GATE 3 fully
closed (LOCK-048 am-001 + LOCK-030 am-001 both RATIFIED); promo_branch_guard
is the 9th required check in ruleset 16496621. Working tree: the ONLY
intentional local modification is
optionsr_logs/build_2026_07_10/iv_surface_validation.json (never stage it —
it rides the v2 evidence commit).

## BUILD QUEUE (Fugu; one PR per unit, stop at each PR)
1. ~~P3.3~~ **DONE 2026-07-13 (#232 merged)** — monthly budget rail shipped:
   llm_spend_ledger.jsonl per-turn accounting on every LLM path, $300
   calendar-month ceiling (RESEARCH_LLM_MONTHLY_CEILING_USD override),
   refuse-to-arm on breach/malformed-ledger/unknown-pricing. Original spec
   (historical): **P3.3 — monthly budget rail (MUST merge before any arming):** durable
   spend ledger optionsr_logs/research/llm_spend_ledger.jsonl appended per
   LLM TURN (crashed cycles still count — the dominant historical failure
   mode); monthly ceiling check at cycle preflight (default $300-equivalent);
   breach -> refuse to arm + operator notice; month boundary = calendar
   month; the ledger NEVER resets (rolling sums).
2. ~~P3.5~~ **DONE 2026-07-13 (#233 merged)** — crash recovery: stale dead-pid CYCLE.lock cleanup, live-lock SKIPPED_LOCKED, staged-prereg unstage, orphan promo/* deletion (only when gh confirms no PR), all ledger-logged. Original spec: **P3.5 — crash recovery (MUST merge before any arming):** cycle preflight
   cleans orphan state from a dead prior tick — stale flock with dead pid,
   staged-but-uncommitted prereg entries, orphan promo/* branches without
   PRs — logging each cleanup to the cycle ledger.
3. ~~P3.2~~ **DONE 2026-07-13 (#234 merged)** — 8-column CYCLES_LEDGER.md (ts/cid/admits/halts/budget/disposition/event/detail), one row per tick incl. SKIPPED/SKIPPED_LOCKED/CRASHED/army-summary paths, mirrored post-append. WATCH-ITEM: the ledger is TRACKED and runtime-appended — the standing loop will keep the working tree dirty by design; log_trial/prereg commits are pathspec-scoped so no contamination (verified), but revisit at GATE 4 whether the ledger should move to gitignored+mirrored like the activity log. Original spec: **P3.2 — cycle ledger:** every tick appends one row (cid, admits, halts,
   budget, disposition incl. SKIPPED/CRASHED) to
   optionsr_logs/research/CYCLES_LEDGER.md; artifacts auto-mirror post-cycle.
4. ~~P3.4~~ **DONE 2026-07-13 (#235 merged, ac4d537)** — blocked-on-data
   edges park as blocked_provisional_data and re-enter on recorded coverage
   (fail-closed window_covered); GEN-h3 class re-enters via fresh iv_surface
   proposal (alias-canonical dedup holds), disclosed in the PR body.
   AUDIT NOTE: #236 (7518909) is a TREE-IDENTICAL no-op duplicate squash of
   #235 — the Claude watcher and the Fugu session both held merge-on-green
   for the same branch. File state correct; one redundant commit. PROTOCOL:
   exactly ONE actor holds the merge seam per PR from now on.
   **THE BUILD QUEUE IS NOW EMPTY.** Original spec: **P3.4 — retest re-entry:** parked FAIL-PROVISIONAL / blocked-on-data
   hypotheses re-enter when their recorded coverage lands (window_covered +
   the P1.4 alias registry); multiplicity through the LOCK-035 family counts.
5. **P3.1 — arming: DO NOT EXECUTE without the operator's literal
   `proceed GATE 4 <cadence>`.** When (and only when) received: launchd plist
   ONLY (cron forbidden), wrapped in caffeinate -i, cycle flock (R11),
   ENABLED flag + KILL file honored per LLM turn, promotion held (R6'),
   no-new-data guard (coverage not advanced since last as-of -> tick logs
   SKIPPED and exits).

## EVENT-DRIVEN (whichever session is live when it fires)
When p13b_iv_surface_v2 exits rc=0 (log p13b_iv_surface_v2_derive.log; ~4,300/
12,252 at 2026-07-13 12:30, ETA ~1 day if the Mac stays awake): (a) append v2
evidence (manifest counts by derivation_version + budget line + sha256) to
RESEARCH_COMPLETE_EVIDENCE.md; (b) re-stamp config/data_coverage.yaml
iv_surface coverage_start -> "2007-01-03" (small PR); (c) commit the
regenerated iv_surface_validation.json with the evidence; (d) run the FULL
P1.5 audit: `PYTHONPATH=src python scripts/audit_research_lake.py` — **exit 0
required** (2 = PASS-WITH-SKIPS does NOT satisfy GATE 4); commit the
DATA_AUDIT_703_<date>/ artifacts; failures become repair items, fix + re-run.

## GATE 4 checklist (operator hard stop)
P1.5 audit PASS (exit 0) ✧ P3.3 merged ✧ P3.5 merged ✧ P2.1 bridge merged ✓ ✧
branch protection verified ✓ (ruleset 16496621, 9 checks). THEN the operator
replies `proceed GATE 4 <cadence>` (recommend daily) and P3.1 arms.

## GATE 5 / P4 (the finish line)
The armed loop produces a survivor -> the bridge opens promo/<key> with the
complete memo packet -> operator squash-merges via the GitHub WEB UI (the
web-flow signature is the operator-identity artifact; verify with
`git log --show-signature`) -> operator runs
`PYTHONPATH=src python scripts/promote.py --slot current_paper
--from-merged-manifest <key>` -> registry commit rides its own PR ->
`current_paper` updated. That merge = the research side DONE
(RESEARCH_COMPLETE DONE-LINE 6). Reject path: close the promo PR with a
comment; the loop routes it to the retest queue next cycle.

## Operator self-serve merge protocol (no Claude session needed)
For each Fugu PR: `gh pr checks <N>` (all pass) + `gh pr diff <N> --name-only`
(scope sanity: no models/registry.yaml, no decisions/**, no gates.py) ->
`gh pr merge <N> --repo CharlesC63/optionsrr --squash --delete-branch`.
GOTCHA (learned on #230/#231): two open PRs that both append PROGRESS.md /
MASTER_LOG.md conflict after the first merges — resolve by merging origin/main
into the second branch keeping BOTH sides of each conflict hunk (append-only
files), push, wait for checks, merge.

## Operator standing items
1. Re-mirror the 83 truncated strike-day zips; re-stamp
   config/truncated_strike_days.txt in the SAME PR that heals them (the P1.5
   d1 check reconciles live sidecars against that file — drift fails).
2. Strikes mirror top-up (edge 2026-06-24) — the no-new-data guard SKIPs
   loop ticks until fresh OOS data lands.
3. `proceed GATE 4 <cadence>` when the checklist above is green.

## v2 derivation failure recovery (completeness patch, 2026-07-13)
The p13b supervisor retries 20 attempts (rc=1 transients); rc=2/3 = budget
HALT (STOP — operator re-confirmation per LOCK-048 am-001 §7). If attempts
exhaust or the process is gone with no `done. totals=` line, relaunch is
IDEMPOTENT (done-records resume; nothing is lost). The literal block:

```bash
nohup bash -c 'set -a; source ~/.optionsrr/.env; set +a
export AWS_MAX_ATTEMPTS=10 AWS_RETRY_MODE=adaptive SUP_NAME=p13b_iv_surface_v2
for i in $(seq 1 20); do
  cd /Users/charleslyding/Documents/Projects/optionsrr
  PYTHONPATH=/Users/charleslyding/Documents/Projects/optionsrr-runner/src \
    /Users/charleslyding/Documents/Projects/optionsrr/.venv/bin/python \
    /Users/charleslyding/Documents/Projects/optionsrr-runner/scripts/ingest/derive_iv_surface.py \
    --start-month 2007-01 --end-month 2021-12 --derivation-version 2 \
    --budget-requests 4500000 --budget-gb 90 \
    >> /Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/build_2026_07_10/p13b_iv_surface_v2_derive.log 2>&1
  rc=$?
  echo "$(date "+%F %T") p13b_iv_surface_v2: attempt $i exited rc=$rc" >> /Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/build_2026_07_10/p13b_iv_surface_v2_derive.log
  [ $rc -eq 0 ] && break; [ $rc -eq 2 ] && break; [ $rc -eq 3 ] && break
  sleep 60
done' > /dev/null 2>&1 &
caffeinate -i -w $! > /dev/null 2>&1 &
```

Single-writer rule: never run two derivations concurrently (both merge the
iv_surface universe manifest). Check `ps aux | grep derive_iv_surface` first.

---

# SESSION-8 HANDOFF (2026-07-15) — v2 DONE, build queue EMPTY, full audit IN FLIGHT

**Bootstrap:** CLAUDE.md session-start reads → CLAUDE_CODE_RESEARCH_COMPLETE.md
→ THIS section (§SESSION-7 for the GATE 4/5 runbooks + merge protocol;
§SESSION-5 for harness portability).

## Position
- **BUILD QUEUE EMPTY.** P0 ✓ P1 ✓ P2 ✓ P3.2/P3.3/P3.4/P3.5 ✓ (PRs #216-#235;
  #236 = tree-identical no-op duplicate of #235, documented).
- **v2 deep derivation COMPLETE 2026-07-14** (evidence on main `fac811c`):
  716,149 ticker-months 2007-01→2021-12; manifest 1,029,518 rows / 12,252
  tickers, sha256 a724c4f9…; full iv_surface window 2007-01→2026-06; every
  iv_pctile_1y baseline mature. Disposition disclosed in the evidence: python
  hung in interpreter shutdown after `done.` and was terminated
  post-verification (no rc line; `done. totals=` + S3 manifest read are the
  completion artifacts). The old "iv_surface_validation.json intentionally
  uncommitted" constraint is OBSOLETE — the file matches HEAD; tree clean.
- **PR #237** (iv_surface coverage_start → 2007-01-03 re-stamp): open with a
  merge-on-green watcher in the prior Claude session. IF you find it still
  OPEN: verify checks + squash-merge per the §SESSION-7 self-serve protocol
  (ONE merge actor only).
- **FULL P1.5 AUDIT RUNNING** (launched 2026-07-15, detached; log
  `optionsr_logs/build_2026_07_10/p15_full_audit.log`, ends with a
  `p15_full_audit: exited rc=` line; artifacts →
  `optionsr_logs/audits/DATA_AUDIT_703_2026-07-15/`).
  - **rc=0 (PASS)** → commit the DATA_AUDIT_703 artifacts to main as evidence
    + append a DONE-LINE-2 section to RESEARCH_COMPLETE_EVIDENCE.md. GATE 4
    prerequisites are then ALL green (audit PASS + P3.3 + P3.5 + P2.1 +
    ruleset) — report to the operator that `proceed GATE 4 <cadence>` is the
    only remaining word.
  - **rc=2 (PASS-WITH-SKIPS)** → read verdicts.json: which checks SKIPPED and
    why; fix the seam (not the check) and re-run. Not GATE-4-satisfying.
  - **rc=1 (FAIL)** → failures are repair items: read report.md +
    exceptions.parquet, fix data/seams, re-run. Known candidates: the 83
    truncated strike days (d1 reconciles vs config/truncated_strike_days.txt
    — should PASS since the disclosure matches), d5 settlement-basis needs
    ≥500 pairs.
- After GATE 4 is acked: execute P3.1 EXACTLY per §SESSION-7 item 5 (launchd
  only, flock exists via P3.5, no-new-data guard is part of the arming work).
  NOTE: the strikes mirror edge is still 2026-06-24 — until the operator tops
  up, an armed loop's no-new-data guard will SKIP ticks (expected, correct).

## Operator standing items (unchanged)
1. Re-mirror 83 truncated strike zips + re-stamp config/truncated_strike_days.txt
   in the same PR. 2. Strikes mirror top-up past 2026-06-24. 3.
   `proceed GATE 4 <cadence>` when the audit passes. 4. GATE 5 squash-merge
   when the first survivor's promo PR appears.

---

# SESSION-9 HANDOFF (2026-07-16 ~04:30 EDT) — AUDIT PASS exit=0; GATE 4 checklist ALL GREEN; next session ARMS on the operator's literal ack

**Bootstrap:** CLAUDE.md session-start reads (items 1-7) →
optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md → THIS section (§SESSION-7
item 5 is the arming runbook; §SESSION-5 harness portability still applies).

## Position — the P1.5 saga is CLOSED

- **DATA AUDIT PASS: run 5, verdict=PASS, 34/34 checks, all six dimensions,
  zero SKIPs, exit=0** (2026-07-16 04:07:51; DONE-LINE-2 in
  RESEARCH_COMPLETE_EVIDENCE.md with the literal rc line; artifacts
  `optionsr_logs/audits/DATA_AUDIT_703_2026-07-16/` committed).
- Five audit runs, three harness PRs (#238 raw-reconciliation + stratified
  sampling; #239 H-1..H-8 vendor-semantics re-scopes with disclosed gate
  re-declarations; #241 vendor-mirror ground truth + spot_px invariant +
  tape probes) and one data-repair PR (#240 D-1 marker exclusion), all
  operator-merged. TWO real data defects repaired under explicit operator
  decisions: (1) namespace-collision interleave — 27 keys re-derived
  (D1_COLLISION_KEYS.json, D1_REDERIVE_RUNLOG_2026-07-16.json; CPK/2023
  verified single-instrument); (2) ghost purge — 1,600 never-in-tape names
  / 6,070 year files deleted+verified (BARS_PROVENANCE_SCAN_2026-07-16.json,
  GHOST_PURGE_RUNLOG_2026-07-16.json). The bars lake is 100%
  SIP-mirror-derivable RAW data; manifest spliced accordingly.
- GATE 4 prerequisites ALL GREEN: audit PASS ✓ P3.3 (#232) ✓ P3.5 (#233) ✓
  P2.1 bridge (#227) ✓ branch protection (ruleset 16496621, 9 checks) ✓.
- Forensic/triage record: P15_RUN1_REPAIR_FINDINGS.md, P15_RUN2_TRIAGE.md,
  runs 1-5 artifact commits (e67d385, 54a7cea, 208358e, 42100f2, 2df81c3,
  135c149). Every re-declared gate carries its measured rationale in
  data_contract.md.

## THE ONE ACTION FOR THIS SESSION — P3.1 arming (GATE 4)

The operator signalled intent to arm in THIS fresh session but the literal
ack with a concrete cadence has NOT yet been given. **Do NOT arm until the
operator replies with the literal `proceed GATE 4 <cadence>` (cadence word
required, e.g. `proceed GATE 4 daily` — recommend daily).** On receipt,
execute EXACTLY §SESSION-7 item 5:

- launchd plist ONLY (cron forbidden — no serialization), wrapped in
  `caffeinate -i`; cycle flock via the P3.5 preflight (R11); `ENABLED` flag
  + `KILL` file honored per LLM turn; promotion held (R6′ — the bridge is
  the only terminal); **no-new-data guard**: coverage not advanced since the
  last as-of → tick logs SKIPPED and exits.
- Windows/embargo derive from the coverage registry (P2.5, code-checked
  R9/R10 inequalities; fail-LOUD on unreadable manifest).
- NOTE: strikes mirror edge is STILL 2026-06-24 → until the operator tops
  up the mirror, every tick will correctly log SKIPPED (expected — verifies
  the guard; a SKIPPED tick counts toward DONE-LINE 5's "at least one
  SKIPPED-no-new-data").
- After arming: verify ≥3 consecutive unattended ticks at cadence (ledger
  rows in optionsr_logs/research/CYCLES_LEDGER.md, ZERO registry diffs,
  spend ledger reconciling) = DONE-LINE 5. Then the loop runs; GATE 5 =
  operator's web-UI squash-merge of the first survivor's promo PR.

## Operator standing items (unchanged)

1. Re-mirror the 83 truncated strike-day zips (re-stamp
   config/truncated_strike_days.txt in the SAME PR — the d1 check
   reconciles against it).
2. Strikes mirror top-up past 2026-06-24 (unblocks real ticks).
3. GATE 5 squash-merge when the first survivor's promo PR appears.

## Session-9 gotchas (new)

- The audit driver ceilings are CLI flags; full runs use
  `--budget-requests 250000 --budget-gb 24` (defaults 20k/8GB are
  conservative; a default full run WILL budget-HALT).
- The audit artifacts dir is ignored via .git/info/exclude — commit with
  `git add -f`.
- Merge protocol: the permission classifier blocks the agent merging its own
  PRs; the operator authorizes each merge explicitly (in-session word).
- data/cache is 283GB on disk (local mirrors) — flag if disk gets tight.
- The bars lake roster shrank by design: 1,600 ghost names purged (evidence
  files above); per-year partition counts dropped ~450-660 but the d1 floor
  (8,000) holds everywhere (worst: 2016 = 8,284).

## SESSION-9 amendment (2026-07-16, operator exchange) — cadence + first-tick expectation CORRECTED

- Cadence: operator agreed **daily**.
- **First-tick correction:** the earlier "expect SKIPPED until top-up" note
  was WRONG for the first tick. The last recorded cycle's as-of is
  2026-07-10 — BEFORE the deep strikes window, the full 2007→2026 iv_surface,
  and the D-1/ghost repairs landed. Coverage has ADVANCED since that as-of,
  so the FIRST armed tick MUST RUN and mine the full existing window (the
  point of the project: work the data we have). Build the no-new-data guard
  with exactly this semantic: compare current coverage against the as-of of
  the LAST RECORDED CYCLE (ledger/prereg), not against the mirror edge.
  Subsequent ticks SKIP only while coverage is unchanged since the previous
  tick — multiplicity protection (no frozen-window re-mining inflating the
  DSR trial count), not data-hunger. Later SKIPPED ticks still satisfy
  DONE-LINE 5's "at least one SKIPPED-no-new-data".

## SESSION-9 amendment 2 (2026-07-16, operator ruling) — frozen-data loop mode: DAILY, MINE-UNTIL-DRY

Operator confirmed the dataset is frozen until a future bulk purchase
(ORATS strikes edge 2026-06-24; Massive edge 2026-07-02; no UW) and ruled:
**"I want this running daily"** — research the data we have. This modifies
the P3.1 no-new-data guard semantics for the arming build:

- A tick SKIPs only when BOTH hold: (a) coverage has not advanced since the
  last recorded cycle's as-of, AND (b) the last **3 consecutive** completed
  cycles admitted ZERO novel hypotheses (post-dedup/cemetery/alias). Until
  the novelty well runs dry, daily ticks RUN against the frozen window.
- Multiplicity honesty is the brake, not the gate: every trial increments N
  and DSR deflates against it (log_trial as always); LOCK-035 family counts
  bind; cemetery/dedup block repeats. Budget rails unchanged (per-cycle
  120 calls / 1.5M tokens; $300/mo ledger — daily ≈ $150/mo projected).
- When the 3-dry-cycle parking condition triggers, the tick logs
  SKIPPED_DRY (new disposition, ledger-visible) — distinct from
  SKIPPED-no-new-data. Any coverage advance (operator top-up) re-opens
  ticks AND fires P3.4 retest re-entry automatically.
- Expected dry-up horizon (projection, not measurement): 1-3 months of
  daily cycles; DSR's rising bar makes late survivors rarer by design.

## SESSION-9 amendment 3 (2026-07-16) — EXTERNAL METHODOLOGY AUDITS LANDED; fresh session triages THEN arms

The operator commissioned two independent methodology audits of the research
platform (Perplexity + Claude-with-Consensus, from the session-9 research
brief) and committed them:
- `optionsr_logs/options-research-methodology-audit.md` (169 lines)
- `optionsr_logs/Quantitative Methodology Audit — Meta-Labeled
  Options-Spread Research Platform.md` (187 lines; graded verdicts
  strong/moderate/thin, per-question SOUND/QUESTIONABLE/CONTRADICTED)

**Fresh-session sequence (REVISED — audit triage comes FIRST):**
1. Read BOTH audit documents in full.
2. Triage every recommendation into: (a) PRE-ARMING hardening (anything
   that changes what a backtest can conclude — e.g. embargo scaling with
   max label horizon, MinBTL quantification, Sharpe-inference corrections
   for non-normal serially-correlated returns, fill-realism adjustments);
   (b) POST-ARMING backlog (improvements that don't invalidate early
   cycles); (c) no-action WITH stated rationale (where our rails already
   cover it or the evidence is graded thin). Known context: LOCK-027
   operationalizes the gates; constants live ONLY in lib/afml/gates.py;
   gate/threshold changes need a LOCK amendment (staged via _staging/).
3. Present the triage to the operator (a) items as a short list with
   effort estimates. The operator then decides: harden first, or arm now
   and harden in parallel.
4. Arming still requires the operator's literal `proceed GATE 4 daily`
   (mine-until-dry semantics per amendment 2). Do NOT arm before the
   triage is presented.

# SESSION-10 HANDOFF (2026-07-16 ~23:30 EDT) — all audits COMPLETE; CONSOLIDATED PLAN written; am-002 v2 STAGED; NOT ARMED

**Bootstrap:** CLAUDE.md session-start reads (items 1-7) →
optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md →
**optionsr_logs/CONSOLIDATED_PLAN_2026-07-16.md (THE forward plan — read in
full)** → this section. Four-probe protocol binds.

## What SESSION-10 produced (all durable, all committed)

1. **Pre-arming methodology triage DONE** (per §SESSION-9 amendment 3): both
   external audits read; every premise grounded in code by an 8-probe
   verification workflow (optionsr_logs/audits/CODEBASE_AUDIT_2026-07-16/
   methodology_verification_8probes.json). Pre-arming list P-1..P-7 presented.
   Key verified facts: plain BH (not BY) within-grid; PBO implemented but
   unwired; DSR N = local n_study + generated-family cumulative floor
   (LOCK-035) — the GLOBAL ledger count is advisory-only; per-trial return
   series persisted NOWHERE (P-1 fixes); loop runs NO CPCV and NO meta-labeler
   (R9 t+1 + R10 window embargo cover the active path); fills cross full
   quoted spread at t+1 (conservative).
2. **Full-codebase learn+audit 36/36 groups** (954 files digested, 214
   findings) → repairs R1-R8 triaged into the plan. Artifacts:
   optionsr_logs/audits/CODEBASE_AUDIT_2026-07-16/ (findings_extract.txt +
   learn_audit_36groups_full.json — grep the JSON instead of re-reading the
   tree).
3. **Institutional-grade audit COMPLETE**: 76 cited criteria across 5 domains
   judged vs code-verified facts — EXCEEDS 9 / MEETS 19 / PARTIAL 41 / GAP 7.
   optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-16/scorecard.md.
   Verdict: institutional-grade in structure; gaps = second-order statistics
   + independent verification (all scheduled in the plan).
4. **Operator approved the two $0 data tiers**; BOTH external data-edge
   tracks ran and were reconciled → **LOCK-048_amendment_002 DRAFT v2 staged**
   (decisions/_staging/). KEY REPO FACT the tracks lacked: raw SMV strikes
   zips carry vendor iRate/divRate/residualRateData + smoothSmvVol on EVERY
   row 2007→2026 (strikes_transcode.py:93-101) — the borrow/financing signal
   is in files we already own. Column ROLES (alpha/control/conditioner/
   experimental) are binding in the draft; SEC 8-K Item 2.02 mirror solves
   historical earnings dates at $0; idio_vol is the new anchor family.
5. **CONSOLIDATED_PLAN_2026-07-16.md** — Phases 0 (operator rulings) / A
   (pre-arming hardening; Day-1 = P-1, R5, R1, R6, R-8, sigma_trial baseline)
   / B (data expansion, needs am-002 ratification) / C (arming build per
   amendment-2 guard, SKIPPED_DRY) / D (DONE-LINE 5 + payoff-transport
   validation + sigma_trial monitoring) / E (11-item backlog) / F (GATE 5).
   Includes the open-decisions ledger WITH defaults-if-silent.

## THE FRESH SESSION'S SEQUENCE

1. Bootstrap reads above. git checkout main && git pull --ff-only.
2. Collect the Phase-0 rulings from the operator: (a) am-002 v2 hand-commit;
   (b) harden-first vs arm-now + P-4 (DSR-N) + P-5 (BH/BY); (c) regime_v0_1_0
   registry note. If the operator says "defaults", apply the plan's
   defaults-if-silent ledger (accept LOCK-035 + document; keep BH + PRDS
   rationale; exempt-note; ΔOI capped).
3. Execute **Phase A Day-1** (the ONLY work that must precede the first armed
   tick): P-1 per-trial persistence, R5 board audits-dir repo-anchor, R1
   write-scope lint typo fix, R6 R9-restore drop fix, R-8 delisting-mid-hold
   verification, sigma_trial baseline from the activity ledger.
4. Phase B (iv_surface v2 + underlying_features + free mirrors with the R9'
   publication-time rail) in parallel once am-002 is ratified.
5. Phase C: build P3.1 (launchd + caffeinate, ENABLED/KILL per-turn, flock,
   amendment-2 guard: skip only on no-coverage-advance AND 3 consecutive
   zero-novel cycles → SKIPPED_DRY). **Arm ONLY on the operator's literal
   `proceed GATE 4 daily`.**

## Session-10 gotchas (new)

- The Claude account's monthly usage limit killed 6 subagents mid-workflow
  once; Workflow resumeFromRunId replayed 30 cached groups free and re-ran
  the failures cleanly. If a resumed group returns EMPTY, inspect
  journal.jsonl and force a rerun by perturbing that agent's prompt/label.
- optionsr_logs/audits/ is git-excluded — commit artifacts with `git add -f`
  (unchanged SESSION-9 gotcha).
- **DO NOT run scripts/new_quant.sh smoketest** until R7 lands — its cleanup
  `rm -rf`'s the ENTIRE quants worktree parent dir.
- Ship-rule constants currently exist in FOUR places (gates.py canonical +
  ship_metrics.py + config/ship_rule.yaml [manifest pin MISSING] +
  .claude/hooks/ship-rule-check.sh). R3 single-sources them — do not add a
  fifth copy meanwhile.
- board.py audits_dir is cwd-relative until R5 — launch loop components from
  the repo root only.
- registry_guard/trial_manifest_guard CI are trailer-grep honor-system; the
  real registry firewall is branch protection + CODEOWNERS. chaos-replay.yml
  invokes a nonexistent script (backlog E8).

## Operator standing items (unchanged)

1. Re-mirror the 83 truncated strike-day zips (re-stamp
   config/truncated_strike_days.txt in the SAME PR).
2. Strikes/bars mirror top-ups when data is refreshed (auto re-opens ticks).
3. GATE 5 squash-merge when the first survivor's promo PR appears.

# SESSION-11 HANDOFF (2026-07-17) — GATE 4 ARMED; research loop LIVE; two plans now govern

**Bootstrap:** CLAUDE.md session-start reads (1-7) →
optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md → **BOTH plans:**
optionsr_logs/CONSOLIDATED_PLAN_2026-07-16.md (research side → GATE 5) AND
**optionsr_logs/PROJECT_COMPLETION_PLAN_2026-07-17.md (the whole-project map:
research → paper execution → live → discretionary; the level above the
consolidated plan — keep it in view)** → this section. Four-probe binds.

## Position
- **The standing research loop is ARMED (GATE 4 crossed, 2026-07-17 ~14:29
  EDT)** on the operator's literal `proceed gate 4 daily` + explicit direct
  order to run the arm script. launchd com.optionsrr.research-cycle
  bootstrapped (gui/501, daily 18:00, caffeinate -i, RunAtLoad=false); ENABLED
  flag set. First tick 2026-07-17 18:00 EDT = RUN (dry-guard preview). Promotion
  HELD (R6'); reversible via `scripts/research/arm_research_loop.sh disarm` or
  `touch optionsr_logs/research/KILL`. NOTE: a launchd tick is NOT
  harness-tracked — no auto-notification; read CYCLES_LEDGER.md + the newest
  cycle transcript to see tick results.
- **Merged this session (all verified):** Phase A Day-1 #242-#247; Phase B
  #248-#251 (iv_surface v2 / underlying_features / free mirrors); C1 arming
  #250; am-003 publish-ceiling raise #252; CBOE header fix #253.
- **In flight:** A-Days-2/3 hardening wave (#254 R4, #255 P-2 PBO, #256 R3,
  #257 P-3 up; P-6 leakage + hygiene building — Opus). Data jobs publishing:
  iv_surface v2 (v3), underlying_features (23,452 tickers), free mirrors
  (CBOE done; sec_master running; 8-K/Form4/13F/FRED/FINRA pending — run the
  SEC ones sequentially AFTER sec_master clears the rate-limited window).
- **Ratified decisions:** LOCK-048 am-002 (b7e147c), PHASE0_RULINGS (b9cdc43),
  LOCK-048 am-003 publish ceilings (9ba9539). Staged: SHIP_RULE_YAML pin (P-7,
  in the R3 PR's _staging/ — operator hand-commit pending).

## Next
1. After 18:00: verify the first tick (ledger row + transcript); watch toward
   DONE-LINE 5 (≥3 unattended ticks).
2. Land the hardening wave PRs (operator merges).
3. Run remaining SEC mirrors sequentially post-sec_master.
4. Keep the PROJECT_COMPLETION_PLAN in view: after GATE 5 (first survivor), the
   next major arc is Track 2 — building the Alpaca paper-execution runtime.

# SESSION-12 HANDOFF (2026-07-17 ~21:30 EDT) — loop LIVE + first clean tick; three operator DECISIONS pending; institutional plan written

**Bootstrap:** CLAUDE.md session-start reads (1-7) →
optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md → **THREE plans, in order:**
CONSOLIDATED_PLAN_2026-07-16.md (research→GATE 5),
PROJECT_COMPLETION_PLAN_2026-07-17.md (whole-project arcs),
**INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md (literature-grounded, THE forward
methodology plan — read in full)** → this section. Four-probe binds.

## Position (verified 2026-07-17 21:30)
- **Research loop ARMED and LIVE.** First tick (18:00 EDT) ran clean: COMPLETED,
  ~$8 / 31 calls / 662K tokens, credits WORKED, 3 quants → 3 hypotheses, all
  gated (gate_fail / underpowered / blocked), NO survivor (expected), promotion
  HELD, zero registry diffs. DONE-LINE 5 = tick 1 of ≥3; next tick 2026-07-18
  18:00. A launchd tick is NOT harness-tracked — read CYCLES_LEDGER.md +
  optionsr_logs/research/launchd/*.log + the cycle memos to see results.
- Credits: $8.02 of $50 spent (~$42 left ≈ 5 cycles). Top up console for longer
  mine-until-dry runs. Loop uses ANTHROPIC_API_KEY (~/.optionsrr/.env), NOT the
  Claude Code harness billing. Fable-5 primary; FABLE5_*=false forces the
  cheaper Opus-4-8 (half cost) — same fallback model.
- Data jobs FINISHED: iv_surface v2 publish, underlying_features, sec_master.
  Remaining free mirrors (SEC 8-K Item 2.02, Form 4/13F, FRED[needs key],
  FINRA[needs dissemination dates]) still to run on operator schedule.

## THREE OPERATOR DECISIONS PENDING (the fresh session's first job)
1. **Merge the 6 verified code-closeable PRs #262-#267** (repro-manifest,
   lo-serial-corr Sharpe, haircut Sharpe, spread-stress, attrition, quote-filter
   battery — all report-only, all verified, gates.py untouched). They OVERLAP on
   reporting files (a1_pre_paper.py, composer.py, campaign_runner.py) → merge as
   ONE careful batch with conflict-resolution + a full test pass (like the
   earlier P-1/R-8 merge). Closes 6 institutional PARTIALs.
2. **Launch the next methodology wave** from the institutional plan §5:
   **R1 falsification-audit gate** (top add — 5 synthetic-null pre-deployment
   gate per Nikolopoulos-26), **R5 payoff-transport campaign** (Cao-Han
   delta-hedged→vertical), **R4 generator diversification + FinCAD look-ahead
   control**. Buildable now, no survivor needed.
3. **R3 binding PBO/CPCV** — a LOCK discussion (promotes PBO from report-only to
   a gate / makes CPCV the binding path). Biggest trust lever; changes the
   binding validation path → requires an explicit operator LOCK decision, NOT
   built unilaterally.
   **Agent recommendation: 1 then 2; hold 3 for the LOCK call.**

## What merged/ratified THIS session (all on main)
- Phase A Day-1 #242-#247; Phase B #248-#251; C1 arming #250; am-003 ceilings
  #252; CBOE header fix #253; frontier harnesses #260 (LLM-look-ahead) + #261
  (independent-replication validator).
- Ratified: LOCK-048 am-002 (b7e147c), am-003 (9ba9539), PHASE0_RULINGS
  (staged→committed), P-7 ship_rule.yaml manifest pin (d712a20).
- ship-rule-check.sh hook FIXED: now fires only on imperative promotion commands
  (`\bpromote\b`+target / "ship to paper/live"), not the descriptive noun
  "promotion" (was false-blocking research/audit + subagent prompts).
- First-cycle durable record committed (cemetery moratorium GEN-ivstress-pcs-01
  252d; CYCLES_LEDGER; retest backlog).

## Institutional posture (re-audit 2026-07-17, post-#242-#261)
EXCEEDS 9 / MEETS 25 / PARTIAL 37 / GAP 3 (was 9/19/41/7). The 6 code-closeable
PRs push MEETS further. Honest ceiling: ~19 structural-residual criteria need
org scale, data breadth, and a forward track record — no merge closes them
(see INSTITUTIONAL_COMPLETION_PLAN §4).

## Session-12 gotchas
- The 6 code-closeable PRs share reporting-file hunks → batch-merge + test pass,
  do NOT merge one-at-a-time-then-diverge.
- Golden artifact/memo byte-pins: additive keys follow the PR-DATA-TRUST-048
  single-amendment procedure; CampaignResult pin stays byte-identical.
- optionsr_logs/research/ ledger+backlog ARE tracked (commit them); only
  llm_spend_ledger.jsonl / LLM_BUDGET_NOTICE.md / CYCLE.lock are gitignored.
- Old PR #166 (bars-lake-write-perf) is pre-existing/unrelated — leave it.

# SESSION-14 HANDOFF (2026-07-18) — MASTER_PLAN is the single source of truth; loop on 10-min cadence w/ credit stop; three institutional-grade finish lines defined

**Bootstrap:** CLAUDE.md session-start reads (1-7) → optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md →
**optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md — THE single living source of truth (SUPERSEDES the 3 prior plans; read in full:
§0 YOU-ARE-HERE, §9/§10 the three institutional-grade SOLIDIFIED finish lines, §11 EXECUTION ORDER)** → this
SESSION-14 section. Four-probe binds. The 3 old plans (CONSOLIDATED/PROJECT/INSTITUTIONAL) are banner-marked
SUPERSEDED — reference only.

## What SESSION-13 produced (all on main; final HEAD after this session)
- **Decision 1:** batch PR #268 merged the 6 report-only PRs #262-#267 (one regression fixed: #266
  _build_triggers 4-tuple straggler; full suite 4461 passed). gates.py UNTOUCHED all session.
- **Decision 2:** R1 #269 (falsification-audit gate), R4 #270 (LLM look-ahead: FinCAD + ensemble + pre-2007
  citation), R5 #271 (payoff-transport campaign) — all merged, **report-only / config-gated, default-inert**.
  R1↔R4 loop.py auto-merged clean. LOCK-035 R1/R4/R5 amendment drafts staged in decisions/_staging/ (unratified).
- **Decision 3:** R3 binding PBO/CPCV — HELD for operator LOCK.
- **MASTER_PLAN.md** written + revised via a 4-dim consolidation audit (fixed silent Phase-E drops, added the
  critical-path spine, the YOU-ARE-HERE marker) + a trading-side design pass. Then **repo-verified AND
  literature-verified**: all 23 §6 methodology citations confirmed REAL at exact arXiv IDs/journals via
  Consensus + alphaXiv (zero fabrications; footer records coverage). §9 (research), §10A (Alpaca paper), §10B
  (tastytrade live) = three checkable institutional-grade finish lines, each SEPARATE from the empirical draws.

## Loop status (CHANGED this session — operator-directed)
- **Cadence: every 10 minutes, RunAtLoad (started 2026-07-18).** The installed plist
  ~/Library/LaunchAgents/com.optionsrr.research-cycle.plist now uses StartInterval=600 + RunAtLoad=true.
  Original daily plist saved alongside as *.daily-bak (revert = copy it back + launchctl bootout/bootstrap).
  Change made DIRECTLY (not via the operator-only arm script) on operator instruction.
- **Credit stop-guard: RESEARCH_LLM_MONTHLY_CEILING_USD=55.00** in the plist env (2026-07 already ~$8.2 spent →
  loop preflight HALTS after ~$47 more, writes optionsr_logs/research/LLM_BUDGET_NOTICE.md). Set per operator
  ("if the credit runs out just stop it; ~$47").
- **REAL BURN RATE (verified):** each 10-min tick MINES ~$7-8 (dry-guard RUNs every tick — it compares coverage to
  the registry's fixed last_updated 2026-07-15, NOT the last cycle as-of). So ~$47 → ~1 hour (~6 ticks) → $55
  halt. NOT cheap SKIPs. Halt now: `touch optionsr_logs/research/KILL`. Disarm: arm_research_loop.sh disarm.
- **WATCH (new session's first check):** confirm ticks 2-3 make PROGRESS (new cemetery/dedup, different
  hypotheses) vs re-mining the SAME 3 (H1/H2/H3 gate_fail/underpowered/blocked) for zero gain. If it spins,
  the highest-value fix is A1 (un-stall data → coverage advances → ticks mine NEW windows), or investigate the
  dry-guard (should it SKIP on no-new-coverage-since-last-cycle rather than RUN vs the stale registry stamp?).

## Next actions — MASTER_PLAN §11 EXECUTION ORDER (recommended linear order for one builder)
1. **A4 [now]** Re-score the institutional audit vs current main (reflect #260/#261/#262-267/#269-271; tally is
   stale at GAP 5) — fast, closes a §9-E item.
2. **A1 [now/data]** Un-stall the derivations (THE loop-unblocker): scripts/ingest/derive_iv_surface_v2.py
   (--derivation-version 3; staging frontier ~411 tickers) + scripts/ingest/derive_underlying_features.py
   (~1,056). R3 sidecar-only resume; NEVER rewrite transcoded partitions; stamp coverage into
   config/data_coverage.yaml when done → re-run P1.5 audit to PASS. Coverage advance makes the 10-min loop mine
   NEW windows (real progress toward GATE 5).
3. **A2 [now]** Wire replication.py (#261) as a pre-Board promotion prerequisite (GATE-5 pass-condition; today
   imported nowhere in agents/).
4. **A5/A6 [now→LOCK]** Write the SR-26-2 model-risk doc; run the R5 payoff-transport campaign
   (scripts/run_r5_payoff_transport.py); build the R2 K_eff/ΔZ estimator (trial_sharpes= plumbing exists at dsr.py).
5. **B1 [now]** Start the Alpaca paper runtime (§10A): stand up state.db (scripts/init_state_db.py) → build the
   L1→L6 orchestrator/driver (the keystone) — Track B runs in parallel, does NOT need a survivor.
- **Operator, whenever:** A3 flip R1 falsification binding (ratify staged LOCK-035 R1 amendment); A7 rulings
  (R3 PBO/CPCV, R4/R5 binding, regime_v0_1_0, hermes charter, LOCK-029 naming); B5 risk_limits.yaml thresholds.
- **Empirical (can't force):** A8 DONE-LINE 5 (≥3 unattended ticks — the 10-min cadence gets there fast); A9
  GATE 5 (a survivor → operator squash-merge).

## Standing constraints (unchanged)
Commits `git -c commit.gpgSign=false`, no AI trailers; PYTHONPATH=src; bucket-only (R8); decisions/** operator-only
except _staging/; gate constants ONLY in lib/afml/gates.py (LOCK-027); promotion operator-only/held (R6'); NEVER
run scripts/new_quant.sh smoketest. Do NOT arm/disarm or merge promotion PRs without the operator's literal
instruction. Reusable master-plan audit prompt: scratchpad/masterplan_audit_prompt.md.
