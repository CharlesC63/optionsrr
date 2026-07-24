# Group A Build-Swarm — Runbook (Phase A1)

The swarm lets each Devs/Quants **Lead** run as an autonomous Claude Code
subprocess that claims a `WorkOrder`, works inside its own git worktree under a
per-guild path allow-list, and **opens a PR — never self-merging**. This page is
the operator runbook for the Phase-A1 bootstrap. (Plan:
`AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md` §Phase A1.)

> **Bootstrap only.** This PR ships the schema, queue, launcher, and hook. Wiring
> the research loop to *emit* WorkOrders (A2.3) and the Group B runtime agents are
> later phases.

## Pieces

| Piece | Path |
|---|---|
| WorkOrder schema | `src/optionsr/agents/swarm/work_order.py` |
| File queue (+ `HASHLOG.txt`) | `src/optionsr/agents/swarm/queue.py` → `optionsr_logs/work_orders/` |
| Lead launcher | `src/optionsr/agents/swarm/launcher.py` |
| Guild allow-list matcher | `src/optionsr/agents/swarm/guild_check.py` |
| Guild allow-lists (canonical — LOCK-040 am-003 §A3) | `.claude/guild_allowlists.yaml` |
| Pre-commit/push hook | `.claude/hooks/guild-check.sh` |
| CLIs | `python -m optionsr.agents.swarm.{spawn,dispatch}` · `scripts/swarm/` |

## Guilds

Six lead identities share four path-allow-lists. `lead-a/b/c` are
the Quants sub-leads — they **share the Quants allow-list** (they differ by
*sleeve* ownership, not by top-level path globs). `lead-platform` additionally
owns the swarm package (`agents/swarm`, a documented **carve-out**).

| ACTIVE_GUILD | Role |
|---|---|
| `lead-a`, `lead-b`, `lead-c` | Quants |
| `lead-platform` | Devs Platform (+ swarm carve-out) |
| `lead-infra` | Devs Infra |
| `lead-runtime` | Devs Runtime |

`.claude/guild_allowlists.yaml` is the source of truth (LOCK-040 amendment 003
§A3); `tests/swarm/test_allowlists_match_claude_md.py` pins it by bidirectional
set equality against an in-test spec (§A4). The enforcement surfaces `.github/**`,
`.claude/**`, `CLAUDE.md` and `optionsr_logs/decisions/**` are operator-only and
denied to every Lead identity (§A2).

## Operate

```bash
# 1. Enqueue a WorkOrder (normally the loop does this; manual example):
uv run python -c "
from optionsr.agents.swarm.work_order import WorkOrder
from optionsr.agents.swarm.queue import enqueue
print(enqueue(WorkOrder(kind='spec_amend', payload={'change':'noop'},
      guild='lead-platform', owner_lead='lead-platform',
      source_correlation_id='manual')).name)"

# 2. Dry-run a spawn (prints the exact `claude` command + ACTIVE_GUILD; spawns nothing):
uv run python -m optionsr.agents.swarm.spawn --work-order <id> --dry-run

# 3. Real dispatch pass (≤ 1 Lead per guild; logs to optionsr_logs/swarm/dispatch.log):
uv run python -m optionsr.agents.swarm.dispatch --once
```

A spawned Lead runs `claude -p` with `--append-system-prompt` pinning its guild,
allow-list, and the WorkOrder, `ACTIVE_GUILD` exported, and a per-worktree
`pre-commit`/`pre-push` hook installed. A commit touching a path outside the
guild's allow-list **hard-fails** at commit time.

## The operator gate (A1.4) — a HARD control, not prompt-only

A Lead **cannot** reach a merge-capable credential — enforced, not merely asked:

- The launcher (`_harden_github_credentials`) **strips every inherited GitHub
  token** (`GH_TOKEN`, `GITHUB_TOKEN`, `GH_ENTERPRISE_TOKEN`,
  `GITHUB_ENTERPRISE_TOKEN`) from the child env, and **isolates `GH_CONFIG_DIR`**
  to a per-Lead empty dir so `gh` cannot fall back to the operator's keyring /
  `hosts.yml`. (Verified: an isolated `GH_CONFIG_DIR` + stripped tokens makes
  `gh auth status` report "not logged in" even though the operator keyring holds a
  `repo`-scoped token.)
- A Lead authenticates **only** via an operator-supplied **`SWARM_GH_TOKEN`**,
  which MUST lack merge/admin scope (e.g. `pull_request:write` only). **Set this
  in the spawn environment** or a Lead has no GitHub access at all — it cannot
  merge, and cannot even open a PR (fail-closed) until you wire a scoped token.
- The Lead system prompt still forbids `gh pr merge` / self-merge as
  defense-in-depth. `tests/swarm/test_merge_prevention.py` asserts the env is
  scrubbed on the real (inherited-`os.environ`) path; set `SWARM_TEST_GH_TOKEN`
  (a no-merge-scope token) + `SWARM_TEST_PR` to run the live insufficient-scope
  proof.
- **Default: the operator merges everything.**

## Autonomy-test fast path (A1.5)

`dispatch --auto-merge-test` may squash-merge a PR **only** if it carries the
`autonomy-test` label **and** touches `tests/` paths only. The label is
gate-only: `autonomy_test_label_guard` CI **fails** any PR that carries the label
while touching non-test paths. Never use the label on real work.

## Safety notes

- The guild hook is **closed-by-default**: a missing/unknown `ACTIVE_GUILD`
  hard-fails. It is installed **per-Lead-worktree only** (via `core.hooksPath`),
  never in the shared `.claude/settings.json`, so operator sessions are unaffected.
- The `HASHLOG.txt` (sha256 per record write) mirrors the AUTO-PROMO hash log in
  `agents/research/board.py`, so swarm audits compose with the promotion trail.
- A Lead that needs a path outside its guild must **fail** its WorkOrder with a
  `requires_other_guild` reason rather than reach across the line.
