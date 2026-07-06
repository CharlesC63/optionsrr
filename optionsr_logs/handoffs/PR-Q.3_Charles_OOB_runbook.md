# PR-Q.3 — Phase 9 v2 backfill OOB runbook

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Owner:** Charles Lyding (out-of-band)
**Anchored to:** LOCK-009 v2 §8, LOCK-012, LOCK-014, Phase9_v2_plan.md §5
**Depends on (both merged to main):**
- PR #58 squash `5f48ff2` — `scripts/backfill_orats.py` (13 ORATS sources)
- PR #59 squash `b3932ee` — `scripts/backfill_massive.py` + LOCK-014

This runbook is **executed in Charles's local Terminal** (Mac), not by any subagent. AWS + ORATS + Massive credentials live in Charles's local sandbox; the Phase 9 v2 plan §11 explicitly reserves OOB runs to Charles.

When this runbook completes successfully (all three reports green), open PR-Q.3 with the three integrity reports attached + a closeout commit. After Lead-AI verifies, the PR-Q.4 → Q.7 chain unblocks.

---

## 0. Pre-flight (one-time per session, before any command below)

```bash
# Working directory
cd ~/Documents/Projects/optionsrr

# Confirm both drivers on main are post-merge
git log --oneline -3
# Expect: cb4b7af / b3932ee / a9205d3 (or later)

# Confirm canonical buckets exist and are reachable
aws --profile optionsrr s3 ls s3://optionsrr-orats-569016464204/ | head -3
aws --profile optionsrr s3 ls s3://optionsrr-data-569016464204/    | head -3

# Confirm ORATS bucket is empty (nuked 2026-05-21 per LOCK-009-v2 §2.3)
aws --profile optionsrr s3 ls s3://optionsrr-orats-569016464204/historical/ --recursive --summarize | tail -3
# Expect: Total Objects: 0
# If non-zero: pause; either the nuke didn't complete or a stray writer ran.

# Confirm Python env + LOCK manifest still valid
.venv/bin/python -m pytest tests/data/historical/test_backfill_orats.py tests/data/historical/test_backfill_massive.py -q
# Expect: 101 passed
(cd optionsr_logs/decisions && shasum -a 256 -c lock_manifest.txt | tail -5)
# Expect: every LOCK file: OK

# Confirm credentials resolvable WITHOUT actually running the backfill
.venv/bin/python -c "
from optionsr.data.historical._orats_base import resolve_orats_token
from optionsr.ingest.massive.pullers import resolve_massive_token
print('ORATS  token resolves:', bool(resolve_orats_token()))
print('Massive token resolves:', bool(resolve_massive_token()))
"
# Expect: both True. If either raises, check AWS SM or ~/.optionsrr/.env.
```

If pre-flight fails: stop, fix, re-run pre-flight before executing the commands below.

---

## 1. ORATS backfill — full v2 universe, 13 sources, 10 yr

**Command (single tmux window, single process — LOCK-012 sole-writer rule):**

```bash
mkdir -p optionsr_logs/snapshots optionsr_logs/runs
python scripts/backfill_orats.py \
    --universe config/universe_v2.yaml \
    --years 10 \
    --max-rps 5 \
    --report optionsr_logs/runs/orats_phase9v2_$(date -u +%Y%m%dT%H%M%SZ).json \
    --verbose \
    2>&1 | tee optionsr_logs/runs/orats_phase9v2_$(date -u +%Y%m%dT%H%M%SZ).log
```

- Default `--out` is `s3://optionsrr-orats-569016464204/historical/` (LOCK-012). Do not override.
- Default sources include all 13 (11 raw written + 2 derived stubs that no-op). No `--source` filter needed.
- `--max-rps 5` matches the in-driver default. The ORATS account's documented rate ceiling (per LOCK-009-v2 §backfill block: `1000 rpm` = ~16 rps); keep at 5 to leave headroom for the per-(ticker, date) call burst from the cores endpoint.
- `--verbose` puts every partition's ok/skip/fail line in the log file (and to stdout) — invaluable for postmortem if anything stalls.

