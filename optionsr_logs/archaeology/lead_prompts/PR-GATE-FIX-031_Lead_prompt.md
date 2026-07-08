# PR-GATE-FIX-031 — Trigger-row deduplication + AFML uniqueness compliance

**Role:** Lead-Strategy (autonomous, headless).
**LOCK:** **LOCK-031** (this PR claims it — write `optionsr_logs/decisions/LOCK-031_gate_fix_uniqueness.md` describing the cause + fix in the manifest style of LOCK-027/LOCK-030).
**Trigger:** Three-Opus Board unanimously diagnosed leakage in campaign `CAMP-14b3bce9484748dc` (EDGE-01-ivfcst-revert-short). Gate ADVANCED on physically impossible metrics:

- net_sharpe **101.38**, oos_net_sharpe **1287.33**, DSR **1.0000 (pegged)**
- n_events **7,435,260** discovery / **34,577,046** OOS (4 ETFs by ~600 trading days — should be ~1,000s, not millions)
- min_btl_events **0.0000** (degenerate CPCV fold partitioning)
- AUC 0.5829 + hit-rate 0.579 (only honest numbers — mathematically inconsistent with Sharpe 1287)

Board reports (read all three before writing code):

- `optionsr_logs/audits/BOARD-auditor-4e634d360d8d.md`
- `optionsr_logs/audits/BOARD-tester-8515f571abce.md`
- `optionsr_logs/audits/BOARD-risk-dee70bb1ee61.md`

## Root cause (already located — verify, then fix)

**File:** `src/optionsr/agents/research/campaign_runner.py`
**Function:** `EdgeCampaignRunner._build_triggers` (lines ~266–303)

The `monies_forecast` dataset has **~725 rows per (ticker, trade_date)** — one row per (expiration by delta-bucket) emitted by ORATS. When `_build_triggers` applies `iv_fcst_ratio > 1.15` it returns EVERY delta-row that crosses, then `_price` calls the iron-condor sim per row, producing one PnL per row instead of **one PnL per trade-day**. A trade-day is at most one entry per (ticker, trade_date) — the structural unit the simulator was designed for.

**Confirmed via:**

```python
from optionsr.data.orats_lake import load_iv
import datetime as dt
df = load_iv("SPY", "monies_forecast", start=dt.date(2024,1,1), end=dt.date(2024,1,15))
df.groupby(["ticker","trade_date"]).size().describe()
# count 9, mean ~ 725 rows / day
```

## Required deliverables (single PR, branch `pr/gate-fix-031`)

### 1. Trigger dedup at the source (mandatory — fixes leakage)

In `_build_triggers`, after building `out`, add:

```python
out = out.sort_values("_edge", ascending=False).drop_duplicates(
    subset=["ticker", "trade_date"], keep="first"
).reset_index(drop=True)
```

Rationale: one trade per (ticker, trade_date). Keep the row with the **strongest edge magnitude** (`_edge` is `|signal − threshold|`). This is the only architecturally correct fix — the simulator already prices ONE iron-condor per ticker-date; the gate must consume ONE event per ticker-date.

### 2. Wire AFML uniqueness weighting into gate (the Board ask)

The gate's `n_events` and Sharpe computation must use **non-overlapping uniqueness-weighted** events, per AFML section 4 (de Prado, concurrency/uniqueness). Iron-condor trades held 25–45 DTE concurrently overlap — even after dedup, two adjacent trade-days are NOT independent samples.

**Implementation:**

- `src/optionsr/lib/afml/weights.py` already contains uniqueness primitives — extend or reuse.
- In `gate.py:_series` (or in `_annualized_sharpe` upstream), compute concurrency-adjusted N_eff using event start/end times (`trade_date` → `trade_date + dte`).
- Sharpe must be `mean(returns) / std(returns) * sqrt(events_per_year_eff)` where `events_per_year_eff` uses N_eff not N.
- DSR must use the explicit `n_study` trial count (currently passed but possibly not deflating effectively when N is inflated). Verify deflated_sharpe in `lib/afml/dsr.py` correctly receives uniqueness-weighted inputs.

### 3. Diagnose and remove `min_btl_events = 0` pathology

