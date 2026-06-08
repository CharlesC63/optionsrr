# ULTRACODE-Foundation-And-Autonomy-Chain — self-merging chain: S3 research wiring → tastytrade broker → EOD backtester green-light → autonomous research loop (original design). LIVE TRADING REMAINS PROHIBITED.

**Mode:** ultracode multi-agent orchestration. You are the Lead. Spawn guild-lane
subagents per CLAUDE.md (Quants / Devs-Platform / Devs-Infra / Devs-Runtime) plus an
**internal Auditor subagent** that gates every merge.
**Authority:** runs under the LOCK-030 bounded-autonomy grant (Task 0). You may create
branches, open PRs, and **self-merge** after 9/9 CI green + Auditor PASS — per-PR
operator approval is WAIVED for the four PRs named here and nothing else.
**Data ground truth:** `docs/architecture/RESEARCH_DATA_LAKE.md` (audited 2026-06-08).
The research lake is **DAILY/EOD**; the original-design sleeves are daily/swing options
strategies. 0DTE/intraday is PAUSED and out of scope for this chain.
**Supersedes:** the paused LOCK-029 ultracode paper chain (0DTE) — leave its handoffs on
disk, do not execute them.

## Governance spine (HUMAN — non-delegable, unchanged by any autonomy grant)

1. **New strategy families** beyond the original 12 strategy / 6 signal / 9 indicator
   sleeves require operator sign-off ("no silent additions"). WITHIN those pre-blessed
   sleeves the chain may research autonomously — the original charter IS the roster
   approval.
2. **Live trading**: every live enablement, risk-limit, and the `LiveTradingNotEnabled`
   lock are operator-only under a FUTURE LOCK-031 live-risk charter. Nothing here places
   a live order or touches the live lock.
3. **Registry → live promotion** is operator + LOCK. Agents may promote to PAPER/forward
   only.
4. **Credentials** are operator-only; env/role profile, never committed.

## Task 0 — LOCK-030 bounded-autonomy grant (commit FIRST, PR-1)

