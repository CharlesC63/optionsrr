# PR-Phase-A1-Swarm-Bootstrap — Lead-Platform Kickoff

**Owner:** Lead-Platform (Devs Guild)
**Plan reference:** `docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md` §Phase A1
**Goal:** Build the Group A swarm orchestration so subsequent Leads (Lead-A/B/C, Lead-Infra, Lead-Runtime) can be spawned as autonomous subprocesses that pick up WorkOrders and open PRs without a human typing the prompt.

This PR is the bootstrap — Lead-Platform is still human-driven through this one PR. Every PR after this can be agent-driven via the swarm.

---

## Allow-list for this PR (Lead-Platform guild)

You may CREATE / EDIT only under:
- `src/optionsr/agents/swarm/**` (NEW package)
- `src/optionsr/lib/**` (only if a shared helper is genuinely needed)
- `.claude/hooks/**`
- `tests/**` (new tests for swarm + hooks)
- `scripts/swarm/**` (NEW; CLI entrypoints)
- `docs/architecture/**` (only to add a swarm-runbook page)

You MUST NOT touch:
- `src/optionsr/sleeves/**`, `src/optionsr/signals/**` (Quants territory)
- `infra/**`, `terraform/**` (Lead-Infra)
- `src/optionsr/broker/**`, `src/optionsr/agents/research/**` (Lead-Runtime / existing agents)
- `models/registry.yaml`, `LOCK-*.md` (operator-only)

---

## Deliverables (acceptance criteria)

### A1.1 — WorkOrder schema + queue
- `src/optionsr/agents/swarm/work_order.py`:
  - Frozen dataclass `WorkOrder` with fields: `id` (uuid4), `kind` (Literal["spec_amend","simulator_fix","data_repair","infra_change","contract_change","promotion_review","bug_report"]), `payload` (dict), `guild` (Literal["lead-a","lead-b","lead-c","lead-platform","lead-infra","lead-runtime"]), `owner_lead` (str matching `guild`), `source_correlation_id` (str), `created_at` (UTC ISO8601), `status` (Literal["queued","in_progress","completed","cancelled","failed"]).
  - `to_json()` / `from_json()` with strict schema validation (pydantic v2 or stdlib + jsonschema; match repo conventions — check `src/optionsr/contracts.py` for the existing convention and follow it).
- `src/optionsr/agents/swarm/queue.py`:
  - Append-only file queue at `optionsr_logs/work_orders/<id>.json`.
  - `enqueue(wo)`, `peek(guild=None)`, `claim(id, owner)` (atomic via lockfile or rename), `complete(id, result)`, `fail(id, reason)`.
  - Hash chain matches `auto_promo` pattern in `src/optionsr/agents/research/promotion/` — read that file first and mirror the chain so audits compose.

### A1.2 — Lead spawn machinery
- `src/optionsr/agents/swarm/launcher.py`:
  - `spawn_lead(guild: str, work_order_id: str, *, worktree_root: Path) -> subprocess.Popen`
  - Creates `worktrees/lead-<guild>-<short_wo_id>/` via `git worktree add` if absent.
  - Spawns Claude Code subprocess (`claude --print --resume false` — verify exact CLI flags against `claude --help`; fall back to `claude` with system prompt piped via stdin if `--print` is wrong).
  - **System prompt** for each Lead pins:
    1. The guild name + allow-list (echoed from `CLAUDE.md`)
    2. The WorkOrder JSON
    3. Instruction: "Open a PR; do not self-merge."
    4. Instruction: "If you must touch a path outside your allow-list, fail the WorkOrder with status=failed and a `requires_other_guild` reason in the result payload."
  - **Concurrency cap:** ≤ 1 Lead per guild active at a time. Track via lockfile in `optionsr_logs/work_orders/_locks/<guild>.lock`.
  - **Environment:** export `ACTIVE_GUILD=<guild>` into the subprocess env (the hook reads this).
- `scripts/swarm/spawn.py` — CLI: `python -m optionsr.agents.swarm.spawn --work-order <id>` (idempotent; re-running for an already-completed WO is a no-op).
- `scripts/swarm/dispatch.py` — CLI loop: poll the queue, dispatch unclaimed WOs to free guilds, log everything to `optionsr_logs/swarm/dispatch.log`.

### A1.3 — Per-guild hook enforcement
- `.claude/hooks/guild-check.sh`:
  - Reads `$ACTIVE_GUILD` env var. **Missing or unknown value → exit 1** (closed-by-default).
  - Reads guild-to-allow-list mapping from `.claude/guild_allowlists.yaml` (NEW; populate from `CLAUDE.md` §Guild allow/deny). Each guild has `allow:` (list of glob patterns) and optionally `deny:`.
  - Runs `git diff --cached --name-only` (pre-commit context) or `git diff --name-only HEAD origin/main` (pre-push context — detect via `$0` or arg).
  - For each changed file, check it matches an `allow:` glob AND no `deny:` glob. Any violation → print `BLOCKED: guild=$ACTIVE_GUILD attempted to write $path` and exit 1.
