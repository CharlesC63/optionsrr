# PR-Q.4.1 — Summaries Re-Backfill (Lead-Infra OOB Runbook)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Role:** Lead-Infra
**Type:** OOB operational runbook — **NO CODE CHANGES, NO PR**
**Predecessor:** PR-Q.4 (`134516b`, merged) — historical-aware S_IV.fetch + volspread sign + delta-sign partition fixes
**Pattern reference:** PR-Q.3-rerun OOB backfill
**Estimated wall time:** 2–3 hours at `--max-rps 30`
**Blocker scope:** Strategy 005 VRP-IC-Index, LOCK-010 S-SKEW, all Q.5+ skew-consuming signals

---

## Why this exists (read first)

PR-Q.4 added a strikes-fallback path in `S_IV` for summaries parquets missing the skew columns `dlt25Iv30d` / `dlt75Iv30d`. During PR-Q.4-fix acceptance, SPY 2024-07 triggered the fallback and produced a 1.40e-2 outlier — fixed by deleting the old parquet and re-backfilling with the current `_parse_summaries` (which now writes those columns).

**The problem:** Only SPY 2024-07 has the new schema. The other ~2,759 summaries parquets on S3 (23 tickers × ~120 months) were written by the old parser and still lack the skew columns. Every skew-consuming signal hits the strikes-fallback approximation until those parquets are rewritten.

**This runbook:** Delete + re-backfill **summaries only** across the full pilot universe and full history. Cores parquets are untouched.

---

## Standing rules (carried forward)

- No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code` anywhere
- Leave ~50-file pre-existing formatter drift alone
- ORATS for options; never Polygon/ThetaData
- Do **not** modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- AWS commands run in real Terminal (sandbox blocks `~/.aws/`)
- Forget token rotation for now

---

## Universe & scope

**Tickers (23, tier 1+2+3 ETFs):**
```
SPY QQQ IWM DIA XLK XLF XLE XLV XLI XLC XLU XLY XLP XLB XLRE SMH XBI KRE ITB IYR XOP GDX ARKK
```

**Source:** `summaries` only (cores untouched — they're fine)

**Date range:** `2015-01-01` → `2025-04-30` (full pilot history, ~124 months × 23 tickers ≈ 2,852 month-parquets)

**Rate limit:** `--max-rps 30`

**S3 path pattern:**
```
s3://optionsrr-orats-569016464204/historical/<T>/summaries/yyyy=YYYY/mm=MM/<T>_summaries_YYYY-MM.parquet
s3://optionsrr-orats-569016464204/historical/<T>/summaries/yyyy=YYYY/mm=MM/<T>_summaries_YYYY-MM.parquet.manifest.json
```

---

## Pre-flight (run once)

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main && git pull
git log --oneline -1   # confirm 134516b (PR-Q.4) on main

# Confirm env
test -f ~/.optionsrr/.env && echo "env OK"
AWS_PROFILE=optionsrr aws sts get-caller-identity   # confirm AWS auth

# Confirm parser writes skew columns (sanity-check existing SPY 2024-07)
AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python - <<'PY'
import pandas as pd, s3fs
fs = s3fs.S3FileSystem(profile="optionsrr")
p = "optionsrr-orats-569016464204/historical/SPY/summaries/yyyy=2024/mm=07/SPY_summaries_2024-07.parquet"
df = pd.read_parquet(f"s3://{p}", filesystem=fs)
cols = set(df.columns)
need = {"dlt25Iv30d", "dlt75Iv30d"}
print("HAS_SKEW_COLS:", need.issubset(cols))
print("missing:", need - cols)
PY
```

**Expected:** `HAS_SKEW_COLS: True`. If False, stop — parser regressed since PR-Q.4-fix.

---

## Driver script (paste-safe, zsh-tested)

**Why this version:** the previous draft used backslash line continuations that zsh ate, causing the entire ticker list to be passed as one argument. This version uses a bash array, runs under `bash` explicitly, and has zero line continuations.

**Save the driver to a file first, then run it.** Do NOT paste the loop body directly into zsh.

### Step 1 — write the driver to a file

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
mkdir -p optionsr_logs/pr-q.4.1

cat > optionsr_logs/pr-q.4.1/driver.sh <<'DRIVER_EOF'
#!/usr/bin/env bash
set -u

cd /Users/charleslyding/Documents/Projects/optionsrr

LOG_ROOT="optionsr_logs/pr-q.4.1"
RUN_LOG="$LOG_ROOT/run_$(date +%Y%m%d_%H%M%S).log"
BUCKET="optionsrr-orats-569016464204"
START="2015-01-01"
END="2025-04-30"

