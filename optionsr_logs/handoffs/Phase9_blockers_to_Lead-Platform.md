---
from: lead-a
to: lead-platform
date: 2026-05-21
phase: 9
sleeve: A v0.1.0
status: blocking-preflight
---

# Phase 9 Sleeve A — Lead-Platform blocker (preflight STOP)

## Summary

The 113 per-ticker feature-registry files under `feature_registry/per_ticker/*.yaml` all carry an empty `frac_diff: {}` block. The Phase 9 Sleeve A kickoff prompt (`optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`) says "Frac-diff `d` per ticker from `feature_registry/per_ticker/`. Re-fit only if a ticker has no entry; otherwise read-only" — but with 100% empty entries, that clause flips Sleeve A's first run from a read-only consumer into a 113-ticker fitter. That has cross-sleeve consequences: whichever sleeve runs first writes a `d` per ticker, and every subsequent sleeve then either inherits those values or fits its own copy, with no shared algorithm pinned anywhere. The kickoff prompt's STOP rule ("Any required input file is missing or stale — ask before writing ship-run JSON") surfaced this at Lead-A preflight on 2026-05-21. This is a Lead-Platform ownership decision because the answer affects every future strategy sleeve, not just Sleeve A.

---

## Blocker C — per-ticker `frac_diff: d` ownership decision

### Files involved

- `feature_registry/per_ticker/*.yaml` — all 113 files; each currently carries `frac_diff: {}`.
- `src/optionsr/lib/afml/frac_diff.py` — the fitter implementation (already exists).
- `scripts/fit_per_ticker_d.py` — does NOT exist; would only be authored if Option (ii) is selected (see below).
- A new `LOCK-NN.md` would be authored only if Option (ii) is selected.

### What the kickoff prompt + Manual assume

- Phase 9 kickoff prompt, §"Pipeline (AFML §5, LOCKED)":
  > "**Frac-diff `d`:** per-ticker from `feature_registry/per_ticker/`. Re-fit only if a ticker has no entry; otherwise read-only."
- Manual §5 (AFML methodology) treats the per-ticker `d` as a stationarity hyperparameter fitted once per ticker per universe-version and read-only thereafter. The fit minimises ADF p-value subject to a memory-preservation constraint (FFD threshold).

The kickoff prompt's clause permits a sleeve-local re-fit on cold cache. It does not specify whether that re-fit is the canonical fit or a one-shot. Two readings:

| Reading | Implication |
|---|---|
| Sleeve-local re-fit IS canonical | First sleeve writes `d`; later sleeves consume. Risk: ordering-dependent canonical values; the first sleeve's CPCV geometry and bar-volume profile shape `d` for every later sleeve. |
| Sleeve-local re-fit is one-shot only | Each sleeve fits its own `d`; per-ticker yamls are populated post-hoc by a separate dedicated script. No ordering risk, but the yamls become a write target shared by many sleeves with no LOCK. |

Neither reading is unambiguous from the text on its own.

### What is actually on disk

- All 113 files match this template (sampled: `AAPL.yaml`, `SPY.yaml`, `NVDA.yaml`):
  ```yaml
  ticker: <TICKER>
  universe_version: v1-2026-05
  last_updated: '2026-05-17'
  frac_diff: {}
  calibration: {}
  regime_tags: {}
  ```
- `src/optionsr/lib/afml/frac_diff.py` exists with a fitter implementation; it is unit-tested but has no canonical caller wired to `feature_registry/per_ticker/`.

### The decision Lead-Platform makes

**Option (i): Sleeve subagent re-fits `d` on cold cache.**

- The Phase 9 Sleeve A subagent calls `optionsr.lib.afml.frac_diff.fit_d_for_ticker(ticker, bars)` for each of the 113 tickers during data-prep. It writes the fitted `d` back into `feature_registry/per_ticker/<TICKER>.yaml`'s `frac_diff` block. Later sleeves read it.
- **Pros:** zero new infrastructure; the kickoff-prompt clause is honoured literally; existing `frac_diff.py` is the canonical fitter.
- **Cons:** the first sleeve's bar-construction parameters (dollar threshold, alpha cutoffs, training window) silently become the canonical inputs to the fit. Sleeve A uses dollar bars on a particular threshold per ticker; Sleeve 0DTE-Dir later wants the same `d` but on 1-minute bars, and the values are skewed. Worse: if Sleeve A is later re-run after a config drift, it overwrites the canonical `d` without anyone noticing, silently shifting every downstream sleeve's stationarity.
- **Cons:** no LOCK pins the fit algorithm (FFD threshold, ADF p-value cutoff, search grid for `d`), so any Quants lead can fit it differently next time.

**Option (ii): Dedicated `scripts/fit_per_ticker_d.py` owns pre-population.**

