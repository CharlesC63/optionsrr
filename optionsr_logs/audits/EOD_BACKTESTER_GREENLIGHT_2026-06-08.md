# EOD Backtester Green-Light Verification — 2026-06-08

**Verdict: GREEN** — the EOD backtester machinery is sound on the S3 research lake. The
strategy_005 VRP/IC pipeline runs end-to-end over the lake, the four-metric advancement
gate routes through the canonical `lib/afml/gates.py::stage_b_gate`, the run is
well-powered, and an independent Auditor replicated every headline number from raw
parquet. **The chain's PR-3 precondition is satisfied** (the autonomous research loop
in PR-4 may rely on this pipeline).

This is a verification of the *machine*, not of strategy_005 — which correctly **FAILs**
the four-metric gate on honest economics. A FAIL is a publishable outcome and is **not**
a green-light blocker. This run is a backtester-soundness check, not a registered trial:
no cemetery / trial-manifest / registry write (N stays 0; strategy_005 stays
`current_paper`).

**Chain:** ULTRACODE-Foundation-And-Autonomy-Chain PR-3 (Quants + Auditor).
**Origin:** `ULTRACODE-Foundation-And-Autonomy-Chain_Lead_prompt.md` §PR-3. Operator
directed this PR be opened for manual merge (the chain's self-merge authority was
explicitly waived for this PR).

---

## Method

A standalone harness — `scripts/eod_backtester_greenlight.py` — reads the **EOD S3
research lake** (`optionsr.data.orats_lake`, NOT the `orats` CLI subprocess), reuses the
strategy_005 primary rule + iron-condor sim + AFML labeling, and routes the verdict
through the canonical gate. It runs **both** the canonical `stage_b_gate` and the legacy
`compute_ship_metrics` + `promotion.gate` path on the same per-event PnL and reconciles
them. An independent Auditor (`ULTRA_foundation_PR3_auditor.md`) replicated the headline
numbers from the per-event parquet + raw lake strikes with its own code.

- **Sleeve:** strategy_005_vrp_ic_index (VRP / iron condor) — the template sleeve.
- **Universe:** SPY, QQQ, IWM (the sleeve's own `TRAINING_UNIVERSE_3`).
- **Window:** 2016-05-02 → 2025-04-30 (≈9y EOD), RESEARCH-RESTART N=0.
- **Gate:** four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe >
  1.0) via `lib/afml/gates.py` only; minBTL ⇒ UNDERPOWERED; honest √(events/yr)
  annualization (LOCK-027).

## Run result — strategy_005 FAILs (honest, well-powered)

- Panel: 6,765 rows → **2,204 primary-rule triggers** (not insufficient).
- Iron-condor sim priced from lake `strikes`: **2,202 priced / 2 skipped (0.09%)** —
  chain pricing from the lake works; skip rate ≪ the 15% guidance.
- **2,128 events** into the gate.

| Metric | Canonical `stage_b_gate` | Legacy `ship_metrics`/promotion | Threshold |
|---|---:|---:|---|
| AUC | 0.4742 | 0.5051 | ≥ 0.55 ✗ |
| path-IC | 0.0700 | 0.0069 | ≥ 0.04 |
| DSR | 0.6621 | 0.6621 | > 0.95 ✗ |
| net / post-cost Sharpe | 0.1414 | 0.4181 | > 1.0 ✗ |
| **Verdict** | **FAIL** | **FAIL** | |

`n_events=2128`, `n_study=1`, `min_btl_events≈0`, `underpowered=False`,
`events_per_year=243.5`. **Both gate paths AGREE on FAIL** (`verdicts_agree=True`). The
canonical vs legacy AUC/path-IC differ because they are *different statistics by
construction* (canonical scores the OOS edge vs a win-indicator per LOCK-027; legacy
scores the 3-class label per LOCK-025) — the DSR delta is exactly 0.0, a clean
cross-check that both compute the same deflated-Sharpe on the same PnL.

## Soundness pillars (all GREEN)

1. **Pipeline runs end-to-end on the lake** — lake-only data source (no `orats` CLI
   anywhere in the harness); 9y, 3 tickers, 2,128 events, 0.09% skip.
2. **Canonical gate used + legacy agrees** — verdict via `lib/afml/gates.stage_b_gate`;
   the legacy `promotion`/`ship_metrics` path independently FAILs the same data. The
   Auditor reproduced both to ≥1e-9.
3. **Well-powered ⇒ the FAIL is a TRUE negative** — at `n=2128`, `n_study=1`, minBTL≈0,
   so the run is far above the power floor. Auditor Monte-Carlo: a genuinely tradeable
   edge (ann SR≈3) passes the gate with probability **1.000** at this n (contrast: 0.2%
   at n=180 in the 2026-06-07 audit). The gate is not a false-negative machine at this n.
4. **UNDERPOWERED guard works (the LOCK-027 fix)** — fed `n=180`, `n_study=1000`
   (minBTL=2855) with a high Sharpe, the gate returns **UNDERPOWERED, not FAIL**; `n<30`
   ⇒ UNDERPOWERED. minBTL is wired in.
5. **Iron-condor PnL is real** — the Auditor re-priced 5 events (IWM/SPY/QQQ, 2016→2024)
   from raw lake strikes with its own pricing code; all matched `meta_ret` **to the cent**
   — correctly-signed expiry settlements, not fabricated.

## Tripwire extension + a real violation caught and remediated

The handoff requires the no-hand-rolled-gate-literals tripwire to cover **all of
`src/optionsr/**`** (previously only `src/optionsr/sims/**`). Widening it surfaced a
genuine **LOCK-027 §7 violation**: `src/optionsr/sleeves/A/campaign.py::_lock025_verdict`
hand-rolled the four-metric ship rule with literals (`auc >= 0.55 and dsr > 0.95 and
sharpe >= 1.0`). Remediated to reference the single-source-of-truth constants
(`SHIP_AUC_MIN` / `SHIP_DSR_MIN` / `SHIP_SHARPE_MIN` from `lib/afml/gates`) —
behavior-identical. The widened tripwire now scans all 217 `src/optionsr` `.py` files,
allowlisting only `gates.py`, and is green.

## Notes / follow-ups (non-blocking)

- **Two gate paths coexist.** strategy_005's production runner
  (`run_lock_018_gate.py`) routes through `promotion.gate` + `pipeline.ship_metrics`,
  while the canonical LOCK-027 gate is `lib/afml/gates.stage_b_gate`. They AGREE on this
  data, but consolidating onto the canonical gate (or formally documenting the legacy
  path as a sanctioned equivalent) would remove the divergence risk. Out of scope here.
- **Residual logic style.** `_lock025_verdict` still composes the four legs itself
  (now via named constants); a stronger refactor would call a single gate verdict
  function. The tripwire's operational requirement (no literals) is satisfied.
- The per-event PnL parquet (`eod_greenlight_per_event_pnl.parquet`) is a regenerable
  intermediate; the harness is deterministic (meta-labeler `random_state=42`).

## Constraints honored

No `models/registry.yaml` / LOCK / `config/` / weights writes; gates via `lib/afml` only;
lake = ORATS (ORATS-FINAL); no AWS keys/secrets committed (CI grep clean); no Claude
trailers; advancement-gate terminology; deterministic harness + hermetic adapter test.

---

*Artifacts: `scripts/eod_backtester_greenlight.py` (harness),
`EOD_BACKTESTER_GREENLIGHT_2026-06-08.results.json` (machine-readable),
`ULTRA_foundation_PR3_auditor.md` (independent audit),
`tests/strategies/strategy_005/test_eod_greenlight_harness.py` (hermetic adapter test).*
