# ops/launchd — daily shadow-cycle launchd job (OPERATOR INSTALL ONLY)

**WARNING: installing this job is an operator act.** The plist invokes
`scripts/broker/stage_canary_intents.py` and `scripts/broker/run_paper_cycle.py`,
which are operator authority (LOCK-029 D5,
`optionsr_logs/decisions/LOCK-029_broker_stack_closure.md:113-116`: "The
operator-run verification scripts under `scripts/broker/**` are operator
authority"). An LLM session drafted these files but may not install, load,
kickstart, or run them; the files arm nothing by sitting in the repo. Every
command below is for the operator's own hands.

## What this job is

`com.optionsrr.paper-shadow-cycle.plist` automates the manual two-command daily
shadow routine for `canary-spy-vertical-01`
(`optionsr_logs/memos/SESSION-24_HANDOFF_2026-07-30.md:44-52`) at 3:45pm ET on
weekdays — IMMEDIATE QUEUE item 1, "Optional: wire a launchd job ~3:45pm ET"
(`SESSION-24_HANDOFF_2026-07-30.md:70`), gap G2 in
`optionsr_logs/memos/PAPER_FILL_GAP_MAP_2026-07-31.md:32-33`. It is the
mitigation for G1's silent-stall failure mode (a skipped trading day silently
stalls the 10-clean-day shadow clock, `PAPER_FILL_GAP_MAP_2026-07-31.md:29`).

- **Shadow only.** `run_paper_cycle.py` runs with no arguments = shadow
  default; nothing routes structurally (`scripts/broker/run_paper_cycle.py:588-589`
  "NOTHING routes in shadow mode.") and the Alpaca adapter is only constructed
  in route mode (`run_paper_cycle.py:465-468`). This job contains no `--route`
  anywhere and cannot place an order.
- **Commands are verbatim.** The two commands are byte-identical to
  `SESSION-24_HANDOFF_2026-07-30.md:47-51`, wrapped only in `set -e`
  (fail-fast: if staging fails, the cycle does not run and the day surfaces as
  an error in the `.err.log`, not as a bogus empty-intent cycle). The pricing
  values (SPY 2026-08-21 P 665/660 credit @ 0.35) are the standing routine's
  shadow fixtures, reproduced unchanged — pending operator confirmation before
  the first `--route` day
  (`optionsr_logs/runtime/canary/manifest_canary-spy-vertical-01.yaml:2-4`;
  `scripts/broker/stage_canary_intents.py:20-22`).
- **Why here and not beside the scripts:** the repo convention is tracked
  plists beside what they schedule (`scripts/zero_dte/*.plist`,
  `scripts/research/*.plist.template`), but that would put this file in
  `scripts/broker/` — operator-only territory — so it lives in `ops/launchd/`
  instead.

## Install (operator)

From the repo root (`/Users/charleslyding/Documents/Projects/optionsrr`):

```sh
# 1. Log directory — launchd does NOT create parent dirs for Standard*Path.
mkdir -p optionsr_logs/runtime/shadow/launchd

# 2. If this checkout is NOT at /Users/charleslyding/Documents/Projects/optionsrr,
#    edit the absolute paths in the plist first (zerodte-plist convention).

# 3. Copy and bootstrap (modern launchctl, matching arm_research_loop.sh).
cp ops/launchd/com.optionsrr.paper-shadow-cycle.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.optionsrr.paper-shadow-cycle.plist
```

`RunAtLoad` is false: bootstrapping fires nothing. The first run is the next
weekday 15:45 host-local tick.

## Verify (operator)

```sh
# Job is bootstrapped (shows state, last exit status, program):
launchctl print gui/$(id -u)/com.optionsrr.paper-shadow-cycle

# All optionsrr jobs at a glance:
launchctl list | grep optionsrr
```

After the first scheduled fire, confirm the evidence landed:

```sh
# Today's shadow cycle record (clean = a summary line with "clean": true,
# SESSION-24_HANDOFF_2026-07-30.md:53-54):
tail -n 3 optionsr_logs/runtime/shadow/$(date +%F).jsonl
tail -n 20 optionsr_logs/runtime/shadow/launchd/paper-shadow-cycle.out.log
tail -n 20 optionsr_logs/runtime/shadow/launchd/paper-shadow-cycle.err.log
```

