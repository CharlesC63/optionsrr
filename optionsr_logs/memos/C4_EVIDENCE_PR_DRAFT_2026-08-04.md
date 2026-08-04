# C-4 EVIDENCE PR — PRE-DRAFT (iv_surface SCHEMA v2 / dv3 re-stamp)

**Status: DRAFT — DO NOT MERGE AS-IS.** Prepared 2026-08-04 while the
parallel publish fleet is RUNNING (PID 7769, 8 workers, mirror-off, relaunched
2026-08-03 20:48 EDT, ETA ~Thu 2026-08-06 — `PROGRESS.md:13264-13270`). Every
`{{DOUBLE_BRACE}}` token is a fact that DOES NOT EXIST YET and must be filled
from the literal run logs on completion day per the FILL-IN CHECKLIST (§5).
No placeholder may be guessed, projected, or copied from the duration/budget
*estimates* in the runbook — estimates are not evidence.

Authority notes: per LOCK-040 §D6.1 this draft derives and proposes; the
operator reviews, fills, and merges. This file targets only
`config/data_coverage.yaml` and `optionsr_logs/build_2026_07_10/RESEARCH_COMPLETE_EVIDENCE.md`
— neither is operator-only surface, and the C-4 convention pins exactly this
one-PR shape (`optionsr_logs/memos/IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:244-269`;
spec pin `IV_SURFACE_V2_SPEC.md:440-446` as cited there).

Facts inlined below (already true today, citations given):

- Window 2007-01 → 2026-06, `--derivation-version 3`, schema v2 (20 columns
  ending `borrow_30d`) — LOCK-048 am-003 A2 authorization quoted at
  `optionsr_logs/memos/IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:78-87`.
- Validation PASSED 2026-07-17 (`generated_at_utc: 2026-07-17T18:30:42.949480Z`,
  runbook §1 `:29-35`) and re-PASSED on the 2026-08-03 relaunch —
  `optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json:102`
  `"generated_at_utc": "2026-08-04T00:48:18.863585Z"` (= 2026-08-03 20:48 EDT),
  top-level `passed: true` (JSON-parsed this session), same non-fatal
  vol_spread warning (`PROGRESS.md:13268-13270`).
- Reconcile summary, 2026-08-03 fleet reconcile: **ZERO orphans — adopted=0,
  already_recorded=413,695 staged ticker-months, 1 request spent**; log
  `data/cache/iv_surface_v2_reconcile_20260803.log` (CITED ONLY — never read
  the staging dir or cache while the fleet runs; the summary is quoted from
  `PROGRESS.md:13261-13263`). Earlier reconciles for the record:
  411 tickers / 35,064 months already_recorded (`PROGRESS.md:12986-12988`,
  log `optionsr_logs/build_2026_07_10/p14_reconcile_orphans.log`) and the
  post-TERM 2,084-ticker / 170,024-month clean pass (`PROGRESS.md:13073-13076`).
- Final-line print site: `scripts/ingest/derive_iv_surface_v2.py:344`
  (`LOGGER.info("done. totals=%s final budget: %s", ...)`); the parallel
  fleet appends to `data/cache/derive_iv_surface_v2_parallel.log`
  (path pinned at `scripts/ingest/resume_iv_surface_v2_parallel.sh:80`, the
  "done. totals=" promise at `:13-14` of the same script).

---

## 1. Proposed `config/data_coverage.yaml` diff — dataset re-stamp

