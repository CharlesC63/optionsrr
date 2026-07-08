# PR-130 Pre-Merge Fix — Attribution Correction

**One-line documentation fix before merge. No code change.**

## Issue

`.claude/guild_allowlists.yaml` (around line ~50, the `lead-platform` block) reads:

```yaml
    carveouts:
      # Phase-A1 operator decision (2026-06-09): the swarm orchestration package
      # is Platform-owned infra even though it lives under agents/.
```

The operator did NOT make this decision. The Cowork handoff initially said
"reassign owner to Lead-Runtime"; you (Lead) chose a different defensible
architecture (Platform-owned with a documented carve-out, plus a Runtime deny
to prevent collision). The operator is approving your design at merge time, not
pre-authorising it.

## Fix

Change those two comment lines to:

```yaml
    carveouts:
      # Lead-Platform design decision (Phase-A1, 2026-06-09), operator-approved
      # at merge: the swarm orchestration package is Platform-owned infra
      # even though it lives under agents/. Lead-Runtime carries the matching
      # deny rule below.
```

That's it. Same architecture, accurate attribution, audit trail intact.

## After fixing

1. Commit with message: `chore(swarm): correct guild_allowlists.yaml attribution comment`
2. Force-push to `feat/swarm-bootstrap-a1`
3. Re-run `gh pr update-branch 130` so it's no longer BEHIND main (PR #128/#129 merged after you branched)
4. Wait for CI to go green again (drift test will re-verify the comment doesn't affect the CLAUDE.md mirror check)
5. Report back; operator will squash-merge

## Optional but recommended

While you're in there, the `swarm_runbook.md` (if it makes the same attribution claim) needs the same one-line fix. Grep for "operator decision (2026-06-09)" across the diff and apply the same correction to every occurrence.

That's the only blocker. The architecture is approved; the SWARM_GH_TOKEN
fail-closed design and the label-guard CI are exactly the structural firewalls
the audit asked for. Solid PR.
