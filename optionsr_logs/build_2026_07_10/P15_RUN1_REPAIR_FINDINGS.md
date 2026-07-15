# P1.5 full-audit RUN 1 (2026-07-15) — FAIL diagnosis + repair plan

**Run:** `PYTHONPATH=src .venv/bin/python scripts/audit_research_lake.py --as-of 2026-07-15`
(defaults: `--budget-requests 20000 --budget-gb 8.0`), detached, log
`p15_full_audit.log`. **Exited rc=1** at 15:38:52 EDT:
`verdict=FAIL partial=False budget_tripped=True budget={'requests': 20000,
'max_requests': 20000, 'bytes_moved': 215065917, 'max_bytes': 8589934592}`.
Run-1 artifacts committed at `optionsr_logs/audits/DATA_AUDIT_703_2026-07-15/`
(this commit); the repair re-run will overwrite that directory in place — git
history preserves run 1.

Only d1–d3 executed (d3 crashed on the R4 budget ceiling; d4–d6 never ran).
12 of 14 executed checks PASS, including every strikes/iv_surface
reconciliation, PK-uniqueness, schema, and the 83-day truncated-zip inventory
(exact both directions). Two failures, both diagnosed below with machine
proofs.

## Failure 1 — d1 `bars_session_gaps` (5,187 exceptions): FALSE-POSITIVE CLASS

The check assumes every ticker prints a bar every XNYS session interior to its
own [first, last] bar dates, tolerance 0.5%. Both assumptions in that model
are wrong for the Massive SIP day-aggregate vendor semantics:

1. **The sample is the alphabetical head, not a sample.**
   `d1_completeness.py:293` `sample = pool[: ctx.sample_tickers]` → the 25
   tickers are AAAD…AACPU: 16 of the 25 are SPAC shells/units/warrants/rights
   (AACIU, AACIW, AACBR, AACOW, AAC.U, AAC.WS, …) — the single most
   sparse-trading cluster in the entire 24,387-name lake.
2. **The vendor publishes NO daily bar on a zero-trade day.** Machine proof
   (raw vendor day files on our own mirror,
   `massive/us_stocks_sip/day_aggs_v1/`):
   - AACIU absent from `2023/01/2023-01-09.csv.gz`, `2023-01-10.csv.gz`,
     `2023-01-17.csv.gz` (0 rows each; sanity: AAPL present in the same file);
     these are three of AACIU's "missing" sessions.
   - AACIU present on its traded day `2023-01-05.csv.gz`:
     `AACIU,503,10.14,10.14,10.14,10.14,1672894800000000000,1` — value-identical
     to the derived by-ticker row (open/high/low/close 10.14, volume 503,
     1 transaction, same window_start_ns). The derived table faithfully
     mirrors the raw files; nothing was dropped.
3. **Ticker-string recycling.** AAAP (worst case, 2100/2503 = 0.839): derived
   window 2016-07-11 → 2026-07-09 with a **3,056-day** vendor-absent gap
   starting 2018-02-09 — two listing epochs under one recycled symbol
   (delisting Feb 2018; symbol reused 2026), not data loss.

**Verdict:** the lake is not damaged; the check's calendar-proxy model is. The
XNYS calendar is a proxy for "the vendor published a row"; the raw day files
are the ground truth and they are ON OUR BUCKET.

