# ULTRACODE-Paper-Trading-Chain — bounded-autonomy chain: broker foundation → automated paper protocol → campaigns #4/#5 (self-merging; LIVE TRADING REMAINS PROHIBITED)

**Mode:** ultracode multi-agent orchestration. You are the Lead. Spawn guild-lane
subagents per the allow/deny lists in CLAUDE.md (Platform / Infra / Runtime / Quants)
plus an **internal Auditor subagent** that gates every merge (see §Audit gate).
**Authority:** this chain runs under the LOCK-029 bounded-autonomy grant (Task 0).
You may create branches, open PRs, and **merge your own PRs** after 9/9 CI green +
Auditor PASS — per-PR operator approval is WAIVED for the four PRs named here and
nothing else.
**Operator priority:** "I just want to get started paper trading." Paper protocol
ships before the research campaigns.

## Task 0 — LOCK-029 bounded-autonomy grant (commit FIRST, on `main` via PR-1)

`optionsr_logs/decisions/LOCK-029_bounded_autonomy_paper.md`, tagline verbatim:
**"LOCK-023 charter amendment per decision record"** — operator-authorized 2026-06-08
("I will give you full autonomy but I want it done in claude code ultracode").
Scope and limits (verbatim into the record):
1. Grant covers EXACTLY four PRs: (A) Tastytrade broker foundation, (B) automated
   paper protocol, (C) campaign #4 near-miss OOS re-adjudication, (D) campaign #5
   structural levels — each per its existing handoff file, executed in that order.
2. Self-merge allowed per PR only after: 9/9 CI green AND the internal Auditor
   subagent's written PASS (committed under `optionsr_logs/audits/`).
3. **NOT granted, unchanged, non-delegable:** live-order capability (the
   `LiveTradingNotEnabled` assertion may not be touched; live enablement requires a
   future operator-signed live-risk LOCK); credential handling (env only, values
   never in repo/logs/chat); changes to `config/costs.yaml` (LOCK-005), ORATS
   config, `models/registry.yaml` promotion rules, or any LOCK/charter file beyond
   those named in the four handoffs; any campaign beyond #4/#5.
4. Revocation: the operator saying "revoke autonomy" in any session ends the grant;
   the grant auto-expires when PR (D) merges.
5. The oversight layer (Cowork) retro-audits all transcripts and disk state; the
   trial manifest and cemetery rules are unchanged.

## Chain order (strict; one PR open at a time)

**PR-1 (A): Broker foundation** — execute
`optionsr_logs/handoffs/PR-Tastytrade-Broker-Foundation_Lead_prompt.md` end-to-end
as written (LOCK-028 + LOCK-029 both land in this PR; LOCK-028 tasks unchanged).
Amendment under this chain: the verify scripts are operator-run ONLY if env creds
are absent — if `TT_CERT_*`/`TT_*` env sets exist, run `verify_sandbox.py` and
`verify_quotes.py` yourself and commit their output (redacted) to the PR
description. If creds are absent, mark PENDING-CREDS and proceed (do not block).

**PR-2 (B): Automated paper protocol** (`feat/paper-protocol-engine`) — NEW, spec:

- **The instrument records, it never orders.** No code path in this PR touches
  `place_order`. Paper = signal → live-quote capture → simulated fill → log.