**Expected wall clock:** 15-25 hr (per LOCK-009-v2 §8). Strikes dominates ~95% of the time and ~95% of the storage.

**What you should NOT do:**
- Do NOT run two ORATS backfills concurrently. The script is the LOCK-012 sole writer; two processes will race the manifest+parquet pair and corrupt idempotency.
- Do NOT pass `--ticker` or `--source` filters on the full run. Filters are for spot tests only.
- Do NOT delete partial output mid-run. The script is resume-safe via manifest sha — kill it cleanly (`Ctrl-c`) and re-run the exact same command; it will skip everything already verified.

---

## 2. Massive indices — ~25 ^TICKERs, 10 yr

**Command (single tmux window — separate from ORATS):**

```bash
python scripts/backfill_massive.py \
    --asset-class indices \
    --years 10 \
    --max-rps 5 \
    --report optionsr_logs/runs/massive_indices_phase9v2_$(date -u +%Y%m%dT%H%M%SZ).json \
    --verbose \
    2>&1 | tee optionsr_logs/runs/massive_indices_phase9v2_$(date -u +%Y%m%dT%H%M%SZ).log
```

- Default `--out` is `s3://optionsrr-data-569016464204/historical/massive/` (LOCK-014). Do not override.
- 26 tickers × 120 months × 1 endpoint ≈ **~3,100 partitions**.

**Expected wall clock:** ~5 min (per LOCK-009-v2 §8). The bottleneck is rate-limit gating; with `--max-rps 5` and ~3,100 partitions, lower bound is ~10 min including HTTP latency. Anything > 30 min indicates a stall — interrupt and check the log.

---

## 3. Massive equities — ~143 tickers, daily OHLCV, 10 yr

**Command (single tmux window — separate from §1 and §2):**

```bash
python scripts/backfill_massive.py \
    --asset-class equities \
    --years 10 \
    --max-rps 5 \
    --report optionsr_logs/runs/massive_equities_phase9v2_$(date -u +%Y%m%dT%H%M%SZ).json \
    --verbose \
    2>&1 | tee optionsr_logs/runs/massive_equities_phase9v2_$(date -u +%Y%m%dT%H%M%SZ).log
```

- 141 tickers × 120 months × 1 endpoint ≈ **~17,000 partitions**.
- At `--max-rps 5` plus ~150 ms HTTP latency per call, lower bound ~1 hr; realistic 1–2 hr depending on Massive's response times.
- If Massive returns 429s frequently in the first few minutes, interrupt and lower to `--max-rps 3`. Re-run the same command (idempotent).

**Expected wall clock:** 1-2 hr.

---

## 4. Invocation order + parallelism

The three commands target **independent buckets, independent vendors, independent rate limits** — they may run in parallel safely:

| Vendor | Bucket | Sole-writer LOCK | Other-vendor collision risk |
| --- | --- | --- | --- |
| ORATS (§1) | `optionsrr-orats-569016464204` | LOCK-012 | none |
| Massive indices (§2) | `optionsrr-data-569016464204` | LOCK-014 | none — different vendor's rate limit |
| Massive equities (§3) | `optionsrr-data-569016464204` | LOCK-014 | shares Massive rate limit with §2 |

**Recommended order (one Mac, fastest-to-finish first to surface vendor issues early):**

1. **Confidence pass:** §2 (Massive indices, ~10 min) in tmux window `q3-massive-idx`. If it finishes clean, both Massive creds + Polygon-style endpoint shape are verified before you commit a 24 hr ORATS run.
2. **Long backfill:** §1 (ORATS, 15-25 hr) in tmux window `q3-orats`. Start immediately after §2 finishes (or in parallel from a fresh shell — see caveat below).
3. **Mid backfill:** §3 (Massive equities, 1-2 hr) in tmux window `q3-massive-eq`. Start after §2 finishes; **do not run concurrently with §2** (same vendor, same rate limit).