- Wire into `.git/hooks/pre-commit` (or `.husky/pre-commit` if repo uses husky; check).
- `.claude/guild_allowlists.yaml` — six guild entries matching the lists in `CLAUDE.md`. Source of truth lives in `CLAUDE.md`; this YAML is the machine-readable mirror. Add a CI check that the YAML matches CLAUDE.md (parse both, diff).

### A1.3-tests — `tests/hooks/test_guild_check.sh`
Bash test (no pytest required; runs in CI as its own job named `guild_hook`). Must verify:
1. Lead-A (`ACTIVE_GUILD=lead-a`) touching `infra/foo.tf` → exit code 1, error message contains "BLOCKED: guild=lead-a"
2. Lead-Infra (`ACTIVE_GUILD=lead-infra`) touching `src/optionsr/sleeves/A.py` → exit code 1
3. Lead-Platform (`ACTIVE_GUILD=lead-platform`) touching `src/optionsr/lib/afml/gates.py` → exit code 0
4. Unset `ACTIVE_GUILD` touching anything → exit code 1, error message contains "ACTIVE_GUILD not set"
5. Unknown `ACTIVE_GUILD=lead-zzz` → exit code 1
Use temp git repos in `/tmp` to stage changes; tear down between cases.

Add `guild_hook` to `.github/workflows/*.yml` CI matrix.

### A1.4 — Operator gate preserved
- The Lead system prompt explicitly forbids `gh pr merge`.
- The launcher does NOT export any `GH_TOKEN` with merge scope (use a read-only token or scope `gh` to `repo:status,public_repo,write:discussion,pull_request:write` minus admin).
- Add an integration test that spawns a fake-Lead which tries `gh pr merge` and asserts the merge fails (insufficient scope).

### A1.5 — Autonomy-test merge fast path (operator decision 2026-06-09)
- The dispatcher accepts a `--auto-merge-test` flag.
- When set AND the resulting PR has label `autonomy-test`, the dispatcher merges the PR via `gh pr merge --squash --delete-branch` after CI passes.
- The label `autonomy-test` is gate-only — never use it on real work. Add a CI check that rejects the label on any PR that touches non-test paths.
- Default behavior (no flag): operator merges everything (per §6 governance spine).

---

## Test plan (must pass before opening PR)

1. `pytest tests/ -k swarm` — all WorkOrder schema/queue tests pass.
2. `bash tests/hooks/test_guild_check.sh` — all 5 hook cases pass.
3. **Manual smoke:**
   ```bash
   # Create a synthetic WorkOrder
   python -c "
   from optionsr.agents.swarm.work_order import WorkOrder
   from optionsr.agents.swarm.queue import enqueue
   import uuid
   wo = WorkOrder(
       id=str(uuid.uuid4()),
       kind='spec_amend',
       payload={'sleeve':'EDGE-99-test','change':'noop'},
       guild='lead-platform',
       owner_lead='lead-platform',
       source_correlation_id='manual-smoke',
       created_at='2026-06-09T05:00:00Z',
       status='queued',
   )
   enqueue(wo)
   print(wo.id)
   "
   # Spawn (use --dry-run flag that prints the subprocess command without executing)
   python -m optionsr.agents.swarm.spawn --work-order <id> --dry-run
   # Verify the printed command has ACTIVE_GUILD=lead-platform in env
   ```

---

## Out of scope for this PR (queue as separate WorkOrders)

- Phase A2 (Auditor agent, Promotion agent, LangGraph SQLite Saver) — owned by Quants Lead-A or Lead-Runtime per plan.
- Phase A3 (launchd arm, AWS hygiene, Fargate lift).
- Wiring the loop to actually emit WorkOrders on `gate_fail` — that's Phase A2.3.
- Group B runtime agents (Risk, Execution, Monitor).

This PR is **bootstrap only**. After merge, every subsequent PR in the autonomy plan can be driven by the swarm.

---

## Commit conventions

- No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code` footer.
- Use the LOCK-018 gate verbiage if you reference it; never write the 8-letter word starting with "promo" in commits/PRs.
- PR title: `feat(swarm): bootstrap Group A swarm orchestration (Phase A1)`
- Squash-merge target.

---

**Stop and ask** if any allow-list above conflicts with what you find in `CLAUDE.md`. Source of truth is `CLAUDE.md`; this prompt is a faithful echo.
