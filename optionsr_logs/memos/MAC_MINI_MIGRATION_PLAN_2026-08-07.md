# MAC MINI MIGRATION PLAN — 2026-08-07

**Status:** PROPOSAL — NOTHING MOVED (the REPO_REORG_PLAN precedent: operator
approves phases before any act). Hardware, credential, iCloud, and TCC steps
are operator-executed; the session prepares scripts/manifests and verifies.
This plan supersedes the task-#6 standing items ".venv.nosync symlink" and
"repo relocation out of iCloud" — both dissolve into it.

## 0. Why now (the standing iCloud damage)

Four incidents this week alone (venv gutting, " 2" conflict files, scheduler
death, the download saga) — all with one root cause: the repo lives in
`~/Documents` and the ORATS bulk archive in `~/Desktop`, both under iCloud
Desktop & Documents sync, and both TCC-gated for launchd (the day-1
EX_CONFIG=78 failure). Compounding: the laptop's data volume is at **95%**
(859 of 926 GiB used, 46 GiB free) — transcodes and mirror top-ups are one
bad day from disk-full.

**Critical discovery during planning:** the laptop's Desktop shows a
`Desktop - Charles's Mac mini` folder — the mini is ALREADY on the same
iCloud account with Desktop & Documents sync ON. Moving the project to the
mini without addressing that recreates the identical failure mode on new
hardware. §2-C7 makes this a first-class decision.

## 1. Footprint (measured where possible; Phase 0 completes the byte census)

| Asset | Location today | Size | Migration vehicle |
|---|---|---|---|
| ORATS bulk archive (S3 seed + heal/transcode input) | `~/Desktop/ORATS_Historical_Bulk` | ~181.5 GB, 4,903 day zips (BUCKET_STUDY M1.0 byte-match) + 2026 subdir + ~12 GB heal re-downloads | SanDisk |
| Repo working tree (tracked) | `~/Documents/Projects/optionsrr` | few GB | git clone from GitHub (canonical) |
| Repo untracked/gitignored state — the statistical record's loose ends (runtime shadow jsonls, intents, handoffs/, quarantine dirs, quant_scratchpads, spend ledgers) | inside repo | Phase 0 measures | SanDisk (rsync overlay; NEVER re-derived) |
| `~/optionsrr_tranche2_bundles` (CLAUDE.md read-order target, ~-relative path) | home dir | small | SanDisk |
| .venv | inside repo | rebuilt, never copied | pip from pinned versions |
| Credentials/config outside repo: `~/.aws`, broker keys (Alpaca paper, tastytrade cert), ORATS token, gh/git auth, `~/.claude` (global settings/hooks/plugins + claude-mem DB), shell env | home dir | small | direct secure transfer (Phase 2) — NOT in plaintext on the drive unless the drive is encrypted |
| launchd plists (research-cycle, paper-shadow-cycle, preflight-watchdog, zerodte eod/intraday) | `~/Library/LaunchAgents` | trivial | re-templated with new paths, installed UNLOADED |

Note: `du` walks of the iCloud dirs time out — the full byte inventory runs
overnight in Phase 0 (`caffeinate` + log), and the copy itself is verified by
count + byte total against the M1.0 reference, not by trusting a walk.

## 2. Hard constraints

- **C1 — The shadow clock.** 7/10 today; Mon–Fri 15:45 fires; ROUTE DAY Thu
  2026-08-13. A missed or dirty fire slips the first fill. Therefore: no
  runtime cutover before route day (recommended path); all staging is
  non-disruptive to the laptop's fires.
- **C2 — In-flight work.** The EDGE-13 retest campaign is running on the
  laptop; it must complete and be journaled before any laptop wind-down. Same
  for the P0-fix-package merge.
- **C3 — No split-brain, ever.** At no moment may both machines have the
  launchd jobs loaded (double 15:45 fires would corrupt the runtime record;
  a double research tick could double-charge trials). Cutover order is
  mechanical: laptop `bootout` FIRST → final log delta → mini `bootstrap`.
- **C4 — TCC.** Fresh macOS denies launchd access to `~/Documents`/`~/Desktop`.
  The new layout avoids TCC-gated paths entirely — that class of failure
  should not exist on the mini.
- **C5 — Repro-manifest continuity.** Preregs pin the environment (Python
  3.12.12, numpy 1.26.4, pandas 2.3.3, scipy 1.17.1). The mini's venv is
  built to the SAME pins; Phase 2 asserts them.
- **C6 — Account shortname.** Scripts, plists, and CLAUDE.md's `~`-paths
  assume `/Users/charleslyding`. Same shortname on the mini strongly
  recommended; a different one requires an operator CLAUDE.md edit
  (operator-only surface) plus a path sweep.
- **C7 — iCloud on the mini (already ON).** Recommended: disable Desktop &
  Documents sync on the mini (operator reviews what that relocates), AND keep
  every OptionsRR asset outside `~/Desktop`/`~/Documents` regardless. The
  second half is non-negotiable in this plan; the first half is D4.

## 3. Target layout (mini)

- **Internal SSD:** `~/optionsrr` (repo; outside every synced/TCC-gated dir),
  `~/optionsrr_tranche2_bundles` (same ~-relative path), `.venv` as a plain
  in-repo dir (no `.nosync` hack needed once out of iCloud).