TICKERS=(SPY QQQ IWM DIA XLK XLF XLE XLV XLI XLC XLU XLY XLP XLB XLRE SMH XBI KRE ITB IYR XOP GDX ARKK)

echo "pilot count: ${#TICKERS[@]}" | tee -a "$RUN_LOG"
if [ "${#TICKERS[@]}" -ne 23 ]; then
  echo "ABORT: expected 23 tickers, got ${#TICKERS[@]}" | tee -a "$RUN_LOG"
  exit 1
fi

for T in "${TICKERS[@]}"; do
  TLOG="$LOG_ROOT/${T}.log"
  echo "===== $T =====" | tee -a "$RUN_LOG"
  echo "[$(date +%H:%M:%S)] deleting old summaries for $T" | tee -a "$TLOG"
  AWS_PROFILE=optionsrr aws s3 rm "s3://${BUCKET}/historical/${T}/summaries/" --recursive 2>&1 | tee -a "$TLOG"

  echo "[$(date +%H:%M:%S)] backfilling $T summaries ${START}..${END}" | tee -a "$TLOG"
  AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python scripts/backfill_orats.py --ticker "$T" --source summaries --start "$START" --end "$END" --max-rps 30 2>&1 | tee -a "$TLOG"

  echo "[$(date +%H:%M:%S)] $T done" | tee -a "$RUN_LOG"
done

echo "ALL TICKERS COMPLETE" | tee -a "$RUN_LOG"
DRIVER_EOF

chmod +x optionsr_logs/pr-q.4.1/driver.sh
head -25 optionsr_logs/pr-q.4.1/driver.sh   # sanity-check the file
```

### Step 2 — dry-run check (no API calls, no deletes)

Confirm the array parses correctly before any real work:

```bash
bash -c '
TICKERS=(SPY QQQ IWM DIA XLK XLF XLE XLV XLI XLC XLU XLY XLP XLB XLRE SMH XBI KRE ITB IYR XOP GDX ARKK)
echo "count=${#TICKERS[@]}"
for T in "${TICKERS[@]}"; do echo "ticker=$T"; done
' | head -30
```

**Expected:** `count=23` and 23 lines each like `ticker=SPY`, `ticker=QQQ`, etc. If you see one giant line like `ticker=SPY QQQ IWM...` STOP — your shell is broken; don't proceed.

### Step 3 — run the driver

```bash
bash optionsr_logs/pr-q.4.1/driver.sh
```

**Note:** SPY 2024-07 will be redone too — that's fine; it's idempotent.

---

## Live monitoring (separate Terminal pane)

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
tail -F optionsr_logs/pr-q.4.1/run_*.log
```

Look for:
- `ok=NN fail=0` per ticker
- Any `fail>0` → record ticker/date, do NOT abort the full run; we'll patch at the end

---

## Stop conditions (abort the loop)

1. **AWS auth failure** on any `aws s3 rm` → check `AWS_PROFILE=optionsrr aws sts get-caller-identity`, restart from the failed ticker
2. **ORATS 429 sustained** (>30s of consecutive throttle) → drop `--max-rps` to 20, restart from failed ticker
3. **Parser exception** (Python traceback in log) → STOP, capture traceback, do not continue. Likely means parser regressed.
4. **Per-ticker fail count > 5 days** → STOP for that ticker; investigate before continuing

---

## Acceptance tests (run after full loop completes)

### Test 1 — Schema verification (3 random spot checks)

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr

AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python - <<'PY'
import pandas as pd, s3fs, random
fs = s3fs.S3FileSystem(profile="optionsrr")
BUCKET = "optionsrr-orats-569016464204"

# 3 spot checks across pilot universe
spots = [
    ("QQQ", 2023, 3),
    ("XLE", 2020, 10),
    ("GDX", 2018, 6),
]
need = {"dlt25Iv30d", "dlt75Iv30d"}
all_ok = True
for T, y, m in spots:
    p = f"{BUCKET}/historical/{T}/summaries/yyyy={y}/mm={m:02d}/{T}_summaries_{y}-{m:02d}.parquet"
    try:
        df = pd.read_parquet(f"s3://{p}", filesystem=fs)
        cols = set(df.columns)
        ok = need.issubset(cols)
        non_null_25 = df["dlt25Iv30d"].notna().sum() if "dlt25Iv30d" in cols else 0
        non_null_75 = df["dlt75Iv30d"].notna().sum() if "dlt75Iv30d" in cols else 0
        rows = len(df)
        print(f"{T} {y}-{m:02d}: schema_ok={ok} rows={rows} dlt25_nn={non_null_25} dlt75_nn={non_null_75}")
        if not ok or non_null_25 == 0 or non_null_75 == 0:
            all_ok = False
    except Exception as e:
        print(f"{T} {y}-{m:02d}: ERROR {e}")
        all_ok = False