Follows the two precedent stamps byte-for-byte in shape:
`2194ee4` (v1 stamp, #226) and `1b6a35b` (v2-deep re-stamp, #237) — both
touch ONLY `last_updated` + the `datasets.iv_surface` `coverage_*`/`source`/
`note` fields (git show verified this session).

```diff
--- a/config/data_coverage.yaml
+++ b/config/data_coverage.yaml
@@ -15,7 +15,7 @@
 # Day counts are holiday-naive weekdays (the cemetery moratorium convention);
 # the measured NYSE-session counts are recorded in each gap's note.
 schema_version: "1.0"
-last_updated: "2026-07-15"
+last_updated: "{{COMPLETION_UTC_DATE}}"
 owner: "Lead-Runtime"
@@ (datasets.iv_surface, currently config/data_coverage.yaml:30-62) @@
     # Chain-DERIVED from the transcoded strikes lake (LOCK-048 am-001 A3, P1.3).
     # Versioned-derived: derivation_version lives in the coverage manifest
     # orats/_manifests/iv_surface_universe.parquet; re-derivation only via an
     # explicit --derivation-version bump (R3', never a silent overwrite).
-    provenance: "derived from strikes by scripts/ingest/derive_iv_surface.py"
+    provenance: >-
+      derived from strikes by scripts/ingest/derive_iv_surface_v2.py
+      (SCHEMA v2, derivation_version 3; v1/v2-deep history:
+      scripts/ingest/derive_iv_surface.py)
     # Stamped by the evidence PR of each derivation run (C-4).
-    coverage_start: "2007-01-03"   # v2 deep window landed 2026-07-14
+    coverage_start: "2007-01-03"   # SCHEMA-v2 (dv3) full-roster re-derivation landed {{COMPLETION_UTC_DATE}}
     coverage_end: "2026-06-24"     # strikes mirror edge (advances with top-ups)
     source: >-
-      optionsr_logs/build_2026_07_10/RESEARCH_COMPLETE_EVIDENCE.md §P1.3
-      (v1 2026-07-12: 313,369 ticker-months / 8,008 tickers, 2022-01 ->
-      2026-06; v2 deep 2026-07-14: 716,149 ticker-months, 2007-01 -> 2021-12;
-      manifest total 1,029,518 rows / 12,252 tickers, sha256 a724c4f9...;
-      validation gate PASSED both runs; C-4 dry probe PASSED)
+      optionsr_logs/build_2026_07_10/RESEARCH_COMPLETE_EVIDENCE.md §P1.3
+      (SCHEMA v2 dv3 {{COMPLETION_UTC_DATE}}: full window 2007-01 -> 2026-06,
+      12,252-ticker roster, manifest total {{MANIFEST_ROW_TOTAL}} rows, all
+      derivation_version=3, sha256 {{MANIFEST_SHA256_SHORT}}...; run totals
+      {{PUBLISHED_SKIPPED_ERRORED}}; validation gate PASSED 2026-07-17,
+      re-PASSED 2026-08-04T00:48Z on relaunch; reconcile 2026-08-03:
+      adopted=0 / already_recorded=413,695, zero failures. Prior stamps:
+      v1 2026-07-12 and v2-deep 2026-07-14, superseded by dv3.)
     note: >-
-      Full window 2007-01 -> 2026-06 across all 12,252 chain-bearing tickers
-      (v1=derivation_version 1 for 2022+, v2=2 for the deep window). Every
-      iv_pctile_1y baseline is now mature — the criteria-v2 immaturity
-      disclosure is LIFTED for post-2008 windows (the first ~252 obs of 2007
-      remain warm-up NaN by the binding rule below). 1,489,211 ticker-months
-      with no derivable surface (sparse vintage chains) are honest absences
-      recorded only by manifest omission.
+      Full window 2007-01 -> 2026-06 across all 12,252 chain-bearing tickers,
+      now uniformly SCHEMA v2 (20 columns ending borrow_30d) at
+      derivation_version 3 — the dv1/dv2 split is retired. Every
+      iv_pctile_1y baseline remains mature (post-2008 windows; the first
+      ~252 obs of 2007 stay warm-up NaN by the binding rule below).
+      Ticker-months with no derivable surface (sparse vintage chains) remain
+      honest absences recorded only by manifest omission
+      ({{ABSENT_COUNT_IF_LOGGED}} per the run totals; v1-era figure was
+      1,489,211 for the deep window alone).
```

Additionally the stale in-block comment MUST flip (it currently asserts the
opposite of reality; the runbook names this the re-stamp target,
`IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:254-260`):

```diff
@@ (config/data_coverage.yaml:53-57, the SCHEMA v2 comment) @@
-    # ---- SCHEMA v2 (LOCK-048 am-002 A1; pinned by
-    # optionsr_logs/build_2026_07_10/IV_SURFACE_V2_SPEC.md; NOT YET DERIVED —
-    # the v2 job runs post-merge with --derivation-version 3; the
-    # coverage_start/coverage_end stamps above still describe the v1 columns
-    # until the evidence PR of the v2 run re-stamps).
+    # ---- SCHEMA v2 (LOCK-048 am-002 A1; pinned by
+    # optionsr_logs/build_2026_07_10/IV_SURFACE_V2_SPEC.md; DERIVED
+    # {{COMPLETION_UTC_DATE}} with --derivation-version 3 — the
+    # coverage_start/coverage_end stamps above now describe the v2 columns;
+    # evidence: RESEARCH_COMPLETE_EVIDENCE.md §P1.3 dv3 appendix).
```

The `v2_column_roles` / `v2_nan_boundaries` / `v2_notes` blocks are BINDING
mirrors of code (`config/data_coverage.yaml` comment: "the ENFORCING registry
is code: src/optionsr/agents/research/column_roles.py") — **do not touch them**
in this PR.

## 2. Proposed gap-closure diff

The entry's own note pins the closure condition; the registry header forbids
deletion (`config/data_coverage.yaml:6-11` per the runbook `:261-265`).
Status flips, note is rewritten to past tense, the entry STAYS.

```diff
@@ (config/data_coverage.yaml:425-437, gap orats-iv-surface-v2-underived) @@
   - id: orats-iv-surface-v2-underived
     dataset: iv_surface
     tickers: "*"
     gap_start: "2007-01-03"
     gap_end: "2026-06-24"
-    status: open
+    status: closed
     source: "LOCK-052 D1; optionsr_logs/research/KILL (2026-07-22); config/data_coverage.yaml datasets.iv_surface SCHEMA v2 block"
     note: >-
-      Closes when the v2 derivation (derivation_version 3) is materialized and
-      its evidence PR re-stamps the dataset block. While open, iv_surface is
-      flagged OPEN COVERAGE GAP in the generator inventory — deliberate per
-      the operator's 2026-07-22 halt: no iv_surface campaign runs until the
-      feature layer the hypotheses actually need exists.
+      CLOSED {{COMPLETION_UTC_DATE}}: the v2 derivation (derivation_version 3)
+      is materialized over the full window and the evidence PR (this PR)
+      re-stamped the dataset block per its own closure condition. Evidence:
+      RESEARCH_COMPLETE_EVIDENCE.md §P1.3 dv3 appendix (manifest
+      {{MANIFEST_ROW_TOTAL}} rows, sha256 {{MANIFEST_SHA256_SHORT}}...,
+      validation PASSED). Closure arms the retest queue + the sanctioned
+      GEN-ivstress-pcs-01 lift (data/cemetery_lifts.yaml, LOCK-052 D2.1) on
+      the next loop cycle — which cannot occur until the operator lifts the
+      KILL; closing this gap restarts nothing by itself.
```

Also update the gap's leading comment block (`config/data_coverage.yaml:425-433`,
"are NOT YET DERIVED — the v2 job runs post-merge") to past tense in the same
spirit — exact wording operator's choice; keep the KILL cross-reference.

## 3. `RESEARCH_COMPLETE_EVIDENCE.md` appendix skeleton (§P1.3 form)

Append after the existing "P1.3 — iv_surface deep window, v2 (COMPLETE
2026-07-14)" section (`RESEARCH_COMPLETE_EVIDENCE.md:246`), imitating its
shape: heading, code provenance, literal final log lines in a fenced block,
budget-vs-ceiling line, live manifest read block, validation line.

