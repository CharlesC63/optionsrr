# Autonomous Foundation Roadmap — agent teams, broker, and the green-light ladder (v1.0, 2026-06-08)

**Operator directive (2026-06-08):** complete the foundation of the autonomous hedge
fund — dev agents build the platform; quant agents autonomously research and validate
strategies once the testing stack has the green light. Broker changes from
Interactive Brokers to **tastytrade**.

## The green light, defined (no vibes)

The testing stack is green-lit when ALL of: (1) LOCK-027 machinery merged — DONE
(#115); (2) campaign #4 (near-miss OOS) completes on the corrected gates — exercises
the full pipeline end-to-end; (3) campaign #5 (structural levels) completes —
exercises a fresh-mechanism campaign including discovery/OOS quarantine; (4) the
auditor-agent replication harness reproduces one campaign's numbers independently
(the 2026-06-07 manual audit, automated). After that, quant agents may run the
research loop autonomously *within the governance spine below*.

## Phases (one PR at a time, in this order)

- **Phase 1 — Broker foundation** (`PR-Tastytrade-Broker-Foundation`): LOCK-028
  broker amendment (IBKR/`ib_async` → tastytrade), `BrokerAdapter` stable contract,
  tastytrade adapter (cert/sandbox-enforced), secrets hygiene, order-mechanics
  round-trip in sandbox, DXLink quote streamer smoke test. **No live-order code path
  exists after this PR** — it raises until LOCK-029.
- **Phase 2 — Agent orchestration** (`PR-Agent-Orchestration`, handoff written after
  Phase 1 lands): the agent team (below) as long-running processes/launchd jobs under
  `src/optionsr/agents/`, with the campaign queue, audit hooks, and registry wiring.
- **Phase 3 — Automated paper protocol**: signal engine fires the validated setups →
  quotes captured at signal time via DXLink (prod, read-only) → simulated fills
  logged to `data/paper/trades.csv` → Wilson N=50/100 evaluation automated.
  Sandbox fills are fake/instant — sandbox is for ORDER PLUMBING tests only; the
  honest paper record uses real-time quotes with our own fill model.
- **Phase 4 — Live enablement** (not scheduled): requires ≥1 strategy through the
  full ladder (Stage-A → Stage-B/minBTL → OOS → paper Wilson-pass at N≥50), a
  LOCK-029 live-risk charter (position caps, daily loss limit, max contracts,
  kill-switch, circuit breakers), and explicit operator activation. Nothing in
  Phases 1–3 may place a live order.

## The agent team (maps onto the existing three-group architecture)

**Dev agents (build/maintain — the existing guild lanes):**
- *Platform*: contracts (`BrokerAdapter`, `@stable_contract`), `lib/**`, CI, the
  no-handrolled-gates tripwire. 
- *Infra*: secrets management (broker creds in env/keychain → AWS Secrets Manager
  when deployed), schedulers, `models/registry.yaml` via promote.py only.
- *Runtime*: broker adapter, OMS, account/risk daemon, the paper-fill engine.

**Quant agents (the autonomous research loop):**
- *Hypothesis agent* — drafts mechanism-statement preregs from the charter backlog
  (`EDGE_RESEARCH_CHARTER.md`) + `docs/indicators/discovery_inbox.md`, checks
  `data/cemetery.parquet` and CLOSED families first. Output: a prereg DRAFT.
- *Campaign executor* — runs an APPROVED prereg end-to-end (the role the Claude Code
  session plays today): prereg commit first, engine, run, verdict, cemetery,
  manifest +1.
- *Auditor agent* — independently replicates every campaign's headline numbers from
  raw parquet with standalone code (the 2026-06-07 audit pattern); a campaign is not
  recordable until replication matches. Also runs the false-negative power check on
  every new gate configuration.
- *Promotion agent* — moves survivors through paper → advancement strictly via
  `lib/afml/gates.py` + Wilson rule; writes to the registry only through promote.py.

**Governance spine (HUMAN — cannot be delegated, ever):**
1. Operator approves every campaign prereg (one paste/click). Agents draft; you arm.
2. Operator merges every PR (existing rule).
3. Any LOCK/charter change requires the operator tagline.
4. Live trading: every enablement, every risk-limit change, every kill-switch reset
   is operator-only. The oversight layer (Cowork) audits transcripts and disk, holds
   the rigor line, and maintains memory — it never holds credentials and never
   places orders.

## Broker decision (LOCK-028, recorded in Phase 1)

tastytrade replaces IBKR. Rationale: options-first broker, native SPX 0DTE support,
official sandbox environment, OAuth2 + DXLink streaming, commission cap structure
favorable for verticals. Consequences: `ib_async` rule retired with IBKR (the
"never `ib_insync`" lesson generalizes: pin the SDK, audit its session handling);
SDK = `tastytrade` (tastyware, typed/async, OAuth auto-refresh ≥12.0) pinned;
**ORATS remains the options-analytics source (FINAL)** — tastytrade is execution +
account state + real-time quotes, not the research data layer. Future cost-model
work may add tastytrade commissions ($1/contract open, capped, + fees) via its own
LOCK against LOCK-005's `config/costs.yaml` — documented, not changed silently.

## Credential hygiene (standing, after the 2026-06-08 exposure)

Broker OAuth client ID + secret were displayed in a chat screenshot → treated as
COMPROMISED → operator deletes that OAuth app and recreates. Rules: creds live in
env (`.env` git-ignored; `.env.example` with placeholders committed) or OS keychain;
never in chat, screenshots, repo, or logs; adapters must never log token material;
sandbox and prod credentials are separate apps. Same standing rule as the Massive
key (rotation STILL outstanding) and the 2026-05-29 GitHub PAT.
