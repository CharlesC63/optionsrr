> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

---
from: lead-a
date: 2026-05-21
phase: 9
sleeve: A v0.1.0
status: blocking-preflight
---

# Phase 9 Sleeve A v0.1.0 — Preflight summary

## Outcome

**STOPPED at preflight on 2026-05-21.** Five hard blockers surfaced. No worktree was created, no trial-counter N was burned, no cemetery row was written. Three handoff notes (this one + two recipient handoffs) land the blocker queue durably on `main` so Lead-Infra and Lead-Platform can be spawned against them.

| # | Blocker | Owner | Suggested PR |
|---|---|---|---|
| 1 | `scripts/log_trial.py` + trial manifest init + LOCK-011 | Lead-Infra | PR-Q.0.1 |
| 2 | Backfill 34 missing ORATS tickers (2015-01-01 → present) | Lead-Infra | PR-Q.0.2 |
| 3 | Per-ticker `frac_diff: d` ownership decision + new LOCK | Lead-Platform | PR-Q.0.3 |
| 4a+4b | Bucket canonicalization migration + LOCK-012 | Lead-Platform | PR-Q.0.4 |
| 5 | Author LOCK-009 file (or amend `config/universe.yaml` header) | Lead-Infra | PR-Q.0.5 |

Detail per blocker is in `Phase9_blockers_to_Lead-Infra.md` (1, 2, 5) and `Phase9_blockers_to_Lead-Platform.md` (3, 4a, 4b).

---

## PASSED — 12 preflight items

1. **`main` head SHA chain.** Last 11 squashes match the kickoff-prompt's expected SHAs: PR-P.2.6 = `690b550`, PR-cal-dep = `60ec269`, PR-P.2.5 = `b821528`, PR-P.2.4 = `9956847`, PR-P.2.3.b.1 = `51b122d`, PR-P.2.3.b = `e0b53c9`, PR-P.2.3 = `6391c89`, PR-P.2.2 = `70ac847`, PR-P.2.1.a = `ce1d52d`, plus the precursors. Verified via `git log --oneline -20`.

2. **`scripts/promote.py --help`** exposes both `--artifact-sha256` and `--per-fold-metrics` flags, plus `--amend` (PR-P.2.1.0.1).

3. **`src/optionsr/agents/regime.py`** no longer contains `_REGIME_V0_1_0_ARTIFACT_SHA256` (PR-P.2.2 retirement of hardcoded sha256 manifest verified by grep).

4. **`src/optionsr/contracts.py` MarketState v1.1.0**: fields `spy_logret_lag1`, `vix_slope`, `gex_total`, `gex_cp_ratio`, `is_holiday`, `session`, plus availability flags `vix_slope_available` and `gex_available`, present at lines 89-144 (PR-P.2.3).

5. **`src/optionsr/data/market_state_producer.py`** exists and is wired to live ORATS (`/tickers`, `/cores`, `/hist/dailies` endpoints) + Unusual Whales (`UwClient` GEX) via real HTTP calls. **No zero-imputation regression on PR-P.2.3.b** — the producer fills MarketState with live values.