- Lead-Platform authors `scripts/fit_per_ticker_d.py` that reads `config/universe.yaml`, pulls historical bars from the ORATS backfill (Blocker B prerequisite — see `Phase9_blockers_to_Lead-Infra.md`), fits `d` per ticker with locked parameters (ADF p-value ≤ 0.01, FFD threshold = 1e-5, search grid `np.linspace(0, 1, 41)`), and writes results back into the yamls. `scripts/fit_per_ticker_d.py` becomes the **sole legal writer** to the `frac_diff:` block, parallel to `scripts/promote.py` for `models/registry.yaml` (LOCK-002) and `scripts/log_trial.py` for the trial manifest (proposed LOCK-011, see Lead-Infra handoff).
- A new LOCK pins the fit algorithm and the sole-writer rule. CI guard added to `per_ticker_lint.py` (already exists at `scripts/per_ticker_lint.py`) to reject any PR that mutates `frac_diff:` without the `X-Frac-Diff-Fit-By: fit_per_ticker_d.py` git trailer.
- **Pros:** ordering-independent; canonical `d` is universe-version-bound and reproducible; LOCK prevents drift; CI enforces. Sleeves become read-only consumers as the kickoff prompt clause originally implied.
- **Cons:** one more script to author and gate. Requires Blocker B (ORATS backfill) to be cleared first, since the fitter needs bars. Sleeve A is delayed by one Lead-Platform PR.

### Lead-A recommendation (advisory only — Lead-Platform decides)

**Option (ii).** Three reasons:

1. The kickoff prompt's clause "Re-fit only if a ticker has no entry; otherwise read-only" reads cleaner as "the sleeve is a read-only consumer; somebody else populates the yamls." Option (i) requires reading the clause as "the first sleeve, by accident of ordering, becomes the canonical fitter." The text does not say that.
2. The pattern of sole-legal-writer-plus-LOCK is already established twice in OptionsRR: LOCK-002 for `models/registry.yaml` via `scripts/promote.py`, and the proposed LOCK-011 for the trial manifest via `scripts/log_trial.py`. Per-ticker `d` is a third write target with the same shape — auditable, ordering-sensitive, cross-guild-consumed. Treating it the same way reduces conceptual surface area.
3. Sleeve A is the template every other sleeve copies (Manual §10 Phase 9). If Sleeve A writes its own `d` values, every later sleeve copies that pattern — and the first time two sleeves disagree, there is no LOCK to point to.

The cost is one additional Lead-Platform PR before Sleeve A runs. Given Blocker B already requires the ORATS backfill to land first (handed to Lead-Infra), the calendar cost is small: `scripts/fit_per_ticker_d.py` can be authored in parallel with the backfill and executed once the backfill completes.

### LOCK implications

If Option (i): no LOCK strictly required, but Lead-Platform should consider authoring one anyway to pin the fit algorithm so different Quants leads do not fit different `d` values.

If Option (ii) (recommended): new LOCK required (call it LOCK-012 if LOCK-011 lands first for the trial manifest). Pins:
- `scripts/fit_per_ticker_d.py` is the sole legal writer to the `frac_diff:` block of any `feature_registry/per_ticker/*.yaml`.
- Fit algorithm parameters (ADF p-value cutoff, FFD threshold, search grid, training-window start/end).
- Universe-version binding: `frac_diff` values are valid only for the `universe_version` field in the same yaml; a new universe version requires a re-fit.
- CI enforcement via a git trailer (`X-Frac-Diff-Fit-By: fit_per_ticker_d.py`) parallel to `X-Promoted-By` (LOCK-002) and the proposed `X-Trial-Logged-By` (LOCK-011).

### Acceptance criteria

Lead-A re-runs the kickoff-prompt preflight checklist after Lead-Platform's decision lands; the "per-ticker frac-diff" line passes iff:

- A decision is recorded in `optionsr_logs/decisions/` (LOCK file if Option (ii), an ADR if Option (i)) and references this handoff.
- If Option (ii): `scripts/fit_per_ticker_d.py` exists; running it (after Blocker B's ORATS backfill is in place) populates all 113 yamls' `frac_diff:` blocks with real values; `scripts/per_ticker_lint.py` exits 0.
- If Option (i): the kickoff prompt is amended to say "Sleeve A subagent fits `d` per ticker on first run and writes it back" so future sleeves do not re-litigate.
- Sleeve A subagent (Lead-A) can read the per-ticker `d` values during data-prep without writing them (Option (ii)), or has explicit authorisation to write them (Option (i)).

---

## Source-of-truth references

- Phase 9 Lead-A kickoff prompt: `optionsr_logs/handoffs/Phase9_Lead-A_kickoff_prompt.md`
- Companion handoff to Lead-Infra (Blockers A + B): `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Infra.md`
- Manual §5 (AFML methodology, frac-diff stationarity treatment): `docs/manual/OptionsRR_CLAUDE_MANUAL.md`
- Manual §10 Phase 9 (Sleeve A end-to-end): `docs/manual/OptionsRR_CLAUDE_MANUAL.md` lines 995-1044
- LOCK-002 (registry write-path; precedent for sole-legal-writer pattern): `optionsr_logs/decisions/LOCK-002.md`
- LOCK-009 (113-ticker universe; binds `universe_version: v1-2026-05` in the yamls): `optionsr_logs/decisions/LOCK-009.md`
- Existing fitter implementation: `src/optionsr/lib/afml/frac_diff.py`
- Existing per-ticker lint: `scripts/per_ticker_lint.py`
