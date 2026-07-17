# LOCK-048 amendment 002 — derived feature expansion + free-source mirrors (evidence-reconciled, v2)

**Status:** RATIFIED — operator direction in-session, 2026-07-16 (hand-commit
executed on the operator's explicit direction: moved from `_staging/`, status
line updated from the staged DRAFT v2 header, manifest hash appended in the
same commit — the LOCK-030 am-001 precedent).

**Amends:** LOCK-048 (RATIFIED 2026-07-10) and LOCK-048 amendment 001
(RATIFIED 2026-07-11). Additive.

**v2 note.** v1 (earlier today) staged ten columns from the operator's approval
of the two zero-cost data tiers. v2 reconciles that set against BOTH external
research tracks the operator commissioned and ran the same day —
`optionsr_logs/DATA_EDGE_DECISION_claude_consensus_2026-07-16.md` (Rev 3, with
itemized self-corrections) and `optionsr_logs/Data-Sufficiency Audit
Systematic EOD Options Platform.md` (Perplexity/Wiley) — plus one repo fact
the tracks could not know: the raw SMV strikes zips we already mirror carry
vendor `iRate`, `divRate`, `residualRateData`, and `smoothSmvVol` on every row
2007→2026 (`strikes_transcode.py:93-101`), untranscoded. Where the two tracks
disagree, the conflict is recorded, not silently resolved.

---

## Decision A1 — `iv_surface` v2 columns (chain-derived; per ticker, trade_date; decimals)

Versioned re-derivation with a manifest version bump (R3′). Estimator formulas
are the C-0-style pin; changes after first partition write need a further
amendment. Each column carries a declared ROLE — `alpha_candidate`,
`control_filter`, `conditioner`, or `experimental` — recorded in the coverage
registry; controls/conditioners never consume a standalone alpha trial.

1. `rr25_30d` — 25Δ risk reversal at ~30d const maturity (delta-space
   interpolation to ±0.25Δ, sqrt-time to 30d). ROLE alpha_candidate.
   NOTE (both tracks): must be orthogonalized against structural skew
   (business cyclicality/default-risk loadings, Wu & Zhu MS 2023) before a
   directional claim; the Bali–Murray option-side sign governs.
2. `smile_curv_30d` — quadratic IV-vs-log-moneyness coefficient, |Δ|∈[0.10,0.90]
   at nearest-30d expiry (min 5 strikes). ROLE conditioner (concave-IV
   event-risk gate, Alexiou et al. RevFin 2025). ABSORBS the v1 `bf25_30d`
   column (butterfly merged per both tracks — same object, one trial).
3. `iv_rv_gap_30d` — `atm_iv_30d − rv_21d` (annualized close-to-close, bars
   lake, min_periods=15). ROLE alpha_candidate with BINDING caveat: bars begin
   2016-07, so this family certifies on the 2016+ subpanel only — two-track
   certification (chain-only full-history vs bar-augmented 2016+) with the
   multiplicity penalty across both (Perplexity Q4). Both tracks demand it be
   TESTED at real fills, not assumed (Goyal–Saretto straddle survives full
   quoted spread; the delta-hedged version does not).
4. `vol_of_vol_30d` — NEW in v2: trailing-21d standard deviation of
   `atm_iv_30d`. ROLE alpha_candidate (Cao et al.; orthogonal mechanism to
   level/slope). Trivial from v1 columns.
5. `vol_spread_30d` — call−put IV spread (OI-weighted, strike-matched,
   |Δ|∈[0.20,0.80], nearest-30d). ROLE DEMOTED in v2 to control_filter: both
   tracks find it spanned by the borrow-fee factor and decayed
   (Cremers–Weinbaum sample ends 2005; MPP spanning).
