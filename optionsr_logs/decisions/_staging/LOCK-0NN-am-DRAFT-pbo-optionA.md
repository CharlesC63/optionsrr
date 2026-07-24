# PBO pre-registration — OPTION A: PBO ≤ 0.50 as a binding fifth gate leg

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `PBO_COMMON_HEADER.md` at ratification; the ratified
> number is operator decision OD-J8.

Amends **LOCK-025 §D5** (`LOCK-025_phase0_gate_hardening.md:76,:83-84`) and
**LOCK-027** (adds a gate constant). Audit basis: R11(c) (`audit:148`).

---

## D1 — The pre-registered threshold is PBO ≤ 0.50 and it BINDS

A GRID campaign whose CSCV PBO block reports an EVALUABLE `value` (D2) may not
ADVANCE unless `value` clears the ceiling `SHIP_PBO_MAX = 0.5`.

**Comparison convention:**
《**OD-J9** = non-strict `<=` (a PBO of exactly 0.50 PASSES) · RECOMMENDED ·
operator confirms or overrides》.

Rationale for the recommendation: 0.50 is the null CENTRE at even grid widths
(measured: mean null PBO 0.4926 at n=4, 0.4989 at n=6, 0.5070 at n=8 — see D4),
not a performance bar, so the DSR analogy (`> 0.95`, strict) does not transfer.

**How much this convention actually matters, stated honestly:** under the D2
power floor as recommended, `<=` vs `<` at 0.50 flips **ZERO** of the six
campaigns this repo has run. The only observation at exactly 0.500
(CAMP-2839de0851a4447f) has `n_days = 4` and is NOT_EVALUABLE under D2 either
way. The convention becomes load-bearing **only if OD-J3 is set to 4 or lower**,
in which case it flips that one campaign. OD-J9 is therefore a downstream
consequence of OD-J3, not an independent question — see the decision packet.
Under a pure null the statistic lands on exactly 0.50 in about 0.5% of draws
(`p_pbo_eq_0.50` in the calibration file), so the convention is near-vacuous
prospectively as well.

The constant lives ONLY in `src/optionsr/lib/afml/gates.py` (LOCK-027 §7
preserved); `agents/research/gate.py` imports it and writes no literal.

## D2 — Applicability guard: three dispositions, no silent pass

- **Grid campaign, EVALUABLE PBO** — `value is not None` AND
  `n_configs >= `《**OD-J4** = 3 · RECOMMENDED》 AND
  `n_days >= `《**OD-J3** = 20 · RECOMMENDED》: the leg BINDS per D1.
- **Grid campaign, NON-EVALUABLE PBO** — null `value`, or below either floor:
  the campaign resolves `UNDERPOWERED` — no ADVANCE, no FAIL, no cemetery row;
  the existing LOCK-027 UNDERPOWERED disposition (`gate.py:61-63`).
- **Single-threshold campaign** — `campaign.pbo is None` (`types.py:111`): the
  leg is **N/A and does not block**. Disclosed, not hidden — see D5.

**OD-J3 and OD-J4 are discretionary thresholds that decide whether a real
campaign is judged or excused.** One of the six real campaigns turns on OD-J3.
They are recorded as tokens, not as ratified text, and MUST be replaced by
operator-confirmed values before ratification. The recommendation of 20 for
OD-J3 rests on F2 in the shared header: `pbo.py:62` clips S below T = 20, and at
T = 4 the statistic admits only {0.0, 0.5, 1.0}. The code's own hard floor is 4
aligned discovery event-days (`campaign_runner.py:219-220`), so any value in
[4, 20] is defensible and the choice is the operator's.

## D3 — CSCV configuration is PINNED for the binding leg

