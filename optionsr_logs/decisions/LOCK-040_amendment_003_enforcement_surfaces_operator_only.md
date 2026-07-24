# LOCK-040 amendment 003 — Enforcement surfaces are operator-only; `.claude/guild_allowlists.yaml` is canonical

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to author and ratify LOCK amendments this cycle (SESSION-19,
2026-07-23: "I give you authority for fixes including lock fixes. please fix."),
acting on the Fable-5 institutional audit
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, findings G2/G3,
recommendations R5/R6). Ratified under that delegation via the same ceremony
used for LOCK-048 am-004 / am-005 this cycle: the file lands in
`optionsr_logs/decisions/`, this status line reads RATIFIED, and the file's
sha256 is appended to `optionsr_logs/decisions/lock_manifest.txt` in the SAME
commit.

**Date drafted:** 2026-07-23
**Operator:** Charles Lyding

**Amends (primary):** LOCK-040 §D4 "Write scope rules"
(`optionsr_logs/decisions/LOCK-040_per_quant_charter.md:79-96`) — extends the
`deterministic`/`hybrid` MUST-NOT list at `:88-90` with the enforcement
surfaces. Audit R6 nominates exactly this home:
"**R6 [operator, LOCK-040 §D4 addition].**"
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:156`).

**Amends (secondary):** LOCK-042 §D7.1
(`optionsr_logs/decisions/LOCK-042_retire_guilds.md:135`) — narrowed to permit
exactly one pointer paragraph in `CLAUDE.md`. LOCK-042 §D3
(`LOCK-042_retire_guilds.md:61-69`, incl. ":69 Keep no inline deny-path list")
and §D7.3 (`:137`) are **reaffirmed, not reversed**. Audit R5
(`FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:155`) offers two options — re-legitimize
the CLAUDE.md section, or remove it and make the YAML canonical. This amendment
takes the second. R5 and R6 land in one record because they govern one surface.

**Folds:** —
**Superseded by:** —

**Supporting evidence (all verified at `c3f4d85`):**
- `.claude/guild_allowlists.yaml:44` `      - ".github/**"          # CLAUDE.md "CI"`
  and `:45` `      - ".claude/hooks/**"    # CLAUDE.md "hooks"`, inside the
  `lead-platform:` (`:39`) `allow:` (`:41`) block.
- `CLAUDE.md:87-119` — the `## Guild allow/deny` section; `:120` blank;
  `:121` `## Carry-forward (preserved)`.
- `tests/swarm/test_allowlists_match_claude_md.py:84-85` —
  `def test_claude_md_has_guild_section()` / `assert re.search(r"^##\s+Guild allow/deny", ...)`.
- Commit `44d38c6` (2026-06-21, LOCK-042 enforcement; 7 files, none under
  `tests/`); commit `71b44f4` (2026-06-26, "docs(guild): sync allowlists for
  advancement gate checks"; CLAUDE.md only, 34 insertions, no LOCK, no manifest
  change); commit `28eb789` (2026-06-21, LOCK-042 ratify).
- `src/optionsr/agents/swarm/guild_check.py:102` `    if _matches_any(path, deny):`
  — deny is evaluated before allow, so deny wins unconditionally.
- `docs/master_plan/MASTER_PLAN_v2.md:754` — the Devs-Infra sub-guild row.
- `memory/glossary.md:12` — `| Guilds | **RETIRED by LOCK-042.** … Operator-only paths: LOCK-040 §D4. |`
- `src/optionsr/agents/swarm/launcher.py:277-302` `_install_guild_hook` — sets
  `core.hooksPath` **per Lead worktree only** (`git config --worktree`).

---

## Context

Two defects on one surface, found by the Fable-5 audit of 2026-07-23.

**(1) A ratified decision was silently reverted (audit G2, `:54`).** LOCK-042 §D3
replaced `CLAUDE.md §"Guild allow/deny"` with `§"Authority & write_scope"` and
directed that no inline path list be kept (`LOCK-042_retire_guilds.md:69`);
§D7.1 (`:135`) and §D7.3 (`:137`) made that an acceptance criterion. Enforcement
commit `44d38c6` executed it. Five days later `71b44f4` re-added the section
verbatim — 34 insertions, CLAUDE.md only, no LOCK, no manifest change.

