# PR-Autonomous-Team-Wiring — switch the loop ON: Claude quant/dev/Board agents research options EDGES (ORATS vol-pricing + UW dealer-flow + TOS confirmation) over the backtest lake → validate → report → paper (NO live)

**Branch:** `feat/autonomous-team-wiring` off `main` (which has `#123` — the LOCK-030 loop skeleton — at `ad4eda5`). Isolated worktree. **PR vs `main`; operator merges — do NOT self-merge.**

## What this PR does

Turns the merged-but-inert research loop into a **running autonomous agent team.** Today `scripts/research/run_loop_cycle.py` exits with `return 2` ("no production campaign runner is wired"). This PR injects the real components into `LoopConfig` so the team runs a full cycle on its own:

**quant proposes an edge → dev/engine tests it over the backtest data → deterministic gate decides → 3-Opus Board signs off → an edge report is written → survivors self-promote to `current_paper`.**

No live-order path, ever. The scheduler still ships disabled; the operator arms it.

## Research substrate — the options EDGE-DESIGN framework (operator, 2026-06-08; NOT "just TOS")

An edge = a recurring options mispricing that pays after costs. The quant agent proposes edge hypotheses across **three mispricing sources**. TOS indicators are ONE *confirmation-signal* family within this — not the whole substrate.

1. **Vol-pricing edges (ORATS lake):** IV/Fcst mean-reversion (>1.30 short premium / <0.85 long premium); `ivPctile1y` extremes (>95 short-vol); term-structure inversion → calendars (iv30 > iv60); skew/slope steepening vs positioning.
2. **Dealer-flow edges (Unusual Whales GEX/flow):** call-wall break (gamma squeeze) & put-wall hold; net-γ regime flip → vol expansion; charm-imbalance direction; repeated-hits-at-wall + GEX confluence.
3. **Behavioral / multi-signal confluence:** triple-cheap (long-premium) & triple-rich (short-premium) stacks; post-event vol-carry; cross-asset / sector dispersion.

**Boundaries:** exclude `src/optionsr/indicators/tsp/` (TrendSpider) entirely. **0DTE / intraday-charm / time-of-day edges are the deferred "next frontier" (0DTE paused)** — research EOD/swing edges for now. Data = the ORATS backtest lake + Massive underlying bars + the captured UW GEX/flow history. An edge whose trigger data is NOT in the historical store is logged to `optionsr_logs/discovery_inbox.md` (blocked-on-capture) rather than half-tested. Prior failed campaigns are set aside, but the **cemetery guard stays** (never re-test a buried edge). **Every edge gets a written report, pass or fail.**

## Edge spec — the operator's operationalize template (each `Hypothesis` carries this)

A `Hypothesis` is a fully-specified edge, not a vibe:

- **mechanism** — one sentence: WHY the mispricing exists (vol mistake / dealer mechanic / behavioral). REQUIRED — no mechanism ⇒ no campaign (enforced by `Hypothesis.__post_init__`).
- **trigger** — exact ORATS/UW query + threshold.
- **confirmation** — which other signal family must agree (a TOS indicator or a GEX state slots in HERE).
- **structure** — exact options trade (DTE, spread type, short/long deltas, width).
- **stops/targets** — precise (e.g. STOP −50% debit, SCALE +55%, force-close 5 DTE).
- **sample_target** — instances before claiming edge (≥25).

These map onto `Hypothesis.mechanism` + `Hypothesis.params{edge_id, trigger, confirmation, structure, stops, sample_target}`.

## Seed backlog (commit as `optionsr_logs/research/EDGE_BACKLOG.md`; agent draws + refines from it; fold into `EDGE_RESEARCH_CHARTER.md` if present)

The 12 framework edges: (1) IV/Fcst mean-reversion, (2) `ivPctile1y`>95 short-vol, (3) term-structure → calendar, (4) skew + positioning credit spread, (5) net-γ regime flip, (6) put-wall hold, (7) call-wall break squeeze, (8) charm direction, (9) triple-cheap long premium, (10) triple-rich iron condor, (11) post-event short-vol carry, (12) repeated-hits + GEX. The agent picks the next un-cemeteried edge, sharpens its mechanism/trigger, and proposes one per cycle.

## Task 0 — preconditions
Confirm on `main`: `src/optionsr/agents/research/**` (LOCK-030), `lib/afml/gates.py`, `optionsr.data.orats_lake`, the ORATS/Massive loaders, the UW/GEX feature path, and `src/optionsr/indicators/**`. `LiveTradingNotEnabled` untouched; no live-order path exists; the no-handrolled-gates tripwire stays green.

## Task 1 — Quant agent: `ClaudeHypothesisAgent`
Implement the `HypothesisAgent` protocol — `propose(*, backlog, cemetery_signal_ids) -> Hypothesis | None` — Claude-backed (lazy-import `anthropic`; key from `~/.optionsrr/.env` via `agents/research/auth.py`; never logged). Draws the next edge from the EDGE_BACKLOG (the framework above), fills the full edge spec, and returns `None` if it cannot state a mechanism or if the edge `signal_id` is cemeteried. Zero trading authority — it proposes; the deterministic gate disposes.

