
## DONE-LINE 2 — AFML data audit PASS (P1.5; GATE 4 prerequisite) — 2026-07-16

Literal machine output (R1), run 5, main @ 2df81c3+purge, log
`optionsr_logs/build_2026_07_10/p15_full_audit.log`:

```
[audit] verdict=PASS partial=False budget_tripped=False budget={'requests': 28005, 'max_requests': 250000, 'bytes_moved': 1535375192, 'max_bytes': 25769803776} exit=0 -> optionsr_logs/audits/DATA_AUDIT_703_2026-07-16
2026-07-16 04:07:51 p15_full_audit: exited rc=0
```

Verdict summary (verdicts.json): **PASS — 34/34 checks PASS across all six
dimensions** (d1_completeness, d2_integrity, d3_pit, d4_validity, d5_recon,
d6_afml). Zero SKIPs, zero waivers. Artifacts (report.md, verdicts.json,
exceptions.parquet, data_contract.md) committed at
`optionsr_logs/audits/DATA_AUDIT_703_2026-07-16/`.

Path to PASS (all evidence commits on main): run 1 FAIL rc=1 (e67d385,
budget-starved + calendar-proxy false positives) → repair PR #238 → run 2
FAIL (54a7cea; first full six-dimension verdict; six-agent forensic triage
208358e: ONE real defect) → harness PR #239 + operator decision D-1 → PR
#240 + collision re-derive (42100f2: 27 keys, 74 rebuilt/26 deleted;
CPK/2023 verified single-instrument) → run 3 (27/30) → round-3 PR #241
(vendor-mirror ground truth) → run 4 (29/30; d3 caught 2 REAL
adjusted-provenance leaks INNPF/MHPC) → provenance enumeration
(BARS_PROVENANCE_SCAN_2026-07-16.json: 1,600 never-in-tape names) →
operator-ratified ghost purge (6,070 year files deleted+verified,
GHOST_PURGE_RUNLOG_2026-07-16.json) → **run 5 PASS exit=0**. The bars lake
is 100% SIP-mirror-derivable RAW data; the settlement basis is measured
(O-5 #4 closed); every re-declared gate carries its run-2 evidence rationale
in `data_contract.md`.

GATE 4 prerequisites now ALL green: audit PASS (this section) + P3.3 (#232)
+ P3.5 (#233) + P2.1 bridge (#227) + branch protection (ruleset 16496621,
9 required checks). The standing loop arms ONLY on the operator's literal
`proceed GATE 4 <cadence>`.