The cause was not doctrinal drift. `tests/swarm/test_allowlists_match_claude_md.py:84-85`
affirmatively asserts the section EXISTS. LOCK-042 §D10's six-step sequencing
(`LOCK-042_retire_guilds.md:162-172`) never touched `tests/`, so `44d38c6` left
`main` red and `71b44f4` was the repair. **LOCK-042 was incompletely enforced;
the repo behaved correctly given an incomplete instruction.** This amendment
does not relitigate LOCK-042 — it completes it.

**(2) The enforced could edit the enforcer (audit G3, `:56`).**
`.claude/guild_allowlists.yaml:44-45` granted `lead-platform` write access to
`.github/**` and `.claude/hooks/**` — the homes of `guild_hook.yml`,
`lock_integrity.yml`, `guild-check.sh` and the LOCK-041 write-scope hooks. An
empirical probe of the repo's own matcher over the pre-amendment YAML confirms
the reach was live, not theoretical: `lead-platform` could write
`.github/workflows/guild_hook.yml`, `.github/workflows/lock_integrity.yml`,
`.github/workflows/quant_write_scope.yml`, `.claude/hooks/guild-check.sh` and
`.claude/hooks/quant-write-scope-check.sh`.

The two grants carried the justification comments `# CLAUDE.md "CI"` and
`# CLAUDE.md "hooks"`, citing a source that no longer says that: CLAUDE.md's
Platform bullet (`CLAUDE.md:104`) lists only `src/optionsr/contracts.py` and
`src/optionsr/lib/**`. The words "CI" and "hooks" as Platform scope trace to
`memory/glossary.md`'s pre-LOCK-042 "Devs Platform (contracts/lib/CI)" entry,
which LOCK-042 §D5 retired. The grants also contradicted the doctrine LOCK-042
§D11 (`:180`) points at as Sense-2's home: `MASTER_PLAN_v2.md:754` assigns
`.github/*` and `.claude/hooks/*` to **Devs-Infra**, not Devs-Platform. Neither
guild's YAML entry matched the table.

---

## Sub-decisions

### A1 — LOCK-040 §D4 is extended: the enforcement surfaces are operator-only

The following four globs are added to the paths that **no non-`operator`
authority class** may carry in `write_scope`:

