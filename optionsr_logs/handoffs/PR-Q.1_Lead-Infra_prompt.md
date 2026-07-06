# PR-Q.1 Kickoff — Lead-Infra (Dev Team)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Role:** Lead-Infra (Dev Team)
**PR:** PR-Q.1 — Extend `scripts/backfill_orats.py` to 13 ORATS sources
**Branch:** `feat/PR-Q.1-orats-13-sources`
**Anchored to:** LOCK-009 v2, LOCK-012
**Plan:** `optionsr_logs/handoffs/Phase9_v2_plan.md` §3
**Owner approval gate:** Charles (per-PR "merge it" pattern)

---

## Context

You're picking up Phase 9 v2. LOCK-009 v1 was superseded by LOCK-009 v2 on 2026-05-21: ticker universe expanded from 113 → ~143 (tier-justified per AFML Ch. 7/8/11/12), ORATS source set expanded from 3 → 13 endpoints, and the canonical bucket `optionsrr-orats-569016464204` was nuked clean ahead of a fresh backfill.

Your job is **PR-Q.1**: extend the existing `scripts/backfill_orats.py` to write all 13 ORATS sources for the full v2 universe, with idempotent writes, per-file integrity manifests, and CLI filters for spot testing. **You do not execute the backfill — that's PR-Q.3 (Charles, OOB).**

---

## Required reading (in order)

1. `optionsr_logs/decisions/LOCK-009-v2.md` — full universe + source justification
2. `config/universe_v2.yaml` — canonical ticker + source list
3. `optionsr_logs/decisions/LOCK-012.md` — canonical bucket / sole-writer discipline
4. `optionsr_logs/handoffs/Phase9_v2_plan.md` §3 — full Q.1 scope/acceptance
5. Existing `scripts/backfill_orats.py` (v1, 3 sources) — preserve idempotent + manifest patterns
6. ORATS endpoint catalog: https://docs.orats.io/datav2-api-guide/data.html

---

## Scope (in)

1. Read `config/universe_v2.yaml` → enumerate ~143 tickers across all tiers (broad ETFs, SPDR sectors, industry ETFs, vol proxies, MAG7, S&P 100 spine, high-vol singles).
2. Implement 8 new ORATS source pullers (preserve existing 3):
   - **Existing (keep):** `cores`, `strikes`, `dailies`
   - **New (add):** `monies/implied`, `monies/forecast`, `summaries`, `hvs`, `ivrank`, `divs`, `earnings`, `splits`
3. Path-stub the 2 derived sources `gex_real` and `vix_slope` — your script must **not** write data to these paths and must **not** error if they're absent. Lead-C owns those derivation modules in a separate PR after Q.3.
4. Idempotent writes:
   - Path: `s3://optionsrr-orats-569016464204/historical/{ticker}/{source}/yyyy=YYYY/mm=MM/...`
   - Per-(ticker, source, date) integrity manifest co-located with data files
   - Re-running on existing data is a no-op (compare against manifest, skip if checksum matches)
5. ORATS API hygiene: retry with exponential backoff, respect rate limits per ORATS guidance, log per-request status to a run log
6. CLI flags:
   - `--dry-run` — print all S3 keys that would be written, no API/S3 calls
   - `--ticker SPY` — filter to one (or comma-separated set) tickers
   - `--source strikes` — filter to one source
   - `--limit N` — first N days (for spot testing)
   - `--years 10` — backfill horizon (default 10)
7. Tests (`tests/test_backfill_orats.py`):
   - Schema validation per source (mock ORATS responses)
   - Manifest write + checksum
   - Dry-run path coverage
   - Filter combinations
8. Integration test (gated, opt-in env var): 1 ticker × 1 day × 13 sources against ORATS live API with `--limit 1`

## Scope (out)

- Massive ingestion (PR-Q.2)
- Executing the backfill (PR-Q.3)
- `gex_real` + `vix_slope` derivation logic (Lead-C, post-Q.3)
- Refactoring v1 formatter drift in adjacent files — leave it alone
- Bucket / IAM management — Charles owns AWS surface

---

## Acceptance criteria

- [ ] `pytest tests/test_backfill_orats.py` green
- [ ] `python scripts/backfill_orats.py --dry-run --ticker SPY` prints all 13 source paths for SPY (11 real + 2 stubbed paths)
- [ ] `python scripts/backfill_orats.py --ticker SPY --source strikes --limit 1` writes 1 day of strikes data + manifest; second invocation is a no-op (idempotent)
- [ ] `python scripts/backfill_orats.py --dry-run` enumerates all ~143 tickers × 13 sources without errors
- [ ] PR description references LOCK-009 v2 + LOCK-012 by ID with `optionsr_logs/decisions/...` paths
- [ ] No `Co-Authored-By: Claude` trailers in any commit
- [ ] No `🤖 Generated with Claude Code` markers in any commit message or PR body
- [ ] Commit history is clean (squash if needed, but no auto-gen attribution)

---

## Risks + mitigations

| Risk | Mitigation |
|---|---|
| ORATS rate limits during dev/test | Use `--limit 1` for integration tests; gate live tests behind env var |
| Schema drift across 13 sources | Per-source pydantic models in `optionsrr/ingest/orats/schemas.py`, fail-loud on unknown fields |
| Manifest schema collision with v1 partial backfill | N/A — bucket nuked clean 2026-05-21 |
| Accidental write to `historical/{ticker}/{gex_real|vix_slope}/...` | Hard-coded allowlist of 11 raw sources; derived paths only stubbed in S3-key generation, never in writer |
| Sole-writer violation (multiple processes writing to same key) | LOCK-012 enforced via filename `scripts/backfill_orats.py` only — do not introduce parallel writer scripts |

---

## Deliverables

1. `scripts/backfill_orats.py` — extended (or refactored into a small package if cleaner; preserve the entry-point name)
2. `optionsrr/ingest/orats/` — supporting modules if introduced (schemas, pullers, manifest)
3. `tests/test_backfill_orats.py` — extended
4. PR description with explicit references to LOCK-009 v2 + LOCK-012 + Phase9_v2_plan.md §3

---

## Handoff to Q.2

Once Q.1 merges, Lead-Infra picks up PR-Q.2 (`backfill_massive.py`). Reuse the manifest pattern, dry-run flag style, and `universe_v2.yaml` reader from Q.1. LOCK-014 (Massive carve-out) is drafted in Q.2, not Q.1.

---

**Anchors:**
- LOCK-009 v2: `optionsr_logs/decisions/LOCK-009-v2.md`
- LOCK-012: `optionsr_logs/decisions/LOCK-012.md`
- Plan: `optionsr_logs/handoffs/Phase9_v2_plan.md`
- Universe: `config/universe_v2.yaml`

**Standing rules:**
- ORATS for options data; Massive for equity OHLCV + indices; **never** Polygon or ThetaData
- IBKR live = `ib_async` only, **never** `ib_insync`
- No co-author trailers, no Claude Code markers
- Reference the dev team / quant team explicitly when handing off to other leads

Go.
