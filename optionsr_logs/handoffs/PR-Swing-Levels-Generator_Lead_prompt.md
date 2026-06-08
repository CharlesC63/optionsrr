# PR-Swing-Levels-Generator — daily-canonical TOS swing study (companion to the 0DTE levels generator)

**Branch:** `feat/swing-levels-generator`
**Run AFTER PR #111 merges** (independent of the confluence study; either order, one at a time).
**Instruments/tooling only — no thesis, no backtest claims, no charter/LOCK/registry mutation.**
Operator request 2026-06-05: a swing-mode companion to `generate_tos_levels.py` so the same
morning-paste workflow covers multi-day trading.

## Task 1 — `--swing` mode for `scripts/zero_dte/generate_tos_levels.py` (or a sibling script if cleaner)

Compute and emit a **swing** TOS study + CSV (`data/tos/OptionsRR_SPX_Swing_YYYY-MM-DD.{ts,csv}`):

1. **Daily SPX series** (≥ 300 sessions, fail-loud if unavailable): use the documented daily
   source of record already in the repo (ORATS dailies OHLC for SPX, or the Massive I:SPX
   daily store) — pin the choice + provenance in the file header. No SPY×10 for levels.
2. **Daily-canonical indicator states** — run the 13 `tos` indicators (their native daily
   form) on that series and emit the CURRENT state line per indicator as ThinkScript
   labels (e.g., `AddLabel(yes, "TM: bull cross 3d ago", ...)`) for the chart header:
   trend direction, squeeze on/off, RAF state, pivot levels, swing levels, cloud side.
   **Honest label (mandatory, in the generated header): these daily states are
   UNVALIDATED as swing signals — context/charting tools, not triggers.**
3. **Multi-day positioning levels** as horizontal plots + touch alerts: **S&P-complex
   COMBO walls + flip** — aggregate UW GEX-by-strike across **SPX + SPY + XSP**, mapped to
   SPX-equivalent strikes (SPY × live ratio, XSP × 10; 5-pt bins; $-GEX summed — the
   SpotGamma "Combos" approach, operator-requested 2026-06-05; label legs included and
   degrade gracefully if SPY/XSP fetch fails) — plus SPX-only walls, max pain for the next
   WEEKLY and MONTHLY expiries, the top-3 |GEX| key gamma strikes, KDE S/R computed on
   DAILY bars (canonical `KdeSupportResistance`, daily frame), and the **biggest gamma
   roll-off date** as a vertical-line annotation comment.
4. Same fail-loud capture-staleness guards as the 0DTE mode; console summary table.

## Task 2 — tests + docs
Hermetic tests mirroring `test_generate_tos_levels.py` (synthetic daily frames; golden
swing `.ts` under `tests/zero_dte/golden/`); extend `DISCRETIONARY_PLAYBOOK.md` with a
short **Swing appendix**: weekly cadence (regenerate Monday pre-open + after any >1.5%
day), how the swing study pairs with the dashboard's Swing tab, and the honest-label
restatement (only the KDE-at-open 0DTE cell is validated; swing signals are context until
a future pre-registered study says otherwise).

## Task 3 — logs + PR
PROGRESS/MASTER_LOG; 9/9 CI green; no Claude trailers; "advancement gate" terminology.

## Done means
`--swing` emits a valid dated TOS study with daily indicator state labels + multi-day
levels + alerts, golden-tested; playbook appendix added; PR vs `main` green; awaiting
operator merge.

---
*Origin: operator 2026-06-05 "yes" to the swing companion; builds on #111's generator and
the daily-canonical `tos` layer (#105).*
