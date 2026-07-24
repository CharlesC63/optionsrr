# PBO pre-registration — OPTION C: mandatory reported diagnostic with a null-calibrated baseline; NO threshold binds today

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `PBO_COMMON_HEADER.md` at ratification; the ratified
> number is operator decision OD-J8.

Amends **LOCK-025 §D5** only — extends the standing PBO ruling from "available"
(`LOCK-025_phase0_gate_hardening.md:83-84`) to "mandatory to report".
**LOCK-027 is UNCHANGED**: no gate constant is added, no verdict changes,
`lib/afml/gates.py` is not touched, and LOCK-027 §7 holds by construction.
Audit basis: R11(c) (`audit:148`).

---

## D1 — No PBO threshold binds today, and the measured reason is recorded

Neither 0.50 nor 0.20 is ratified as a gate. The fund pre-registers the measured
basis for that refusal.

Source: `scripts/research/pbo_null_calibration.py`, seed **20260723**, **5000**
reps, T = 150, iid candidates. Full output committed at
`_staging/PBO_NULL_CALIBRATION_2026-07-23.json`. Standard error ≤ ±0.007.
**Two decimal places only** — an earlier 300-rep run of the identical experiment
at a different seed produced digits differing by up to 0.05; the structure
replicates, the third digit does not.

PURE NULL (no candidate has any edge):

| n_configs | mean null PBO | P(PBO ≤ 0.50) | P(PBO < 0.20) |
|---|---|---|---|
| 2 | 0.49 | 0.50 | 0.23 |
| 3 | **0.33** | **0.76** | 0.37 |
| 4 | 0.49 | 0.51 | 0.17 |
| 5 | 0.39 | 0.67 | 0.24 |
| 6 | 0.50 | 0.51 | 0.13 |
| 8 | 0.51 | 0.50 | 0.11 |

ONE CELL DRIFTING at 0.15σ (a genuine edge present):

| n_configs | P(PBO ≤ 0.50) | P(PBO < 0.20) |
|---|---|---|
| 3 | 0.91 | 0.66 |
| 4 | 0.76 | 0.45 |
| 8 | 0.75 | 0.33 |

Separation (Youden J = TPR − FPR): `≤ 0.50` gives 0.15 / 0.25 / 0.25 at
n = 3 / 4 / 8; `< 0.20` gives 0.29 / 0.28 / 0.22. **The best separation measured
anywhere is 0.29.** Neither candidate threshold is a well-defined test at the
widths this fund runs.

**The null centre is itself `n_configs`-dependent** — approximately 0.33 at
n = 3 and 0.49–0.51 at even n — because `pbo.py:94,97` scores a "loss" as
relative rank ≤ 0.5 over only n admissible ranks. A fixed scalar threshold
therefore means different things on two campaigns in this repo's own history
(two of the six ran at n_configs = 3; the other four at n_configs = 4). Bailey,
Borwein, López de Prado & Zhu (2014) calibrate CSCV against candidate counts in
the hundreds; this fund runs 3–4.

## D2 — PBO becomes MANDATORY to report, with its null baseline alongside

Every GRID campaign's A1 pre-paper packet MUST carry the PBO line, and it MUST
print the measured null baseline for that campaign's OWN `n_configs` next to the
observed value, so a reader never compares a raw PBO to an imagined 0.5. Shape:

```
- **PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:** 0.3333 across 4
  grid configs (method=cscv); report-only, does not affect the gate verdict.
  Null-baseline PBO at n_configs=4 is ~0.49 (this amendment §D1, 5000-rep
  calibration); this value is BELOW the null centre.
```

**Completeness requirement (the enforceable part).** `_grid_pbo`
(`campaign_runner.py:177-228`) ALWAYS returns a dict: `value=None` plus a
machine-readable `reason` on every failure path (`:200`, `:220`, `:227`), and
`block["value"]` is only set at `:225`. So "a grid campaign with `pbo is None`"
is not a reachable state — `campaign.pbo is None` happens only for
single-threshold campaigns. The reachable defect state is the existing
value-is-None-plus-`reason` branch at `a1_pre_paper.py:585-588`. This amendment
therefore requires: **when `value` is None, `reason` MUST be present and
non-null, and the packet MUST render it.** A grid survivor whose packet shows
`n/a — None` is a packet DEFECT the Board may not adjudicate. That is
enforceable; a "missing block" rule would not be, because the block cannot go
missing.