**Cross-vendor parallelism caveat:** ORATS (§1) and Massive equities (§3) hit different vendors and different buckets, so concurrent execution is safe at the LOCK level. The only constraint is your Mac's network + CPU — both processes are I/O-bound and lightweight, so the practical answer is "yes, run them in parallel." Just put them in separate tmux windows so logs do not interleave.

**What NOT to parallelise:**
- Two `backfill_orats.py` invocations (LOCK-012 sole-writer rule). Even with different `--ticker` filters they will race manifest reads.
- §2 and §3 simultaneously (same Massive rate limit).

---

## 5. tmux setup

Install if needed:

```bash
brew install tmux
```

Per-command session pattern (repeat for each of §1 / §2 / §3):

```bash
# Start a named session, run command, detach
tmux new -s q3-orats               # or q3-massive-idx, q3-massive-eq
cd ~/Documents/Projects/optionsrr
# (paste the command from §1/§2/§3)
# To detach (leave it running): Ctrl-b d
# To re-attach later:
tmux attach -t q3-orats
# To list all sessions:
tmux ls
```

**Disconnect-safe Mac advice:**

- Disable App Nap on Terminal for the duration of the run: System Settings → Battery → Options → "Prevent automatic sleeping on power adapter when the display is off" = ON. Or run `caffeinate -i` in a small adjacent window.
- Plug into power.
- Either keep the lid open OR use `caffeinate -dimsu` in a fourth tmux window to defeat the lid-close suspend.
- If you SSH out from another machine to monitor, the runs stay alive because tmux owns the PTYs.

**One-shot monitor command (across all three windows):**

```bash
watch -n 30 '
echo "=== ORATS ==="
ls -la s3://optionsrr-orats-569016464204/historical/ 2>/dev/null || aws --profile optionsrr s3 ls s3://optionsrr-orats-569016464204/historical/ --recursive --summarize | tail -2
echo "=== Massive indices ==="
aws --profile optionsrr s3 ls s3://optionsrr-data-569016464204/historical/massive/indices/ --recursive --summarize | tail -2
echo "=== Massive equities ==="
aws --profile optionsrr s3 ls s3://optionsrr-data-569016464204/historical/massive/equities/ --recursive --summarize | tail -2
'
```

(Use in a fourth tmux window. The `Total Size` and `Total Objects` lines update as the backfill progresses.)

---

## 6. Integrity report verification (post-run)

Each driver writes a JSON report to `optionsr_logs/runs/<name>_<ts>.json`. Run this once **all three** commands have exited cleanly:

```bash
.venv/bin/python <<'PY'
import json
from pathlib import Path

runs = sorted(Path("optionsr_logs/runs").glob("*phase9v2*.json"))
print(f"Found {len(runs)} report files:")
for r in runs:
    d = json.loads(r.read_text())
    print(f"  {r.name}")
    print(f"    started: {d.get('started_at')}")
    print(f"    out:     {d.get('out')}")
    print(f"    sources/asset_classes: {d.get('sources') or d.get('asset_classes')}")
    print(f"    n_tickers={d.get('n_tickers')}  ok={d.get('n_ok')}  skip={d.get('n_skip')}  fail={d.get('n_fail')}  stub={d.get('n_stub', 0)}")
    if d.get("n_fail", 0) > 0:
        fails = [r for r in d["results"] if r["status"] == "fail"]
        print(f"    first 5 failures:")
        for f in fails[:5]:
            print(f"      {f}")
PY
```

**Acceptance criteria (must be true for PR-Q.3 to merge):**

- ORATS report: `n_fail == 0` AND `n_ok + n_skip + n_stub == n_tickers × 13 × n_months`. For `--years 10` that's `141 × 13 × 121 = 221,793` cells (plus or minus drift in the universe count).
- Massive indices report: `n_fail == 0` AND `n_ok + n_skip == 26 × 121 = 3,146`.
- Massive equities report: `n_fail == 0` AND `n_ok + n_skip == 141 × 121 = 17,061`.

**Save the verified reports as snapshots:**

