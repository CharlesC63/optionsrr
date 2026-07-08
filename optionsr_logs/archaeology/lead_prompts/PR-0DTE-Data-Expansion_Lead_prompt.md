# PR-0DTE-Data-Expansion — Massive intraday/options probe + backfill + capture gaps

**Branch:** `feat/0dte-data-expansion`
**Run AFTER PR #107 AND PR #108 merge** (branch off the post-#108 `main`).
**OPERATOR APPROVALS RECORDED (Cowork chat, "I approve all", 2026-06-04):**
1. **PR #108 merge pre-authorized** — if #108 is still open when you start, squash-merge it first (clean trailer-free message, same convention as #107), then branch off the updated `main`.
2. **Vendor-rule amendment APPROVED** — Task 3 (Massive options pilot) is UNGATED. See the vendor-rule note.
3. **Capture-scheduler install APPROVED** — folded into Task 1 below.
**AMENDED 2026-06-04:** the darkpool capture partition originally in Task 1 was shipped separately as **PR #108** (`fix/capture-darkpool-partition`, Cowork-verified: 34 SPY prints ≥50k on disk, print-identity dedup, fail-loud). **Do NOT re-implement it.** Task 1 below is now the **candles partition only**, mirroring #108's pattern.
**Goal:** close the two data gaps that currently cap the 0DTE program, using the **Massive.com REST API** the operator just enabled (skill at `.claude/skills/massive-api/SKILL.md` — READ IT FIRST; canonical docs `https://massive.com/docs/rest/llms.txt`). The operator's scalp requirements (typical hold 5–10 min, hard max 30–60 min) make these binding:
1. **Intraday history is too shallow** — UW serves ~6 RTH days of 1-min bars (2500-bar cap) and refuses SPX index OHLC; the 5–10 min hold tier cannot be backtested on that. Massive (already our equities-lake vendor) may serve **years of minute aggregates** and **I:SPX index bars**.
2. **Option PnL is a frozen-smile BSM approximation** (day-1 error: abs mean ≈6 SPX pts, ATM ≈7.6). Massive's options surface (per-contract aggregates + chain snapshots) may provide **real historical SPXW 0DTE contract bars** — turning approximated PnL into measured PnL.

**Instruments and data ONLY — no thesis/backtest/signal work.** No LOCK/charter/registry/`lock_manifest.txt` mutation.

---

## Vendor-rule note (read before Task 3)

The standing hard rule is "ORATS only, never Polygon/ThetaData" for options data. Massive options data was not contemplated when that rule was written; Massive is already the project's equities-lake vendor. Policy for this PR:
- **Equities/indices bars from Massive: unrestricted** (existing vendor, same asset class as the current lake).
- **Options data from Massive: OPERATOR-APPROVED 2026-06-04** ("I approve all", Cowork chat). The amended rule is: **options = ORATS (EOD smile/chains of record) + Massive (intraday per-contract bars)**. Polygon/ThetaData remain excluded. Record this as a formal vendor-rule amendment in the decision record (`ZERO_DTE_DATA_EXPANSION_2026-06-04.md`), quoting the operator approval and date. ORATS stays untouched as the EOD vendor of record (`ORATS_BASE_URL` unmodified).

## Tasks (in order)

