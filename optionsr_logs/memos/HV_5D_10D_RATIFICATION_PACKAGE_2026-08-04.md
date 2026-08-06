# hv_5d / hv_10d — operator ratification package (2026-08-04)

**Branch:** `lake/hv-5d-10d-columns` (code + tests only — NO derivation run, NO
lake write, NO vendor call, `data/cache/**` untouched; the iv_surface fleet was
not disturbed). Nothing in this package binds until the operator acts: merging
the branch, applying the YAML pastes, staging the amendment, and running the
materialization are four distinct operator acts, in that order.

---

## (a) Mechanism and provenance

### What changed in code (this branch — for operator merge review)

| Site | Change |
|---|---|
| `src/optionsr/ingest/massive_bars/underlying_features.py` | `HV_WINDOWS` `(20, 60)` → `(20, 60, 5, 10)` (append — v2 physical column prefix preserved, the am-004 append precedent). `HV_COLUMNS` / `OUT_COLUMNS` / the pinned arrow schema all auto-generate from it. `MIN_DERIVATION_VERSION` `2` → `3` (v2 partitions predate the 5/10d windows; the writer refuses to stamp lower — same logic as the am-004 floor). |
| `src/optionsr/ingest/orats/schemas.py` | `_UNDERLYING_FEATURES`: `hv_5d`, `hv_5d_yz`, `hv_5d_gk`, `hv_10d`, `hv_10d_yz`, `hv_10d_gk` added to `required_columns`, `dtype_map` (float64), and `allow_all_nan_columns` (warm-up months publish honest NaN). The unknown-column refusal + not-all-NaN validation now pin the set in both directions at v3. |
| `src/optionsr/agents/research/column_aliases.py` | `COLUMN_ALIASES` extended: `("hvs","hv_5d")→("underlying_features","hv_5d")`, `("hvs","hv_10d")→("underlying_features","hv_10d")`, and the four `_yz`/`_gk` folds to the cc canonicals. **This edit is LOCK-governed (it widens the moratorium key-space) — in the conservative (dedup) direction only:** the admitted hvs-keyed edges occupy the canonical keys the moment it lands, so no cemetery-blind twin can be re-mined. Merging this branch is the operator's governance act for it. |
| `scripts/ingest/derive_underlying_features.py` | Docstring/help updated (default `--derivation-version` is now 3 via the imported constant; no behavioral change beyond the floor). |
| Tests | Golden hand-computed hv_5d/hv_10d vectors, closed-form alternating-return vectors, min_periods/short-listing floor-edge, the extended verbatim pins, version-floor tests, and a NEW lake-layer look-ahead CI: `tests/ingest/massive_bars/test_underlying_features_truncation_invariance.py` (dense-cut whole-overlap probe + planted-look-ahead self-test, ported from the indicator CI convention) covering every per-ticker column incl. all 12 hv columns. This closes the previously flagged gap that truncation-invariance CI covered only the indicator layer. |

### Formula (zero new methodology)

