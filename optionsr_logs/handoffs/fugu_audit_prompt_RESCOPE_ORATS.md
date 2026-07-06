# Fugu audit prompt — OptionsRR M0→M4 ORATS-from-M1 rescope

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Mode:** READ-ONLY audit. Return findings only. Do not modify any files. Do not commit anything. Do not run subagents. Do not execute scripts. Do not write to S3 or to `optionsr_logs/`.

You are auditing a build campaign for the OptionsRR autonomous-trading repo. Operator has committed to buying ORATS EOD historical bulk data. The campaign rescope pulls ORATS forward from a future M5 stage into M1 (substrate alive end-to-end). Five expert agents (Quant Architect, Data Engineer, Risk+Governance, Options Domain, Execution Skeptic) have each audited the rescope twice. Your job is to provide an independent second opinion grounded in:
- The actual repo state on disk (`~/Documents/Projects/optionsrr` — you have direct read access)
- Your Intrinio MCP coverage knowledge (background only — Intrinio is HALTED, not in scope, but you may use the MCP to sanity-check claims about Intrinio limitations)
- Your understanding of options-domain reality

## Files to read (in this order)

1. `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/decisions/` — every committed LOCK and decision file; focus on LOCK-040 + LOCK-040 am-1 + LOCK-042 + LOCK-043 + LOCK-043 am-1 + the latest D-numbered decisions
2. The rescope addendum: `/Users/charleslyding/Documents/Projects/optionsrr/<wherever it lives — likely workspace-side only>` — if not in repo, read it from the operator's workspace at `/home/user/workspace/OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md` if you have access; otherwise note that the rescope memo is workspace-only
3. The original equity-only memo: `OptionsRR_BuildCampaign_M0_M4_MassiveOnly.md` (workspace)
4. The five v2 expert audits: `expert_audit_v2_quant_architect.md` / `expert_audit_v2_data_engineer.md` / `expert_audit_v2_risk_governance.md` / `expert_audit_v2_options_domain.md` / `expert_audit_v2_execution_skeptic.md`
5. The v2 synthesis: `expert_audit_v2_synthesis.md`
6. Repo files on disk relevant to the campaign:
   - `scripts/backfill_massive.py`
   - `scripts/backfill_massive_lake.py` if it exists (the script-identity ambiguity question)
   - `scripts/compute_regime_state.py` (the Intrinio-gate startup abort question)
   - `config/massive_bars_lake.yaml`
   - `src/optionsr/data/massive*.py`
   - Any existing `scripts/backfill_intrinio_*.py` files (parked stubs)
   - `src/optionsr/ladder/` or wherever L1–L6 currently lives
   - `agents/regime/` (the state.json contract location)
   - `.github/workflows/` (the 4 pre-existing CI failures — `pytest`, `lock_integrity`, `universe_lock`, `guild_hook`)
   - Anything under `src/optionsr/orats/` if it exists
7. `git log --oneline -50` and the current state of `main` (HEAD should be `ba6e973`)

## What you are looking for

Eight categories. For each, return findings only — what's right, what's wrong, what's missing, what's ambiguous.

### A. Repo reality vs memo claims
The memo and the v2 synthesis make many claims about what exists, what's parked, what's dormant, what's blocked. Ground-truth each:
- Does `scripts/backfill_massive.py` exist and is it sole-writer to `s3://optionsrr-massive-bars-569016464204`?
- Is there a `backfill_massive_lake.py` that introduces script-identity ambiguity (Data Eng Q1)?
- Does `compute_regime_state.py` actually have a hardcoded Intrinio-gate startup abort referencing `indicator_correction_yang_zhang_volatility_v1_intrinio_repin.md`? Quote the gate if it exists.
- Are the 7 Intrinio backfill scripts dead stubs (forwarding into a never-built library), or do they have working logic that should be preserved?
- What's the actual CI status on `main` at `ba6e973` — confirm the 4 failures (`pytest`, `lock_integrity`, `universe_lock`, `guild_hook`) and find any the auditors missed.
- Does any ORATS code already exist in the repo (`src/optionsr/orats/`, partial backfill scripts, normalization helpers)? If yes, what state is it in?
- How many untracked files are actually in the repo? (PR-CLEAN-002 claims ~100)

### B. Doctrine grounding
The auditors flagged the LOCK-042 advancement-gate carve-out as ungrounded. Read LOCK-042 verbatim. Does it contain any gate provisions, even by implication? Quote what's there.