S = 10 partitions, C(10,5) = 252 splits, which `pbo.py:62` already yields for
every T ≥ 20. Below T = 20 the leg is non-evaluable (D2). For the PBO statistic
ONLY, this supersedes the manual §5.8 wording "the same 6×2 partition"
(`docs/manual/OptionsRR_CLAUDE_MANUAL.md:375`); the purged-CPCV 6×2 split is
UNCHANGED. This resolution is operator decision **OD-J10** — the alternative is
to change `pbo.py:62` to S = 6, which would coarsen the statistic to a
resolution of 1/20 and invalidate all six existing observations.

## D4 — Measured behaviour of this leg, pre-registered honestly and reproducibly

Source: `scripts/research/pbo_null_calibration.py`, seed **20260723**,
**5000** reps, T = 150, iid N(0,1) candidates with NO edge. Full output committed
at `_staging/PBO_NULL_CALIBRATION_2026-07-23.json`. Every probability is a
binomial proportion over 5000 draws; its Monte-Carlo standard error is **±0.007
or smaller**. **Two decimal places only** — the third digit is noise.

| n_configs | mean null PBO | P(pass at ≤ 0.50) under a PURE NULL |
|---|---|---|
| 2 | 0.49 | 0.50 ± 0.007 |
| 3 | 0.33 | **0.76 ± 0.006** |
| 4 | 0.49 | 0.51 ± 0.007 |
| 5 | 0.39 | 0.67 ± 0.007 |
| 6 | 0.50 | 0.51 ± 0.007 |
| 8 | 0.51 | 0.50 ± 0.007 |

The leg is therefore a **WEAK screen at every width measured**, and a
particularly weak one at the odd widths this fund has run: at n_configs = 3 it
admits a pure null 76% of the time. Under a single genuinely-drifting cell
(0.15σ) it fires 0.91 (n=3) / 0.76 (n=4) / 0.75 (n=8) of the time, giving a
signal-vs-noise separation (Youden J) of 0.15 / 0.25 / 0.25.

It is ratified as **a floor that catches the egregious cases**, not as a strong
test: of the six observations in the shared header, it stops the two at PBO
0.667 and 0.849 and admits the one at 0.333.

**Escalation clause:** raising `n_configs` does NOT strengthen this threshold —
at n = 8 the null pass rate is 0.50 ± 0.007, an exact coin flip, and the
separation is unchanged from n = 4. Any future tightening must therefore be
justified by a re-run of the committed calibration script at the widths actually
reached, under a further amendment; no automatic escalation is pre-registered
here.

## D5 — The single-threshold hole is disclosed, not papered over

Because `_grid_pbo` runs only on the grid path (`campaign_runner.py:700`),
curated single-threshold campaigns receive no PBO control. Every A1 pre-paper
packet for a single-threshold campaign MUST carry this line VERBATIM:

> PBO (CSCV): N/A — single-threshold campaign; the CSCV overfitting control does
> not apply to this campaign class (this amendment §D5, an open asymmetry
> tracked with audit M2 / R9(b)).

Implementation note: this replaces the literal at `a1_pre_paper.py:575`
(`f"{prefix}n/a (no grid family; single-threshold or blocked campaign)."`).
Changing only the shared `prefix` at `:572` does NOT satisfy this clause. See
the shared header's implementation contract (P5)/(P6).

## Conditions

1. No change to AUC / path-IC / DSR / Sharpe thresholds, book rosters, publish
   ceilings, or arming authority. LOCK-029 untouched and unimplied.
2. `SHIP_PBO_MAX`, `PBO_MIN_CONFIGS`, `PBO_MIN_DAYS` are added to
   `lib/afml/gates.py` AND to its `__all__`, and `"pbo_max"` to `SHIP_THRESHOLDS`
   in `agents/research/gate.py`; no literal is written outside `gates.py`.
3. The shared header's implementation contract (P1)–(P7) applies IN FULL. This
   amendment is doc-only at ratification; the implementing change is a separate
   item and is non-compliant if any clause is unmet.
4. Retroactive effect: NONE (shared header F7).
5. All empirical claims in this amendment carry their provenance: the six
   observations are an out-of-VCS transcription (shared header F4); the
   calibration is reproducible from the repo (D4).
