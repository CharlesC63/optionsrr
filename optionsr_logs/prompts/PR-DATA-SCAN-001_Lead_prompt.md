# PR-DATA-SCAN-001 — `minute_aggs` vs `day_aggs` rollup-gap scan

**Type:** Lead prompt (Computer-drafted, Cursor-executed)
**Dispatch target:** Cursor `agent` (macOS CLI)
**Base:** `main` (post-PR#189 merge)
**Priority:** P1-Data — must land before Phase 4.5 ORATS integrity panel kickoff
**Blocks:** Phase 4.5 clean-substrate assumption
**Blocked by:** PR #189 merge to `main`
**Doctrine citations:**
- Phase 3.5 synthesis line 32 (SIVB reference case)
- Phase 3.5 synthesis line 78 (survivorship-bias exoneration)
- Phase 3.5 synthesis line 16 (P1-Data classification)
- HANDOFF_STATE.md — Cursor is exclusive git-commit seam (D55)
- `.cursorrules` §5 — operator-only merge
- `orchestrator_charter.md` §4.3 — canonical prompt path `optionsr_logs/prompts/`

---

## 1. Objective

Produce a full-history `(ticker, date)` set-diff between `s3://optionsrr-massive-flatfiles/us_stocks_sip/minute_aggs_v1/**` and `.../day_aggs_v1/**` to detect every ticker-date where minute bars exist but the daily rollup is silently absent. SIVB on 2023-03-10 is the known reference case (274 minute bars, no day row). This scan generalizes that defect class across the entire equities substrate.

**Success criteria:**
- Every `(ticker, date)` gap flagged with a classification
- Manifest is deterministic, re-runnable, SHA256-provenanced
- Zero false positives on synthetic fixture
- SIVB 2023-03-10 appears in output as expected reference
- Scan completes in <30 min single-pass on M3 Max

---

## 2. Deliverables

### 2.1 Script — `scripts/scan_minute_day_gaps.py`

**Interface:**
```bash
~/.local/bin/uv run --no-sync python scripts/scan_minute_day_gaps.py \
  --minute-prefix s3://optionsrr-massive-flatfiles/us_stocks_sip/minute_aggs_v1/ \
  --day-prefix    s3://optionsrr-massive-flatfiles/us_stocks_sip/day_aggs_v1/ \
  --start-date 2003-09-10 \
  --end-date   2026-07-04 \
  --output-manifest data/audits/minute_day_gap_manifest.parquet \
  --output-summary  optionsr_logs/audits/phase3.5/minute_day_gap_summary.md \
  --output-provenance data/manifests/scan_minute_day_2026-07-06.json
```

**Behavior:**
1. Enumerate all `.csv.gz` files under both prefixes within the date range
2. For each date, load minute-agg unique tickers and day-agg unique tickers as two sets
3. Compute `minute_only = minute_set - day_set` (the gap population)
4. For each `(ticker, date)` in the gap:
   - Count minute bars for that ticker
   - Check adjacency: does day_agg have this ticker in the `[date-5, date-1]` window? (delisting signal)
   - Check adjacency: does day_agg have this ticker in the `[date+1, date+5]` window? (halt/recovery signal)
5. Classify each gap into one of:
   - `delisted_final_day` — ticker in prior 5-day window, absent in forward 5-day window (SIVB pattern)
   - `halt_partial_day` — ticker present in both prior and forward windows (single-day dropout)
   - `pre_ipo_leak` — ticker absent in prior window, present in forward window
   - `isolated` — ticker absent in both windows (single lone gap, likely data error)
   - `unknown` — any other pattern
6. Emit three artifacts (see 2.2–2.4)

**Implementation constraints:**
- Use `polars` for CSV.gz reads (already in `pyproject.toml`)
- S3 access via `boto3` + existing lake-access allowlist (see `tests/test_lake_access_allowlist.py` landed in PR #189)
- No new dependencies
- Single-pass streaming — do NOT load entire substrate into memory
- Deterministic ordering: sort output by `(date ASC, ticker ASC)`

### 2.2 Manifest — `data/audits/minute_day_gap_manifest.parquet`

Schema:
| column | type | description |
|---|---|---|
| `ticker` | `str` | e.g. `SIVB` |
| `date` | `date` | e.g. `2023-03-10` |
| `minute_bar_count` | `uint32` | e.g. `274` |
| `day_bar_present` | `bool` | always `false` (this is a gap manifest) |
| `gap_class` | `enum` | one of the 5 classes above |
| `prior_window_present` | `bool` | ticker present in `[date-5, date-1]` day_aggs |
| `forward_window_present` | `bool` | ticker present in `[date+1, date+5]` day_aggs |
| `first_minute_ts` | `datetime` | first minute bar of the day |
| `last_minute_ts` | `datetime` | last minute bar of the day |

### 2.3 Summary — `optionsr_logs/audits/phase3.5/minute_day_gap_summary.md`

Sections:
1. **Executive summary** — total gap count, class histogram, date range covered
2. **Top offenders** — top 20 tickers by gap count, one-line rationale each
3. **SIVB reference case** — highlighted paragraph confirming detection matches synthesis line 32
4. **Gap-class distribution table** — count and % per class
5. **Recommended remediation actions per class:**
   - `delisted_final_day` → forward-fill guard in backtest engine (accept ticker exit)
   - `halt_partial_day` → treat as missing-day observation, do not synthesize
   - `pre_ipo_leak` → exclude ticker until first day_agg date
   - `isolated` → escalate to LOCK-047 (Data Validation Doctrine, pending)
   - `unknown` → escalate individually
6. **Provenance line:** manifest SHA256, run timestamp, invoker

### 2.4 Provenance — `data/manifests/scan_minute_day_2026-07-06.json`

```json
{
  "scan_id": "minute_day_gap_2026-07-06",
  "invoked_at": "<ISO-8601 UTC>",
  "invoker": "cursor-agent",
  "s3_minute_prefix": "s3://...",
  "s3_day_prefix": "s3://...",
  "date_range": ["2003-09-10", "2026-07-04"],
  "minute_files_scanned": <int>,
  "day_files_scanned": <int>,
  "total_gaps": <int>,
  "gap_class_counts": { "delisted_final_day": <int>, ... },
  "manifest_sha256": "<hex>",
  "summary_sha256": "<hex>",
  "runtime_seconds": <float>
}
```

### 2.5 Test — `tests/test_minute_day_scan.py`

Fixture with 3 synthetic ticker-dates:
1. `FAKE_DELIST` — 200 minute bars on 2024-05-15, present in day_aggs 2024-05-10 to 2024-05-14, absent thereafter → must classify as `delisted_final_day`
2. `FAKE_HALT` — 50 minute bars on 2024-06-20, present in day_aggs before and after → must classify as `halt_partial_day`
3. `FAKE_IPO` — 150 minute bars on 2024-07-01, absent before, present after → must classify as `pre_ipo_leak`

Assertions:
- All 3 detected
- Correct classification for each
- Manifest schema matches 2.2
- Provenance JSON valid
- No other tickers flagged

---

## 3. Execution constraints (mandatory)

- **Commit doctrine:** `git -c commit.gpgSign=false commit -m "..."` — GPG broken, `-c` BEFORE subcommand
- **No `Co-Authored-By: Claude` and NO `🤖 Generated with Claude Code` in commit messages**
- **No `declare -A`** (macOS bash 3.2)
- **Python invocation:** `~/.local/bin/uv run --no-sync python …`
- **D40:** operator-only-write on `optionsr_logs/decisions/**` — this PR touches none
- **D55:** Cursor is sole commit seam
- **Merge:** operator only, per `.cursorrules` §5

---

## 4. CI expectations

All 19 gates green: `autonomy_test_label_guard`, `contract-compat`, `evidence_chain`, `generated_trial_manifest_guard`, `guild_hook`, `import_linter`, `lint-doctrine-numbering`, `lint-doctrine-promotion`, `lock-ledger-disk-sync`, `lock-ratification-completeness`, `lock_integrity`, `per_ticker_guard`, `pytest`, `quant-write-scope`, `registry_guard`, `secret_scan`, `ship-rule`, `trial_manifest_guard`, `universe_lock`.

Anticipated flags:
- `secret_scan` — ensure S3 URIs contain no signed query params
- `per_ticker_guard` — new script reads full substrate; verify allowlist covers `us_stocks_sip/*`
- `pytest` — new test file must pass with `-x` and add <5s to suite
- `evidence_chain` — link summary md back to Phase 3.5 synthesis line 32

---

## 5. PR body template

```
## Summary
Detects the SIVB-class defect (minute bars present, day_agg absent) across the full equities substrate. Produces a classified gap manifest for downstream remediation. Blocks Phase 4.5 kickoff on clean-equities assumption.

## Motivation
Phase 3.5 synthesis line 32 identified SIVB 2023-03-10 as a single case. This PR generalizes to catch all instances.

## Deliverables
- `scripts/scan_minute_day_gaps.py`
- `data/audits/minute_day_gap_manifest.parquet`
- `optionsr_logs/audits/phase3.5/minute_day_gap_summary.md`
- `data/manifests/scan_minute_day_2026-07-06.json`
- `tests/test_minute_day_scan.py`

## Reference case
SIVB 2023-03-10 appears in manifest with `gap_class=delisted_final_day`, `minute_bar_count=274`, matching Phase 3.5 synthesis expectation.

## Provenance
- Base: `main` @ <post-#189 SHA>
- Runtime: <seconds>
- Manifest SHA256: <hex>
- Summary SHA256: <hex>

## Deviations disclosed
<any deviations from this Lead prompt>
```

---

## 6. Handoff

After Cursor lands PR:
1. Operator merges
2. Computer reads `minute_day_gap_summary.md`, updates HANDOFF_STATE row for todo item #12 → COMPLETE
3. Phase 4.5 ORATS integrity panel unblocks (options-substrate scope only, equities cleared)
4. Any `isolated`-class gaps escalate to LOCK-047 draft as first Data Validation Doctrine test cases

---

**ACK format required:** `proceed` / `Proceed` / `PROCEED`
