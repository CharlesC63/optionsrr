# PR-MASSIVE-INDICES-001 — Lead Prompt (M1.2)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Campaign:** M1.2 — Massive indices sole-writer to research lake
**Parent doctrine:** LOCK-045 §3.1, §4.1, §4.3, §4.4, §8.3 (sole-writer pattern, by-symbol partition, Path A storage class, boto3 allowlist)
**Parent commit:** `main@0258670` (PR #175 merged — M1.1 Massive top-up redirect)
**Branch:** `pr/massive-indices-001` (operator cuts off `main@0258670`)
**Agent surface:** sakana fugu via codex CLI (NOT Claude Code)
**Authority:** Operator-write-only on `optionsr_logs/decisions/**` and `LOCK-*.md`; agent writes scripts, library code, tests, docs, config, doctrine proposals

---

## §1. Mandate

Land the **sole writer** for the `massive-indices` substrate at `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`. Source data is the Massive flat-files `us_indices/day_aggs_v1/...` for ~26 indices (^SPX, ^VIX, ^VIX9D, ^VIX3M, ^VIX6M, ^VVIX, ^SKEW, ^NDX, ^DJI, ^RUT, ^OEX, ^MID, ^SML, ^XSP, ^TNX, ^TYX, ^FVX, ^IRX, ^DXY, ^RVX, ^GVZ, ^OVX, ^MOVE, ^TICK, ^TRIN, ^ADD per `config/universe_v2.yaml` indices block tiers I-1/I-2/I-3).

This PR ships:
- `scripts/backfill_massive_indices.py` (NEW — named explicitly in LOCK-045 §8.3 boto3 allowlist; flagged `--incremental --yes`)
- Refactor or wrap of existing `src/optionsr/ingest/massive/` (which already handles `I:VIX → ^VIX` namespace mapping) to write the LOCK-045 §4.1 flat `by-symbol/{SYM}/{YYYY}.parquet` shape with Path A enforcement
- New reader helper at `src/optionsr/data/massive_indices_lake.py` (matching `massive_bars_lake.py` API surface — `load_indices_raw(symbols, start, end, lake_uri, cache_dir, client_factory)`)
- Tests (moto-backed, Path A + new shape + idempotency + namespace mapping)
- Runbook + doctrine proposals (D47/K44/§14.5)

**Actual backfill is operator-run post-merge** (not in scope of this PR).

## §2. Inputs (operator-verified)

- **Source vendor surface:** Massive flat-files `s3://flatfiles/us_indices/day_aggs_v1/YYYY/MM/YYYY-MM-DD.csv.gz` (creds: `MASSIVE_S3_*` env / Secrets Manager — handled in existing `pullers.resolve_massive_s3_creds()`)
- **Universe source:** `config/universe_v2.yaml` `indices:` block — tier_i1_core_vol + tier_i2_sector_rates + tier_i3_specialty (~26 symbols)
- **Destination:** `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`
  - `{SYM}` literally includes the `^` prefix (e.g. `^SPX`, `^VIX`); S3 keys preserve it (per existing LOCK-014 puller convention, now lifted into lake)
- **Manifest:** `s3://optionsrr-research-lake/_manifests/massive-indices.sha256`
- **Lake floor:** 2016-06-20 (Massive GET-entitlement floor; same as M1.1)
- **AWS region:** us-east-1
- **IAM:** `OptionsRR-DevSurface-MacBook` role bootstrapped in M1.0
- **Vendor symbol mapping:** Massive vendor uses `I:SPX`, `I:VIX` namespace; universe is `^SPX`, `^VIX` — mapping logic already exists in `src/optionsr/ingest/massive/pullers.py::pull_day_aggregates()`, reuse don't rewrite
- **Schema:** trade_date, ticker, open, high, low, close, volume, vwap, n_trades — `zero_volume_ok=True` for calculated-level indices (^VIX etc. have no volume)

## §3. Deliverables

### §3.1 `config/massive_indices_lake.yaml` (NEW)

Mirror the shape of `config/massive_bars_lake.yaml` post-M1.1, adapted for indices:

```yaml
lake:
  bucket: optionsrr-research-lake
  region: us-east-1
  indices_prefix: massive-indices/by-symbol
  manifest_key: _manifests/massive-indices.sha256
  storage_class: INTELLIGENT_TIERING       # Path A / K42
  floor_date: 2016-06-20

source:
  endpoint: https://files.massive.com
  bucket: flatfiles
  day_aggs_prefix: us_indices/day_aggs_v1   # NOT us_stocks_sip
  vendor_namespace: "I:"                     # vendor index prefix → universe ^

universe:
  config_path: config/universe_v2.yaml
  blocks:
    - tier_i1_core_vol
    - tier_i2_sector_rates
    - tier_i3_specialty
```

### §3.2 `src/optionsr/ingest/massive_indices/` (NEW module)

Create a parallel module to `src/optionsr/ingest/massive_bars/` (do NOT modify the existing `src/optionsr/ingest/massive/` — that's the LOCK-014 legacy puller; leave it untouched, it can be retired in a future cleanup PR). The new module:

- `config.py` — `LakeConfig` dataclass with bucket/indices_prefix/manifest_key/storage_class/floor_date/vendor_namespace; YAML loader
- `paths.py` — `IndexPartition(symbol: str, year: int)` with `s3_key()` building `massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; `MANIFEST_RELKEY`; `INGEST_STATE_PREFIX = "massive-indices/_ingest_state"`; helper `manifest_relkey()`
- `schemas.py` — bars-equivalent pyarrow schema (date32, string, float64x5, int64, float64, int64) with `zero_volume_ok=True` semantics documented
- `source.py` — `make_dest_s3_client()` (boto3 to research-lake), `make_dest_sts_client()` (pre-flight identity), `put_lake_object(client, bucket, key, body, storage_class)` (single PutObject chokepoint mirroring M1.1's pattern)
- `ingest.py` — `ingest_indices(symbols, start, end, lake_uri, *, dest_client, storage_class) -> IngestSummary` with same idempotency contract (GET-compare on byte hash → partitions_unchanged); reuses `optionsr.ingest.massive.pullers.pull_day_aggregates(asset_class="indices", ...)` for the source-side fetch + vendor remap; aggregates per (symbol, year) → writes one Parquet per (symbol, year); `build_manifest_bytes()` + `write_manifest()` producing lake-relative-keyed sorted SHA256 manifest

### §3.3 `src/optionsr/data/massive_indices_lake.py` (NEW reader)

Mirror `src/optionsr/data/massive_bars_lake.py` reader API:
- `load_indices_raw(symbols: list[str], start: date, end: date, *, lake_uri: str, cache_dir: Path | None, client_factory: Callable | None) -> pd.DataFrame`
- Indexed by (trade_date, ticker); columns: open/high/low/close/volume/vwap/n_trades
- Same on-disk cache pattern (`data/cache/massive_indices`)
- No adjustment math (indices have no splits/dividends; calculated levels)
- Docstring cites LOCK-045 §4.1 partition shape + zero_volume_ok semantics

### §3.4 `scripts/backfill_massive_indices.py` (NEW)

Mirror `scripts/backfill_massive_bars.py` CLI surface post-M1.1:
- `--start YYYY-MM-DD` / `--end YYYY-MM-DD` — explicit date range
- `--incremental` — backfill from last-written year+1 forward to today
- `--symbols ^SPX,^VIX,...` — override universe (default = all tier_i1+i2+i3)
- `--yes` — required for any mutating run (dry-run otherwise)
- `--manifest-only` — skip ingest, regenerate `_manifests/massive-indices.sha256` from current lake state
- `--no-manifest` — skip post-run manifest refresh
- Pre-flight: STS GetCallerIdentity logged; HeadBucket on `optionsrr-research-lake`
- Post-run: manifest refresh unless `--no-manifest`
- Exit code: 0 on success, 2 on pre-flight failure, 3 on partial ingest, 4 on no-op (everything up to date)

This file is in LOCK-045 §8.3 boto3 allowlist — CI's `test_lake_access_allowlist` MUST be updated to add this path if not already (verify).

### §3.5 Tests (NEW under `tests/data/` and `tests/scripts/`)

- `tests/data/test_massive_indices_config.py` — assert YAML defaults: bucket, indices_prefix, storage_class, manifest_key, vendor_namespace
- `tests/data/test_massive_indices_paths.py` — assert key shape exactly `massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; assert `^`-prefix preserved literally; assert no `year=YYYY` Hive segment; assert no legacy `historical/massive/indices/` shape; `manifest_relkey()` helper
- `tests/data/test_massive_indices_ingest.py` — moto-backed:
  - Assert `StorageClass='INTELLIGENT_TIERING'` set on every PutObject for `.parquet` writes (`head_object()` after write)
  - Assert manifest object stays in default Standard tier (manifest is NOT a substrate object)
  - Assert idempotent re-run: `partitions_written == 0, partitions_unchanged > 0, ETag stable`
  - Assert manifest format: `<64-hex>␣␣<lake-relative-key>`, sorted lexicographically by key
  - Assert vendor `I:VIX` mapped to universe `^VIX` in written rows
  - Assert calculated-level indices (^VIX) with zero volume accepted (no schema error)
- `tests/data/test_massive_indices_lake.py` — reader round-trip via moto on new flat key shape; legacy shape returns empty (defensive guard like M1.1)
- `tests/scripts/test_backfill_massive_indices_cli.py` — argparse smoke (--help, --yes gating, --manifest-only)
- `tests/governance/test_lake_access_allowlist.py` — if not already covering it, add `scripts/backfill_massive_indices.py` to the allowed-S3-clients list and assert the new module's `source.py` is on the allowlist too

### §3.6 `docs/runbooks/M1.2_massive_indices.md` (NEW — target ≤200 LOC)

- Pre-flight: IAM role check, HeadBucket
- Universe verification: list 26 expected symbols; flag if any fail vendor lookup (e.g. ^MOVE may not be in Massive — document the dry-run fallback)
- Dry-run: `uv run python scripts/backfill_massive_indices.py --start 2016-06-20 --end 2026-06-26` (no `--yes`)
- Full backfill: `--start 2016-06-20 --end 2026-06-26 --yes`
- Incremental top-up: `--incremental --yes`
- Manifest refresh: `--manifest-only --yes`
- Verification: `aws s3 ls s3://optionsrr-research-lake/massive-indices/by-symbol/ | head -10`
- Coverage assertion: cross-check year count per symbol against expected (2016-2026 = 11 years per symbol → ~286 Parquet objects baseline)
- Rollback: revert PR (no data loss; legacy puller untouched)

### §3.7 `proposed_doctrine_updates.md` (MODIFY — append)

Append M1.2 section delineated by `---` separator (do NOT touch operator-only `optionsr_logs/decisions/**`):

- **§14.1 D47** — M1.2 Massive indices sole-writer landed; destination `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; storage class INTELLIGENT_TIERING at PutObject (K42 inherited); manifest at `_manifests/massive-indices.sha256`; `^`-prefix preserved literally in S3 keys; vendor `I:` → universe `^` mapping via existing `optionsr.ingest.massive.pullers`; ~26 symbols across 3 tiers; legacy `s3://optionsrr-data-569016464204/historical/massive/indices/` ORPHANED (not modified by this PR; future cleanup PR).
- **§14.2 K44** — `by-symbol` partition (vs `by-ticker`) is the canonical name for index substrates where the symbol is a non-tradable calculated level (^VIX) or cash-settled index (^SPX); future index substrates follow the `by-symbol` form. Same `{YYYY}.parquet` flat shape inside.
- **§14.5 status-log row 2026-06-XX** — M1.2 PR-MASSIVE-INDICES-001 merged at `main@<SHA>`; indices substrate online; M1.3 (regime service) unblocked — first downstream consumer of `massive-indices` via `query_lake.indices()` facade method (per LOCK-045 §6 line 188).

## §4. Hard Rules (FAIL the PR if violated)

1. **NO writes to `optionsr_logs/decisions/**`** — operator-only-write per D40.
2. **NO writes to `LOCK-*.md`** — operator-only-write.
3. **NO AI attribution** — no `Co-Authored-By: Claude` trailer, no `🤖 Generated with Claude Code` line, no Anthropic mentions, no robot emoji in any commit body or PR description.
4. **NO GPG signing** — `git -c commit.gpgSign=false commit ...` on every commit. No `-S`.
5. **NO use of the 8-letter word starting with "promo"** anywhere — code, comments, commits, PR body, docs, doctrine. Use "advancement gate" or "LOCK-N gate". Hook `.claude/hooks/ship-rule-check.sh` BLOCKS the banned word.
6. **Path A (K42) enforcement** — every destination `PutObject` for `.parquet` writes MUST set `StorageClass='INTELLIGENT_TIERING'` at write time. Manifest object stays Standard.
7. **Partition shape exact** — `massive-indices/by-symbol/{SYM}/{YYYY}.parquet` literally. NO `year=YYYY/` Hive segment. NO `{SYM}_indices_YYYY-MM.parquet` legacy filename. NO `historical/massive/` prefix.
8. **`^` prefix preserved literally** in S3 keys (no URL-encoding to `%5E`, no stripping). Existing legacy puller convention; carries forward.
9. **Idempotency preserved** — re-running `--incremental --yes` on an up-to-date lake is a no-op (`partitions_written == 0`).
10. **Manifest format** — `<64-hex>␣␣<lake-relative-key>` (TWO spaces, lake-relative key per K43 / M1.1 precedent for basename-collision substrates; sorted lexicographically by key).
11. **DO NOT MODIFY** `src/optionsr/ingest/massive/` (the LOCK-014 legacy puller). It can be deprecated in a later cleanup PR but is out of scope here. Read-only reuse of `pullers.pull_day_aggregates()` from the new module is fine.
12. **Allowlist must include the new script + new module's source.py** — CI's `test_lake_access_allowlist` (per LOCK-045 §8.3) must be updated.

## §5. CI Expectations

All 15 PR workflows must pass:
- `pytest` (new tests + lake-allowlist update)
- `secret_scan`, `lock_integrity`, `evidence_chain`, `guild_hook`, `import_linter`, `per_ticker_guard`, `universe_lock`, `ship_rule_check`, `autonomy_test_label_guard`, `check write_scope against charter`, `contract-compat`, `generated_trial_manifest_guard`, `registry_guard`, `trial_manifest_guard`

If `ship_rule_check` fires on banned terms or AI attribution, fix and re-push. Do NOT bypass.

## §6. Commit Plan (5 commits, conventional-commits, all unsigned)

1. `feat(config): add massive_indices_lake.yaml with research-lake destination and Path A` — YAML + config.py + config test
2. `feat(paths): add massive-indices by-symbol partition module under LOCK-045 §4.1` — new `src/optionsr/ingest/massive_indices/{__init__,config,paths,schemas}.py` + paths test
3. `feat(ingest): massive-indices sole-writer with StorageClass=INTELLIGENT_TIERING` — new `source.py` + `ingest.py` + manifest builder + idempotency + new reader at `src/optionsr/data/massive_indices_lake.py` + script `scripts/backfill_massive_indices.py` + CLI test
4. `test(massive-indices): assert Path A + by-symbol shape + namespace mapping via moto` — ingest + lake + allowlist tests
5. `docs(runbook,proposal): M1.2 indices runbook + D47/K44/§14.5 proposal` — runbook + `proposed_doctrine_updates.md` append

Each commit unsigned (`-c commit.gpgSign=false`), no AI trailers, conventional-commits format.

## §7. PR Description Template

```
## Summary
Lands the sole writer for the massive-indices substrate per LOCK-045 §4.1.
~26 indices across 3 tiers (vol/sector/specialty) flow to
s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet
with Path A (K42) StorageClass=INTELLIGENT_TIERING at PutObject time.

## Changes
- New module: src/optionsr/ingest/massive_indices/ (config/paths/schemas/source/ingest)
- New reader: src/optionsr/data/massive_indices_lake.py
- New script: scripts/backfill_massive_indices.py (allowlisted per LOCK-045 §8.3)
- New config: config/massive_indices_lake.yaml
- Reuses (read-only) optionsr.ingest.massive.pullers.pull_day_aggregates() for
  source-side fetch + I:→^ vendor namespace remap; legacy puller untouched
- Tests: moto-backed Path A + shape + idempotency + namespace mapping +
  allowlist update
- Runbook + doctrine proposals (D47/K44/§14.5)

## Doctrine alignment
LOCK-045 §3.1 (research-lake bucket) · §4.1 (by-symbol partition for indices) ·
§4.4 (manifest format) · §8.3 (boto3 allowlist — new script added) ·
K42 (Path A storage class) · K43 (lake-relative manifest key precedent inherited)

## Out of scope
- Legacy puller (src/optionsr/ingest/massive/) decommission — future cleanup PR
- Legacy bucket s3://optionsrr-data-569016464204/historical/massive/indices/
  decommission — operator decision
- Actual data backfill (operator runs --start 2016-06-20 --yes after merge)

## Post-merge operator steps
1. uv run python scripts/backfill_massive_indices.py --start 2016-06-20 --end <today>      # dry-run
2. uv run python scripts/backfill_massive_indices.py --start 2016-06-20 --end <today> --yes # full backfill
3. uv run python scripts/backfill_massive_indices.py --manifest-only --yes                  # manifest
4. Commit D47/K44/§14.5 row from proposed_doctrine_updates.md
```

## §8. Out of Scope

- **Actual data backfill** — operator runs post-merge
- **Decommission of `src/optionsr/ingest/massive/`** (legacy puller) — future cleanup PR
- **Decommission of legacy bucket `optionsrr-data-569016464204`** — operator decision (after M1.3+M1.4 confirm no more readers)
- **Mac mini cache sync for indices** — that's M1.5.5
- **`query_lake.indices()` facade method** — that's M1.4
- **`^MOVE` proprietary index** — if dry-run reveals it's not in Massive coverage, document and skip; do NOT block PR

## §9. Branch / Worktree Setup (operator executes first)

Cut branch off `main@0258670`:

```zsh
cd ~/Documents/Projects/optionsrr
git checkout main && git pull
git checkout -b pr/massive-indices-001
git status   # confirm clean
```

Untracked scratch files at repo root (LOCK-042_DRAFT, OptionsRR_*, PR-*_Lead_prompt.md, tmp/, etc.) — DO NOT touch, DO NOT git-add, DO NOT delete.

---

**End of Lead prompt — fugu CLI dispatch ready.**