6. `net_gamma_oi` — OI-based net dealer-gamma proxy (Σ gamma·OI·100·S²·0.01·sign,
   normalized by trailing-21d mean dollar volume). ROLE conditioner only —
   documented effect (~SR 0.5–0.8) sits below the programme's minimum
   detectable effect; never a standalone alpha trial (Consensus D2 #8).
7. `d_oi_net_1d` — day-over-day (call OI − put OI) normalized by trailing-21d
   mean total OI. ROLE experimental, capped budget. RECORDED CONFLICT: the
   Consensus track DROPS ΔOI (literature silent standalone); the Perplexity
   track keeps market-sidedness as the one on-horizon (3–21d) family
   orthogonal to the borrow cluster (Kehrle–Puhan; thin peer review). Kept
   experimental with an explicit cap of ONE pre-registered campaign family.
8. `implied_event_move` + `event_kink_days` — event-uncertainty MAGNITUDE from
   adjacent-expiry forward variance (Dubinsky et al. RFS 2019 estimator class;
   ratio pin 1.5×). v2 REFRAME: the literature is SILENT on chain-only event
   DATE inference (Consensus Rev-2 retraction #4) — `event_kink_days` is a
   descriptive/diagnostic column; realized event dates come from the A2
   8-K mirror; magnitude is the signal. ROLE conditioner/alpha_candidate
   (magnitude only).
9. `borrow_30d` — UPGRADED in v2: derived from the VENDOR financing fields
   already present in every raw SMV strikes row (`iRate`, `divRate`,
   `residualRateData`, 2007→2026) — interpolated to 30d constant maturity —
   rather than our own parity computation (which becomes the cross-check).
   ROLE control_filter (exclusion): both tracks concur the fee is not
   harvestable net (MPP JF 2023/JFE 2025) but is the correct EXCLUSION filter
   so fee-driven pseudo-signal cannot contaminate other families; drop/flag
   high-fee name-dates. The wedge (implied − actual) is measured ≈0 on
   average and needs borrow access we don't have.
10. DROPPED from v1: `os_ratio`/`os_ratio_5d` (both tracks: spanned —
    "mostly a characteristic effect" of idio-vol + short-sale costs; no
    standalone budget), `bf25_30d` (merged into #2).

**Derivation implementation notes (binding):** the v2 job may read the raw SMV
CSVs directly from the local mirror for the vendor financing fields and (as a
pinned OPTION, disclosed in the manifest) use `smoothSmvVol` for ATM/skew
estimation where bid/ask IVs are degenerate — provenance recorded per column;
existing transcoded strikes partitions are NEVER rewritten (R3 byte-stability);
all new material lands in the versioned derived dataset only.

## Decision A1b — `underlying_features` (bars-derived; per ticker, trade_date)

New derived dataset (bars lake substrate, 2016-07+; same rails, own coverage
manifest). Both tracks independently flagged that the strongest
evidence-per-trial candidate was missing from our vocabulary entirely:

1. `idio_vol_21d` — idiosyncratic volatility: std of daily residuals from a
   trailing-252d one-factor regression vs SPY (min_periods=126). ROLE
   alpha_candidate — the Consensus track's ANCHOR (#1, Cao & Han JFE 2013:
   monotonic, structural dealer-cost mechanism, 216 cites).
2. `correl_spy_252d` — trailing-252d return correlation vs SPY. ROLE
   programme input (σ_trial/ρ measurement; universe selection lever toward
   idiosyncratic names) + conditioner.
3. `ret_21d` + `dollar_vol_pctile_21d` — inputs for turnover-conditioned
   short-horizon momentum (Medhat–Schmeling RFS 2021 — strongest in exactly
   our liquid universe; China replication failure recorded). TRUE turnover
   needs shares outstanding → arrives with the A2 security master; until
   then dollar-volume percentile is the disclosed proxy. ROLE alpha_candidate
   (one family).

## Decision A2 — free-source mirror set (operator-run ingestion, bucket-only consumption)

As v1 (FRED market-observed series; CBOE VIX/VIX3M/VVIX/SKEW; FINRA short
interest + Reg SHO daily + ATS/TRF; EDGAR Form 4 + 13F), PLUS two v2
additions, with the R9′ publication-time rail binding on all of them
(every row carries `(event_date, published_at)`; features join only on
`published_at ≤ t`; reader-enforced):

5. **SEC EDGAR 8-K Item 2.02 earnings-results index** — realized earnings
   announcement dates + filing timestamps, Aug 2004 → present, monthly bulk
   ZIPs, survivorship-free. THIS SOLVES HISTORICAL EVENT TIMING FOR THE WHOLE
   PANEL AT $0 (both tracks concur: paying for historical dates is money set
   on fire). A forward-looking calendar matters only at paper/live and is
   deferred to that phase (cheap Zacks-class product, or ORATS/WSH fields if
   ever entitled).
6. **Security master** — EDGAR `company_tickers.json` + SIC classification +
   shares outstanding (dei:EntityCommonStockSharesOutstanding from company
   facts), snapshotted point-in-time per mirror run. Enables sector maps for
   cross-sectional neutralization and true share turnover. (Massive reference
   endpoints MAY carry a richer master — operator entitlement check optional;
   the EDGAR path suffices and is free.)

## Decision A3 — validation + programme-level actions (pre-declared)

1. Per-column validation as v1 (acceptance criteria declared BEFORE the run;
   NaN boundaries into `config/data_coverage.yaml`; alias/dedup registration
   so LOCK-035 multiplicity binds from trial one), extended to
   `underlying_features` and the mirrors (row-count/coverage/PIT checks).
2. **σ_trial measurement** (Consensus D0 — "the single number that decides
   viability"): compute the cross-trial dispersion of estimated Sharpes from
   the existing activity-ledger per-trial metrics and re-estimate as trials
   accumulate; published in the evidence file. (~0.23 → programme viable at
   N≈100–150 clustered trials on the 19y panel; ~0.5 → the bar is
   unreachable and the Board must know.)
3. **Payoff-structure transport validation** (both tracks' top unaddressed
   risk): the D1 evidence base is delta-hedged/straddle returns; we trade
   defined-risk verticals/condors, for which the literature has NO net-of-cost
   existence proof. One pre-registered validation campaign: reproduce a
   delta-hedged result (Cao–Han idio-vol) and re-run it as a vertical. If the
   effect does not survive the payoff transport, that is Board-visible
   evidence bearing on every family here.
4. **Panel-length primacy** recorded as doctrine input: at N≈100 trials the
   DSR bar needs ~18 of the 19 available years — window derivation and any
   subsetting must treat panel length as the scarce resource (favors CPCV-class
   reuse over walk-forward when the ML path activates).
5. RECORDED FOR A FUTURE AMENDMENT (not authorized here): a CAPPED
   fundamentals family (EDGAR XBRL). The tracks conflict — Perplexity ranks
   it the single highest cost-net addition (CHTZ RFS 2022: 9/10 sorts survive
   full quoted spread); Consensus skips it as a ~30-characteristic
   multiplicity sink. Resolution when proposed: a ≤3-characteristic
   pre-registered subset, one family.

## Conditions

1. No gate constants, book rosters, or `liquid_priced` thresholds change; no
   arming (GATE 4) or paper/live (LOCK-029) authority granted or implied.
2. Budget ceilings: derivation against LOCAL mirrors (zero vendor S3 GETs);
   publish PUTs + mirrors ceiling 100k S3 requests / 10 GB up; overrun →
   HALT + operator re-confirmation.
3. Column ROLES are binding: control_filter/conditioner columns never consume
   standalone alpha trials; the `d_oi_net_1d` experimental family is capped at
   one pre-registered campaign. Every alpha trial increments the ledgers as
   usual; LOCK-035 family counts bind.
4. Any further column addition, role change, or formula change requires a
   further amendment.

## Signatures

- Operator: Charles Lyding — RATIFIED by in-session direction, 2026-07-16
- Drafted by: build session 2026-07-16 (Claude, D55 seam), staged only;
  v2 reconciled against the two operator-commissioned external tracks.
