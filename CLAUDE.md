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
- ORATS = options/IV-surface data; Massive = canonical underlying bars. Research reads the
  S3 research lake EXCLUSIVELY — no ORATS/Massive API calls on the research path; vendor
  data enters only via operator-run bulk-file mirrors (LOCK-048 am-001 A1). Strikes-chain
  membership is predicate-derived from the coverage manifest, not a hardcoded allowlist
  (LOCK-048 D2). Never introduce Polygon/ThetaData. UW is capture-dependent (no historical
  API). LOCK-033 was never written and is VACATED (LOCK-050 D4.1).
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

Build-time PR scope for swarm Lead sessions is a **separate** surface (LOCK-042
§D11 "Sense 2"). Its canonical list lives in `.claude/guild_allowlists.yaml`,
enforced by `.claude/hooks/guild-check.sh`; it is deliberately NOT mirrored here
(LOCK-042 §D3 forbids an inline path list). `.github/**`, `.claude/**`,
`CLAUDE.md`, and `optionsr_logs/decisions/**` are denied to every Lead identity
and to every quant `write_scope` — the enforced may not edit the enforcer
(LOCK-040 amendment 003 §A1/§A2).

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
- The 30 LOCK-023 v1 strategy charters: CLOSED as historical. Their
  `feature_registry/strategy_charter/` YAMLs remain hash-pinned in
  `optionsr_logs/decisions/lock_manifest.txt`, and no v1 pin has been revised
  since 2026-06-03 (`8fddab0`) — before Charter v2 was etched (`d5cf9c5`).
  This is a v1-only claim. The v2 etchings in
  `feature_registry/strategy_charter_v2/` are LIVE and their manifest pins ARE
  revised by ratified re-etch (`37c8547`, `ca010ed`, `06298fe`).
  "Hash-pinned" means every revision is recorded and cited (LOCK-040 am-004),
  never that a pin can never change.
- All promotion status: every v2 system begins at RESEARCH.

## Session checkpoint protocol
- Session end: append to `optionsr_logs/MASTER_LOG.md` a single section
  summarising what changed in code, what changed in `feature_registry`, what is
  still in `docs/indicators/discovery_inbox.md`, and what hypotheses are still
  in queue. (claude-mem captures observations automatically via hooks; the
  `claude-mem checkpoint` CLI subcommand no longer exists — verified against
  v13.10.2 on 2026-07-12.)
