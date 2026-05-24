# LOCK-022 · DISP Indicator

Date: 2026-05-24
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-009 (Tier 3, confidence 2/5)
Pre-cleared by: ORATS_AUDIT_2026-05-24 (PR #73)
Methodology basis: Driessen, Maenhout, Vilkov (2009) — correlation-risk pricing in equity options
Branch: lock-022-disp-indicator

> Numbering note: memo §LOCK-009 lands at repo LOCK-022 per the Board-
> approved renumber table (`optionsr_logs/handoffs/
> PHASE9_reconciliation_memo.md` §2, D1). Repo's existing `LOCK-009.md` /
> `LOCK-009-v2.md` cover the universe-pin decision (orthogonal topic; no
> substantive collision). Pattern continues from LOCK-016/017/018/019/020.
>
> Housekeeping note (reconciliation memo §6.2): the parallel `LOCK-009.md`
> / `LOCK-009-v2.md` files in `optionsr_logs/decisions/` are NOT touched
> by this PR — separate housekeeping commit.

## §1 Scope

Ratify the cross-sectional sector-ETF dispersion indicator (DISP sleeve,
memo §LOCK-009):

| Output | Definition |
|---|---|
| `disp_raw` | cross-sectional std-dev of constituent `atm_iv_30d` at each `trade_date` |
| `disp_zscore` | rolling z-score of `disp_raw` over `zscore_window` (default 60, `ddof=0`) |
| `disp_pctile` | rolling 252d percentile rank of `disp_raw` (0..1) |

## §2 Renumber note

See block at top of file.

## §3 Three blocker resolutions (Board-approved)

The memo §LOCK-009 was confidence 2/5 with three blockers. All resolved
in this PR:

1. **Citation flip.** Anchor flipped to Driessen, Maenhout, Vilkov
   (2009), "The Price of Correlation Risk: Evidence from Equity
   Options," *Journal of Finance* 64(3): 1377–1406. The Bawa Substack
   originally cited by the memo is demoted to a practitioner reference
   in §8.

2. **Scope decision: sector-ETF dispersion (NOT SPX top-30).** The
   memo's actual intent per Deep Dive 3C is top-30 SPX single-name
   dispersion. That requires hydration of 30 component tickers, which
   is out of scope for the "ok option b" pilot universe (tier 1+2+3 =
   23 ETFs). Strategy 004 (the only consumer) is already HOLD-2027 per
   the reconciliation memo — pilot-universe ETF dispersion is a known
   degraded proxy, not the design intent. LOCK-022 ratifies the
   sector-ETF variant as the buildable form with the current universe.
   SPX top-30 dispersion is documented as a deferred follow-up LOCK
   pending Phase 9 v2 universe hydration (~143 tickers per
   `PHASE9_reconciliation_memo.md` §6.2). Same "non-overlay with
   deferred follow-up" pattern as LOCK-020.

3. **Ordering dependency on LOCK-010 (S-SKEW):** satisfied — LOCK-020
   merged 2026-05-24 (PR #74).

## §4 Indicator contract

- **Module:** `src/optionsr/indicators/disp.py`
- **Class:** `DISPIndicator(Indicator)` (extends `_base.Indicator` ABC).
- **Output:** `IndicatorResult(name="disp", values=<disp_raw Series>,
  metadata={"disp_raw": Series, "disp_zscore": Series, "disp_pctile":
  Series}, params={...})`. Same `metadata`-shape contract as LOCK-019 /
  LOCK-020.
- **Required inputs:** `atm_iv_30d` (cores, decimal). Exposed as
  `DISPIndicator.REQUIRED_COLUMNS = frozenset({"atm_iv_30d"})`. Missing
  column → `KeyError` with the missing name.
- **Input shape:** panel DataFrame indexed by `(trade_date, ticker)` OR
  a flat DataFrame with both as columns; the indicator promotes the flat
  form to a MultiIndex internally via `_normalize_panel`. Bad shape
  (neither) → `ValueError`. **First panel-shaped indicator in the
  codebase** — sets the convention for future cross-sectional indicators.
- **Cross-section guard:** `min_constituents=5` floor masks dates with
  fewer non-NaN tickers to NaN; protects against partial-data dates.
  With 23 ETFs in the pilot this rarely triggers.
- **Z-score / percentile windows:** defaults `zscore_window=60`,
  `pctile_window=252`, `min_periods_z=20`, `min_periods_p=60`. `ddof=0`
  matches sklearn StandardScaler convention (consistent with LOCK-019
  and LOCK-020).
- **Input mutation:** none — `_normalize_panel` returns a sorted copy via
  `set_index().sort_index()`.

## §5 Strategy dependencies

| Strategy | Rank | Capacity | Status | Feature consumed |
|---|---|---|---|---|
| Strategy 004 (DISP-ShortCorr-4Stack) | #10 | (tbd) | **HOLD-2027** | `disp_zscore` / `disp_pctile` |

Strategy 004 remains HOLD-2027 per the reconciliation memo regardless of
this LOCK's status — the pilot-universe ETF dispersion is a known
degraded proxy for the memo's SPX top-30 intent. LOCK-022 unblocks the
indicator code, not the strategy timeline. Universe hydration is the
gate.

## §6 Deferred follow-ups & operational risk

- **SPX top-30 single-name dispersion:** follow-up LOCK pending Phase 9
  v2 universe hydration (~143 tickers per `PHASE9_reconciliation_memo.md`
  §6.2). The sector-ETF variant ratified here is the buildable form;
  the SPX variant is the memo's design intent.
- **CRP-collapse operational risk.** The memo notes that the CRP < 3pt
  revoke trigger fires in ~15–25% of rolling 252d windows. This is an
  **operational risk** (not a tail event). The revoke trigger lives in
  Strategy 004's strategy card, not this indicator — no code change
  here. Documented for situational awareness.
- **Vectorized percentile.** Current implementation uses `rolling.apply`
  with a lambda for the percentile rank. Acceptable for daily data over
  252d windows on a 23-ETF panel; if profiling later shows it hot, swap
  to a rank-based vectorized form. Out of scope for this PR.

## §7 Tests

`tests/indicators/test_disp.py` — 16 cases:

1. Smoke: returns `IndicatorResult` with all three series in metadata.
2. `disp_raw` hand-computed cross-sectional std (`std(ddof=0)` of 5
   evenly-spaced values).
3. `disp_zscore` hand-computed (window=5, min_periods=3) on a widening
   cross-section.
4. `disp_pctile` hand-computed: strictly-rising disp_raw → last
   percentile rank == 1.0.
5. `constituents=` filter matches hand-filtered panel std.
6. `constituents=` filter drops unknown tickers silently (no error).
7. `min_constituents` floor → date below floor returns NaN.
8. Missing `atm_iv_30d` raises `KeyError` with column name.
9. Flat DataFrame with `trade_date`/`ticker` columns → auto-promoted to
   MultiIndex.
10. MultiIndex input accepted as-is.
11. Bad input shape (neither) → `ValueError`.
12. Empty DataFrame → empty Series outputs.
13. NaN in one ticker counted as missing (not zero) — date masked if
    below floor.
14. All-constant cross-section → `disp_raw == 0`.
15. Single-ticker date (post-constituent filter) → NaN (below floor).
16. `name` attribute is `"disp"`; output series names match dataclass
    fields.

All 16 pass under `.venv/bin/python -m pytest tests/indicators/
test_disp.py`. Full `tests/indicators/` suite remains green; universal
`tests/test_orats_schema_drift.py` 3/3 still green.

**Schema drift is covered by the universal gate** — no per-LOCK drift
test, consistent with LOCK-020.

## §8 Memo provenance & citations

- Research_Memo_v2.0 Part 5 §LOCK-009 (Tier 3, confidence 2/5)
- `optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2 (D1 renumber),
  §6.2 (universe hydration scope)
- `optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md` (PR #73)
- **Anchor citation:** Driessen, M., Maenhout, P. J., & Vilkov, G. (2009),
  "The Price of Correlation Risk: Evidence from Equity Options,"
  *Journal of Finance* 64(3): 1377–1406.
- **Practitioner reference (demoted per Board):** Bawa, Substack — memo
  §LOCK-009 original anchor.

## §9 Cross-LOCK references

- LOCK-016 (visual-only demotion ban) — DISP outputs are quantitative
  and pass `register_feature` trivially.
- LOCK-017 (≤5-feature primary-model cap) — `disp_zscore` or
  `disp_pctile` counts as one slot.
- LOCK-018 (confluence-grade promotion gate) — Strategy 004 must clear
  all four ship-rule metrics on CPCV before any promotion (currently
  HOLD-2027 regardless).
- LOCK-019 (TS-VRP) + LOCK-020 (S-SKEW) — sibling indicators under the
  same Part-5 memo reconciliation; same `metadata`-shape contract.
- ORATS_AUDIT_2026-05-24 (PR #73) — schema bible source-of-truth for
  `REQUIRED_COLUMNS`; universal drift gate.

## §10 Sign-off

- Auditor: Charles Lyding
- Tester:  Lead-Platform (`pytest tests/indicators/test_disp.py` — 16/16;
  universal drift gate green; full `tests/indicators/` green)
- Risk:    Charles Lyding (Strategy 004 HOLD-2027 preserved; CRP-collapse
  operational risk noted in §6)

— end LOCK-022 —