Optional manual test fire — **this RUNS the routine immediately** and writes a
real intents file + shadow-cycle entry for today, exactly as if the operator
had typed the two commands; do it deliberately, not casually:

```sh
launchctl kickstart -k gui/$(id -u)/com.optionsrr.paper-shadow-cycle
```

## Uninstall (operator)

```sh
launchctl bootout gui/$(id -u)/com.optionsrr.paper-shadow-cycle
rm ~/Library/LaunchAgents/com.optionsrr.paper-shadow-cycle.plist
```

## Caveats the operator should hold in mind

- **ROUTE-DAY HAZARD — boot the job out before routing.** Staging OVERWRITES
  the day's intent file by default (`stage_canary_intents.py:95-99,286`). If
  route-day-confirmed intents are staged before 15:45 and `--route` is invoked
  after, this job will have silently replaced them with the stale shadow
  fixtures — which clear L1's structural checks (`intent.py:515-550`) and
  could route. On route day: `launchctl bootout
  gui/$(id -u)/com.optionsrr.paper-shadow-cycle` FIRST, and re-read the
  intent file contents immediately before `--route` (see
  `optionsr_logs/memos/ROUTE_DAY_RUNBOOK_2026-07-31.md` §1.4).
- **Local time, not ET.** `StartCalendarInterval` fires on HOST-LOCAL time.
  15:45 in the plist equals 3:45pm ET only while this host's timezone is
  America/New_York (verified 2026-07-31: `/etc/localtime ->
  /var/db/timezone/zoneinfo/America/New_York`; EST/EDT then track
  automatically). If the machine's timezone changes (travel, reimage), the
  job silently stops firing at 3:45pm ET.
- **Sleep/wake catch-up.** launchd fires missed calendar events on wake, and
  several missed slots coalesce into ONE catch-up fire (the documented
  behavior in `scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist:9-11`).
  A catch-up fire is off-schedule: treat any run whose log timestamp is not
  ~15:45 ET as a manual-review day. In particular, `stage_canary_intents.py`
  defaults `--day` to **today UTC** (`stage_canary_intents.py:65`) — a
  catch-up fire after 8:00pm EDT (00:00 UTC) files the intent under the NEXT
  UTC date, misdating the evidence pair.
- **No trading calendar.** The job also fires on market holidays. Shadow mode
  is hermetic (no network), so this is harmless to any venue, but it produces
  a non-trading-day jsonl the operator should disregard when counting the
  clock — the 10-day bar counts TRADING days and lives only in prose; no code
  counts it (`PAPER_FILL_GAP_MAP_2026-07-31.md:29`).
- **This job does not advance the clock by itself.** Clean/unclean per day is
  stdout-only (`run_paper_cycle.py:674-689` per the gap map); the operator
  still reads the day's summary line and keeps the count (currently in
  `PROGRESS.md`). The job only guarantees the evidence exists every weekday.
- **TCC / Full Disk Access.** Both the logs and the evidence files are written
  under `~/Documents` (TCC-protected). If `launchctl print` shows the job
  spawning but no files appear, grant Full Disk Access to the executing
  binary — the zerodte jobs document the same constraint
  (`scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist:52-54`,
  `docs/zero_dte/CAPTURE_SETUP.md`). Note this plist's program is `/bin/sh`
  (two commands require a shell), so an FDA grant targets the shell, unlike
  the zerodte single-binary pattern. Known deviation from that precedent: the
  zerodte jobs deliberately put launchd LOGS in `~/Library/Logs` (non-TCC) so
  a missing-FDA failure still leaves a readable `.err.log`; this plist keeps
  logs beside the shadow evidence under `~/Documents`, so an FDA failure
  leaves NO log to diagnose with — if the job spawns and writes nothing at
  all, suspect FDA first.
- **Committing these files is also an operator act** (all merges to main are
  operator squash-merges). They were written by an LLM session and left
  uncommitted deliberately.
