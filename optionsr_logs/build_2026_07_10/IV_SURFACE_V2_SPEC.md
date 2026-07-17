# IV_SURFACE v2 — pinned estimator spec (C-0 class; LOCK-048 amendment 002 Decision A1)

Date: 2026-07-16. Author: build session (B1 item, `feat/b1-iv-surface-v2`).
Status: **PINNED BEFORE ANY v2 PARTITION WRITE.** This document is the
C-0-style estimator pin for the `iv_surface` schema-v2 derivation (the
`O0_SCHEMA_CONTRACT.md` precedent). Any formula, constant, filter, NaN
boundary, min-support rule, or role change AFTER the first v2 partition write
requires a further LOCK-048 amendment — never an in-place edit of this file
(dated addenda only, the O-0 convention).

Authority: `optionsr_logs/decisions/LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md`
(RATIFIED 2026-07-16, commit b7e147c) — Decision A1 + Conditions 1–4. The
ratified text is authoritative over this spec; this spec operationalizes it.

Implementing code: `src/optionsr/ingest/orats/iv_surface_v2.py` (derivation),
`src/optionsr/ingest/orats/iv_surface_v2_validation.py` (acceptance harness),
`src/optionsr/agents/research/column_roles.py` (binding ROLE registry),
`scripts/ingest/derive_iv_surface_v2.py` (operator-run driver: financing
staging, validation gate, publish). Each cites this file.

---

## 1. Dataset identity, versioning, and write mechanics

- **Dataset:** `iv_surface` — same lake source name, same MonthPartition
  layout (`historical/{ticker}/iv_surface/yyyy=YYYY/mm=MM/…`), same coverage
  manifest key (`orats/_manifests/iv_surface_universe.parquet`).
- **Schema version:** v2 partitions carry the 20-column superset in §3
  (`SCHEMA_VERSION = 2`). v1 partitions (10 columns) remain valid history
  until re-derived.
- **Derivation version (R3′):** the coverage manifest currently records
  `derivation_version` 1 (2022+ working window) and 2 (deep-window
  re-derivation). The v2-schema derivation therefore **hard-requires
  `derivation_version >= 3`** (`MIN_DERIVATION_VERSION_V2 = 3`), enforced in
  code before any publish. Overwriting an existing partition with different
  bytes additionally requires the version to EXCEED that partition's recorded
  version — the v1 `DerivationVersionError` guard, unchanged. Never a silent
  overwrite; byte-identical republish is skipped (idempotent resume).
- **Manifest extension:** the v2 manifest merger adds a `schema_version`
  column (absent → 1 on read). Additive; v1 rows are untouched.
- **Inputs (local-only ingress, LOCK-048 am-001 A1 doctrine unchanged):**
  1. the LOCAL transcoded `strikes` lake mirror (as v1);
  2. the LOCAL raw SMV strikes zip mirror (NEW, authorized by am-002 A1
     implementation notes) — for the vendor financing fields + spot + the
     optional `smoothSmvVol` fallback. An absent local zip/day degrades the
     raw-dependent columns to NaN for that day, loudly counted — NEVER
     fetched. The only legal S3 GET remains the job's own coverage manifest
     (`LocalOnlyClient`, reused from v1).
  3. the LOCAL Massive bars mirror (NEW) — for `rv_21d` and the trailing
     dollar-volume normalizer. Bars begin 2016-07-05; bar-dependent columns
     are NaN before then BY CONSTRUCTION (two-track certification, §5).
- **Existing transcoded `strikes` partitions are NEVER rewritten** (R3
  byte-stability). The v2 job publishes ONLY `iv_surface` parquets + sibling
  manifests + its own coverage manifest.
- **Budget (am-002 Condition 2, code-enforced):** derivation reads are local
  (zero vendor S3 GETs); publish PUTs + manifest traffic are charged to an
  `S3Budget` whose ceilings may not exceed **100,000 requests / 10 GB**
  (decimal 10⁹-byte GB — the smaller, conservative reading of the
  amendment's "10 GB up"; `AM002_MAX_REQUESTS` / `AM002_MAX_BYTES` in
  `iv_surface_v2.py`; both the CLI and `run_derivation_v2` refuse larger
  budgets). Overrun → HALT (`S3BudgetExceededError`), never degrade (R4).

