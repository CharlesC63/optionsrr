# TASK A — Hardcoded Path Sweep (Phase 0, read-only) — 2026-08-07

Scope: grep -rn for `/Users/charleslyding`, `Documents/Projects`, `ORATS_Historical_Bulk`, `Desktop`
across `src/ scripts/ config/ tests/ .claude/ pyproject.toml ops/` (main tree of
`/Users/charleslyding/Documents/Projects/optionsrr`), plus root `.cursorrules`/`.cursorignore`,
plus the 7 plists in `~/Library/LaunchAgents/com.optionsrr.*`.

Raw count: 625 matched lines, but ~560 are byte-identical duplicates inside
`.claude/worktrees/*` (10 worktree checkouts of the same tree). Worktrees are NOT migrated
(mini gets a fresh `git clone`), so every worktree hit is classified (c) by construction and
not itemized. `src/` and `pyproject.toml` have ZERO hits — the library code is clean.

Legend: (a) machine config the migration rewrites · (b) resolves dynamically, safe if
shortname unchanged · (c) docs/history/no action · (d) LOAD-BEARING hazard (silent break on mini).

## (d) LOAD-BEARING HAZARDS — must be fixed or the mini silently misbehaves

| # | File:line | Literal | Why it breaks silently |
|---|---|---|---|
| D1 | `config/runtime/risk_limits.yaml:25-26` | `kill_file:` / `halt_file:` = `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/runtime/KILL` (and `HALT`) | **Kill-switch detachment.** `src/optionsr/agents/broker/risk.py:_check_flag_file` (line 285) treats a clean `FileNotFoundError` as "flag absent → approve". On the mini (repo at `~/optionsrr`) the old absolute path's parent never exists → stat raises plain FileNotFoundError → reads as "kill switch OFF" forever, even when the operator writes `~/optionsrr/optionsr_logs/runtime/KILL`. The docstring's fail-closed tri-state only catches EACCES/ENOTDIR-class errors, not a wholesale wrong prefix. This is operator-committed L3 config — needs an operator PR rewriting both paths to the mini layout (or to a `~`-expanded form, which the checker explicitly supports via `~`-expansion + absolute-after-expansion rule). |
| D2 | `scripts/upload_orats_bulk.py:35` | `DEFAULT_SOURCE = Path("/Users/charleslyding/Desktop/ORATS_Historical_Bulk/")` | Bulk archive moves to `/Volumes/ORR-DATA/ORATS_Historical_Bulk`. Script takes `--source`, but the DEFAULT silently points at a path that will be empty/absent on the mini; a future top-up run without `--source` uploads nothing or errors late. Rewrite default or force explicit arg. |
| D3 | `scripts/upload_orats_bulk.py:41` | `DEFAULT_RELOCATE_TARGET = .../Library/Application Support/optionsrr/orats_historical_bulk_archive/` | Relocate target assumes laptop internal disk (95% full pattern). On the mini the archive's home is ORR-DATA; a relocate run would drag ~181 GB onto the internal SSD. Rewrite default. |
| D4 | `scripts/probe_orats_bulk.py:31` | `DEFAULT_BULK_ROOT = Path("~/Desktop/ORATS_Historical_Bulk").expanduser()` | Same class as D2: `~`-expansion survives the shortname, but `Desktop` location does not survive the move to ORR-DATA. Probe silently reports the archive missing. |
| D5 | `scripts/research/leakage_probes.py:818` | `--main-checkout` default `Path("/Users/charleslyding/Documents/Projects/optionsrr")` | The before/after main-checkout hash (proof trial manifests untouched) defaults to a path that won't exist on the mini — the probe either errors or, worse, is invoked with the flag pointing nowhere and the integrity proof is skipped. Rewrite default to repo-relative/`~/optionsrr`. |

Borderline-(d), decided (a)/(c) but listed for the runbook:
- `scripts/diagnose.sh:4`, `scripts/cleanup_resume.sh:7`, `scripts/cleanup_fix.sh:7`,
  `scripts/cleanup_fix_v2.sh:5`, `scripts/cleanup_verify.sh:6`, `scripts/cleanup_2026-06-20.sh:5,12`
  — all `cd`/`REPO_ROOT` to `~/Documents/Projects/optionsrr`. They fail LOUDLY (cd fails / exit 1),
  and the cleanup_* family is dated one-shot history. `diagnose.sh` is the only one likely reused —
  rewrite its line 4 during migration. Classified (a) rewrite / (c) history accordingly.

## (a) Machine config the migration rewrites

