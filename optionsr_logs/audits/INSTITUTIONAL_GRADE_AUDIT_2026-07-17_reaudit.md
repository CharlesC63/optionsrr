# Institutional-Grade Audit — RE-RUN on current main (2026-07-17)

Re-scored the same 76-criterion rubric against post-hardening main (#242-#259
merged + the first live cycle), apples-to-apples vs the 2026-07-16 snapshot.

## Tally movement
| verdict | 2026-07-16 | 2026-07-17 | Δ |
|---|---|---|---|
| EXCEEDS | 9 | 9 | 0 |
| MEETS | 19 | **25** | **+6** |
| PARTIAL | 41 | **37** | **−4** |
| GAP | 7 | **5** | **−2** |

8 criteria moved, all net-upward, zero downgrades.

## What moved (verified against current main)
- PARTIAL→MEETS: ex-ante sample/transform pins (P-3 HEAD+costs.yaml sha in prereg);
  PBO via CSCV (P-2 wired compute_pbo on grid campaigns); independent-validation
  write-scope lint (R1 real gates.py path); escalation/kill thresholds (R3
  single-source + strict DSR>0.95); selection-bias-deflated stats (PBO no longer
  unwired); executable replication package (engine commit + costs sha in prereg,
  ship_rule.yaml hash-pinned).
- GAP→PARTIAL: delisting terminal-return (R-8 fail-loud skip); LLM parametric
  look-ahead (per-artifact model disclosure + shuffled/shift probes).

## The remaining 42 PARTIAL/GAP — honest 3-bucket projection
**(a) Closeable by planned code work (~11):** independent replication (#46 GAP)
+ adversarial replication/nonstandard-error (#72 GAP) — the in-flight validator
(#261) closes both; LLM look-ahead post-cutoff (#61) — the in-flight control
(#260); Harvey-Liu haircut surfacing (#9/#25); quote-filter battery (#53);
spread-stress harness (#54); per-step attrition logging (#57); Lo serial-corr
Sharpe adjustment (#29); seed/env reproducibility pinning (#34/#71). Code-only
ceiling ≈ MEETS mid-30s, EXCEEDS still ~9.

**(b) Data/survivor-gated (~12):** effective-N/empirical Var[SR] into DSR
(#10/#19/#20/#40) — needs trials past n=2; Lucky-Factors incremental
contribution (#14) — needs an accepted factor set; IS→OOS shrinkage / decay /
crowding / outcomes monitoring (#31/#75/#7/#33) — need a deployed survivor.

**(c) Structural residual — NO code closes these (~19):** binding multi-path
PBO/CPCV must GATE not report (#11/#41/#68/#27); per-hypothesis method-matching
+ synthetic-data (#44); specification-curve multiverse (#73); elevated MHT
hurdle t≥3 / BH→BY (#24/#65); power/Type-II calibration (#26); independent human
peer review + separation of duties + model inventory/tiering + third-line audit
+ role/credential separation (#16/#35/#36 …); frozen-panel data breadth
(survivorship-free construction, delisting terminal-return modeling, CUSIP
lineage). These need organizational scale, broader/vintage vendor data, and
forward paper/live validation.

## Honest headline
The plan meaningfully amends the tally, but only in the middle band: diagnostics
that already existed got wired + enforcement demonstrated live. The EXCEEDS
ceiling did not move and the hardest items (effective-N/empirical Var[SR],
binding multi-path CV, true OOS, independent replication) are the frontier. The
code-only ceiling is ~MEETS mid-30s; the ~19 structural-residual items retire
only with organizational scale, data breadth, and a real forward track record —
not a merge.
