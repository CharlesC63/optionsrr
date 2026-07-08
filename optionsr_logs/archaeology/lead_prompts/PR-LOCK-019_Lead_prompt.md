# PR-LOCK-019 — TS-VRP Indicator (memo §LOCK-013 ratification)

**Branch:** `lock-019-ts-vrp-indicator`
**Source:** `Research_Memo_v2.0 Part 5 §LOCK-013` (TS-VRP indicator candidates)
**Repo slot:** LOCK-019 (renumbered — repo's LOCK-013 already used for `fit_per_ticker_d.py` sole-writer, orthogonal topic)
**Capacity unlocked:** Strategy 005 (#2, $4M) + Strategy 012 (#7, $1.5M) = $5.5M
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
git checkout -b lock-019-ts-vrp-indicator
```

---

## Phase 1 — Schema confirmation gate (READ-ONLY, MUST COMMIT ARTIFACT)

Memo §LOCK-013 Tier 2 open item: confirm whether `atmIv30d` and `atmIv60d` are explicit columns in SPY cores parquets, or derived from `atmIvM1..M4`.

### 1.1 Run schema read
Find one SPY cores parquet (any recent date), then:
```python
.venv/bin/python -c "
import pyarrow.parquet as pq
import sys
schema = pq.read_schema('<path-to-spy-cores.parquet>')
print(schema.to_string())
" > tests/data/orats_cores_schema.txt
```

If no parquet exists locally, use ORATS CLI/API to fetch one SPY day:
```bash
.venv/bin/orats data live cores --ticker SPY --out /tmp/spy_cores_probe.parquet
.venv/bin/python -c "import pyarrow.parquet as pq; print(pq.read_schema('/tmp/spy_cores_probe.parquet').to_string())" \
  > tests/data/orats_cores_schema.txt
```

### 1.2 Decision branch (record outcome in LOCK-019.md §3)
- **Case A — both `atmIv30d` AND `atmIv60d` present as explicit columns:** indicator reads them directly. Note in LOCK §3 "confirmed explicit columns via schema probe `tests/data/orats_cores_schema.txt`".
- **Case B — only `atmIvM1..M4` present:** indicator must interpolate. Document the linear-time interpolation formula in LOCK §3 and reference Simon-Campasano (2014) for term-structure construction.
- **Case C — neither present:** STOP. Open issue, do NOT merge LOCK-019. Surface to user via PR comment.

Commit `tests/data/orats_cores_schema.txt` as evidence artifact.

Also confirm `iv30d` and `orFcst20d` are present in summaries (not cores). Same probe pattern against a summaries parquet → append to same artifact file with a divider.

---

## Phase 2 — Files to create

### 2.1 `src/optionsr/indicators/ts_vrp.py`

Follow `src/optionsr/indicators/_base.py` `Indicator` ABC pattern (matches `ema_fib_stack.py`, `squeeze_ultra.py`, `b3_ensemble.py`).

```python
from __future__ import annotations
from dataclasses import dataclass
import pandas as pd
from optionsr.indicators._base import Indicator, IndicatorResult


@dataclass(frozen=True)
class TSVRPRatios:
    """Term-structure VRP ratio outputs (memo §LOCK-013).

    ts_vrp_ratio: atmIv30d / atmIv60d — front/back IV term-structure proxy.
    vrp_adj_zscore: rolling z-score of (iv30d / orFcst20d) — implied/realized forward ratio.
    """
    ts_vrp_ratio: pd.Series
    vrp_adj_zscore: pd.Series


class TSVRPIndicator(Indicator):
    """Term-structure VRP indicator (memo §LOCK-013).

    Two ratios:
      1. ts_vrp_ratio = atmIv30d / atmIv60d  (cores)
         Front-month IV over back-month IV. <1 = contango (back > front, calm),
         >1 = backwardation (front > back, stress).
      2. vrp_adj_zscore = z-score of (iv30d / orFcst20d) over `zscore_window` days
         (summaries). Implied-to-forecasted-realized. Captures VRP regime in z-space.

    Citation: Simon & Campasano (2014) for term-structure VRP construction.
    """

    name = "ts_vrp"

    def __init__(self, zscore_window: int = 60, min_periods: int = 20):
        self.zscore_window = zscore_window
        self.min_periods = min_periods

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        # Validate
        required = {"atmIv30d", "atmIv60d", "iv30d", "orFcst20d"}
        missing = required - set(df.columns)
        if missing:
            raise KeyError(f"TSVRPIndicator missing required columns: {sorted(missing)}")

        ts_vrp_ratio = self._compute_ts_vrp_ratio(df["atmIv30d"], df["atmIv60d"])
        vrp_adj_zscore = self._compute_vrp_adj_zscore(df["iv30d"], df["orFcst20d"])

        return IndicatorResult(
            name=self.name,
            values=TSVRPRatios(
                ts_vrp_ratio=ts_vrp_ratio,
                vrp_adj_zscore=vrp_adj_zscore,
            ),
        )

    @staticmethod
    def _compute_ts_vrp_ratio(atm_iv_30d: pd.Series, atm_iv_60d: pd.Series) -> pd.Series:
        """Front/back IV ratio. Mask zero/neg denominators to NaN."""
        denom = atm_iv_60d.where(atm_iv_60d > 0)
        return (atm_iv_30d / denom).rename("ts_vrp_ratio")

    def _compute_vrp_adj_zscore(self, iv_30d: pd.Series, or_fcst_20d: pd.Series) -> pd.Series:
        """Z-score of iv30d/orFcst20d over rolling window."""
        denom = or_fcst_20d.where(or_fcst_20d > 0)
        ratio = iv_30d / denom
        rolling = ratio.rolling(window=self.zscore_window, min_periods=self.min_periods)
        z = (ratio - rolling.mean()) / rolling.std(ddof=0)
        return z.rename("vrp_adj_zscore")
```

Notes:
- Both ratios mask divide-by-zero/neg via `.where(>0)` → NaN.
- If Phase 1 Case B (interpolation needed), add a `_interpolate_atm_iv_constant_maturity` helper that takes `atmIvM1..M4` + DTE columns and linearly interpolates to 30d and 60d. Document formula in LOCK §3.
- Units: ORATS cores values are percent-points; summaries are decimals. Ratios are unitless so no conversion needed. Z-score is unitless.

### 2.2 `tests/indicators/test_ts_vrp.py`

~12–15 tests covering:
1. Smoke: small DataFrame with all 4 required columns → returns `IndicatorResult` with both series.
2. `ts_vrp_ratio` numerical correctness on hand-computed example.
3. `vrp_adj_zscore` correctness on hand-computed rolling z-score (window=5, min_periods=3).
4. Zero in `atmIv60d` → NaN at that row, no exception.
5. Negative in `atmIv60d` → NaN at that row.
6. Zero in `orFcst20d` → NaN at that row.
7. NaN propagation: NaN in either input → NaN in output.
8. Missing required column → `KeyError` with column name in message.
9. Empty DataFrame → empty Series outputs, no exception.
10. `min_periods` not yet satisfied → leading NaNs in z-score.
11. Custom `zscore_window` is respected.
12. Output series names are `ts_vrp_ratio` and `vrp_adj_zscore` (matches `feature_slots.yml`).
13. Constant ratio over window → z-score is NaN (std=0) or 0 — assert behavior.
14. Indicator `name` attribute is `"ts_vrp"`.
15. (If Phase 1 Case B) interpolation helper matches expected linear-time interp.

Use `pytest`. Run with:
```bash
.venv/bin/python -m pytest tests/indicators/test_ts_vrp.py -v
```

### 2.3 `optionsr_logs/decisions/LOCK-019.md`

8-section ratification format (matches LOCK-016/017/018):

```markdown
# LOCK-019 — TS-VRP Indicator

**Status:** Ratified
**Date:** 2026-05-24
**Source:** Research_Memo_v2.0 Part 5 §LOCK-013
**Branch:** lock-019-ts-vrp-indicator

## §1 — Scope
Ratify two term-structure VRP indicator outputs:
- `ts_vrp_ratio` = atmIv30d / atmIv60d (cores)
- `vrp_adj_zscore` = rolling z-score of iv30d / orFcst20d (summaries)

Both reserved in `config/feature_slots.yml` with "memo §LOCK-013 (pending repo)" flag, now ratified.

## §2 — Renumber note
Memo §LOCK-013 lands at repo LOCK-019. Repo's existing LOCK-013 already covers
`fit_per_ticker_d.py` sole-writer rule — orthogonal topic, no collision in
substance. Naming follows the Board-approved renumber table
(PHASE9_reconciliation_memo D1): §LOCK-013 → repo LOCK-019, §LOCK-010 →
LOCK-020, §LOCK-011 → LOCK-021, §LOCK-009 → LOCK-022.

## §3 — Schema confirmation (Phase 1 gate)
[Fill from Phase 1 outcome — Case A / B / C. Reference
`tests/data/orats_cores_schema.txt`. If Case B, include interpolation
formula and Simon-Campasano (2014) citation.]

## §4 — Indicator contract
- Module: `src/optionsr/indicators/ts_vrp.py`
- Class: `TSVRPIndicator(Indicator)` (ABC from `_base.py`)
- Output: `IndicatorResult(name="ts_vrp", values=TSVRPRatios(...))`
- Required inputs: `atmIv30d`, `atmIv60d` (cores), `iv30d`, `orFcst20d` (summaries)
- Divide-by-zero/neg: mask to NaN, do not raise
- Z-score window: default 60d, min_periods 20

## §5 — Strategy dependencies unblocked
- Strategy 005 (VRP IC Index) — feature `vrp_adj_zscore` (L2)
- Strategy 012 — feature `ts_vrp_ratio` (L2)
Combined capacity: $5.5M (per memo).

## §6 — Citation
Simon & Campasano (2014), "The VIX Futures Basis: Evidence and Trading
Strategies," Journal of Derivatives — for term-structure VRP construction
and front/back ratio interpretation.

## §7 — Tests
`tests/indicators/test_ts_vrp.py` — 12+ tests covering numerical correctness,
NaN/zero handling, missing-column errors, rolling z-score behavior.

## §8 — Manifest
Appended to `lock_manifest.txt` with sha256 of this file.
```

### 2.4 `lock_manifest.txt` append
After writing LOCK-019.md, append a new entry. Use existing pattern from LOCK-016/017/018 entries. Generate sha256:
```bash
cd optionsr_logs/decisions
shasum -a 256 LOCK-019.md
```
Append `LOCK-019.md  <sha256>` to `lock_manifest.txt` (verify format matches prior entries).

### 2.5 `PROGRESS.md` and `MASTER_LOG.md` placeholders
Add a stub entry to both (timestamp, branch, status = "open"). Closeout PR will backfill final state after merge — same pattern as LOCK-016/017/018.

---

## Phase 3 — Verify

```bash
# Run new tests only
.venv/bin/python -m pytest tests/indicators/test_ts_vrp.py -v

# Confirm no regressions to the indicators dir
.venv/bin/python -m pytest tests/indicators/ -v

# Manifest integrity
cd optionsr_logs/decisions && shasum -c <(grep -E '\.md  ' ../../lock_manifest.txt) && cd ../..
```

All tests must pass before opening PR. If any indicator test outside `test_ts_vrp.py` breaks, STOP — surface to user.

---

## Phase 4 — Commit + PR

```bash
git add src/optionsr/indicators/ts_vrp.py \
        tests/indicators/test_ts_vrp.py \
        optionsr_logs/decisions/LOCK-019.md \
        tests/data/orats_cores_schema.txt \
        lock_manifest.txt \
        PROGRESS.md MASTER_LOG.md

git commit -m "LOCK-019: TS-VRP indicator (memo §LOCK-013)

Ratify two term-structure VRP outputs:
- ts_vrp_ratio = atmIv30d / atmIv60d
- vrp_adj_zscore = rolling z-score of iv30d / orFcst20d

Renumbered: memo §LOCK-013 lands at repo LOCK-019 (existing LOCK-013 covers
fit_per_ticker_d.py sole-writer, orthogonal topic). Per Board-approved
renumber table (PHASE9_reconciliation_memo D1).

Unblocks Strategy 005 and Strategy 012 (\$5.5M combined capacity).

Schema confirmation artifact: tests/data/orats_cores_schema.txt.
Citation: Simon & Campasano (2014)."

git push -u origin lock-019-ts-vrp-indicator

gh pr create \
  --title "LOCK-019: TS-VRP indicator (memo §LOCK-013)" \
  --body "$(cat <<'EOF'
Ratifies memo §LOCK-013 (TS-VRP candidates) at repo slot LOCK-019.

## Renumber note
Repo's existing LOCK-013 already covers `fit_per_ticker_d.py` sole-writer
rule — orthogonal topic. Per Board-approved renumber table
(PHASE9_reconciliation_memo D1):
- §LOCK-013 → repo LOCK-019 (this PR)
- §LOCK-010 → LOCK-020 (S-SKEW, next)
- §LOCK-011 → LOCK-021 (S-FLOW-PERSIST)
- §LOCK-009 → LOCK-022 (DISP, Tier 3)

## Two ratios ratified
1. `ts_vrp_ratio` = atmIv30d / atmIv60d — front/back IV term-structure
2. `vrp_adj_zscore` = rolling z-score of iv30d / orFcst20d — implied/realized forward

Both reserved in `config/feature_slots.yml`, now backed by indicator code.

## Schema confirmation
Phase 1 gate ran `pyarrow.parquet.read_schema` against SPY cores +
summaries parquets. Artifact committed at
`tests/data/orats_cores_schema.txt`. See LOCK-019.md §3 for outcome.

## Capacity unlocked
Strategy 005 (#2, \$4M) + Strategy 012 (#7, \$1.5M) = \$5.5M.

## Tests
`tests/indicators/test_ts_vrp.py` — numerical correctness, NaN/zero
handling, rolling z-score, missing-column errors.

## Citation
Simon & Campasano (2014), "The VIX Futures Basis: Evidence and Trading
Strategies," J. Derivatives.
EOF
)"
```

Do NOT merge. Wait for explicit approval.

---

## Done criteria
- [ ] Phase 1 schema artifact committed
- [ ] `src/optionsr/indicators/ts_vrp.py` created, follows `_base.py` ABC
- [ ] `tests/indicators/test_ts_vrp.py` ≥12 tests, all passing
- [ ] `optionsr_logs/decisions/LOCK-019.md` with all 8 sections + renumber note
- [ ] `lock_manifest.txt` appended with sha256
- [ ] PROGRESS.md + MASTER_LOG.md stub entries
- [ ] PR opened via `gh pr create` (NOT merged)
- [ ] No Claude trailers in commit / PR body
- [ ] No formatter drift touched outside new files
