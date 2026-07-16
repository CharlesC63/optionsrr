# P1.5 run-2 triage — six-agent forensic root-cause of all 8 failing checks

**Run 2:** 2026-07-15 19:25→19:58 EDT, main @ 0c42987, all six dimensions
executed, no budget trip (30,366 req / 1.6 GB of 250k/24GB). Verdict FAIL
rc=1; artifacts committed `54a7cea`. Six parallel read-only investigators
root-caused every failing check with machine proof (full reports in the
session transcript; key evidence reproduced below).

## Headline

**The lake is sound. One real data defect exists (D-1 below). Zero provable
transcode losses, zero adjusted-data leaks, zero parse/vintage defects.**
The other seven failing checks are audit-model misfits with machine-proven
vendor semantics — each with a concrete, pre-declarable fix.

## D-1 — THE real defect: bars namespace collisions (operator decision needed)

- 11 machine-confirmed concurrent collision pairs (from just 9 sampled
  sessions of ~2,640): AAP, CPK, CPL, CPN, CPS, PLPC, BCPC, DSPC, TPC, ALPA,
  PLMR. Honest population estimate: 15–30 folded keys, plus a non-concurrent
  splice class (notation drift, e.g. TFINp→TFINP). The marker class is not
  only `p` (preferred) — PLMR/PLMr proves `r` (rights) too.
- **BCPC and TPC are interleaving TODAY** (2026-06-24 raw file: BCPC 169.28
  vs BCpC 24.22 in one key). The ingest's `keep="last"` date-dedup
  (ingest.py:189) keeps one instrument's bar per day.
- Blast radius: the collision keys are chain-bearing COMMONS (CPK, BCPC, TPC
  are research-eligible) whose bar series are corrupted. Conversely, the
  ORATS SMV namespace contains ZERO lowercase-marker names (verified), so no
  preferred/right is ever chain-bearing — the preferred bars are pure
  substrate noise for this fund.
- **Options for the operator:**
  - **(ii) RECOMMENDED — marker-exclusion re-derivation:** filter
    lowercase-marker instruments out of the equities by-ticker derivation at
    source; re-derive only the affected collision keys (~15–30 names × ~11
    year files) from the raw day files; quarantine those keys from
    liquid_priced/campaigns until re-derived. Small, honest, matches the
    tradable universe (chain-bearing commons only).
  - (i) Full key-scheme change (preserve the marker, e.g. keep `CpK` as its
    own key): contract-level; re-keys ~981 marker names; largest blast
    radius, no research benefit (markers are never chain-bearing).
  - (iii) Waive + quarantine list only: fastest, but leaves corrupt series
    in the lake behind a fence.

## H-1..H-7 — harness fixes (audit-model misfits, all machine-proven)

1. **corpactions_spot_check (185 "duplicates")** — all 185 are DISTINCT
   legal same-day corporate actions (44 exact-inverse reverse+forward
   cash-out pairs, e.g. AINC 10000:1 + 1:10000; 95 dual scrip factors); the
   vendor `id` is distinct on all 27,919 rows and ratio==to/from holds to
   1e-6 everywhere. FIX: uniqueness key (ticker, ex_date) → vendor `id`.
2. **raw_adjusted_separation (879 out-of-band)** — 0 confirmed leaks. 91%
   are microcap reverse splits where close→close folds ex-day intraday drift
   into the ratio (DRYS passes at the same band measured close→open); 14 are
   un-netted same-day compound actions (PMD 5000:1+1:5000 = net 1:1, raw
   CORRECT); 7 are vendor-misdated ex_dates (BMI +18d, CGNX +18d, …); ~30
   no-jump rows are price-neutral compound actions (GSK/Haleon demerger) or
   spurious vendor rows. AAPL 4:1 and TSLA 3:1 PASS. FIX: net same-day
   actions; measure close(t-1)→open(ex); log-symmetric band; ±10d misdated
   scan → WARN; FAIL reserved for the true leak fingerprint (obs≈1, no jump
   anywhere, no compound action) ≈ ~30 rows for vendor follow-up.
