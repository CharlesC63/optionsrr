# MAC MINI MIGRATION RUNBOOK — DRAFT (Phase 0 output, 2026-08-07)

Serves: `optionsr_logs/memos/MAC_MINI_MIGRATION_PLAN_2026-08-07.md` (Phases 1–4).
Inputs: `A_paths.md`, `B_secrets.md`, `C_plists/` + `C_cutover.md`, `D_homecfg.md`,
`D_rsync_manifest.md`, `byte_census.log` (all in this directory).

Conventions:
- `[OPERATOR]` = the operator runs it by hand (hardware, credentials, TCC/iCloud,
  operator-only surfaces, anything that mutates governance or risk config).
- `[SESSION]` = a Claude session runs it (laptop session for Phase 1, mini session
  for Phase 2+), operator watching.
- Every mutation is immediately followed by its verification command. If a
  verification fails, STOP — do not proceed to the next numbered step.
- Machines: LAPTOP = current MacBook (`~/Documents/Projects/optionsrr`);
  MINI = Mac mini (`~/optionsrr`); DRIVE = SanDisk 4TB → `/Volumes/ORR-DATA`.
- Census reference numbers (byte_census.log, 1K-blocks):
  bulk = 183,427,096 (~183.4 GB); optionsr_logs = 6,259,104 (~6.3 GB);
  whole repo = 311,805,984 (~312 GB, of which data/cache is 281 GB).

---

## HAZARDS (sweep findings — each is referenced from the step that retires it)