print("ACCEPTANCE_TEST_1:", "PASS" if all_ok else "FAIL")
PY
```

**Pass criteria:** all 3 spots → `schema_ok=True` AND `dlt25_nn>0` AND `dlt75_nn>0`

### Test 2 — Strikes-fallback no-trigger on non-SPY ticker

Run the PR-Q.4 acceptance tests against QQQ 2023-03 (a date that previously would have triggered fallback):

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr

AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python -m pytest \
  tests/signals/S_IV/test_historical_provider.py \
  -k "qqq or non_spy or skew_columns" \
  -v 2>&1 | tee optionsr_logs/pr-q.4.1/acceptance_test_2.log
```

If no QQQ-specific test exists, run the SPY historical test and confirm it still passes:
```bash
AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python -m pytest \
  tests/signals/S_IV/test_historical_provider.py -v
```

**Pass criteria:** 0 failures, no strikes-fallback log lines (`grep -i "strikes_fallback\|skew_columns_missing"` should return nothing in the test output).

### Test 3 — Manifest count sanity

```bash
AWS_PROFILE=optionsrr aws s3 ls \
  s3://optionsrr-orats-569016464204/historical/ \
  --recursive | grep "summaries.*\.parquet$" | wc -l
```

**Pass criteria:** approximately `23 tickers × 124 months ≈ 2,852` (allow ±200 for missing-data months on younger tickers like ARKK, XLRE, XLC, KRE — they didn't exist in 2015).

---

## Post-run bookkeeping

1. **MASTER_LOG row** (append to existing log file, no PR needed — OOB infra action):
   ```
   PR-Q.4.1 | 2026-05-24 | OOB summaries re-backfill (23 tickers × full history) | acceptance: test1 PASS, test2 PASS, test3 ~2,852 parquets | unblocks: Strategy 005, LOCK-010, Q.5+ skew signals
   ```

2. **Note residual on PR-Q.4**: One-liner in same MASTER_LOG row:
   ```
   note: PR-Q.4 commit body stop-condition (3) override is outdated — SPY 2024-07 re-backfill at 134516b-1 made tests pass pre-merge; PR-Q.4.1 generalized that fix to the full pilot universe.
   ```

3. **Cost ledger** (if tracked): record ORATS API call count from `optionsr_logs/pr-q.4.1/*.log` — sum `requests_made` per ticker log.

---

## Failure recovery

If any individual ticker fails the schema spot-check, re-run just that ticker:

```bash
T="QQQ"   # replace
AWS_PROFILE=optionsrr aws s3 rm "s3://optionsrr-orats-569016464204/historical/$T/summaries/" --recursive
AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python scripts/backfill_orats.py \
  --ticker "$T" --source summaries --start 2015-01-01 --end 2025-04-30 --max-rps 30
```

Then re-run Acceptance Test 1 against that ticker.

---

## What this runbook does NOT do

- ❌ No code changes
- ❌ No PR / no branch
- ❌ No cores re-backfill (cores parquets are fine, do not touch)
- ❌ No MarketState recomputation (Q.5 territory)
- ❌ No LOCK ratification (LOCK-014 / LOCK-012 / LOCK-016 chain is independent and can run in parallel during the 2–3hr wall time)

---

## Parallel work while this runs

Recommended to kick off in parallel (no skew dependency):
1. **LOCK-014** (≤5-feature primary model cap) — prompt at `optionsr_logs/handoffs/PR-LOCK-014_Lead_prompt.md` (re-push from workspace if missing)
2. **LOCK-012** (visual-only demotion ban) — prompt at `optionsr_logs/handoffs/PR-LOCK-012_Lead_prompt.md` (re-push from workspace if missing)
3. **LOCK-016** (promotion gate, formerly LOCK-015) — already on Mac at `optionsr_logs/handoffs/PR-LOCK-016_Lead_prompt.md`

After PR-Q.4.1 acceptance + LOCK-016 merge → **Strategy 005 VRP-IC-Index is ship-ready same day**.

---

## Done definition

- [ ] All 23 tickers re-backfilled with 0 failed days (or documented exceptions for pre-existence months)
- [ ] Acceptance Test 1 → PASS (3/3 spot checks have skew columns populated)
- [ ] Acceptance Test 2 → PASS (no strikes-fallback triggered)
- [ ] Acceptance Test 3 → ~2,852 summaries parquets on S3
- [ ] MASTER_LOG row appended
- [ ] User reports back to Computer: "Q.4.1 done" → triggers Strategy 005 kickoff conversation
