# O-0 — ORATS SMV Strikes → lake `strikes` parquet: pinned schema contract

Date: 2026-07-10 ~04:00 EDT. Author: build session (D55 seam).
Status: PINNED — empirically validated against the existing 22-ETF lake before any
O-1 code was written (prompt O-0 requirement).

## Target: match the EXISTING lake `strikes` dataset exactly

The 22-ETF lake partitions (e.g.
`data/cache/orats_lake/historical/SPY/strikes/yyyy=2024/mm=01/SPY_strikes_2024-01.parquet`,
mirror of `s3://…/historical/…`) are the binding contract — `orats_lake.load_chain`
and `campaign_runner._lake_long_to_wide_chain` (campaign_runner.py:1043) already
consume this shape. The transcode reproduces it so old and new partitions are one
homogeneous dataset.

**Long format: one row per (strike, expiry, option_type C|P).** Each SMV CSV row
(which carries BOTH sides) splits into exactly 2 rows.

### Column map (pyarrow physical types from the existing partitions)

| lake column    | type    | SMV source (C row)      | SMV source (P row)      |
|----------------|---------|--------------------------|--------------------------|
| trade_date     | string  | `trade_date` parsed `%m/%d/%Y` → `YYYY-MM-DD` | same |
| ticker         | string  | `ticker`                 | same                     |
| expir_date     | string  | `expirDate` parsed `%m/%d/%Y` → `YYYY-MM-DD` | same |
| strike         | double  | `strike`                 | same                     |
| option_type    | string  | literal `"C"`            | literal `"P"`            |
| bid            | double  | `cBidPx`                 | `pBidPx`                 |
| ask            | double  | `cAskPx`                 | `pAskPx`                 |
| mid_iv         | double  | `cMidIv`                 | `pMidIv`                 |
| delta          | double  | `delta` (ORATS delta IS call delta) | `delta − 1.0` (put = call − 1) |
| gamma          | double  | `gamma` (shared)         | `gamma` (shared)         |
| theta          | double  | `theta` (shared)         | `theta` (shared)         |
| vega           | double  | `vega` (shared)          | `vega` (shared)          |
| open_interest  | int64   | `cOi` (NaN→0)            | `pOi` (NaN→0)            |
| volume         | int64   | `cVolu` (NaN→0)          | `pVolu` (NaN→0)          |

Dropped SMV columns (17): cOpra, pOpra, stkPx, yte, cValue, pValue, cBidIv, cAskIv,
smoothSmvVol, pBidIv, pAskIv, iRate, divRate, residualRateData, rho, phi,
driftlessTheta, extVol, extCTheo, extPTheo, spot_px — deliberately NOT added to new
partitions: dataset homogeneity beats extra fields (the reader concatenates months;
heterogeneous columns render NaN in old months). Underlying spot for basis checks
comes from Massive raw bars, not the chain file.

### Date parsing (silent-failure risk closed)
`trade_date` / `expirDate` are `M/D/YYYY` strings (e.g. `1/5/2024`). Parse with
EXPLICIT `format="%m/%d/%Y"`. Output form: `YYYY-MM-DD` **strings** (the lake stores
string dates; `orats_lake` parses downstream). A parse failure is a HARD error.

### IV scale
`strikes` IV is already DECIMAL in both the lake and the SMV file (mid_iv ≈ 0.12).
NO ÷100 anywhere (orats_lake.py:26-27 doctrine).

### Schema-drift guard
The transcoder hard-fails (never coerces) if a daily CSV's header ≠ the 38-column
literal pinned in `strikes_transcode.py` (order-sensitive compare). 2007-era files
must be spot-checked by the backfill job before bulk-processing each year (the
guard makes deviation loud regardless).

## Empirical validation (SPY, trade_date 2024-01-05, vs existing lake partition)

Source zip: `s3://…/orats/smv_strikes/2024/ORATS_SMV_Strikes_20240105.zip`
(64.9 MB zip / 231 MB CSV). SPY: 3,809 CSV rows → 7,618 long rows; lake has 7,618.

Full-expiry (2024-02-16) row-for-row merge on (strike, option_type), 312/312 matched:

```
   bid: max|diff| = 0
   ask: max|diff| = 0
 delta: max|diff| = 4.95e-07   (float print precision)
 gamma: max|diff| = 5.20e-09
 theta: max|diff| = 1.15e-08
  vega: max|diff| = 2.78e-08
open_interest / volume: 0 mismatched rows
```