```markdown
---

## P1.3 — iv_surface SCHEMA v2 (dv3), full window (COMPLETE {{COMPLETION_UTC_DATE}})

Code: PR #320 (resume-fix branch lake/iv-surface-v2-resume-fix, d982ecf —
per-ticker containment, finally-merge, merge_every 50, --reconcile-orphans,
SchemaVersionError fail-fast) on the spec-pinned v2 module
(IV_SURFACE_V2_SPEC.md; LOCK-048 am-002 A1). Authorized by LOCK-048 am-003
A2 (resume under ceilings 4,000,000 requests / 30 GB decimal, dv3, no
re-derivation of done sidecars).

Run history (all dv3, window 2007-01 -> 2026-06, 12,252-ticker roster):
- 2026-07-17 serial mirror-ON attempt: 411 tickers / 35,064 months, died at
  the pre-fix abort ratchet; repaired record-only via --reconcile-orphans
  (p14_reconcile_orphans.log: already_recorded 35,064, adopted 0, failures 0).
- Serial mirror-off resume + TERM stop + clean reconcile (2,084 tickers /
  170,024 months, adopted 0, zero failures — appended to
  p14_reconcile_orphans.log).
- 2026-08-03 fleet reconcile: ZERO orphans — all 413,695 staged ticker-months
  already in the coverage manifest, 1 request
  (data/cache/iv_surface_v2_reconcile_20260803.log); 18 SSL-window H-ticker
  failures (03:51–03:55 EDT, `grep -c 'ticker .* FAILED'` = 18, plus the
  trailing manifest-merge abort) contained per-ticker, all re-derived on the
  20:48 resume by design — final done.totals must show errored=0
  (checklist step 3).
- 2026-08-03 20:48 EDT parallel relaunch: resume_iv_surface_v2_parallel.sh,
  8 workers, mirror-off, remaining-headroom grant 2,780,000 req / 22 GB
  (aggregate under the 4M/30GB am-003 ceilings), PID 7769.

Literal final lines of data/cache/derive_iv_surface_v2_parallel.log
(print site scripts/ingest/derive_iv_surface_v2.py:344):

```
{{PASTE: last "run complete {...}" INFO line, verbatim}}
{{PASTE: the "done. totals={...} final budget: {...}" line, verbatim}}
```

Totals: {{PUBLISHED_SKIPPED_ERRORED}} (expect errored=0; any errored ticker
re-runs by relaunching the resume — done tickers skip via sidecar).
Aggregate budget across all dv3 runs: {{FINAL_BUDGET_SNAPSHOT}} vs the
am-003 ceilings 4,000,000 requests / 30,000,000,000 bytes — {{"no overrun,
no HALT" OR the honest HALT/resume account}}.

Coverage manifest orats/_manifests/iv_surface_universe.parquet (operator
live-S3 read AFTER the fleet exits — single-writer window):

```
manifest sha256: {{MANIFEST_SHA256}}
rows: {{MANIFEST_ROW_TOTAL}} | tickers: {{DISTINCT_TICKER_COUNT}}
derivation_version counts: {{DV_COUNTS — expect {3: {{MANIFEST_ROW_TOTAL}}}}}
month range: {{FIRST_MONTH}} -> {{LAST_MONTH — expect 2007-01 -> 2026-06}}
```

Denominator check (populations stated): manifest rows vs the dv1+dv2 total
1,029,518 (RESEARCH_COMPLETE_EVIDENCE.md §P1.3 2026-07-14) — state whether
identical and, if not, name the population difference before using either
number anywhere.

Validation: pre-declared v2 gate PASSED 2026-07-17
(generated_at_utc 2026-07-17T18:30:42.949480Z) and re-PASSED in-process at
the 2026-08-03 relaunch (iv_surface_v2_validation.json:
generated_at_utc 2026-08-04T00:48:18.863585Z, passed: true, same non-fatal
vol_spread warning). The driver re-runs validation before any publish with
no bypass flag.

Completed {{COMPLETION_UTC}}.
```