**Live LaunchAgents (`~/Library/LaunchAgents/`) — re-template all, install UNLOADED per plan §Phase 2:**
- `com.optionsrr.research-cycle.plist:25,26,29,33,59,61` — venv python, `run_loop_cycle.py`, WorkingDirectory, PYTHONPATH `src`, logs → all `/Users/charleslyding/Documents/Projects/optionsrr/...` + `~/Library/Logs/optionsrr/` (log dir path survives shortname; repo paths must become `~/optionsrr`).
- `com.optionsrr.paper-shadow-cycle.plist:71,92,94` — WorkingDirectory + stdout/stderr under repo `optionsr_logs/runtime/shadow/launchd/`.
- `com.optionsrr.preflight-watchdog.plist:13,15,20,22` — script path, **watched log `data/cache/derive_iv_surface_v2_parallel.log` inside repo**, logs. Note line 15 watches an artifact of the in-flight v2 derive — confirm whether that watch is still wanted post-migration.
- `com.optionsrr.zerodte.capture.eod.plist:29,35,56,58` and `com.optionsrr.zerodte.capture.intraday.plist:42,47,130,132` — venv python, WorkingDirectory, capture.log.
- `com.optionsrr.research-cycle.plist.bak-20260806` and `.daily-bak-20260718T065412Z` — backups, lowercase `documents/projects` variant; do NOT migrate (c/history), but exclude them from any blind plist copy so the mini never loads a stale template.

**Repo-committed plist templates (rewrite or re-template at install, same content as live ones):**
- `scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist:29,35,56,58`
- `scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist:42,47,130,132`
- `ops/launchd/com.optionsrr.paper-shadow-cycle.plist:71,92,94`
- `scripts/ops/preflight_watchdog.py:48,53,55` — plist TEMPLATE embedded in the module docstring; the paths render into whatever the operator installs from it. Rewrite alongside the real plist.

## (b) Resolves dynamically — safe iff shortname stays `charleslyding` (plan C6)

- `.claude/settings.local.json:10` — `Read(//Users/charleslyding/.optionsrr/**)` permission. Absolute but shortname-only; verbatim-valid on the mini with same shortname. If shortname changes (operator D2), this needs an edit (operator-only surface).
- `scripts/probe_orats_bulk.py:31` `~`-expansion — shortname-safe but location-unsafe (escalated to D4).
- `scripts/research/run_backlog_campaign.py:96-105` `_worktree_refusal` — path-PARTS check for `.claude`/`worktrees`, fully repo-relative; verified safe at `~/optionsrr` (and `tests/scripts/test_run_backlog_campaign.py:294`'s `/Users/op/...` literal is a test fixture exercising exactly this — no action).
- `scripts/research/run_loop_cycle.py` `_KILL_FILE = _RESEARCH_DIR / "KILL"` — repo-relative; the research KILL flag (currently present, HARD-PAUSE) travels with the untracked-state overlay, NOT via the risk_limits path. Verify the flag file itself is in the Phase 1 rsync manifest.

## (c) Docs / history / test fixtures — no action

- `ops/launchd/INSTALL.md:45,51` — install doc explicitly says "if this checkout is NOT at /Users/charleslyding/Documents/Projects/optionsrr, edit the plists" — doc already anticipates relocation; optionally refresh wording post-move.
- `config/data_coverage.yaml:333` — comment mentioning "Desktop ORATS bulk archive"; prose only. (Optionally update the comment when the archive moves — it is the gap registry, keep it truthful.)
- `tests/scripts/test_upload_orats_bulk.py:37` — `tmp_path / "ORATS_Historical_Bulk"` fixture.
- `.claude/skills/massive-api/SKILL.md:23,73` — "Claude Desktop" (false positive on `Desktop`).
- `.cursorrules:3` ("Save as: /Users/.../optionsrr/.cursorrules" header) and `.cursorignore:18` (`ORATS_Historical_Bulk/` ignore entry — harmless, archive no longer in-repo-adjacent anyway).
- `scripts/cleanup_*.sh` (2026-06 one-shot cleanup family) — history.
- `scripts/new_quant.sh:11` — comment describing `~/Documents/Projects/optionsrr-quants/<id>/` sibling-checkout convention. Comment-only here, but flag for the runbook: if the quant-sibling convention is still live, its parent dir moves too (out of ~/Documents).
- ALL `.claude/worktrees/*` hits (~560 lines: M1.0/M1.1 runbooks, PROGRESS.md, MASTER_PLAN_v2.md, handoffs, manifests, `.git` gitdir pointers) — worktree checkouts; not migrated; the mini gets a fresh clone. The `.git` files in each worktree contain absolute gitdir paths and would be broken if copied — another reason the rsync manifest must EXCLUDE `.claude/worktrees/`.

## Cross-checks for the runbook

1. Fix D1 (risk_limits kill/halt paths) BEFORE any mini shadow-cycle invocation — the Phase 2 "one manually-invoked shadow cycle" would otherwise run with a detached kill switch and still report green.
2. Plist re-template set = 5 live jobs; exclude the two `.bak` files from copy.
3. Add `.claude/worktrees/` to the Phase 1 rsync EXCLUDE list (stale absolute gitdir pointers).
4. `~/Library/Logs/optionsrr/` must be created on the mini (launchd StandardOutPath does not mkdir).
5. Nothing in `src/optionsr/**` or `pyproject.toml` hardcodes any of the four patterns — the package itself is relocation-clean.
