# M1.5 / PR-ORATS-INGEST-001 — HALT report after AMENDMENT v1

**Date**: 2026-06-29
**Branch**: `m15/orats-ingest`
**Status**: HALTED before implementation
**Verification**: Independently re-derived (second adversarial pass) — every fact below was re-computed from scratch, not inherited.

## Executive summary

I re-read the original lead prompt and `PR-ORATS-INGEST-001_AMENDMENT_v1.md` as a combined unit and re-verified the working branch/base before editing. Amendment v1 introduced binding HALT triggers for schema width/date consistency and transition-date bracketing.

That verification found the actual local ORATS bulk contradicts amendment v1:

- Actual `min(file_date where header_width == 39)` is **2021-03-12**, not **2022-01-03**.
- Actual `max(file_date where header_width == 37)` is **2021-05-27**.
- `ORATS_SMV_Strikes_20211231.zip` is **39 columns**, despite amendment v1 stating pre-2022 files are 37 columns and requiring a 2021-12-31 -> 2022-01-03 boundary bracket.
- The 2021 transition is not strictly monotonic: `2021-03-12` is 39 columns, then `2021-03-15` through `2021-05-27` return to 37 columns, then `2021-05-28+` is 39 columns except corrupt/missing local zips.
- A full header audit also found one inspected CSV with width **0** (`2022-08-06`) and multiple local `BadZipFile` objects. These may be source-copy corruption or incomplete bulk artifacts, but they contradict the prompt's assumption that every zip contains one valid CSV.

Per amendment v1 §10 trigger 3 and §10 trigger 3c, I must not silently relax or reinterpret the date doctrine. I have HALTed and made no implementation changes.

**Bottom line (this pass):** the HALT is not merely "the boundary date is off by ~9 months." Amendment v1 is **internally self-contradictory on real data** — §2.4-REVISED (dispatch on *width*) and §6-REVISED rule 4 (validate on *date*: pre-2022 ⇒ OPRA must be NULL) cannot both hold for the 149 genuine 2021 trading days that ship 39 columns with populated OPRA symbols. No single-line edit resolves it; the operator must choose the doctrine. See "Why implementation is impossible" below.

## Independent re-derivation (adversarial second pass)

I did not take the first pass on faith. I re-ran the full width-by-date scan from scratch (identical by-year distribution, same `last_37 = 2021-05-27`, `first_39 = 2021-03-12`, 149 pre-2022 39-col days) and added three checks the first pass did not perform:

### Check A — internal `trade_date` rules out local mislabeling

If the 2021 39-col files were just mis-copied 2022 files, the schema mismatch would be a *local artifact*, not a real ORATS fact, and the right fix would be re-download — not an amendment. I opened the first data row of each boundary file and compared its **internal** `trade_date`/`ticker`/`cOpra`-presence against the filename:

```text
20070103: width=37 cOpra_col=False first_ticker='A' internal_trade_date='1/3/2007'
20210311: width=37 cOpra_col=False first_ticker='A' internal_trade_date='3/11/2021'
20210312: width=39 cOpra_col=True  first_ticker='A' internal_trade_date='3/12/2021'
20210315: width=37 cOpra_col=False first_ticker='A' internal_trade_date='3/15/2021'
20210527: width=37 cOpra_col=False first_ticker='A' internal_trade_date='5/27/2021'
20210528: width=39 cOpra_col=True  first_ticker='A' internal_trade_date='5/28/2021'
20211231: width=39 cOpra_col=True  first_ticker='A' internal_trade_date='12/31/2021'
20220103: width=39 cOpra_col=True  first_ticker='A' internal_trade_date='1/3/2022'
```

Every internal `trade_date` matches its filename. The 39-col 2021 files are **genuine 2021 data with real OPRA symbols** — this is true upstream ORATS schema evolution (OPRA columns first appear 2021-03-12, churn for ~10 weeks, then stabilize from 2021-05-28). It is NOT a copy/labeling bug, so "re-download and proceed on the 2022 boundary" is NOT a valid resolution.