## D3 — Pre-registered ESCALATION: the trigger and the threshold

R11(c) asks for ONE threshold pre-registered by LOCK *before* any indicator
campaign runs, so the choice cannot be made after seeing a result. Option C
satisfies that by pre-registering the escalation NOW:

> When and only when a campaign runs at `n_configs >= `《**OD-J12** ·
> operator sets》 AND `n_days >= `《**OD-J3** = 20 · RECOMMENDED》, the leg
> becomes BINDING at 《**OD-J13** · operator sets: `PBO <= 0.50` or
> `PBO < 0.20`》, with the applicability guard of Option A §D2.

**These two tokens are NOT filled in by the drafting session, and the reason is
recorded.** An earlier draft of this decision proposed escalating to `≤ 0.50` at
n ≥ 8 on the ground that "at n_configs = 8 the null pass rate is 0.540, i.e. the
threshold sits at the null centre and behaves as a coherent one-sided screen."
A 5000-rep re-run does not support that rationale: at n = 8 the null pass rate
for `≤ 0.50` is **0.50 ± 0.007** — an exact coin flip — and its separation
(J = 0.25) is unchanged from n = 4. **Raising the grid width does not rescue the
`≤ 0.50` threshold.** If the operator wants an escalation that actually
tightens, `< 0.20` at n ≥ 8 has FPR 0.11 but TPR only 0.33. There is no width at
which this statistic becomes a strong test, and the drafting session will not
manufacture one. OD-J12/OD-J13 are the operator's.

Implementing the escalation later requires only the `SHIP_PBO_MAX` constant plus
the D2 guard and no further LOCK — provided both tokens are filled at
ratification. If they are left blank, Option C does NOT close audit R11(c) and
the amendment must say so on its face.

## D4 — CSCV configuration pinned for reporting

S = 10 (252 splits) for T ≥ 20 (`pbo.py:62`). Below T = 20 the reported block
MUST state the reduced S and partition count rather than the bare number,
because at T = 4 the statistic admits only {0.0, 0.5, 1.0} (`pbo.py:62-66`).
For the PBO statistic only, this supersedes manual `:375` "the same 6×2
partition"; purged-CPCV 6×2 is unchanged. Operator decision **OD-J10**.

## D5 — The single-threshold hole is disclosed

VERBATIM Option A §D5, including the mandatory verbatim packet line and the note
that it replaces the literal at `a1_pre_paper.py:575`, not the shared prefix at
`:572`. Under Option C the REPORT-ONLY prefix at `:572` and the header at `:571`
("## Reported diagnostics (not gates)") stay VERBATIM, so
`tests/agents/reporting/test_a1_pre_paper.py:395,:396,:412` stay green; only
`:418` changes, together with the single-threshold literal it asserts on.

## Conditions

1. No gate constant, no verdict change, `lib/afml/gates.py` untouched. LOCK-027
   §7 preserved by construction. `gate.py` is not modified.
2. The D3 escalation binds automatically once its tokens are filled and its
   trigger is met, WITHOUT a further LOCK. A DIFFERENT threshold than the one
   ratified in OD-J13 would require one.
3. Implementation is doc-plus-report only: `a1_pre_paper.py` `_pbo_diagnostic`
   (`:563-588`, sole caller `:812`) and its tests. No verdict path, no golden
   byte-pin (`find tests -iname '*golden*'` yields `tests/golden`,
   `tests/contracts/golden`, `tests/zero_dte/golden`,
   `tests/test_query_lake_golden_record.py` and
   `tests/indicators/tos/test_true_momentum_golden_uw.py`; none is an
   `a1_pre_paper` fixture).
4. Retroactive effect: NONE (shared header F7).
5. All empirical claims carry their provenance: the six observations are an
   out-of-VCS transcription (shared header F4); the calibration is reproducible
   from the repo (D1).