## 2. Shared input handling (applies to every estimator below)

- **O-0b sentinel masking (v2 change, binding):** `mid_iv <= 0` is treated as
  MISSING (NaN) before any estimator runs. Rationale: `mid_iv == 0` is the
  vendor no-solution sentinel (O0_SCHEMA_CONTRACT.md addendum O-0b,
  2026-07-15); v1 predates that finding and did not mask. Negative IVs are
  equally impossible and masked.
- **`smoothSmvVol` fallback (pinned OPTION, default OFF):** when the job is
  run with `use_smooth_vol_fallback=True`, a strike row whose (sanitized)
  `mid_iv` is missing receives the vendor `smoothSmvVol` for that
  (ticker, expiry, strike) from the raw SMV mirror, if finite and > 0, on
  BOTH the call and put side (the vendor publishes one final smoothed IV per
  strike). The flag and the per-ticker count of substituted rows are recorded
  in the done records and surfaced in the run log (manifest-disclosed
  provenance, am-002 A1 implementation notes). Default OFF: enabling it is a
  conscious, disclosed run parameter.
- **Delta conventions:** lake `delta` is the SIGNED delta (put = call − 1,
  O-0 pin). "|Δ| ∈ [a, b]" below means call delta ∈ [a, b] for call rows and
  call-side delta ∈ [1−b, 1−a] (equivalently put delta ∈ [−b, −a]) for put
  rows.
- **DTE:** calendar days, `expir_date − trade_date` (the v1 convention).
- **Nearest-30d expiry selection (columns 2, 5):** among expiries with
  dte ≥ 5 (`MIN_BRACKET_DTE`, v1 constant) and at least one usable quote,
  the expiry minimizing |dte − 30|; ties break to the SMALLER dte.
- **Units:** every published value is a DECIMAL (never the cores percent
  scale). Vendor `iRate`/`divRate`/`residualRateData` are pinned as PERCENT
  POINTS per the ORATS rate-field convention and divided by 100 at read; the
  scale pin is guarded by acceptance criterion V2-B1 (§6) because no local
  raw file was available to probe at spec time — if the vendor scale is
  actually decimal, V2-B1 fails the run loudly and this spec must be amended.
- **`residualRateData` parsing:** the SMV column is string-typed at read
  (strikes_transcode pin). Values are parsed with a tolerant float parse;
  unparseable → NaN, counted per staged day (never silent).

## 3. Column set (per ticker × trade_date; 20 columns)

Columns 1–10 are the v1 set, formulas UNCHANGED from the v1 C-0 pin
(`iv_surface.py` module docstring) except for the §2 sentinel masking, which
applies to all of them. Columns 11–20 are new (am-002 A1). ROLE is binding
(§5).

| # | column | type | role | new |
|---|--------|------|------|-----|
| 1 | trade_date | string | identity | |
| 2 | ticker | string | identity | |
| 3 | atm_iv_30d | double | (v1, unregistered → alpha-eligible) | |
| 4 | atm_iv_60d | double | (v1) | |
| 5 | atm_iv_90d | double | (v1) | |
| 6 | skew_30d | double | (v1) | |
| 7 | term_slope_30_90 | double | (v1) | |
| 8 | iv_pctile_1y | double | (v1) | |
| 9 | n_expiries_used_30d | int64 | (v1 diagnostic) | |
| 10 | atm_support_30d | int64 | (v1 diagnostic) | |
| 11 | rr25_30d | double | alpha_candidate | ✔ |
| 12 | smile_curv_30d | double | conditioner | ✔ |
| 13 | iv_rv_gap_30d | double | alpha_candidate (2016+ subpanel) | ✔ |
| 14 | vol_of_vol_30d | double | alpha_candidate | ✔ |
| 15 | vol_spread_30d | double | control_filter | ✔ |
| 16 | net_gamma_oi | double | conditioner | ✔ |
| 17 | d_oi_net_1d | double | experimental (cap: ONE family) | ✔ |
| 18 | implied_event_move | double | alpha_candidate (magnitude only; also usable as conditioner) | ✔ |
| 19 | event_kink_days | double | diagnostic | ✔ |
| 20 | borrow_30d | double | control_filter | ✔ |

