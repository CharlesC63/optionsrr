# EDGE-13 STRIKES HEAL RUNBOOK — Path A: re-download the 21 truncated strike days, scoped re-transcode, disclosure re-stamp, gap closure, $0 retest dispatch

**Date:** 2026-08-06 (evening)
**Status:** operator runbook (read-only investigation; every claim cited; four-probe run for every absence claim; all sizes/day-counts measured live tonight from this checkout and `/Users/charleslyding/Desktop/ORATS_Historical_Bulk`)
**Cross-check:** independently verified 2026-08-06 (late) by a read-only verifier — 5/21 archive rows re-measured exact; transcoder flags confirmed against `scripts/ingest/transcode_orats_strikes.py` source (no `--days` exists; `--budget-*` required; `--overwrite-legacy` present); EDGE-13 window quotes match `retest_queue.md` verbatim; EDGE-01 non-arming statement confirmed; §2.2 sidecar table re-read exact; three line-cites corrected in place, marked [VERIFIER].
**Ruling context:** Path A ruled — the operator re-downloads the 21 truncated zips themselves. Every mirror/S3 write below is an **operator act** (LOCK-048 am-001: vendor data enters only via operator-run bulk mirrors; research never calls vendor APIs). Preregs referenced in §6 are PROPOSALS; committing a prereg or queuing a campaign stays an operator act.
**LLM boundary (LOCK-040 §D6.1):** every number below is a measurement, a deck-printed value, or a recorded/preregistered value — the two genuinely tunable numbers (the R4 budget ceilings for the heal run, §2.4) and one decision (the iv_surface dv bump, §5) are explicit **OPERATOR-SETS** blanks.

---

## 0. What this heals and why it matters

`config/data_coverage.yaml:546-558` — gap `orats-strikes-pause-tail-2025-05-06` (dataset `strikes`, tickers `*`, 2025-05-01..2025-06-30, `status: open`) is the registered gap that parks the EDGE-13 squeeze_ultra retest. Its note has two parts: (a) "the SMV strikes mirror is materially thin 2025-05-01..2025-06-30 (EDGE-01/EDGE-13's shared blind tail)" and (b) "plus 21 truncated-zip days inside 2024-07-01..2025-06-30 per config/truncated_strike_days.txt. Closes on the operator's SMV bulk top-up + re-mirror/transcode of the affected day zips."

Tonight's measurements (§4.1) show part (a) is **already healed in the lake** — the thin claim is stale. Part (b) — the 21 truncated days — is what this runbook heals. EDGE-13's re-keyed retest condition is `datasets: [strikes, bars]`, universe SPY/QQQ/IWM/DIA, window 2024-07-01..2025-06-30 (`optionsr_logs/research/retest_queue.md:64-67`), and `window_covered` is fail-closed (`src/optionsr/agents/research/data_coverage.py:271-303`) — the edge re-arms exactly when this gap entry flips to closed (§4.3).

The truncated days are real blind spots in EDGE-13's own universe: the local lake partitions `SPY/QQQ/IWM/DIA _strikes_2024-08.parquet` each contain exactly 20 trade dates and are missing exactly 2024-08-01 and 2024-08-07 (measured tonight, `data/cache/orats_lake/historical/<T>/strikes/yyyy=2024/mm=08/`).

---

## 1. The 21-file list

Source: `config/truncated_strike_days.txt` (83 disclosed days total, header lines 1-4; the 21 inside 2024-07-01..2025-06-30 are lines 27-47; both counts re-verified tonight: `grep -vc "^#"` → 83, in-window grep → 21).

Filename pattern: `ORATS_SMV_Strikes_YYYYMMDD.zip` (`src/optionsr/ingest/orats/strikes_transcode.py:118` `_ZIP_NAME_RE`). Destination = the Desktop archive year directory (the operator-local bulk that seeded the S3 mirror — `optionsr_logs/build_2026_07_10/BUCKET_STUDY.md:40-43`). Current corrupt sizes: `stat -f %z`, measured tonight. Expected healthy size: mean of the two nearest healthy trading-day neighbors in the same archive, measured tonight (per-file below — the flat "~85-95 MB" prior only fits 2025-02 onward; measured healthy neighbors actually run **~67-92 MB**, growing through the window).

