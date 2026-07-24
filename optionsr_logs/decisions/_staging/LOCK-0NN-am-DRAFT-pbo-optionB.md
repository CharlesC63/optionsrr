# PBO pre-registration — OPTION B: PBO < 0.20 as a binding fifth gate leg

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `PBO_COMMON_HEADER.md` at ratification; the ratified
> number is operator decision OD-J8.

Amends **LOCK-025 §D5** (`LOCK-025_phase0_gate_hardening.md:76,:83-84`) and
**LOCK-027** (adds a gate constant). Audit basis: R11(c) (`audit:148`).

---

## D1 — The pre-registered threshold is PBO < 0.20 and it BINDS

A GRID campaign whose CSCV PBO block reports an EVALUABLE `value` (D2) may not
ADVANCE unless `value < SHIP_PBO_MAX` where `SHIP_PBO_MAX = 0.2`. The comparison
is **strict** (`<`), matching the house DSR convention (`> 0.95`, not `>=`).
0.20 is far from the null centre at every width measured (D3), so strictness
costs nothing and no OD token is needed here.

The constant lives ONLY in `src/optionsr/lib/afml/gates.py` (LOCK-027 §7
preserved).

## D2 — Applicability guard: three dispositions, no silent pass

VERBATIM Option A §D2, including the two operator tokens:

- **Grid campaign, EVALUABLE PBO** — `value is not None` AND
  `n_configs >= `《**OD-J4** = 3 · RECOMMENDED》 AND
  `n_days >= `《**OD-J3** = 20 · RECOMMENDED》: the leg BINDS per D1.
- **Grid campaign, NON-EVALUABLE PBO**: resolves `UNDERPOWERED`
  (`gate.py:61-63`) — no ADVANCE, no FAIL, no cemetery row.
- **Single-threshold campaign** (`campaign.pbo is None`, `types.py:111`): the
  leg is **N/A and does not block** — see D5.

OD-J3 and OD-J4 are discretionary thresholds that decide whether a real campaign
is judged or excused; one of the six real campaigns turns on OD-J3. They are
tokens, not ratified text.

## D3 — Measured error rates, pre-registered honestly and reproducibly

Source: `scripts/research/pbo_null_calibration.py`, seed **20260723**, **5000**
reps, T = 150. Full output committed at
`_staging/PBO_NULL_CALIBRATION_2026-07-23.json`. Standard error ≤ ±0.007.
**Two decimal places only.**

| n_configs | P(pass at < 0.20) under a PURE NULL (false positive) | P(pass at < 0.20) with one 0.15σ-drifting cell (true positive) |
|---|---|---|
| 3 | 0.37 ± 0.007 | 0.66 ± 0.007 |
| 4 | 0.17 ± 0.005 | 0.45 ± 0.007 |
| 8 | 0.11 ± 0.005 | 0.33 ± 0.007 |

(Null-only, not measured under the alternative: n = 2 → 0.23, n = 5 → 0.24,
n = 6 → 0.13.)

**The fund accepts, in advance, that at n_configs = 4 this leg rejects a genuine
0.15σ edge about 55% of the time, and at n_configs = 8 about 67% of the time.**
That is ratified as the correct trade under the "expect no survivor" prior
(`audit:12`, `:22`, `:122` — the decay base rates the audit cites at [26]–[29]
and [31]): a false negative costs one re-test cycle; a false positive costs
capital.

**Recorded, because it is counter-intuitive:** at the widths this fund has
actually run, the STRICT threshold separates signal from noise slightly BETTER
than the loose one. Youden J for `< 0.20` is 0.29 (n=3) / 0.28 (n=4) / 0.22
(n=8), versus 0.15 / 0.25 / 0.25 for `≤ 0.50`. Neither is a strong test — the
best J measured anywhere is 0.29 — but "looser is safer" is not what the
measurement says.

## D4 — CSCV configuration is PINNED for the binding leg

VERBATIM Option A §D3: S = 10 (252 splits) at T ≥ 20; below T = 20 the leg is
non-evaluable. For the PBO statistic ONLY this supersedes manual `:375` "the
same 6×2 partition"; purged-CPCV 6×2 is unchanged. Operator decision **OD-J10**.

## D5 — The single-threshold hole is disclosed, not papered over

VERBATIM Option A §D5, including the mandatory verbatim packet line and the
implementation note that it replaces the literal at `a1_pre_paper.py:575`, not
merely the shared prefix at `:572`.

## Conditions

1. No change to AUC / path-IC / DSR / Sharpe thresholds, book rosters, publish
   ceilings, or arming authority. LOCK-029 untouched and unimplied.
2. `SHIP_PBO_MAX`, `PBO_MIN_CONFIGS`, `PBO_MIN_DAYS` added to
   `lib/afml/gates.py` AND to its `__all__`; `"pbo_max"` added to
   `SHIP_THRESHOLDS` in `agents/research/gate.py`; no literal outside
   `gates.py`.
3. The shared header's implementation contract (P1)–(P7) applies IN FULL.
   Doc-only at ratification; the implementing change is a separate item.
4. Retroactive effect: NONE (shared header F7). Of the six observations in the
   shared header, this leg admits two (0.000, 0.048), fails three (0.333, 0.667,
   0.849) and resolves one as NOT_EVALUABLE (0.500 at n_days = 4).
5. All empirical claims carry their provenance: the six observations are an
   out-of-VCS transcription (shared header F4); the calibration is reproducible
   from the repo (D3).