### 3.11 `rr25_30d` — 25Δ risk reversal, ~30d constant maturity

`rr25_30d = callIV(+0.25Δ) − putIV(−0.25Δ)` at the 30d node.

Estimator: the EXACT v1 skew machinery — per-expiry delta-space linear
interpolation to +0.25 (calls) and −0.25 (puts) with the v1 bracket /
nearest-within-0.15 rules, combined across the 30d node bracket with
sqrt-time weights. Since v1 `skew_30d = putIV(−0.25) − callIV(+0.25)` on the
same machinery, **`rr25_30d ≡ −skew_30d` by construction** (identity is
acceptance criterion V2-A1). The column exists because am-002 assigns the
risk-reversal orientation its own ROLE (alpha_candidate) and its own
Wu–Zhu/Bali–Murray research caveats. KNOWN LIMITATION (recorded, accepted):
`skew_30d` is its sign-twin; the alias registry cannot express sign flips, so
a `skew_30d <` trial is economically a `rr25_30d >` twin. The role registry
notes this; reviewers of prereg proposals on either column must check the
other's occupancy.

NaN: whenever v1 `skew_30d` is NaN.

### 3.12 `smile_curv_30d` — quadratic smile curvature (absorbs bf25)

At the nearest-30d expiry (§2 selection): take OTM-side quotes — the PUT row
where strike < spot, the CALL row where strike ≥ spot — with finite sanitized
IV and |Δ| ∈ [0.10, 0.90]. Let `x = ln(strike / spot)` (spot = §4 raw-mirror
spot; no spot → NaN). Require **≥ 5 distinct strikes** after filtering.
Ordinary least squares fit `IV = a + b·x + c·x²` (`numpy.polyfit`, degree 2);
`smile_curv_30d = c`.

Per am-002 A1.2 this column ABSORBS the v1-draft `bf25_30d` butterfly — no
separate butterfly column may be added (same object, one trial).

NaN: no spot for the day; fewer than 5 qualifying strikes; no usable expiry.

### 3.13 `iv_rv_gap_30d` — implied-vs-realized gap

`iv_rv_gap_30d = atm_iv_30d − rv_21d`, NaN-propagating.

`rv_21d`: annualized close-to-close realized volatility from the LOCAL bars
lake — daily log returns `ln(close_t / close_{t−1})` on split/dividend
ADJUSTED closes, rolling standard deviation over the trailing 21
observations (sample std, ddof = 1, `min_periods = 15`), × √252. `rv_21d` is
an INPUT, not a published column.

NaN boundaries: bars begin 2016-07-05, so the column is NaN for the whole
2007→2016-07 subpanel and for any ticker-date without local bars coverage —
**two-track certification** (§5): this family certifies on the 2016+
subpanel only, with the multiplicity penalty across both tracks.

### 3.14 `vol_of_vol_30d` — trailing vol of implied vol

Trailing standard deviation (sample, ddof = 1) of the last **up to 21 finite
observations** of `atm_iv_30d` (today included), `min_periods = 15`. Only
finite observations enter the window (a NaN `atm_iv_30d` day emits NaN and
does not consume window slots — the `iv_pctile_1y` convention). The trailing
state crosses month boundaries; a ticker's months MUST derive
chronologically (v1 rule, unchanged).

NaN: today's `atm_iv_30d` NaN, or fewer than 15 window observations.

### 3.15 `vol_spread_30d` — OI-weighted call−put IV spread

At the nearest-30d expiry (§2): match call and put rows on identical strike.
Keep pairs where the CALL delta ∈ [0.20, 0.80] (put side is then
automatically |Δ| ∈ [0.20, 0.80]) and BOTH sanitized IVs are finite. Pair
weight `w = call_OI + put_OI`; pairs with `w == 0` are dropped.

