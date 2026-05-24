# LOCK-020 · S-SKEW Indicator

Date: 2026-05-24
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-010 (memo-internal numbering)
Pre-cleared by: ORATS_AUDIT_2026-05-24 (PR #73)
Methodology basis: 25Δ−75Δ IV skew (Bates 1991; Cremers & Weinbaum 2010) on ORATS /hist/summaries
Branch: lock-020-s-skew-indicator

> Numbering note: memo §LOCK-010 lands at repo LOCK-020 per the Board-approved
> renumber table (`optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2,
> D1). Repo's existing LOCK-010 covers an orthogonal topic; no substantive
> collision. Pattern continues from LOCK-016 (memo §LOCK-012), LOCK-017 (memo
> §LOCK-014), LOCK-018 (memo §LOCK-015), LOCK-019 (memo §LOCK-013).

## §1 Scope

Ratify the 25Δ IV-skew indicator (S-SKEW sleeve, memo §LOCK-010):

| Output | Definition | Source columns |
|---|---|---|
| `skew_25d_spread` | `dlt25Iv30d − dlt75Iv30d` | summaries |
| `skew_zscore` | rolling z-score of `skew_25d_spread` over `zscore_window` bars (`ddof=0`) | derived |

Defaults: `zscore_window=60`, `min_periods=20`.

## §2 Renumber note

See block at top of file.

## §3 Spec reconciliation (audit-cleared — no Phase 1 needed)

Per `ORATS_AUDIT_2026-05-24` §4 (PR #73), three deviations from memo wording
are resolved without rework in this PR:

1. **Endpoint:** memo `hist-eod-summaries` ≡ repo `hist/summaries` (notation
   only). Confirmed by audit §3 endpoint coverage table; the persisted
   parquet is `hist/summaries` with primary key `(trade_date, ticker)`.

2. **Ex-earnings overlay:** memo specifies `exErnDlt25Iv30d` /
   `exErnDlt75Iv30d`. Audit §4 confirms these are **PHANTOM** — zero hits
   across `src/`, `scripts/`, `config/`; no ORATS endpoint this repo touches
   emits ex-earnings-overlaid skew. LOCK-020 adopts the non-overlay
   `dlt25Iv30d` / `dlt75Iv30d` columns (PR-Q.4-fix vintage; decimal units;
   live-probe SPY 2024-07-15 values `0.10485` / `0.12285`). Earnings-window
   masking is **deferred** to a follow-up LOCK if Strategy 001 / Strategy
   004 CPCV backtests show contamination; until then, MarketState v1.1.0
   earnings-blackout windows mask at the strategy-card level.

3. **Sign convention:** memo writes `75Δ − 25Δ`; PR-Q.4-fix already
   ratified `25Δ − 75Δ` as the live volspread formula
   (`src/optionsr/ingest/orats/pullers.py:393-411`). LOCK-020 follows the
   repo's sign to preserve bit-comparability with the live trading path.
   Magnitudes identical; the flipped sign is documented here and in the
   indicator module docstring.

## §4 Indicator contract

- **Module:** `src/optionsr/indicators/s_skew.py`
- **Class:** `SSkewIndicator(Indicator)` (extends `_base.Indicator` ABC).
- **Output:** `IndicatorResult(name="s_skew", values=<skew_25d_spread
  Series>, metadata={"skew_25d_spread": Series, "skew_zscore": Series},
  params={"zscore_window": int, "min_periods": int})`. Both outputs are
  exposed in `metadata` for parity with `ts_vrp.py` (LOCK-019).
- **Required inputs:** `dlt25Iv30d`, `dlt75Iv30d` (summaries, camelCase
  preserved per ORATS schema bible). Exposed as
  `SSkewIndicator.REQUIRED_COLUMNS` (frozenset). Missing column →
  `KeyError` with the missing name(s) in the message.
- **NaN handling:** difference (not ratio) — no divide-by-zero risk. NaN
  in either input propagates to that row's spread.
- **Z-score:** `(spread - rolling.mean()) / rolling.std(ddof=0)` — matches
  sklearn StandardScaler convention. Same window/min_periods semantics
  as LOCK-019 `vrp_adj_zscore`.
- **Input mutation:** none (verified by `test_input_dataframe_not_mutated`).

## §5 Strategy dependencies unblocked

| Strategy | Rank | Capacity | Feature consumed |
|---|---|---|---|
| Strategy 001 (B3-CapRev-4Stack) | #1 | $0.5M | `skew_zscore` (L1 or L4 — confirm at sleeve wiring) |
| Strategy 004 (DISP-ShortCorr-4Stack) | #10 | (tbd) | `skew_zscore` (L4 — confirm at sleeve wiring) |

Both strategies are eligible for confluence-grade promotion (LOCK-018)
once their pipelines run on `skew_zscore` and pass the four-metric ship
rule.

## §6 Citation

- Research_Memo_v2.0 Part 5 §LOCK-010 (S-SKEW, confidence 4/5, Tier 2)
- Bates (1991), "The Crash of '87: Was It Expected? The Evidence from
  Options Markets," *J. Finance* — risk-neutral skew interpretation.
- Cremers & Weinbaum (2010), "Deviations from Put-Call Parity and Stock
  Return Predictability," *JFQA* — predictive content of the 25Δ skew.
- `optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md` §4 — schema
  reconciliation; `exErnDlt*` PHANTOM ruling.
- PR-Q.4-fix (`src/optionsr/ingest/orats/pullers.py:393-411`) — ingest
  persistence + sign convention.

## §7 Tests

`tests/indicators/test_s_skew.py` — 16 cases:

1. Smoke: returns `IndicatorResult` with both series in metadata.
2. `skew_25d_spread` hand-computed correctness.
3. `skew_zscore` hand-computed correctness (window=5, min_periods=3).
4. Sign: `dlt25 > dlt75` → positive spread.
5. Sign: `dlt75 > dlt25` → negative spread.
6. NaN propagation from either input.
7. Missing `dlt25Iv30d` raises `KeyError` with column name.
8. Missing `dlt75Iv30d` raises `KeyError` with column name.
9. Missing both lists both column names in the error.
10. Empty DataFrame → empty Series outputs, no exception.
11. `min_periods` not satisfied → leading NaNs in z-score.
12. Custom `zscore_window` respected.
13. Output series names: `skew_25d_spread`, `skew_zscore`.
14. Indicator `name` attribute = `"s_skew"`.
15. PR-Q.4-fix probe parity: `dlt25Iv30d=0.10485`, `dlt75Iv30d=0.12285`
    → `skew_25d_spread ≈ -0.018`.
16. Input DataFrame is not mutated.

All 16 pass under `.venv/bin/python -m pytest tests/indicators/
test_s_skew.py`. Full `tests/indicators/` suite remains green
(134 pass + 7 skip).

**Schema drift is covered by the universal gate**
`tests/test_orats_schema_drift.py` (PR #73) — no per-LOCK drift test
needed. The universal gate fails CI if `REQUIRED_COLUMNS` ever diverges
from the persisted parquet schema bible.

## §8 Deferred follow-ups (separate LOCK PRs)

- **Ex-earnings-window mask** (memo's `exErn*` intent) — separate LOCK if
  Strategy 001 / Strategy 004 CPCV shows earnings-day contamination of
  `skew_zscore`. Until then, MarketState v1.1.0 earnings-blackout
  windows mask at the strategy-card level.
- **XLC cold-start** (pre-2018-06): handled upstream by parquet absence;
  indicator's NaN-propagation suffices.

## §9 Cross-LOCK references

- LOCK-016 (visual-only demotion ban) — S-SKEW outputs are quantitative
  and pass the `register_feature` linter trivially.
- LOCK-017 (≤5-feature primary-model cap) — `skew_zscore` counts as one
  feature slot; `skew_25d_spread` is an auxiliary not used directly.
- LOCK-018 (confluence-grade promotion gate) — Strategy 001 / 004 must
  clear all four ship-rule metrics on CPCV before promotion.
- LOCK-019 (TS-VRP indicator) — sibling indicator under the same memo
  Part-5 reconciliation; same `IndicatorResult.metadata`-shape contract.
- ORATS_AUDIT_2026-05-24 (PR #73) — schema bible source-of-truth for
  `REQUIRED_COLUMNS`; universal drift gate replaces per-LOCK drift tests.

## §10 Sign-off

- Auditor: Charles Lyding
- Tester:  Lead-Platform (`pytest tests/indicators/test_s_skew.py` — 16/16;
  universal drift gate green)
- Risk:    Charles Lyding

— end LOCK-020 —
