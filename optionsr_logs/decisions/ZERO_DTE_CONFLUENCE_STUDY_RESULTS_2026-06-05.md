# RESULTS — SPY-signal confluence 0DTE study (2026-06-05)

**Verdict: FAIL (at Stage-A).** Of **320** pre-registered Stage-A cells, **0 passed**
the underlying screen. This is the pre-registered kill criterion (§14) and an
**acceptable, reportable outcome** — neither the two rule-based confluence composites
nor MomentumContinuation-on-SPY produces a Tier-H underlying edge that clears the
frozen path-IC + directional-significance bar. **No Stage-B was run** (0 passers).
**N_study2 = 320 + 2·0 = 320.** No survivor; nothing advances; no charter / LOCK /
registry / `lock_manifest.txt` mutated.

- **Pre-registration:** `ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md`, committed
  `a8bab4f` **before** any engine code (engine `2b6cfc6`) — the git timestamp
  ordering is the audit anchor. The design was NOT changed after seeing results; the
  one documented pre-result change (§15, found during resampler unit-testing) was a
  non-design arithmetic typo fix (15m bars/session 25 → 26). No design spec-correction
  was used; no grid widening; `K=5` never swept.
- **Reproduce:** `PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_confluence_study.py`
  → `optionsr_logs/zero_dte_study/confluence_stage_a_results.csv` (320 rows). The
  informational delta-1 near-miss table is `confluence_delta1_nearmiss.csv`.

## Tier-H data + resampler validation

SPY RTH bars (`load_intraday("SPY", res, source="auto")`, 2024-06-03 → 2026-06-03,
dups=0): **3m → 64,906** (resampled from 1m), **5m → 38,946** (native Massive),
**15m → 12,986** (resampled). I:SPX equivalents for Stage-B spot. The 1m→3m/15m
resampler was validated to reproduce the **native Massive 5m EXACTLY**: resampled-
1m→5m vs native-5m = **100.0% of SPY labels, max|Δclose| = 0.0000** (I:SPX 99.9%,
max|Δclose| = 0.0000) — the bar-START / RTH `[09:30,16:00)` convention is provably
matched.

## Question 1 — MomentumContinuation now has a real verdict (it FIRES on SPY)

Study 1 found MomentumContinuation **untestable on I:SPX** (volume-gated, index
volume ≡ 0 → **0 fires**). On SPY (real volume, fraction>0 = 1.000) it fires:

| frame | long fires | short fires |
|---|---:|---:|
| 3m | 2,287 | 2,630 |
| 5m | 1,255 | 1,399 |
| 15m | 439 | 505 |

**Verdict: tested, no passer.** Its strongest cell is **15m / OPEN / long**
(`n=159, hit-rate 61.6%, binomial p=0.002` — a *significant directional* call) but
its **path-IC = 0.033 < 0.04**, so it fails the pre-registered screen (which requires
path-IC ≥ 0.04 AND n ≥ 30 AND binomial p < 0.05, *simultaneously*). Only 2 of 320
cells reached path-IC ≥ 0.04 (both MomentumContinuation 15m / OPEN / hold-30), and
neither is directionally significant (long p=0.077; short losing). The untestability
is resolved; the indicator simply does not clear the bar as a 0DTE underlying screen.

## Question 2 — Confluence (C1/C2) has a real verdict (no underlying edge at the bar)

The two frozen composites over the 21 canonical SPY edges:

| family | max path-IC (by frame) | best directional cell |
|---|---|---|
| **C1** single-TF | 3m 0.029 · 5m 0.024 · 15m 0.017 | 15m/OPEN/long hit 57.5%, but path-IC −0.002 |
| **C2** MTF (3m,5m) | 3m 0.029 · 5m 0.024 | **3m/MIDDAY/long/hold-60: n=1000, hit 57.6%, binom p≈9e-7**, path-IC 0.012 |

`net_vote` is well-behaved (range ±17, std ~7.6–8.0, `|net_vote|≥5` on ~68–74% of
bars). C2's path-IC equals C1's on the same entry frame by construction (shared
edge — pre-reg §5); the MTF gate's effect is in the event count / hit-rate. **No C1
or C2 cell clears path-IC ≥ 0.04** (max 0.029). The most striking near-miss — **C2
3m MIDDAY long, 57.6% over 1000 events (p≈9e-7)** — is a genuinely significant
*directional* call whose *continuous* path-IC (0.012) is far below the bar.

**Interpretation:** the confluence vote and MomentumContinuation produce, in places,
a directionally-better-than-coin-flip call, but **not a continuous predictive
ranking** strong enough to pass the path-IC screen. The path-IC gate is the binding
constraint; under the frozen pre-registration the study FAILS.