- **SanDisk 4TB — permanent resident data drive** (recommended, D3), APFS
  (encrypted — D5), e.g. `/Volumes/ORR-DATA`:
  - `ORATS_Historical_Bulk/` — the archive's new home (off iCloud AND off the
    95%-full internal disk; future vendor top-ups and heals land here);
  - `staging/` — one-time migration payload (logs snapshot, config bundle);
  - `backups/` — post-migration periodic rsync snapshots of repo + logs: the
    fund's statistical record gets a real backup for the first time.
- **S3 stays the canonical lake** (research reads it exclusively per
  LOCK-048); the mini just needs the same AWS credentials.

## 4. Phases

**Phase 0 — Inventory + runbook (session, laptop, read-only; tonight/Fri).**
Overnight byte census of bulk + logs; grep sweep for hardcoded
`/Users/charleslyding` and `~/Desktop/ORATS_Historical_Bulk` paths across
scripts/config/plists (transcoder takes paths as args per the heal runbook —
verify nothing else assumes the Desktop location); secrets inventory (where
each credential actually lives); plist re-templates; rsync include/exclude
manifests (" 2" conflict files EXCLUDED and quarantined, the
local_dup2 precedent); a step-by-step MIGRATION_RUNBOOK with exact commands.

**Phase 1 — Drive prep + data copy (operator plugs/format-approves, session
drives; Fri–Sat).** Format SanDisk APFS(-encrypted). Force-materialize any
iCloud-evicted files (`brctl download`), then resume-safe rsync of the bulk →
`ORR-DATA/ORATS_Historical_Bulk`; verify count + bytes vs the M1.0 reference
+ spot sha256s. First snapshot of optionsr_logs + untracked repo state →
`staging/` (final delta happens at cutover).

**Phase 2 — Mini staging (operator + a Claude session on the mini; weekend).**
Apply the iCloud decision (D4). Install homebrew/git/gh/Python 3.12.12;
transfer credentials securely; migrate `~/.claude` + claude-mem DB; clone the
repo from GitHub → `~/optionsrr`; rebuild venv to the C5 pins; overlay the
untracked state from staging; then verify: full research+sleeves suites,
drift gate (expect red only on the by-design unpinned squeeze_anticipation
etching), coverage tests, an S3 read smoke, and ONE manually-invoked shadow
cycle (shadow mode structurally cannot route) with outputs quarantined and
replaced by the cutover delta. Install the 5 plists with new paths but
LEAVE THEM UNLOADED.

**Phase 3 — Cutover (operator; recommended Fri 2026-08-15 or the 8/16–17
weekend — AFTER route day).** Preconditions: Thu 8/13 fill banked; EDGE-13
verdict journaled; P0 package merged; no campaign running. Sequence:
laptop `launchctl bootout` all 5 jobs → final optionsr_logs delta rsync →
push any unpushed commits → mini `bootstrap` all 5 → watchdog first report
all-green → Mon 8/18 15:45 fire verified exit 0 from the mini.
*Fast alternative (not recommended):* cutover this weekend so Mon 8/11 fires
from the mini — saves a week but puts a fresh machine's first-ever fire
inside the clock's final three days; one TCC or credential hiccup slips
route day. Choose only if migration speed outranks the 8/13 fill.

**Phase 4 — Laptop decommission (operator; after ≥3 clean mini fires).**
Laptop jobs stay unloaded permanently; laptop repo copy renamed
`ARCHIVED-...` read-only (or deleted after a verified backup snapshot);
frees ~200 GB on the 95%-full disk; SanDisk lives on the mini.

## 5. Failure modes and their controls

| Failure | Control |
|---|---|
| Split-brain double fire / double tick | C3 ordering; `launchctl print` on BOTH machines at cutover; watchdog on the mini only |
| iCloud-evicted (dataless) files silently skipped | materialize first; verify by count+bytes vs M1.0, never by trusting the walk |
| " 2" conflict duplicates imported into the clean home | rsync exclude + quarantine listing |
| venv version drift breaks repro manifests | C5 pin-file; Phase-2 assertion |
| TCC EX_CONFIG=78 on the mini | no TCC-gated path in any plist; logs to `~/Library/Logs` (existing watchdog/capture pattern) |
| Username mismatch breaks ~-paths | D2 decided before Phase 2 |
| Drive ships exFAT (permissions/symlink infidelity) | reformat APFS first |
| Mini's iCloud sync recreates the disaster | C7: assets outside synced dirs unconditionally; D4 for the sync itself |
| Statistical-record gap (untracked logs lost) | logs move by rsync snapshot + cutover delta, never re-derived; byte-compare CYCLES_LEDGER, artifacts, manifests |

## 6. Operator decisions needed

- **D1 — Cutover timing:** after route day (RECOMMENDED) vs this weekend.
- **D2 — Mini account shortname:** `charleslyding`? (yes strongly simplifies)
- **D3 — SanDisk role:** permanent resident data drive on the mini
  (RECOMMENDED) vs transport-only.
- **D4 — iCloud on the mini:** disable Desktop & Documents sync (RECOMMENDED)
  vs keep-but-avoid.
- **D5 — Drive encryption:** APFS encrypted (RECOMMENDED; password custody is
  yours).
- **D6 — Laptop end-state:** archived read-only vs wiped after verified backup.

## 7. Definition of done

Three consecutive clean 15:45 fires from the mini (watchdog green); one full
research-suite green run on the mini; drift gate identical to the laptop's
final state; archive byte-verified (count + bytes + spot hashes); statistical
record byte-continuous at cutover (CYCLES_LEDGER, artifacts, prereg/manifest
files); laptop jobs provably unloaded; first backup snapshot on ORR-DATA.