`vol_spread_30d = Σ w·(callIV − putIV) / Σ w`.

ROLE control_filter (DEMOTED, am-002 A1.5): never a standalone alpha trial.

NaN: no qualifying pair with positive weight; no usable expiry.

### 3.16 `net_gamma_oi` — OI-based net dealer-gamma proxy

Numerator, over ALL expiries and strikes of the ticker-day:

`G = Σ gamma · OI_side · sign · 100 · S² · 0.01`

with sign = +1 for the call side, −1 for the put side (the SqueezeMetrics
dealer-long-call/short-put convention), `gamma` = the shared per-row vendor
gamma (finite required), `OI_side` = the side's open interest (> 0 rows
only), `S` = §4 spot, 100 = contract multiplier, 0.01 = per-1%-move scaling.

`net_gamma_oi = G / dollar_vol_mean_21d`, where `dollar_vol_mean_21d` is the
trailing-21-observation mean of (adjusted close × adjusted volume) from the
LOCAL bars lake (`min_periods = 15`; split adjustment leaves the product
invariant; the small dividend-adjustment distortion is accepted and
disclosed here).

ROLE conditioner ONLY (am-002 A1.6): the documented effect sits below the
programme's minimum detectable effect; never a standalone alpha trial.

NaN: no spot; no bars normalizer (includes the whole pre-2016-07 panel).

### 3.17 `d_oi_net_1d` — day-over-day net OI change, normalized

Per observation day: `net_t = Σ call_OI − Σ put_OI`, `tot_t = Σ call_OI +
Σ put_OI` over the whole chain. Then

`d_oi_net_1d = (net_t − net_{t−1}) / mean_21(tot)`

where `t−1` is the PREVIOUS OBSERVATION for the ticker (chains absent a day
simply do not observe — no calendar reindexing), and `mean_21(tot)` is the
trailing mean of the last up to 21 observations of `tot` (today included),
`min_periods = 15`. State crosses month boundaries.

ROLE experimental, HARD-CAPPED at ONE pre-registered campaign family
(am-002 A1.7 recorded-conflict resolution) — enforced in code: once ANY
alias-canonical trigger key on this column (either op direction) is
occupied, further proposals reject (`experimental_family_cap`).

NaN: first observation of a ticker; fewer than 15 normalizer observations.

### 3.18 `implied_event_move` + 3.19 `event_kink_days` — event-uncertainty magnitude

Dubinsky et al. (RFS 2019) estimator class on adjacent-expiry forward
variance, ratio pin 1.5× (am-002 A1.8):

1. Per-expiry ATM fits (v1 machinery, §2 masking), candidates with
   finite ATM IV and dte ≥ 1.
2. Front expiry `f` = the smallest-dte candidate with 1 ≤ dte_f ≤ 45; next
   expiry `n` = the next candidate with dte_n > dte_f. Fewer than two → NaN.
3. Total variances `TV_j = atm_iv_j² · dte_j` (annualized-variance ×
   calendar-day units). Forward (diffusive) variance rate
   `fwd = (TV_n − TV_f) / (dte_n − dte_f)`; require `fwd > 0`, else NaN
   (inverted/degenerate term structure carries no identifiable lump).
4. **Kink detection (ratio pin):** a kink exists iff
   `atm_iv_f² ≥ 1.5 × fwd` (`EVENT_RATIO_PIN = 1.5`). No kink → both
   columns NaN (no event signal — NOT zero).
5. Event variance lump (return² units):
   `ε = (TV_f − fwd · dte_f) / 365`; `implied_event_move = √ε` — the implied
   one-event return STANDARD DEVIATION, decimal (0.05 = an implied ±5% 1σ
   event move). (The √(2/π) expected-|move| transform is deliberately NOT
   applied — monotone equivalent, simpler pin.)
