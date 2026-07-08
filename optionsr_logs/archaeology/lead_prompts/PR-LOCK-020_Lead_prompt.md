# PR-LOCK-020 — S-SKEW Indicator (memo §LOCK-010 ratification) — v2

**Branch:** `lock-020-s-skew-indicator`
**Source:** `Research_Memo_v2.0 Part 5 §LOCK-010` (S-SKEW: 25Δ IV-skew z-score)
**Repo slot:** LOCK-020 (renumbered per Board-approved table — memo §LOCK-010 → repo LOCK-020)
**Pre-cleared by:** PR #73 (`ORATS_AUDIT_2026-05-24`) — schema bible, drift gate, memo reconciliation
**Capacity unlocked:** Strategy 001 (#1, $0.5M) + Strategy 004 (#10)
**Memo confidence:** 4/5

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
git checkout -b lock-020-s-skew-indicator
```

---

## Pre-flight (already done by PR #73 — do NOT re-do)

The ORATS audit (`optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md` §4)
has already resolved all schema questions for this LOCK. The audit memo
states verbatim:

> **§LOCK-010 (S-SKEW)** — `exErnDlt25Iv30d` / `exErnDlt75Iv30d` are
> **PHANTOM**. Repo persists non-overlay `dlt25Iv30d` / `dlt75Iv30d` (no
> ex-earnings overlay). LOCK-020 to adopt non-overlay with earnings-mask
> deferred.

Sign convention is fixed by PR-Q.4-fix in
`src/optionsr/ingest/orats/pullers.py:393-411`: the live volspread formula
is `dlt25Iv30d - dlt75Iv30d` (25Δ minus 75Δ). LOCK-020 follows this sign
to preserve bit-comparability with the live trading path.

No Phase 1 reconciliation step. Cite the audit memo in `LOCK-020.md §3`
and proceed.

---

## Phase 1 — Files to create

### 1.1 `src/optionsr/indicators/s_skew.py`

Follow `src/optionsr/indicators/_base.py` `Indicator` ABC pattern (matches
`ts_vrp.py` from LOCK-019).

```python
from __future__ import annotations
from dataclasses import dataclass
import pandas as pd
from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class SSkewValues:
    """S-SKEW outputs (memo §LOCK-010).

    skew_25d_spread: raw 25Δ-vs-75Δ IV spread at 30d tenor (decimal units).
                     Sign convention: dlt25Iv30d - dlt75Iv30d (matches
                     PR-Q.4-fix live volspread formula).
    skew_zscore:     rolling z-score of skew_25d_spread over `zscore_window`
                     days.
    """
    skew_25d_spread: pd.Series
    skew_zscore: pd.Series


class SSkewIndicator(Indicator):
    """25-delta IV-skew indicator (memo §LOCK-010, repo LOCK-020).

    Computes:
      1. skew_25d_spread = dlt25Iv30d - dlt75Iv30d  (summaries)
      2. skew_zscore     = rolling z-score of (1) over `zscore_window`

    Both inputs are decimal in ORATS /hist/summaries (PR-Q.4-fix probe
    2026-05-24, SPY 2024-07-15: dlt25Iv30d=0.10485, dlt75Iv30d=0.12285).

    Ex-earnings overlay (`exErn*` per memo §LOCK-010) confirmed PHANTOM by
    PR-#73 ORATS-AUDIT §4. Non-overlay variants adopted; earnings-mask is
    deferred to a follow-up LOCK if Strategy 001 / Strategy 004 CPCV
    backtests show contamination.

    Single-endpoint mandate (memo §LOCK-010) satisfied — both required
    columns live in `hist/summaries` parquets only.
    """

    name = "s_skew"

    # Persisted column names per tests/data/orats_schema.md (PR #73)
    REQUIRED_COLUMNS = frozenset({"dlt25Iv30d", "dlt75Iv30d"})

    def __init__(self, zscore_window: int = 60, min_periods: int = 20):
        self.zscore_window = zscore_window
        self.min_periods = min_periods

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise KeyError(
                f"SSkewIndicator missing required columns: {sorted(missing)}"
            )

        skew_25d_spread = self._compute_skew_spread(
            df["dlt25Iv30d"], df["dlt75Iv30d"]
        )
        skew_zscore = self._compute_zscore(skew_25d_spread)

        return IndicatorResult(
            name=self.name,
            values=SSkewValues(
                skew_25d_spread=skew_25d_spread,
                skew_zscore=skew_zscore,
            ),
        )

    @staticmethod
    def _compute_skew_spread(
        dlt25: pd.Series, dlt75: pd.Series
    ) -> pd.Series:
        """25Δ minus 75Δ IV at 30d tenor. NaN propagates."""
        return (dlt25 - dlt75).rename("skew_25d_spread")

    def _compute_zscore(self, spread: pd.Series) -> pd.Series:
        rolling = spread.rolling(
            window=self.zscore_window, min_periods=self.min_periods
        )
        z = (spread - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("skew_zscore")
```

Notes:
- No divide-by-zero risk (difference, not ratio).
- `REQUIRED_COLUMNS` uses the PERSISTED column names per the bible
  (camelCase preserved from PR-Q.4-fix). The universal drift test
  `tests/test_orats_schema_drift.py` (PR #73) will fail CI if these names
  ever diverge from `schemas.py` — no per-LOCK drift test needed.
- XLC cold-start (pre-2018-06) NaN-masking is upstream — XLC parquets
  won't contain those rows.

### 1.2 `tests/indicators/test_s_skew.py`

~15 tests covering:

1. Smoke: small DataFrame with `dlt25Iv30d` + `dlt75Iv30d` → returns
   `IndicatorResult` with both series.
2. `skew_25d_spread` numerical correctness on hand-computed example.
3. `skew_zscore` correctness on hand-computed rolling z-score
   (window=5, min_periods=3).
4. Sign convention: dlt25Iv30d > dlt75Iv30d → positive spread.
5. Sign convention: dlt75Iv30d > dlt25Iv30d → negative spread.
6. NaN propagation: NaN in either input → NaN at that row.
7. Missing `dlt25Iv30d` → `KeyError` with column name.
8. Missing `dlt75Iv30d` → `KeyError` with column name.
9. Missing both → `KeyError` listing both.
10. Empty DataFrame → empty Series outputs, no exception.
11. `min_periods` not yet satisfied → leading NaNs in z-score.
12. Custom `zscore_window` is respected.
13. Output series names are `skew_25d_spread` and `skew_zscore`.
14. Indicator `name` attribute is `"s_skew"`.
15. PR-Q.4-fix probe parity: `dlt25Iv30d=0.10485`, `dlt75Iv30d=0.12285`
    → `skew_25d_spread ≈ -0.018`.

Run:
```bash
.venv/bin/python -m pytest tests/indicators/test_s_skew.py -v
```

**Do NOT add a per-LOCK schema-drift test.** The universal drift gate
`tests/test_orats_schema_drift.py` (PR #73) covers `REQUIRED_COLUMNS`
against `tests/data/orats_schema.md` for every indicator that uses
persisted columns. Adding a duplicate would be redundant.

### 1.3 `optionsr_logs/decisions/LOCK-020.md`

8-section ratification format (matches LOCK-016/017/018/019):

```markdown
# LOCK-020 — S-SKEW Indicator

**Status:** Ratified
**Date:** 2026-05-24
**Source:** Research_Memo_v2.0 Part 5 §LOCK-010
**Pre-cleared by:** ORATS_AUDIT_2026-05-24 (PR #73)
**Branch:** lock-020-s-skew-indicator

## §1 — Scope
Ratify the 25Δ IV-skew indicator (S-SKEW sleeve, memo §LOCK-010):
- `skew_25d_spread` = dlt25Iv30d - dlt75Iv30d  (summaries, decimal)
- `skew_zscore`     = rolling z-score of skew_25d_spread

## §2 — Renumber note
Memo §LOCK-010 lands at repo LOCK-020 per Board-approved renumber table
(PHASE9_reconciliation_memo D1). Repo's existing LOCK-010 covers an
orthogonal topic; no substantive collision. Pattern matches LOCK-019.

## §3 — Spec reconciliation (audit-cleared, no Phase 1 needed)
Per ORATS_AUDIT_2026-05-24 §4 (PR #73), three deviations from memo
wording are resolved:

1. **Endpoint:** memo `hist-eod-summaries` == repo `hist/summaries`
   (notation only — confirmed by audit §3 endpoint coverage table).

2. **Ex-earnings overlay:** memo specifies `exErnDlt25Iv30d` /
   `exErnDlt75Iv30d`. Audit §4 confirms these are PHANTOM — not
   persisted in any parquet, zero grep hits across `src/`, `scripts/`,
   `config/`. LOCK-020 adopts the non-overlay variants `dlt25Iv30d` /
   `dlt75Iv30d` (PR-Q.4-fix vintage, decimal, live-probed 2026-05-24
   SPY 2024-07-15: 0.10485 / 0.12285). Earnings-window masking deferred
   to a follow-up LOCK if Strategy 001/004 backtests show contamination.

3. **Sign convention:** memo writes `75Δ − 25Δ`; PR-Q.4-fix already
   ratified `25Δ − 75Δ` as the live volspread formula
   (`src/optionsr/ingest/orats/pullers.py:393-411`). LOCK-020 follows
   the repo's sign to preserve bit-comparability with the live trading
   path. Magnitudes identical; flipped sign documented.

## §4 — Indicator contract
- Module: `src/optionsr/indicators/s_skew.py`
- Class: `SSkewIndicator(Indicator)` (ABC from `_base.py`)
- Output: `IndicatorResult(name="s_skew", values=SSkewValues(...))`
- Required inputs: `dlt25Iv30d`, `dlt75Iv30d` (summaries, camelCase
  preserved per ORATS schema bible)
- `REQUIRED_COLUMNS = frozenset({"dlt25Iv30d", "dlt75Iv30d"})`

## §5 — Tests
- `tests/indicators/test_s_skew.py` — 15 tests including PR-Q.4-fix
  probe parity assertion
- Schema drift covered by universal `tests/test_orats_schema_drift.py`
  (PR #73) — no per-LOCK drift test needed

## §6 — Deferred follow-ups
- Ex-earnings-window mask (memo's `exErn*` intent) — separate LOCK if
  Strategy 001 / Strategy 004 CPCV shows earnings-day contamination of
  `skew_zscore`. Until then, MarketState v1.1.0 earnings-blackout
  windows mask at the strategy-card level.
- XLC cold-start (pre-2018-06): handled upstream by parquet absence;
  indicator NaN-propagation suffices.

## §7 — Lock manifest
SHA256 pinned in `optionsr_logs/decisions/lock_manifest.txt`.
Re-run `shasum -c` from inside `optionsr_logs/decisions/`.

## §8 — Memo provenance
- Research_Memo_v2.0 Part 5 §LOCK-010 — confidence 4/5, Tier 2
- PHASE9_reconciliation_memo D1 (renumber table)
- PR-Q.4-fix (ingest layer that persisted dlt25/dlt75 columns)
- ORATS_AUDIT_2026-05-24 (PR #73) — schema bible + memo reconciliation
```

### 1.4 `optionsr_logs/decisions/lock_manifest.txt`
Append LOCK-020 row with SHA256 of `LOCK-020.md`. Re-verify all 22 rows:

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
.venv/bin/python -m pytest tests/indicators/test_s_skew.py -v
.venv/bin/python -m pytest tests/test_orats_schema_drift.py -v
.venv/bin/python -m pytest tests/ -k "lock or manifest or skew or schema" -v
git commit -m "LOCK-020: ratify S-SKEW indicator (memo §LOCK-010)

- Add src/optionsr/indicators/s_skew.py with SSkewIndicator
- Persisted columns: dlt25Iv30d, dlt75Iv30d (per ORATS schema bible,
  PR #73 audit)
- Spec reconciliation (LOCK-020.md §3) cites ORATS-AUDIT §4:
  exErnDlt* fields are phantom; non-overlay variants adopted with
  earnings-mask deferred. Sign convention follows PR-Q.4-fix
  (25Δ − 75Δ) for live-vs-historical bit-comparability.
- Add tests/indicators/test_s_skew.py (15 tests, PR-Q.4-fix probe
  parity included)
- Schema drift covered by universal tests/test_orats_schema_drift.py
  (PR #73) — no per-LOCK drift test
- Add optionsr_logs/decisions/LOCK-020.md + manifest entry

Source: Research_Memo_v2.0 Part 5 §LOCK-010 (S-SKEW, confidence 4/5)
Renumber: §LOCK-010 → repo LOCK-020 (Board-approved D1)
Pre-cleared: ORATS_AUDIT_2026-05-24 (PR #73)
Unblocks: Strategy 001 (#1), Strategy 004 (#10)"

git push -u origin lock-020-s-skew-indicator

gh pr create --title "LOCK-020: S-SKEW indicator (memo §LOCK-010)" --body "$(cat <<'BODY'
## Summary
Ratifies the S-SKEW signal sleeve from memo §LOCK-010 (25Δ IV-skew
z-score) as repo LOCK-020. First LOCK to use the ORATS schema bible
pre-cleared by PR #73 — no per-PR Phase 1 reconciliation step.

## Source
Research_Memo_v2.0 Part 5 §LOCK-010 — confidence 4/5, Tier 2.

## Renumber
Per Board-approved table (PHASE9_reconciliation_memo D1):
- §LOCK-010 → repo LOCK-020 (this PR)
- §LOCK-011 → repo LOCK-021 (BLOCKED — UW endpoint audit needed per PR #73 §4)
- §LOCK-009 → repo LOCK-022 (Tier 3, post-LOCK-020)

## Spec reconciliation (cited from ORATS-AUDIT §4, no rework here)
1. Endpoint: memo `hist-eod-summaries` == repo `hist/summaries`
2. `exErnDlt*` overlay PHANTOM; adopting `dlt25Iv30d` / `dlt75Iv30d`
3. Sign: `25Δ − 75Δ` per PR-Q.4-fix (bit-parity with live formula)

## Files
- `src/optionsr/indicators/s_skew.py` — SSkewIndicator (new)
- `tests/indicators/test_s_skew.py` — 15 tests
- `optionsr_logs/decisions/LOCK-020.md` — 8-section ratification
- `optionsr_logs/decisions/lock_manifest.txt` — appended LOCK-020 row

## Tests
- 15/15 indicator tests green
- Universal `test_orats_schema_drift.py` (PR #73) still green
- Manifest `shasum -c` clean for all 22 LOCKs

## Capacity unlocked
- Strategy 001 (#1, $0.5M) — gated by LOCK-010
- Strategy 004 (#10) — gated by LOCK-010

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
- No AWS dependency, no live API call, no schema probe — audit pre-cleared.
- Closeout pattern: PR-LOCK-019 used a separate closeout commit; PR-LOCK-019
  resolution PR #72 did it in-place. Lead's choice — flag in PR body which
  was used.
- PR size estimate: ~5 files (s_skew.py, test_s_skew.py, LOCK-020.md,
  lock_manifest.txt update, optional `__init__.py` if `tests/indicators/`
  is new). Should be a clean reviewable PR.
- Time budget: ~45 min total (no Phase 1, just write code + tests + LOCK doc).