6. **`pyproject.toml`** line 31 lists `exchange-calendars>=4.5,<5.0` (PEP 508 hyphen-normalized form; equivalent to the kickoff prompt's `exchange_calendars`). PR-cal-dep merged. `uv run python -c "import exchange_calendars; print(exchange_calendars.__version__)"` returns `4.13.2`.

7. **`models/registry.yaml.current_paper.regime_v0_1_0.per_fold_metrics.agreement_pct_by_fold`** carries 24 floats (PR-P.2.5 backfill verified).

8. **LOCK-006 §3** in `optionsr_logs/decisions/LOCK-006.md` shows the three-tier disagreement handling: PASS ≥70% / SOFT 60–69 / HARD <60%, with Monitor Agent emission semantics (PR-P.2.4 wording).

9. **AFML primitives** complete under `src/optionsr/lib/afml/`: `bars.py`, `cpcv.py`, `dsr.py`, `frac_diff.py`, `importance.py`, `labels.py`, `minbtl.py`, `pbo.py`, `weights.py`.

10. **9 indicators** under `src/optionsr/indicators/` including `ema_fib_stack.py` with the `bull_aligned` field that Sleeve A's primary-side rule depends on.

11. **6 signal sleeves** under `src/optionsr/signals/`: `S_DP`, `S_FLOW` (with f8 + f9), `S_GEX` (with f7), `S_IV` (with f1–f5, f5a–f5e), `S_NETP`, `S_SM`. Lead-A owns S-IV and S-FLOW.

12. **113 per-ticker yaml files** under `feature_registry/per_ticker/`. Roster count matches LOCK-009 expectation. (Content is incomplete — see Blocker 3.)

---

## FAILED — 5 hard blockers

### Blocker 1: trial manifest + `scripts/log_trial.py` (Lead-Infra)

- `scripts/log_trial.py` absent.
- Trial manifest file absent at both candidate paths (`data/trial_manifest.txt` per kickoff prompt; `optionsr_logs/trial_manifest.json` per Manual §5 line 906).
- DSR cannot be computed against a real `N` for Sleeve A's ship-rule eval.

### Blocker 2: 34 ORATS tickers missing from canonical bucket (Lead-Infra)

- LOCK-009 universe = 113 tickers. 79 are present in `s3://optionsr-research-raw-2026/orats_data/` (singular `r`); all 79 are in-universe. **34 are absent from both buckets.**
- Canonical bucket per kickoff prompt + Manual §10 = `s3://optionsrr-orats-569016464204/` (double `r`) — empty.
- The 34 missing tickers (verbatim, grouped):

| Group | Count | Tickers |
|---|---|---|
| Index ETFs | 3 | SPY QQQ IWM |
| Mega-cap singles | 7 | AAPL AMZN GOOGL META MSFT NVDA TSLA |
| Sector ETFs | 10 | XLB XLE XLF XLI XLK XLP XLRE XLU XLV XLY |
| Macro ETFs | 4 | GLD TLT USO UUP |
| Vol ETFs | 2 | UVXY VXX |
| Other large-caps | 8 | BRKB HD JPM MSTR SMCI UNH V XOM |
| **Total** | **34** | |

- The missing list contains the heaviest-weight names in any volume-weighted aggregate (SPY, QQQ, NVDA, TSLA, AAPL). Sleeve A cannot run honestly on the available 79.

### Blocker 3: per-ticker `frac_diff: d` ownership decision (Lead-Platform)

- All 113 files at `feature_registry/per_ticker/*.yaml` carry `frac_diff: {}`.
- Kickoff prompt clause "Re-fit only if a ticker has no entry; otherwise read-only" is ambiguous between sleeve-local fitting and centralized pre-population.
- Decision affects every future strategy sleeve, not just Sleeve A. Lead-A advisory: centralized `scripts/fit_per_ticker_d.py` + new LOCK. Lead-Platform makes the call.

### Blocker 4a + 4b: bucket canonicalization + LOCK-012 (Lead-Platform)

- Data lives in singular-`r` bucket; documentation references double-`r` bucket; both cannot be canonical.
- Lead-A recommendation: migrate singular → double (preserves all upstream doc references; aligns with `optionsrr-models-569016464204` naming convention).
- LOCK-012 reserved-pending to codify the choice. Lead-Platform claims actual number on author.

### Blocker 5: LOCK-009 file authorship (Lead-Infra)

- `config/universe.yaml` header self-declares "NOT YET locked under a LOCK file — LOCK-009 candidate before Phase 9".
- A file `LOCK-009.md` IS present in `optionsr_logs/decisions/`, but the header text in `config/universe.yaml` contradicts that. One of the two is wrong.
- Subtle: PRs that "reference LOCK-009" may be citing a phantom — Lead-Infra must inspect the file content and either amend `config/universe.yaml` header (if LOCK-009.md is correct) or author/replace LOCK-009.md (if it is a placeholder).
- Universe sha256 to codify: `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`.

---

## Soft cleanup items (NOT blockers — do not gate Phase 9)

These are cosmetic / hygiene items. Whoever opens the next PR in the area can sweep them. Listed here so the queue is visible.

1. **Stale persona reference to `src/optionsr/lib/standardizer.py`.** The Lead-A persona file `.claude/agents/lead-a.md` (and / or the Phase 9 kickoff prompt) references this module. The module does not exist as source code — `standardizer.pkl` is an S3 pickle pulled by `agents/regime.py`. Lead-Platform should amend whichever file carries the stale reference. Cosmetic; does not block Sleeve A.

2. **Finder-duplicate files** to delete:
   - `optionsr_logs/decisions/LOCK-009 2.md`
   - `scripts/compute_ship_metrics 2.py`
   - `scripts/per_ticker_lint 2.py`
   Recommend deleting in whichever PR first touches each directory. (Blocker 5's PR is a natural place to delete `LOCK-009 2.md`.)

3. **Lead-A persona file's "Inputs (fixed)" section** is partly stale: it says "40 tickers from `config/universe.yaml`" and "Purged CPCV 6×2, embargo 1%". The Phase 9 kickoff prompt explicitly OVERRIDES with 113 tickers + `PurgedCPCV(n_splits=8, test_groups=2, embargo_bars=10)`. Persona file should be amended to match the kickoff prompt or to defer to it explicitly.

4. **Working-tree formatter drift** on `main`: approximately 50 files carry uncommitted formatter changes (touched M files in `src/optionsr/`, `scripts/`, `tests/`). Lead-A did NOT touch these in this preflight; they pre-date the session. Whoever owns code formatting cleanup can sweep them.

---

## What Lead-A did NOT do (intentionally)

- Did NOT create `worktrees/sleeve-A-v0.1.0/`. No worktree means no `feat/sleeve-A-v0_1_0` branch, no spurious commits attributed to a stillborn Sleeve A run.
- Did NOT increment the trial manifest N. Cannot honestly increment what does not exist; and even if Blocker 1 were cleared, Phase 9 has not run a backtest worth counting.
- Did NOT write a cemetery row. Cemetery rows record dead hypotheses; "infrastructure not ready" is not a dead hypothesis.
- Did NOT spawn Lead-Infra or Lead-Platform subagents. That is Charles's call.
- Did NOT touch `config/universe.yaml`, `config/costs.yaml`, `src/optionsr/contracts.py`, or any file in `src/optionsr/agents/**` or `infra/**`. All inside the LOCK-001 deny list for Lead-A.

---

## What happens next

1. Charles spawns Lead-Infra against Blockers 1, 2, 5 (referencing `Phase9_blockers_to_Lead-Infra.md`).
2. Charles spawns Lead-Platform against Blockers 3, 4a, 4b (referencing `Phase9_blockers_to_Lead-Platform.md`). Note 4a precedes Blocker 2 in the critical path.
3. As each blocker PR merges, Lead-A re-runs the kickoff-prompt preflight on the relevant item.
4. When all 5 blockers PASS preflight, Lead-A re-pastes the Phase 9 kickoff prompt and runs Sleeve A v0.1.0 end-to-end.

---

## Source-of-truth references

- Phase 9 Lead-A kickoff prompt: `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`
- Manual §5 (AFML methodology): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 906, 541, 341
- Manual §10 Phase 9: `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 995-1044
- LOCK-002 (sole-legal-writer pattern precedent): `optionsr_logs/decisions/LOCK-002.md`
- LOCK-009 universe sha256: `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`
- Recipient handoffs: `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Infra.md`, `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Platform.md`