### Check B — the width-0 file is a *valid* zip containing an *empty* CSV

`2022-08-06` is not a `BadZipFile`; it opens cleanly and contains a 0-byte member:

```text
zip size: 210 bytes
member: ORATS_SMV_Strikes_20220806.csv  uncompressed: 0
raw bytes: 0  repr head: b''
```

Consequence: even a pure width-dispatch reader needs an explicit empty-file guard, because a 0-byte CSV yields width 0 (∉ {37,39}) and would crash `pandas.read_csv`/header parsing rather than dispatch. This independently trips §10 trigger 3 ("column count NOT in {37,39}").

### Check C — full corruption inventory across all 20 years

```text
TOTAL unreadable/BadZip across all years: 81
width-0 (valid zip, empty CSV) files:     ['20220806']
```

81 of 4,903 local zips (~1.7%) cannot be opened at all. The original prompt §2.1 asserts "Each zip contains one CSV" with no dead-letter path defined for unreadable/empty members; neither prompt nor amendment specifies behavior here.

## Why implementation is impossible without operator input

These are not stylistic; each makes the §3 deliverables undefined on real data.

1. **§2.4 (width-dispatch) vs §6 rule 4 (date-validation) directly conflict.**
   §2.4-REVISED `read_orats_csv` injects NULL OPRA **iff `ncols == 37`** — purely width-driven, no date check — so a 39-col file always flows through with OPRA populated. But §6-REVISED rule 4 says: *"If a row in a pre-2022 source file has non-NULL `cOpra`/`pOpra` after injection, that's a bug — raise `OratsSchemaError`."* For all **149** real 2021 (pre-2022) 39-col days, width-dispatch populates OPRA and date-validation then rejects it. The two binding sections give opposite verdicts on the same rows. I cannot implement both.

2. **The §0 "natural restriction" invariant is false on real data.**
   §0 claims downstream code *"naturally restrict[s] to `trade_date >= 2022-01-01` by filtering on `cOpra IS NOT NULL`."* On the actual bulk, 149 pre-2022 days have non-NULL `cOpra`, so `cOpra IS NOT NULL` ⇏ `trade_date >= 2022-01-01`. Shipping this doctrine would silently mislead every downstream reader the doctrine claims to protect.

3. **§7.2 fixtures B/C are mis-specified.**
   Fixture B calls `2022-01-03` "first 2022 file" (fine) but the boundary integration test (Fixture C, `test_schema_boundary_2021_2022_unionable`) brackets `2021-12-31 -> 2022-01-03` — both of which are **39-col**, so it does not cross any 37→39 boundary and tests nothing. A real boundary bracket is `2021-05-27 (37) -> 2021-05-28 (39)`, plus a regression fixture for the `2021-03-12 (39) -> 2021-03-15 (37)` reversal.

4. **Corrupt/empty members have no defined contract** (Check B/C above).

## Re-verification facts

### Branch/base

Command excerpt:

```text
$ git rev-parse --abbrev-ref HEAD
m15/orats-ingest
$ git rev-parse HEAD
fd257783683a9bfd138afb7aec79f0a45e6da385
$ git merge-base HEAD main
fd257783683a9bfd138afb7aec79f0a45e6da385
$ git rev-parse main
fd257783683a9bfd138afb7aec79f0a45e6da385
```

This matches the original prompt base `main@fd25778`.

### Prompt/amendment hashes

```text
b35fccff1f6a0fba3605f87b89944347761cc2489852f98cf4e4c1aab160f4f9  optionsr_logs/handoffs/PR-ORATS-INGEST-001_Lead_prompt.md
a819e4a72ad730f8290c03edee32693eace76ee9525c536c4bb47be41e9eed42  optionsr_logs/handoffs/PR-ORATS-INGEST-001_AMENDMENT_v1.md
```

