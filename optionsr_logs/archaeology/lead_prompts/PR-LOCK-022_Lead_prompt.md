# PR-LOCK-022 — DISP Indicator (memo §LOCK-009 ratification)

**Branch:** `lock-022-disp-indicator`
**Source:** `Research_Memo_v2.0 Part 5 §LOCK-009` (DISP sleeve — Tier 3)
**Repo slot:** LOCK-022 (renumbered per Board-approved table — memo §LOCK-009 → repo LOCK-022)
**Pre-cleared by:** PR #73 (`ORATS_AUDIT_2026-05-24`) — schema bible, drift gate
**Capacity unlocked:** Strategy 004 (#10, HOLD-2027 status preserved — see §3 below)
**Memo confidence:** 2/5 — three blockers documented; this PR resolves all three

## Standing rules (do NOT violate)
- NO `Co-Authored-By: Claude` trailer
- NO `🤖 Generated with Claude Code` line
- Leave ~50-file pre-existing formatter drift alone — do NOT run repo-wide ruff/black
- Use `.venv/bin/python` for all Python invocations (3.12.12)
- Use `gh pr create` via shell — NOT the MCP GitHub tool
- ORATS for options data; never Polygon / ThetaData
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- Do NOT merge — open the PR only, wait for explicit approval

## Start
```bash
git checkout main && git pull
git checkout -b lock-022-disp-indicator
```

---

## Pre-flight resolutions (Board-approved, do NOT re-litigate)

The memo flagged three §LOCK-009 blockers. All three are resolved by Board
decisions documented in `PHASE9_reconciliation_memo.md` and this prompt:

**Blocker 1 — Citation flip.** Memo cited a Bawa Substack as anchor.
Replace with Driessen-Maenhout-Vilkov 2009 ("The Price of Correlation
Risk: Evidence from Equity Options", *Journal of Finance* 64(3):
1377–1406) as the anchor. Bawa Substack demoted to practitioner reference
in §8 evidence section.

**Blocker 2 — Scope decision: sector-ETF dispersion (NOT SPX top-30).**
- Memo's actual intent per Deep Dive 3C is top-30 SPX single-name
  dispersion. That requires hydration of 30 component tickers, which is
  out of scope for the "ok option b" pilot universe (tier 1+2+3 = 23
  ETFs).
- Strategy 004 (the only consumer) is already HOLD-2027 per the
  reconciliation memo — pilot-universe ETF dispersion is a known
  degraded proxy, not the design intent.
- **LOCK-022 ratifies sector-ETF dispersion** as the buildable variant
  with the current universe. SPX top-30 dispersion is flagged as a
  deferred follow-up LOCK once Phase 9 v2 universe hydration completes
  (~143 tickers per memo §6.2).
- This is analogous to LOCK-020's "non-overlay variant with deferred
  follow-up" pattern — ship what's buildable, document what's deferred.

**Blocker 3 — Ordering dependency on LOCK-010 (S-SKEW).** Already merged
(PR #74, LOCK-020). No remaining dependency.

**CRP-collapse risk acknowledgment.** Memo notes CRP < 3pt revoke trigger
fires in ~15–25% of rolling 252d windows. Document in `LOCK-022.md §6` as
operational risk (not tail event). No code change — Strategy 004's
revoke trigger lives in the strategy card, not the indicator.

---

## Phase 1 — Files to create

### 1.1 `src/optionsr/indicators/disp.py`

Compute sector-ETF dispersion: the cross-sectional spread of per-ticker
30-day implied vol across the universe of sector ETFs, normalized into a
rolling percentile or z-score for signal use.

Follow `src/optionsr/indicators/_base.py` `Indicator` ABC pattern. This
indicator differs from S-SKEW/TS-VRP in that it takes a MULTI-TICKER DataFrame
(panel-shaped: `(trade_date, ticker)` index) rather than a single time
series. Document this in the docstring.

```python
from __future__ import annotations
from dataclasses import dataclass
import pandas as pd
import numpy as np
from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class DISPValues:
    """DISP indicator outputs (memo §LOCK-009).

    disp_raw:     cross-sectional std-dev of constituent atm_iv_30d at each
                  trade_date (annualized vol units, decimal).
    disp_zscore:  rolling z-score of disp_raw over `zscore_window` trade days.
    disp_pctile:  rolling 252d percentile rank of disp_raw (0..1).
    """
    disp_raw: pd.Series
    disp_zscore: pd.Series
    disp_pctile: pd.Series


class DISPIndicator(Indicator):
    """Sector-ETF dispersion indicator (memo §LOCK-009, repo LOCK-022).

    Computes cross-sectional vol dispersion across a fixed constituent
    universe. At each trade_date t:
        disp_raw(t)  = std-dev_{i ∈ constituents}( atm_iv_30d(t, i) )

    Where the std-dev is taken over the cross-section of constituent
    tickers (not over time). Output is then standardized via rolling
    z-score and percentile-rank for signal use.

    SCOPE (LOCK-022 §3, blocker 2 resolution): sector-ETF dispersion only.
    SPX top-30 single-name dispersion is a deferred follow-up LOCK
    pending Phase 9 v2 universe hydration.

    INPUT SHAPE: panel DataFrame indexed by (trade_date, ticker) with
    column `atm_iv_30d`. The indicator filters to `constituents` if
    provided, otherwise uses all tickers present at each date.

    Citation: Driessen, Maenhout, Vilkov (2009), "The Price of Correlation
    Risk: Evidence from Equity Options", J. of Finance 64(3): 1377–1406.
    Sector-ETF specialization follows the practitioner literature; full
    citation chain in LOCK-022.md §8.
    """

    name = "disp"

    # Persisted column per tests/data/orats_schema.md (PR #73)
    REQUIRED_COLUMNS = frozenset({"atm_iv_30d"})

    def __init__(
        self,
        constituents: list[str] | None = None,
        zscore_window: int = 60,
        pctile_window: int = 252,
        min_constituents: int = 5,
        min_periods_z: int = 20,
        min_periods_p: int = 60,
    ):
        self.constituents = (
            tuple(sorted(constituents)) if constituents else None
        )
        self.zscore_window = zscore_window
        self.pctile_window = pctile_window
        self.min_constituents = min_constituents
        self.min_periods_z = min_periods_z
        self.min_periods_p = min_periods_p

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise KeyError(
                f"DISPIndicator missing required columns: {sorted(missing)}"
            )

        # Ensure (trade_date, ticker) index — accept either MultiIndex or
        # flat with both as columns.
        panel = self._normalize_panel(df)

        if self.constituents:
            panel = panel[
                panel.index.get_level_values("ticker").isin(self.constituents)
            ]

        disp_raw = self._cross_sectional_std(panel)
        disp_zscore = self._rolling_zscore(disp_raw)
        disp_pctile = self._rolling_pctile(disp_raw)

        return IndicatorResult(
            name=self.name,
            values=DISPValues(
                disp_raw=disp_raw,
                disp_zscore=disp_zscore,
                disp_pctile=disp_pctile,
            ),
        )

    @staticmethod
    def _normalize_panel(df: pd.DataFrame) -> pd.DataFrame:
        if isinstance(df.index, pd.MultiIndex) and set(df.index.names) >= {
            "trade_date", "ticker"
        }:
            return df
        if {"trade_date", "ticker"}.issubset(df.columns):
            return df.set_index(["trade_date", "ticker"]).sort_index()
        raise ValueError(
            "DISPIndicator requires either a (trade_date, ticker) MultiIndex "
            "or both 'trade_date' and 'ticker' as columns."
        )

    def _cross_sectional_std(self, panel: pd.DataFrame) -> pd.Series:
        """At each trade_date, std-dev of atm_iv_30d across tickers.

        Drops dates with fewer than `min_constituents` non-NaN tickers
        (NaN → output NaN at that date).
        """
        grouped = panel["atm_iv_30d"].groupby(level="trade_date")
        counts = grouped.count()
        std = grouped.std(ddof=0)
        std = std.where(counts >= self.min_constituents)
        return std.rename("disp_raw")

    def _rolling_zscore(self, s: pd.Series) -> pd.Series:
        rolling = s.rolling(
            window=self.zscore_window, min_periods=self.min_periods_z
        )
        z = (s - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("disp_zscore")

    def _rolling_pctile(self, s: pd.Series) -> pd.Series:
        rolling = s.rolling(
            window=self.pctile_window, min_periods=self.min_periods_p
        )
        # Percentile rank of the most recent value within each window
        pct = rolling.apply(
            lambda w: (w.rank(pct=True).iloc[-1]) if len(w) > 0 else np.nan,
            raw=False,
        )
        return pct.rename("disp_pctile")
```

Notes:
- `REQUIRED_COLUMNS = {"atm_iv_30d"}` — single column from `hist/cores`
  per the bible. No skew, no HV — DISP is purely cross-sectional IV.
- `min_constituents=5` is a defensive floor; with 23 ETFs in the pilot
  universe this should rarely trigger but protects against partial-data
  dates.
- The pctile uses `rolling.apply` with `lambda` — acceptable for daily
  data over 252d windows. If profiling shows it's hot, swap to a vectorized
  rank-based implementation (out of scope for this PR).
- This is the FIRST panel-shaped indicator in the codebase. Document the
  input-shape contract clearly in the docstring so future panel indicators
  follow the same convention.

### 1.2 `tests/indicators/test_disp.py`

~16 tests covering:

1. Smoke: panel with 5 tickers × 60 days → `IndicatorResult` with all
   three series.
2. `disp_raw` numerical correctness on hand-computed cross-sectional std.
3. `disp_zscore` correctness on hand-computed rolling z (window=5, min=3).
4. `disp_pctile` correctness on hand-computed rolling percentile.
5. `constituents=` filter respected — only listed tickers contribute.
6. `constituents=` filter drops unknown tickers silently (no error).
7. `min_constituents` floor — date with <5 non-NaN tickers → disp_raw NaN.
8. Missing `atm_iv_30d` column → `KeyError` with column name.
9. Flat DataFrame with `trade_date`+`ticker` columns → auto-sets MultiIndex.
10. MultiIndex (`trade_date`,`ticker`) input → accepted as-is.
11. Bad input shape (neither MultiIndex nor flat with cols) → `ValueError`.
12. Empty DataFrame → empty Series outputs, no exception.
13. NaN propagation: single ticker NaN at a date → counted as missing,
    not zero.
14. All-constant cross-section at a date → disp_raw = 0.
15. Single-ticker date (post-constituent filter) → disp_raw NaN (below
    min_constituents).
16. Indicator `name` attribute is `"disp"`; output series names match
    dataclass fields.

Run:
```bash
.venv/bin/python -m pytest tests/indicators/test_disp.py -v
```

**Do NOT add a per-LOCK schema-drift test.** The universal drift gate
`tests/test_orats_schema_drift.py` (PR #73) covers `REQUIRED_COLUMNS`.

### 1.3 `optionsr_logs/decisions/LOCK-022.md`

8-section ratification format:

```markdown
# LOCK-022 — DISP Indicator

**Status:** Ratified
**Date:** 2026-05-24
**Source:** Research_Memo_v2.0 Part 5 §LOCK-009 (Tier 3)
**Pre-cleared by:** ORATS_AUDIT_2026-05-24 (PR #73)
**Branch:** lock-022-disp-indicator

## §1 — Scope
Ratify the cross-sectional sector-ETF dispersion indicator (DISP sleeve,
memo §LOCK-009):
- `disp_raw`     = cross-sectional std-dev of constituent atm_iv_30d
- `disp_zscore`  = rolling z-score of disp_raw
- `disp_pctile`  = rolling 252d percentile rank of disp_raw

## §2 — Renumber note
Memo §LOCK-009 lands at repo LOCK-022 per Board-approved renumber table
(PHASE9_reconciliation_memo D1). Repo's existing `LOCK-009.md` /
`LOCK-009-v2.md` cover the universe-pin decision (orthogonal topic; no
collision). Pattern matches LOCK-019 / LOCK-020.

> Housekeeping note (reconciliation memo §6.2): the parallel
> `LOCK-009.md` / `LOCK-009-v2.md` files in the repo predate this
> renumber. Not touched by this PR — separate housekeeping commit.

## §3 — Three blocker resolutions (Board-approved)
The memo §LOCK-009 was confidence 2/5 with three blockers. All resolved
in this PR:

1. **Citation flip:** anchor flipped to Driessen, Maenhout, Vilkov (2009),
   "The Price of Correlation Risk: Evidence from Equity Options",
   *Journal of Finance* 64(3): 1377–1406. Bawa Substack demoted to
   practitioner reference in §8.

2. **Scope decision: sector-ETF dispersion only.** SPX top-30 single-name
   dispersion (memo's Deep Dive 3C intent) is out of pilot-universe scope
   (23 ETFs vs 30 required single names) and is deferred to a follow-up
   LOCK pending Phase 9 v2 universe hydration (~143 tickers per
   reconciliation memo §6.2). This LOCK ratifies the buildable variant;
   the SPX variant is documented as deferred follow-up in §6.

3. **Ordering dependency on LOCK-010 (S-SKEW):** satisfied — LOCK-020
   merged 2026-05-24 (PR #74).

## §4 — Indicator contract
- Module: `src/optionsr/indicators/disp.py`
- Class: `DISPIndicator(Indicator)` (ABC from `_base.py`)
- Output: `IndicatorResult(name="disp", values=DISPValues(...))`
- Required inputs: `atm_iv_30d` (cores, per ORATS schema bible)
- `REQUIRED_COLUMNS = frozenset({"atm_iv_30d"})`
- INPUT SHAPE: panel DataFrame indexed by `(trade_date, ticker)`. First
  panel-shaped indicator in the codebase; sets the convention for future
  cross-sectional indicators.

## §5 — Tests
- `tests/indicators/test_disp.py` — 16 tests including cross-sectional
  math, panel-shape contract, constituent filtering, min_constituents
  floor
- Schema drift covered by universal `tests/test_orats_schema_drift.py`
  (PR #73)

## §6 — Deferred follow-ups & operational risk
- **SPX top-30 single-name dispersion:** follow-up LOCK pending Phase 9
  v2 universe hydration. The sector-ETF variant ratified here is a known
  degraded proxy; Strategy 004 (#10) remains HOLD-2027 per the
  reconciliation memo regardless of this LOCK's status.
- **CRP-collapse operational risk:** memo notes CRP < 3pt revoke
  trigger fires in ~15–25% of rolling 252d windows. Documented as
  operational risk (NOT tail event). The revoke trigger lives in
  Strategy 004's card, not this indicator — no code change here.
- **Vectorized percentile:** current implementation uses
  `rolling.apply` with `lambda`. If profiling on the 23-ETF panel shows
  hot, swap to a rank-based vectorized version. Out of scope for this
  PR.

## §7 — Lock manifest
SHA256 pinned in `optionsr_logs/decisions/lock_manifest.txt`.
Re-run `shasum -c` from inside `optionsr_logs/decisions/`.

## §8 — Memo provenance & citations
- Research_Memo_v2.0 Part 5 §LOCK-009 (confidence 2/5, Tier 3)
- PHASE9_reconciliation_memo D1 (renumber), §6.2 (universe hydration)
- ORATS_AUDIT_2026-05-24 (PR #73)
- **Anchor citation:** Driessen, Maenhout, Vilkov (2009), "The Price of
  Correlation Risk: Evidence from Equity Options", *Journal of Finance*
  64(3): 1377–1406.
- **Practitioner reference:** Bawa, Substack (memo §LOCK-009 original
  anchor; demoted per Board decision).
```

### 1.4 `optionsr_logs/decisions/lock_manifest.txt`
Append LOCK-022 row with SHA256 of `LOCK-022.md`. Re-verify all 23 rows:

```bash
cd optionsr_logs/decisions/
shasum -c lock_manifest.txt
```

---

## Phase 2 — Open PR (DO NOT MERGE)

```bash
git add -A
git status
git diff --staged --stat
.venv/bin/python -m pytest tests/indicators/test_disp.py -v
.venv/bin/python -m pytest tests/test_orats_schema_drift.py -v
.venv/bin/python -m pytest tests/ -k "lock or manifest or disp or schema" -v
git commit -m "LOCK-022: ratify DISP indicator (memo §LOCK-009)

- Add src/optionsr/indicators/disp.py with DISPIndicator
- First panel-shaped indicator (input: (trade_date, ticker) MultiIndex)
- Required column: atm_iv_30d (per ORATS schema bible, PR #73)
- Three blocker resolutions documented in LOCK-022.md §3:
  1. Citation flipped to Driessen-Maenhout-Vilkov 2009 (J. of Finance)
  2. Scope = sector-ETF dispersion; SPX top-30 deferred to follow-up
     LOCK pending Phase 9 v2 universe hydration
  3. LOCK-010 ordering dependency satisfied (PR #74 merged)
- Operational risk (CRP <3pt revoke trigger ~15-25% base rate) noted
  in §6; trigger lives in Strategy 004's card, not this indicator
- Add tests/indicators/test_disp.py (16 tests)
- Schema drift covered by universal tests/test_orats_schema_drift.py
- Add optionsr_logs/decisions/LOCK-022.md + manifest entry

Source: Research_Memo_v2.0 Part 5 §LOCK-009 (Tier 3, confidence 2/5)
Renumber: §LOCK-009 → repo LOCK-022 (Board-approved D1)
Pre-cleared: ORATS_AUDIT_2026-05-24 (PR #73)
Note: Strategy 004 (#10) remains HOLD-2027 — sector-ETF DISP is a
known degraded proxy for the memo's SPX top-30 intent."

git push -u origin lock-022-disp-indicator

gh pr create --title "LOCK-022: DISP indicator (memo §LOCK-009)" --body "$(cat <<'BODY'
## Summary
Ratifies the DISP signal sleeve from memo §LOCK-009 (cross-sectional
sector-ETF dispersion) as repo LOCK-022. Resolves all three memo
blockers in §3 of the LOCK doc.

## Source
Research_Memo_v2.0 Part 5 §LOCK-009 — confidence 2/5, Tier 3.

## Renumber
Per Board-approved table (PHASE9_reconciliation_memo D1):
- §LOCK-009 → repo LOCK-022 (this PR)
- §LOCK-010 → repo LOCK-020 (RATIFIED, PR #74)
- §LOCK-011 → repo LOCK-021 (BLOCKED — UW endpoint audit needed)

## Three blocker resolutions
1. **Citation flip:** anchor → Driessen-Maenhout-Vilkov 2009
   (*J. of Finance*); Bawa Substack → practitioner reference
2. **Scope:** sector-ETF dispersion (computable today on 23-ETF pilot).
   SPX top-30 single-name dispersion deferred to follow-up LOCK pending
   Phase 9 v2 universe hydration (~143 tickers)
3. **Ordering:** LOCK-010 dependency satisfied (PR #74)

## Files
- \`src/optionsr/indicators/disp.py\` — DISPIndicator (new, first
  panel-shaped indicator)
- \`tests/indicators/test_disp.py\` — 16 tests
- \`optionsr_logs/decisions/LOCK-022.md\` — 8-section ratification
- \`optionsr_logs/decisions/lock_manifest.txt\` — appended LOCK-022 row

## Tests
- 16/16 indicator tests green
- Universal \`test_orats_schema_drift.py\` (PR #73) still green
- Manifest \`shasum -c\` clean for all 23 LOCKs

## Capacity unlocked
- Strategy 004 (#10) remains **HOLD-2027** — sector-ETF DISP is a
  known degraded proxy for the memo's SPX top-30 intent; this LOCK
  unblocks the indicator code, not the strategy timeline. Universe
  hydration is the gate.

## Standing rules
- No \`Co-Authored-By: Claude\` trailer
- Pre-existing formatter drift untouched
BODY
)"
```

**STOP HERE.** Do NOT merge. Wait for Charles's explicit "approved" /
"merge it" before merging.

---

## Notes for Lead executing this prompt
- No AWS, no live API, no schema probe — audit pre-cleared.
- DISP is the first PANEL-shaped indicator. Lead should pay attention to
  the input-shape contract in the test file — future cross-sectional
  indicators will follow this convention.
- PR size estimate: ~5 files (disp.py, test_disp.py, LOCK-022.md,
  lock_manifest.txt update, optional `__init__.py` if needed).
- Time budget: ~60 min total (cross-sectional math is a bit more involved
  than S-SKEW; the panel-shape normalizer adds ~6 of the 16 tests).
- Housekeeping note: the parallel `LOCK-009.md` / `LOCK-009-v2.md` files
  in `optionsr_logs/decisions/` are NOT touched by this PR
  (reconciliation memo §6.2 housekeeping). Mention this in PR body so
  reviewer doesn't expect cleanup.
