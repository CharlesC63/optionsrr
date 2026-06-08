# PR-Q.4-fix · Lead-Platform · MarketState v1.2.0 — Acceptance-Test Diagnosis & Fix

**Owner:** Lead-Platform (Claude Code)
**Branch:** `feat/marketstate-historical-provider` (continue on existing PR #67)
**Target:** `main`
**Blocks:** PR-Q.5 (signals historical backtests), PR-Q.6 (regime training on historical), PR-Q.7 (sleeve historical eval), and Strategy 005 VRP-IC-Index build
**Standing rules:**
- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR
- Leave the ~50-file pre-existing formatter drift alone
- ORATS for options; NEVER Polygon/ThetaData
- **Do not modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`** (shared with live path)
- Wait for explicit "merge it" before merging

---

## 1. Why this PR exists

PR-Q.4's acceptance test `tests/data/marketstate/test_historical_provider_live_diff.py` failed locally against real ORATS creds:

```
historical f4 = -0.00369783
live f4       =  0.00000000
diff          = 3.70e-03   >=  1e-04 (tol)         ← 37× over the bar
```

CI was 9/9 green only because the live-diff test is skipped without `ORATS_TOKEN`. The historical path alone produced a finite value (which the prior agent reported as success) — but per the PR-Q.4 kickoff, **the bar is the diff, not finiteness**.

Per kickoff §"Stop conditions" item (1): **"Do not relax the tolerance."** This PR fixes the bugs causing the diff and re-asserts the bar.

---

## 2. Root-cause diagnosis (from manual verification)

The failing test exposed **two distinct bugs** — both must be fixed before the assertion can pass.

### 2.1 Bug A — Live path ignores `trade_date`

Running the live ORATS path across 6 historical trade dates for SPY (2024-07-08 → 2024-07-15) returned the **identical** volspread value for every single date:

```
trade_date │ historical │  live
───────────┼────────────┼──────────
2024-07-08 │ +0.02439   │ −0.03970
2024-07-09 │ +0.02481   │ −0.03970
2024-07-10 │ +0.02413   │ −0.03970
2024-07-11 │ +0.02344   │ −0.03970
2024-07-12 │ +0.01995   │ −0.03970
2024-07-15 │ +0.02069   │ −0.03970
```

That's the current-day snapshot being returned regardless of the `trade_date` argument. The most likely cause: `S_IV.client.fetch("summaries", ticker=…, trade_date=…)` is hitting `/datav2/summaries?ticker=SPY` (live, current) instead of `/datav2/hist/summaries?ticker=SPY&tradeDate=2024-07-15` (historical, parameterized).

**Hypothesis to verify first**: `S_IV/client.py` does not have a historical-aware fetch path, or the existing one drops `trade_date` silently. The test as written uses the same `client.fetch` for both live and "live" snapshots — meaning either:
- (a) `client.fetch` was meant to dispatch by `trade_date` and the dispatch is broken/missing, OR
- (b) the acceptance test should be using a different historical-aware method (e.g. `client.fetch_hist(...)` or `client.fetch(source, ticker, historical=True, trade_date=...)`), and that method needs to be added.

### 2.2 Bug B — Sign flip + magnitude mismatch

On top of Bug A, the live value `−0.0397` and the historical value `+0.024` for 2024-07-15 are:
- **Opposite sign**
- **~2× magnitude difference**

For the same formula `dlt25Iv30d − dlt75Iv30d`. That points to one of:
1. **Column-name confusion** — which delta is upside (25-delta call) vs downside (75-delta call, equiv. 25-delta put)? The historical parquet column mapping in `HistoricalMarketStateProvider.get()` or the live client's column extraction may have swapped which delta corresponds to which side.
2. **Unit normalization mismatch** — PR-Q.2.7 normalized `cores` + `hvs` to decimals. Summaries were reportedly **already decimals and untouched**. Verify that. If the live path returns percent-points and the historical path returns decimals (or vice versa), the magnitude ratio would be ~100× (not the ~2× observed) — so this is more likely the column-name issue, but verify both.

---

## 3. Mission

Drive `tests/data/marketstate/test_historical_provider_live_diff.py` to **green with real ORATS creds**, with `diff < 1e-4`, by:

1. Fixing Bug A: ensure the live path in the acceptance test (and any production code path it exercises) actually queries `tradeDate=YYYY-MM-DD` against the historical endpoint mirror.
2. Fixing Bug B: ensure column mapping + units agree between the historical parquet read path and the live ORATS read path.
3. Re-running the live-diff test until `diff < 1e-4`.
4. Amending the premature MASTER_LOG commit `f42665b` (subject says "PR #67 merged" before merge — needs to be rewritten to past-tense-after-merge wording on the final commit, or removed from the branch entirely and re-added post-merge per the established pattern from Q.2.7).

---

## 4. Stop-and-surface conditions

Halt and ping Charles immediately if any of these occur — **do not push through**:

1. **Cannot fix Bug A without modifying `ORATS_BASE_URL`** in `src/optionsr/signals/S_IV/client.py`. The base URL constant is locked. Any historical endpoint construction must build full URLs locally (e.g., `f"{base}/datav2/hist/summaries"`) or via a separate `HIST_PATH` constant in `client.py`, not by mutating `ORATS_BASE_URL`.
2. **Bug B's root cause is a unit-normalization inconsistency that requires re-running PR-Q.2.7-style backfill** — that's a different PR; surface it.
3. **After both fixes, `diff` is still ≥ 1e-4** — do not relax the tolerance. Surface the residual and the suspected cause.
4. **Tests in `tests/scripts/test_compute_ship_metrics.py` (24 pre-existing failures) regress further or new failures appear** in unrelated test files.
5. **Any deviation from LOCK-003 v1.2.0 additive-only contract** — if the fix requires breaking back-compat, halt.

---

## 5. Execution plan (recommended order)

### Step 1 — Read the existing state

- `src/optionsr/signals/S_IV/client.py` — understand the current `fetch()` signature and what `trade_date` does (or doesn't) today.
- `src/optionsr/data/marketstate/historical_provider.py` — confirm column extraction for the `summaries` source.
- `tests/data/marketstate/test_historical_provider_live_diff.py` — confirm exactly which client method and column names it uses on each side.
- `src/optionsr/ingest/orats/pullers.py::_parse_summaries` — authoritative column list and units.

### Step 2 — Diagnose Bug A in real Terminal (sandbox blocks network)

Run a 5-line probe against the live ORATS API for SPY on 2024-07-15 using **both endpoints**:

```python
# Charles will run this for you if your env has no creds:
import httpx, os
token = os.environ["ORATS_TOKEN"]
# Endpoint 1: snapshot (current day)
r1 = httpx.get(f"https://api.orats.io/datav2/summaries", params={"ticker": "SPY", "token": token})
# Endpoint 2: historical, parameterized by tradeDate
r2 = httpx.get(f"https://api.orats.io/datav2/hist/summaries", params={"ticker": "SPY", "tradeDate": "2024-07-15", "token": token})
print("snapshot dlt25/dlt75:", r1.json()["data"][0].get("dlt25Iv30d"), r1.json()["data"][0].get("dlt75Iv30d"))
print("hist     dlt25/dlt75:", r2.json()["data"][0].get("dlt25Iv30d"), r2.json()["data"][0].get("dlt75Iv30d"))
```

If endpoint 2 returns values matching the historical parquet (±1e-4) and endpoint 1 returns the snapshot `-0.0397`, **Bug A is confirmed as endpoint-routing**. If endpoint 2 also returns ~0.024 with a sign that matches historical, **Bug B does not exist** and the entire 37× diff was Bug A alone — proceed to step 4 directly after fixing.

### Step 3 — Fix Bug A (historical-aware fetch in S_IV client)

**Constraint:** Do not touch `ORATS_BASE_URL`. Add a parallel historical fetch path.

Recommended shape (Lead-Platform decides exact API):

```python
# In S_IV/client.py — additive, no changes to existing live methods
_HIST_PATH = "/datav2/hist"   # new module-level constant, sibling to existing live path

class S_IVClient:
    def fetch(self, source: str, ticker: str, *, trade_date: date | None = None, ...):
        if trade_date is None:
            # existing live behavior — unchanged
            url = f"{ORATS_BASE_URL}/datav2/{source}"
            params = {"ticker": ticker, "token": self.token}
        else:
            # new historical path
            url = f"{ORATS_BASE_URL}{_HIST_PATH}/{source}"
            params = {"ticker": ticker, "tradeDate": trade_date.isoformat(), "token": self.token}
        # rest unchanged
```

Add unit tests in `tests/signals/S_IV/test_client_historical_path.py`:
- `trade_date=None` → live URL, no `tradeDate` param.
- `trade_date=date(2024,7,15)` → historical URL, `tradeDate=2024-07-15` param.
- Response parsing identical for both paths (same `_parse_summaries` consumer).

### Step 4 — Fix Bug B (column mapping + units) if it persists

Once Bug A is fixed, re-run the live-diff test. If `diff` is still ≥ 1e-4:

1. **Side-by-side dump.** Print the raw historical parquet row and the raw live API response row for SPY 2024-07-15, both filtered to the columns the formula uses (`dlt25Iv30d`, `dlt75Iv30d` at minimum). Compare:
   - Are the column names byte-identical? (`dlt25Iv30d` vs `delta25Iv30d` etc.)
   - Are the numeric values within 1e-6 before any normalization?
   - Are the units the same? (Both decimals, or one is percent-points?)
2. **Fix the path that's wrong.** If the historical parquet has the right values and the live path is mis-extracting, fix `S_IV/client.py` extraction. If the historical parquet has wrong values (sign flipped), fix `HistoricalMarketStateProvider.get()` column wiring.
3. **Do not duplicate the formula logic.** The volspread formula `dlt25Iv30d − dlt75Iv30d` should be computed in **one** place — the signal — consuming a `MarketState`. Both the live and historical providers must produce a `MarketState` with identical column semantics. If you find the formula being computed differently on the two sides, that's the bug.

### Step 5 — Re-run acceptance test

In real Terminal (sandbox blocks network):

```bash
set -a && source ~/.optionsrr/.env 2>/dev/null; set +a
AWS_PROFILE=optionsrr .venv/bin/pytest tests/data/marketstate/test_historical_provider_live_diff.py -v
```

Expected: `1 passed`. If still failing, halt per stop condition (3).

### Step 6 — Amend MASTER_LOG commit

The branch currently has commit `f42665b` whose subject says "PR #67 merged" before merge. Two options (Lead-Platform's call):

- **Option A (cleaner):** `git rebase -i` to drop `f42665b` from the branch. The MASTER_LOG entry will be re-added on `main` post-merge per the established Q.2.x pattern. Pros: branch contains only the actual work. Cons: history rewrite.
- **Option B (simpler):** Add a new commit on top of `f42665b` that rewords the MASTER_LOG entry to a status-neutral phrasing (e.g., "PR #67 — Phase 9 PR-Q.4 (MarketState v1.2.0 historical provider + LOCK-015) **ready to merge**"). On squash-merge, the MASTER_LOG row will collapse with the rest but the wording will read better.

Either works. Choose Option A if rebase doesn't introduce conflicts with the fix commits.

### Step 7 — Push, watch CI, await approval

- Push to `feat/marketstate-historical-provider`.
- Confirm CI 9/9 green (pre-existing 24 ship_metrics failures already verified as on `main`, dismiss those).
- Report back to Charles with:
  - PR #67 link
  - Latest commit SHA
  - Live-diff test output showing `diff < 1e-4`
  - Confirmation of trailer hygiene (`git log -1 --format=%B` shows no Claude/Generated-with lines on the new commits)
  - Note about whether Option A or B was chosen for the MASTER_LOG fix
- **Wait for explicit "merge it" before squash-merging.**

---

## 6. Out of scope (explicit)

- ❌ Rewriting the `HistoricalMarketStateProvider` from scratch — the existing provider is fine, only column mapping or units may need tweaking.
- ❌ Adding new signals or backtester orchestration — that's Q.5+.
- ❌ Modifying `ORATS_BASE_URL` (locked).
- ❌ Touching `tests/scripts/test_compute_ship_metrics.py` — those 24 failures pre-exist on `main`, not in scope.
- ❌ Polygon / ThetaData integration.
- ❌ Renaming `LOCK-015` — the additive bump can stay at LOCK-015 (Charles is renumbering the *promotion-gate* LOCK to LOCK-016 to resolve the collision).

---

## 7. Acceptance criteria (Definition of Done)

- [ ] `tests/data/marketstate/test_historical_provider_live_diff.py` passes locally with real `ORATS_TOKEN` + `AWS_PROFILE=optionsrr`, `diff < 1e-4`.
- [ ] CI 9/9 green on the branch.
- [ ] `S_IV/client.py` has historical-aware fetch path; `ORATS_BASE_URL` constant unchanged.
- [ ] `tests/signals/S_IV/test_client_historical_path.py` (new) covers both live and historical dispatches.
- [ ] No new test failures introduced; pre-existing 24 ship_metrics failures still present (no regression).
- [ ] All new commits trailer-clean.
- [ ] MASTER_LOG commit `f42665b` either dropped (Option A) or reworded (Option B).
- [ ] PR #67 description appended with: diagnosis summary, fix commits, live-diff test output showing actual `diff` value, list of files touched.
- [ ] Awaiting explicit "merge it" from Charles.

---

## 8. Post-merge

After Charles approves and Lead-Platform squash-merges:

- Append fresh row to `optionsr_logs/MASTER_LOG.md` on `main` with the **final** squash SHA and merged-tense wording:

```
| 2026-05-?? | PR-Q.4 (fixed) | <sha> | feat(marketstate): v1.2.0 historical provider — HistoricalMarketStateProvider + LOCK-015 additive bump; historical-aware S_IV.fetch dispatches on trade_date to /datav2/hist/summaries; column mapping verified; acceptance test SPY 2024-07-15 f4 live-vs-historical diff < 1e-4 (was 3.70e-03 pre-fix); CI 9/9 green; PR #67 — unblocks Q.5 / Q.6 / Q.7 and Strategy 005 build |
```

- Stage **only** `optionsr_logs/MASTER_LOG.md`. Leave the formatter drift alone.

---

## 9. Authority sources for ambiguity

If anything in §2 (root cause) or §4 (Bug B fix) is unclear:

1. **Live probe in real Terminal** (Charles will run if Lead-Platform's env lacks creds).
2. **`tests/signals/S_IV/fixtures/`** — golden response fixtures.
3. **`orats-api` skill** at `~/.agents/skills/orats/`.
4. **ORATS API docs**.
5. **PR-Q.4_Lead-Platform_prompt.md** original spec (in `handoffs/`).