```bash
TS=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p optionsr_logs/snapshots
cp optionsr_logs/runs/orats_phase9v2_*.json          optionsr_logs/snapshots/v2_backfill_integrity_${TS}_orats.json
cp optionsr_logs/runs/massive_indices_phase9v2_*.json optionsr_logs/snapshots/v2_backfill_integrity_${TS}_massive_indices.json
cp optionsr_logs/runs/massive_equities_phase9v2_*.json optionsr_logs/snapshots/v2_backfill_integrity_${TS}_massive_equities.json
```

**Bucket-level object counts (sanity check independent of the reports):**

```bash
aws --profile optionsrr s3 ls s3://optionsrr-orats-569016464204/historical/ --recursive --summarize | tail -2
aws --profile optionsrr s3 ls s3://optionsrr-data-569016464204/historical/massive/indices/ --recursive --summarize | tail -2
aws --profile optionsrr s3 ls s3://optionsrr-data-569016464204/historical/massive/equities/ --recursive --summarize | tail -2
```

Each `(ticker, source/asset_class, month)` partition writes exactly 2 objects (`.parquet` + `.manifest.json`). Expected object counts:

| Bucket prefix | Expected objects |
| --- | --- |
| `optionsrr-orats-.../historical/` | 141 × 11 raw × 121 months × 2 = **375,342** (derived sources contribute 0) |
| `optionsrr-data-.../historical/massive/indices/` | 26 × 121 × 2 = **6,292** |
| `optionsrr-data-.../historical/massive/equities/` | 141 × 121 × 2 = **34,122** |

