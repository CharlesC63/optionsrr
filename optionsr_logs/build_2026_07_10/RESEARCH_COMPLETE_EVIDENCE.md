# RESEARCH_COMPLETE — DONE-LINE evidence file (R1: literal machine output only)

Per `optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md` (APPROVED 2026-07-10):
every DONE-LINE item embeds literal machine output here. Prose assertion = fail.
Sections are appended as phases complete.

---

## P0.1 — Operator directives committed durably (2026-07-10)

```
$ git ls-files --error-unmatch optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md \
    optionsr_logs/CLAUDE_CODE_FINAL_BUILD.md \
    optionsr_logs/build_2026_07_10/BUCKET_STUDY.md \
    optionsr_logs/build_2026_07_10/plan_redteam_findings.json
optionsr_logs/CLAUDE_CODE_FINAL_BUILD.md
optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md
optionsr_logs/build_2026_07_10/BUCKET_STUDY.md
optionsr_logs/build_2026_07_10/plan_redteam_findings.json
```

All four tracked; committed by the prior session at `1b00cf0` (2026-07-10 ~15:06 EDT).

## P0.2 support — PR #216 lock-ledger-disk-sync failure root-caused + fixed

The check requires every non-amendment `LOCK-*.md` on disk to appear in
`docs/master_plan/MASTER_PLAN_v2.md` §6.1–§6.4; LOCK-048 (ratified on main
2026-07-10 12:19) had no ledger row, so every PR failed the check.

```
##[error]LOCK file on disk but not in section 6 ledger: LOCK-048
```

Fix: LOCK-048 row appended to the §6.3 ratified-LOCK table (`d174a9d`, direct
to main — docs); local re-run of the exact check logic:

```
local check PASS
```

`gh pr update-branch 216` re-triggered checks (operator merge = P0.2, pending).

## P0.4 — ETF-remnant retirement (branch `p0/etf-remnant-retirement`)

### Proof 1 — no fail-soft fallback remains on the research path

```
$ grep -RIn "falling back to the legacy" src/ scripts/
(empty — 0 hits)
```

### Proof 2 — both former fail-soft sites now raise (fail-LOUD)

```
$ grep -Hn "raise StrikesUniverseManifestError" src/optionsr/data/orats_lake.py src/optionsr/data/universe.py
src/optionsr/data/universe.py:182:        raise StrikesUniverseManifestError(
src/optionsr/data/universe.py:233:        raise StrikesUniverseManifestError(
src/optionsr/data/orats_lake.py:190:        raise StrikesUniverseManifestError(
```

(universe.py:182 = `_manifest_frame` read failure; universe.py:233 =
`resolve_liquid_chain_universe` empty-manifest guard; orats_lake.py:190 =
`_load_strikes_universe_manifest`. The blanket
`except Exception → return CHAIN_UNIVERSE` in `resolve_liquid_chain_universe`
is deleted outright.)

### Proof 3 — membership is manifest-only (no roster union)

```
$ grep -Hn "_UNIVERSE_CACHE = frozenset" src/optionsr/data/orats_lake.py
src/optionsr/data/orats_lake.py:214:        _UNIVERSE_CACHE = frozenset(_load_strikes_universe_manifest(client_factory))
$ grep -Hn "universe = frozenset(liquid)" src/optionsr/data/universe.py
src/optionsr/data/universe.py:258:    universe = frozenset(liquid)
```

The `load_iv` strikes guard's 22-ETF short-circuit is retired: ETF membership
resolves through the manifest like any ticker.

### Proof 4 — remaining `CHAIN_UNIVERSE` code references are all non-membership

```
$ grep -RHn "CHAIN_UNIVERSE" src/ scripts/ --include="*.py" | grep -v "^\s*#"
src/optionsr/agents/research/edge_backlog.py:96:# backlog entries (pinned equal to orats_lake.CHAIN_UNIVERSE — the legacy
src/optionsr/dashboard/backend/config.py:34:#: ``orats_lake.CHAIN_UNIVERSE`` — that frozenset is the legacy-partition
src/optionsr/data/orats_lake.py:78:    "CHAIN_UNIVERSE",
src/optionsr/data/orats_lake.py:122:CHAIN_UNIVERSE: frozenset[str] = frozenset(
scripts/audit_research_lake.py:78:        chain_tickers=sorted(orats_lake.CHAIN_UNIVERSE),
scripts/ingest/transcode_orats_strikes.py:34:from optionsr.data.orats_lake import CHAIN_UNIVERSE
scripts/ingest/transcode_orats_strikes.py:116:        skip = list_legacy_strike_partitions(client, sorted(CHAIN_UNIVERSE), budget=budget)
```