`min_btl_events = 0` indicates a CPCV fold with **zero events**. Trace through `lib/afml/minbtl.py` and the fold partitioning in `lib/afml/cpcv.py`. Confirm whether (a) the inflated 7.4M caused degenerate bucketing, OR (b) there is a separate bug. After the trigger-dedup fix, re-run and verify `min_btl_events > 0`. If still zero, fix the fold construction.

### 4. Regression test — locks the dedup invariant

`tests/agents/research/test_campaign_runner_dedup.py` — new file:

- Build a synthetic `triggers_df` with 1000 rows but only 50 unique (ticker, trade_date) pairs.
- Assert post-dedup length == 50.
- Assert `keep="first"` selects the row with maximum `_edge` per group.
- Run via `pytest tests/agents/research/test_campaign_runner_dedup.py -q` — must pass.

### 5. End-to-end smoke proves the fix

Re-run `scripts/research/smoke_one_cycle.py` (use the same window — discovery 2023-01-01..2024-06-30, OOS 2024-07-01..2025-06-30, universe SPY/QQQ/IWM/DIA).

Expected post-fix metrics (sanity-bounded, no specific pass/fail predictions):

- n_events: **hundreds to low thousands**, not millions
- net_sharpe: **single digits**, not 101
- oos_net_sharpe: **single digits**, not 1287
- DSR: **not pegged at exactly 1.0000**
- min_btl_events: **greater than 0**
- AUC + hit-rate: roughly unchanged (~0.58)

The fix is correctness, NOT a thumb on the scale toward ADVANCE. Outcome may be `gate_fail` or `gate_underpowered` — that is acceptable and informative.

## Out of scope (do NOT touch)

- `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`
- `models/registry.yaml` (no promotion changes)
- `agents/swarm/**`, `infra/**`
- `lib/afml/gates.py` thresholds (LOCK-027 section 7 says no hand-rolling) — only feed it correct inputs

## Three-group invariants (must hold per LOCK-027/030)

- Allow-list edits only: `agents/research/campaign_runner.py`, `lib/afml/{weights,dsr,minbtl,cpcv}.py` (read; modify only if necessary), `optionsr_logs/decisions/LOCK-031_*.md`, `tests/agents/research/test_campaign_runner_dedup.py`.
- No edits to `models/registry.yaml`.
- Contract changes: if you modify any public function signature in `lib/afml/`, add a `@stable_contract` reference in `contracts.py`.
- LOCK-031 file MUST be created with: cause, fix, evidence (cite this campaign), invariants, rollback plan.

## Ship-rule reminders

- NO `Co-Authored-By: Claude` in commits or PR body
- NO Claude-generated footer in commits or PR
- Use "LOCK-031 gate" or "advancement gate" — never the 8-letter p-word
- Squash-merge after self-review

## Required PR body sections

1. **Cause** (cite Board reports + the 725-rows-per-day evidence)
2. **Fix** (one paragraph per deliverable above)
3. **Evidence** (paste the before/after gate metrics from re-running smoke; include `wc -l` on `data/cache/orats_lake` to confirm no new fetches needed)
4. **LOCK-031 link**
5. **Test output** (pytest + smoke `=== cycle outcome ===` block)

## Acceptance gate (Lead self-review before squash-merge)

- [ ] Dedup line present in `_build_triggers`
- [ ] Regression test passes
- [ ] Smoke re-runs to a non-board_blocked stage OR to `gate_fail` with believable metrics
- [ ] LOCK-031 written
- [ ] No forbidden phrases in commits/PR
- [ ] Ship-rule hook passes (`.claude/hooks/ship-rule-check.sh`)
- [ ] All three Opus Board reviewers would now find the metrics plausible (self-audit against tester's prescription #1-4)

Start with reading `optionsr_logs/audits/BOARD-tester-8515f571abce.md` in full, then `BOARD-auditor-*` and `BOARD-risk-*`. Then read `_build_triggers` + `_price` + `_series` end-to-end before touching code. Verify the 725-rows hypothesis with a quick `python -c` before writing the dedup.

End-to-end target: ONE squash-merged PR landing on main with the gate honest enough that the next nightly cycle can produce a real ADVANCE/FAIL verdict the Board can ratify.

---
*Reference campaign: CAMP-14b3bce9484748dc (2026-06-09 03:10 EDT)*
*Reference edge report: optionsr_logs/reports/EDGE-01-ivfcst-revert-short_2026-06-09.md*