±1% drift is fine (some indices have shorter history; some equities don't trade on every month start).

---

## 7. Expected wall-clock breakdown

| Step | Lower bound | Likely | Upper bound | Bottleneck |
| --- | --- | --- | --- | --- |
| §0 pre-flight | 30 s | 1 min | 3 min | local pytest |
| §2 Massive indices | 5 min | 10 min | 30 min | rate limiter @ 5 rps + HTTP latency |
| §1 ORATS (full universe, 13 sources) | 15 hr | 20 hr | 25 hr | per-date /hist/cores calls + strikes payload size |
| §3 Massive equities | 1 hr | 1.5 hr | 2.5 hr | rate limiter @ 5 rps + HTTP latency |
| §6 verification | 5 min | 10 min | 30 min | S3 list-objects throughput |

**Best-case total** (running §1 and §3 in parallel after §2 finishes): ~20 hr.
**Conservative total** (serial): ~28 hr.

---

## 8. Failure-recovery procedure

The drivers are idempotent at the (ticker, source/asset_class, month) cell level. A re-run of the **same command** skips every cell whose manifest sha matches its on-disk parquet bytes — the only re-fetches are partial / corrupted / missing cells.

### 8.1 Clean kill mid-run

`Ctrl-c` in the tmux window. The currently-fetching cell may or may not have written; the next re-run will detect the partial state via the missing-manifest path and re-fetch.

### 8.2 Resume

Re-run the **exact same command** (same `--universe`, `--years`, `--max-rps`). Don't add filters. The driver's logged output will show `skip` for every already-clean cell and only `fetch` the rest.

### 8.3 Partial failure within a run (some cells `fail`)

Inspect the failed cells in the JSON report:

```bash
.venv/bin/python -c "
import json, sys
d = json.loads(open(sys.argv[1]).read())
fails = [r for r in d['results'] if r['status'] == 'fail']
print(f'{len(fails)} failures:')
for f in fails:
    print(f)
" optionsr_logs/runs/<the-report-file>.json
```

Common failure modes and fixes:

| Symptom | Cause | Fix |
| --- | --- | --- |
| `OratsHistHTTPError: ... HTTP 429` after retries | ORATS rate cap | Re-run with `--max-rps 3` |
| `OratsHistAuthError: ... 401` | token expired / rotated | refresh AWS SM secret; re-run |
| `SchemaValidationError: missing required columns` | ORATS schema drift on a single endpoint | inspect the offending source's payload via the historical CLI; if vendor changed field names, open a separate PR (PR-Q.2.x) before re-running |
| `SchemaValidationError: column ... is 100% NaN` | sparse vendor month for a non-sparse source | rare; check if the ticker is actively traded for the month; if vendor bug, escalate; manifest absent means re-run will re-fetch |
| `unknown asset_class` | typo in `--asset-class` | fix and re-run |
| `boto3 ... 403` | AWS creds expired or wrong profile | `aws sso login --profile optionsrr` (or equivalent); re-run |
| `httpx.TransportError: ...` | Mac sleep / wifi flap | re-run; idempotency handles it |
| Run completed but `n_ok + n_skip < expected` | universe drift between command and verification step | re-load `config/universe_v2.yaml` and recompute the expected counts; if universe yaml changed mid-run, abort and stick with one universe |

### 8.4 Targeted re-fetch of a specific ticker

```bash
# ORATS, one ticker, all sources
python scripts/backfill_orats.py --ticker SPY --years 10 --max-rps 3 \
    --report optionsr_logs/runs/orats_retry_SPY_$(date -u +%Y%m%dT%H%M%SZ).json

# Massive, one index
python scripts/backfill_massive.py --asset-class indices --ticker '^VIX' --years 10 \
    --report optionsr_logs/runs/massive_retry_VIX_$(date -u +%Y%m%dT%H%M%SZ).json
```

The `--ticker` filter still respects the manifest's sha-verify skip path, so the re-run only touches cells that aren't already clean for that ticker.

### 8.5 Bucket-level audit (if you suspect missing data)

```bash
# Per-(ticker, source) object counts on ORATS bucket
aws --profile optionsrr s3 ls s3://optionsrr-orats-569016464204/historical/SPY/strikes/ --recursive | wc -l
# Expect: 121 months * 2 (.parquet + .manifest) = 242 for a complete (ticker, source) cell
```

Run the same on a handful of high-value cells (SPY/cores, SPY/dailies, ^VIX/indices, AAPL/equities). Anything markedly below the expected count means the corresponding tickers/sources need a targeted re-run per §8.4.

### 8.6 Catastrophic restart

If the canonical bucket ends up in an inconsistent state and a re-run cannot fix it: **stop and escalate to Lead-AI before any destructive action**. LOCK-009-v2 §9 documents the rollback path (pre-nuke snapshot + v1 backfill replay against the 79-ticker subset). Do not delete bucket contents without first authoring a successor LOCK.

---

## 9. Closeout (after §6 acceptance criteria are all green)

1. Append a one-liner to `optionsr_logs/MASTER_LOG.md` summarising the run (date, n_ok counts across all three reports, total wall clock).
2. Append a PROGRESS.md "PR-Q.3 — Charles OOB run complete" section with paths to the three integrity snapshots and the bucket-level object counts from §6.
3. Optionally open a thin PR-Q.3 PR carrying just the MASTER_LOG + PROGRESS + integrity snapshot files for the audit record (no code), then squash-merge.
4. Unblock PR-Q.4 (Lead-Platform, MarketState v1.2.0 + LOCK-010 amendment v2).

---

## Anchors

- LOCK-009 v2: `optionsr_logs/decisions/LOCK-009-v2.md`
- LOCK-012:    `optionsr_logs/decisions/LOCK-012.md`
- LOCK-014:    `optionsr_logs/decisions/LOCK-014.md`
- Plan:        `optionsr_logs/handoffs/Phase9_v2_plan.md` §5
- Drivers:     `scripts/backfill_orats.py`, `scripts/backfill_massive.py`
- Universe:    `config/universe_v2.yaml`

**Standing rules:**
- ORATS for options data; Massive for equity OHLCV + indices; never Polygon or ThetaData
- Sole writers only: `backfill_orats.py` for the ORATS bucket; `backfill_massive.py` for the LOCK-014 carve-out
- No `Co-Authored-By: Claude` trailers; no `🤖 Generated with Claude Code` markers
- AWS commands run in Charles's local Terminal, not in any subagent sandbox