6. `event_kink_days = dte_f` (float; NaN when no kink). DESCRIPTIVE /
   DIAGNOSTIC ONLY: the literature is silent on chain-only event DATE
   inference (am-002 A1.8 reframe); realized event dates come from the A2
   8-K mirror. Never a trigger column.

### 3.20 `borrow_30d` — vendor-financing borrow proxy, 30d constant maturity

Source = the VENDOR financing fields on every raw SMV row (`iRate`,
`divRate`, `residualRateData` — read-and-currently-dropped at
`strikes_transcode.py:93-101`), NOT our own parity computation (which is the
CROSS-CHECK, acceptance criterion V2-B2).

1. §4 staging reduces the raw day file to per-(ticker, expiry) medians of
   the tolerant-parsed `residualRateData` (percent → decimal).
2. Per ticker-day, build (dte, residual) points from expiries with finite
   residual and dte ≥ 5.
3. `borrow_30d` = LINEAR interpolation in dte between the two expiries
   bracketing 30 (equal dte → that value); no bracket → flat from an expiry
   with dte ∈ [20, 45] (the v1 flat window [T−10, T+15]), nearest-|dte−30|,
   ties to smaller dte; else NaN.

Sign: positive residual = implied financing/borrow cost (HTB names print
large positive residuals). ROLE control_filter (EXCLUSION): drop/flag
high-fee name-dates so fee-driven pseudo-signal cannot contaminate other
families; never a standalone alpha trial.

NaN: no financing rows for the ticker-day (raw mirror absent — counted);
no expiry meeting the bracket/flat rules.

## 4. Raw SMV financing staging (day-major, local-only)

- Input: the LOCAL raw SMV mirror — `{smv_mirror_root}/{YYYY}/ORATS_SMV_Strikes_YYYYMMDD.zip`
  (the bucket keyspace shape) or the same filenames flat under the root.
- Each day zip is parsed ONCE via the pinned `read_smv_zip` (O-0 header
  guard, both vintages) and reduced to a compact per-day parquet:
  one row per (trade_date, ticker, expir_date) with `spot` (median `stkPx`
  across the ticker-day), `i_rate`, `div_rate`, `residual_rate` (medians,
  percent → decimal), `n_rows`, `n_residual_parsed`. Ticker identity = the
  OPRA-root `_lake_ticker` rule (identical keying to the strikes lake).
- When the smooth-vol option is enabled, a sibling per-day parquet carries
  (ticker, expir_date, strike, smooth_vol) ONLY for rows where a side's
  `mid_iv` is degenerate (≤ 0 or NaN) and `smoothSmvVol` is finite > 0.
- Writes are tmp + `os.replace` (atomic); a JSON sidecar under the staging
  month dir is the ONLY resume signal (days staged / days failed with
  reasons; bad zips recorded loudly and retried on resume — the transcode
  contract). Day-major staging is then assembled into one
  `financing_{YYYY-MM}.parquet` per month, read per (ticker, month) by the
  derivation with predicate pushdown.
- The staging pass performs ZERO network I/O of any kind.

## 5. Binding ROLES + registration (am-002 Condition 3)

Machine-readable registry: `src/optionsr/agents/research/column_roles.py`
(IN CODE, the `column_aliases.py` fail-closed precedent — a missing config
file must not silently re-open alpha eligibility). Enforcement, both layers:

1. `build_runnable_inventory` EXCLUDES columns whose role forbids standalone
   alpha (`control_filter`, `conditioner`, `diagnostic`) — the generator is
   never prompted with them as trigger candidates.
2. `validate_generated_proposal` rejects, substantively:
   - `role_forbids_standalone_alpha` — any proposal triggering on a
     control_filter / conditioner / diagnostic column (both the loop path
     and the quant `memo_submit` path funnel through this validator);
   - `experimental_family_cap` — a proposal on an `experimental` column
     whose alias-canonical key is already occupied in EITHER op direction
     (the ONE-family cap for `d_oi_net_1d`).