`optionsr_logs/decisions/LOCK-030_foundation_autonomy.md`, tagline verbatim:
**"LOCK-023 charter amendment per decision record"** — operator-authorized 2026-06-08
("Build the broker foundation; wire in and audit the S3 research bucket; then the team
autonomously develops, tests, validates the strategies like originally designed … all
in Claude Code ultracode"). Record: scope = the four PRs below, in order; self-merge
after CI-green + Auditor-PASS; the governance spine above is NOT granted; tastytrade =
execution + live feed for LIVE only (never research data); ORATS-FINAL intact (the lake
IS ORATS at full history); grant auto-expires when PR-4 merges; "revoke autonomy" ends
it.

## PR-1 — S3 research-data wiring (Devs-Infra + Platform)

Wire the repo to read the lake in `RESEARCH_DATA_LAKE.md`. Credentials via the boto3
default chain (operator configures the `MacOptionsRR` IAM profile / env locally; the
uploaded static keys are ROTATE-AFTER-USE and MUST NOT be committed — add a CI grep
that fails on any `AKIA…`/secret pattern in the tree).
- `src/optionsr/data/orats_lake.py` — NEW loader for `optionsrr-orats-…`:
  `load_chain(ticker, date|range)` (strikes), `load_iv(ticker, dataset, range)` for
  cores/summaries/dailies/hvs/ivrank + the 3 un-enumerated datasets (enumerate them
  first, document each schema). Partition-aware (yyyy=/mm=), local parquet cache mirror
  under `data/cache/orats_lake/`, skip-existing, integrity columns validated.
- Extend `src/optionsr/data/…` underlying loader to read
  `optionsrr-data-…/historical/massive/{equities,indices}` daily bars (the existing
  strategy_005 `massive_loader` already targets this bucket — unify, don't fork).
- **Split/dividend adjustment — HARD REQUIREMENT (hygiene defect confirmed 2026-06-08
  by live read-only probe).** The lake stores RAW vendor bars; every single-name split
  is an unadjusted ratio jump (measured: AAPL 3.87×, TSLA 4.44× and 3.01×, NVDA 4.04×
  and **9.93×** on the 10:1). `src/optionsr/data/adjusted.py` EXISTS but is imported by
  NOTHING, and `config/corporate_actions.yaml` covers only a few ETF splits (SMH, XLB,
  XLE) — NOT AAPL/TSLA/NVDA/etc. So single-name equity research would be silently
  poisoned (a split-day shows a fake ±X% return → false triple-barrier stop touches on
  every label spanning the date). Required: (a) WIRE `data/adjusted.py` into the unified
  loader so every equity-bar read is back-adjusted at read time (indices don't split;
  most ETFs don't); (b) COMPLETE `corporate_actions.yaml` for all 141 equity names
  across 2016→2026, using `adjusted.detect_unregistered_splits` to find them and
  FAILING LOUD on any undocumented jump; (c) the prior
  `PR-Data-Split-Adjustment_Lead_prompt.md` is the design — fold it in, don't re-derive.
  **No research PR (PR-3/PR-4) may consume raw single-name bars.**
- **Integrity audit** (committed): per-ticker date coverage, row counts, null rates,
  OHLC sanity, chain completeness (strikes per expiry), index-volume==0 confirmation,
  the ORATS-name ∩ bar-name universe intersection, AND a split-jump scan — after
  adjustment, no equity series may have a |Δln(close)| > 0.6 outside a registered
  corporate action. Output
  `optionsr_logs/audits/RESEARCH_LAKE_INTEGRITY_<date>.md` + a machine-readable
  coverage manifest.
- Data dictionary `docs/architecture/data_dictionary.md` (every dataset, every column,
  units — IV in decimal vs pct noted per the `mid_iv` 6.2 vs `iv_30d_smv` 0.11 scale
  difference observed at audit).
- Tests: hermetic (mocked S3 / tiny local fixtures), partition math, cache skip-existing,
  schema assertions, the credential-grep guard, AND a split-continuity golden across the
  AAPL/TSLA/NVDA known split dates (asserts the back-adjusted series has no ratio jump;
  asserts the raw series DOES — proving the adjustment is actually applied).

## PR-2 — tastytrade broker foundation (Devs-Runtime)

Execute `optionsr_logs/handoffs/PR-Tastytrade-Broker-Foundation_Lead_prompt.md` as
written, with two amendments under THIS chain: (a) it runs under LOCK-030 (not the
paused LOCK-029); (b) tastytrade is execution + LIVE quote feed only — never a
research-data source (research = the S3 lake). The `LiveTradingNotEnabled` sandbox lock
is the load-bearing safety and is untouchable.

## PR-3 — EOD backtester green-light verification (Quants + Auditor) — the precondition the operator named

Before any autonomous research runs, prove the EOD pipeline is sound on the lake.
- Run the existing AFML pipeline / four-metric gate (`lib/afml`, the LOCK-025 hardened
  gates) end-to-end on ONE known sleeve (VRP/IC, the strategy_005 template) over the
  EOD lake, RESEARCH-RESTART N=0.
- Apply the LOCK-027 lessons generally: minBTL ⇒ UNDERPOWERED (not FAIL); BH-FDR across
  grids; report honest annualization; gates via `lib/afml/gates.py` only (no hand-rolled
  verdicts; the tripwire test must cover `src/optionsr/**`).
- Auditor independently replicates the headline numbers from raw parquet AND runs the
  false-negative power check on the gate at the available n (the 2026-06-07 audit
  pattern, now a standing pre-flight). Output a GREEN/AMBER/RED verdict to
  `optionsr_logs/audits/EOD_BACKTESTER_GREENLIGHT_<date>.md`.
- **If not GREEN, STOP the chain** and write a corrective handoff for operator review;
  do NOT proceed to PR-4. A non-green backtester autonomously researching is the exact
  false-negative/false-positive risk we just spent a cycle eliminating.

## PR-4 — autonomous research loop + first proof campaign (all lanes)

Stand up `src/optionsr/agents/research/` — the loop "as originally designed":
- **Hypothesis agent** — drafts mechanism-statement preregs (per
  `docs/zero_dte/EDGE_RESEARCH_CHARTER.md` mechanism rule, generalized to EOD sleeves)
  for the 12 strategy sleeves on the lake; cemetery check (`data/cemetery.parquet`)
  first; bounded grids; every cell counted.
- **Campaign executor** — prereg-commit-first, then AFML pipeline (PurgedCPCV(6,2,0.01),
  triple-barrier, locked manual-§5 params), four-metric gate via `lib/afml`.
- **Auditor agent** — independent replication + false-negative power check; written PASS
  required before any verdict is recorded; cemetery on FAIL; trial manifest +1.
- **Promotion agent** — survivors → forward/paper test only → `models/registry.yaml`
  via promote.py only. LIVE is NOT reachable (governance spine #2/#3).
- Then RUN ONE proof campaign autonomously end-to-end (the VRP sleeve restarted N=0) to
  demonstrate the loop: prereg → run → Auditor PASS → verdict (FAIL is acceptable) →
  cemetery/manifest/registry → MASTER_LOG. This proves the machine; subsequent campaigns
  run on the same rails (each new non-roster family still needs operator sign-off).
- A scheduler/runbook (Infra) so the loop can run recurring under the existing launchd
  pattern, with a daily MASTER_LOG digest the operator reviews.

## Audit gate (every PR, before self-merge)

Auditor subagent: re-runs the suite from a clean checkout; independently replicates one
load-bearing number per PR; greps the diff for credential material (`AKIA…`/secrets),
Claude trailers, the forbidden 8-letter word, and gate literals outside `lib/afml`;
writes `optionsr_logs/audits/ULTRA_foundation_PR<N>_auditor.md` PASS/FAIL. FAIL blocks
merge.

## Hard constraints (chain-wide)

`LiveTradingNotEnabled` untouchable; ORATS-FINAL (lake is ORATS); tastytrade = live only;
no AWS keys/secrets committed (CI grep enforces); `config/costs.yaml` only via a future
documented cost LOCK; `models/registry.yaml` via promote.py only; `ib_async` rule retired
under LOCK-028 (broker = tastytrade); no Claude trailers; "advancement gate" terminology;
prereg-first git order for PR-3/PR-4; hermetic CI; deterministic; root CLAUDE.md changes
limited to the LOCK-028 broker line + a LOCK-030 pointer; FAIL is a publishable outcome.

## Done means

Four PRs merged in order, each with Auditor PASS on record; the lake wired + integrity
audit + data dictionary committed; broker foundation landed (sandbox-locked); EOD
backtester GREEN-lit (or chain halted with a corrective handoff); the autonomous research
loop stood up and ONE proof campaign completed end-to-end; MASTER_LOG one section per PR;
final summary listing loop status, the proof-campaign verdict, anything PENDING (creds,
operator sign-offs), and the LOCK-030 auto-expiry.

---
*Origin: operator 2026-06-08 — "Build the broker foundation; wire in and audit the S3
research bucket; then the team autonomously develops, tests, validates the strategies
like originally designed," "I want all the work done on claude code so I can use
ultracode." Bounded per LOCK-030; live trading NOT included; data lake audited live the
same day (`RESEARCH_DATA_LAKE.md`).*