3. **quote_sanity (1,485 crossed, 0.011%)** — 0 negatives; median cross
   $0.03; every >$1 cross on documented event days (AAOI earnings crash,
   AAAP acquisition); crosses live at |delta|≤0.05 wings; adjacent strikes
   orderly (rules out column defects). FIX: hard-fail negatives (0 observed);
   crossed = characterized RAW-chain class, pre-declared rate cap 0.05%,
   consumption guard note (never price off crossed raw mid).
4. **iv_bounds (376,429)** — 376,321 are `mid_iv == 0` exactly: the vendor
   NO-IV-SOLUTION sentinel on at/below-intrinsic deep-ITM and min-tick wings
   (AAPL 295P bid 68.50 at intrinsic ~68 → no BS root → bidIv=askIv=0),
   present continuously 2016→2026, both header vintages — the undocumented
   SIBLING of the O-0 zero-bid class. 108 are genuine >5.0 event vol (1-DTE
   earnings smiles, max 9.17, continuous with neighbors). 0 negative. FIX:
   O-0 contract addendum **O-0b** (mid_iv==0 = missing, never a 0-vol
   observation); characterize (5,10]; hard-fail <0 or >10.
5. **stkpx_spotpx_consistency (58 rows, p99 17%)** — NOT a parse bug: all 58
   are CBOE cash indices; in the raw vendor file `stkPx` is a PER-EXPIRATION
   implied forward curve (VIX 2018-02-09 "34.6%" = correct futures
   backwardation) while `spot_px` is a single reference level; equities carry
   spot_px empty/0. Byte-identical raw reproduction across both header
   vintages; header misalignment structurally impossible (name-matched
   columns). FIX: re-scope to exclude index-curve rows (stkPx nunique>1),
   SKIP loudly if nothing comparable remains; fix the uncounted
   `spot_px==0.0` drop at d5_recon.py:351.
6. **stkpx_vs_massive_close (median 0.146% vs 0.1% gate)** — the p99≤2%
   corruption gate PASSes; O-5 #4 debt is CLOSED with a measured
   distribution (n=4,219). The median is the physical ORATS-16:00-snapshot
   vs SIP-auction-close timing basis: the 2016-11-25 HALF-DAY control shows
   0.0000% across all names (with a 13:00 close the snapshot IS the close);
   calm days 0.075%, volatile days 0.12–0.38%. All 10 >2% pairs are
   leveraged/vol/meme names on 4.7–20%-range sessions with stkPx inside the
   day's [low,high]; 0 collision/recycled/split. The IC sim settles on the
   Massive close on both sides — no P&L path consumes stkPx. FIX: re-declare
   the median gate ≤0.25% with the basis documented (or operator waiver of
   the 0.146% measurement); keep p99≤2% unchanged.
7. **split_registration (8 jumps)** — all 8 are REAL market events with lake
   == vendor byte-exact: GME squeeze (×2), COVID crashes of 3x ETFs
   (JNUG/NUGT/UCO), OXY oil-war −53%, SRPT trial-miss −51%. The nearby real
   reverse splits ARE registered (JNUG/NUGT 2020-04-23, UCO 2020-04-21).
   FIX: OHLC discrimination (split-like requires a clean overnight gap with
   the intraday range NOT spanning both levels, and non-anomalous volume —
   all 8 events show 5–23× volume spikes) + an operator-adjudicated
   allowlist seeded with these 8; do NOT widen the bands.
8. **liquid_priced_computable (23/25)** — the 2 failures are BPZ (Ch.11
   2015) and KEYN (taken private 2013): pre-window delisted equities whose
   entire chain life predates the bars floor (2016-07-05). In-domain rate is
   23/23 = 1.0. FIX: restrict the denominator to chain-alive-in-window
   names; exclude index-class underlyings (SPX/NDX/VIX/RUT live in the
   separate indices lake and would reproduce this false FAIL).

## Sequence to GATE 4

1. Harness-fix PR (H-1..H-7 + the D-1 quarantine seam) with every
   re-declared threshold prominently documented — operator reviews/merges.
2. Operator decides D-1 option (recommend (ii)); the repair job re-derives
   the collision keys; quarantine lifts on completion.
3. Audit run 3 → expected all-PASS except d2 if run before the D-1 repair
   (or full PASS after it). Exit 0 = GATE 4 prerequisite met.
