# FUGU First Fully-Autonomous Hermes Cycle Runbook

This runbook assumes `FUGU_RETIREMENT_PLAN.sh` and `FUGU_BUILD_PLAN.md` have landed through operator-approved PRs. It is not valid against the current repo without those builds.

## Preconditions

1. Repo clean except intentional runtime artifacts:
   ```bash
   git status --short
   git rev-parse --short HEAD
   ```
2. `quants/hermes/charter.yaml` exists and assigns hermes a research family/book.
3. H1/H2/H3 charters exist; production loop no longer points at `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`.
4. Current lake facade works against `optionsrr-703-research-569016464204` for:
   - Massive stocks intraday/daily as needed,
   - Massive indices intraday/daily as needed,
   - ORATS options EOD strikes/summaries/cores as needed.
5. `data/cemetery.parquet`, retest queue, discovery inbox, edge backlog, generated registry/rejections have been archived/reset per build card B10.
6. A1 reporting is implemented at `optionsr_logs/reports/promotion/<strategy>/A1.md`.
7. L1→L6 paper orchestrator exists and is tested with fake adapter.
8. Credentials are available in environment or `~/.optionsrr/.env`:
   ```bash
   ANTHROPIC_API_KEY=...
   AWS_PROFILE=...                 # or normal AWS credential chain
   OPTIONSRR_RESEARCH_BUCKET=optionsrr-703-research-569016464204
   ALPACA_PAPER_API_KEY=...
   ALPACA_PAPER_API_SECRET=...
   TT_CERT_CLIENT_ID=...            # if tastytrade cert verification is part of preflight
   TT_CERT_CLIENT_SECRET=...
   TT_CERT_REFRESH_TOKEN=...
   ```

## Environment

Use the repo root and source layout:

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
export PYTHONPATH=src
export OPTIONSRR_RESEARCH_BUCKET=optionsrr-703-research-569016464204
export RESEARCH_MIRROR_DISABLED=0
export RESEARCH_LOOP_PROMOTION_CAP=1
```

If the post-build governor still uses explicit policy env vars, set them once in a checked/ratified config or deployment environment, not by per-cycle operator typing:

```bash
export RESEARCH_LOOP_ENABLED=1
export HYPOTHESIS_GENERATIVE=1
```

## Preflight checks

```bash
# Doctrine/surface sanity
~/.local/bin/uv run --no-sync python -m pytest \
  tests/lib/test_buckets.py \
  tests/quants \
  tests/agents/research \
  tests/agents/broker \
  -q

# Lake read smoke (replace script/module with built facade smoke)
~/.local/bin/uv run --no-sync python - <<'PY'
from datetime import date
from optionsr.data.query_lake import QueryLake
lake = QueryLake(prefer_cache=True)
print(lake.stocks('SPY', date(2024,1,2), date(2024,1,5)).head())
print(lake.indices('^SPX', date(2024,1,2), date(2024,1,5)).head())
print(lake.strikes('SPY', date(2024,1,3)).head())
PY

# Model routing smoke
~/.local/bin/uv run --no-sync python - <<'PY'
from optionsr.agents.research.auth import active_model
print('hypothesis_agent', active_model('hypothesis_agent'))
print('board_reviewer', active_model('board_reviewer'))
PY
```

## Run hermes research cycle

The post-build cycle command should be one command, no interactive typing:

```bash
PYTHONPATH=src ~/.local/bin/uv run --no-sync python scripts/research/run_loop_cycle.py --quant hermes --autonomous-once
```

Expected stages:

1. hermes loads `quants/hermes/charter.yaml`.
2. hermes builds current-lake inventory.
3. hermes generates a hypothesis with no curated backlog/operator seed.
4. memo composer writes hypothesis memo.
5. campaign runner backtests through current `QueryLake`/generic sim.
6. deterministic four-metric gate runs.
7. generated-family manifest reads fail-closed before gate and increments after gate.
8. Fable 5 Board reviews; hash-logged record is written.
9. A1 report is emitted at `optionsr_logs/reports/promotion/<strategy>/A1.md`.
10. strategy promotes to `current_paper` only; no live path reachable.

## Verify A1 and promotion

```bash
find optionsr_logs/reports/promotion -maxdepth 3 -type f -name A1.md -print -exec sed -n '1,120p' {} \;
grep -n "current_paper" -n models/registry.yaml
cat optionsr_logs/research/auto_promo/HASHLOG.txt 2>/dev/null || true
```

## Start paper trading after verification

Only after A1 is present and operator/governor policy allows paper:

```bash
# Add/promote strategy to paper allowlist through the legal writer, not manual edit.
PYTHONPATH=src ~/.local/bin/uv run --no-sync python scripts/promote.py \
  --slot current_paper \
  --key <strategy_id> \
  --artifact-uri <artifact_uri_from_A1> \
  --lock-ref LOCK-034 \
  --initiated-by research_loop \
  --promoted-by <AUTO-PROMO-id> \
  --metric sharpe_oos=<value> \
  --metric dsr_oos=<value> \
  --metric pbo=<value> \
  --metric n_events_oos=<value> \
  --artifact-sha256 <name>=<sha256>

# Run paper ladder once (post-build command name may differ).
PYTHONPATH=src ~/.local/bin/uv run --no-sync python scripts/broker/run_paper_ladder.py --once --venue alpaca-paper

# Verify L5/L6 state.
PYTHONPATH=src ~/.local/bin/uv run --no-sync python scripts/broker/report_state.py --strategy <strategy_id>
```

## Emergency stops

```bash
# Research loop stop
mkdir -p optionsr_logs/research
touch optionsr_logs/research/KILL

# Broker ladder stop (post-build; exact file per L6 design)
mkdir -p optionsr_logs/runtime
touch optionsr_logs/runtime/BROKER_KILL
```

Do not run live/tastytrade production trading from this runbook. First cycle ends at Alpaca paper unless a later operator-governed A2/live path is ratified.