**Repair (STRICTER, not weaker):** redesign `bars_session_gaps` to
raw-reconciliation semantics — a missing interior session is a defect iff the
ticker IS present in the raw vendor day file and absent from the derived
table (provable transcode loss). Threshold: **0 provable losses** (the old
model tolerated a 0.5% rate; the new one tolerates none). Vendor-absent
sessions are inventoried in `measured` (sparsity is vendor semantics), never
exceptions. Sampling becomes deterministic stratified-with-endpoints (the
module's existing `_stratified_sample`). Raw reconciliation is bounded
(pre-declared per-run day-file cap, endpoints pinned) and flows through the
same R4-budgeted client.

Same repair applies to d6 `barrier_gap_inventory` (would FAIL on any ≥10
session no-trade run — same false-positive class; its rationale targets
lake-dropped sessions that silently shorten vertical barriers, which only
provable losses cause) and the alphabetical-head sampling in d3
(`universe[:n]`, d3_pit.py:207) and d6 (`_union_sample` / `_manifest_tickers`).

## Failure 2 — d3 crashed: R4 budget ceiling under-provisioned

`d3 strikes_day_ticker_pit` loads full-window strikes (up to ~234
MonthPartitions × 2 requests each) for each of 25 sampled tickers ≈ 11.7k
requests on top of d1/d2's spend → the 20k default ceiling tripped mid-d3;
d4–d6 never executed. The 20k/8GB defaults were authored as conservative
harness defaults in PR #225 — no LOCK pins them; the directive's own cost
table projects the audit's S3 usage as trivial (LISTs/GETs on our own bucket).

**Repair:** re-run with explicit `--budget-requests 250000 --budget-gb 24`
(existing CLI flags; R4 enforcement unchanged, ceiling still hard). Estimated
full-run need ≈ 60–80k requests / 6–10 GB (d3 ~12k + d6 ~24k + d5 SMV zips
~3.6 GB); 250k/24GB gives ~3× headroom. Marginal cost ≈ $0.10–0.15 of GETs.
Code defaults unchanged.

## Sequence

1. This commit: run-1 artifacts + this memo (evidence of the FAIL).
2. Repair PR: d1/d3/d6 + driver `raw_day_tickers` seam + tests.
3. Re-run full audit (same `--as-of 2026-07-15`, raised run budget); artifacts
   overwrite in place; exit 0 required for GATE 4.

---

## Post-review addendum (2026-07-15, pre-merge of the repair PR)

### Adversarial review round

An adversarial reviewer refuted two aspects of the first repair draft, both
fixed in the same PR (see PROGRESS.md for the full list):

1. An absent raw day FILE was "unverifiable" and excused — upstream
   mirror-level loss would launder the derived loss it caused. Now: absent
   day file on a reconciled/probed in-window session = addressable FAIL row
   (`raw_day_file_absent`), tolerance 0, in d1 AND d6.
2. Derived-side names are safe_ticker-normalized; raw-side names were
   verbatim — the membership test could never match preferred-class names.
   Now: the seam folds raw names through the SAME safe_ticker transform.

### NEW FINDING — bars namespace collisions (the SPXW class, in the bars lake)

Fixing (2) exposed a REAL pre-existing lake defect. The SIP encodes preferred
classes with a lowercase 'p' marker; the raw 2023-01-09 day file carries
hundreds of such names, and FOUR collide with real common tickers under
safe_ticker's `.upper()`:

    ALpA/ALPA · BCpC/BCPC · CpK/CPK · TpC/TPC

The by-ticker ingest (`ingest.py:189` `drop_duplicates("date", keep="last")`)
then keeps ONE row per date — silently interleaving two instruments in one
series. Machine proof from the lake's own `massive-stocks/by-ticker/CPK/2023.parquet`:

    2023-01-03  open 25.08   close 25.10    (Citigroup pref K)
    2023-01-04  open 118.26  close 117.43   (Chesapeake Utilities)
    ...
    2023-01-11  open 25.40   close 25.35
    2023-01-13  open 123.12  close 124.10

Cross-boundary "returns" of ±370% in a liquid_priced-eligible name. BCPC
(Balchem), TPC (Tutor Perini), ALPA are equally affected.

**Audit response (this PR):** new pre-declared d2 check
`bars_namespace_collisions` — 3 sampled raw day files (endpoints pinned),
verbatim-vs-folded namespace comparison, 0-collision tolerance. The audit
re-run will FAIL d2 with these addressable exceptions BY DESIGN: the repair
(by-ticker key-scheme disambiguation + re-derivation of affected names) is a
lake-contract change that needs an operator decision, so it is surfaced as a
repair item, not silently patched.
