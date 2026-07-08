# PR-MASSIVE-TOPUP-001 — Lead Prompt (M1.1)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Campaign:** M1.1 — Massive equities daily-bars top-up writer → research lake
**Parent doctrine:** LOCK-045 §3.1, §4.1, §4.3, §4.4, §8.3 (substrate topology, by-ticker partition, Path A storage class)
**Parent commit:** `main@011aacd` (PR #174 merged — ORATS bulk substrate scripts shipped)
**Branch:** `pr/massive-topup-001`
**Agent surface:** sakana fugu via codex CLI (NOT Claude Code per session doctrine)
**Authority:** Operator-write-only on `optionsr_logs/decisions/**` and `LOCK-*.md`; agent writes scripts, library code, tests, docs, config, doctrine proposals

---

## §1. Mandate

Redirect the existing Massive equities daily-bars top-up writer (`scripts/backfill_massive_bars.py --incremental --yes`) from the legacy bucket `s3://optionsrr-massive-bars-569016464204/bars/...` to the consolidated research lake at `s3://optionsrr-research-lake/massive-stocks/by-ticker/...`, conforming to LOCK-045 §4.1 partition shape and applying **Path A (K42)** — `StorageClass='INTELLIGENT_TIERING'` set at PutObject time on every `.parquet` write.

This PR is the **first writer to inherit Path A** post-LOCK-045 ratification. It establishes the writer-side reference pattern that M1.2 (indices), M1.5 (ORATS transcode), and M1.5.5 (mini-cache sync) will copy.

The PR ships writer + library + tests + runbook + doctrine proposal. The **actual top-up upload** is operator-run post-merge (analogous to M1.0).

## §2. Inputs (operator-verified)

- **Source vendor surface:** Massive flat-files `s3://flatfiles/us_stocks_sip/day_aggs_v1/YYYY/MM/YYYY-MM-DD.csv.gz` (creds: `MASSIVE_S3_*` env)
- **Source corpactions REST:** `https://api.massive.com` (cred: `MASSIVE_API_KEY` env)
- **Current legacy destination (DEPRECATE):** `s3://optionsrr-massive-bars-569016464204/bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet`
- **New lake destination:** `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet` (flat per LOCK-045 §4.1)
- **New manifest path:** `s3://optionsrr-research-lake/_manifests/massive-stocks.sha256`
- **Lake floor:** 2016-06-20 (Massive GET-entitlement floor — preserve from current config)
- **Universe:** ALL survivorship-clean tickers (default; `--tickers` override remains)
- **AWS region:** us-east-1
- **IAM:** Operator runs locally with `OptionsRR-DevSurface-MacBook` role (RW, bootstrapped in M1.0); script does NOT mint credentials

## §3. Deliverables

### §3.1 `config/massive_bars_lake.yaml` (MODIFY)

```yaml
lake:
  bucket: optionsrr-research-lake          # CHANGED from optionsrr-massive-bars-569016464204
  region: us-east-1
  bars_prefix: massive-stocks/by-ticker    # CHANGED from "bars"
  corpactions_prefix: massive-stocks/corpactions   # CHANGED from "corpactions"
  manifest_key: _manifests/massive-stocks.sha256   # NEW
  storage_class: INTELLIGENT_TIERING       # NEW — Path A enforcement (K42)
  floor_date: 2016-06-20                   # UNCHANGED

source:                                    # UNCHANGED block
  endpoint: https://files.massive.com
  bucket: flatfiles
  day_aggs_prefix: us_stocks_sip/day_aggs_v1
  rest_base: https://api.massive.com
```

Update header comment to reference LOCK-045 §4.1 and K42 doctrine. Remove the `>>> OPERATOR: confirm` block (resolved).

### §3.2 `src/optionsr/ingest/massive_bars/config.py` (MODIFY)

- Update default bucket constant: `optionsrr-massive-bars-569016464204` → `optionsrr-research-lake`
- Add `storage_class: str = "INTELLIGENT_TIERING"` field to `LakeConfig` dataclass
- Add `manifest_key: str = "_manifests/massive-stocks.sha256"` field
- Update default `bars_prefix` to `"massive-stocks/by-ticker"`
- Update default `corpactions_prefix` to `"massive-stocks/corpactions"`
- All YAML keys remain backward-compatible (no breaking schema change beyond defaults).

### §3.3 `src/optionsr/ingest/massive_bars/paths.py` (MODIFY)

**Partition shape change** (LOCK-045 §4.1):

- OLD: `bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet`
- NEW: `massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`

Update:
- `BARS_PREFIX = "massive-stocks/by-ticker"` (was `"bars"`)
- `CORPACTIONS_PREFIX = "massive-stocks/corpactions"` (was `"corpactions"`)
- `BarPartition.s3_key()` builds `{prefix_base}/{TICKER}/{YYYY}.parquet` (drop `year=YYYY` Hive layer, drop `{TICKER}_bars_` filename prefix)
- `BarPartition.relative_dir` / `BarPartition.filename` adjust to match
- Update docstrings to reference LOCK-045 §4.1

Add new helper:
```python
def manifest_relkey(prefix_base: str = "") -> str:
    """Manifest key under the lake — _manifests/massive-stocks.sha256."""
```

### §3.4 `src/optionsr/ingest/massive_bars/source.py` & `ingest.py` (MODIFY)

- Locate the destination `s3.put_object` (or `upload_fileobj`/`upload_file`) call sites for bars and corpactions Parquet writes
- Add `ExtraArgs={"StorageClass": cfg.storage_class}` (or `StorageClass=` kwarg) on EVERY destination put
- Apply same to corpactions writes (`splits.parquet`, `dividends.parquet`)
- Log the storage class in the write-summary log line

### §3.5 `scripts/backfill_massive_bars.py` (MODIFY)

- Verify `--incremental --yes` path still works end-to-end against new destination
- Add CLI flag `--manifest-only` (skip ingest, regenerate `_manifests/massive-stocks.sha256` by listing existing lake objects + GetObject for each, computing SHA256 streaming, writing manifest in canonical 2-space format)
- Pre-flight check: STS GetCallerIdentity logged before any write
- Pre-flight check: HeadBucket on `optionsrr-research-lake` → fail with operator-facing error if 404 (lake should already exist from M1.0)
- Post-run: write/refresh manifest (unless `--no-manifest`)
- Update `--help` / docstring to reference new lake destination and Path A

### §3.6 `src/optionsr/data/massive_bars_lake.py` (READER — MODIFY)

- Reader is consumed by tests + downstream analytics. Update path construction to match new partition shape.
- `cache_dir` default `data/cache/massive_bars` UNCHANGED (local read-through cache; not part of lake)
- Verify reads still resolve correctly: `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`
- No behavioral change to adjustment math (split/div application is read-time, schema-stable)

### §3.7 `tests/data/test_massive_bars_ingest.py` & `tests/data/test_massive_bars_lake.py` (MODIFY)

- Update fixtures and expected S3 keys to new partition shape
- Add moto-based test asserting `StorageClass='INTELLIGENT_TIERING'` is set on every destination PutObject (read back via `head_object()` and assert `StorageClass` value)
- Add test for new `manifest_key` resolution
- Add test asserting legacy `bars/{TICKER}/year=YYYY/...` key shape is NEVER produced by `BarPartition.s3_key()`

### §3.8 `docs/runbooks/M1.1_massive_topup.md` (NEW — target ≤200 LOC)

- Pre-flight: confirm IAM role is `OptionsRR-DevSurface-MacBook`
- Dry-run sequence: `uv run python scripts/backfill_massive_bars.py --incremental` (without `--yes`)
- Full run: `uv run python scripts/backfill_massive_bars.py --incremental --yes`
- Manifest refresh: `uv run python scripts/backfill_massive_bars.py --manifest-only --yes`
- Legacy bucket decommission (operator-deferred): `s3://optionsrr-massive-bars-569016464204` is now ORPHANED; operator decides retention (suggest 90-day cold archive, then delete)
- Verification: `aws s3 ls s3://optionsrr-research-lake/massive-stocks/by-ticker/ | head -20`
- Rollback: revert PR + restore legacy YAML (no data loss; legacy bucket is read-only orphan)

### §3.9 `proposed_doctrine_updates.md` (MODIFY — append)

Append three rows to existing file (do NOT touch operator-only `optionsr_logs/decisions/**`):

- **§14.1 D46** — M1.1 Massive equities top-up writer landed; destination `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`; storage class INTELLIGENT_TIERING at PutObject (K42 inherited); manifest at `_manifests/massive-stocks.sha256`; legacy `optionsrr-massive-bars-569016464204` ORPHANED.
- **§14.2 K43** — Partition shape `by-ticker/{TICKER}/{YYYY}.parquet` (flat, not Hive-style) is canonical lake form for per-ticker time-series substrates; M1.2 (indices `by-symbol/{SYM}/{YYYY}.parquet`) and M1.5 (ORATS transcode `by-ticker/{TICKER}/{YYYY}.parquet`) MUST follow.
- **§14.5 status-log row 2026-06-XX** — M1.1 PR-MASSIVE-TOPUP-001 merged at main@`<SHA>`; top-up writer redirected to lake; Path A enforced; M1.2 unblocked.

## §4. Hard Rules (FAIL the PR if violated)

1. **NO writes to `optionsr_logs/decisions/**`** — operator-only-write per D40. All doctrine proposals go in `proposed_doctrine_updates.md`.
2. **NO writes to `LOCK-*.md`** — operator-only-write.
3. **NO AI attribution** — NO `Co-Authored-By: Claude` trailer, NO `🤖 Generated with Claude Code` line, NO any AI-attribution lines in any commit body or PR description.
4. **NO GPG signing** — use `-c commit.gpgSign=false` on every `git commit` invocation; do NOT pass `-S`.
5. **NO use of the 8-letter word starting with "promo"** anywhere in code, comments, commits, PR description, docs, or doctrine proposals — use "advancement gate" or "LOCK-N gate" instead. `.claude/hooks/ship-rule-check.sh` BLOCKS the banned word.
6. **NO ORATS via Polygon or ThetaData** — Massive is the equities data source; ORATS is options analytics.
7. **Path A (K42) enforcement:** Every destination PutObject for `.parquet` writes (bars + corpactions) MUST set `StorageClass='INTELLIGENT_TIERING'` at write time. Lifecycle rules do NOT transition by-ticker objects post-hoc; Path A is the single source of tier-assignment truth.
8. **Partition shape:** Final S3 keys MUST match `massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet` exactly. NO `year=YYYY/` Hive segment. NO `{TICKER}_bars_` filename prefix. NO multi-month-per-file (year-partition only).
9. **Idempotency preserved** — re-running `--incremental --yes` on an up-to-date lake MUST be a no-op (HeadObject + size/etag/content-hash check before write).
10. **Manifest format** — `<64-hex>␣␣<basename>` (TWO spaces, basename-only), sorted lexicographically by basename, per repo manifest doctrine.

## §5. CI Expectations

All 15 PR workflows must pass:
- `pytest` (new tests for storage-class assertion, new path shape, manifest format)
- `secret_scan`, `lock_integrity`, `evidence_chain`, `guild_hook`, `import_linter`, `per_ticker_guard`, `universe_lock`, `ship_rule_check`, etc.

If `ship_rule_check` fires on banned terms or AI attribution, fix and re-push. Do NOT bypass.

## §6. Commit Plan (5 commits, conventional-commits)

1. `feat(config): redirect massive bars lake to optionsrr-research-lake with Path A` — YAML + `config.py` updates
2. `refactor(paths): switch massive-stocks to LOCK-045 by-ticker partition shape` — `paths.py` + downstream callers
3. `feat(ingest): add StorageClass=INTELLIGENT_TIERING on all massive lake writes` — `source.py` + `ingest.py` + reader path updates
4. `test(massive): assert Path A + new partition shape via moto` — test updates
5. `docs(runbook,proposal): M1.1 top-up runbook + D46/K43/§14.5 proposal` — runbook + `proposed_doctrine_updates.md` append

Each commit unsigned (`-c commit.gpgSign=false`), no AI trailers, conventional-commits format.

## §7. PR Description Template

```
## Summary
Redirects the Massive equities daily-bars top-up writer to the consolidated research lake
per LOCK-045 §4.1. First writer to enforce Path A (K42) — StorageClass=INTELLIGENT_TIERING
at PutObject time on every Parquet write.

## Changes
- Destination bucket: optionsrr-massive-bars-569016464204 → optionsrr-research-lake
- Partition: bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY.parquet → massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet
- StorageClass=INTELLIGENT_TIERING applied at PutObject on bars + corpactions writes
- New --manifest-only flag for manifest refresh without ingest
- Runbook + doctrine proposal (D46/K43/§14.5 row)

## Doctrine alignment
LOCK-045 §3.1 (research-lake bucket) · §4.1 (by-ticker partition) · §4.4 (manifest format) ·
§8.3 (top-up writer placement) · K42 (Path A storage class)

## CI
15/15 green required pre-merge. moto tests assert StorageClass + new key shape.

## Post-merge operator steps
1. uv run python scripts/backfill_massive_bars.py --incremental         # dry-run preview
2. uv run python scripts/backfill_massive_bars.py --incremental --yes   # real top-up
3. uv run python scripts/backfill_massive_bars.py --manifest-only --yes # refresh manifest
4. Commit D46/K43/§14.5 row from proposed_doctrine_updates.md
5. Operator decides legacy bucket decommission timing
```

## §8. Out of Scope

- **Full historical backfill** of legacy → new bucket is OPERATOR-DEFERRED. M1.1 ships top-up writer + path redirect; bulk migration of existing 2016-06-20 → present is a follow-up operator decision (could be `--start 2016-06-20 --yes` one-shot, or accept legacy bucket as cold archive and start fresh from incremental). The PR description must call this out explicitly.
- **Mini-cache sync daemon** — that is M1.5.5.
- **Reader rewrite** beyond path-shape — read-time adjustment math is stable.
- **Decommission of legacy bucket** — operator handles.

## §9. Branch / Worktree Setup (operator already executed)

Branch `pr/massive-topup-001` cut from `main@011aacd`. Working tree clean. Untracked files exist (DO NOT TOUCH):
- `PR-MASSIVE-TOPUP-001_Lead_prompt.md` (this prompt — gitignored or scratch)
- Any session-scratch artifacts in repo root

Build only the deliverables in §3. Do not touch unrelated files.

---

**End of Lead prompt — fugu CLI dispatch ready.**