## 4. PR title + description + FILL-IN CHECKLIST

**Title (imitating 2194ee4/1b6a35b):**

```
feat(coverage): re-stamp iv_surface SCHEMA v2 dv3 full window + close orats-iv-surface-v2-underived (C-4 evidence)
```

**Description:**

```
C-4 evidence PR for the iv_surface SCHEMA-v2 (derivation_version 3) full-window
publish, per the convention pinned by IV_SURFACE_V2_SPEC.md and
IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md §4. One PR, three changes:

1. datasets.iv_surface re-stamp in config/data_coverage.yaml (provenance,
   source, note, stale SCHEMA-v2 comment) — precedent 2194ee4 (#226) /
   1b6a35b (#237).
2. Gap orats-iv-surface-v2-underived -> status: closed (entry retained,
   note rewritten to record the closure; registry forbids deletion).
3. RESEARCH_COMPLETE_EVIDENCE.md §P1.3 dv3 appendix with the literal final
   log lines, reconcile summaries, manifest sha + row total, and the
   validation verdicts (2026-07-17 PASS, 2026-08-03 re-PASS).

Sequencing note: closing the gap arms the retest queue and the sanctioned
GEN-ivstress-pcs-01 cemetery lift (LOCK-052 D2.1) on the NEXT LOOP CYCLE
ONLY — the loop is HARD-PAUSED and only the operator lifts the KILL. This
PR restarts nothing.
```

**FILL-IN CHECKLIST (completion day — Thu 2026-08-06 expected):**

1. Confirm the fleet exited cleanly: the LAST lines of
   `data/cache/derive_iv_surface_v2_parallel.log` must be the
   `run complete {...}` INFO line followed by
   `done. totals={...} final budget: {...}` (print site
   `scripts/ingest/derive_iv_surface_v2.py:344`; the parallel script promises
   this line only on clean exit, `resume_iv_surface_v2_parallel.sh:40-42`).
   An interrupted run has NO final-budget line — do not stamp from a
   periodic `[budget ...]` snapshot; reconcile + relaunch instead.
