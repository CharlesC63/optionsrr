# PBO pre-registration drafts — SHARED HEADER, RECORDED FACTS, AND IMPLEMENTATION CONTRACT

> STATUS: **DRAFT — STAGING ONLY.** `optionsr_logs/decisions/**` is
> operator-only. This file and its three sibling option drafts live in
> `_staging/`, wire NOTHING, and are in no manifest. `_staging/` is invisible to
> `lock_integrity.yml` (`:36` `cd optionsr_logs/decisions`, `:60` `for f in
> LOCK-*.md` — no recursion), to `lock-ratification-completeness.yml`
> (manifest-driven only), and to `lock-ledger-disk-sync.yml`
> (`:42` `find … -maxdepth 1`). Ratification is a separate operator act.

Shared front matter for the three mutually-exclusive drafts:

- `LOCK-0NN-am-DRAFT-pbo-optionA.md` — binding fifth gate leg at PBO ≤ 0.50
- `LOCK-0NN-am-DRAFT-pbo-optionB.md` — binding fifth gate leg at PBO < 0.20
- `LOCK-0NN-am-DRAFT-pbo-optionC.md` — mandatory reported diagnostic, no
  threshold binds, with a pre-registered escalation

At ratification the chosen option is merged with this header into ONE file and
moved into `optionsr_logs/decisions/`.

---

## Number allocation — NOT YET ALLOCATED, operator decision OD-J8

The tranche-2 central allocation table allocates NOTHING to this item. Verified
free at HEAD `c3f4d85`: `ls optionsr_logs/decisions/ | grep LOCK-027` returns
exactly `LOCK-027_validation_recalibration.md`, so **LOCK-027 has ZERO
amendments** and `LOCK-027_amendment_001_*.md` is the natural target. This
bundle does not claim it — see `RESIDUAL_DECISIONS.md` OD-J8. Whatever number is
chosen, the filename MUST match `^LOCK-[0-9]{3}_amendment_.*\.md$`
(`lock-ledger-disk-sync.yml:44-46`) or CI will demand a
`docs/master_plan/MASTER_PLAN_v2.md` §6 ledger row.

## Shared header (all three options)