| # | Hazard | Source | Retired at step |
|---|---|---|---|
| H1 | **Kill/halt switch detachment (worst finding).** `config/runtime/risk_limits.yaml:25-26` hardcodes `kill_file:`/`halt_file:` as `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/runtime/{KILL,HALT}`. `src/optionsr/agents/broker/risk.py:285` (`_check_flag_file`) treats plain `FileNotFoundError` as "flag absent → approve"; a wholesale wrong prefix is NOT caught by its fail-closed tri-state. On the mini the stale path reads as "kill switch OFF" forever, even after the operator writes the KILL file in the new repo. Operator-committed L3 config — operator PR required, and it must land BEFORE the Phase 2 manual shadow cycle or that verification runs with a detached kill switch and still reports green. | A_paths D1 | 2.14 (gate), verified 2.15 |
| H2 | `scripts/upload_orats_bulk.py:35` `DEFAULT_SOURCE=~/Desktop/ORATS_Historical_Bulk` and `:41` `DEFAULT_RELOCATE_TARGET` under `~/Library/Application Support/` — a future top-up run without `--source` targets an absent dir; a relocate run would drag ~181 GB onto the mini's internal SSD instead of ORR-DATA. | A_paths D2/D3 | 2.14 |
| H3 | `scripts/probe_orats_bulk.py:31` `DEFAULT_BULK_ROOT=~/Desktop/ORATS_Historical_Bulk` — probe silently reports the archive missing after the move to ORR-DATA. | A_paths D4 | 2.14 |
| H4 | `scripts/research/leakage_probes.py:818` `--main-checkout` default points at the old repo path — the trial-manifest integrity proof errors or is silently skipped on the mini. | A_paths D5 | 2.14 |
| H5 | **Split-brain double fire.** Both machines loaded simultaneously would double the 15:45 shadow record and could double-charge research trials. Mechanical order only: laptop `bootout` all + verified empty → delta rsync + push → mini `bootstrap`. Never both. | plan C3, C_cutover | 3.1–3.9 ordering |
| H6 | **iCloud-evicted (dataless) files silently skipped by rsync.** Must `brctl download` first and verify zero `*.icloud` stubs; copy verified by count+bytes vs the M1.0/census reference, never by trusting a walk. `du`/`find` through iCloud dirs can hang — use targeted paths under `caffeinate` with a log. | plan §5, mandate | 1.4–1.6 |
| H7 | **" 2" iCloud conflict duplicates.** Two live ones exist outside the quarantine (`optionsr_logs/smokes/.last_log_path 2`, `optionsr_logs/work_orders/_locks 2`). Global `* 2` excludes in every rsync, EXCEPT `optionsr_logs/local_dup2_quarantine_2026-08-03/` which is carried AS-IS (it IS the incident record) — rsync include must precede the exclude. | D_rsync C | 1.7, 3.4 |
| H8 | **SQLite copies while writers live.** (a) `src/optionsr/agents/broker/state.db{,-shm,-wal}` is touched by the 15:45 shadow cycle — copy only after laptop bootout (cutover delta), then `PRAGMA integrity_check`. (b) `~/.claude-mem/claude-mem.db` has live shm/wal — quiesce the claude-mem worker before copying, discard `worker.pid`. | D_homecfg | 3.4/3.5 (a), 2.8 (b) |
| H9 | **Credentials on the drive.** Repo `.env`, `~/.optionsrr/.env`, `~/.claude-mem/.env`, `~/.aws/*` may touch ORR-DATA staging ONLY if the drive is APFS-encrypted (D5). If D5 = unencrypted, secrets move by direct secure channel only (AirDrop/scp over LAN) and every rsync adds `--exclude='.env'`. Never print or persist values. | plan §1, B_secrets, D_rsync | 1.1 gates 1.8/2.6 |
| H10 | **281 GB `data/cache` — and the in-flight v2 surface.** Excluded from overlay by default (S3 canonical), BUT `data/cache/iv_surface_v2_staging` + `iv_surface_v2_financing` may be required to finish the ~90% iv_surface v2 publish (C-4 evidence). Operator must rule (D-v2) before the exclude is final, and before Phase 4 deletes anything. | D_homecfg surprise 1 | Preflight D-v2; 1.8, 4.4 |
| H11 | **Only 3 of 5 launchd labels are loaded today.** The two zerodte capture plists exist but are dormant. Blind-bootstrapping all 5 on the mini would ACTIVATE currently-dead jobs. Mini bootstrap covers the 3 active jobs; zerodte is an explicit operator opt-in (step 3.10). Also: two `.bak` plists in `~/Library/LaunchAgents` must never be copied/installed. | C_cutover census | 3.7–3.10 |
| H12 | **Host-local fire times + missing log dir.** All `StartCalendarInterval`s are host-local — mini must be `America/New_York` or every fire silently shifts. `~/Library/Logs/optionsrr/` must be `mkdir`'d (launchd does not create StandardOutPath parents). Watchdog interpreter is `/opt/homebrew/bin/python3` (brew python, not the venv) — must exist on the mini. Watchdog `--fleet-log` still points at the v2 derive log — repoint/retire if the fleet is done by cutover, else the mini watchdog reports on a dead log. | C_cutover notes | 2.16, 3.6, 3.7 |
| H13 | **Uncommitted tracked change on the laptop:** `M optionsr_logs/research/liquid_universe.json` (git status, 2026-08-07). A fresh clone will NOT carry it. It must be committed and pushed before cutover (step 3.3) or it is silently lost — the overlay rsync only carries untracked/ignored paths. Re-check `git status` for new tracked modifications at cutover. | git status | 3.3 |
| H14 | **Worktrees and hooks don't survive a clone.** 10 live worktrees under `.claude/worktrees/` (p0-fix-package locked, EDGE-13 lines, etc.) must merge or be consciously abandoned before cutover (plan C2); their `.git` files hold absolute gitdir pointers — `.claude/worktrees/` is EXCLUDED from every rsync. `.git/hooks/pre-commit` (LOCK-040/041 write_scope enforcement) is not carried by clone — reinstall on the mini and verify it fires. | A_paths, D_homecfg | 2.10, 2.11 |
| H15 | **tastytrade cert creds are populated NOWHERE** (placeholders in `.env.example` only). Nothing to migrate — do not go hunting; re-provision into repo `.env` on the mini only when the cert path is next exercised. Stale IBKR vars and the `~/.zshrc` Polygon key are charter-forbidden vendors: do NOT migrate (deletion candidates). | B_secrets | 2.6 (omission is deliberate) |
| H16 | **Research KILL file travels with the overlay, not with config.** `run_loop_cycle.py` resolves its KILL repo-relatively; the HARD-PAUSE flag `optionsr_logs/research/KILL` must be present on the mini BEFORE the research-cycle plist is ever bootstrapped, or the 18:00 fire runs an un-paused loop. Verified at 3.8 pre-bootstrap. | A_paths (b), CLAUDE.md | 2.13, 3.8 |
| H17 | **Laptop disk at 95% (46 GiB free).** Phase 1 must not create any large intermediate on the laptop disk (no local tars of the 5.9 GB runs/ — tar directly onto ORR-DATA). | plan §0 | 1.9 |
| H18 | **~/Library/LaunchAgents auto-bootstraps at LOGIN (mini-session finding, 2026-08-09).** "Installed but unloaded" survives only until the first reboot — none of the 5 plists carries Disabled=true and the watchdog is RunAtLoad=true, so a pre-cutover mini reboot arms the 15:45/18:00 timers = H5 split-brain. RATIFIED FIX: step 2.19 stages plists in the neutral dir `~/Library/LaunchAgents-staged-optionsrr/` (same lint/path verifications); Phase 3 M0 copies them into `~/Library/LaunchAgents` ONLY after the laptop bootout is verified empty. Nothing is ever placed in the live dir pre-cutover. | mini session 2.19 report | 2.19 (staged dir), 3.7 (copy) |

---

## PREFLIGHT CHECKLIST — open operator decisions (nothing below its gate may run)