## Task 2 — Dev/engine: `CampaignRunner` (`src/optionsr/agents/research/campaign_runner.py`)
`run(hypothesis, *, regime_conditioning) -> CampaignResult` over the historical data the edge needs — ORATS lake (IV/Fcst, `ivPctile1y`, skew, term structure), Massive bars (underlying), and the captured UW/GEX-flow history (dealer-flow edges). REUSE the proven PR-3 lake/gate machinery + `lib/afml`. Build the per-event series for the edge's exact trigger + structure on a **discovery window** + a disjoint **OOS window** (assert no overlap both directions, #113); the Stage-A drift-null binomial `binom_p`; the per-cell grid for BH-FDR. Return `net_pnls / edges / event_times / oos_net_stopfill / oos_event_times / binom_p / cells`. The runner **NEVER computes a verdict** — the loop routes through `evaluate_gate` (lib/afml). Deterministic; costs per `config/costs.yaml` (untouched, LOCK-005). If the edge's trigger data is not in the historical store, return a `blocked-on-data` result (no fabricated test) so the loop records it to `discovery_inbox` instead of cemeterying it.

## Task 3 — Governance: `ClaudeBoardReviewer` ×3 (auditor / tester / risk)
Implement `BoardReviewer.review(*, role, context) -> BoardVerdict` per Group-C Opus role, Claude-backed, independent + read-only: PASS / CONCERNS / FAIL with a rationale + `report_uri`. Veto-only — consulted only on a gate-ADVANCE survivor (the loop already enforces this) and can never overturn a deterministic FAIL. A reviewer error/raise → `errored=True` → critical halt (already wired). Reports under `optionsr_logs/audits/`.

## Task 4 — Edge report for EVERY campaign (calibration-log format; operator requirement)
`optionsr_logs/reports/EDGE_<edge_id>_<date>.md`, pass OR fail: the edge spec (mechanism / trigger / confirmation / structure / stops); the historical **gate** metrics (AUC / path-IC / DSR / Sharpe) over the discovery + OOS windows; n instances; estimated-vs-realized hit-rate and EV-after-costs **for the historical sample**; the gate verdict; the Board verdicts (if reached); and the outcome (cemeteried / promoted-to-paper-for-forward-test / blocked-on-data). State explicitly that the **forward 25+-instance calibration is the paper-trading phase** that begins only after promotion to `current_paper` — the historical gate is necessary, not sufficient. FAIL is a first-class, publishable report.

## Task 5 — wire `run_loop_cycle.py` (still DISABLED by default)
Replace the `return 2` stub: when armed, construct the real `LoopConfig` — `hypothesis_agent=ClaudeHypothesisAgent`, `campaign_runner=CampaignRunner`, `reviewers={auditor,tester,risk → ClaudeBoardReviewer}`, `promote_fn=scripts.promote.promote`, `gate_fn=evaluate_gate` (default), `controls=SafetyControls(...)`, `backlog=<EDGE_BACKLOG>`, the dirs, `cemetery_path`, `trial_increment_fn` (manifest +1), `prereg_commit_fn` — and call `run_cycle` (one cycle) / `run_loop`. **Keep disabled-by-default** (enable flag/env), the kill-switch, the per-period cap, and the launchd plist `.disabled`. Landing this PR must still be unable to run a cycle without the operator's explicit arm.

## Task 6 — Tests (hermetic; safety invariants stay load-bearing)
With stub agents + tiny lake/UW fixtures (no network, no Claude, no key): a full cycle runs end-to-end and routes correctly — FAIL → cemetery row + report (no Board); UNDERPOWERED → no cemetery, no promote; blocked-on-data → discovery_inbox, no cemetery; ADVANCE + unanimous Board → `current_paper` promote (slot + `initiated_by` hardcoded) + report; Board CONCERNS/FAIL or reviewer error blocks/halts. Re-assert: the loop never reaches `current_live`; the gate is binding; no hand-rolled gate literals; scheduler disabled-by-default. The REAL Claude+lake+UW path is exercised only by the operator smoke (Task 7), NEVER in CI.

## Task 7 — Operator-run supervised smoke (NOT CI)
Provide `scripts/research/smoke_one_cycle.py` the OPERATOR runs once — armed, real Claude agents + real lake/UW — to watch one full cycle: propose edge → test → report → gate → (Board) → paper-or-cemetery. The Lead does NOT run it (needs the key + network). Document it in `docs/architecture/autonomous_loop.md`.

## Safety invariants (carry from LOCK-030; must stay test-enforced)
`current_paper` ONLY (no `current_live`; promote.py fail-closed allowlist untouched); deterministic gate via `lib/afml` is binding; Board unanimous + veto-only; scheduler ships disabled; no live-order / broker path reachable from `agents/research/`.

## Hard constraints
No Claude trailers; "advancement gate" terminology; `ORATS_BASE_URL` + `config/costs.yaml` untouched; gates via `lib/afml` only (tripwire green); cemetery checked before every proposal; trial manifest +1 per campaign; prereg-first for any campaign the loop runs; hermetic CI (Claude / network scripts operator-run, never in CI); `LiveTradingNotEnabled` untouchable; root `CLAUDE.md` untouched.

## Done means
The loop runs a full **supervised** cycle end-to-end over the edge framework; every edge writes a calibration-format report; survivors self-promote to `current_paper` (paper only); scheduler still disabled; 9/9 CI green; PR vs `main` awaiting operator merge.

**Operator items:** (1) rotate + place `ANTHROPIC_API_KEY` in `~/.optionsrr/.env`; (2) confirm UW/`MASSIVE_API_KEY` creds for the live smoke; (3) arm the loop to run the Task-7 smoke.

---
*If the single PR runs too large, split at the natural seam: land the deterministic `CampaignRunner` + EDGE_BACKLOG + reports first (Tasks 2/4 — fully CI-testable, no Claude), then the Claude agents + wiring (Tasks 1/3/5). One open PR at a time either way.*