## Stage-B — not run (0 passers)

Per pre-reg §14 (first kill bullet), a 0-passer Stage-A FAIL has **no Stage-B**;
the four-metric option gate and DSR-at-N_study2 are not evaluated (there are no
passer events to price). Consequently there are **no Stage-B cemetery rows** (the
pre-reg routes only Stage-B FAILs to `data/cemetery.parquet`; the existing 4 `_0DTE`
rows are study 1's single-KDE Stage-B FAILs and are untouched). The three dead
hypotheses of this campaign — **C1 confluence on SPY 0DTE, C2 MTF on SPY 0DTE,
MomentumContinuation on SPY 0DTE (3m/5m/15m)** — are recorded here and in
`MASTER_LOG.md` for "check before re-proposing".

## Delta-1 expression (INFORMATIONAL — NOT a gate, NOT a study passer)

The operator's "delta-1 preserves the edge" question, with real numbers. Computed on
the **directionally-significant near-miss cells** (binomial p<0.05, n≥30 — the cells
that *got the direction right* but failed the path-IC gate), as the **SPY underlying**
return over the pre-registered exit (time-stop **or** level-invalidation) **net of a
1-tick round-trip** (`$0.02 / entry_SPY`). Top rows (`confluence_delta1_nearmiss.csv`,
27 cells, per-event Sharpe ×√252 per the study-1 convention):

| cell | n | mean net ret | delta-1 net Sharpe | hit-rate |
|---|---:|---:|---:|---:|
| MomentumContinuation@15m long OPEN (1-bar hold) | 159 | +0.0214% | **2.11** | 61.6% |
| MomentumContinuation@15m long OPEN hold-60 | 159 | +0.0232% | 1.61 | 52.8% |
| C2_mtf@5m long MIDDAY hold-60 | 600 | +0.0142% | 1.33 | 38.0%† |
| MomentumContinuation@5m long MIDDAY hold-30 | 334 | +0.0191% | 1.30 | 47.0%† |
| C2_mtf@5m long MIDDAY hold-30 | 600 | +0.0092% | 1.13 | 42.3%† |

7 of 27 near-miss cells show delta-1 net Sharpe > 1.0; 19 of 27 show a positive mean
net return. The strongest, **MomentumContinuation 15m-OPEN long, delta-1 net Sharpe
≈ 2.1**, is exactly the operator's thesis — *as a delta-1 (SPY shares) expression the
underlying directional edge survives a 1-tick cost*, even though the **0DTE option**
expression would be destroyed by theta + the 4-leg crossed spread (study 1's
result).

† The delta-1 hit-rate uses the full pre-registered exit policy (time-stop **plus**
level-invalidation), so it differs from the pure-time-stop Stage-A screen hit-rate:
the level-invalidation stop whipsaws several MIDDAY cells (Stage-A 57.6% → delta-1
net-positive 38%), while the 15m-OPEN 1-bar holds are unaffected (stop window = 1
bar).

### Honesty caveats on the delta-1 numbers (binding — do not over-read)

These are **NOT study passers and NOT a validated edge.** They are (a)
**post-hoc-selected** from 320 cells by directional significance; (b) **NOT
DSR-deflated** — at N_study2=320 the BLdP selection-bias hurdle would very likely
erase even the ~2.1 Sharpe; (c) annualised by the rough per-event `×√252`
convention, not a calendar Sharpe; (d) computed on the frictionless-ish underlying
(1 tick only). They quantify the operator's intuition and point to a **separate,
freshly-pre-registered DELTA-1 trial** (far fewer trials, longer/cheaper instrument)
— they do **not** advance anything here.

## Outcome / next

- **Confluence-via-bar-indicators and MomentumContinuation as 0DTE-option scalps on
  SPY are deprecated on this data (Tier-H)** — the same "right-signal, wrong-
  instrument" conclusion as study 1, now with MomentumContinuation actually tested.
- The one durable, hypothesis-generating Tier-H thread is the **MomentumContinuation
  15m-OPEN long as a delta-1 expression** (and, more weakly, the C2 3m-MIDDAY
  directional call) — to be adjudicated only by a **new pre-registration** on a
  cheaper instrument with an honest, small trial count, never by widening this study.
- Nothing auto-advances; advancement is a separate operator decision gated on the
  forward paper protocol. The playbook (`docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`) is
  **not** modified — there is no quantified confluence gate to add (the confluence
  vote did not clear the bar).
- Tier-F forward features (flow / GEX / charm) remain the live forward opportunity,
  unchanged and unevaluated here.