3. Unregistered (dataset, column) pairs default to alpha-eligible — the
   pre-am-002 status quo for the existing vocabulary. Completeness for the
   v2 columns is enforced by test
   (`tests/agents/research/test_column_roles.py`): every new §3 column MUST
   carry an explicit role; the `config/data_coverage.yaml`
   `datasets.iv_surface.v2_column_roles` mirror MUST match the code registry
   verbatim (drift fails CI, the CLAUDE.md/guild-YAML pattern).

Dedup/multiplicity: the new columns need NO alias entries (they exist in one
vocabulary only); `canonical_column_key` already keys them, so LOCK-035
family counts and the cemetery moratorium bind from trial one. The
rr25/skew sign-twin limitation is recorded in §3.11.

Two-track certification (`iv_rv_gap_30d`, and any bar-dependent column):
chain-only full-history vs bar-augmented 2016+ — certification runs on the
2016+ subpanel only, with the multiplicity penalty across both tracks
(am-002 A1.3 / Perplexity Q4). Recorded in
`config/data_coverage.yaml` `datasets.iv_surface.v2_notes`.

## 6. Pre-declared validation acceptance criteria (am-002 A3.1 — FAIL = STOP)

Declared HERE, before any v2 partition write. The post-merge validation run
(`scripts/ingest/derive_iv_surface_v2.py --validate-only`, and always
in-process before any publish) must pass EVERY criterion; any failure stops
the run with nothing published. Thresholds are criteria, not caveats.
Constants live in `iv_surface_v2_validation.py` (`V2_ACCEPTANCE`,
`V2_RATE_CRITERIA`, `V2_RATE_HARD_CEILINGS`, `V2_MIN_GOLDEN_N`) and are
pinned verbatim by test. The harness derives with the SAME
`use_smooth_vol_fallback` setting as the publish run it gates (the flag is
part of the estimator configuration; validating one config and publishing
another would be a bypass).

Golden identity checks (SPY + QQQ, derived locally over the golden window).
**n-floor (binding):** each golden check requires
n ≥ `V2_MIN_GOLDEN_N` = 100 joined finite rows — fewer means the identity
was never actually exercised, and a vacuous pass is a FAIL — except V2-B2
(own pin: n ≥ 50 joined days, fewer = FAIL) and the day-share checks
(V2-A4/E1/E2). V2-A2's n-floor binds whenever the validation window reaches
the bars era (end ≥ 2016-08-01); a hypothetical pre-bars-only window reports
n = 0 and V2-A4 binds instead.

| id | criterion | threshold |
|----|-----------|-----------|
| V2-A1 | `rr25_30d == −skew_30d` where both finite | max abs diff ≤ 1e-9 |
| V2-A2 | `iv_rv_gap_30d == atm_iv_30d − rv_21d` (harness recomputes rv from bars) | max abs diff ≤ 1e-9 |
| V2-A3 | `vol_of_vol_30d` == harness recompute from published `atm_iv_30d` | max abs diff ≤ 1e-9 |
| V2-A4 | `iv_rv_gap_30d` all-NaN before 2016-08-01 (bars two-track boundary) | violations = 0 |
| V2-B1 | `borrow_30d` scale guard: median |borrow_30d| over finite golden rows (n ≥ 100) | ≤ 0.25 (decimal) AND ≥ 1e-5 |
| V2-B2 | parity cross-check: median |borrow_30d − parity_residual_30d| on golden days where both finite (n ≥ 50, fewer = FAIL) | ≤ 0.05 |

**V2-B2 parity pin.** The harness computes the parity series ITSELF from
local inputs (`compute_parity_residual_30d`) whenever the financing staging
root is provided — the cross-check binds by default, never silently skipped.
Per day, at the nearest-30d expiry (dte ≥ 5, min |dte−30|, ties smaller,
among expiries with ≥ 1 qualifying pair): pairs are strike-matched call/put
rows with call Δ ∈ [0.35, 0.65], both bid/ask mids finite > 0, and
S − C_mid + P_mid > 0; per pair `y = −ln((S − C_mid + P_mid)/K)/(dte/365)`;
the day residual is `median(i_rate − div_rate − y)` — the parity-implied
borrow under the standard convention (ATM first-order:
S − C + P ≈ K·e^{−(r−q−b)T}, so b ≈ r − q − y; positive = borrow cost),
sign-matched to the §3.20 vendor pin. If the vendor's `residualRateData`
sign convention is opposite, V2-B2 fails loudly on the real run — that is
the pin doing its job; the fix is a dated addendum here BEFORE any partition
write, or a further amendment after.