| # | Day | File (place in `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/<year>/`) | Corrupt size now (bytes) | Expected healthy (neighbor mean) |
|---|------------|----------------------------------------|-------------|----------|
| 1 | 2024-08-01 | `2024/ORATS_SMV_Strikes_20240801.zip` | 1,944,367 (1.9 MB) | ~68.5 MB (67.6 / 69.4) |
| 2 | 2024-08-07 | `2024/ORATS_SMV_Strikes_20240807.zip` | 5,594,095 (5.6 MB) | ~69.1 MB (67.4 / 70.9) |
| 3 | 2024-09-12 | `2024/ORATS_SMV_Strikes_20240912.zip` | 4,341,287 (4.3 MB) | ~67.2 MB (68.0 / 66.4) |
| 4 | 2024-10-07 | `2024/ORATS_SMV_Strikes_20241007.zip` | 238,403 (0.2 MB) | ~71.5 MB (71.5 / 71.5) |
| 5 | 2024-10-14 | `2024/ORATS_SMV_Strikes_20241014.zip` | 2,264,103 (2.3 MB) | ~72.0 MB (71.3 / 72.8) |
| 6 | 2024-10-16 | `2024/ORATS_SMV_Strikes_20241016.zip` | 13,936,927 (13.9 MB) | ~73.5 MB (71.3 / 75.7) |
| 7 | 2024-11-11 | `2024/ORATS_SMV_Strikes_20241111.zip` | 1,239,179 (1.2 MB) | ~71.7 MB (71.8 / 71.5) |
| 8 | 2024-11-29 | `2024/ORATS_SMV_Strikes_20241129.zip` | 377,546 (0.4 MB) | ~77.5 MB (70.8 / 84.2) |
| 9 | 2024-12-16 | `2024/ORATS_SMV_Strikes_20241216.zip` | 512,526 (0.5 MB) | ~84.0 MB (12-13: 84.9 / 12-17: 83.1) |
| 10 | 2024-12-19 | `2024/ORATS_SMV_Strikes_20241219.zip` | 1,265,474 (1.3 MB) | ~86.1 MB (83.5 / 88.7) |
| 11 | 2024-12-31 | `2024/ORATS_SMV_Strikes_20241231.zip` | 2,428,954 (2.4 MB) | ~82.5 MB (82.0 / 83.0) |
| 12 | 2025-01-14 | `2025/ORATS_SMV_Strikes_20250114.zip` | 934,954 (0.9 MB) | ~82.3 MB (82.8 / 81.9) |
| 13 | 2025-01-16 | `2025/ORATS_SMV_Strikes_20250116.zip` | 1,680,770 (1.7 MB) | ~83.5 MB (81.9 / 85.0) |
| 14 | 2025-01-23 | `2025/ORATS_SMV_Strikes_20250123.zip` | 759,618 (0.8 MB) | ~80.7 MB (80.6 / 80.8) |
| 15 | 2025-01-24 | `2025/ORATS_SMV_Strikes_20250124.zip` | 1,330,362 (1.3 MB) | ~80.7 MB (80.6 / 80.8) |
| 16 | 2025-02-12 | `2025/ORATS_SMV_Strikes_20250212.zip` | 6,551,905 (6.6 MB) | ~84.1 MB (83.4 / 84.8) |
| 17 | 2025-02-18 | `2025/ORATS_SMV_Strikes_20250218.zip` | 3,057,770 (3.1 MB) | ~89.5 MB (90.6 / 88.4) |
| 18 | 2025-02-19 | `2025/ORATS_SMV_Strikes_20250219.zip` | 1,528,362 (1.5 MB) | ~89.5 MB (90.6 / 88.4) |
| 19 | 2025-03-28 | `2025/ORATS_SMV_Strikes_20250328.zip` | 4,581,274 (4.6 MB) | ~84.7 MB (84.0 / 85.3) |
| 20 | 2025-04-07 | `2025/ORATS_SMV_Strikes_20250407.zip` | 1,998,858 (2.0 MB) | ~92.3 MB (92.4 / 92.2) |
| 21 | 2025-04-14 | `2025/ORATS_SMV_Strikes_20250414.zip` | 1,295,546 (1.3 MB) | ~91.0 MB (91.3 / 90.7) |

Incidental observation (no action needed): `2024/ORATS_SMV_Strikes_20241215.zip` is 388 bytes — but 2024-12-15 is a Sunday, it is not in the disclosure list, not in any transcode sidecar `days_failed`, and the transcoder never staged it. It matches BUCKET_STUDY's sub-1KB inventory note (`BUCKET_STUDY.md:44-47`). It polluted a naive neighbor calculation for #9 above (corrected to 12-13/12-17); leave it alone or delete it from the Desktop copy — it does not affect the lake.

**Per-file verify (after each re-download replaces the file in place):**

```bash
unzip -t /Users/charleslyding/Desktop/ORATS_Historical_Bulk/2024/ORATS_SMV_Strikes_20240801.zip
# → "No errors detected in compressed data" and exit 0; repeat per file
```

**Whole-batch verification snippet (all 21; prints size + integrity per file, fails loud):**