- **Signal engine** `src/optionsr/agents/paper/kde_paper_engine.py`: reproduce the
  VALIDATED cell exactly (study 1 + #114; honest label carries): KDE
  support-zone first touch, 5m frame, OPEN window (09:30–10:15 ET), LONG only;
  KDE levels computed pre-open from the established pipeline (same code path as
  `generate_marketstate.py` inputs); exits = 60-min time stop + breach-close
  invalidation, both `exit_engine` and `exit_stopfill` logged. No new parameters;
  any deviation from the studied cell is PROHIBITED (it would invalidate the
  paper record).
- **Quote source ladder:** (1) DXLink real-time SPX index quotes via the PR-1
  adapter (prod creds, read-only) — mode `LIVE`; (2) if creds absent: Massive
  I:SPX 1m polling (delayed) — mode `DEGRADED`, flagged per row; the Wilson
  evaluation EXCLUDES degraded rows from the binding count (reported separately).
- **Fill convention:** conservative — entries/exits marked at the captured quote
  with the LOCK-027 crossed-spread convention documented per row; SPX index
  points are the unit (matches the playbook's +10-pt target accounting).
- **Log:** `data/paper/trades.csv` (append-only; schema: date, ts_entry, ts_exit,
  setup_id=`KDE_OPEN_L_5m`, entry_px, exit_engine_px, exit_stopfill_px, mfe, mae,
  reach10_flag, hit_dir_flag, mode, kde_date, notes) + daily one-line summary
  appended to `optionsr_logs/runs/paper_daily.md`.
- **Evaluation:** `scripts/paper/evaluate_wilson.py` — LOCK-027 rule verbatim:
  kill iff Wilson-80% upper bound of hit < 0.55 at N=50 (re-check N=100); prints
  current N, hit, UB, verdict (`ACCUMULATING` / `ALIVE` / `KILL`). Binding count
  = `LIVE`-mode rows only.
- **Scheduler:** launchd plist (mirror the existing capture-job pattern), weekdays
  09:20–10:20 ET wrapper that starts the engine, plus a 16:10 ET evaluation run
  appending to the daily log. Healthcheck rows into the existing run manifest.
- **Tests (hermetic):** signal replication golden — feed the engine a recorded
  historical session (from the parquet store) and assert it fires exactly where
  the study engine's event builder fires for that session (the load-bearing
  test); fill-convention fixture; degraded-mode flagging; Wilson math golden;
  append-only log discipline (re-run same session ⇒ no duplicate rows).
- Docs: `docs/zero_dte/PAPER_PROTOCOL.md` (how to read the log; the honesty
  contract: paper ≠ fills, conservative marking, degraded-mode meaning).

**PR-3 (C): campaign #4** — execute
`optionsr_logs/handoffs/PR-NearMiss-OOS-Readjudication_Lead_prompt.md` as written.
**PR-4 (D): campaign #5** — execute
`optionsr_logs/handoffs/PR-StructuralLevels-Study_Lead_prompt.md` as written.
Quant-lane subagents run these; Platform/Runtime lanes stay out of `sleeves/
signals/indicators` paths per guild rules. Manifest +1 EACH (n=4, then n=5).

## Audit gate (every PR, before self-merge)

The Auditor subagent independently: re-runs the test suite from a clean checkout;
replicates one load-bearing number per PR with standalone code (PR-1: sandbox
enforcement raises + symbology fixture; PR-2: the signal-replication golden on a
SECOND session it picks itself; PR-3/4: recompute one cell's hit/binomial from raw
parquet); greps the diff for credential material, Claude trailers, the forbidden
8-letter word, and gate literals outside `lib/afml`; writes
`optionsr_logs/audits/ULTRA_chain_PR<N>_auditor.md` with PASS/FAIL. FAIL blocks
merge — fix and re-audit. No exceptions, including "it's obviously fine."

## Operator's two manual items (the chain tolerates their absence; paper goes LIVE-mode the morning after they land)

1. Rotated tastytrade prod OAuth app (the screenshotted one is COMPROMISED — delete
   it) + a separate sandbox app from developer.tastytrade.com → values into the
   git-ignored `.env` per `.env.example`. Never paste values into any chat.
2. MASSIVE_API_KEY rotation (outstanding since 2026-06-04) → same `.env` hygiene.

## Hard constraints (unchanged, chain-wide)

`LiveTradingNotEnabled` untouchable; ORATS + `ORATS_BASE_URL` untouched; costs.yaml
untouched; no credential values anywhere; no Claude trailers; "advancement gate"
terminology; hermetic CI (network scripts operator/Lead-run, never in CI);
deterministic; root CLAUDE.md only the LOCK-028 one-line amendment; prereg-first
git order for PR-3/PR-4; FAIL is a publishable campaign outcome.

## Done means

Four PRs merged in order, each with Auditor PASS on record; paper engine scheduled
and logging (LIVE or DEGRADED per creds); campaigns #4/#5 verdicts + cemetery +
manifest recorded; MASTER_LOG one section per PR; final summary section listing:
paper-protocol status, campaign verdicts, anything PENDING-CREDS, and the
auto-expiry of LOCK-029.

---
*Origin: operator 2026-06-08 — "I just want to get started paper trading so I will
give you full autonomy but I want it done in claude code ultracode." Bounded per
LOCK-029; live trading explicitly NOT included.*
