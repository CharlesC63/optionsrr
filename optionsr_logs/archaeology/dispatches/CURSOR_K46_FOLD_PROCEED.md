# CURSOR — K46 FOLD PROCEED

**Anchor:** `main @ f5443da944ebe864454a52952dea7f68907aab2c`. Verify with `git rev-parse HEAD` before starting. If HEAD differs, STOP and report.

**Doctrine:**
- D55: Cursor is the sole commit seam. Computer never commits.
- D40: `optionsr_logs/decisions/**` is operator-only-write; this task does NOT touch decisions/.
- `git -c commit.gpgSign=false commit -m "..."` — GPG is broken; `-c` BEFORE the subcommand.
- No `Co-Authored-By: Claude`. No `🤖 Generated with Claude Code`.
- S1: every claim you cite in the commit body uses `path:line` from `grep -Hn`.

## Task

Fold K46 (four-probe path verification protocol) into `CLAUDE.md` per the M13 FUGU R2 delta patch closure condition. This clears doctrine debt #1 from the 2026-07-08 Fugu stale-artifact audit and closes the KEEP block on `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md`.

## Step 1 — insert §Verification protocol into CLAUDE.md

Insert the block below into `CLAUDE.md` **after line 40** (the `mypy --strict` bullet, last item under `## Hard rules (do not relitigate)`) and **before line 42** (`## Authority & write_scope`).

```markdown
## Verification protocol (K46 / D48 — four-probe)

Before declaring any repo path, file, or symbol absent — in a fugu claim,
expert claim, or self-generated audit — the agent MUST run **all four probes**
and confirm all four return empty. One narrow negative is not sufficient.

1. **Exact path** as cited: `ls -la <exact-path>`
2. **Broad basename** search: `find . -name <basename> -not -path './.git/*'`
3. **Broad parent-dir** search: `find . -name <parent-dir> -type d -not -path './.git/*'`
4. **Symbol grep**: `grep -RHn "<exported-symbol>" src/ tests/ scripts/ docs/`

Only when all four return empty may a path be declared absent.

**Conflict-resolution rule.** When the agent and fugu (or an expert) disagree
on a repo fact, fugu is presumed correct until the four-probe negative is
complete. The agent does not publish a contradicting verdict on a single
negative probe.

**Auto-invalidation rule.** If any agent-vs-fugu (or agent-vs-expert)
disagreement is later revised after four-probe verification, the Lead prompt
(or checkpoint, or audit) drafted on the original verdict is automatically
invalidated and must be redrafted. No partial patches.

**Positive-claim companion.** This is the negative-claim counterpart to the
S1 rule: every *positive* file/line claim requires a `grep -Hn` citation.
Every *negative* absence claim requires all four probes above.

**Origin.** D48 (2026-06-26 M1.3 R1 invalidation) + K46 (Charter v2). Closes
K46 by inscribing here per M13 FUGU R2 delta patch, `optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md:25`.
```

## Step 2 — verify placement

Confirm the block sits between the `mypy --strict` bullet and the `## Authority & write_scope` header. Run:

```bash
grep -Hn "^## " CLAUDE.md
```

Expected order:
```
CLAUDE.md:1:# OptionsRR — Session Start Brief (Charter v2, LOCK-034)
CLAUDE.md:21:## Hard rules (do not relitigate)
CLAUDE.md:<new>:## Verification protocol (K46 / D48 — four-probe)
CLAUDE.md:<shifted>:## Authority & write_scope
CLAUDE.md:<shifted>:## Guild allow/deny
CLAUDE.md:<shifted>:## Carry-forward (preserved)
CLAUDE.md:<shifted>:## Retired by Charter v2 (LOCK-034)
CLAUDE.md:<shifted>:## Session checkpoint protocol
```

## Step 3 — commit

```bash
git add CLAUDE.md
git -c commit.gpgSign=false commit -m "doc(CLAUDE): fold K46 four-probe verification protocol

Closes K46 (Charter v2 K-debt entry) by inscribing the four-probe path
verification protocol into CLAUDE.md §Verification protocol. Origin:
D48 M1.3 R1 invalidation (2026-06-26) — fugu claimed a regime card
absent based on one narrow negative probe; operator caught the error;
Lead prompt PR-REGIME-001 R1 was invalidated.

Rules inscribed:
- Four probes required before any absence declaration
- Fugu presumed correct until four-probe negative is complete
- Auto-invalidation of any artifact drafted on a later-revised verdict

Companion to the S1 positive-claim rule (grep -Hn citation).

Ref: optionsr_logs/memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md:25
Ref: docs/master_plan/MASTER_PLAN_v2.md (Charter v2 K-debt ledger)
Anchor: f5443da944ebe864454a52952dea7f68907aab2c"
```

## Step 4 — push and report

```bash
git push origin main
git rev-parse HEAD
```

Report the new HEAD sha and the shifted line numbers of the six `## ` headers in `CLAUDE.md`.

## Success criteria

- `CLAUDE.md` contains the `## Verification protocol (K46 / D48 — four-probe)` section between "Hard rules" and "Authority & write_scope"
- `git log -1 --format=%s` returns `doc(CLAUDE): fold K46 four-probe verification protocol`
- `git log -1 --format=%b | grep -c "Co-Authored-By\|🤖"` returns `0`
- Repo pushed to `origin/main`
- Doctrine debt #1 from 2026-07-08 audit is closed; `OptionsRR_MasterPlan_DeltaPatch_2026-06-26_M13_FUGU_R2.md` is now safe to archive in the batch cleanup

## After completion

Report back to Computer with:
1. New HEAD sha
2. Output of `grep -Hn "^## " CLAUDE.md`
3. Confirmation that K46 fold-or-reject is closed

Computer will then proceed with completing Fugu's §5.7 handoff-prompt enumeration and drafting the D49–D53 corrected Δ20 authoring prompt.

END OF PROCEED — ACK with `proceed`