Read LOCK-040 am-1's research_governance section. Does it specify single-quant-sequential or multi-quant-concurrent advancement-gate submission semantics? Quote the relevant lines.

Read D32 and D33 verbatim. Are the auditors' descriptions accurate? Any nuance missed?

### C. ORATS substrate reality check
You have Intrinio MCP. You do NOT have ORATS MCP — but you can sanity-check:
- Is the auditors' claim that ORATS reaches back to ~2007 plausible relative to known options-data-vendor industry norms?
- Is the cores-vs-summaries 100× unit-scaling claim consistent with what's in `~/Documents/Projects/optionsrr/skills/orats-api/` or wherever the ORATS skill lives?
- Are the auditors' claims about `iv30d`, `exErnIv30d`, `orFcst20d`, `wksNextErn`, `mktWidthVol30`, `contango` ORATS-field consistent with the skill documentation?
- Read whatever ORATS skill/docs exist in the repo and flag any auditor claim that doesn't match.

### D. The new RED-or-near-RED items (v2 synthesis lists 7)
For each of the 7 items in `expert_audit_v2_synthesis.md`'s "new RED-or-near-RED items" section, rate:
- Plausibility (does the risk exist as described?)
- Mitigation adequacy (does the proposed fix actually address it?)
- Anything the auditors missed

The 7 items: (1) ORATS unit scaling, (2) L3 stale Greeks at veto, (3) earnings contamination of Q-A signal, (4) L4 options scaffold on first-ever ORATS code, (5) LOCK-044 scope overreach, (6) expiry-calendar missing from D32, (7) 3 v1 blockers still open.

### E. Things the experts may have missed
You have the unique advantage of seeing the actual repo. What's on disk that the auditors did not address? Look for:
- Pre-existing options-related code in any of L1–L6 that contradicts memo assumptions
- Existing test fixtures that the campaign would invalidate
- AWS resources (S3 buckets, Lambdas, Secrets Manager entries) referenced by parked code that the campaign doesn't account for
- `.claude/hooks/` rules that conflict with planned operator-only write scopes
- Existing `ship-rule-check.sh` patterns the planned Lead prompts might trip
- Dead imports, dead branches, dead config keys that the campaign should clean up but doesn't mention
- Any `__init__.py` exports that lock in old Intrinio interfaces
- Any in-flight uncommitted changes that the campaign assumes don't exist

### F. Calendar reality
Execution Skeptic estimated 39–64 calendar days. Given the actual code shape on disk:
- Does PR-MASSIVE-TOPUP-001 actually take "a top-up run with no new code," or is the existing `backfill_massive.py` more broken than the memo assumes?
- Does PR-REGIME-001 require more refactoring than the Intrinio-gate removal + input re-point implies?
- Where on disk is the biggest hidden-iceberg PR?

### G. Operator-only write scope reality
`optionsr_logs/decisions/**` is operator-only. Does the actual repo enforce this (pre-commit hook? CODEOWNERS? branch protection?), or is it doctrine-only with no enforcement? If the latter, that's a finding.

### H. Single-sentence-per-section honest verdict
For each of the eight categories above, return one sentence that gives the operator a clean read of where things actually stand.

## Output format

Write your audit to `/Users/charleslyding/Documents/Projects/optionsrr/fugu_audit_RESCOPE_ORATS.md` (workspace artifact — operator will commit it to `optionsr_logs/decisions/` themselves if they want it tracked).

Structure:
1. **Repo reality** (Category A findings)
2. **Doctrine grounding** (Category B findings, with quoted text from LOCKs)
3. **ORATS substrate** (Category C — what your skill knowledge corroborates and what it doesn't)
4. **Per-item RED review** (Category D — table format, 7 rows)
5. **Things the experts missed** (Category E — bulleted)
6. **Calendar reality** (Category F — your own day estimate vs Execution Skeptic's)
7. **Operator-write enforcement** (Category G)
8. **Honest verdict** (one sentence per category, plus one overall verdict: GREEN / YELLOW / RED with specific delta from v2 synthesis)

End with **"Top 3 things the v2 synthesis got wrong (if any)"** and **"Top 3 things the v2 synthesis got right that aren't obvious."**

Be blunt. Operator wants a real second opinion, not a rubber stamp. If the rescope is fundamentally sound, say so. If the auditors are pattern-matching to each other rather than to the repo, say so.

Do not modify any files. Do not commit anything. Read-only audit.