| Glob | What it is |
|---|---|
| `.github/**` | every CI workflow, incl. `lock_integrity.yml`, `lock-ratification-completeness.yml`, `lock-ledger-disk-sync.yml`, `guild_hook.yml`, `quant_write_scope.yml` |
| `.claude/**` | hook scripts, `guild_allowlists.yaml`, `settings.json` |
| `CLAUDE.md` | the root session charter |
| `optionsr_logs/decisions/**` | the LOCK ledger and `lock_manifest.txt` (**already** in §D4's MUST-NOT list at `LOCK-040_per_quant_charter.md:90`; restated here for completeness) |

The `operator` charter retains `write_scope: ["**"]` (§D4, `:94`) — that class is
the operator. `llm_advisory` was already confined to `quants/<id>/**`,
`optionsr_logs/memos/**` and the SOFT-tier signal directory (§D4 `:91-93`), so
this changes nothing for it.

This closes the long-standing inaccuracy at `CLAUDE.md:81-83` — "Operator-only
paths (no quant may write to them under any authority class) are listed in
**LOCK-040 §D4**" — which until now pointed at a §D4 whose MUST-NOT list named
neither `.github/**` nor `.claude/**` nor `CLAUDE.md`.

**Enforced, not merely declared.** `scripts/lint_quant_charter.py`
`_FORBIDDEN_FOR_DET_HYB` (`:73-84` pre-amendment) gains `.github/`, `.claude/`
and `CLAUDE.md`, so a charter whose `write_scope` claims any of them is rejected
by the lint (`scripts/lint_quant_charter.py:173`) and by the LOCK-041 CI
workflow `.github/workflows/quant_write_scope.yml`. No live quant charter exists
today (`quants/` holds only `_registry.yaml` and `_template`), so this cannot
retro-break an existing charter.

### A2 — The same four globs are an explicit `deny` on every Lead identity

`.claude/guild_allowlists.yaml` carries `.github/**`, `.claude/**`, `CLAUDE.md`
and `optionsr_logs/decisions/**` as an explicit `deny` block on **every** guild,
not merely omitted from `allow`. Rationale: `deny` beats `allow` unconditionally
(`src/optionsr/agents/swarm/guild_check.py:102`), so the rule survives a future
careless `allow` addition. `lead-platform`'s `.github/**` and `.claude/hooks/**`
grants are removed.

This governs the build-time (LOCK-042 §D11 "Sense 2") guild surface. The
per-quant runtime `write_scope` surface of §A1 is a separate mechanism; both are
now closed against the same four globs.

### A3 — `.claude/guild_allowlists.yaml` is the canonical Sense-2 surface; §D7.1 narrowed

LOCK-042 §D3 and §D7.3 are **reaffirmed**: `CLAUDE.md` carries no inline guild
path list, and the `## Guild allow/deny` section introduced by `71b44f4` is
deleted. `.claude/guild_allowlists.yaml` is the single canonical source for
build-time Lead scope. Where `MASTER_PLAN_v2.md §4.1`'s descriptive sub-guild
table disagrees with the YAML, the YAML governs.

LOCK-042 §D7.1 is amended to permit **exactly one** pointer paragraph in
`CLAUDE.md §"Authority & write_scope"` naming `.claude/guild_allowlists.yaml`
and `.claude/hooks/guild-check.sh` as the Sense-2 surface. No path globs may
appear in it beyond the §A2 deny list. All other `guild` occurrences in
`CLAUDE.md` remain prohibited; post-amendment, `grep -nic 'guild' CLAUDE.md`
returns exactly 2 (the two pointer lines).

Surfaces that asserted "CLAUDE.md is the source of truth" and are corrected in
the same commit: the `.claude/guild_allowlists.yaml` header block (`:1-18`
pre-amendment) and `docs/architecture/swarm_runbook.md:21,27,32,39`. That is the
complete list; no other live doc or CI job reads the CLAUDE.md guild section.

*Note on citation hygiene:* of the seven `Guild allow/deny` occurrences in
`optionsr_logs/decisions/`, five direct the removal
(`LOCK-042_retire_guilds.md:39,61,63,137,168`); `:17` and `:178` are descriptive
prose and are not mandates.

### A4 — Drift enforcement becomes bidirectional

`tests/swarm/test_allowlists_match_claude_md.py` is rewritten (filename retained
deliberately — `.github/workflows/guild_hook.yml:36` hardcodes it):

1. `test_claude_md_has_guild_section` is **deleted** — it is the assertion that
   forced `71b44f4`.
2. `test_claude_md_has_no_guild_allow_deny_section` replaces it, inverting the
   check and locking §D7.3 against a repeat.
3. `test_yaml_matches_pinned_spec_exactly` compares every guild's `allow`,
   `carveouts` and `deny` to an in-test pinned `_SPEC` by **set equality in both
   directions**. The prior assertions were subset-only over hardcoded lists,
   which is why the §A2 grants were invisible to CI for the whole life of the
   file.
4. `test_enforcement_surfaces_are_operator_only` asserts `not is_allowed(p, spec)`
   for every guild across nine concrete enforcement paths.

Any future `.claude/guild_allowlists.yaml` change MUST update `_SPEC` in the same
PR. Deleting or weakening these tests requires a further LOCK amendment.

### A5 — Descriptive doctrine corrected

`MASTER_PLAN_v2.md:754` (the `Devs-Infra` row of the §4.1 sub-guild table) drops
`.github/*` and `.claude/hooks/*`, which are operator-only under §A1/§A2, and
records `infra/*` / `terraform/*` in their place. `scripts/promote.py` remains
Devs-Infra scope. The `MASTER_PLAN_v2.md` §6.3 LOCK-040 row is updated to record
amendments 002 and 003. Both edits are line-count-neutral.

### A6 — Bootstrap paradox: why the ratifying commit may write the surfaces it closes

The commit that makes `.github/**`, `.claude/**`, `CLAUDE.md` and
`optionsr_logs/decisions/**` operator-only necessarily writes three of those four
paths. This is not a violation, for three independent reasons:

1. **The rule binds guild Lead identities, not the operator.** The Sense-2 check
   runs only when `ACTIVE_GUILD` is set; a missing or unknown value is a hard
   fail, not a silent pass (`src/optionsr/agents/swarm/guild_check.py:137-148`).
   An operator session has no `ACTIVE_GUILD`.
2. **The hook is worktree-scoped and is not installed here.**
   `launcher._install_guild_hook` (`src/optionsr/agents/swarm/launcher.py:277-302`)
   sets `core.hooksPath` via `git config --worktree`, per Lead worktree only, and
   the module docstring states the hook "is never wired into the shared
   `.claude/settings.json`" (`guild_check.py:8-10`). In the worktree this
   amendment is authored from, both `git config --get core.hooksPath` and
   `git config --worktree --get core.hooksPath` exit 1 — no hook is installed.
3. **The §A1 charter rule binds `write_scope` in `quants/<id>/charter.yaml`.**
   The `operator` authority class is explicitly unrestricted (LOCK-040 §D4,
   `:94`; `scripts/lint_quant_charter.py:168-169`). This commit is
   operator-authored under the delegation recorded in the Status line.

From merge onward the rule is prospective: any later change to these four
surfaces must be operator-authored. A Lead needing one files a WorkOrder or a
LOCK-amendment request; it does not edit the enforcer.

### A7 — Known debt (NOT closed by this amendment)

- **K40.5** `tests/**` is allowed to all six guilds, so a Lead can still edit
  `tests/swarm/test_guild_check.py`, `tests/swarm/test_allowlists_match_claude_md.py`
  and `tests/hooks/test_guild_check.sh` — the enforcement tests themselves,
  including the new set-equality test. Verified unchanged by §A2. Narrowing this
  needs an operator ruling on whether guilds may maintain their own firewall
  tests.
- **K40.6** `.github/workflows/guild_hook.yml` runs only the guild-check *tests*
  (`:33`, `:36`); it never evaluates the PR's own changed paths against a guild
  allowlist. Guild scope is enforced solely by the worktree-scoped
  pre-commit/pre-push of §A6.2. A PR opened outside a Lead worktree is
  unconstrained by design.
- **K40.7** `scripts/lint_quant_write_scope.py` enforces a charter's declared
  `write_scope`; §A1 constrains what a charter may declare. Both together are
  sound only while `.github/workflows/quant_write_scope.yml:31` continues to skip
  non-`quant/<id>` branches — operator branches are exempt by design, which is
  the mechanism §A6 relies on.

### A8 — Sequencing (binding on the remediation tranche)

This amendment appends a plain `<sha256>  <basename>` line to
`optionsr_logs/decisions/lock_manifest.txt` and lands as an ordinary unsigned
commit touching `optionsr_logs/decisions/**`.

Audit R2 (`FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:152`) proposes (a) chaining the
manifest so each appended line hashes the previous state, **or** a CI job diffing
the manifest against its `origin/main` parent, and (b) requiring signed commits
for anything touching `optionsr_logs/decisions/**`. Either would invalidate this
record's format or its signature status if it landed first. Therefore:

> **This amendment MUST land BEFORE audit R2 is implemented.** If the operator
> reverses that order, this record's manifest line must be re-emitted in
> whatever chained format R2 defines, and its commit must be signed.

This PR is compatible with R2's *diff-based* option (append-only; no manifest
line is removed or re-pinned) and incompatible with its *chained-hash* option.

### A9 — Rollback

A single `git revert <commit>` restores all surfaces. If a full rollback is
wanted, this file and its manifest line must both be removed manually —
`lock_integrity.yml:45-49` fails on a manifest line whose file is absent, and
`:59-66` fails on a `LOCK-*.md` present but unmanifested.

---

## Notes

This amendment adds no threshold, no gate constant, and no research policy. It
touches no AFML parameter, no ship-rule constant, no broker path, and no
`models/registry.yaml`. It does not resume the research loop —
`optionsr_logs/research/KILL` is untouched and the loop stays hard-paused.

It **completes** LOCK-042 rather than relitigating it: §D10's sequencing omitted
the test that made §D7.3 unenforceable, and this closes that gap while adding to
LOCK-040 §D4 the least-privilege invariant that the Sense-2 surface never had.
