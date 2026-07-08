# PR-0DTE-Discretionary-Package — KDE-centered TOS deliverables + scheduler repair

**Branch:** `feat/0dte-discretionary-package`
**Run AFTER PR #110 merges** (verify `gh pr view 110` shows MERGED; branch off updated `main`).
**Operator decision (2026-06-04, recorded):** after the study's FAIL verdict, the
discretionary deliverables are the **KDE-centered package** — port/deliver KDE S/R to
thinkorswim and build the playbook around the one validated underlying edge
(KdeSupportResistance LONG / OPEN window: path-IC 0.045, hit-rate 0.73, p≈1e-10 on 2y —
see `ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md`). **Honest labeling is mandatory
everywhere:** the underlying edge is validated; the 0DTE option-structure expression
FAILED the four-metric gate net of costs (net Sharpe −4…−18 at N=844). Discretionary
trading differs only in structure/fill control — the playbook must say so plainly.
No new thesis claims; no backtests; no charter/LOCK/registry/`lock_manifest.txt` mutation.

## Task 0 — preflight
Verify #110 MERGED; read the results + prereg decision records and
`docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md` §5 (dashboard guidance spec).

## Task 1 — KDE levels → thinkorswim (generated-levels pattern)
ThinkScript cannot run the KDE computation (per the earlier roster decision: KDE/flip/
walls are levels-as-alerts). Build:
1. `scripts/zero_dte/generate_tos_levels.py` — pre-open (or on demand) computes today's
   KDE S/R levels with the EXACT `optionsr.indicators.tsp.KdeSupportResistance` on
   I:SPX 5m (`load_intraday`, `source="auto"`), plus gamma flip / call & put walls /
   max pain from the latest capture-store GEX + chain partitions (fail loud if the
   capture store has no fresh data — never fabricate), and writes:
   - `data/tos/SPX_levels_YYYY-MM-DD.csv` (level, kind, strength) — gitignored;
   - **a generated ThinkScript study** `data/tos/OptionsRR_SPX_Levels_YYYY-MM-DD.ts`
     with the levels hardcoded as plots + `Alert()` conditions on touch — the user
     pastes it into TOS once each morning (document the 60-second routine);
   - a console summary table.
2. Hermetic tests (synthetic frames; golden ThinkScript output string).
3. The generated study header must carry the honest label: "KDE underlying edge
   validated (study 2026-06-04); option-structure backtest FAILED net of costs;
   levels are estimates."

## Task 2 — discretionary playbook + paper protocol (the operator-facing doc)
`docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`:
- **The setup (the validated cell):** OPEN window (09:30–10:15 ET) KDE-support touch,
  LONG side; entry on touch-and-hold; invalidation = entry-bar low breach (the study's
  exit rule); time tiers 5–10 min (validated cells: 5m and 60m holds — both reported).
- **Flow confirmation:** consult the dashboard playbook card — take the setup only when
  the flow state is CONFIRMING or FLAT (never against AMPLIFYING-divergent tape); session
  windows incl. power-hour rules per the dashboard spec.
- **Structure guidance (honest):** the study's debit/credit verticals LOST net of
  spread-crossing at these holds. State the three discretionary options with the math:
  (a) delta-1 expression (SPY shares / micro futures) preserves the raw edge;
  (b) 0DTE options ONLY with patient limit fills well inside the spread — crossing wide
  spreads re-creates the backtest failure; (c) skip the trade when the ATM half-spread
  exceeds the calibrated $0.15 reference materially.
- **Paper protocol (pre-declared, binding):** minimum **N=30** setups logged before any
  judgement; kill criteria: hit-rate < 55% at N≥30 OR cumulative net P&L < 0 at N≥30;
  log template CSV (`data/paper/trades.csv` schema: date, entry_ts, level, fill, exit_ts,
  exit_reason, structure, gross, fees, net, flow_state, notes); weekly review appends the
  Tier-F daily scorecards. Advancement of ANYTHING remains a separate operator decision.

## Task 3 — capture scheduler REPAIR (urgent; cron failed on day 1)
Evidence: `capture_verify.log` FAIL; manifest stuck at runs=4 through the close —
the entire 2026-06-04 intraday cadence was missed (macOS cron skips jobs missed during
sleep; FDA also suspect).
1. **Recover today:** immediately run the EOD capture manually
   (`capture_spx.py --eod`) — recovers today's ORATS chain, SPY candles, darkpool tape,
   EOD GEX. Verify rows landed (manifest + partition row counts).
2. **Diagnose:** check `pmset -g` (sleep settings), whether `/usr/sbin/cron` has Full
   Disk Access, and `capture.log` for any partial attempts. Record findings.
3. **Migrate to launchd (laptop-proof):** replace the cron approach with an expanded
   `com.optionsrr.zerodte.capture.plist` carrying StartCalendarInterval entries for
   every RTH half-hour (09:30→15:30) + 16:05 EOD (separate label or argument switch) —
   launchd FIRES MISSED EVENTS ON WAKE, cron does not. Install to `~/Library/
   LaunchAgents`, `launchctl load`, verify with `launchctl list`, and **force one test
   fire** (`launchctl start <label>`) proving a scheduler-initiated run writes to the
   manifest. Remove the now-redundant cron capture lines (keep a comment pointing to
   launchd). Update `CAPTURE_SETUP.md` to make launchd the primary path with the sleep
   caveat documented.
4. Done means: a SCHEDULER-INITIATED run is visible in `capture_manifest.json`.

## Task 4 — logs
PROGRESS.md + MASTER_LOG.md; decision record only if any scope decision arises (the
operator's KDE-centered choice is already recorded here and in the results record).

## Hard constraints
Honest labels (validated underlying edge vs FAILED option expression — never blur);
no new predictive claims; options data ORATS-only; `ib_async` only; no Claude trailers;
"advancement gate" terminology; 9/9 CI green; hermetic tests for everything testable.

## Done means
Branch pushed, PR vs `main`, 9/9 CI green: levels generator + generated TOS study with
alerts + tests; playbook with pre-declared paper protocol; today's EOD recovered;
launchd scheduler installed with an OBSERVED scheduler-initiated manifest write; docs +
logs updated; awaiting operator merge.

---
*Origin: operator deliverable decision after the #110 FAIL verdict + day-1 capture
scheduler failure (2026-06-04). The validated KDE edge and all numbers cite
`ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md`.*