### Known, bounded divergence: `mid_iv` on zero-bid-IV quotes
Full-day: 2,178/7,618 rows differ >1e-4 — ALL have `bidIv == 0` and on ALL of them
the legacy lake value equals the SMV **askIv** (legacy REST behaviour: mid of the
available side only), while SMV `cMidIv/pMidIv = (bidIv+askIv)/2` averages in the
zero. Confined to worthless deep-ITM/OTM quotes. The remaining 5,440 rows agree at
rounding level. DECISION: use SMV `cMidIv/pMidIv` verbatim; the divergence is
immaterial — the IC sim prices off bid/ask + delta and never reads `mid_iv`; IV
surface consumers read `monies_*`/`summaries`, not `strikes`.

### put-delta convention confirmed in the existing lake
SPY 2024-01-05 exp 2024-02-16 strike 466: C delta 0.610937, P delta −0.389063
(= 0.610937 − 1) — the P-row delta is the SIGNED put delta.

## Consumer verification
- `_lake_long_to_wide_chain` (campaign_runner.py:1055) needs
  {strike, option_type, bid, ask, delta, expir_date} — all present; it pivots to
  the sim's wide shape taking the C-row delta.
- `simulate_iron_condor_pnl` needs strike/delta/callBidPrice/callAskPrice/
  putBidPrice/putAskPrice/expirDate/dte — produced by the pivot.
- `orats_lake._validate_integrity` requires identity cols trade_date + ticker —
  present.
- R5 liquidity gate inputs (open_interest, volume, bid, ask per side) — present in
  the long schema; the pivot must be EXTENDED (O-5) to carry per-leg OI/volume.

---

## Addendum — SMV_HEADER_V1, the 37-column vintage header (O-3b / P1.2, 2026-07-11)

The O-3 deep run (completed 2026-07-10 15:18) recorded **3,629 days failed on
header drift**: every trading day 2007 → ~mid-2021 carries a 37-column header
(the remaining ~79 failures are the separately-tracked truncated mirror zips).
Probed live on `ORATS_SMV_Strikes_20070103.zip`: the vintage header is EXACTLY
the modern 39-column pin minus the two OPRA symbol columns —

```
V1 = V2 − {cOpra, pOpra}       # order otherwise identical, verified programmatically
```

**Pinned as `SMV_HEADER_V1`** (strikes_transcode.py; exact-match only — any
other shape still refuses). V1 mapping to the lake schema:

- `cOpra`/`pOpra` are injected as **nulls** after parse (the directive's
  "absent fields null"), so `transform_day` is unchanged.
- `_lake_ticker`'s OPRA-root re-keying falls back to the CSV ticker for every
  V1 row. Empirical soundness (2015-06-01 + 2019-06-03 probes): vintage files
  key index sub-roots as DISTINCT tickers (`RUTH`, `SPXPM`, …) and SPX shows
  **zero** (expiry, strike) PK duplicates — the modern-era SPX/SPXW collision
  does not exist in V1 files. The keep-highest-OI residual dedup remains the
  loud backstop.
- Each staged day records `header_version` (1|2) in its sidecar entry
  (additive field) for the P1.5 audit.

**Heal-on-resume fix shipped with it:** months marked `complete` with
non-empty `days_failed` previously SKIPPED on re-run (contradicting the
sidecar contract's documented retry behavior — all 207 failure months were in
that state). The month gate now re-opens such months so failures retry on
every resume; a still-broken day (e.g. the ~79 truncated zips awaiting the
operator re-mirror) just re-records.

---

## Addendum — O-0b: `mid_iv == 0` is the vendor no-solution sentinel (2026-07-15, P1.5 run-2 triage H-4)

*Dated addendum — appended 2026-07-15 per P15_RUN2_TRIAGE.md item 4; all text
above this section is unchanged.*

mid_iv == 0 with bid != 0 is the vendor no-solution sentinel (bidIv==askIv==0)
at at-intrinsic deep-ITM and min-tick far-OTM strikes; consumers MUST treat
mid_iv==0 as missing (NaN), never as a 0-vol observation.

This is the undocumented SIBLING of the O-0 zero-bid class above (O-0 averages
a `bidIv == 0` into a still-positive `mid_iv`; O-0b is the vendor emitting NO
IV solution at all, so `mid_iv` is exactly 0 regardless of bid). Run-2
evidence: 376,321 of the 376,429 `iv_bounds`-flagged rows are `mid_iv == 0`
exactly, present continuously 2016→2026 in BOTH header vintages (example:
AAPL 295P bid 68.50 at intrinsic ≈68 → no Black–Scholes root → bidIv=askIv=0).
The d4 `iv_bounds` audit check counts this class (characterized, never
failed); its hard bounds are `mid_iv < 0`, `mid_iv > 10.0`, or an explicit
±inf.
