# LOCK-048 amendment 004 — `underlying_features` realized-vol family + volume surface (DF-3)

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to make LOCK fixes (SESSION-19, 2026-07-23: "I give you authority for
fixes including lock fixes. please fix."). Ratified under that delegation via the
am-002 / am-003 ceremony: moved from `_staging/` to `optionsr_logs/decisions/`,
this status line flipped, and the file's sha256 appended to
`optionsr_logs/decisions/lock_manifest.txt` in the same commit. The DF-3 code it
authorizes shipped in PR #292 (`b28f8e4`) and the v2 full-roster derivation is
running under it.

**Amends:** LOCK-048 amendment 002 (RATIFIED 2026-07-17, `b7e147c`) Decision A1b
and its **Condition 4** ("Any further column addition ... requires a further
amendment"). This is that amendment: it ADDS columns to the pinned
`underlying_features` dataset. All other am-002/am-003 decisions and conditions
are unchanged. Additive.

**Provenance:** master-plan §12A **DF-3(a)**; Fable-5 audit
(`optionsr_logs/audits/FABLE5_DATA_FOUNDATION_AUDIT_2026-07-22.md`) **R4**
(range-based realized vol — "range-based is materially better and free here",
Molnár 2012 [17]; Yang & Zhang 2000; Garman & Klass 1980; Rogers & Satchell
1991). Built in SESSION-19 off `origin/main` (DF-1 present).

---

## Decision A1 — the realized-vol columns (B2-1 pins)

Six columns are added to `underlying_features` (per ticker, trade_date;
annualized-vol decimals). Windows are the shipped set `{20, 60}`; `hv_10d` is a
trivial authorized-on-request extension (identical estimators, N=10) — recorded
here so it is NOT a silent future addition. **Estimator formulas are the pin
(the B2-0-style C-0 pin); a formula change after the first partition write needs
a further amendment.** All are computed from the SAME split-and-dividend
back-adjusted OHLC (`optionsr.data.massive_bars_lake._adjust_one_ticker`), so the
within-day terms are back-adjustment-invariant and the cross-day terms are
corporate-action-neutral (an ex-date is never a fake gap). Each requires the
FULL window (`min_periods = N`); a partial window is honest NaN (never a
spuriously-small vol). Annualization basis: `sqrt(252)`.

Notation per day `t` (adjusted `O_t,H_t,L_t,C_t`):
`u_t = ln(C_t/C_{t-1})`, `o_t = ln(O_t/C_{t-1})`, `c_t = ln(C_t/O_t)`,
`rs_t = ln(H_t/C_t)ln(H_t/O_t) + ln(L_t/C_t)ln(L_t/O_t)`,
`gk_t = 0.5·ln(H_t/L_t)² − (2 ln2 − 1)·c_t²`.

| Column | Estimator | Formula | Notes |
|---|---|---|---|
| `hv_20d`, `hv_60d` | close-to-close | `sqrt(252) · std_{ddof=1}(u over trailing N)` | **ORATS `clsHv{N}d` parity** (log, total-return, demeaned). Finite at N returns (N+1 closes). |
| `hv_20d_yz`, `hv_60d_yz` | Yang-Zhang | `sqrt(252·(σ²_o + k·σ²_c + (1−k)·σ²_rs))`, `σ²_o=var_{ddof=1}(o)`, `σ²_c=var_{ddof=1}(c)`, `σ²_rs=mean(rs)`, `k=0.34/(1.34+(N+1)/(N−1))` | overnight-gap- and drift-aware; ~5–7× more efficient than cc. Variance clipped at 0 before sqrt. Same N-return boundary as cc. |
| `hv_20d_gk`, `hv_60d_gk` | Garman-Klass | `sqrt(252·mean_N(gk_t))` | within-day only → finite one row before cc/YZ (N bars, no prior close). Mean clipped at 0. |

ROLE: the `hv_{20,60}d` close-to-close columns are **alpha_candidate**
(trigger-eligible) — the vol-regime campaigns (`GEN-hvregime-longput-etf-01`,
`GEN-defvol-regime-pdv-01`, `GEN-rv10spike-dipbuy-cdv-01`) trigger on realized
vol as their conditioning regime. They are registered EXPLICITLY in
`column_roles.py` (alongside the pre-existing am-002 A1b `underlying_features`
rows, which this amendment finally code-enforces — see A6), so the
data_coverage mirror is exact; the `_yz`/`_gk` estimators fold to them and carry
no separate row.

## Decision A2 — multiplicity / dedup (LOCK-035, binding)

`src/optionsr/agents/research/column_aliases.py` gains six folds (LOCK-governed
edit — it widens the moratorium key-space):

- `hvs.hv_20d → underlying_features.hv_20d`, `hvs.hv_60d → underlying_features.hv_60d`
  — the bars-derived dataset is **canonical** (it is materialized from the lake;
  ORATS `hvs` is not in S3), matching the am-001 `cores → iv_surface` precedent.
- `underlying_features.hv_{20,60}d_yz → hv_{20,60}d`,
  `underlying_features.hv_{20,60}d_gk → hv_{20,60}d` — three estimators of ONE
  realized-vol estimand per window fold to the cc canonical, so a campaign
  occupies **one** family whichever estimator it triggers on (no multiplicity
  inflation).
- `dailies.volume → underlying_features.volume` (Decision A5). All folds are
  single-hop; `canonical_dataset_column` stays idempotent.

The analytically-preferred estimator for conditioning is Yang-Zhang (audit R4);
because it folds to the cc canonical, using it costs no extra family budget.

## Decision A3 — derivation_version 2 floor + operator run

The writer emits the realized-vol family unconditionally, so a partition can no
longer honestly be tagged `derivation_version=1` (v1 predates these columns).
`run_derivation`/the driver therefore **refuse `--derivation-version < 2`**
(`MIN_DERIVATION_VERSION = 2`) and default to 2. The am-004 full-roster
derivation (operator-run; lake write path is operator-only, LOCK-040) is:

    PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_underlying_features.py \
        --start-month 2016-07 --end-month <bars coverage_end> \
        --budget-requests 4000000 --budget-gb 15

It OVERWRITES the partial v1 lake (~1,000 tickers from 2026-07-17, am-003 R4
HALT) under the R3′ version guard (v2 > recorded v1, logged). Budget ceilings
are the am-003 table (4,000,000 requests / 15 GB up), code-enforced; overruns
HALT and require operator re-confirmation, unchanged.

## Decision A5 — the DF-3(b) volume surface

A seventh column, `underlying_features.volume`, is added: the **split-adjusted
daily share volume** from the Massive bars (`_adjust_one_ticker` volume factor),
which is the ORATS `dailies.volume` convention (split-adjusted, continuous
through splits — an absolute-threshold volume trigger stays comparable across a
split). This is the DF-3(b) rewire target: the ETF-volume campaign
(`GEN-etf-volflush-pcs-01`) triggers on `dailies.volume`, but ORATS `dailies` is
not in S3; `underlying_features.volume` surfaces the (already-owned) Massive
volume through the SAME research-lake loader (`orats_lake.load_iv`) the campaigns
use — no new cross-lake loader path. ROLE: default alpha_candidate
(trigger-eligible). Fold: `dailies.volume → underlying_features.volume` (A2).

**Open choices flagged for ratification** (defaults chosen; operator may revise):
(i) split-ADJUSTED vs raw as-traded volume — adjusted chosen for `dailies` parity
and split-continuity (the ETF universe barely splits, so it is near-moot for the
actual campaign); (ii) column home — placed in `underlying_features` because it is
the only bars-derived dataset in the `load_iv` store; it is a deliberate raw
passthrough beside the derived return features, not itself a "return feature".

**Mechanics honesty (DF-5/DF-6 boundary):** this makes Massive volume a
materialized, honestly-gated, trigger-eligible column. The already-admitted
`dailies`-based `GEN-etf-volflush-pcs-01` (loop-state) stays correctly
BLOCKED-ON-DATA on the unmaterialized `dailies` dataset name until the loop
regenerates the family onto `underlying_features.volume` at resume — the DF-1
gate keys on the dataset name, not the column alias (the documented alias
limitation). No campaign spec is edited here (the generated campaign is
runtime loop-state, not a repo artifact).

## Decision A4 — hvs → underlying_features consumption (DF-5 boundary)

This amendment MATERIALIZES the realized-vol columns and folds the trigger
vocabulary. Making the `hvs.hv_*`-triggered campaigns actually RUN against the
bars-derived columns (dataset-name resolution in the loader/data-gate, and the
`config/data_coverage.yaml` `hvs`/`dailies` dataset reconciliation) is **DF-5**
registry-reconciliation work, not authorized here. Until DF-5, those campaigns
remain honestly BLOCKED-ON-DATA on the (unmaterialized) `hvs` dataset name — the
DF-1 gate is correct; the fix is vocabulary, not this amendment.

## Decision A6 — code-enforce the underlying_features column roles (pre-existing gap)

am-002 A1b documented `underlying_features` roles (`correl_spy_252d` =
conditioner / "never a standalone alpha trial"; the rest alpha_candidate) in
`config/data_coverage.yaml`, noting the in-code registry "must carry these
(dataset, column) pairs when both branches are merged." That merge never
happened: `column_roles.py` carried only the iv_surface rows, so
`role_for("underlying_features","correl_spy_252d")` defaulted to alpha_candidate
and the column was trigger-eligible — a **fail-open** the in-code registry
exists to prevent. It was latent only because the dataset was unmaterialized;
**A3's derivation activates it**, so this amendment closes it in the same PR:
`column_roles.py` now registers all seven `underlying_features` roles (correl as
conditioner; idio/ret/dollar_vol/hv_20d/hv_60d/volume as alpha_candidate), a
`test_underlying_features_yaml_mirror_matches_code_registry` drift tripwire and a
`correl` enforcement test are added, and the `test_roles_pinned_verbatim` pin is
extended. No behavior changes for the alpha_candidate columns (default
preserved); `correl_spy_252d` becomes correctly inventory-excluded and
terminally rejected as a standalone trigger.

## Conditions

1. No gate constants, book rosters, `liquid_priced` thresholds, or the four-metric
   ship rule change. No arming (GATE 4) or paper/live (LOCK-029) authority granted
   or implied.
2. The estimator formulas (A1) and the alias folds (A2) are the pin — any change
   after the first am-004 partition write requires a further amendment.
3. `hv_10d` (or any other window / estimator / role change) is NOT authorized
   here; it is a one-line, one-amendment extension.
4. Budget ceilings and the R4 HALT-never-degrade rule are the am-003 table,
   unchanged.

## Signatures

- Operator: Charles Lyding — RATIFIED via explicit in-session delegation of
  LOCK-fix authority to the build session (2026-07-23).
- Drafted + ratified by: build session (Claude, SESSION-19 DF-3) under that
  delegation.