Amendment line count verified as 239 lines.

### Protected files

No protected files from original §3.3 were modified before this HALT. `git diff main -- src/optionsr/data/query_lake.py ...` produced no output.

`m15_halt_report.md` remains at repo root as instructed.

## Actual schema-width audit

I scanned headers from all local files matching:

```text
/Users/charleslyding/Desktop/ORATS_Historical_Bulk/*/ORATS_SMV_Strikes_*.zip
```

using Python `zipfile` and CSV header parsing.

### By-year distribution

```text
files 4903
2007 {37: 251}
2008 {37: 253}
2009 {37: 252}
2010 {37: 252}
2011 {37: 252}
2012 {37: 250}
2013 {37: 252}
2014 {37: 252}
2015 {37: 252}
2016 {37: 252}
2017 {37: 251}
2018 {37: 252}
2019 {37: 252}
2020 {37: 253}
2021 {37: 100, 39: 149, 'ERR:BadZipFile': 3}
2022 {0: 1, 39: 239, 'ERR:BadZipFile': 12}
2023 {39: 250}
2024 {39: 238, 'ERR:BadZipFile': 16}
2025 {39: 224, 'ERR:BadZipFile': 26}
2026 {39: 95, 'ERR:BadZipFile': 24}
width 0 count 1 min 20220806 max 20220806
width 37 count 3626 min 20070103 max 20210527
width 39 count 1195 min 20210312 max 20260624
mismatch_count 150
last_37 20210527
first_39 20210312
```

### Boundary days explicitly checked

```text
target 20211227 [('20211227', 39, '/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2021/ORATS_SMV_Strikes_20211227.zip')]
target 20211228 [('20211228', 39, '/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2021/ORATS_SMV_Strikes_20211228.zip')]
target 20211229 [('20211229', 39, '/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2021/ORATS_SMV_Strikes_20211229.zip')]
target 20211230 [('20211230', 39, '/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2021/ORATS_SMV_Strikes_20211230.zip')]
target 20211231 [('20211231', 39, '/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2021/ORATS_SMV_Strikes_20211231.zip')]
target 20220103 [('20220103', 39, '/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2022/ORATS_SMV_Strikes_20220103.zip')]
```

### 2021 run structure

```text
2021 runs: start end width count
['20210104', '20210311', 37, 47]
['20210312', '20210312', 39, 1]
['20210315', '20210527', 37, 53]
['20210528', '20211117', 39, 121]
['20211118', '20211119', 'ERR:BadZipFile', 2]
['20211122', '20211216', 39, 18]
['20211217', '20211217', 'ERR:BadZipFile', 1]
['20211220', '20211231', 39, 9]
```

Independently reconfirmed this pass: 2021 readable 37-col days = 100, readable 39-col days = 149.

### Full-row consistency samples

Selected full-file row-width counts, including header:

```text
20210311: {37: 688559}
20210312: {39: 697248}
20210315: {37: 664415}
20210527: {37: 674485}
20210528: {39: 681820}
20211231: {39: 700431}
20220806: {0: 1}
```

This confirms the mismatch is not just a header parsing artifact; inspected rows in the selected files are internally consistent at their observed widths.

## HALT triggers hit

### Amendment v1 §10 trigger 3 — AMENDED

Triggered:

- A 39-column CSV exists before 2022-01-01: `2021-03-12`, `2021-05-28` through at least `2021-12-31`.
- An inspected CSV has a column count not in `{37, 39}`: `2022-08-06` has an empty header / width 0.

### Amendment v1 §10 trigger 3c — NEW

Triggered:

- `min(file_date where ncols == 39)` is `2021-03-12`, not `2022-01-03`.
- There is also a one-day 39-column anomaly on `2021-03-12` before the later sustained 39-column run beginning `2021-05-28`.

### Original §10 trigger 10