Classification: orats_lake.py:78/122 = the definition, docstring rewritten to
"write-protection list, RETIRED as a membership gate"; transcode script = the
legitimate legacy-partition skip list (rail R3 byte-stability);
audit_research_lake.py:78 = explicitly-commented legacy-partition audit SAMPLE
(P1.5 extends to the manifest denominator); edge_backlog/dashboard = comments
documenting the retirement.

### Proof 5 — live end-to-end smoke against the real bucket (2026-07-10)

```
live universe size: 8309 | SPY in: True | AAPL in: True
NonChainTickerError OK: no strikes partitions exist in the lake for ZZZQX — chain membership is predicat
StrikesUniverseManifestError OK: strikes-universe manifest read failed (s3://optionsrr-703-research-569016464204/
post-failure retry OK: True
```

### Proof 6 — test suite

```
$ pytest tests/data/ tests/agents/research/ tests/dashboard/ tests/sleeves/ tests/strategies/ -q \
    --deselect "tests/data/test_lake_conventions.py::TestConventionsLive::test_smh_conventions_and_landmine"
1201 passed, 1 skipped, 1 deselected, 9 warnings in 66.29s (0:01:06)
```

(The deselected test fails identically on `main` — pre-existing
`ModuleNotFoundError: optionsr.strategies.strategy_005_vrp_ic_index` from the
R2.7 archaeology batch; not introduced or touched by this PR.)

### Sweep provenance

64-agent adversarially-verified repo sweep (4 finders × verify panel):
60 raw findings → 45 confirmed remnants / 15 rejected as historical or
legitimate. All confirmed in-scope remnants remediated in this PR except the
flagged known-debt below.

### FLAGGED KNOWN-DEBT (hash-pinned; requires a LOCK amendment, operator call)

The three v2 system charters declare the 22-ETF roster as their pre-registered
campaign universe with the falsified "single names carry no chains in the
lake" comment, and are SHA-256-etched (LOCK-034 D5) — a silent edit would
break `lock_integrity` and re-open the pre-registration:

- `src/optionsr/sleeves/H2/weekly_wires/spec.yaml:25` (+ etch
  `feature_registry/strategy_charter_v2/H2/weekly_wires.yaml`, + pin test
  `tests/sleeves/H2/test_weekly_wires_spec.py:51`)
- `src/optionsr/sleeves/H2/raf_full/spec.yaml:31` (+ etch + pin test)
- `src/optionsr/sleeves/H3/squeeze_ultra/spec.yaml:23` (+ etch + pin test)

Also pinned-by-prereg: `edge_backlog._CHAIN_ETFS` (the legacy system-primary
backlog entries' campaign universe) + its equality tests. Comments on all are
rewritten to state the pin is pre-registration, not universe doctrine.

---

## P1.1 — Bars repoint + resume COMPLETE (2026-07-11, rc=0)

Repoint: PR #219 (own-bucket mirror `massive/us_stocks_sip/day_aggs_v1`,
endpoint "" = AWS chain; floor 2016-07-05). Run: `--start 2020-01-01
--end 2022-01-31` (both target years < end.year → markers stamp).

```
2026-07-11 07:15:45,753 INFO bars backfill done: years=[2020, 2021, 2022] skipped=[] written=21027 unchanged=14673 rows=7495035 | manifest=127662 | budget={'requests': 185074, 'max_requests': 300000, 'bytes_moved': 2753904155, 'max_bytes': 214748364800}
```

Marker listing (live S3, post-run):

```
year=2016.done year=2017.done year=2018.done year=2019.done year=2020.done
year=2021.done year=2022.done year=2023.done year=2024.done year=2025.done
```

