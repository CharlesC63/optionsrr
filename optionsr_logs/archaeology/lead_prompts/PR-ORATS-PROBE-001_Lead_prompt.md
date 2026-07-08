# PR-ORATS-PROBE-001 — Lead prompt (discovery-first survey of the ORATS bulk)

**Status**: Discovery PR, NO production code, NO S3 writes, NO LOCK/decision-log changes.
**Base**: `main@fd25778` (or newer; verify with `git rev-parse main`).
**Branch**: `probe/orats-bulk-001` (NEW branch off main; NOT off the existing `m15/orats-ingest` HALT branch).
**Supersedes**: Replaces the bottom-up doctrine drafting attempted in PR-ORATS-INGEST-001 + amendments v1/v2. Those documents become historical artifacts after this PR merges.

---

## §1 Mission (one sentence)

Scan all 4903 ORATS Strikes zips under `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` and emit a structured report of empirical reality — widths, schemas, corruption, anomalies — so operator can ratify production doctrine WITH data on the table instead of guessing in advance.

---

## §2 Verified facts (assume nothing — these are checked)

### §2.1 Source location
- Bulk root: `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/`
- Layout: `<root>/<YYYY>/ORATS_SMV_Strikes_<YYYYMMDD>.zip`
- Total zip count: 4903 (verified 2026-06-29 via S3 upload)
- Total size: ~169 GiB / 181.5 GB decimal
- S3 mirror: `s3://optionsrr-research-lake/orats-strikes/raw/` (4903 objects, content-verified by SHA256 manifest at `_manifests/orats-strikes-raw.sha256`)

### §2.2 What we already know (from fugu's v1+v2 HALT investigations)
**Do NOT re-derive — confirm or refute as part of probe:**
- Width distribution by year: 2007–2020 uniform 37; 2021 mixed 37/39; 2022+ uniform 39 except 1 empty
- First 39-col file: `2021-03-12`
- Last 37-col file: `2021-05-27`
- 2021 churn: `2021-03-12 (39) → 2021-03-15 (37) → ... → 2021-05-27 (37) → 2021-05-28 (39 stable)`
- 2022-08-06: valid zip, 0-byte CSV
- 81 BadZipFile failures across all years

This probe MUST independently reproduce all of those numbers AND extend the survey to dimensions fugu didn't audit (see §3).

### §2.3 Hard rules
- NO S3 writes (read-only AWS ops are fine; probe MAY check S3 metadata for cross-verification but MUST NOT PUT/DELETE/COPY)
- NO modifications to existing source under `src/optionsr/ingest/orats/`
- NO touching `src/optionsr/data/query_lake.py` (M1.4 frozen surface)
- NO LOCK/decision-log changes
- NO `Co-Authored-By: Claude` or robot emoji
- NO 8-letter "promo*" word
- GPG signing OFF (use `-c commit.gpgSign=false`)
- Operator commits and merges via M14 ceremony — fugu does NOT push to main, does NOT open the PR

---

## §3 Probe dimensions (the survey)

### §3.1 Width and schema inventory (REQUIRED)
For every readable zip, capture:
- Source zip filename
- File date (from filename)
- File size in bytes
- Inner CSV member name
- CSV header column count
- CSV row count
- Internal `trade_date` from first data row (string format, e.g. `1/3/2007`)
- Internal `ticker` from first data row
- Whether `cOpra` column is present (boolean)
- Whether `pOpra` column is present (boolean)
- Position of `cOpra` and `pOpra` if present (0-indexed)

### §3.2 Corruption and edge cases (REQUIRED)
For every zip that FAILS to process as expected:
- BadZipFile (cannot open)
- Multi-CSV-member zips (member count != 1)
- Zero-byte CSV members
- Width ∉ {37, 39} (any unexpected schema)
- Internal trade_date ↔ filename mismatch
- Empty CSV (header only, no data rows)

Each entry needs: filename, failure mode, exact diagnostic detail.

### §3.3 Column-name evolution (REQUIRED — fugu did NOT do this)
Beyond cOpra/pOpra, do ANY other column names appear/disappear/rename across the 20-year span?

For each year, capture the canonical header tuple (alphabetized + sorted column-name set). Group files by header-signature and report distinct signatures with date ranges.

### §3.4 Date format consistency (REQUIRED)
For both `trade_date` and `expirDate` columns, sample at least 100 rows per year and verify format is consistent (M/D/YYYY with no leading zeros). Report any year where format varies or differs.