```bash
cd /Users/charleslyding/Desktop/ORATS_Historical_Bulk
FAIL=0
for d in 20240801 20240807 20240912 20241007 20241014 20241016 20241111 20241129 \
         20241216 20241219 20241231 20250114 20250116 20250123 20250124 20250212 \
         20250218 20250219 20250328 20250407 20250414; do
  f="${d:0:4}/ORATS_SMV_Strikes_${d}.zip"
  sz=$(stat -f %z "$f")
  if unzip -tq "$f" >/dev/null 2>&1; then st=OK; else st=BAD; FAIL=1; fi
  printf "%s  %10d bytes  %s\n" "$f" "$sz" "$st"
  # healthy files in this window are ~67-92 MB (table above); anything <20 MB is still truncated
  [ "$sz" -lt 20000000 ] && { echo "  ^^ SIZE STILL SUSPECT (<20MB)"; FAIL=1; }
done
[ $FAIL -eq 0 ] && echo "ALL 21 HEALTHY" || echo "SOME FILES STILL BAD — do not proceed"
```

(The <20 MB threshold is BUCKET_STUDY's own truncation screen for 2022-2026: "exactly 80 files < 20 MB in 2022-2026", `BUCKET_STUDY.md:44-46`.)

---

## 2. The scoped re-transcode

### 2.1 First: push the 21 healed zips to the S3 vendor mirror (operator act)

The transcoder discovers day zips from **S3**, not from the Desktop: `list_smv_zip_keys` lists `orats/smv_strikes/{YYYY}/` on the canonical bucket (`strikes_transcode.py:117` `_SMV_PREFIX = "orats/smv_strikes"`, `:164-190`; bucket = `CANONICAL_BUCKET` = `OPTIONSRR_RESEARCH_BUCKET`, `src/optionsr/ingest/orats/paths.py:23`, sole literal in `src/optionsr/lib/buckets.py`). The S3 mirror currently holds the truncated bytes — that is exactly what made the transcode fail with `BadZipFile` and record the 21 days in the sidecars (§2.2).

Do **not** use `scripts/upload_orats_bulk.py` for this: it targets the pre-LOCK-045 layout — flat keys under `orats-strikes/raw/` (`upload_orats_bulk.py:37` `DEFAULT_PREFIX`, `:190` `key=f"{prefix}{path.name}"` with no year subdirectory) and its preflight hard-fails outside 4,500-5,200 zips (`:48-49`, `:164-168`), so a 21-file run cannot pass. The current mirror layout (`orats/smv_strikes/{YYYY}/…`) was produced by the operator-local bulk sync of 2026-07-05/06 (`BUCKET_STUDY.md:40-43`). The targeted heal is a plain operator-run copy:

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
BUCKET=$(PYTHONPATH=src python3 -c "from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET as b; print(b)")
cd /Users/charleslyding/Desktop/ORATS_Historical_Bulk
for d in 20240801 20240807 20240912 20241007 20241014 20241016 20241111 20241129 \
         20241216 20241219 20241231 20250114 20250116 20250123 20250124 20250212 \
         20250218 20250219 20250328 20250407 20250414; do
  y=${d:0:4}
  aws s3 cp "$y/ORATS_SMV_Strikes_${d}.zip" \
    "s3://$BUCKET/orats/smv_strikes/$y/ORATS_SMV_Strikes_${d}.zip"
done
# verify: each object now reports the healthy size from the §1 table
for d in 20240801 20240807 20240912 20241007 20241014 20241016 20241111 20241129 \
         20241216 20241219 20241231 20250114 20250116 20250123 20250124 20250212 \
         20250218 20250219 20250328 20250407 20250414; do
  y=${d:0:4}
  aws s3api head-object --bucket "$BUCKET" \
    --key "orats/smv_strikes/$y/ORATS_SMV_Strikes_${d}.zip" --query ContentLength
done
```

Provenance note: the 2026-07-06 ingest manifest (`_manifests/` per-object sha256, `BUCKET_STUDY.md:69-72`) will no longer match these 21 objects; that manifest is a historical record of the original sync, and this memo plus the §3 disclosure PR are the provenance of the heal (WHAT_OPTIONSRR_IS §8a discipline).

### 2.2 There is no per-day flag — day scoping is month scoping + sidecar heal-on-resume

Four-probe-adjacent verification: the driver `scripts/ingest/transcode_orats_strikes.py` accepts only `--months`/`--start-month --end-month`, `--tickers`, `--staging`, `--no-publish`, `--no-local-mirror`, `--budget-requests`, `--budget-gb`, `--forbid-from/to`, `--overwrite-legacy` (`transcode_orats_strikes.py:66-87`). No `--days` exists. Day-level scoping happens **inside** `run_month` via the resume sidecar, and it is designed exactly for this heal:

- `TranscodeSidecar.days_failed` "records source-side casualties … and are RETRIED on every resume so a re-mirrored day heals automatically on the next run" (`src/optionsr/ingest/orats/strikes_transcode.py:344-349`).
- A month previously marked complete WITH failed days **re-opens** on resume: `strikes_transcode.py:495-505` ("O-3b: … the sidecar contract's promised heal-on-resume behavior (a still-broken day just re-records; a healed source day stages and clears its days_failed entry)").
- Already-staged days are skipped (`:517-519` — resume from the sidecar, never from file existence), so only the healed days are downloaded and re-staged; a successful stage pops the day from `days_failed` (`:543`).

The local sidecars are present and are exactly the resume state we need (verified tonight, `data/cache/orats_transcode_staging/<month>/sidecar.json`): the nine affected months are all `complete: true` and their `days_failed` sets union to precisely the 21 days —

| Month | staged | days_failed |
|---|---|---|
| 2024-08 | 20 | 2024-08-01, 2024-08-07 |
| 2024-09 | 19 | 2024-09-12 |
| 2024-10 | 20 | 2024-10-07, 2024-10-14, 2024-10-16 |
| 2024-11 | 18 | 2024-11-11, 2024-11-29 |
| 2024-12 | 20 | 2024-12-16, 2024-12-19, 2024-12-31 |
| 2025-01 | 16 | 2025-01-14, 2025-01-16, 2025-01-23, 2025-01-24 |
| 2025-02 | 16 | 2025-02-12, 2025-02-18, 2025-02-19 |
| 2025-03 | 20 | 2025-03-28 |
| 2025-04 | 19 | 2025-04-07, 2025-04-14 |

(2025-05: 21 staged / 0 failed; 2025-06: 20 staged / 0 failed — see §4.1.)

### 2.3 `--overwrite-legacy` is MANDATORY for this run

Without it, the run would skip **exactly the partitions EDGE-13 needs**. `run_month` skips any `(ticker, year, month)` triple returned by `list_legacy_strike_partitions` unless `--overwrite-legacy` is passed (`transcode_orats_strikes.py:114-117`, `strikes_transcode.py:585-589`), and that function lists **every currently-existing** strikes partition for the 22-ETF `CHAIN_UNIVERSE` (`strikes_transcode.py:696-730`; `CHAIN_UNIVERSE` = SPY/QQQ/IWM/DIA + 18 sector/industry ETFs, `src/optionsr/data/orats_lake.py:137-143`) — it cannot distinguish legacy REST-built from transcode-built partitions. SPY/QQQ/IWM/DIA partitions for these months exist **now**, so they would all land in the skip set and the heal would never reach them.

Overwriting is safe here, evidence: the current partitions for these months are transcode-built, not legacy REST — each of SPY/QQQ/IWM/DIA `2024-08` holds exactly 20 days missing exactly the two truncated days (measured tonight); a REST-built partition would not depend on the SMV zips and would carry all 22 sessions. Regeneration from all staged days (now including the healed ones) is a strict superset of current content. The O-0 byte-stability-vs-source-uniformity caveat (`strikes_transcode.py` docstring and `run_month` docstring `:462-464`) is thereby satisfied by measurement for this scope; keep the run scoped to exactly these nine months so no genuinely-legacy month elsewhere is touched.

### 2.4 The command (operator-run, main checkout, repo root — the staging path is relative: `transcode_orats_strikes.py:44`)

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
PYTHONPATH=src uv run --no-sync python scripts/ingest/transcode_orats_strikes.py \
    --months 2024-08 2024-09 2024-10 2024-11 2024-12 2025-01 2025-02 2025-03 2025-04 \
    --overwrite-legacy \
    --budget-requests <OPERATOR-SETS> --budget-gb <OPERATOR-SETS>
```

Budget flags are required arguments (R4 rail — overruns HALT, never degrade: `transcode_orats_strikes.py:78-79`, `strikes_transcode.py:41-43`). The values are **OPERATOR-SETS**. For calibration only (populations stated, per project doctrine): the deck-printed O-2 ceiling for the 55-month whole-market window was `--budget-requests 1500000 --budget-gb 700` (`transcode_orats_strikes.py:13-16` — a ceiling, not measured usage). This run's spend structure: 21 zip GET+HEADs (~1.6 GB download per §1 healthy sizes), then full re-publish of all nine months — roughly (~5,800 tickers × 9 months × 2 PUTs) ≈ 10^5 PUT requests plus the partition bytes uploaded, plus one universe-manifest read-modify-write per month.

Do NOT pass `--tickers`: an allowlist slice can never mark a month complete (`strikes_transcode.py:622-629`) and would poison nothing but also republish nothing beyond the slice — the month must complete as a full-market run for the sidecar to republish to S3 (§3 depends on this).

### 2.5 What partitions get touched, and exactly how amending works (read from the code)

- **Stage:** only the 21 healed days are downloaded and transformed; each becomes `staging/{YYYY-MM}/day_YYYYMMDD.parquet` written tmp + `os.replace` — atomic on APFS, a crash leaves no partial file (`strikes_transcode.py:21-23`, `:396-400`).
- **Assemble:** the month is rebuilt **from scratch, in memory, from ALL staged day parquets** (the 16-20 previously staged days plus the healed ones) as zero-copy Arrow slices; each (ticker, month) frame is cut and concatenated whole (`:25-27`, `:562-579`).
- **Publish:** each `historical/{ticker}/strikes/yyyy=YYYY/mm=MM/{ticker}_strikes_{YYYY-MM}.parquet` is written **ONCE as a single S3 PUT** of the complete regenerated partition, plus one manifest-json PUT ("S3 object writes are atomic — a key either fully exists or doesn't, so readers can never see a torn partition", `:28-30`, `:591-605`). So the answer to "how does the transcoder amend an existing month partition?" is: **it does not amend — it atomically replaces the whole partition with a regeneration from all staged days. There is no GET-modify-PUT, no append, and no byte-guard on the strikes dataset** (the R3' byte-guard is an iv_surface-only mechanism — §5). Re-publishing is explicitly idempotent (`:506-511`).
- **Local mirror:** the same regenerated bytes land in `data/cache/orats_lake/…` via tmp + `os.replace` (atomic; `:606-611`).
- **Completion:** each month re-marks complete (now with empty `days_failed`), republishes its sidecar to `orats/_manifests/strikes_transcode/{YYYY-MM}.json`, and merges updated `(ticker, n_days, n_rows)` rows into `orats/_manifests/strikes_universe.parquet` keep-last (`:621-647`, `:653-693`) — the coverage table the predicate-derived chain universe reads (LOCK-048 D2 stays intact: membership remains manifest-derived).

Blast radius: every chain-bearing ticker's partition in the nine months (~5,800 tickers/day, `strikes_transcode.py:4-5`), not just the 22 ETFs.

### 2.6 Post-run verification

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
PYTHONPATH=src python3 - <<'EOF'
import json, pyarrow.parquet as pq
heal = {"2024-08": ["2024-08-01","2024-08-07"], "2024-09": ["2024-09-12"],
        "2024-10": ["2024-10-07","2024-10-14","2024-10-16"], "2024-11": ["2024-11-11","2024-11-29"],
        "2024-12": ["2024-12-16","2024-12-19","2024-12-31"],
        "2025-01": ["2025-01-14","2025-01-16","2025-01-23","2025-01-24"],
        "2025-02": ["2025-02-12","2025-02-18","2025-02-19"], "2025-03": ["2025-03-28"],
        "2025-04": ["2025-04-07","2025-04-14"]}
ok = True
for m, days in heal.items():
    sc = json.load(open(f"data/cache/orats_transcode_staging/{m}/sidecar.json"))
    if sc["days_failed"]: print(m, "STILL FAILED:", sc["days_failed"]); ok = False
    y, mm = m.split("-")
    for tk in ["SPY","QQQ","IWM","DIA"]:
        p = f"data/cache/orats_lake/historical/{tk}/strikes/yyyy={y}/mm={mm}/{tk}_strikes_{m}.parquet"
        have = set(pq.read_table(p, columns=["trade_date"]).column("trade_date").to_pylist())
        missing = [d for d in days if d not in have]
        if missing: print(tk, m, "MISSING", missing); ok = False
print("HEAL VERIFIED — all 21 days present, all sidecars clean" if ok else "HEAL INCOMPLETE")
EOF
```

---

## 3. Re-stamping `config/truncated_strike_days.txt` (the P1.5 d1 reconciliation)

The disclosure file's own header binds the process: "P1.5 d1 reconciles the live days_failed union against THIS list — any drift (new failure, **or a heal after operator re-mirror**) is an audit exception until this disclosure is re-stamped in a PR" (`config/truncated_strike_days.txt:2-4`; same statement in the audit driver, `scripts/audit_research_lake.py:664-665`).

Mechanics (read from `src/optionsr/data/audit/d1_completeness.py`):

- The d1 check `truncated_days_inventory` builds the live failed-day set from the transcode sidecars' `days_failed` (`d1_completeness.py:573-585`; the audit driver reads them from `data/cache/orats_transcode_staging/`, `audit_research_lake.py:45`).
- After the §2 run, the 21 days drop out of `days_failed`, so each produces a drift exception: "disclosed truncated day no longer present in any sidecar days_failed (healed/removed)" (`d1_completeness.py:607-616`) → d1 **FAILS by design** until the disclosure is re-stamped. This is the loud path working; do not "fix" it any other way.
- The count is pinned **in code too**: `DISCLOSED_TRUNCATED_COUNT: int = 83` with the rule "changing the disclosure file without updating this constant in the same PR must FAIL" (rule comment `d1_completeness.py:61-64`, constant at `:65`, enforced at `:587-596`) [VERIFIER: line cite corrected — the constant sits at :65, not inside :61-64].

**Re-scan command** (after the transcode; also re-run it after the disclosure PR merges to show PASS):

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
PYTHONPATH=src uv run --no-sync python scripts/audit_research_lake.py \
    --start 2016-07-05 --end 2026-06-24 --dimensions d1
# defaults: --budget-requests 20000 --budget-gb 8.0 (audit_research_lake.py:451-459)
```

**Disclosure-PR shape (one ordinary PR, operator merges):**

1. `config/truncated_strike_days.txt`: delete the 21 healed lines (lines 27-47, the §1 table) → 62 days remain; update the header comment with the re-stamp date and a pointer to this runbook + the §2 run.
2. `src/optionsr/data/audit/d1_completeness.py:65`: `DISCLOSED_TRUNCATED_COUNT: int = 83` → `62` (same PR — mandatory per the in-file rule), and update the adjacent comment's breakdown (`:61-64`, "79 in 2022-2026 + 4 deep-window") and the pinned prose in the threshold description (`:131-138`, currently "83 disclosed truncated-zip casualties (79 in 2022-2026 + 4 deep-window)"). [VERIFIER: constant is at :65 and its comment at :61-64 — the original :61 / :58-60 cites were off]
3. Attach as PR evidence: the §1 batch-verify output, the §2.6 verify output, and the d1 re-scan showing exactly 21 "healed/removed" exceptions pre-PR (that d1 output IS the evidence that the list edit matches reality — set equality is the check, `d1_completeness.py:14`, `:598-616`).

---

## 4. Gap closure: the evidence PR for `orats-strikes-pause-tail-2025-05-06`

### 4.1 Part one — the stale "materially thin 2025-05..2025-06" claim (evidence measured tonight, 2026-08-06)

The registered blind tail (41 NYSE sessions, 2025-05-01..2025-06-30) is **already healed in mirror and lake**:

- **Archive:** the Desktop bulk holds **21 May-2025 + 20 June-2025 zips = all 41 sessions**, and all 41 pass zip integrity (Python `zipfile.testzip` over `2025/ORATS_SMV_Strikes_202505*.zip` + `202506*.zip`: "bad: NONE — all test clean"; measured tonight).
- **Transcode:** sidecars `2025-05` (21 staged / 0 failed / `complete: true`) and `2025-06` (20 staged / 0 failed / `complete: true`) (`data/cache/orats_transcode_staging/2025-05/sidecar.json`, `…/2025-06/sidecar.json`; measured tonight).
- **Lake:** SPY, QQQ, IWM, DIA each have strikes partitions for **all 12 months of 2025** in the local lake mirror, and the 2025-05 / 2025-06 partitions carry 21 / 20 distinct trade dates respectively for all four tickers (measured tonight, `data/cache/orats_lake/historical/<T>/strikes/yyyy=2025/`).

So the gap's dated range (2025-05-01..2025-06-30) no longer describes a real strikes hole; the entry stays open tonight **only** because its note also carries the 21 truncated days and its closure condition requires the re-mirror/transcode of those zips (`data_coverage.yaml:553-558`).

### 4.2 Part two — the 21 truncated days

Closed by §§1-2 of this runbook; PR evidence = §2.6 verification + §3 d1 re-scan.

### 4.3 The closure PR checklist

1. §1 batch verification output (21 healthy zips, sizes + `unzip -t` clean).
2. §2.1 S3 head-object output (21 mirror objects at healthy sizes).
3. §2.6 lake verification output (all 21 days present in SPY/QQQ/IWM/DIA partitions; 9 sidecars clean).
4. §4.1 evidence block (May/June already healed — retire the stale thin claim explicitly in the entry's closure note).
5. The §3 disclosure re-stamp (same PR or an immediately preceding one — d1 must PASS at merge).
6. Edit `config/data_coverage.yaml:551`: `status: open` → `status: closed   # CLOSED <date> — 41-session pause tail verified transcoded (2025-05: 21d, 2025-06: 20d, SPY/QQQ/IWM/DIA) + 21 truncated days healed per EDGE13_STRIKES_HEAL_RUNBOOK_2026-08-06.md`. **Keep the row — never delete it.** Closed rows stay loaded and keep the dataset "known" to the fail-closed re-arm predicate (`data_coverage.py:293-298` builds `known_datasets` from all gap rows; `_gap_applies` skips `status: closed` rows at `:130-133`). Precedent: `orats-iv-surface-v2-underived` was closed in place on 2026-08-06 (`data_coverage.yaml` `status: closed   # CLOSED 2026-08-06 by this C-4 evidence PR`). Deleting the row instead would make `window_covered` return False for strikes forever (no other gap row names `dataset: strikes` — sole hit at `data_coverage.yaml:547`, verified tonight).
7. `datasets.strikes` stamps stay untouched: `coverage_start: 2007-01-03` / `coverage_end: 2026-06-24` (`data_coverage.yaml:132-133`) — the mirror edge did not move; this heal fills interior days only.

### 4.4 What closure arms — and what it does NOT

**Arms: the EDGE-13 retest.** Condition (`retest_queue.md:64-67`): `datasets: [strikes, bars]`, universe SPY/QQQ/IWM/DIA, window 2024-07-01..2025-06-30, evaluated by fail-closed `window_covered` (`data_coverage.py:271-303`). After closure: `strikes` is known (closed pause-tail row) with no open strikes gap overlapping the window; `bars` is known via `massive-bars-vendor-floor` (open PERMANENT, but 2007-01-03..2016-07-04 does not overlap — exactly as the registry comment anticipates, `data_coverage.yaml:560-564`). Both datasets pass → the condition evaluates covered → EDGE-13 drops out of the retest skip-set. **Re-arm is not dispatch** — the queue is only ever a SKIP set with no in-loop consumer (RETEST_DISPATCH_PACKET_2026-08-06.md §1, four-probe complete there); the run stays an operator act (§6).

**Does NOT arm: EDGE-01.** Its condition is `datasets: [monies_forecast, summaries]` (`retest_queue.md:29-32`; `data/cemetery_lifts.yaml:33-40` [VERIFIER: was :35-43; the retest_condition block incl. its datasets line sits at :33-40] — EDGE-01 additionally has a cemetery burial that lifts through the same condition). Both datasets remain blocked by their own OPEN gaps overlapping the same window: `orats-summaries-2025-05-06` (summaries, `*`, 2025-05-01..2025-06-30, open — `data_coverage.yaml:432-441`) and `orats-iv-fcst-ratio-blind-tail` (monies_forecast, SPY/QQQ/IWM/DIA, same range, open — `:448-459`). The strikes heal does nothing for these: EDGE-01's trigger genuinely consumed the summaries-derived `iv_fcst_ratio` (blind because the summaries implied leg ends 2025-04-30, `:443-447`), and LOCK-052 D1 ruled monies_forecast/summaries substitute-only with no backfill path (quoted at `retest_queue.md:77-80`). EDGE-01 therefore needs either an ORATS summaries/monies bulk top-up (operator vendor act) or its own operator re-keying amendment on the EDGE-13/LOCK-052-am-001 pattern — **parked for the operator; nothing in this runbook moves it.**

---

## 5. Known consequence, flagged honestly: iv_surface will NOT absorb the healed days

The derived `iv_surface` dataset is guarded in exactly the way strikes is not: published iv_surface partitions are R3'-byte-guarded — "An existing partition's bytes differ and no version bump authorises it (R3')" is a hard error class (`src/optionsr/ingest/orats/iv_surface.py:162`), the publish path refuses byte-changed rewrites at the same `derivation_version` ("re-derivation is an explicit, logged event, never silent", `iv_surface.py:498-584`), and reconciliation never re-PUTs a partition (`iv_surface_v2.py:1081-1102`). The dv3 layer just published 2026-08-06 was derived from strikes partitions that lacked these 21 days, so its ticker-months covering 2024-08..2025-04 have absent day-rows that will **only** fill via a future explicit derivation-version bump (dv4) re-derive over the affected ticker-months — a deliberate, logged operator/PR event, never a side effect of this heal.

- **This does not block EDGE-13:** the retest consumes strikes + bars only — trigger scores from Massive adjusted bars, debit-vertical sim priced off ORATS strikes chains with raw-bars settlement spots; "it never read monies_forecast or summaries" and nothing in the path reads iv_surface (`retest_queue.md:73-77`).
- **Parked for the operator:** whether/when to spend a dv4 re-derive over the nine affected months' ticker-set (interacts with the open `iv-surface-spx-dv3-underived` gap, `data_coverage.yaml` SPX entry, and with GEN-ivstress already retested on dv3). Decision blank — no recommendation encoded here.
- Also noted: `strikes_ext` remains underived (no partitions exist to go stale — `CLAUDE.md` WHAT EXISTS), and the local raw SMV zip mirror `data/cache/orats_smv_strikes/` is currently absent from this machine (checked tonight; `derive_strikes_ext.py:74`/`derive_iv_surface_v2.py:71` expect it) — any future dv4 run re-mirrors first; nothing to heal there now.

---

## 6. The finale: the $0 EDGE-13 retest dispatch

**Pattern (exists now):** `scripts/research/run_retest_campaign.py` — the sanctioned operator-run dispatcher for a re-armed retest (landed 2026-08-06, GEN-ivstress-specific). Its seams are the template: main-checkout worktree guard (`run_retest_campaign.py:45-50`), the recorded windows pinned as mandatory env overrides ("they are the preregistered record, not tunables", `:52-69`), `ANTHROPIC_API_KEY` must be **unset** for the $0 contract (`:70-75`), Hypothesis rebuilt VERBATIM from the committed record (`:87-88`), one `log_activity` disclosure at run start (`:197-209`), and `run_cycle(build_loop_config(enabled=True, hypothesis_agent=PrebuiltHypothesisAgent(hyp)))` keeping every governance invariant (`:210-212`; $0 degradation semantics per RETEST_DISPATCH_PACKET_2026-08-06.md §1).

**Generalized driver (proposed, not landed):** `scripts/research/run_backlog_campaign.py` — the "admitted-backlog dispatcher (generalize run_retest_campaign.py)" of tonight's consolidated fix package, item 6 (`PROGRESS.md:14039-14040`). Four-probe absence verified at write time: (1) `ls scripts/research/run_backlog_campaign.py` → No such file; (2) `find . -name run_backlog_campaign.py -not -path './.git/*'` → empty; (3) parent dir `scripts/research/` exists and its full listing contains no campaign-dispatch CLI besides `run_retest_campaign.py`; (4) `grep -RHn run_backlog_campaign src/ tests/ scripts/ docs/` → empty. If it lands tonight, dispatch through it; otherwise clone the `run_retest_campaign.py` pattern with the EDGE-13 record below (either way, committing the driver/prereg and running it are operator acts).

**EDGE-13's recorded windows become the env overrides.** Quoted from the record:

- Retest-condition window: `window: ["2024-07-01", "2025-06-30"]` (`retest_queue.md:66-67`).
- Campaign windows: "Windows: identical to EDGE-01 (discovery 2023-01-01..2024-06-30, OOS 2024-07-01..2025-06-30" (`optionsr_logs/decisions/DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md:84`); machine record `discovery_window: ["2023-01-01","2024-06-30"]`, `oos_window: ["2024-07-01","2025-06-30"]` (`optionsr_logs/research/artifacts/CAMPAIGN-CAMP-538f35fab7cb44d6.json`).

**The dispatch (operator, main checkout, repo root, after §4's closure PR merges; `ANTHROPIC_API_KEY` unset):**

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
RESEARCH_DISCOVERY_START=2023-01-01 RESEARCH_DISCOVERY_END=2024-06-30 \
RESEARCH_OOS_START=2024-07-01 RESEARCH_OOS_END=2025-06-30 \
PYTHONPATH=src .venv/bin/python scripts/research/run_backlog_campaign.py  # flags per the driver when it lands
# (until it lands: an EDGE-13 sibling of run_retest_campaign.py with the same four env pins)
```

The `RESEARCH_*` overrides resolve as source='env-override' in the windows layer (`windows.py:393-396`, per RETEST_DISPATCH_PACKET_2026-08-06.md §1's validation of the identical mechanism).

**The campaign record the driver rebuilds VERBATIM** (all from `CAMPAIGN-CAMP-538f35fab7cb44d6.json` — reproduced, not chosen): `edge_id` lineage EDGE-13-squeeze-ultra-system (queue key, `retest_queue.md:44`; artifact ran as `EDGE-13-squeeze-ultra-system-pilot4`), `sleeve_id: squeeze_ultra`, trigger `system:squeeze_ultra.system_score > grid[50.0, 55.0, 60.0, 65.0, 70.0]`, structure `debit_vertical` with `structure_params: {long_delta: 0.4, short_delta: 0.2, target_dte: 30, target_dte_low: 25, target_dte_high: 35}`, `regime_conditioning: false`. The recorded #156 grid FAIL (no BH survivor; best-sampled cell thr=50: 127 discovery / 93 OOS events) STANDS as measured — the re-run disposes fresh (`retest_queue.md:70-72`). The re-run "resolves its universe by the spec's liquid_chain policy at run time" (`retest_queue.md:88`). No lift entry is needed: EDGE-13 is not cemeteried (`retest_queue.md:86-88`).

**Run order for the whole Path A:** §1 re-download+verify → §2.1 mirror push → §2.4 transcode → §2.6 verify → §3 d1 re-scan + disclosure PR → §4 closure evidence PR (re-arm) → §6 dispatch. Disclose the run in `PROGRESS.md` + `MASTER_LOG.md` per carry-forward mechanics.

---

## OPERATOR-SETS blanks (complete list)

1. `--budget-requests` for the §2.4 heal transcode (R4 request ceiling).
2. `--budget-gb` for the §2.4 heal transcode (R4 bytes ceiling).
3. The iv_surface dv4 decision (§5): whether/when to re-derive the affected ticker-months so the healed strikes days enter the derived layer.
4. Dispatch vehicle for §6 (land `run_backlog_campaign.py` vs an EDGE-13 sibling of `run_retest_campaign.py`) and its CLI flags — plus the standing operator acts: merging the §3/§4 PRs, committing any prereg, and running the dispatch.