The new columns replicate the pinned am-004 B2-1 family VERBATIM — the same
code path computes them (`_realized_vol_columns` iterates `HV_WINDOWS`):
close-to-close = `sqrt(252)` × ddof=1 rolling std of `ln(C_t/C_{t-1})` over the
trailing N returns, `min_periods=N`, split+dividend-back-adjusted OHLC via the
canonical research read-path adjustment, honest-NaN warm-up and non-positive/
NaN-price windows (never ORATS's spurious 0), plus the `_yz` Yang-Zhang and
`_gk` Garman-Klass companions with the pinned k-factor and clip
(`underlying_features.py`, `_realized_vol_columns`). No estimator,
annualization, min_periods, or NaN-policy choice was introduced.

### Number provenance (LOCK-040 D6.1 — no LLM-invented numbers)

- **5**: the preregistered `trigger_column: "hv_5d"` of `GEN-hv5-overshoot-vrp`
  (`optionsr_logs/research/generated_edges.json:7-9`, dataset `hvs`, admitted
  2026-06-17).
- **10**: the preregistered `trigger_column: "hv_10d"` of
  `GEN-rv10spike-dipbuy-cdv-01` (`optionsr_logs/research/generated_edges.json:282-284`,
  dataset `hvs`, admitted 2026-07-18).
- 252, ddof=1, min_periods=N, the YZ k-factor: the existing am-004 pins,
  unchanged.
- No ceiling, budget, threshold, or sizing number is set anywhere in this
  package; every such value below is an OPERATOR-SETS blank.

### Semantics note (already adjudicated — do not relitigate)

ORATS `hvs.hv_5d/hv_10d` are `orHv5d`/`orHv10d` (ORATS proprietary estimator);
the bars-derived canonical is clsHv-parity close-to-close. LOCK-048 am-004
already ruled this "same total-return realized-vol estimand" for 20d/60d and
folds even YZ/GK to one canonical; N=5/10 extends the identical treatment.

---

## (b) DRAFT — role registration (operator ratification act; NOT applied)

`config/data_coverage.yaml` is operator-only, and
`test_underlying_features_yaml_mirror_matches_code_registry` forces the YAML
`column_roles` paste and the in-code registry to land in the SAME commit. The
role rows are therefore NOT in this branch; the operator lands the following
three pieces together in one commit:

### (b.1) Paste into `config/data_coverage.yaml` → `datasets.underlying_features.column_roles` (after the `hv_60d` row)

```yaml
      hv_5d: alpha_candidate  # cc canonical; _yz/_gk fold here (one 5d family)
      hv_10d: alpha_candidate  # cc canonical; _yz/_gk fold here (one 10d family)
```

### (b.2) Paste into `datasets.underlying_features.warm_up` (after the `hv_60d` entry)

```yaml
      hv_5d: >-
        as hv_20d with N=5 (NaN until 5 log returns / 6 closes); _yz shares
        the boundary, _gk finite at 5 bars.
      hv_10d: >-
        as hv_20d with N=10 (NaN until 10 log returns / 11 closes); _yz shares
        the boundary, _gk finite at 10 bars.
```

### (b.3) Same-commit code edits (paste-ready)

`src/optionsr/agents/research/column_roles.py` — after the `hv_60d` row:

```python
        ("underlying_features", "hv_5d"): ROLE_ALPHA_CANDIDATE,
        ("underlying_features", "hv_10d"): ROLE_ALPHA_CANDIDATE,
```

`tests/agents/research/test_column_roles.py::test_roles_pinned_verbatim` — the
same two rows added to the pinned dict.

### (b.4) Alias-fold documentation edit (same paste session)

In `datasets.underlying_features.note`, both fold sentences: `hv_{20,60}d` →
`hv_{5,10,20,60}d`. In `provenance`, append:

```
      derivation_version 3 extends the family with hv_{5,10}d (identical
      estimators; windows are the preregistered GEN-hv5-overshoot-vrp /
      GEN-rv10spike-dipbuy-cdv-01 triggers, LOCK-040 D6.1)
```

Until (b.1)–(b.3) land, `role_for` folds the new columns to the canonical and
defaults them to `alpha_candidate` (the code default for unregistered
alpha-eligible columns) — behaviorally identical, so nothing fails open; the
explicit rows exist to keep the mirror exact.

---

## (c) DRAFT — LOCK-052 amendment 00N: four-edge hvs re-key (am-001 form; NOT applied)

```markdown
# LOCK-052 amendment 00N — the four hvs-triggered generated edges re-keyed to
# the bars-derived realized-vol canonicals (LOCK-048 am-004 family)

**Status:** DRAFT (binds nothing until the operator stages it out of
_staging/, pins it in lock_manifest.txt, and applies the appendix edits in the
same operator-directed commit per the LOCK-049 ceremony)
**Amends:** the dataset keys of the four hvs entries of
optionsr_logs/research/generated_edges.json (GEN-hv5-overshoot-vrp,
GEN-rv10spike-dipbuy-cdv-01, GEN-hvregime-longput-etf-01,
GEN-defvol-regime-pdv-01). LOCK-052 itself otherwise remains BINDING in full.
**Number provenance:** the amendment number is assigned from lock_manifest.txt
at staging (am-001 occupies 001). The window lengths 5/10 are the edges' own
preregistered trigger columns — nothing numeric is invented here.
**Why:** all four edges triggered on dataset hvs, which carries the registered
gap orats-hvs-stale-and-sparse (config/data_coverage.yaml, gap_start
2025-07-01), whose closure condition names "retiring hvs triggers in favour of
bars-derived realized-vol columns in underlying_features, LOCK-048 am-004
family". This amendment executes that retire arm, exactly as am-001 re-keyed
EDGE-13 to the datasets its campaign actually consumes; LOCK-052 am-001 also
already recorded that hvs has no backfill path and its chartered substitute is
the underlying_features realized-vol family.

## D1 — the re-keying

The substitute columns are the LOCK-048 am-004 canonicals the alias fold
points at (src/optionsr/agents/research/column_aliases.py: hvs.hv_{N}d ->
underlying_features.hv_{N}d for N in {5,10,20,60} once the
lake/hv-5d-10d-columns branch is merged).

- **D1.1 (effective on ratification):** GEN-defvol-regime-pdv-01's dataset
  becomes underlying_features (trigger_column hv_20d; op, threshold grid, and
  universe retained unchanged); GEN-hvregime-longput-etf-01's dataset becomes
  underlying_features (trigger_column hv_60d; op, grid, universe retained
  unchanged). hv_20d/hv_60d are materialized at derivation_version 2, so these
  two need no new columns. No moratorium key widens or narrows: the alias fold
  already maps the old keys onto the canonical keys
  (generated_hypothesis.py occupancy folding), so occupancy is IDENTICAL
  before and after.
- **D1.2 (conditional):** GEN-hv5-overshoot-vrp (hv_5d) and
  GEN-rv10spike-dipbuy-cdv-01 (hv_10d) re-key the same way ONLY after
  (a) the lake/hv-5d-10d-columns code change is merged, and (b) the operator
  runs the derivation_version-3 re-derivation that materializes the columns
  (memo section (d)). Until then they stay parked on hvs — the fail-closed
  default holds; no early re-arm is possible.

## D2 — registration prerequisite (nothing re-arms by silence)

window_covered fails CLOSED on any dataset the registry has never described.
underlying_features is already described; its hv_5d/hv_10d column_roles /
warm_up rows land with the memo's (b) paste. Coverage stamps for the v3 run
land only via the post-run evidence PR (section (d) step 5).

## D3 — supersession authority

The generated registry is an append-only occupancy record; per am-001's D3
pattern this amendment grants one-shot in-place supersession for exactly these
four entries: each amended entry preserves `superseded_dataset: hvs` verbatim
plus `amended_at` / `amended_by: LOCK-052 am-00N` fields, and nothing else in
the file is touched.

## D4 — no verdict is disturbed

The four entries record admissions, not verdicts; the LOCK-052 D2 batch
adjudication is untouched. Trial counters remain monotonic (LOCK-011/036); no
cemetery row is created, moved, or lifted; the loop remains HARD-PAUSED and
this amendment does not touch KILL or its lift conditions.
```

---

## (d) Materialization-run plan (OPERATOR-RUN; nothing here was executed)

**Nature of the run:** adding columns changes every partition's bytes — the R3'
byte guard admits no additive path, so this is a FULL re-derive/re-publish of
the whole roster at `--derivation-version 3` (the am-004/v2 precedent, run by
the operator with `scripts/ingest/derive_underlying_features.py`). A subset
roster is forbidden (cross-sectional `dollar_vol_pctile_21d`; the guard HALTs
it).

**Sequencing:** schedule ONLY AFTER the iv_surface fleet currently running in
`data/cache/**` completes — the run shares the staging area convention
(`data/cache/underlying_features_staging`), local bars mirror I/O, and the
operator's attention for HALT handling. Do not run them concurrently.

**Cost estimate (populations stated; the operator sets all budget values):**

- *Requests* — population: one fresh full-roster run at current code
  (post-PR-#298, +1 HEAD per partition), 1,192,556 manifest partitions ×
  (1 HEAD + 2 PUTs) ≈ **3,577,668 of the 4,000,000 am-003 request ceiling**
  (recorded in MASTER_LOG SESSION-21/-22: fresh-run headroom ~11%). Fits, with
  thin headroom — a mid-run HALT + resume is survivable (sidecar resume,
  byte-identical republish skips PUTs) but budget the full number.
- *Upload bytes* — population: the recorded v2 full run (13-column payload,
  23,452 tickers × 121 months) uploaded **13.36 GB of the 15 GB ceiling**.
  This branch adds SIX dense float64 columns (2 windows × 3 estimators — the
  family construction), payload 13 → 19 columns; naive column-count scaling
  gives ~13.36 × 19/13 ≈ **19.5 GB > the 15 GB am-003 ceiling**. Even the
  cc-only counterfactual (2 columns, ~15.4 GB) breaches it. Parquet
  compression of short-window hv columns (long NaN warm-ups compress well)
  may land lower, but plan for a breach: **the ceiling changes only by a
  LOCK-048 amendment ("not a bigger flag" — the am-003 precedent), with the
  new value OPERATOR-SETS: ____ GB.** Alternative the operator may prefer:
  measure actual bytes on a bounded smoke window first (see step 1).
- Both ceilings are code-enforced in the writer AND the driver; an over-ceiling
  budget is refused before any S3 call.

**Run sequence:**

1. *(optional, recommended given the bytes risk)* Smoke: a `--tickers`-scoped,
   throwaway-bucket or dry measurement of per-partition v3 bytes to replace
   the naive 19/13 scaling with a measured number before deciding the ceiling
   question. (A subset run must never target the production prefix — R3'.)
2. Merge `lake/hv-5d-10d-columns` + apply the (b) paste-commit.
3. If required, stage the LOCK-048 ceiling amendment (operator sets the
   number), THEN:
   `PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_underlying_features.py --start-month 2016-07 --end-month <OPERATOR-SETS current bars edge> --budget-requests <OPERATOR-SETS ≤ ceiling> --budget-gb <OPERATOR-SETS ≤ ceiling> [--publish-workers <OPERATOR-SETS; 16 in the v2 run>]`
   (`--derivation-version` defaults to 3.)
4. Validation: per-partition `validate_dataframe` runs pre-publish (unknown
   columns refused, all-NaN warm-up months admitted, PK uniqueness); the
   factor self-consistency tripwire and the R3'/R4 rails are unchanged.
5. C-4 evidence PR (operator): stamp `coverage_start`/`coverage_end`/`status`
   and the derivation_version-3 note in
   `config/data_coverage.yaml` → `datasets.underlying_features`, with the run
   totals (published/skipped/HALTs, final budget) quoted from the run log —
   the iv_surface/SESSION-21 precedent.
6. Ratify the (c) amendment: D1.1 immediately if desired; D1.2 arms only now
   that the columns are materialized.
7. Gap closure: with all four hvs triggers retired onto materialized
   bars-derived columns, the `orats-hvs-stale-and-sparse` closure condition's
   retire arm is satisfied — the operator flips its `status: open` in
   `config/data_coverage.yaml` (ratification act) citing this memo + the run
   evidence PR.

---

## (e) OPERATOR-CONFIRM flags

1. **Bytes ceiling breach risk (the load-bearing one):** naive scaling puts the
   v3 full publish at ~19.5 GB vs the 15 GB am-003 ceiling (population: scaled
   from the recorded 13.36 GB v2 run by payload column count 13→19). Options:
   (i) measure first (step 1), (ii) amend the ceiling (operator sets the
   number), (iii) ship cc-only hv_5d/hv_10d — but (iii) deviates from the
   family construction (every window ships 3 estimators by construction of
   `HV_COLUMNS`) and would need its own confirm; this branch implements the
   verbatim family.
2. **`_yz`/`_gk` twins ship with the new windows** (this branch's default, by
   construction of `HV_COLUMNS` — verbatim family replication). Confirm, given
   flag 1.
3. **HV_WINDOWS ordering:** appended `(20, 60, 5, 10)` to preserve the v2
   physical column prefix (am-004 append precedent), NOT numeric order
   `(5, 10, 20, 60)`. Legal either way at v3 since every partition is
   republished; append was chosen as the like-for-like move. Confirm.
4. **Alias-fold edit is in code on this branch** (LOCK-governed key-space
   widening, conservative/dedup direction only — both spellings of the two
   admitted edges' triggers now occupy one canonical key). Merging the branch
   is the ratification; if the operator prefers the fold to land with the (c)
   amendment instead, revert the `column_aliases.py` + `test_column_aliases.py`
   + `test_generated_hypothesis.py` hunks before merge.
5. **Role rows deferred to the (b) paste-commit** (forced by the YAML mirror
   tripwire + operator-only `config/data_coverage.yaml`); interim behavior is
   identical (fold + alpha_candidate default). Confirm the (b) text.
6. **MIN_DERIVATION_VERSION 2→3** means this code can no longer republish
   v2-shaped partitions at all (by design — never conflate schema
   generations). Any v2-era top-up still wanted must run from the pre-merge
   commit. Confirm the ordering of merge vs any pending v2 top-ups.
7. **In-place supersession of four generated_edges.json entries** (append-only
   discipline) needs the (c) amendment's D3 one-shot authority — the am-001
   precedent grants it per-entry; confirm the same grant here. Also confirm
   whether per-edge sim-substrate datasets (strikes chains + bars settlement,
   the am-001 D1 pattern) should be recorded in the same pass — verifying the
   four campaigns' sim paths in campaign_runner was out of scope for this
   branch.

---

## SITTING RULINGS (2026-08-06, round 3 — recorded against §d/§e)

- **Materialization path: SMOKE RUN FIRST.** Operator ruled: measure real
  bytes-per-partition on a small ticker slice after the iv_surface fleet
  completes, THEN the operator sets run ceilings from measured numbers;
  am-003 amended only if the measurement demands it. Full-width columns
  (cc + yz/gk twins) stand as merged pending that measurement.
- The alias-fold apply + four-edge re-key amendment remain staged for the
  post-measurement sitting continuation (the fold text in §b is unchanged).