0. **Massive entitlement probe (real calls — measure, don't assume).** Key: `MASSIVE_API_KEY` from env / `~/.optionsrr/.env` (never hardcode; fail loud if absent). Use the skill's llms.txt docs to get exact endpoint specs before coding. Build the matrix (PR body + decision record):
   - **Stocks aggregates:** SPY 1-minute custom bars — maximum lookback actually served (probe 30d / 1y / 2y / 5y), pagination via `next_url`, rate limits observed.
   - **Indices:** `I:SPX` aggregates — entitled? resolutions? depth? (If yes, the SPY×10 proxy can be retired for level-anchored work.)
   - **Options:** SPXW contract listing for a recent date; option chain snapshot; **per-contract minute aggregates** for one recent 0DTE contract — entitled or 403/upsell?
   - **Short volume / dark-pool-adjacent endpoints:** what exists vs UW's prints.
   - WebSocket entitlements (note only — no streaming work this PR).
1. **Capture daemon gap — candles partition only** (the darkpool partition is DONE in PR #108; do not touch it): extend `scripts/zero_dte/capture_spx.py` with
   - a **candles partition** — once daily (EOD run) append the day's SPY 1m + 5m bars (prefer Massive if Task 0 shows entitlement, else UW; document the choice). Dedup key: bar identity (ticker, resolution, bar timestamp) — mirror #108's print-identity (not snapshot-key) approach so re-runs collapse.
   Same append-only/idempotent/manifest/fail-loud pattern as the existing five partitions; **one real capture verified on disk**; dedup tests in `tests/zero_dte/` alongside `test_capture_darkpool.py`.
   **Also (operator-approved 2026-06-04): install the capture scheduler.** Load the committed launchd plist per `docs/zero_dte/CAPTURE_SETUP.md` (30-min RTH intraday + 16:05 ET EOD), verify with `launchctl list` that it is loaded, and confirm the next scheduled run lands in `capture_manifest.json`. Without this the data clock only ticks manually — and the darkpool partition needs the intraday cadence (UW serves a recent-window of prints; a lone EOD pull can miss early-session prints on heavy days). Record install status in the PR body.
2. **Massive minute-bar backfill (per entitlement):**
   - SPY 1-minute bars as deep as the subscription serves (target ≥2y) → `data/cache/intraday_massive/<TICKER>/<RES>/` partitioned parquet (gitignored), resumable pagination, integrity report (RTH sessions vs `exchange_calendars`, dup/gap counts).
   - If `I:SPX` is entitled: backfill SPX index 1m + 5m the same way and mark the SPY×10 proxy as fallback-only for level-anchored work (`load_spx_proxy_intraday` stays, still loudly flagged).
   - Extend `optionsr.data.intraday.load_intraday(ticker, resolution, source="auto")` to prefer the Massive store, falling back to the UW cache; ET-based RTH mask and fail-loud integrity guards reused; tests (hermetic, synthetic frames).
3. **(UNGATED — operator approved 2026-06-04, record the amendment) Massive options pilot:** backfill ONE month of SPXW 0DTE per-contract 1-minute aggregates for strikes within ±2% of spot → `data/cache/options_intraday/` (gitignored), plus `scripts/zero_dte/validate_pricer_vs_massive.py` comparing real contract bars against `zero_dte_pricer` marks — the pricer error model becomes measured, not assumed. If the entitlement probe shows options aggregates are NOT served by the subscription: document and skip (no silent substitution).
4. **Docs + record:** update `docs/zero_dte/DATA_FOUNDATION.md` (new access matrix, store layouts, which tier of the hold-grid {5,10,15,30,60m} is backtestable on what data) and write `optionsr_logs/decisions/ZERO_DTE_DATA_EXPANSION_2026-06-04.md` (probe matrix, vendor-rule status + operator answer if given, capture-gap closure, backfill inventory). `PROGRESS.md` + `MASTER_LOG.md`.

## Hard constraints
- **No thesis/backtest/signal work.** Loaders fail loud; nothing silently proxies or substitutes synthetic data.
- `MASSIVE_API_KEY` via env only. Do not modify `ORATS_BASE_URL`; ORATS remains the EOD options vendor of record — the approved amendment ADDS Massive intraday contract bars alongside it (it does not replace ORATS anywhere).
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; `ib_async` only.
- Respect Massive rate limits; persist pagination state so backfills are resumable.

## Done means
Branch pushed, PR vs `main`, 9/9 CI green: entitlement matrix reported; candles capture partition live with a verified real snapshot (darkpool already live via #108); minute-bar backfill landed per entitlement with integrity reports; loader extended + tested; options pilot done/skipped per the gate with the decision recorded; docs + decision record + logs updated; awaiting operator merge. **Deliverable: the deepest intraday history the subscriptions allow, flowing through one loader — so the 0DTE signal study's hold-grid tiers are backtestable on real data wherever possible.**

---
*Origin: operator scalp requirements (5–10 min typical / 30–60 max, 2026-06-04) + operator-provided `massive-api` skill (2026-06-04) + Cowork capture-gap findings (UW shallow dark-pool history; no darkpool/candles partitions in #106's store).*