| Decision | Question | RECOMMENDED (plan) | What blocks on it |
|---|---|---|---|
| **D1 — Cutover timing** | After route day (Fri 8/15 / weekend 8/16–17) vs this weekend | After route day | The entire Phase 3 schedule; the fast alternative puts the mini's first-ever fire inside the clock's final three days before the Thu 8/13 fill. Phases 1–2 proceed either way (staging is non-disruptive per C1). |
| **D2 — Mini account shortname** | RESOLVED 2026-08-09: **`charlesagent`** (operator-confirmed via whoami) | Keep it — no rename | ADAPTATIONS APPLIED 2026-08-09 (addendum 53): the 5 `C_plists/` re-rendered to `/Users/charlesagent/optionsrr`; C_cutover mini-target line updated (bootout/bootstrap commands are uid-based, unaffected); CLAUDE.md needs NO edit (its read-order paths are ~-relative). REMAINING at their steps: one-line statusline path edit in the copied `~/.claude/settings.json` (install step 5); one-line `.claude/settings.local.json:10` permission-path edit at overlay time (2.13); H1-H4 fix package goes repo-relative so those paths bind to NEITHER shortname; VERIFY `id -u` = 501 on the mini (first account usually is; if not, sed gui/501 -> gui/<uid> in C_cutover mini-side commands). |
| **D3 — SanDisk role** | EFFECTIVELY SETTLED BY HARDWARE 2026-08-09: mini internal disk is 228 GiB with 119 GiB free — cannot host the 183 GB bulk. Permanent resident data drive (operator confirms). | Permanent resident (forced) | Phase 1 target layout (`ORATS_Historical_Bulk/` as the archive's HOME vs a copy); Phase 4 `backups/` snapshots; the H2 default-path fix targets (`/Volumes/ORR-DATA/...` only makes sense if resident). |
| **D4 — iCloud on the mini** | Disable Desktop & Documents sync (mini is ALREADY on the account with sync ON) vs keep-but-avoid | Disable | Phase 2 step 2.1 (first mini action). Either way, no OptionsRR asset ever lands under mini `~/Desktop`/`~/Documents` — that half is non-negotiable. |
| **D5 — Drive encryption** | APFS encrypted (password custody = operator) vs plain APFS | Encrypted | Phase 1 step 1.1 (format command differs), and H9: whether ANY `.env`/credential file may be staged on the drive at all. Unencrypted ⇒ add `--exclude='.env'` to 1.8/3.4 and move all secrets by direct secure channel in 2.6. |
| **D6 — Laptop end-state** | Archived read-only vs wiped after verified backup | Archived read-only | Phase 4 steps 4.3–4.5 (which branch runs). |

**Sweep-discovered decisions (not in the plan's D1–D6, needed anyway):**

| Decision | Question | Blocks |
|---|---|---|
| **D-v2** | Do `data/cache/iv_surface_v2_staging` + `iv_surface_v2_financing` need to survive until the v2 publish / C-4 evidence PR completes? | The `data/cache/` exclude in 1.8 and the Phase 4 laptop cleanup (4.4). If YES: add a targeted rsync of those two dirs to ORR-DATA staging in Phase 1, or finish the publish from the laptop first. |
| **D-runs** | `optionsr_logs/runs/` is 5.9 GB, dominated by four 2026-05 phase9v2 ingest logs — tar.zst to `/Volumes/ORR-DATA/backups/` (recommended) vs raw overlay carry | Step 1.9 branch. |
| **D-zerodte** | Re-activate the two dormant zerodte capture jobs on the mini? They were NOT running on the laptop. | Step 3.10 (skip by default). |
| **D-watchdog** | Retire or repoint preflight-watchdog `--fleet-log` (currently the v2 derive fleet log)? | Plist content at 2.16 / bootstrap at 3.7. |
| **D-hazard-PR** | The H1–H4 path-fix package: H1 is operator-only (risk_limits.yaml is L3 operator-committed config); H2–H4 are ordinary PRs but need operator merge. Must be MERGED before Phase 2 step 2.15. | 2.14–2.15, and therefore the Phase 2 sign-off. |

---

## PHASE 1 — Drive prep + data copy (LAPTOP; Fri–Sat; non-disruptive to fires)

Gate: D5 decided (format), D3 decided (layout), D-v2 + D-runs decided (excludes).

**1.1 [OPERATOR] Plug in the SanDisk; identify it; format APFS (encrypted per D5).**
```sh
diskutil list external physical            # note the /dev/diskN of the SanDisk — CHECK TWICE
diskutil eraseDisk APFS ORR-DATA GPT /dev/diskN
# If D5 = encrypted (RECOMMENDED) — prompts for the passphrase; custody is the operator's:
diskutil apfs encryptVolume /Volumes/ORR-DATA -user disk
```
**1.2 [OPERATOR] Verify format + encryption + mount.**
```sh
diskutil info /Volumes/ORR-DATA | grep -E 'File System Personality|FileVault|Volume Name|Mount Point'
# want: APFS, FileVault: Yes (if D5=encrypted), mounted at /Volumes/ORR-DATA
```
**1.3 [SESSION] Create the target layout.**
```sh
mkdir -p /Volumes/ORR-DATA/ORATS_Historical_Bulk /Volumes/ORR-DATA/staging /Volumes/ORR-DATA/backups
ls -la /Volumes/ORR-DATA/                  # verify: exactly the 3 dirs
```
**1.4 [SESSION] Force-materialize any iCloud-evicted bulk files (H6).**
```sh
brctl download ~/Desktop/ORATS_Historical_Bulk
```
**1.5 [SESSION] Verify materialization complete (may take a while; targeted path only, logged).**
```sh
caffeinate -i sh -c 'find ~/Desktop/ORATS_Historical_Bulk -name "*.icloud" | wc -l' \
  | tee /Volumes/ORR-DATA/staging/materialize_check.log        # MUST print 0
```
**1.6 [SESSION] Copy the bulk archive (resume-safe; re-run the same command on interruption).**
```sh
caffeinate -i rsync -ah --stats --partial --progress \
  --exclude='.DS_Store' --exclude='* 2' --exclude='* 2.*' \
  ~/Desktop/ORATS_Historical_Bulk/ /Volumes/ORR-DATA/ORATS_Historical_Bulk/ \
  2>&1 | tee -a /Volumes/ORR-DATA/staging/bulk_rsync.log
```
**1.7 [SESSION] Verify the bulk copy — count + bytes vs census/M1.0, plus spot hashes (H6, H7).**
```sh
# counts (want: identical; day-zip count should match the M1.0 4,903 + 2026 subdir)
find ~/Desktop/ORATS_Historical_Bulk -type f ! -name '.DS_Store' ! -name '* 2*' | wc -l
find /Volumes/ORR-DATA/ORATS_Historical_Bulk -type f | wc -l
# bytes (want: dest within .DS_Store-noise of census 183,427,096 1K-blocks)
du -sk /Volumes/ORR-DATA/ORATS_Historical_Bulk
# spot sha256 — 10 random files, source vs dest (want: 10/10 identical)
cd ~/Desktop/ORATS_Historical_Bulk && find . -type f -name '*.zip' | sort -R | head -10 | while read f; do
  a=$(shasum -a 256 "$f" | cut -d' ' -f1); b=$(shasum -a 256 "/Volumes/ORR-DATA/ORATS_Historical_Bulk/$f" | cut -d' ' -f1)
  [ "$a" = "$b" ] && echo "OK  $f" || echo "MISMATCH  $f"; done
```
**1.8 [SESSION] First snapshot of the overlay (untracked/ignored repo state) → staging (H7, H9, H10).**
This is the D_rsync_manifest §B set. Final authority is the manifest; delta re-runs at cutover (3.4).
```sh
caffeinate -i rsync -avh --stats \
  --exclude='.venv/' --exclude='__pycache__/' --exclude='.DS_Store' \
  --exclude='.mypy_cache/' --exclude='.pytest_cache/' --exclude='.ruff_cache/' \
  --exclude='.grimp_cache/' --exclude='.import_linter_cache/' --exclude='.coverage' \
  --exclude='.claude/worktrees/' --exclude='.claude/scheduled_tasks.lock' \
  --exclude='data/cache/' --exclude='.git/' \
  --include='optionsr_logs/local_dup2_quarantine_2026-08-03/***' \
  --exclude='* 2' --exclude='* 2.*' \
  $( [ "$D5_ENCRYPTED" != "yes" ] && echo "--exclude=.env" ) \
  ~/Documents/Projects/optionsrr/ /Volumes/ORR-DATA/staging/optionsrr-overlay/ \
  2>&1 | tee /Volumes/ORR-DATA/staging/overlay_rsync_pass1.log
# NOTE: broker state.db will be re-copied quiesced at cutover (H8a) — this pass1 copy is provisional.
# If D-v2 = keep: additionally
#   rsync -avh ~/Documents/Projects/optionsrr/data/cache/iv_surface_v2_staging \
#     ~/Documents/Projects/optionsrr/data/cache/iv_surface_v2_financing \
#     /Volumes/ORR-DATA/staging/iv_surface_v2_cache/
```
Verify:
```sh
du -sk /Volumes/ORR-DATA/staging/optionsrr-overlay/optionsr_logs   # compare vs census 6,259,104 (minus runs/ if D-runs=tar)
find /Volumes/ORR-DATA/staging/optionsrr-overlay -name '* 2*' ! -path '*local_dup2_quarantine*' | wc -l   # MUST be 0
```
**1.9 [SESSION] D-runs: tar the four giant ingest logs straight onto the drive (H17 — no laptop intermediate).**
```sh
tar --zstd -cf /Volumes/ORR-DATA/backups/optionsr_logs_runs_phase9v2_2026-05.tar.zst \
  -C ~/Documents/Projects/optionsrr optionsr_logs/runs
tar --zstd -tf /Volumes/ORR-DATA/backups/optionsr_logs_runs_phase9v2_2026-05.tar.zst | wc -l   # verify: nonzero, listable
# then delete runs/ from the staging overlay copy (NOT from the laptop):
rm -rf /Volumes/ORR-DATA/staging/optionsrr-overlay/optionsr_logs/runs
ls /Volumes/ORR-DATA/staging/optionsrr-overlay/optionsr_logs | grep -c runs   # want 0
```
**1.10 [SESSION] Stage the re-templated plists and this runbook onto the drive.**
```sh
cp -R /private/tmp/claude-501/-Users-charleslyding-Documents-Projects-optionsrr/a1f02029-3790-4692-aac7-42605c623477/scratchpad/phase0 /Volumes/ORR-DATA/staging/phase0
ls /Volumes/ORR-DATA/staging/phase0/C_plists/*.plist | wc -l   # want 5
for f in /Volumes/ORR-DATA/staging/phase0/C_plists/*.plist; do plutil -lint "$f"; done   # want 5 x OK
```
**1.11 [OPERATOR] Eject cleanly.**
```sh
diskutil eject /Volumes/ORR-DATA
ls /Volumes/ | grep ORR-DATA ; echo "exit=$? (want 1)"
```

---

## PHASE 2 — Mini staging (MINI; weekend; laptop untouched, its fires continue)

Gate: D2 decided (shortname — if not `charleslyding`, STOP: re-render plists + operator
CLAUDE.md/settings edits first). D4 decided. D-hazard-PR in flight.

**2.1 [OPERATOR] Apply D4 on the mini** (System Settings → Apple ID → iCloud Drive →
disable Desktop & Documents sync; review what it relocates). Verify:
```sh
ls ~/Desktop ~/Documents          # operator eyeballs the post-sync state
id -u                              # want 501 (C_cutover assumes gui/501)
```
**2.2 [OPERATOR] Set the timezone (H12).**
```sh
sudo systemsetup -settimezone America/New_York
readlink /etc/localtime            # verify: .../America/New_York
```
**2.3 [OPERATOR] Install toolchain.**
```sh
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install git gh pyenv zstd
brew install python3               # H12: watchdog interpreter is /opt/homebrew/bin/python3
pyenv install 3.12.12
which git gh /opt/homebrew/bin/python3 && pyenv versions | grep 3.12.12   # verify all present
```
**2.4 [OPERATOR] Mount the drive.**
```sh
# plug in; if D5=encrypted, unlock when prompted (or: diskutil apfs unlockVolume ORR-DATA)
ls /Volumes/ORR-DATA/staging       # verify: optionsrr-overlay/ phase0/ present
```
**2.5 [OPERATOR] gh auth (keychain does not transfer — fresh login, H15 note applies).**
```sh
gh auth login                      # account CharlesC63, HTTPS, browser flow
gh auth status                     # verify: Logged in to github.com account CharlesC63
```
**2.6 [OPERATOR] Transfer credentials — LOCATIONS per B_secrets; direct secure channel if D5=unencrypted (H9).**
Move (never display values):
- `~/.aws/credentials` + `~/.aws/config` → mini `~/.aws/` (profile `[optionsrr]` must keep its NAME; skip `credentials.bak.*`/`config.broken.*`)
- `~/.optionsrr/` dir → mini `~/.optionsrr/` (dir 700, `.env` 600; skip `.env.save` unless reviewed)
- laptop repo `.env` (288 B, Alpaca paper pair) → hold aside; lands at `~/optionsrr/.env` in 2.12
- do NOT migrate: tastytrade (nothing exists, H15), IBKR vars, Polygon key
```sh
chmod 700 ~/.optionsrr && chmod 600 ~/.optionsrr/.env ~/.aws/credentials
ls -la ~/.aws ~/.optionsrr | grep -Ev 'bak|broken'                 # verify presence + modes
echo 'export AWS_PROFILE=optionsrr' >> ~/.zshrc && grep AWS_PROFILE ~/.zshrc   # the one rc line (D_homecfg)
```
**2.7 [OPERATOR] Verify AWS + Secrets Manager reachability (this also covers ORATS/Massive/UW tokens).**
```sh
aws sts get-caller-identity --profile optionsrr                     # want: an ARN, no error
aws s3 ls --profile optionsrr | head -3                             # S3 smoke (list only)
```
**2.8 [OPERATOR] Migrate `~/.claude`, `~/.claude.json`, `~/.claude-mem` (H8b).**
On the LAPTOP first: stop the claude-mem worker (quiesce), then copy via drive/scp:
- `~/.claude/` (4.3 GB; `plugins/` and `projects/` optional — plugins reinstallable, projects keyed to the OLD path and won't auto-attach)
- `~/.claude.json` (mode 600)
- `~/.claude-mem/` whole, then on the mini: `rm ~/.claude-mem/worker.pid`
```sh
ls ~/.claude/settings.json ~/.claude/statusline-command.sh ~/.claude.json ~/.claude-mem/claude-mem.db
sqlite3 ~/.claude-mem/claude-mem.db 'PRAGMA integrity_check;'       # want: ok
```
**2.9 [OPERATOR] Copy `~/optionsrr_tranche2_bundles` (CLAUDE.md read-order item 1 lives here).**
```sh
rsync -avh /Volumes/ORR-DATA/staging/optionsrr_tranche2_bundles/ ~/optionsrr_tranche2_bundles/ \
  || rsync -avh <secure-channel-copy>/ ~/optionsrr_tranche2_bundles/
ls ~/optionsrr_tranche2_bundles | wc -l                             # want 47
ls ~/optionsrr_tranche2_bundles/WHAT_OPTIONSRR_IS.md                # must exist
```
(If 1.8 didn't stage it: add `rsync -avh ~/optionsrr_tranche2_bundles /Volumes/ORR-DATA/staging/` to Phase 1 — 18 MB.)
**2.10 [SESSION] Clone the repo; restore local identity + hooks (H14).**
```sh
git clone https://github.com/CharlesC63/optionsrr.git ~/optionsrr
cd ~/optionsrr
git config user.name  "CharlesC63"
git config user.email "78005796+CharlesC63@users.noreply.github.com"
git config core.ignorecase true && git config core.precomposeunicode true
git log --oneline -3                                                # verify HEAD matches laptop origin/main
```
**2.11 [SESSION] Reinstall the pre-commit hook (LOCK-040/041 enforcement) and verify it fires.**
```sh
# locate the installer (four-probe if absent): grep -RHn "pre-commit" ~/optionsrr/scripts/ | head
ls -la ~/optionsrr/.git/hooks/pre-commit                            # must exist and be executable
# dry-fire: attempt a no-op commit touching an operator-only path in a scratch branch — expect REFUSAL — then reset.
```
**2.12 [OPERATOR] Place the repo-root `.env` (Alpaca paper pair) — held aside from 2.6.**
```sh
# (secure copy) → ~/optionsrr/.env
chmod 600 ~/optionsrr/.env && ls -la ~/optionsrr/.env               # 288 B, mode 600
```
**2.13 [SESSION] Overlay the untracked/ignored state from staging (pass 1; delta at cutover).**
```sh
rsync -avh --stats /Volumes/ORR-DATA/staging/optionsrr-overlay/ ~/optionsrr/ \
  2>&1 | tee ~/optionsrr_overlay_pass1.log
# verify the record landed (H16 is the critical one):
ls ~/optionsrr/optionsr_logs/research/KILL                          # MUST exist (HARD-PAUSE travels)
ls ~/optionsrr/optionsr_logs/handoffs/ | head -3                    # handoffs present
git -C ~/optionsrr status --porcelain | head                        # want: the ?? overlay set, no tracked modifications
```
**2.14 [OPERATOR] Land the hazard-fix package (H1–H4) — gate for everything below.**
- H1: operator PR rewriting `config/runtime/risk_limits.yaml` `kill_file:`/`halt_file:` to the mini layout (the checker supports `~`-expanded absolute-after-expansion — `~/optionsrr/optionsr_logs/runtime/KILL|HALT`). L3 operator-committed config; operator authors and merges.
- H2–H4: ordinary PR fixing `scripts/upload_orats_bulk.py` defaults (→ `/Volumes/ORR-DATA/ORATS_Historical_Bulk`, relocate target → ORR-DATA or removed), `scripts/probe_orats_bulk.py:31`, `scripts/research/leakage_probes.py:818` (→ repo-relative). Optional: `scripts/diagnose.sh:4`.
```sh
git -C ~/optionsrr pull --ff-only
grep -n 'kill_file\|halt_file' ~/optionsrr/config/runtime/risk_limits.yaml   # verify new paths
```
**2.15 [SESSION] Verify the kill switch is ATTACHED before any shadow invocation (H1 proof).**
```sh
# with the fix merged: create the flag, confirm the risk layer sees it, remove it
touch ~/optionsrr/optionsr_logs/runtime/KILL
cd ~/optionsrr && .venv/bin/python - <<'EOF'
from optionsr.agents.broker import risk   # invoke the flag-file check the way risk.py exposes it
# expect: kill switch reported PRESENT / halt state — a "not found" here means H1 is NOT fixed. STOP.
EOF
rm ~/optionsrr/optionsr_logs/runtime/KILL
```
(Exact invocation per `src/optionsr/agents/broker/risk.py`; the point is a positive
detection test — the flag ON must flip the check before we trust shadow output.)
**2.16 [SESSION] Rebuild the venv to the C5 pins; assert.**
```sh
cd ~/optionsrr && pyenv local 3.12.12
python -m venv .venv && .venv/bin/pip install -U pip
.venv/bin/pip install -e . -c <pin/constraints file per repo convention>
.venv/bin/python -c "import sys,numpy,pandas,scipy;print(sys.version.split()[0],numpy.__version__,pandas.__version__,scipy.__version__)"
# MUST print: 3.12.12 1.26.4 2.3.3 1.17.1 — anything else STOPS the phase (C5)
```
**2.17 [SESSION] Verification battery (plan Phase 2).**
```sh
cd ~/optionsrr
.venv/bin/python -m pytest tests/ -x -q                             # full research+sleeves suites: green
# drift gate: expect red ONLY on the by-design unpinned squeeze_anticipation etching
# coverage tests: green
.venv/bin/python -c "from optionsr.lib import buckets; ..."          # S3 READ smoke via profile optionsrr
```
**2.18 [SESSION] ONE manually-invoked shadow cycle (structurally cannot route) — outputs quarantined.**
Gate: 2.14/2.15 done (H1), 2.12 done (Alpaca `.env` at repo root).
```sh
cd ~/optionsrr && PYTHONPATH=src .venv/bin/python scripts/broker/run_paper_cycle.py   # shadow mode, no args
# verify + quarantine (these mini-side test outputs are REPLACED by the cutover delta):
tail -5 optionsr_logs/runtime/shadow/$(date +%F).jsonl              # want '"clean": true'-class record
mkdir -p ~/mini_staging_quarantine && mv optionsr_logs/runtime/shadow/$(date +%F).jsonl ~/mini_staging_quarantine/
```
**2.19 [SESSION] Install the 5 plists UNLOADED (H5 — install is not load).**
```sh
mkdir -p ~/Library/Logs/optionsrr                                   # H12: launchd won't mkdir
cp /Volumes/ORR-DATA/staging/phase0/C_plists/com.optionsrr.*.plist ~/Library/LaunchAgents/
for f in ~/Library/LaunchAgents/com.optionsrr.*.plist; do plutil -lint "$f"; done          # 5 x OK
grep -l 'Documents/Projects' ~/Library/LaunchAgents/com.optionsrr.*.plist && echo "STALE PATHS — STOP"
launchctl list | grep optionsrr ; echo "exit=$? (want 1 — NOTHING loaded on the mini yet)"
```

**Phase 2 sign-off:** 2.15 kill-switch positive test PASSED, 2.16 pins exact, 2.17 green
(drift red only on the unpinned etching), 2.18 clean shadow record quarantined, 2.19
plists linted + zero loaded. Laptop fires were never touched.

---

## PHASE 3 — Cutover (timing per D1; recommended AFTER route day Thu 8/13)

Preconditions (ALL must hold — plan Phase 3): Thu 8/13 fill banked; EDGE-13 verdict
journaled; P0 package merged; no campaign running; Phase 2 signed off.
No-split-brain order is mechanical (H5): 3.1→3.2 laptop OUT and verified empty →
3.3–3.5 delta + push → 3.6+ mini bootstrap. Never both loaded.

**3.1 [OPERATOR] LAPTOP — bootout all jobs (C_cutover L0–L4; shadow job first, it is the dangerous double-fire).**
```sh
launchctl list | grep optionsrr                                     # L0 evidence snapshot
launchctl bootout gui/501/com.optionsrr.paper-shadow-cycle
launchctl print gui/501/com.optionsrr.paper-shadow-cycle            # MUST: Could not find service
launchctl bootout gui/501/com.optionsrr.research-cycle
launchctl print gui/501/com.optionsrr.research-cycle                # MUST: Could not find service
launchctl bootout gui/501/com.optionsrr.preflight-watchdog
launchctl print gui/501/com.optionsrr.preflight-watchdog            # MUST: Could not find service
launchctl bootout gui/501/com.optionsrr.zerodte.capture.eod 2>&1     # expected already-absent (H11)
launchctl bootout gui/501/com.optionsrr.zerodte.capture.intraday 2>&1
```
**3.2 [OPERATOR] LAPTOP — global verify + prevent reboot re-load (C_cutover L5–L6).**
```sh
launchctl list | grep optionsrr ; echo "exit=$? (want 1 = laptop OUT)"
mkdir -p ~/Library/LaunchAgents/retired-optionsrr-20260815
mv ~/Library/LaunchAgents/com.optionsrr.*.plist* ~/Library/LaunchAgents/retired-optionsrr-20260815/
ls ~/Library/LaunchAgents | grep optionsrr ; echo "exit=$? (want 1)"
```
**GATE: both checks empty. Only now proceed.**
**3.3 [OPERATOR] LAPTOP — commit/push everything tracked (H13).**
```sh
cd ~/Documents/Projects/optionsrr && git status --porcelain          # review: tracked M entries must be committed
# includes today's known one: M optionsr_logs/research/liquid_universe.json
git add -u && git commit -m "cutover: final laptop state"            # operator judgment on message/scope
git push
git status --porcelain | grep -v '^??' ; echo "exit=$? (want 1 — no tracked deltas left)"
git log origin/main -1 --oneline                                     # note the hash; mini must match it at 3.6
```
**3.4 [SESSION] LAPTOP — final overlay delta rsync (same excludes as 1.8; now quiesced — H8a window is open).**
```sh
caffeinate -i rsync -avh --stats --delete-after \
  --exclude='.venv/' --exclude='__pycache__/' --exclude='.DS_Store' \
  --exclude='.mypy_cache/' --exclude='.pytest_cache/' --exclude='.ruff_cache/' \
  --exclude='.grimp_cache/' --exclude='.import_linter_cache/' --exclude='.coverage' \
  --exclude='.claude/worktrees/' --exclude='.claude/scheduled_tasks.lock' \
  --exclude='data/cache/' --exclude='.git/' --exclude='optionsr_logs/runs/' \
  --include='optionsr_logs/local_dup2_quarantine_2026-08-03/***' \
  --exclude='* 2' --exclude='* 2.*' \
  $( [ "$D5_ENCRYPTED" != "yes" ] && echo "--exclude=.env" ) \
  ~/Documents/Projects/optionsrr/ /Volumes/ORR-DATA/staging/optionsrr-overlay/ \
  2>&1 | tee /Volumes/ORR-DATA/staging/overlay_rsync_delta.log
sqlite3 /Volumes/ORR-DATA/staging/optionsrr-overlay/src/optionsr/agents/broker/state.db 'PRAGMA integrity_check;'   # want: ok
diskutil eject /Volumes/ORR-DATA
```
**3.5 [SESSION] MINI — apply the delta onto the clone; byte-verify the statistical record.**
```sh
git -C ~/optionsrr pull --ff-only
git -C ~/optionsrr log -1 --oneline                                  # MUST equal the 3.3 hash
rsync -avh --stats /Volumes/ORR-DATA/staging/optionsrr-overlay/ ~/optionsrr/ | tee ~/overlay_delta_applied.log
# statistical-record byte-continuity (plan §7): compare the load-bearing files laptop-vs-mini
for f in optionsr_logs/research/llm_spend_ledger.jsonl optionsr_logs/runtime/shadow/$(date +%F).jsonl; do
  echo "$f"; shasum -a 256 ~/optionsrr/"$f" /Volumes/ORR-DATA/staging/optionsrr-overlay/"$f"; done   # pairs must match
sqlite3 ~/optionsrr/src/optionsr/agents/broker/state.db 'PRAGMA integrity_check;'   # want: ok
ls ~/optionsrr/optionsr_logs/research/KILL                           # H16: HARD-PAUSE present — MANDATORY
```
**3.6 [SESSION] MINI — pre-bootstrap sanity (H12).**
```sh
readlink /etc/localtime                                              # America/New_York
ls -d ~/Library/Logs/optionsrr                                       # exists
/opt/homebrew/bin/python3 --version                                  # exists (watchdog interpreter)
launchctl list | grep optionsrr ; echo "exit=$? (want 1 — still nothing loaded)"
```
**3.7 [OPERATOR] MINI — bootstrap watchdog first (RunAtLoad=true → immediate first report = the green gate).**
D-watchdog: confirm `--fleet-log` was repointed/retired at 2.19 if the v2 fleet is done.
```sh
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.preflight-watchdog.plist
launchctl print gui/501/com.optionsrr.preflight-watchdog | grep -E 'state|path|runs'
tail -20 ~/Library/Logs/optionsrr/watchdog.out.log                   # want: fresh all-green report
```
**3.8 [OPERATOR] MINI — bootstrap research-cycle (KILL file keeps 18:00 a no-op; verified at 3.5).**
```sh
ls ~/optionsrr/optionsr_logs/research/KILL                           # re-verify HARD-PAUSE before load
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.research-cycle.plist
launchctl print gui/501/com.optionsrr.research-cycle | grep -E 'state|path'
```
**3.9 [OPERATOR] MINI — bootstrap paper-shadow-cycle.**
```sh
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.paper-shadow-cycle.plist
launchctl print gui/501/com.optionsrr.paper-shadow-cycle | grep -E 'state|path'
launchctl list | grep optionsrr                                      # want exactly 3 labels (H11)
```
**3.10 [OPERATOR] MINI — zerodte jobs: SKIP unless D-zerodte = yes (they were dormant on the laptop).**
```sh
# only on explicit opt-in:
# launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.eod.plist
# launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.intraday.plist
```
**3.11 [SESSION] First live fire verification (next weekday 15:45 ET).**
```sh
launchctl print gui/501/com.optionsrr.paper-shadow-cycle | grep -A2 'last exit'   # want 0
tail -5 ~/Library/Logs/optionsrr/paper-shadow-cycle.out.log          # want '"clean": true'
tail -3 ~/optionsrr/optionsr_logs/runtime/shadow/$(date +%F).jsonl   # evidence jsonl written repo-relative
```
**ROLLBACK (any failure before the first clean mini fire):** reverse order, same rule —
mini `launchctl bootout` all optionsrr labels → `launchctl list | grep optionsrr` empty
on the MINI → restore laptop plists from `retired-optionsrr-20260815/` and bootstrap
there. Never both.

---

## PHASE 4 — Laptop decommission (gate: ≥3 consecutive clean 15:45 mini fires, watchdog green)

**4.1 [SESSION] Confirm the gate.**
```sh
# on the mini:
grep -c '"clean": true' ~/Library/Logs/optionsrr/paper-shadow-cycle.out.log   # ≥3 since cutover
tail -20 ~/Library/Logs/optionsrr/watchdog.out.log                            # green
```
**4.2 [OPERATOR] LAPTOP — confirm jobs provably unloaded (plan §7) — they already are from 3.2; re-verify.**
```sh
launchctl list | grep optionsrr ; echo "exit=$? (want 1)"
ls ~/Library/LaunchAgents | grep -v retired | grep optionsrr ; echo "exit=$? (want 1)"
```
**4.3 [OPERATOR] First backup snapshot on ORR-DATA (the record's first real backup).**
```sh
mkdir -p /Volumes/ORR-DATA/backups/$(date +%F)
rsync -avh --exclude='.venv/' --exclude='data/cache/' ~/optionsrr/ /Volumes/ORR-DATA/backups/$(date +%F)/optionsrr/
du -sk /Volumes/ORR-DATA/backups/$(date +%F)/optionsrr/optionsr_logs   # sanity vs mini du
```
**4.4 [OPERATOR] LAPTOP — end-state per D6 (D-v2 must be resolved before any deletion under data/cache).**
```sh
# D6 = archive (RECOMMENDED):
mv ~/Documents/Projects/optionsrr ~/Documents/Projects/ARCHIVED-optionsrr-20260815
chmod -R a-w ~/Documents/Projects/ARCHIVED-optionsrr-20260815
ls -ldO ~/Documents/Projects/ARCHIVED-optionsrr-20260815             # verify rename + perms
# space recovery either way (after D-v2 resolved + v2 publish complete):
rm -rf ~/Documents/Projects/ARCHIVED-optionsrr-20260815/data/cache   # ~281 GB
rm -rf ~/Documents/Projects/ARCHIVED-optionsrr-20260815/.venv        # ~1.7 GB
df -h /System/Volumes/Data                                            # verify the 95% pressure relieved
# D6 = wipe: only AFTER 4.3 verified — rm -rf the archived dir entirely.
```
**4.5 [OPERATOR] LAPTOP — optionally delete the Desktop bulk copy (drive is authoritative after 1.7's hash check).**
```sh
rm -rf ~/Desktop/ORATS_Historical_Bulk                                # frees ~183 GB
df -h /System/Volumes/Data
```
**4.6 [SESSION] Close out: append Phase-4 completion to PROGRESS.md + MASTER_LOG.md per
CLAUDE.md carry-forward mechanics; note the new canonical paths (repo `~/optionsrr`,
bulk `/Volumes/ORR-DATA/ORATS_Historical_Bulk`) and update the
`config/data_coverage.yaml:333` comment + `ops/launchd/INSTALL.md` wording (A_paths (c) items).**

---

## Definition of done (from the plan §7 — restated as checks)

1. Three consecutive clean 15:45 fires from the mini (4.1). 2. One full research-suite
green run on the mini (2.17). 3. Drift gate identical to the laptop's final state —
red only on the by-design unpinned etching (2.17). 4. Archive byte-verified: count +
bytes + spot hashes (1.7). 5. Statistical record byte-continuous at cutover:
CYCLES_LEDGER/spend ledger/shadow jsonls/manifests hash-matched (3.5). 6. Laptop jobs
provably unloaded (3.2/4.2). 7. First backup snapshot on ORR-DATA (4.3).