### §3.5 Row-count distribution (REQUIRED)
- Min/median/max row count per year
- Files with anomalously low row counts (<10% of yearly median) — list them
- Files with anomalously high row counts (>500% of yearly median) — list them

### §3.6 Ticker universe evolution (REQUIRED)
- Distinct ticker count per year (from first column)
- Top 50 new tickers added each year (vs prior year's universe)
- Top 50 tickers DROPPED each year (vs prior year's universe; survivorship signal)

### §3.7 Numeric anomalies (REQUIRED — sample-based, not exhaustive)
For 50 randomly-sampled files spanning the 20-year span:
- Count of rows with `NaN` / empty / null in any required (non-OPRA) column
- Count of rows with sentinel values (e.g., `-999`, `9999`, `inf`, `-inf`)
- Min/max of `stkPx`, `strike`, `yte` to spot impossible values
- Min/max of IV columns (`cMidIv`, `pMidIv`, `smoothSmvVol`) — sanity-check range
- Any rows where bid > ask (data quality red flag)

### §3.8 Intra-file row-width consistency (REQUIRED)
For every readable zip, count the row-width distribution and report any file where width is non-uniform (e.g., `{37: 100000, 39: 5}`).

### §3.9 Filename-vs-content date match (REQUIRED)
For every readable zip, verify internal `trade_date` (from row 1) matches the filename date. Report any mismatch — that's a labeling bug worth knowing about.

---

## §4 Deliverables

### §4.1 New files (all under `scripts/` or `optionsr_logs/probes/`)
1. `scripts/probe_orats_bulk.py` — main scanner script
   - Args: `--bulk-root PATH` (default `~/Desktop/ORATS_Historical_Bulk`), `--output-dir PATH`, `--workers N` (default 4)
   - Idempotent: re-running produces byte-identical outputs (sort deterministically before writing)
   - Uses only stdlib + pandas + pyarrow + pyyaml (no new dependencies)
   - Writes structured JSONL + human-readable Markdown
2. `optionsr_logs/probes/orats_bulk_probe_2026-06-29.jsonl`
   - One JSON object per scanned zip (success or failure)
   - Schema: `{"file": str, "file_date": str, "file_size": int, "status": "ok"|"dead_letter", "width": int|null, "row_count": int|null, "internal_trade_date": str|null, "internal_first_ticker": str|null, "header_sig": str|null, "has_cOpra": bool|null, "has_pOpra": bool|null, "row_width_dist": {int: int}|null, "dead_letter_reason": str|null}`
3. `optionsr_logs/probes/orats_bulk_probe_2026-06-29.md`
   - Human-readable report with sections matching §3.1–§3.9
   - Tables for distributions, lists for anomalies, exact counts for key boundary dates
   - Final section: "Operator doctrine questions" — explicit list of decisions the operator must make based on findings (e.g., "Should pre-2022 39-col files be treated as production data or quarantined?")
4. `optionsr_logs/probes/orats_bulk_probe_2026-06-29_header_signatures.jsonl`
   - One entry per distinct header signature observed
   - Schema: `{"signature_sha256": str, "column_count": int, "columns": [str], "first_seen_date": str, "last_seen_date": str, "occurrence_count": int}`
5. `tests/scripts/test_probe_orats_bulk.py` — unit tests for probe script logic
   - Idempotency: running twice produces byte-identical output
   - Synthetic fixtures: a hand-built 5-zip test bulk covering all known cases (37-col, 39-col, BadZip, empty CSV, multi-member)
   - Asserts probe correctly identifies each fixture case

### §4.2 Modified files
- None for production code
- `README.md` MAY add a brief "Probes" section pointing to `optionsr_logs/probes/`

### §4.3 Explicitly untouched
- All of `src/optionsr/`
- All of `LOCK-*.md`
- All of `optionsr_logs/decisions/`
- `m15_halt_report.md` (operator archives separately after merge)

---

## §5 Output format requirements (critical for downstream automation)

### §5.1 JSONL schema invariants
- One JSON object per line, sorted by file_date ascending
- Every required field present in every object (NULL where N/A, never missing)
- Deterministic key ordering within each object (alphabetical)
- UTC timestamps where applicable, ISO 8601 with Z suffix
- File sizes in bytes (integers, never KB/MB strings)

### §5.2 Markdown report structure
Headers MUST be exactly:
```
# ORATS Bulk Probe — 2026-06-29
## Section 1 — Width and schema inventory
## Section 2 — Corruption and edge cases
## Section 3 — Column-name evolution
## Section 4 — Date format consistency
## Section 5 — Row-count distribution
## Section 6 — Ticker universe evolution
## Section 7 — Numeric anomalies (sampled)
## Section 8 — Intra-file row-width consistency
## Section 9 — Filename-vs-content date mismatches
## Operator doctrine questions
```

The "Operator doctrine questions" section is mandatory and MUST list each decision the operator needs to make, with: (a) what the data shows, (b) the question, (c) candidate answers with tradeoffs.

### §5.3 Performance budget
- Full scan of 4903 zips MUST complete in ≤ 30 minutes on operator's Mac
- Memory budget ≤ 4 GB (no loading multiple full files at once)
- Use multiprocessing.Pool for parallelism; default 4 workers
- Progress logging every 100 files (JSON event lines to stderr)

---

## §6 Test strategy

### §6.1 Unit tests (`tests/scripts/test_probe_orats_bulk.py`)
- `test_probe_idempotent` — run twice on same fixture, byte-identical JSONL output
- `test_probe_handles_37col_csv` — synthetic 37-col fixture, verify width=37, has_cOpra=False
- `test_probe_handles_39col_csv` — synthetic 39-col fixture, verify width=39, has_cOpra=True, position=1
- `test_probe_handles_bad_zip` — corrupt zip, verify status=dead_letter, reason starts with "bad_zip"
- `test_probe_handles_empty_csv` — valid zip with 0-byte member, verify status=dead_letter, reason="empty_csv_member"
- `test_probe_handles_multi_member` — zip with 2 CSVs, verify status=dead_letter, reason starts with "expected 1 csv member"
- `test_probe_detects_filename_date_mismatch` — file `20210315.zip` with internal `3/16/2021`, verify mismatch flagged
- `test_header_signature_grouping` — multiple files with identical headers group to one signature
- `test_jsonl_deterministic_sort` — files in random order; output sorted by file_date asc

### §6.2 No integration tests against real bulk in CI
- The CI runner does NOT have the bulk; tests use synthetic fixtures only
- Real-bulk run is operator-side, gated by `--bulk-root` flag pointing at Desktop location

---

## §7 CI gates (must pass before operator merge)

1. `uv run pytest tests/scripts/test_probe_orats_bulk.py -v` — green
2. `uv run pytest` — full suite still green (no regressions in unrelated tests)
3. `uv run ruff check scripts/probe_orats_bulk.py tests/scripts/test_probe_orats_bulk.py` — clean
4. `uv run mypy scripts/probe_orats_bulk.py` — clean (relaxed; OK to add `# type: ignore` for pandas where needed)
5. `uv run import-linter` — clean (probe is in scripts/, not src/, so doesn't affect existing contracts)
6. `bash .claude/hooks/ship-rule-check.sh` — clean
7. Operator-side dry-run: `uv run python scripts/probe_orats_bulk.py --bulk-root ~/Desktop/ORATS_Historical_Bulk --output-dir /tmp/probe_test --workers 1 --limit 10` — completes in <2 min, emits 10 JSONL lines + abbreviated MD

---

## §8 Operator workflow (after fugu PASS)

1. Fugu emits PASS report with: branch sha, gate results, commit message at `/tmp/probe_commit_msg.txt`, file list
2. Operator runs M14 commit ceremony (adapted from `M15_commit_ceremony.md`): branch verify → gate replay → commit → push → PR open → squash merge
3. **AFTER MERGE**, operator runs probe full-scale on Mac:
   ```
   cd ~/Documents/Projects/optionsrr
   git pull
   uv run python scripts/probe_orats_bulk.py \
     --bulk-root ~/Desktop/ORATS_Historical_Bulk \
     --output-dir optionsr_logs/probes \
     --workers 4
   ```
4. Operator commits the resulting `orats_bulk_probe_2026-06-29.{md,jsonl}` + `_header_signatures.jsonl` files directly to main (these are data artifacts, not code; treat like the `_manifests/` SHA256 files)
5. Operator + AI (this assistant) review probe report together
6. Operator ratifies doctrine answers to the "Operator doctrine questions" section
7. **THEN** AI drafts a clean PR-ORATS-INGEST-002 (replaces v0/v1/v2 of M1.5 INGEST) keyed entirely to ratified doctrine

---

## §9 HALT triggers (must STOP and emit HALT report, NOT improvise)

1. Bulk root does not exist or has !=4903 zips — HALT and ask
2. Any required §3 dimension produces a result that meaningfully contradicts §2.2 (e.g., total zip count != 4903, or first-39-col-date != 2021-03-12, or BadZip count differs from 81 by more than 5%) — HALT and report
3. Probe runtime exceeds 60 min on real bulk — HALT (perf budget breach)
4. Memory usage exceeds 8 GB — HALT
5. Discovery of a new schema width not in {37, 39, 0} that isn't trivially "corrupted file" — HALT and ask

---

## §10 Commit message template (operator commits; fugu drafts at `/tmp/probe_commit_msg.txt`)

```
PR-ORATS-PROBE-001 — discovery-first survey of the ORATS bulk

What:
- Adds scripts/probe_orats_bulk.py and tests/scripts/test_probe_orats_bulk.py
- Empty optionsr_logs/probes/ directory created (probe outputs written post-merge)

Why:
- M1.5 INGEST drafting attempt (v0/v1/v2) revealed assumed doctrine was wrong on real data
- Discovery-first: scan ALL zips, report empirical reality, THEN draft INGEST doctrine
- L24/L25/L26/L27/L28/L29 lessons banked from M1.5 halt cycle informed this PR

How verified:
- 9 unit tests pass on synthetic fixtures (no real bulk in CI)
- ruff/mypy/import-linter clean
- ship-rule-check clean
- Operator-side dry-run (--limit 10) completed in <2 min

Risks:
- Probe is read-only against bulk; no risk of mutation
- Full real-bulk scan happens post-merge as operator-side action; commits artifacts to main

Refs:
- PR-ORATS-INGEST-001_Lead_prompt.md (superseded; historical)
- PR-ORATS-INGEST-001_AMENDMENT_v1.md (superseded; historical)
- PR-ORATS-INGEST-001_AMENDMENT_v2.md (drafted, never dispatched; historical)
- m15_halt_report.md (fugu's two-pass HALT analysis; archives post-merge)
- LOCK-045 §5.2 (ORATS transcode contract — informs but does NOT bind probe)
- M1.5 INGEST doctrine deferred to PR-ORATS-INGEST-002 post-probe ratification
```

NO `Co-Authored-By: Claude`. NO `🤖 Generated with Claude Code`.

---

## §11 Workflow

1. Fugu starts FRESH branch `probe/orats-bulk-001` off `main@fd25778` (do NOT continue on `m15/orats-ingest`)
2. Verifies §2.1 (bulk root exists, 4903 zips present)
3. Implements §4 deliverables
4. Tests against synthetic fixtures (§6.1)
5. Runs §7 CI gates locally, iterates until green
6. Optionally runs a small `--limit 10` dry-run on real bulk to sanity-check (no commit of dry-run output)
7. Drafts commit message to `/tmp/probe_commit_msg.txt`
8. Emits PASS report with: branch sha, gate results, file list, dry-run sample output (if attempted)

DO NOT run the full 4903-zip scan inside fugu's session — that's operator's post-merge action.

DO NOT delete or move `m15_halt_report.md` — it stays at repo root for operator archival.

DO NOT touch the existing `m15/orats-ingest` branch or its files (transcode.py if any was started, etc.).

---

## §12 Out of scope (deferred to PR-ORATS-INGEST-002 post-probe)

- Any production transcode logic (zip → Parquet)
- Any S3 writes to `orats-strikes/parquet/`
- Schema doctrine decisions (NULL handling, dead-letter contracts, golden fixtures)
- Daily ingest wrapper (`orats_daily_ingest.py`)
- Expiry calendar implementation (`expiry_calendar.py`)
- LOCK-045 §5.2 contract realization

These ALL wait for probe ratification.

---

## §13 Lessons informing this PR (L24–L29 from M1.5 halt cycle)

- **L24** Multi-year substrate prompts MUST verify schema across full date span
- **L25** Multi-agent adversarial verification is essential
- **L26** Doctrine decisions are operator's, never improvised
- **L27** Real-world data substrates have non-monotonic schema transitions
- **L28** Dead-letter contracts are mandatory for production data substrates
- **L29** Adversarial multi-pass verification with explicit re-derivation catches hidden assumptions

This PR's structure (discovery-first, doctrine-second) is the structural answer to L29. By making empirical reality the input to doctrine drafting (not the other way around), future M1.5+ work avoids the v0/v1/v2 spiral.

END OF PROMPT.
