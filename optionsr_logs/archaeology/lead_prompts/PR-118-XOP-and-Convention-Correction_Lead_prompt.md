# PR-118 correction — re-instate XOP (real reverse split) + document the lake's THREE adjustment conventions

**Branch:** amend the OPEN PR #118 (`feat/research-lake-wiring`) BEFORE it merges — this
is a small, correctness-critical fix to work you already did. If #118 has already
merged, do this as fast-follow `fix/lake-adjustment-conventions`.
**Why this exists:** the oversight layer (Cowork) reconciled BOTH data sources with the
live lake and found the XOP removal in #118 was an error, and surfaced a deeper
convention issue. Evidence below is dispositive — please don't re-litigate the
direction; verify it yourself with the two-source comparison and you'll see it.

## The error and the proof

#118 removed the XOP 1:4 reverse split (2020-03-30) after checking ORATS `dailies`
(flat 27.99→27.89) and concluding "phantom." **That check is structurally invalid:
ORATS `dailies` are split-ADJUSTED, so they can NEVER show a split.** Proof from the
live lake (read both buckets, compare closes):

- **SMH** (a *vendor-verified* 2:1 split already in `corporate_actions.yaml`):
  - massive bars: 2023-05-04 **243.61** → 2023-05-05 **124.38** (halves — RAW, shows the split)
  - ORATS dailies: 2023-05-04 **120.54** → 2023-05-05 **123.09** (flat — ADJUSTED)
  - ⇒ on a KNOWN split, dailies are flat. So "dailies show no jump" proves nothing.
- **XOP** shows the identical pattern:
  - massive bars: 2020-03-27 **8.03** → 2020-03-30 **32.01** (exactly 4× — the real 1:4 reverse split)
  - ORATS dailies: 27.99 → 27.89 (flat — adjusted)
  - pre-split massive ~$8 vs dailies ~$28 (~4× gap); they converge post-split.
- **ORATS `strikes` are AS-TRADED/RAW:** SMH strikes ran [95–475] on 05-04 and
  [47.5–237.5] on 05-05 — they **halved**, tracking the raw underlying, not the
  adjusted daily.

So XOP genuinely reverse-split. Removing it leaves an unregistered 4× discontinuity in
the raw massive bars (the guard will fail loud on XOP, or features get poisoned).

## The three conventions (the real finding — document these)

| Surface | Convention | Implication |
|---|---|---|
| `optionsrr-data` massive bars | **RAW** (unadjusted) | needs `corporate_actions` back-adjustment for returns/vol features |
| ORATS `dailies` | **ADJUSTED** (back-adjusted) | already continuous — do NOT apply `corporate_actions` (double-adjust); useless for split detection |
| ORATS `strikes` | **AS-TRADED / RAW** (strikes track raw underlying) | per-row internally consistent; pair with a RAW underlying for moneyness |

**LANDMINE:** joining ORATS `dailies` (adjusted) to `strikes` (raw) to compute
moneyness = a 2–4× error across every split. Moneyness/strike-relative features MUST
use a raw underlying consistent with the raw strikes (the massive **raw** bars, or the
strikes' own as-of underlying) — NOT adjusted dailies and NOT back-adjusted bars.
Back-adjusted series are for time-series/returns/vol features only.

## Tasks

1. **Re-instate XOP** in `config/corporate_actions.yaml`: `XOP` 1:4 reverse, ex-date
   2020-03-30, ratio 0.25 — now VERIFIED (massive 8.03→32.01 = 4.0×; dailies adjusted).
   Restore the `test_corporate_actions_universe.py` to the 7-event/real-XOP form and
   `test_adjusted.py` to assert 7 splits incl. XOP.
2. **Fix split-detection source.** Any split scan (the audit's split-jump scan,
   `detect_unregistered_splits` validation) MUST run on the **RAW massive bars over
   FULL history**, never on ORATS dailies (adjusted ⇒ structurally blind to splits).
   Re-run the integrity audit over the **full date range**, not 2024-Q2 — the bounded
   run never covered any split date, so its GREEN said nothing about split handling.
   The full-history raw scan should surface exactly the registered splits (SMH, the 5
   sector ETFs 2025-12-05, XOP) and nothing else; fail loud on any unregistered jump.
3. **Document the three conventions** in `docs/architecture/data_dictionary.md` and
   `RESEARCH_DATA_LAKE.md` (the table above + the moneyness landmine). Correct the
   `data_dictionary.md` section that currently says XOP was "refuted."
4. **Loader guard for the convention.** In `orats_lake.py` / the underlying loader,
   make it explicit (docstring + a helper or assertion) that `dailies` are adjusted and
   massive are raw; ensure `load_adjusted_ohlcv` (corporate_actions) is applied ONLY to
   the raw massive bars, never to dailies. Add a test that joining dailies-close to
   strikes for SMH across 2023-05-05 would mismatch (documents the landmine), and that
   the raw massive close matches the strikes scale on both sides.
5. Update PROGRESS/MASTER_LOG with the correction (cite this evidence); keep all the
   hard constraints (no contracts.py/LOCK/charter/registry/trial writes; no Claude
   trailers; advancement-gate terminology; hermetic tests; CI green).

## Done means

XOP re-instated + verified; split-detection runs on the raw source over full history
and is GREEN with exactly the known splits; the three conventions + moneyness landmine
documented; loader applies adjustment only to raw bars; tests cover the SMH/XOP
continuity and the dailies×strikes mismatch; #118 (or the fast-follow) CI green,
awaiting operator merge.

---
*Origin: Cowork oversight 2026-06-08 — two-source reconciliation against the live lake.
The executor's diligence was excellent but it verified XOP against ORATS dailies, which
are adjusted and cannot show splits; SMH (a known split) proves the convention. This
restores a real split and documents the raw/adjusted/as-traded split across the lake.*
