# PR-0DTE-Data-Foundation — Lead Prompt (SPX 0DTE capture + intraday data + pricer)

**Branch:** `feat/0dte-data-foundation`
**Run AFTER PR #105 (indicator fresh rebuild) merges.**
**Goal:** the data + instrumentation foundation for the operator's new track — a **DISCRETIONARY SPX 0DTE options system traded manually on thinkorswim**, built later on [the 13 clean-room indicators + incoming TrendSpider indicators]. This PR is **instruments and data ONLY — no thesis, no backtest, no signal work.** The binding constraint: our ORATS subscription is EOD, and 0DTE options expire the same day, so EOD chains cannot price them. Two prongs: **(A) start forward capture NOW** — every uncaptured trading day is validation history lost forever; **(B) build the documented approximation path** so backtesting can begin on what exists.

Operator decisions (2026-06-04, recorded — do not relitigate): underlying = **SPX only** (SPXW PM-settled 0DTE); structures (later PR) = both premium-selling and directional; data = approximate + capture. TrendSpider indicators arrive separately as screenshots — **out of scope here**. The `_0DTE` sleeve already exists in the 12-sleeve roster; this PR mutates **no** charter/registry/LOCK.

---

## Tasks (in order)

0. **Access probe (fail-loud report — measure, don't assume).** Build the access matrix and put it in the PR body + decision record:
   - **ORATS token:** does this subscription serve SPX (index) on the hist endpoints we use (strikes/monies/cores)? Any intraday/one-minute endpoints reachable? Try real calls; do NOT modify `ORATS_BASE_URL`.
   - **Unusual Whales:** is there a UW API token in the env (`~/.optionsrr/.env` — look for `UW_TOKEN`/similar) usable from standalone scripts, or is UW MCP-only (Cowork/Claude sessions)? What SPX intraday candle resolutions + lookback does it serve? SPX 0DTE option chains / GEX-by-strike / flow?
   - **Massive cache:** confirm SPX absent (23 ETFs only); SPY daily adjusted exists as proxy.
   If a needed surface is MCP-only, say so explicitly — the fallback is a scheduled Cowork capture task (operator decision), not silent omission.

1. **Forward-capture daemon — the clock-starter.** `scripts/zero_dte/capture_spx.py` + a scheduling artifact (launchd plist or cron line + `docs/zero_dte/CAPTURE_SETUP.md`):
   - Capture at/near each close — and intraday snapshots every 30 min RTH **if** Task 0 shows programmatic access: SPX spot; the 0DTE-expiry chain (strikes ±5% of spot: bid/ask/mid, IV, greeks, OI, volume); GEX by strike for that expiry; **dark-pool prints (SPY: price/size/timestamp) and flow alerts / market tide** if reachable — the operator's TrendSpider levels are dark-pool + options-flow based, so capture the raw feeds NOW so our transparent rebuilds accrue history from day one.
   - Append-only partitioned parquet under `data/capture/zero_dte/` (gitignored), explicit schema, idempotent re-runs, fail-loud integrity guard (schema drift, duplicate snapshots, session-gap log vs trading calendar), and `capture_manifest.json` recording every run.
   - Source preference per the probe: ORATS for chains if it serves SPX; UW otherwise; document the choice.
   - **Verify one real snapshot lands on disk before the PR is done; log the capture start date in the decision record (the "data clock" date).**

2. **Intraday underlying history backfill.** Pull the maximum available SPX intraday candles (resolution per probe; target ≤15-min, accept what exists, likely ~1y). If SPX index candles are unavailable, use SPY intraday with a documented ratio splice as proxy (state the basis-risk caveat loudly). Store under `data/cache/intraday/` (gitignored) behind a loader `optionsr.data.intraday.load_intraday(ticker)` with fail-loud guards: session-time validation, gap detection vs the trading calendar, duplicate-bar rejection. Integrity report in the PR body.

3. **0DTE pricing-approximation module** `src/optionsr/sims/zero_dte_pricer.py` (instrument only):
   - Inputs: intraday spot path + the prior EOD ORATS smile for the expiry (IV interpolated by strike/moneyness), time-to-expiry decaying intraday, rate from ORATS.
   - Black-Scholes reprice of any SPX 0DTE leg/vertical/fly/condor at any intraday timestamp; cash settlement at the 4:00 ET close (SPXW PM-settled — document).
   - **LIMITATIONS section in the docstring:** frozen-smile assumption (no intraday IV dynamics) — vol-spike/crush days will misprice, and that is precisely what the Task-1 capture exists to quantify. No tuning to "fix" it here.
   - **Validation hook:** `scripts/zero_dte/validate_pricer.py` — as captured real chains accrue, compare pricer marks vs captured mids and report the error distribution. The error model is a deliverable of the NEXT PR, not a blocker for this one.
   - Hand-computed unit tests: BSM core (known values), put-call parity, monotonicity in strike, terminal-payoff convergence as t→expiry, smile interpolation edge cases.

4. **Docs + record.** `docs/zero_dte/DATA_FOUNDATION.md` (what exists / what's captured / what's approximated / error-model plan) and `optionsr_logs/decisions/ZERO_DTE_DATA_FOUNDATION_2026-06-04.md`: operator pivot recorded (discretionary SPX 0DTE track activated; daily trend-direction family stays closed — this is a new intraday family; no advancement claims), access matrix, capture start date, approximation contract.

## Hard constraints
- **No thesis/backtest/signal work** — any "does it predict?" question is out of scope for this PR.
- ORATS only among paid options vendors (never Polygon/ThetaData); UW via existing access; do not modify `S_IV/client.py` `ORATS_BASE_URL`.
- All new loaders fail loud; nothing silently proxies SPX with SPY — proxy use must be flagged in the data and the docs.
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; `ib_async` only.
- Touch no LOCK/charter/registry/`lock_manifest.txt`.

## Done means
Branch pushed, PR vs `main`, 9/9 CI green, access matrix reported, capture daemon installed with a real first snapshot verified on disk + scheduling documented, intraday backfill landed with integrity report, pricer + hand-computed tests green, docs + decision record written, `PROGRESS.md`/`MASTER_LOG.md` updated, awaiting operator merge. **The deliverable is a running data clock + an honest pricing instrument — the foundation for the pre-registered 0DTE signal study that follows.**

---
*Origin: operator pivot 2026-06-03/04 — discretionary SPX 0DTE system on TOS from [13 tos indicators + TrendSpider uploads]; operator chose SPX-only / screenshots+settings / approximate+capture / both structures. Queued after this: PR-TrendSpider-Indicators (post-upload, incl. intraday branches of the 13 from the originals), then the pre-registered 0DTE signal study.*