**Status:** DRAFT (pre-operator-commit) — flip to `RATIFIED` on ratification.
**Amends:** LOCK-025 §D5 — the STANDING ruling on PBO. `LOCK-025_phase0_gate_hardening.md:76`
reads "### D5 — Single-strategy PBO is DEMOTED to informational" and `:83-84`
reads "The genuine multi-strategy PBO (`lib/afml/pbo.compute_pbo`, CSCV) remains
available". **No LOCK has ever made any PBO binding.** Options A and B
additionally amend LOCK-027 (they add a gate constant); Option C does not.
**No existing gate threshold changes** under any option: AUC ≥ 0.55, path-IC ≥
0.04, DSR > 0.95, net Sharpe > 1.0 (`gates.py:78-81`) are untouched.
**Authority:** operator ratification, acting on Fable-5 audit R11(c)
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:148`) and the §2.2
item-3 adjudication (`audit:27`).

## Recorded facts (all three options)

### F1 — PBO is report-only today, and grid-only

`campaign_runner.py:700 pbo = _grid_pbo(cell_rows)` is the SOLE call site.
`campaign_runner.py:168-169` states it "never feeds ``evaluate_gate``, never
changes a verdict, and touches no gate constant (LOCK-027)".
`types.py:111 pbo: dict[str, object] | None = None` carries it.
`gate.py:56 advanced = stage_b.verdict == "ADVANCE" and delta1.verdict ==
"SURVIVE"` has no PBO term. `a1_pre_paper.py:572` renders it under the prefix
`"- **PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:** "`.
Single-threshold campaigns carry `pbo=None` and receive no PBO control at all —
the same curated/generated asymmetry the audit flags as M2 (`audit:90`).

### F2 — CSCV configuration is DATA-DEPENDENT, not pinned

`pbo.py:62 S = max(2, min(10, T // 2))`, decremented to even at `:63-64`, with a
`T >= 4` guard at `:65-66`, and `:77 for J in combinations(range(S), half)`.
S reaches 10 — C(10,5) = 252 partitions — only at T ≥ 20. At T = 4, S = 2 and
the statistic can only take the values {0.0, 0.5, 1.0}.

### F3 — The null centre of this statistic depends on `n_configs`

`pbo.py:94 oos_rank = (np.argsort(np.argsort(oos_sharpes))[winner] + 1) /
n_strategies` with `pbo.py:97 if oos_rank <= 0.5`. Over only `n` admissible
ranks {1/n, 2/n, …, 1}, at n = 3 the admissible ranks are {1/3, 2/3, 1} so only
LAST place scores as a loss — a null centre near 1/3, not 1/2. At even n the
null centre is near 1/2. **A single scalar PBO threshold therefore does not mean
the same thing at n = 3 as at n = 4**, and both widths occur in this repo's own
history. This is measured, not asserted — see the calibration section of each
option and `_staging/PBO_NULL_CALIBRATION_2026-07-23.json`.

### F4 — The six real observations, and where they come from

`_staging/PBO_OBSERVATIONS_2026-07-23.json` transcribes every CSCV PBO
observation this repository had produced as of 2026-07-23: six, all from
GENERATED grid campaigns, at `n_configs` 3 or 4.

**PROVENANCE — READ BEFORE CITING.** All six source artifacts are excluded from
git by the per-clone rule `.git/info/exclude:35` (`optionsr_logs/research/`).
`git ls-files optionsr_logs/research/artifacts/` returns 6 tracked files and
**none of them is one of the six PBO-bearing campaigns**. They exist on exactly
ONE machine. The snapshot is therefore a TRANSCRIPTION carrying each source
file's sha256, not a derivation any CI job or other clone can reproduce. No
ratified text may describe these numbers as repo-verifiable, and none of the
three drafts does.

| correlation_id | edge_id | n_configs | n_days | PBO |
|---|---|---|---|---|
| CAMP-15f64c72f089467e | GEN-termslope-calm-condor-01 | 4 | 1899 | 0.000000 |
| CAMP-fefed5aedd144670 | GEN-ivrank-elevated-condor-h3 | 3 | 27 | 0.047619 |
| CAMP-bdacbc2523b74572 | GEN-hvregime-longput-etf-01 | 4 | 150 | 0.333333 |
| CAMP-2839de0851a4447f | GEN-skewrich-putcredit-h2-01 | 4 | **4** | 0.500000 |
| CAMP-df5a4968b5ab46da | GEN-rv10spike-dipbuy-cdv-01 | 3 | 109 | 0.666667 |
| CAMP-fbf485b4d7cb49db | GEN-ivstress-pcs-01 | 4 | 1015 | 0.849206 |

### F5 — A binding leg requires a new constant in `lib/afml/gates.py`

`gate.py:1-9` states "no gate literal (0.95 / 0.04 / 0.55 / 1.0) is ever written
here (LOCK-027 §7)". The pre-registered thresholds live at `gates.py:77-87`.
CLAUDE.md's hard rules say constants live ONLY in `lib/afml/gates.py`. Options A
and B therefore necessarily amend LOCK-027; Option C does not touch it.

### F6 — Doctrine/code divergence this decision must resolve (OD-J10)

`docs/manual/OptionsRR_CLAUDE_MANUAL.md:375` pins PBO to "the same 6×2
partition" (C(6,3) = 20 splits) while `pbo.py:62` yields S = 10 (252 splits) at
T ≥ 20. Manual `:85` simultaneously says a strategy that skips any AFML stage
"cannot be promoted no matter how good they look on a notebook". Leaving PBO
doctrinally mandatory but operationally undefined is the worst of the available
states. Every option below records the resolution; the resolution ITSELF is
operator decision **OD-J10**.

### F7 — Retroactive effect: NONE

`models/registry.yaml:34 current_live: {}`. The production promotion terminal
`optionsr_logs/research/held_promotions/` **has never been created on disk in
either checkout** — four-probe: exact-path `ls` fails in both roots, basename
`find` empty, `find -type d` empty, symbol `grep -RHn` over
`src/ tests/ scripts/ docs/` returns 14 hits (`loop.py:15`,
`promotion_bridge.py:81`, `run_loop_cycle.py:210`,
`scripts/ci/check_promo_branch.py:49`, `docs/architecture/promotion_flow.md:10`,
…). Zero promotions have ever been held, so a fifth gate leg re-adjudicates
nothing.

---

## Implementation contract (Options A and B only) — COMPLETE, and DEFERRED

Options A and B are DOC-ONLY at ratification. Implementation is deferred to a
separate item. This contract is recorded here in full so the ratified text is
not self-inconsistent with the code it governs. An implementing change that does
not satisfy every clause is non-compliant with the amendment.

**(P1) Constants.** Add to `src/optionsr/lib/afml/gates.py`, after the existing
pre-registered block at `:78-87`:

```python
SHIP_PBO_MAX = <0.5 under Option A | 0.2 under Option B>
PBO_MIN_CONFIGS = <OD-J4>
PBO_MIN_DAYS = <OD-J3>
```

and add all three names to `__all__` at `gates.py:49-75`, which currently
enumerates every pre-registered constant (`BH_FDR_Q`, `BINOM_ALPHA`,
`SHIP_AUC_MIN`, `SHIP_DSR_MIN`, `SHIP_PATH_IC_MIN`, `SHIP_SHARPE_MIN`,
`STAGE_A_MIN_EFFECT_BPS`, `STAGE_A_MIN_EVENTS`, `STAGE_A_MIN_TSTAT`,
`TRADING_DAYS_YEAR`). No CI test enforces `__all__` completeness
(`grep -rn "__all__" tests/afml/` → no hits), so omitting them would not fail
the build — it would silently break the one-place-lists-everything property
LOCK-027 §7's single-source doctrine leans on.

**(P2) Gate.** In `src/optionsr/agents/research/gate.py`: extend the import at
`:14-21`, add `"pbo_max": SHIP_PBO_MAX` to `SHIP_THRESHOLDS` at `:27-32`,
compute the three-disposition verdict per §D2 of the chosen option, and amend
`:56 advanced = …` to require `pbo_verdict in ("PASS", "N/A")`. Fold
`NOT_EVALUABLE` into the existing `underpowered` branch at `:61-63` so it
resolves UNDERPOWERED with no cemetery row.

**(P3) Packet header split.** `a1_pre_paper.py:571` currently renders
`header = ["", "## Reported diagnostics (not gates)", ""]`. Under A or B the PBO
leg is BINDING, so it must NOT be printed under that header. Split the section:
the binding leg gets its own header; anything still report-only keeps the old
one.

**(P4) Packet prefix.** `a1_pre_paper.py:572`'s prefix
`"- **PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:** "` becomes a
gate-leg prefix naming the ratified ceiling.

**(P5) Single-threshold branch.** `a1_pre_paper.py:574-575` currently returns
`f"{prefix}n/a (no grid family; single-threshold or blocked campaign)."`. That
branch must render the §D5-mandated sentence VERBATIM. Changing only the shared
`prefix` (as an earlier draft of this plan proposed) does NOT satisfy §D5 —
the single-threshold branch has its own literal.

**(P6) Tests — FOUR assertions across THREE test functions**, all in
`tests/agents/reporting/test_a1_pre_paper.py` unless noted:
  - `:395 assert "## Reported diagnostics (not gates)" in text` (header)
  - `:396 assert "PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:" in text`
  - `:412 assert "PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:** n/a — " in text`
  - `:418 assert "no grid family; single-threshold or blocked campaign" in text`
    (function `test_pbo_diagnostic_line_na_for_single_threshold_campaign`)
  plus `tests/agents/research/test_gate.py:93-96` gains
  `assert SHIP_THRESHOLDS["pbo_max"] == SHIP_PBO_MAX` and four new cases
  (PASS / FAIL / NOT_EVALUABLE / N-A), and
  `tests/agents/research/test_campaign_runner_grid.py:588`'s comment
  "it changes no verdict (the gate never reads .pbo)" becomes false and must be
  rewritten (the test body itself still passes — it never calls
  `evaluate_gate`).

**(P7) Not touched.** `config/ship_rule.yaml` is the LOCK-018 sleeve-promotion
gate, hash-pinned in `lock_manifest.txt` as `../../config/ship_rule.yaml`, and
is a DIFFERENT gate from the research-loop four-metric gate. Touching it would
force a manifest re-pin and a LOCK-018 amendment. `src/optionsr/contracts.py`,
`models/registry.yaml`, `config/costs.yaml` and `data/cemetery.parquet` are
likewise untouched.