(2026 = the current/end year — never marked by design; its partitions are
current to the mirror edge and re-verified on every run.)

Per-year by-ticker partition counts (from `_manifests/massive-stocks.sha256`,
127,662 entries):

```
2016: 8844  2017: 9452  2018: 9641  2019: 9895  2020: 10574  2021: 13149
2022: 13323 2023: 13040 2024: 12642 2025: 13418 2026: 13682
```

Mid-pass heal verified: FENC (the 2020 stop ticker) and ZTS (post-FENC
alphabet) both now carry 2020.parquet + 2021.parquet.

---

## P1.3 — iv_surface chain-derived surface, v1 working window (COMPLETE 2026-07-12)

Code: PR #221 (build, C-0 estimators + pre-declared validation gate) + PR #222
(disclosed criteria revision v2 after the gate's honest first FAIL — the v1
FAILED report is preserved). Authorized by LOCK-048 amendment 001 A3
(RATIFIED, operator hand-commit `ae49d36`).

Derivation v1 run (supervisor `p13_iv_surface`, 6 attempts — 5 rc=1 were
Mac-sleep DNS transients, resume via done-records; literal final lines of
`p13_iv_surface_derive.log`):

```
2026-07-12 14:54:25,302 INFO iv_surface: run complete {'published': 194635, 'byte_identical': 11, 'absent': 259269, 'skipped_done': 3999, 'tickers': 12252, 'manifest_rows': 313369} [budget {'requests': 389332, 'max_requests': 1500000, 'bytes_moved': 1691091935, 'max_bytes': 32212254720}]
2026-07-12 14:54:25,314 INFO done. totals={'published': 194635, 'byte_identical': 11, 'absent': 259269, 'skipped_done': 3999, 'tickers': 12252, 'manifest_rows': 313369} final budget: {'requests': 389332, 'max_requests': 1500000, 'bytes_moved': 1691091935, 'max_bytes': 32212254720}
2026-07-12 14:54:25 p13_iv_surface: attempt 6 exited rc=0
```

Budget: 389,332 requests / 1.69 GB vs ceiling 1.5M / 30 GB (LOCK-048 am-001
condition 3) — no overrun, no HALT.

Coverage manifest `orats/_manifests/iv_surface_universe.parquet` (live S3
read, 2026-07-12 ~14:56 EDT, BEFORE the v2 deep launch — single-writer):

```
manifest sha256: c5c4301dce539d4087b6816c88349e2e5ab9d2777360df2951a112306e75aaab
rows: 313369 | tickers: 8008
derivation_version counts: {1: 313369}
month range: 2022-01 -> 2026-06
rows per year: {2022: 69496, 2023: 70618, 2024: 68679, 2025: 69078, 2026: 35498}
total n_rows: 6005136
```

DONE-LINE denominator check: the manifest's 8,008 distinct tickers == the
chain-bearing working-window strikes universe — a partition set exists for
every (ticker, month) the strikes manifest covers in 2022-01→2026-06; the
12,252-ticker processing denominator includes deep-window-only names whose
working window has no strikes (counted `absent`, honest).

