# TASK D (1) — Home config + out-of-repo assets to move (verified 2026-08-07)

Read-only survey. No credential VALUES inspected — locations + consuming components only.

## ~/.claude — 4.3 GB total (global Claude Code state)

| Item | Size | Migration note |
|---|---|---|
| `~/.claude/settings.json` | small | Carries `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`, statusline command (absolute path `/Users/charleslyding/.claude/statusline-command.sh` — survives only if shortname identical, C6), enabled plugin `claude-mem@thedotmack`, marketplace `thedotmack`, model/effort/tui prefs. COPY. |
| `~/.claude/statusline-command.sh` | small | Referenced by settings.json. COPY. |
| hooks | — | **No `~/.claude/hooks` directory exists** (settings.json defines no hooks). Nothing to move at global level. |
| `~/.claude/plugins/` | 2.7 GB | claude-mem plugin install + cache + marketplaces (`claude-plugins-official`, `thedotmack`). Reinstallable; copying avoids re-download but is optional. |
| `~/.claude/projects/` | 1.5 GB | Per-project session transcripts (keyed by absolute path `-Users-charleslyding-Documents-Projects-optionsrr` — key CHANGES when repo moves to `~/optionsrr`; history won't auto-attach to the new path). Copy if transcript history matters. |
| `~/.claude/history.jsonl`, `sessions/`, `shell-snapshots/`, `file-history/`, `plans/`, `tasks/`, `todos` etc. | ~100s MB | Optional convenience state. |
| `~/.claude/skills/`, `teams/`, `scheduled_tasks.lock`, `policy-limits.json` | small | Copy skills/teams if customized. |

## claude-mem DB — NOT under ~/.claude

- Location: **`~/.claude-mem/`** — **1.2 GB** total.
  - `claude-mem.db` 110 MB (+ `-shm` 32 KB, `-wal` 4.2 MB — SQLite: checkpoint/quiesce before copy)
  - `chroma/` vector store, `logs/` (76 entries), `.env` (160 B — **credential file, do not put plaintext on unencrypted drive**), `settings.json`, `supervisor.json`, `worker.pid` (stale after move).
- Migration: stop the claude-mem worker, copy `~/.claude-mem` whole, discard `worker.pid`.

## ~/.claude.json

- Present: `~/.claude.json`, 67 KB, mode 600 (onboarding/project map/OAuth-adjacent state; keyed by absolute project paths — entries for `~/Documents/Projects/optionsrr` will not match `~/optionsrr`). Copy; expect per-project trust prompts to re-fire at the new path.

## ~/optionsrr_tranche2_bundles — 18 MB, 47 entries (CLAUDE.md read-order target; same ~-relative path required on mini)

Files: WHAT_OPTIONSRR_IS.md (16 KB, the CLAUDE.md item-1 read), AUDIT_CONSOLIDATED_20260727.md, CORRECTIVE_WORKFLOW_RESULT.json, DF2_REVIEW_FINDINGS_20260725.md, DRAFT_LOCK-027_amendment_001_gate_power.md, DRAFT_LOCK-048_amendment_006_reopen_exemption.md, GOVERNANCE_PERIMETER_RUNBOOK_20260727.md, JUDGMENT.json, OPERATOR_DECISIONS_SESSION21.md, POST_DERIVATION_PLAN.md, R2/R3R4R12/R5R6/R7R8/R9a/R10R11/R13.json, R13_RECONCILIATION_RUNBOOK.md, RECON_WORKFLOW_RESULT.json, RUNBOOK.md, SESSION-21/22/23_KICKOFF.md, SWEPT_WORKTREES_20260724.txt, SYNTHESIS.json/.txt, PR293.json, calib_alt/calib_null (.json/.log), dryguard_pinned.bak, mk_snapshot.py, probe_pbo.py, probe_pbo2.py, rows.json, artifacts_residue_quarantine tarballs (x2), plus dirs: out/, patchwork/, sandbox/, sandbox2/, session23_artifacts/, sim/, stage/. → rsync whole dir to `~/optionsrr_tranche2_bundles` on mini.

## Shell rc files

- `~/.zshrc` line 19: `export AWS_PROFILE=optionsrr` — the ONLY optionsr/PYTHONPATH/AWS reference. Must be re-added on mini.
- `~/.zshenv`, `~/.zprofile`: no matches.

## Credential/config locations (locations only; consuming components in parens)

- `~/.aws/`: `config`, `credentials` (+ `config.broken.*`, `credentials.bak.*` stale copies — do not migrate the .broken/.bak) — profile `optionsrr` (S3 lake reads, mirrors).
- Repo-root `.env` (288 B, gitignored) — broker/vendor env for the runtime (Alpaca paper adapter, ORATS token per plan §1). Direct secure transfer, Phase 2.
- `~/.claude-mem/.env` (160 B) — claude-mem worker.
- `~/.config/gh/`: `config.yml`, `hosts.yml` — gh CLI auth (PR ops).
- git identity: repo-local (`user.name=CharlesC63`, `user.email=78005796+CharlesC63@users.noreply.github.com`) — no optionsrr entries needed in global gitconfig, but re-set local config after clone.

## Repo git config + remotes (`~/Documents/Projects/optionsrr`)

- Remote: `origin https://github.com/CharlesC63/optionsrr.git` (fetch+push) — HTTPS, so auth rides on gh/osxkeychain, not SSH keys.
- Local config: user.name/user.email (above), `core.ignorecase=true`, `core.precomposeunicode=true`, `extensions.worktreeconfig=true`, ~150 branch tracking entries (regenerate naturally; only main matters for clone).
- Hooks: `.git/hooks/pre-commit` present (LOCK-040/041 write_scope enforcement) — **not carried by clone**; must be reinstalled on the mini (check repo bootstrap/`scripts/` for the installer).
- Live worktrees under `.claude/worktrees/` (10: p0-fix-package [locked], monster-momo, tenx, true-momentum, iv-surface-v2 x2, condor-cost-fix, canary preflight + fill-capture) + one in /private/tmp — worktrees do NOT survive a clone; in-flight ones must merge or be recreated (plan C2).

## launchd plists (`~/Library/LaunchAgents`) — re-template, install UNLOADED (plan C3)

- `com.optionsrr.paper-shadow-cycle.plist`, `com.optionsrr.preflight-watchdog.plist`, `com.optionsrr.research-cycle.plist` (+ `.bak-20260806`, `.daily-bak-20260718` — history, don't install), `com.optionsrr.zerodte.capture.eod.plist`, `com.optionsrr.zerodte.capture.intraday.plist`.

## Notable surprises

1. **`data/cache` inside the repo is 281 GB** (iv_surface v1/v2 staging + massive/massive_bars/intraday caches + derive logs) — dwarfs everything else in the repo; gitignored; S3 is canonical. Default EXCLUDE from overlay, but **iv_surface_v2 staging is in-flight (~90% publish)** — operator decision whether `data/cache/iv_surface_v2_staging` + `iv_surface_v2_financing` must survive until the v2 publish/C-4 evidence completes. This is also most of why the laptop disk is at 95%.
2. `optionsr_logs/runs/` is 5.9 GB, dominated by 4 ingest logs (2.7 G + 1.4 G + 1.2 G + 527 M phase9v2 logs from 2026-05) — candidates for compress-then-carry rather than raw rsync.
3. `src/optionsr/agents/broker/state.db` (+ -shm/-wal, gitignored, touched today 15:45 by shadow cycle) — broker runtime state; MUST be in the overlay, copied only while launchd is booted out.
4. No global `~/.claude/hooks`; repo `.claude/settings.local.json` (469 B, gitignored) exists and needs the overlay.