2. Paste those two lines verbatim into the §3 skeleton's fenced block.
   From them fill: `{{PUBLISHED_SKIPPED_ERRORED}}` (the totals dict —
   published / byte_identical / absent / skipped_done / errored / tickers /
   manifest_rows), `{{FINAL_BUDGET_SNAPSHOT}}` (the final-budget dict —
   NOTE this is the PARALLEL run's spend against its 2,780,000/22GB grant;
   state the serial runs' spend separately from the tail of their own logs
   and report the AGGREGATE against 4M/30GB, populations stated).
3. `errored` != 0? Relaunch the resume (done tickers skip), do NOT open the
   PR until errored=0 or the exceptions are individually dispositioned in
   the appendix.
4. Operator live-S3 manifest read (single-writer window, after exit):
   sha256 + row count + distinct tickers + dv counts + month range → fill
   `{{MANIFEST_SHA256}}` / `{{MANIFEST_SHA256_SHORT}}` (first 8 hex) /
   `{{MANIFEST_ROW_TOTAL}}` / `{{DISTINCT_TICKER_COUNT}}` / `{{DV_COUNTS}}` /
   month range. Precedent for the read block: the v1 §P1.3 manifest block
   (`RESEARCH_COMPLETE_EVIDENCE.md:203-210`).
5. `{{COMPLETION_UTC}}` = the timestamp on the `done. totals=` log line
   (UTC); `{{COMPLETION_UTC_DATE}}` = its date portion (also goes into
   `last_updated`). `{{ABSENT_COUNT_IF_LOGGED}}` = the `absent` field of the
   totals dict, or drop the parenthetical if the field is absent.
6. Run the dv-count sanity check: expect `{3: {{MANIFEST_ROW_TOTAL}}}` — any
   surviving dv1/dv2 rows mean the re-stamp claim "uniformly dv3" is FALSE;
   redraft the note, do not ship the claim.
7. Verify the drift test still passes after the yaml edit
   (`tests/agents/research/test_column_roles.py` guards the v2 roles mirror;
   this PR must not touch the roles block):
   `.venv/bin/python -m pytest tests/agents/research/test_column_roles.py`
   plus any data_coverage consumer tests.
8. Open ONE PR with exactly the three files' changes; cite this memo in the
   description; delete or supersede this DRAFT memo in the same PR or the
   session log.

## 5. NOTE — what closure does and does NOT do

- **Arming, not firing:** closing `orats-iv-surface-v2-underived` arms the
  retest-queue re-arm and the sanctioned `GEN-ivstress-pcs-01` cemetery lift
  (`data/cemetery_lifts.yaml`, `lifted_by: LOCK-052.md`; LOCK-052 D2.1 — the
  lift arms ONLY on this gap closing; queue entry already exists,
  `optionsr_logs/research/retest_queue.md:109-113`). Both trigger on "the
  next loop cycle" — which cannot occur while the loop is HARD-PAUSED. The
  re-arm becomes effective ONLY after the operator lifts the KILL per the
  KILL file's own conditions; every lift step (remove file, launchd
  bootstrap, refuel, ceiling) is OPERATOR-ONLY. This PR restarts nothing.
- **P3 mirror hygiene is a SEPARATE operator choice**, not part of this PR:
  the local `data/cache/orats_lake/.../iv_surface/` subtree is mixed-schema
  and stale after the mirror-off run. Runbook P2/P3 lays out the two sound
  options — (a) purge the subtree (~11.5 GiB back; research reads via
  facade/S3) or (b) full re-warm (~18-22 GB operator IAM GETs). Doing
  neither leaves the mixed-schema trap armed
  (`IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md:116-128`).
- Sibling gaps `orats-hvs-stale-and-sparse` and `orats-ivrank-stale-and-sparse`
  stay OPEN and are untouched by this PR (covered substitutes recorded in
  the registry; runbook `:311-319`).
- Per LOCK-040 §D6.1: this draft sets no thresholds, budgets, or gate values;
  the only numbers it will carry are measured run outputs pasted by the
  operator with their populations stated.

*Drafted 2026-08-04. All citations verified against the main working tree
this session; the reconcile log and staging dir were cited, not read (fleet
running).*