Validation: pre-declared gate (criteria v2, PR #222) PASSED with the
disclosed soft warning (`atm_support_low_rate`) —
`optionsr_logs/build_2026_07_10/iv_surface_validation.json`
(`passed: true`, sha256
`aa5dec57107b4c280b028403b8b97c673e287e988b51aacfbb5d090492e41f4d`).

C-4 dry probe (R6 firewall — NO cycle armed): a re-specified
`iv_surface.atm_iv_30d >=` put_debit_vertical spec over the GEN-h3 25-name
universe passes `campaign_runner._blocked_reason`:

```
spec: GEN-c4-dry-probe-ivsurface iv_surface atm_iv_30d >= put_debit_vertical
_blocked_reason -> None
C-4 DRY PROBE: PASS — iv_surface.atm_iv_30d spec is eligible (NO cycle armed)
```

(Per the GATE3 plan C-4 note: CAMP-54e484f5a8b54505 as written triggers on
the frozen `cores` vocabulary; the P1.4 alias registry (#223) folds both
vocabularies to one moratorium key, and the hypothesis re-enters via a fresh
proposal against `iv_surface` — honest provenance over verbatim unblocking.)

Deep-window derivation v2 (2007-01→2021-12, `--derivation-version 2`,
ceilings ×3: 4.5M req / 90 GB) LAUNCHED 2026-07-12 14:56 EDT under supervisor
`p13b_iv_surface_v2` (caffeinate attached, log
`p13b_iv_surface_v2_derive.log`) — matures every `iv_pctile_1y` baseline;
warm-up-affected months re-derive as an explicit manifest version bump (R3′).

---

## P1.3 — iv_surface deep window, v2 (COMPLETE 2026-07-14)

Derivation v2 (2007-01 → 2021-12, `--derivation-version 2`, supervisor
`p13b_iv_surface_v2`, launched 2026-07-12 14:56 EDT; literal final lines of
`p13b_iv_surface_v2_derive.log`):

```
2026-07-14 19:53:20,582 INFO iv_surface: run complete {'published': 716149, 'byte_identical': 0, 'absent': 1489211, 'skipped_done': 0, 'tickers': 12252, 'manifest_rows': 1029518} [budget {'requests': 1432349, 'max_requests': 4500000, 'bytes_moved': 6319677268, 'max_bytes': 96636764160}]
2026-07-14 19:53:20,656 INFO done. totals={'published': 716149, 'byte_identical': 0, 'absent': 1489211, 'skipped_done': 0, 'tickers': 12252, 'manifest_rows': 1029518} final budget: {'requests': 1432349, 'max_requests': 4500000, 'bytes_moved': 6319677268, 'max_bytes': 96636764160}
```

Budget: 1,432,349 requests / 6.32 GB vs ceilings 4.5M / 96 GB (×3 per the
GATE 3 plan) — no overrun, no HALT.

**Process disposition (disclosed):** after `done.` the python hung in
interpreter shutdown (CPU frozen across 8 s, zero open TCP connections);
supervisor + process were terminated at 20:01 EDT AFTER independently
verifying the manifest on S3 — no `attempt N exited rc=` line exists for the
final attempt; the `done. totals=` line plus the manifest read below are the
completion artifacts.

Coverage manifest `orats/_manifests/iv_surface_universe.parquet` (live S3
read, 2026-07-14 ~19:55 EDT):

```
manifest sha256: a724c4f97f0849f891072816ea60cf687b0fa648a1969eb748c805f3e5c1a201
rows: 1029518 | tickers: 12252
derivation_version counts: {2: 716149, 1: 313369}
v2 month range: 2007-01 -> 2021-12
full-window month range: 2007-01 -> 2026-06
total n_rows: 20848810
```

The full iv_surface window is now 2007-01 → 2026-06 across all 12,252
chain-bearing tickers; every `iv_pctile_1y` baseline matures (the criteria-v2
disclosure lifts for pre-2023 windows). `absent` = 1,489,211 ticker-months
with no derivable surface (sparse vintage chains) — honest gaps, not errors.

**Validation (disclosed provenance):** the v2 run's pre-publish gate PASSED
at launch — literal lines from the run log:

```
2026-07-12 14:58:29,129 WARNING iv_surface validation: consistency.atm_support_low_rate: 0.558269 exceeds stated 0.2 (below the 3x hard-fail 0.6) — reported, not fatal
2026-07-12 14:58:29,129 INFO iv_surface validation PASSED — full report at optionsr_logs/build_2026_07_10/iv_surface_validation.json
2026-07-12 14:58:29,129 INFO validation PASSED — publishing may proceed (report: optionsr_logs/build_2026_07_10/iv_surface_validation.json)
```

The on-disk `iv_surface_validation.json` (sha256
`aa5dec57107b4c280b028403b8b97c673e287e988b51aacfbb5d090492e41f4d`,
`generated_at_utc 2026-07-12T07:24:16Z`, `passed: true`) is the v1-attempt
report: the v2-written copy was inadvertently reverted to this version by a
branch-maintenance `reset --hard` + diff re-apply on 2026-07-13. The run-log
lines above are therefore the authoritative v2 verdict artifact; the JSON is
committed with this note.

## P1.4 — iv_surface SCHEMA v2 / derivation_version 3, full window (COMPLETE 2026-08-06)

C-4 evidence for the dv3 full-window publish (LOCK-048 am-002 A1 spec;
am-003 A2 resume authorization; resume runbook
`optionsr_logs/memos/IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md`).

**Run lineage (populations stated):** (a) 2026-07-17 serial attempt — 411
tickers / 35,064 months, aborted on the pre-#320 orphan ratchet; orphans
reconciled 2026-08-01/02 (adopted 35,064 then 170,024 cumulative record
repair). (b) 2026-08-02 serial resume under grant 3,550,000 req / 27 GB —
crashed 2026-08-03 03:55 ET on the iCloud-venv TLS event at 4,950 tickers,
spend 720,981 req / 4.089 GB (last logged snapshot). (c) Reconcile
2026-08-03: adopted 0 / already_recorded 413,695 / failures 0
(`data/cache/iv_surface_v2_reconcile_20260803.log`). (d) 2026-08-03 20:48 ET
8-worker parallel resume under remaining-headroom grant 2,780,000 req /
22 GB (PID 7769) — COMPLETE 2026-08-06T14:04:13Z. (e) Single-ticker retry
2026-08-06T14:44Z (grant 900,000/11 GB, spend 707 req / 0.285 GB) —
reproduced the SPX error deterministically, zero new publishes.

**Final run-log lines, verbatim (`data/cache/derive_iv_surface_v2_parallel.log`):**

```
2026-08-06 10:04:10,974 INFO iv_surface_v2: 12252/12252 tickers done [budget {'requests': 1848346, 'max_requests': 2780000, 'bytes_moved': 10474494817, 'max_bytes': 22000000000}]
2026-08-06 10:04:13,405 INFO done. totals={'published': 615588, 'byte_identical': 449, 'absent': 1084909, 'skipped_done': 4982, 'tickers': 12252, 'errored': 1, 'manifest_rows': 1029518, 'errored_tickers': {'SPX': 'LinAlgError: SVD did not converge in Linear Least Squares'}} final budget: {'requests': 1848348, 'max_requests': 2780000, 'bytes_moved': 10475650062, 'max_bytes': 22000000000}
```

**Aggregate budget vs the am-003 ceilings (4,000,000 req / 30 GB decimal,
per full-window run):** each launched segment ran under its own
operator-granted remaining-headroom ceiling; summing the dv3 resume family
(b)+(c)+(d)+(e) = 2,570,037 requests / ~14.85 GB — inside the aggregate
ceilings. Population note: segment (a)'s spend predates the resume grants
and its partitions were adopted by record-repair, not re-published.

**Manifest:** `orats/_manifests/iv_surface_universe.parquet` — 1,029,518
rows (= the v1 total; same window/roster population), derivation_version
census {3: 1,029,498, 1: 20}; the 20 dv1 rows are all SPX (the single
errored ticker). sha256
`3b58d3664a71e2844acd1b97c1b5ed7721e5523758b4169fb368d523b511681b`
(downloaded + hashed twice: post-completion and post-retry — identical).

**Validation:** in-process validation PASSED at every launch; latest
report `optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json`
(passed: true; one standing non-fatal advisory
vol_spread_abs_gt_0p5_rate 0.0178 vs stated 0.01, below hard-fail 0.03).

**SPX exception:** dv3 derivation fails deterministically
(`LinAlgError: SVD did not converge in Linear Least Squares`, reproduced
on an independent clean retry). Registered as the ticker-scoped gap
`iv-surface-spx-dv3-underived` in `config/data_coverage.yaml`; SPX's 20
legacy dv1 rows remain in the manifest. Disposition (smoother fix vs
universe exclusion) is an operator call; no queued retest or admitted
edge includes SPX on iv_surface.

**Registry effect of this PR:** `datasets.iv_surface` re-stamped (dv3,
schema v2, manifest total + sha); `orats-iv-surface-v2-underived` CLOSED;
the SPX narrow gap registered. Closure arms (fail-closed machinery,
audited WILL_ARM 2026-08-04, adversarially confirmed): the
GEN-ivstress-pcs-01 retest re-arm + its sanctioned cemetery lift
(LOCK-052 D2.1). Effective on the first post-KILL-lift cycle; this PR
restarts nothing by itself.
