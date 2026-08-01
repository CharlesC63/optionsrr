# IV_SURFACE v2 — OPERATOR RESUME RUNBOOK (2026-08-01)

**Audience:** the operator. **Status of this document:** a PROPOSAL. Per
LOCK-040 §D6.1 (`optionsr_logs/decisions/LOCK-040_per_quant_charter.md:118-124`),
LLMs derive and propose; every number the operator types into a terminal —
budgets, windows, versions, workers — is the operator's own. Nothing below is
self-executing; the two S3-writing steps are operator-run on the RW MacBook by
the LOCK-045 IAM split ("MacBook RW / Mac mini R-only",
`optionsr_logs/decisions/LOCK-045_research_lake_substrate_and_facade.md:28`),
which is also the recorded norm for this job family ("Operator-run; the
LOCK-048 am-003 ceilings ... code-enforced in the writer AND the driver",
`config/data_coverage.yaml:244-246`).

Citation convention: plain `path:line` = current main working tree, verified
2026-08-01. `[branch]` = the fix branch `lake/iv-surface-v2-resume-fix`
(commit `d982ecf`, worktree `.claude/worktrees/wf_10f17466-ac4-2`); those line
numbers become the main-tree lines once the PR merges.

---

## 1. WHERE THINGS STAND

- **Code is built and merged (main):** module
  `src/optionsr/ingest/orats/iv_surface_v2.py`, driver
  `scripts/ingest/derive_iv_surface_v2.py`, validation harness — spec-pinned
  BEFORE any v2 partition write by
  `optionsr_logs/build_2026_07_10/IV_SURFACE_V2_SPEC.md:4-9` ("PINNED BEFORE
  ANY v2 PARTITION WRITE ... requires a further LOCK-048 amendment").
- **Validation PASSED 2026-07-17:**
  `optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json` — top-level
  `"passed": true`, `generated_at_utc: 2026-07-17T18:30:42.949480Z` (verified
  by JSON parse this session). The driver additionally re-runs validation
  in-process before any publish, no bypass flag
  (`scripts/ingest/derive_iv_surface_v2.py:31` [branch]: "validation always
  re-runs in-process first").
- **Financing is fully staged:** 234 assembled monthly
  `financing_YYYY-MM.parquet` (2007-01 → 2026-06) in
  `data/cache/iv_surface_v2_financing/` (counted this session). The raw SMV
  zip mirror is absent but NOT needed — zips are consumed only by
  `--stage-financing` (`scripts/ingest/derive_iv_surface_v2.py:204,157-166`
  [branch]), and staging is done.
- **The aborted 2026-07-17 run: 411 of 12,252 tickers done.**
  `data/cache/iv_surface_v2_staging/` holds exactly 411 done-record sidecars,
  `A.json` (mtime 2026-07-17 05:17:53) → `ALIM.json` (15:23:34), all
  `"complete": true, "derivation_version": 3` (AAPL.json spot-checked),
  summing to **35,064 published ticker-months**, 0 incomplete (computed this
  session over all 411 files). No run log for this attempt survives under
  `optionsr_logs/` or `data/cache/` (find over 2026-07-16..18 `*.log` returns
  only `p15_full_audit.log`); the done-records ARE the record.
- **Every one of those 35,064 partitions is an R3′ orphan.** The pre-fix
  manifest merge cadence was every 500 tickers
  (`src/optionsr/ingest/orats/iv_surface_v2.py:1167` main:
  `merge_every: int = 500`); the run died at 411 < 500, so zero coverage-
  manifest rows were merged. PROGRESS names this the blocker: "publish run
  never completed; blocked by PR #298 whole-run abort ratchet (orphan
  manufacture)" (`PROGRESS.md:12362-12364`); mechanism at
  `PROGRESS.md:12195-12196` ("each halt skips the trailing
  `merge_universe_manifest_v2`, manufacturing more orphans that trigger the
  same abort next run"). Side effect: the local mirror is **mixed-schema** —
  `data/cache/orats_lake/historical/AAPL/iv_surface/yyyy=2020/mm=01` is 20
  columns ending `borrow_30d` (v2) while the SPY twin is 10 columns (v1)
  (pyarrow-verified this session).
- **The fix is built, tested, NOT yet merged:** branch
  `lake/iv-surface-v2-resume-fix`, commit `d982ecf` on top of `8aee745`, 4
  files, +646/−67 (`git diff --stat 8aee745..d982ecf` verified). Contents:
  per-ticker failure containment with `S3BudgetExceededError` explicitly
  re-raised so R4 HALT never degrades (`iv_surface_v2.py:1426-1435` [branch]),
  trailing manifest merge moved into `finally` (`:1456-1459` [branch]),
  `merge_every` default 50 (`:1349` [branch]), fail-fast
  `SchemaVersionError` for `derivation_version < 3` (`:1371-1378` [branch]),
  metadata-only orphan reconciliation `reconcile_orphans` (`:1076` [branch])
  behind `ReconcileOnlyClient` (`:1043,1057` [branch] — GET only the coverage
  manifest + own sidecars, PUT only the manifest, never a partition re-PUT),
  and driver flags `--reconcile-orphans` / `--no-local-mirror`
  (`scripts/ingest/derive_iv_surface_v2.py:209,216` [branch]). I re-ran the
  two touched test files in the worktree this session: **64 passed** (builder
  reports 271 passed across all grep-found consumers).
- **The resume is already authorized.** LOCK-048 am-003 Decision A1 pins the
  ceilings ("`iv_surface` v2 publish (per full-window run) | 4,000,000 |
  30 GB", `optionsr_logs/decisions/LOCK-048_amendment_003_publish_ceilings.md:29-35`)
  and Decision A2 authorizes exactly this resume ("iv_surface v2 full window)
  RESUME under the new ceilings via the existing sidecar-only resume — no
  re-derivation, no version bump ... iv_surface v2 `--derivation-version 3`",
  `:46-52`). Code pins: `AM002_MAX_REQUESTS = 4_000_000` /
  `AM002_MAX_BYTES = 30 * 10**9` (decimal)
  (`src/optionsr/ingest/orats/iv_surface_v2.py:130-131` main, unchanged on
  the branch).

## 2. PRECONDITIONS (before any terminal command)

**P1 — Merge the fix branch.** Open the PR from
`lake/iv-surface-v2-resume-fix` (`d982ecf`), review, let CI run, merge. No
resume attempt on main-as-is: the pre-fix code re-manufactures the abort
ratchet (§1). The branch leaves v1 `iv_surface.py` (incl. the R3′ guard) and
the v1/strikes_ext/underlying_features `merge_every=500` untouched (builder
claim, grep-verified by the builder; v1 guard text confirmed unchanged at
`src/optionsr/ingest/orats/iv_surface.py:536,573-580`).

**P2 — Disk preflight.** Measured 2026-08-01: `/System/Volumes/Data` 926Gi,
859Gi used, **46Gi available, 95%** (df this session). Recommendation:
**mirror-OFF** (`--no-local-mirror`) — publish then adds ~0 local bytes,
while `--lake-cache` still serves the strikes reads
(`scripts/ingest/derive_iv_surface_v2.py:320-323` [branch]:
`local_mirror=None if args.no_local_mirror else args.lake_cache`). Mirror-ON
arithmetic: the current mirror iv_surface subtree is 12,252 ticker dirs,
8.3 GiB logical / **11.5 GiB allocated** (both measured this session; 4 KiB
block rounding over ~1M small files explains the difference), already
containing the 411 v2 tickers; a 20-column rewrite roughly doubles it
(~20-23 GiB allocated), and Time-Machine local-snapshot copy-on-write retains
every replaced file's old bytes (`PROGRESS.md:11523-11526`: "2,109,367-file
tree on a 94%-full APFS volume ... free-space fragmentation plus Time-Machine
local-snapshot copy-on-write on every replaced file") — worst-case transient
cost approaches the whole ~23 GiB against 46Gi free. Mirror-off avoids all of
it AND the dominant latency term (§3).

**P3 — Accept (and later resolve) the stale-mirror consequence.** Mirror-off
means the local `iv_surface` mirror subtree stays MIXED (411 tickers v2,
rest v1 — pyarrow-verified, §1) and goes stale relative to S3 after the run.
Any consumer assuming a uniform local-mirror schema will break; §12A DF-1
already directs "purge/ignore `data/cache/orats_lake`" as the stale-cache
trap (quoted at `data/cache/resume_v2_derivation.sh:15`). Post-run hygiene —
**operator's choice**, either is sound:
  (a) **Purge:** delete
  `data/cache/orats_lake/historical/*/iv_surface/` after the evidence PR —
  frees ~11.5 GiB; research reads go through the facade/S3, not this subtree;
  or (b) **Full re-warm:** re-download the v2 partitions to the mirror
  (operator IAM GETs, ~18-22 GB, needs the disk headroom of P2 anyway).
  Doing NEITHER leaves the mixed-schema trap armed.

**P4 — Machine prep.** Run on the RW MacBook (LOCK-045:28), with sleep
suppressed — the v1 precedent lost 5 of 6 supervisor attempts to Mac-sleep
DNS transients before caffeinate ("6 attempts — 5 rc=1 were Mac-sleep DNS
transients, resume via done-records",
`optionsr_logs/build_2026_07_10/RESEARCH_COMPLETE_EVIDENCE.md:186-188`;
"caffeinate attached" `:240`, `PROGRESS.md:9418`). Time Machine backups
during the run add APFS latency even mirror-off (P2 citation); consider
pausing automatic backups for the ~3-day window — operator's call.

## 3. THE SEQUENCE

### Step (i) — reconcile the 411 orphans (standalone, record-repair only)

The branch's docstring-pinned invocation
(`scripts/ingest/derive_iv_surface_v2.py:25-29` [branch]):

```
cd /Users/charleslyding/Documents/Projects/optionsrr
PYTHONPATH=src uv run --no-sync python scripts/ingest/derive_iv_surface_v2.py \
    --start-month 2007-01 --end-month 2026-06 \
    --budget-requests 4000000 --budget-gb 30 --reconcile-orphans
```

What it does: for each done-record month absent from the coverage manifest,
GET the partition's own `.manifest.json` sidecar, cross-check identity +
`n_rows` + non-empty `parquet_sha256`, HEAD the parquet, and merge ONLY
verified rows into the coverage manifest (`iv_surface_v2.py:1076` [branch] via
the shared `_merge_manifest_rows` `:966` [branch]). It performs **no
derivation and no partition PUTs** — `ReconcileOnlyClient` makes that a code
property, not a promise (`:1043,1057` [branch]). Failures are recorded in
`summary["failures"]` and logged, never adopted, never fatal. Budget is
required by the driver ("`--budget-requests and --budget-gb are required to
reconcile (rail R4)`", `scripts/ingest/derive_iv_surface_v2.py:258-259`
[branch]); ceiling enforced `:263` [branch]; HALT exits 3 `:268-269` [branch].
Expected spend: ~2 requests per orphan month × 35,064 months ≈ **~70k
requests** plus the manifest read-modify-write — trivial against the 4M
ceiling. Idempotent (re-run safe; test `test_reconcile_orphans_is_idempotent`,
included in the 64 I re-ran). Check the logged summary: adopted-row count
should be ≈ 35,064 and `failures` empty before proceeding.

### Step (ii) — the resume publish

The pinned invocation (`scripts/ingest/derive_iv_surface_v2.py:34-36`
[branch]; identical to the main-tree pin at
`scripts/ingest/derive_iv_surface_v2.py:25-28` main) plus the mirror-off
flag, launched under the v1 supervisor pattern (caffeinate + nohup +
log-capture — `RESEARCH_COMPLETE_EVIDENCE.md:186-193,238-241`;
`data/cache/resume_v2_parallel.sh:22-31` is the literal nohup precedent):

```
cd /Users/charleslyding/Documents/Projects/optionsrr
nohup caffeinate -i env PYTHONPATH=src .venv/bin/python \
    scripts/ingest/derive_iv_surface_v2.py \
    --start-month 2007-01 --end-month 2026-06 \
    --budget-requests 4000000 --budget-gb 30 --derivation-version 3 \
    --no-local-mirror \
    >> optionsr_logs/build_2026_07_10/p14_iv_surface_v2_publish.log 2>&1 &
```

(The log path/name is a proposal following `p13`/`p13b`; the window MUST stay
2007-01..2026-06 or the sidecars won't match — the uf precedent's warning,
`data/cache/resume_v2_parallel.sh:18-19`.)

Resume semantics: the 411 done tickers are skipped via sidecar with zero S3
calls (`iv_surface_v2.py:1250` [branch] `"skipped_done": 1`); per-ticker
failures are now contained and reported (`:1428-1435` [branch]), the manifest
merges every 50 tickers (`:1349` [branch]) and always once more in `finally`
(`:1456-1459` [branch]) — an abort can no longer strand rows.

**Duration arithmetic (populations stated):**
- Measured v2 rate, mirror-ON serial: 411 tickers in 10.1 h (done-record
  mtimes 05:17:53 → 15:23:34, 2026-07-17) ≈ **41 tickers/hr** — population:
  the first 411 alphabetical tickers of the roster. Representativeness check:
  their 35,064/411 ≈ 85.3 months/ticker vs the full-roster 1,029,518/12,252 ≈
  84.0 (manifest total per `config/data_coverage.yaml:40-45`,
  `PROGRESS.md:9906-9910`) — the sample is not month-count-skewed.
- Mirror-ON projection: (12,252 − 411)/41 ≈ 289 h ≈ **~12 days** — consistent
  with SESSION-24's "re-budgeted 3-6 days + disk pre-flight"
  (`PROGRESS.md:12395`) only if mirror-off or parallel.
- Mirror-OFF: py-spy on the underlying_features publisher measured ~75% of
  2.22 s/publish in the local-mirror `os.replace`, residual ~0.55 s
  (`PROGRESS.md:11517-11527`) ≈ **~4× publish-latency reduction** —
  population: underlying_features publishes on this same volume, NOT
  iv_surface. Applying it: ~41 × 4 ≈ 164 t/hr → 11,841/164 ≈ 72 h ≈
  **~3 days wall, serial mirror-off**. Treat as an estimate carrying the
  cross-dataset assumption.
- Progress is observable: one log line per 100 tickers with the live budget
  snapshot (`iv_surface_v2.py:1446-1452` [branch]).

**Budget arithmetic (populations stated):**
- Requests: publish = 1 HEAD + 2 PUTs per partition
  (`src/optionsr/ingest/orats/iv_surface.py:536,573-580`). Remaining
  partitions ≈ 1,029,518 − 35,064 ≈ 994,454 (population: the v1 coverage-
  manifest ticker-month total — v2 derives off the same strikes mirror over
  the same window, so partition count ≈ v1's) → ≈ 2.98M, plus manifest
  read-modify-writes (11,841/50 ≈ 237 merges × 2) ≈ **~3.0M vs the 4M
  ceiling (~75%)**.
- Bytes: v1 10-column uploads totalled 1.69 GB / 194,635 partitions +
  6.3 GB / 716,149 partitions ≈ 8.8 KB/partition
  (`RESEARCH_COMPLETE_EVIDENCE.md:191-196`, `PROGRESS.md:9906-9910` —
  populations: the two v1-schema runs); 20 columns ≈ 2-2.5× per partition →
  **~18-22 GB vs the 30 GB decimal ceiling**.
- Verdict: **feasible but tight — monitor the snapshots.** On overrun the
  HALT is automatic and typed (`S3BudgetExceededError` → exit 3,
  `scripts/ingest/derive_iv_surface_v2.py:330-331` [branch]), explicitly NOT
  contained per-ticker (`iv_surface_v2.py:1426-1427` [branch]), and the
  resume is sidecar-safe: reconcile again (step i), then relaunch step (ii)
  — with the trailing `finally` merge, a HALT no longer manufactures
  orphans. Ceiling changes, if ever needed, are operator-only via a further
  am-003-style amendment.
- End-of-run check: the summary now carries `errored`/`errored_tickers`
  (containment). Expect 0; any errored tickers re-run by simply relaunching
  step (ii) — done tickers skip via sidecar.

## 4. AFTER THE RUN — the C-4 evidence PR (ONE PR)

Follow the v1 pattern exactly (commits verified in git:
`2194ee4 feat(coverage): stamp iv_surface v1 window ... (#226)` and
`1b6a35b feat(coverage): re-stamp iv_surface coverage_start -> 2007-01-03
(v2 deep window landed 2026-07-14) (#237)`; evidence-doc precedent
`RESEARCH_COMPLETE_EVIDENCE.md` §P1.2/P1.3 with literal run-log tails). The
spec pins this as post-merge step (4): "coverage stamps + evidence PR per the
C-4 convention" (`IV_SURFACE_V2_SPEC.md:440-446`). One PR containing:

1. **Re-stamp `datasets.iv_surface`** (`config/data_coverage.yaml:30-52`):
   the `source`/`note` block currently describes v1 columns "until the
   evidence PR of the v2 run re-stamps" (`config/data_coverage.yaml:58-62`);
   update it with the v2 run facts (derivation_version 3, schema_version 2,
   manifest row total + sha, validation verdict), per the block's own rule
   "Stamped by the evidence PR of each derivation run (C-4)"
   (`config/data_coverage.yaml:36`).
2. **Flip the gap** `orats-iv-surface-v2-underived` → `status: closed`
   (`config/data_coverage.yaml:425-437`; its note: "Closes when the v2
   derivation (derivation_version 3) is materialized and its evidence PR
   re-stamps the dataset block"). Never delete the entry
   (`config/data_coverage.yaml:6-11`).
3. **Attach run evidence:** the literal final log lines of
   `p14_iv_surface_v2_publish.log` (published/skipped/errored totals + final
   budget snapshot), the reconcile summary from step (i), and the manifest
   sha — appended to `RESEARCH_COMPLETE_EVIDENCE.md` following §P1.3's form.

**What closing the gap arms automatically** (no extra action in the PR):
- The registry header: "the retest queue re-arms automatically on the next
  loop cycle ... re-arm/lift conditions are fail-CLOSED"
  (`config/data_coverage.yaml:6-11`).
- The sanctioned cemetery lift for `GEN-ivstress-pcs-01`
  (`data/cemetery_lifts.yaml:42-68`, `lifted_by: LOCK-052.md`): its
  `retest_condition` is exactly this gap closing — "iv_surface v2 derivation
  (derivation_version 3) closes the orats-iv-surface-v2-underived gap ->
  re-run the FULL campaign (discovery 2016-07-05..2025-02-14, OOS
  2025-04-21..2026-04-20) ...; the gate disposes fresh"
  (`data/cemetery_lifts.yaml:60-68`), per LOCK-052 D2.1 ("The lift arms ONLY
  when the `orats-iv-surface-v2-underived` gap closes",
  `optionsr_logs/decisions/LOCK-052_charter_v3_rebasing.md:62-69`). The queue
  entry already exists (`optionsr_logs/research/retest_queue.md:109-113`,
  queued 2026-07-29).
- NOTE the sequencing honestly: "next loop cycle" cannot occur while the loop
  is HARD-PAUSED — the re-arm becomes effective only after the operator lifts
  the KILL (§5). Closing the gap does NOT itself restart anything.

## 5. WHAT THEN UNBLOCKS

The KILL's own lift condition becomes genuinely satisfiable — the derived-
feature data (A1) it names would now be materialized. The KILL file text,
verbatim (`optionsr_logs/research/KILL`, read-only this session):

> HALTED 2026-07-22 by operator instruction: pause the research loop until the
> derived-feature data (A1) is materialized. The loop generated good hypotheses
> but every campaign returned BLOCKED-ON-DATA / UNDERPOWERED because the hv/
> iv_surface feature columns are not in the lake. Do NOT resume (remove this file
> + bootstrap the launchd job + refuel credits + raise the ceiling) until A1 is
> fixed. See the A1 diagnosis.

**The lift steps — "remove this file + bootstrap the launchd job + refuel
credits + raise the ceiling" — are OPERATOR-ONLY.** No session may touch the
KILL file or the launchd job (CLAUDE.md standing rail), and "The loop remains
KILLed until the operator lifts it per the KILL file's own conditions"
(`LOCK-052_charter_v3_rebasing.md:48-50`). This memo's only role is to note
that after §4 lands, the operator CAN choose to lift; whether and when is
theirs.

Two sibling gaps stay OPEN and are NOT touched by this run — both have
covered substitutes on datasets that DO exist:
- `orats-hvs-stale-and-sparse` (`config/data_coverage.yaml:386-398`): closes
  on an ORATS bulk top-up "or on retiring hvs triggers in favour of
  bars-derived realized-vol columns in underlying_features, LOCK-048 am-004
  family"; the alias fold `hvs.hv_{20,60}d -> underlying_features.hv_{20,60}d`
  is already canonical (`config/data_coverage.yaml:310-316`).
- `orats-ivrank-stale-and-sparse` (`config/data_coverage.yaml:403-414`):
  "iv_pctile_1y on the derived iv_surface is the covered substitute".

## 6. ALTERNATIVE NOT TAKEN — parallel publish

If ~3 days serial mirror-off is too slow, the verified pattern exists in the
underlying_features family: `data/cache/resume_v2_parallel.sh` (16-worker
publish pool, byte-identical to serial "proven: workers=1 vs workers=16
produce identical parquet + manifest; 41 tests pass; R4/R3' rails hold under
the fan-out", script header lines 4-13; worktree branch
`df-3-parallel-publish`; ~0.55 s/partition ÷ 16). **No iv_surface parallel
publisher exists today** — grep for worker/thread machinery in the v2 driver
and library returns nothing (verified this session on the branch) — so this
route needs its own port, adversarial review, and PR before it can run. It
was correctly left out of the resume-fix branch (concurrency is a separate
change class; uf precedent treated it as its own cutover). Recommendation:
run serial mirror-off now; port parallelism only if a future full-window
re-derivation (dv4+) makes 3 days recurring.

---

*Prepared 2026-08-01. All `path:line` citations re-verified against the main
working tree and the `lake/iv-surface-v2-resume-fix` worktree this session;
measurements (df, du/stat walk, done-record census, pyarrow schema probes,
test re-run) performed this session and dated inline.*