Triggered:

- The actual source substrate contradicts amended §0 / §2.4 / §7.2 boundary facts.

## Files created/modified

No implementation files were created or modified.

Only this HALT report at repo root was updated:

```text
m15_halt_report.md
```

Pre-existing untracked file observed but not touched:

```text
LOCK-042_advancement_gate_carve_out_DRAFT.md
```

## §8 / §9 gates

Not run. The HALT condition was discovered during mandatory pre-implementation source verification. Running implementation gates would be misleading because no revised doctrine is available for the observed 2021 mixed-width reality and local corrupt/empty zips.

Gate status summary:

| Gate | Status | Reason |
|---|---:|---|
| Unit tests | NOT RUN | HALT before implementation |
| Golden record | NOT RUN | HALT before implementation; fixture boundary doctrine invalid |
| Daily ingest tests | NOT RUN | HALT before implementation |
| Expiry calendar tests | NOT RUN | HALT before implementation |
| Allowlist tests | NOT RUN | HALT before implementation |
| Idempotency proof | NOT RUN | HALT before implementation |
| Schema enforcement bad-input probe | NOT RUN | HALT before implementation |
| query_lake.py untouched | PASS | no diff vs `main` |
| Ruff | NOT RUN | HALT before implementation |
| mypy | NOT RUN | HALT before implementation |
| import_linter | NOT RUN | HALT before implementation |
| Full pytest suite | NOT RUN | HALT before implementation |
| Smoke mode | NOT RUN | HALT before implementation |

## Deviations from charter

- I did not implement §3 deliverables because amendment v1 §10 requires HALT on the observed date/width mismatch and boundary contradiction.
- I did not draft a normal commit message because there is no implementation commit ready for operator use.

## Operator decision needed

I have HALTed. Please review the local bulk facts above and issue amendment v2 before implementation resumes.

Specific doctrine decisions needed:

1. Should schema normalization dispatch purely by observed width `{37, 39}` regardless of date, with `cOpra`/`pOpra` NULL only for 37-column source files and populated for any 39-column source file, including 2021?
2. How should the one-day 2021-03-12 39-column anomaly followed by a return to 37-column files through 2021-05-27 be treated?
3. Should the boundary integration fixture change from `2021-12-31 -> 2022-01-03` to a bracket that actually crosses a 37->39 boundary, e.g. `2021-05-27 -> 2021-05-28`, and include a regression fixture for the `2021-03-12 -> 2021-03-15` 39->37 reversal?
4. How should corrupt local zips and the empty `2022-08-06` CSV be handled: re-source/re-download before M1.5, skip with manifested dead-letter, or HALT per-file during bulk transcode?

5. **Resolve the §2.4-vs-§6 contradiction explicitly.** If the answer to (1) is "dispatch on width," then §6-REVISED rules 3 and 4 must be restated in width terms (37-col source ⇒ OPRA MUST be NULL; 39-col source ⇒ OPRA MUST be non-NULL), and the §0 "`cOpra IS NOT NULL` ⇔ `trade_date >= 2022-01-01`" invariant must be struck or rewritten as "OPRA present ⇔ source was 39-col."

**Recommended doctrine (for operator ratification — NOT self-applied):** width-only dispatch is the only rule consistent with the real bulk. Concretely: (a) NULL OPRA iff `ncols==37`, populate iff `ncols==39`, independent of date; (b) §6 validation keyed on source width, not calendar year; (c) drop/replace the false §0 calendar invariant; (d) boundary fixtures `2021-05-27↔2021-05-28` (37→39) and `2021-03-12↔2021-03-15` (39→37 reversal); (e) explicit empty-member + BadZip dead-letter contract. Per original §10 trigger 9 and amendment L26, this doctrine choice is the operator's, so I have NOT implemented it.

I have HALTed. Please review changes locally, then provide amendment v2 or other explicit operator instruction before continuing.
