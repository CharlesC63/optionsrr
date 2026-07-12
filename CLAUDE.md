# OptionsRR — Session Start Brief (Charter v2, LOCK-034)

**Mission:** an autonomous quantitative options hedge fund — research → hypothesis →
prereg → backtest → deterministic gate → Board → paper trading (Alpaca) → live trading
(tastytrade, human-gated behind reserved LOCK-029) — plus a chartered
**discretionary-support branch** (dashboard + scanner + alpha mining,
`docs/architecture/discretionary_support.md`).

You are working on OptionsRR. Before doing anything in this repo, do exactly this:

1. Read `docs/architecture/three_groups.md`.
2. Read `docs/sleeves/catalog.md` (the 4 holding-period books + system rosters).
3. Read `docs/signals/catalog.md` (the 6 signal sleeves + division-of-labor table).
4. Read `docs/indicators/catalog.md` (13 TOS + 8 TSP clean-room indicators).
5. Read the three most recent `optionsr_logs/decisions/LOCK-*.md` files.
6. Read `docs/manual/OptionsRR_CLAUDE_MANUAL.md` if you have not already in this session
   (note its Charter v2 amendment banner — LOCK-034 supersedes parts of §1/§2/§6/§15).
7. Summarise in 3 sentences: which systems are currently `current_live`,
   which are `current_paper`, which are RESEARCH, and what the most recent LOCK changed.

## Hard rules (do not relitigate)
- 4 holding-period books (H0/H1/H2/H3) with FIXED system rosters (LOCK-034 D1),
  6 signal sleeves, 21 clean-room indicators (13 TOS / 225 sub-parts + 8 TSP / 112).
  No silent additions; roster changes only via LOCK.
- Four-metric ship rule: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0,
  as operationalized by LOCK-027 (constants live ONLY in `lib/afml/gates.py`).
- System primaries are rule-based composite scores from the operator's verified systems
  (LOCK-034 D2); indicator sub-parts are meta-labeler confirmation features only.
- AFML pipeline per `OptionsRR_CLAUDE_MANUAL.md` §5 (as amended by LOCK-027). Locked params.
- Three groups, three legal interfaces. No cross-talk except via `models/registry.yaml`,
  `LOCK-NN.md`, and `@stable_contract`.
- Broker: **live = tastytrade** via the pinned `tastytrade` SDK (LOCK-028; cert
  hard-assert; no live path without LOCK-029). **Paper = Alpaca paper venue**
  (LOCK-034 D4; paper keys + paper-endpoint hard-assert only). `ib_async`/IBKR retired;
  never `ib_insync`.
- ORATS = options/IV-surface data; Massive = canonical bars (per pending LOCK-033 universe
  expansion). Never introduce Polygon/ThetaData. UW is capture-dependent (no historical API).
- The discretionary-support branch is recommendations-only: read-only data access, no
  broker credentials, no write path into registry/loop/cemetery (LOCK-034 D7).
- `mypy --strict` runs only on `src/optionsr/contracts.py`.

## Verification protocol (K46 / D48 — four-probe)

Before declaring any repo path, file, or symbol absent — in a fugu claim,
expert claim, or self-generated audit — the agent MUST run **all four probes**
and confirm all four return empty. One narrow negative is not sufficient.

1. **Exact path** as cited: `ls -la <exact-path>`
2. **Broad basename** search: `find . -name <basename> -not -path './.git/*'`
3. **Broad parent-dir** search: `find . -name <parent-dir> -type d -not -path './.git/*'`
4. **Symbol grep**: `grep -RHn "<exported-symbol>" src/ tests/ scripts/ docs/`

Only when all four return empty may a path be declared absent.

**Conflict-resolution rule.** When the agent and fugu (or an expert) disagree
on a repo fact, fugu is presumed correct until the four-probe negative is
complete. The agent does not publish a contradicting verdict on a single
negative probe.

**Auto-invalidation rule.** If any agent-vs-fugu (or agent-vs-expert)
disagreement is later revised after four-probe verification, the Lead prompt
(or checkpoint, or audit) drafted on the original verdict is automatically
invalidated and must be redrafted. No partial patches.

