# LOCK-048 — Quant-Army activation (ephemeral N-quant model) + ORATS strikes-universe expansion

**Status:** STAGED DRAFT — awaiting operator ratification (GATE 1 of the
2026-07-10 autonomous-loop build). Per D40/D55 the agent stages; the operator
hand-commits the ratified LOCK into `optionsr_logs/decisions/` and appends its
hash to `lock_manifest.txt`. This file carries NO authority until then.

**Drafted:** 2026-07-10 (build session, D55 commit seam)
**Number provenance:** LOCK-046 is the highest on disk; LOCK-047 is reserved by
reference for the Data Validation Doctrine (LOCK-045_amendment_002:127-128,
148-149; LOCK-045_amendment_003:51-52); LOCK-044 is reserved by LOCK-043:410.
048 is the next unreferenced number (verified by decisions/ listing + grep,
2026-07-10).

---

## Decision 1 — Ephemeral N-quant model is the production research population

1. The research population is the Quant Army of **ephemeral quants** exactly as
   chartered: N spawned per cycle by the deterministic Quant Runner, N=3
   initial, hard concurrency cap 3, book round-robin over the active books
   (H1/H2/H3; H0 data-blocked), zero persistence across cycles, memo as the
   only durable artifact, spawn-stamp identity
   (`docs/master_plan/QuantArmyCharter_v1_1.md` §3.4, §5.1-§5.4;
   MASTER_PLAN_v2.md §4.2:794-804).
2. This SUPERSEDES the persistent-registry single-quant experiment as the
   generative path. The legacy single-Hypothesis-Agent M3 call-site
   (MASTER_PLAN_v2.md §4.2:806-810 "interim placeholder") is replaced by the
   Quant Runner (`src/optionsr/agents/research/quant_runner.py`, built this
   session).
3. `quants/_registry.yaml` remains the registry of DURABLE quant identities
   (operator-created via `scripts/new_quant.sh`, LOCK-041 §D5). Ephemeral
   cycle-quants are NOT registered there — their identity contract is the
   spawn stamp, persisted with the memo artifacts. Rationale: Charter §5.4
   makes ephemerality deliberate (no accumulated bias, reproducible cycles);
   a registry row per ephemeral spawn would rebuild the persistence the
   charter forbids.
4. **hermes** (`quants/_registry.yaml:3-9`): `authority_class` is corrected
   `llm_advisory` → `hybrid` per the operator ruling of 2026-07-10 (carried in
   the build directive §2C/§5: "quants/_registry.yaml still hermes:
   authority_class: llm_advisory — operator ruled hybrid"). This resolves the
   template tension flagged by the fugu audit (llm_advisory quants may not
   commit strategy code — `quants/_template/README.md.template:53-54` — which
   contradicted hermes's chartered mission). Classes per LOCK-040 §D2; all
   LOCK-040 §D4 write_scope invariants and §D6 LLM authority boundaries are
   UNCHANGED and bind hybrid quants fully.

## Decision 2 — ORATS strikes universe: predicate-derived, not hardcoded

1. The `strikes` (option chain) dataset in the research lake is expanded from
   the 22-ETF `CHAIN_UNIVERSE` allowlist (`src/optionsr/data/orats_lake.py:105-113`)
   to the FULL optionable market, materialised by transcoding the vendor-mirror
   ORATS SMV daily strikes files
   (`s3://optionsrr-703-research-569016464204/orats/smv_strikes/{YYYY}/`,
   2007→2026, ~5,800 names/day) into the reader's existing MonthPartition shape
   (`historical/{ticker}/strikes/yyyy=YYYY/mm=MM/…`). Transcoder:
   `src/optionsr/ingest/orats/strikes_transcode.py` (PR #200), schema pinned to
   the existing lake contract
   (`optionsr_logs/build_2026_07_10/O0_SCHEMA_CONTRACT.md`).
2. The `orats_lake.py:97-103` doctrine comment ("single names carry dailies
   only") is FALSIFIED by the raw data (2024-01-02 probe: 5,790 distinct
   tickers with full chains) and is superseded: single names were never
   chain-less, they were simply never transcoded.
3. Chain membership becomes **predicate-derived**: a ticker is chain-bearing
   for a request iff it has ≥1 transcoded strikes partition per the coverage
   manifest (`orats/_manifests/strikes_universe.parquet`, written by the
   transcoder). `NonChainTickerError` continues to fire — but only for
   genuinely-absent chains. Research-universe membership additionally applies
   the constitutional `liquid_priced` predicate (close ≥ $10 AND trailing-W
   mean dollar-volume ≥ $10M, W∈[20,60] default 21, QuantArmyCharter §6.1)
   evaluated as-of each date — the universe stays point-in-time and
   survivorship-honest.
4. The hardcoded 22-ETF frozenset is retired as a MEMBERSHIP gate. The 22 ETFs'
   legacy REST-built partitions remain byte-untouched (the transcoder lists and
   skips them; divergence analysis in O0_SCHEMA_CONTRACT.md).
5. Working window first: 2022-01→current transcodes before the first cycle;
   2007→2021 is a background backfill gated on the GATE-2 budget proceed.
   **Caveat (red-team, operator-accepted):** until the deep backfill lands, the
   working window reintroduces universe survivorship bias (only names optionable
   during 2022+ appear); FIRST_CYCLE_EVIDENCE.md must carry this caveat.

## Evidence

- Bucket probe 2026-07-10: `orats/smv_strikes/` 2007→2026 daily zips; 2024-01-02
  = 5,790 distinct tickers (build directive §2B; fugu audit stage_s3_probe).
- Schema validation: SPY 2024-01-05 SMV→lake transform vs legacy partition —
  bid/ask/OI/volume exact, greeks ≤3e-7, mid_iv divergence bounded to
  zero-bid-IV rows and characterized (O0_SCHEMA_CONTRACT.md).
- Transcoder + rails: PR #200 (12 hermetic tests: R3 resume, forbid-window,
  R4 budget halt, legacy protection, wide-chain round-trip).
- QuantArmyCharter_v1_1.md §3.1 (six-tool contract), §5 (spawn semantics),
  §6.1 (liquid_priced) — operator-confirmed 2026-06-20.

## Conditions

1. No paper/live authority is granted by this LOCK; it governs research
   population + data-universe membership only. LOCK-029 remains reserved.
2. Roster/threshold doctrine unchanged: four-metric gate constants live only in
   `lib/afml/gates.py` (LOCK-027); book rosters fixed (LOCK-034 D1).
3. The Quant Runner spawns with the six-tool contract enforced in code
   (allowlist harness + budget ceiling per rails R4/R7 of the build directive).
4. Any change to N, the concurrency cap, or the liquid_priced thresholds
   requires a LOCK amendment (Charter §5.2, §6.3).

## Signatures

- Operator: ____________________ (ratifies by hand-commit per D40/D55)
- Drafted by: build session 2026-07-10 (Claude, D55 seam), staged only.
