# PR-VolSell-IronCondor-Sim — diff memo (diagnostic 3 of 4)

**Date:** 2026-05-26
**Branch:** `feat/strategy-005-iron-condor-sim`
**Hypothesis under test:** PR #89's 0.45 AUC / -0.04 path-IC / artifact
DSR=1.0 / artifact Sharpe=12.6 are an artifact of the 5-day synthetic
straddle PnL proxy + 30% flat-path injection rather than a real
L1-feature problem. A real iron-condor PnL sim priced off the same
ORATS chains the gate already loads should produce a label with real
per-event variance, restoring DSR/Sharpe as informative metrics and
giving the meta-labeler something genuine to learn against.

---

## Verdict: **Outcome C — Both metrics still missing, with critical new diagnostic**

ICONDOR AUC = **0.4917** (still below 0.55 by 0.058, still below random
0.50 by 0.008).
ICONDOR path-IC = **-0.0064** (still below the 0.04 threshold).
ICONDOR DSR = **0.0063** (now informative, well below 0.95 threshold).
ICONDOR post-cost Sharpe = **-1.7549** (now informative, well below
+1.0 threshold).

The label replacement worked — DSR and Sharpe are no longer artifacts —
but the verdict is now **FAIL on all four metrics** rather than just
two. The critical new diagnostic is the negative Sharpe: even with
real PnL, the base iron-condor strategy as parameterized (16Δ wings,
30Δ shorts, ~30 DTE, hold to expiry, 5 bps cost) **loses money on
average** on the VRP-IC-Index triggered subset (n=744; mean
PnL = -$7.90/event). AUC ≈ 0.50 then says the L1 meta-labeler cannot
discriminate slightly-less-bad iron-condors within an unprofitable
base. This is a **base-strategy problem first, meta-labeler problem
second**.

**Action:** the originally-planned diagnostic 4 (L2/regime-aware
feature stack) will not help if the base strategy lacks edge.
Recommended next move is a **two-pronged investigation**:

1. **Base-strategy edge audit (highest leverage).** Re-price the
   iron-condor with structural sweeps: wider wings (8Δ instead of 16Δ),
   shorter DTE (~15 DTE instead of 30), early management (close at 25%
   of credit captured rather than hold to expiry). If any combination
   produces a positive base-Sharpe, the meta-labeler audit can resume on
   that variant. If none does, the VRP-IC-Index thesis itself needs
   revision (consider rotating to a calendar or a different
   short-vol structure).
2. **Win-rate sanity check (cheap, do first).** Observed 55.9% win rate
   is markedly below the 70-85% the handoff expected for iron-condors on
   rich-VRP days. This is the first quantitative signal that the
   primary-rule's "rich-VRP" identification may not actually be isolating
   high-edge sell-vol days — consistent with diagnostic 2's finding that
   the L1 features carry only weak signal on the triggered subset.

---

## Diff table

| Metric | STRADDLE replay | ICONDOR | Δ | Threshold | Pass? |
|---|---:|---:|---:|---:|---|
| AUC | 0.4500 | **0.4917** | **+0.0417** | ≥0.55 | ✗ both |
| path-IC | -0.0359 | **-0.0064** | **+0.0295** | ≥0.04 | ✗ both |
| DSR | 1.0000 (artifact) | **0.0063** | -0.9937 | >0.95 | ✗ ICONDOR (was artifact-pass) |
| Sharpe (post-cost) | 12.5751 (artifact) | **-1.7549** | -14.3300 | ≥1.0 | ✗ ICONDOR (was artifact-pass) |
| Triggered count | 775 | 775 (744 priced) | 0 | n/a | sanity ✓ |
| Win rate | n/a | 55.9% | n/a | n/a | low (expected 70-85%) |
| Skip rate | n/a | 4.0% (31/775) | n/a | <15% | ✓ |

## Reproducibility

STRADDLE replay reproduces PR #89's `_LIVE_L1WIRED` verdict exactly:
- PR #89 verdict: AUC 0.4500, path-IC -0.0359, DSR 1.0000, Sharpe 12.5751, 775 triggers.
- This PR's STRADDLE replay: identical numbers down to the last 4 decimals.
- Diagnostic harness is sound; ICONDOR is a clean single-variable test.

## Mechanics

- New `iron_condor_sim.py` engine (canonical 16Δ-wing / 30Δ-short
  spec, hold-to-expiry, 5 bps cost on entry credit). 11 unit tests
  covering inside-both-wings (max profit), max-loss put side,
  max-loss call side, partial put loss, missing chain skip,
  no-eligible-expiry skip, missing underlying skip,
  non-positive-credit skip, MultiIndex input, cost-bps wiring.
- New `chain_loader.py` — ORATS `hist-eod-strikes` wrapper with
  parquet cache (mirrors orats_loader pattern).
- New `iron_condor_label.py` — tercile-label `TrainingMatrix`
  builder (`{-1, 0, +1}` from net_pnl ranks; keeps the locked
  `SFlowMetaModel` `multi:softprob, num_class=3` config intact —
  no flat-path injection needed).
- Gate runner `--label-source {straddle_proxy,iron_condor}` flag,
  default `straddle_proxy` preserves all existing call sites.

## What this PR did NOT change

- Bands locked at V=1.00, I=[0.20, 0.90], T=[0.90, 1.15].
- Pilot universe 23 ETFs; training SPY/QQQ/IWM.
- L1 indicator code (`l1_features.py`) unchanged.
- Primary rule (`primary_rule.py`) unchanged.
- `gex_net_sign` (+1) and `oscillator_state` (0) remain stubbed.
- No charter or card YAML edits. No new LOCK contract.
- ORATS exclusively for options data; `ORATS_BASE_URL` untouched.
- No new equity-data source (chains via ORATS, settlement via Massive).
- `SFlowMetaModel` config locked at `multi:softprob, num_class=3`
  per PR-M §13.2 — tercile labels match that contract.

## Cross-references

- `optionsr_logs/verdicts/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_STRADDLE.md`
- `optionsr_logs/verdicts/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_ICONDOR.md`
- `optionsr_logs/memos/PR-VolSell-IronCondor-Sim_pnl_dist.md` (PnL distribution memo)
- `optionsr_logs/memos/PR-VolSell-IronCondor-Sim_pnl_hist.png` (PnL histogram)
- `optionsr_logs/audits/strategy_005_iron_condor_pnl_2026-05-26.parquet`
- `optionsr_logs/audits/strategy_005_iron_condor_skips_2026-05-26.parquet`
- PR #89 baseline: `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-26_LIVE_L1WIRED.md`
- PR #90: feature-lag audit (Outcome C — lag ruled out).
- PR #91: primary-rule subset audit (Outcome C — L1 not informative against the proxy label).