**Positive-claim companion.** This is the negative-claim counterpart to the
S1 rule: every *positive* file/line claim requires a `grep -Hn` citation.
Every *negative* absence claim requires all four probes above.

**Origin.** D48 (2026-06-26 M1.3 R1 invalidation) + K46 (Charter v2). Closes
K46 by inscribing here per M13 FUGU R2 delta patch, `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md:25`.

## Authority & write_scope

Authority is defined per-quant by `quants/<id>/charter.yaml` (LOCK-040). Each
charter declares one of four authority classes — `deterministic`, `hybrid`,
`llm_advisory`, `operator` — and an explicit `write_scope` glob list.

Per-quant write_scope is enforced at two points: a local pre-commit hook and a
GitHub Actions CI workflow (LOCK-041).

Operator-only paths (no quant may write to them under any authority class) are
listed in **LOCK-040 §D4**. That list is the canonical source; do not duplicate
it here.

Quant onboarding: `scripts/new_quant.sh <id>` (LOCK-041 §D5).

## Guild allow/deny

The six guilds (`lead-a`, `lead-b`, `lead-c`, `lead-platform`, `lead-infra`,
`lead-runtime`) have explicit allow/deny path globs enforced by
`.github/workflows/guild_hook.yml` (A1.3 swarm firewall) and the YAML at
`.claude/guild_allowlists.yaml`. CLAUDE.md is the source of truth for the
glob lists below — any drift between this section and the YAML fails CI.

**Quant guilds (`lead-a`, `lead-b`, `lead-c`) share a single allow/deny set:**

- Allow: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`,
  `src/optionsr/indicators/**`, `feature_registry/**`,
  `notebooks/research/**`
- Deny: `src/optionsr/agents/**`, `infra/**`, `models/registry.yaml`

**Platform guild (`lead-platform`):**

- Allow: `src/optionsr/contracts.py`, `src/optionsr/lib/**`
- Carve-outs (intentional audited additions, NOT silent allows):
  src/optionsr/agents/swarm/**

**Infra guild (`lead-infra`):**

- Allow: `infra/**`, `models/registry.yaml`

**Runtime guild (`lead-runtime`):**

- Allow: `src/optionsr/agents/**`

The CI test `tests/swarm/test_allowlists_match_claude_md.py` enforces that
every allow/deny glob above appears verbatim in this section as a
backtick-quoted token AND in the YAML guild it maps to. Any addition or
removal MUST land in both files in the same PR.

## Carry-forward (preserved)
- The clean-room indicator layers `optionsr.indicators.tos` (13/225) and `.tsp` (8/112),
  look-ahead-free by CI. The legacy OptionsR 9-indicator layer is frozen for dead-campaign
  consumers only.
- `config/costs.yaml` (LOCK-005).
- `data/cemetery.parquet` (dead hypotheses; moratoria attach to edge/signal ids and are
  enforced regardless of taxonomy — check it before proposing experiments).
- AFML locked methodology (triple-barrier params, CPCV split, weights, DSR formula) as
  amended by LOCK-027.

## Retired by Charter v2 (LOCK-034)
- The 12 chart-timeframe sleeves (A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M) —
  provenance alias table in `docs/sleeves/catalog.md`.
- The 30 LOCK-023 v1 strategy charters: CLOSED as historical (still hash-pinned,
  untouched); v2 etchings live in `feature_registry/strategy_charter_v2/`.
- All promotion status: every v2 system begins at RESEARCH.

## Session checkpoint protocol
- Session end: append to `optionsr_logs/MASTER_LOG.md` a single section
  summarising what changed in code, what changed in `feature_registry`, what is
  still in `docs/indicators/discovery_inbox.md`, and what hypotheses are still
  in queue. (claude-mem captures observations automatically via hooks; the
  `claude-mem checkpoint` CLI subcommand no longer exists — verified against
  v13.10.2 on 2026-07-12.)
