# C — Launchd Cutover Sequence (laptop → Mac mini)

Serves: `optionsr_logs/memos/MAC_MINI_MIGRATION_PLAN_2026-08-07.md` Phase 3
(C3: no split-brain — laptop out FIRST, verified empty, before mini bootstrap).
Re-templated plists: this directory's sibling `C_plists/` (repo →
`/Users/charleslyding/optionsrr`, logs → `~/Library/Logs/optionsrr/`).

**Census fact the plan must absorb:** only **3 of the 5** labels are LOADED on
the laptop today (research-cycle, paper-shadow-cycle, preflight-watchdog). The
two zerodte capture labels have plists in `~/Library/LaunchAgents` but are NOT
in `launchctl list` — bootout of those two will fail benignly, and
bootstrapping them on the mini would *activate* jobs that are currently
dormant. Steps below bootstrap the 3 active jobs; step M4 is the operator's
explicit opt-in for the 2 zerodte jobs.

Preconditions (plan Phase 3): Thu 8/13 fill banked; EDGE-13 journaled; P0
package merged; no campaign running; final optionsr_logs delta NOT yet taken
(it happens between L-steps and M-steps below).

---

## LAPTOP — bootout (run first, in this order)

The 15:45 shadow job is the most dangerous double-fire; take it out first.
`gui/501` = the operator's GUI domain (uid 501 on both machines per plan C6/D2).

```sh
# L0. Snapshot what is loaded (evidence, before touching anything)
launchctl list | grep optionsrr

# L1. Bootout the shadow cycle
launchctl bootout gui/501/com.optionsrr.paper-shadow-cycle
# verify — MUST print "Could not find service":
launchctl print gui/501/com.optionsrr.paper-shadow-cycle

# L2. Bootout the research cycle (KILL file stays in place regardless)
launchctl bootout gui/501/com.optionsrr.research-cycle
launchctl print gui/501/com.optionsrr.research-cycle   # expect: Could not find service

# L3. Bootout the watchdog
launchctl bootout gui/501/com.optionsrr.preflight-watchdog
launchctl print gui/501/com.optionsrr.preflight-watchdog   # expect: Could not find service

# L4. Zerodte labels — expected NOT loaded; run anyway to be safe (errors are OK)
launchctl bootout gui/501/com.optionsrr.zerodte.capture.eod 2>&1
launchctl bootout gui/501/com.optionsrr.zerodte.capture.intraday 2>&1

# L5. Global verify — MUST be empty output before proceeding to the mini:
launchctl list | grep optionsrr ; echo "exit=$? (want 1 = no matches)"

# L6. Prevent accidental re-load on laptop reboot: move (do not delete) the plists
mkdir -p ~/Library/LaunchAgents/retired-optionsrr-20260815
mv ~/Library/LaunchAgents/com.optionsrr.*.plist* ~/Library/LaunchAgents/retired-optionsrr-20260815/
ls ~/Library/LaunchAgents | grep optionsrr ; echo "exit=$? (want 1)"
```

**Gate:** L5 AND L6 verifications empty → laptop is out. Only now:
final optionsr_logs delta rsync to ORR-DATA staging, push unpushed commits
(plan Phase 3 sequence), then move to the mini.

---

## MINI — bootstrap (after the delta rsync + push are complete)

```sh
# M0. One-time: log dir (launchd does not create parents) and plist install
mkdir -p ~/Library/Logs/optionsrr
cp <staging>/C_plists/com.optionsrr.*.plist ~/Library/LaunchAgents/
# sanity: every plist parses and contains no old repo path
for f in ~/Library/LaunchAgents/com.optionsrr.*.plist; do plutil -lint "$f"; done
grep -l 'Documents/Projects' ~/Library/LaunchAgents/com.optionsrr.*.plist && echo "STALE PATHS — STOP"

# M1. Watchdog first (RunAtLoad=true → it fires immediately; its first report
#     is the plan's "watchdog all-green" gate)
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.preflight-watchdog.plist
launchctl print gui/501/com.optionsrr.preflight-watchdog | grep -E 'state|path|runs'
tail -20 ~/Library/Logs/optionsrr/watchdog.out.log   # expect a fresh all-green report

# M2. Research cycle (RunAtLoad=false; nothing fires until 18:00, and the
#     KILL file in optionsr_logs/research/ keeps it a no-op even then)
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.research-cycle.plist
launchctl print gui/501/com.optionsrr.research-cycle | grep -E 'state|path'

# M3. Paper-shadow cycle (RunAtLoad=false; next fire = next weekday 15:45
#     host-local — CONFIRM mini TZ first, the plist's fire time is host-local)
sudo systemsetup -gettimezone   # or: readlink /etc/localtime — must be America/New_York
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.paper-shadow-cycle.plist
launchctl print gui/501/com.optionsrr.paper-shadow-cycle | grep -E 'state|path'

# M4. OPERATOR DECISION — zerodte capture jobs were NOT running on the laptop.
#     Bootstrap only if the operator wants the 0DTE capture line live again:
# launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.eod.plist
# launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.intraday.plist
#     (These need the ORATS token at ~/.optionsrr/.env and write capture data
#      via the script's own config — verify that path is off-iCloud first.)

# M5. Final census — expect exactly the 3 (or 5) intended labels:
launchctl list | grep optionsrr

# M6. First live verification (plan Phase 3): next weekday 15:45 —
launchctl print gui/501/com.optionsrr.paper-shadow-cycle | grep -A2 'last exit'
tail -5 ~/Library/Logs/optionsrr/paper-shadow-cycle.out.log   # want '"clean": true'
```

## Rollback (if the mini misbehaves before its first clean fire)

Reverse order, same no-split-brain rule: mini `launchctl bootout` all
optionsrr labels → verify `launchctl list | grep optionsrr` empty on the mini
→ restore the laptop plists from `retired-optionsrr-20260815/` and bootstrap
there. Never both.

## Notes carried from the census

- research-cycle plist file mode is 0600 (contains no secrets, but preserve
  the mode on copy if desired); paper-shadow logs previously lived inside the
  repo (`optionsr_logs/runtime/shadow/launchd/`) — the re-template moves them
  to `~/Library/Logs/optionsrr/`; the shadow *evidence* jsonls are unaffected
  (written by the scripts, repo-relative).
- preflight-watchdog `--fleet-log` still points at
  `data/cache/derive_iv_surface_v2_parallel.log` (the v2 publish fleet). If
  the fleet is complete by cutover, retire or repoint the flag (the plist's
  own comment says so) — otherwise the mini watchdog reports on a dead log.
- preflight-watchdog interpreter is `/opt/homebrew/bin/python3` (system brew
  python, NOT the repo venv) — brew python3 must exist on the mini.
- zerodte plists exec the repo venv python with a *relative* script path
  resolved via WorkingDirectory; tokens come from `~/.optionsrr/.env`
  (credential location only — Phase 2 transfer list).
- All StartCalendarInterval times are HOST-LOCAL: the mini must be
  America/New_York or every fire time silently shifts.