Pooled internal-consistency rates (deterministic 25-ticker sample, the v1
`_consistency_sample` rule; each REPORTED at its stated rate, HARD-FAIL at
3× stated — the v1 convention — EXCEPT V2-C5, whose 3× would exceed 1.0 and
never bind: it carries an explicit hard ceiling of 0.60
(`V2_RATE_HARD_CEILINGS`) — kinks on > 60% of pooled name-days means the
1.5× ratio pin is detecting term-structure noise, not events):

| id | rate | stated | hard-fail |
|----|------|--------|-----------|
| V2-C1 | share of finite `vol_spread_30d` with |x| > 0.5 | 0.01 | 3× |
| V2-C2 | share of finite `smile_curv_30d` with |x| > 50 | 0.01 | 3× |
| V2-C3 | share of finite `net_gamma_oi` with |x| > 10 | 0.02 | 3× |
| V2-C4 | share of finite `d_oi_net_1d` with |x| > 5 | 0.01 | 3× |
| V2-C5 | share of rows with finite `implied_event_move` (kink-detection rate; events are episodic) | 0.35 | 0.60 (explicit) |
| V2-C6 | share of finite `implied_event_move` outside (0, 1) | 0.005 | 3× |
| V2-C7 | share of finite `event_kink_days` outside [1, 45] | 0 (hard: any violation fails) | any |
| V2-C8 | share of finite `rr25_30d` with |x| > 1.0 | 0.01 | 3× |

Structural warm-up/boundary checks (hard, violations = 0, pooled sample):

- V2-D1: `vol_of_vol_30d` NaN on every row with fewer than 15 prior+current
  finite `atm_iv_30d` observations for the ticker.
- V2-D2: `d_oi_net_1d` NaN on each ticker's first observation.
- V2-D3: `iv_pctile_1y` warm-up rule unchanged from v1 (NaN until 252
  trailing observations).

Coverage floors (guard silent input-mirror absence):

- V2-E1: over the golden tickers' validation window, the share of derivable
  trade dates carrying financing-derived signal (`borrow_30d` OR
  `smile_curv_30d` finite) ≥ 0.90. An operator running v2 without a local
  raw SMV mirror fails HERE, before anything publishes.
- V2-E2: over the golden tickers' derivable trade dates on/after 2016-08-01
  (when any exist in the window), the share carrying a finite `rv_21d` input
  ≥ 0.90 — an absent/unwired local bars mirror would otherwise leave
  `iv_rv_gap_30d` structurally all-NaN while every other criterion passes.

The v1 acceptance criteria (golden vendor-cores comparison + v1 consistency
rates) are NOT re-run for the v1 columns: the v1 estimators are unchanged
except the O-0b masking, whose effect is bounded by V2-F1:

- V2-F1: on the golden tickers, share of trade dates whose v2 `atm_iv_30d`
  differs from a v1-estimator recompute (unmasked) by > 0.005 ≤ 0.02 —
  masking the sentinel may only move thin-chain days, never the liquid core.
  Pin: NaN-vs-finite counts as moved; NaN-vs-NaN does not
  (`scripts/ingest/derive_iv_surface_v2.py` `MASKING_DRIFT_TOLERANCE`;
  the driver binds this recompute — the harness seam is `masking_drift_fn`).

## 7. What this item does NOT do

No derivation/staging/validation JOB is run against real data in this PR —
code + spec + hermetic tests only. The post-merge order is: (1) operator
provisions the local raw SMV mirror; (2) `--validate-only` run (§6 gate);
(3) publish run with `--derivation-version 3` under the §1 budget ceilings;
(4) coverage stamps + evidence PR per the C-4 convention.
