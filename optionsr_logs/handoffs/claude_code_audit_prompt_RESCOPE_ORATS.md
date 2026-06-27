# Claude Code audit prompt — OptionsRR M0→M4 ORATS-from-M1 rescope

**Mode:** READ-ONLY audit. Return findings only. Do not modify any files. Do not commit anything. Do not run subagents. Do not execute scripts. Do not write to S3. Do not touch `optionsr_logs/`.

You are auditing a build campaign for the OptionsRR autonomous-trading repo. The repo lives at `~/Documents/Projects/optionsrr/`. Operator has committed to buying ORATS EOD historical bulk data, and the campaign rescope pulls ORATS forward from a future M5 stage into M1.

Five expert agents (Quant Architect, Data Engineer, Risk+Governance, Options Domain, Execution Skeptic) have each audited the rescope twice. Your job is an independent code-grounded second opinion. You have advantages the other auditors didn't: deep repo familiarity (you've been the primary code agent on most of this repo), direct CI/test execution context, and pattern-recognition across previous campaign pivots in this same repo.

## Files to read (in this order)

1. `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/decisions/` — full ledger. Focus on LOCK-040, LOCK-040 am-1, LOCK-042, LOCK-043, LOCK-043 am-1, and the most recent D-numbered decisions. Pay special attention to what was committed vs what was drafted-but-never-committed.
2. The campaign artifacts (workspace files — you may not have direct access to `/home/user/workspace/`; if not, ask the operator to paste them, or note in your audit that you audited without them):
   - `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md` (rescope addendum)
   - `OptionsRR_BuildCampaign_M0_M4_MassiveOnly.md` (original equity-only memo)
   - `expert_audit_v2_quant_architect.md` / `expert_audit_v2_data_engineer.md` / `expert_audit_v2_risk_governance.md` / `expert_audit_v2_options_domain.md` / `expert_audit_v2_execution_skeptic.md`
   - `expert_audit_v2_synthesis.md`
3. Repo state in detail:
   - `git log --oneline -100` (recent history pattern)
   - `git status` (any uncommitted state)
   - `scripts/backfill_massive.py` and any `scripts/backfill_massive*` siblings
   - `scripts/compute_regime_state.py`
   - All `scripts/backfill_intrinio_*.py` files
   - `src/optionsr/data/massive*.py`
   - `src/optionsr/orats/` (if it exists)
   - `src/optionsr/ladder/` or wherever L1–L6 live (probably `src/optionsr/intent/`, `sizing/`, `risk/`, `broker/`, `schema/`, `monitor/` — find the actual layout)
   - `src/optionsr/indicators/` (the shared indicator library boundary referenced as §4 condition 1)
   - `agents/regime/state.json` if it exists, and the schema/contract location
   - `config/` (vendor configs, manifests)
   - `tests/` (existing test coverage as it stands today on `main`)
   - `.github/workflows/` (the 4 pre-existing CI failures)
   - `.claude/hooks/` (ship-rule-check.sh, any other enforcement)

## What you are looking for

Same eight categories as Fugu's parallel audit. You and Fugu are deliberately given the same prompt structure to surface where you converge and where you diverge. Don't try to match Fugu's likely findings — your code-grounded read is what's wanted.

### A. Repo reality vs memo claims
Ground-truth every concrete repo claim in the memo and v2 synthesis. Quote actual code where it disagrees with the memo. Particularly:
- Script-identity ambiguity (`backfill_massive.py` vs `backfill_massive_lake.py`) — confirm or deny
- `compute_regime_state.py` Intrinio-gate startup abort — quote the gate code if it exists; quote the actual import/load logic
- 7 Intrinio backfill scripts — are they dead stubs forwarding into never-built `optionsr.intrinio.*`, or do they have working logic? Pick 2-3 and read them
- 4 pre-existing CI failures — confirm each is still failing on `ba6e973`; identify any failure mode the auditors got wrong
- Any pre-existing ORATS code (the auditors implicitly assume none exists)
- Existing options-related code in L1–L6 — is L1 already partly drafted? L4? What state are they in?
- The ~100 untracked files claim — accurate count + rough breakdown by type

### B. Doctrine grounding
Read LOCK-042 verbatim. Quote any text that resembles an advancement-gate carve-out. If it's genuinely absent, that confirms the Risk+Gov RED finding; if it's implicitly present in different language, quote it.

Read LOCK-040 am-1's research_governance section. Quote the lines that establish quants self-generate and operator does not pick. Does it establish single-quant-sequential or multi-quant-concurrent semantics?

Read D32 + D33 verbatim. Do the auditors' descriptions match?

Read LOCK-043 + am-1. The campaign claims they are "paused, not retracted" with operative substrate clauses superseded by LOCK-044. Quote the operative substrate clauses. Identify any clause the v2 synthesis didn't address.

### C. Indicator library boundary reality
The §4 forward-compat conditions assume `optionsr.indicators.*` is a clean substrate boundary. Read it. Is it actually a clean boundary today, or do L1–L6 (whatever exists) import directly from `optionsr.ingest.massive` / `optionsr.ingest.intrinio` / etc?

If the boundary is leaky on `main`, that's a finding — the rescope assumes a boundary that doesn't yet exist.

### D. The 7 new RED-or-near-RED items
For each item in v2 synthesis's "new RED-or-near-RED" section, do a code-grounded plausibility + adequacy review. Same as Fugu, but with code citations where possible.

### E. Things you'd flag from repo pattern recognition
You've seen this repo through several pivots. What patterns does this rescope share with previous pivots that didn't survive? Where in the past has the team:
- Drafted Lead prompts that re-aimed correctly but missed a transitive substrate dependency?
- Promised "no new code, just a top-up run" PRs that turned into 200+ line diffs?
- Ratified a LOCK with embedded K-debt that then sat for months without resolution?

Be specific about previous PRs/LOCKs/decisions if you remember them.

### F. Calendar reality
Execution Skeptic estimated 39–64 days. From your historical view of repo velocity (how long did Wave α take? PR #168/169/170? PR #171?), what's your honest day estimate? Where's the biggest underestimate?

### G. CI + tooling enforcement
- Are the 4 pre-existing CI failures actually all on `main` at `ba6e973`? Run `git log --oneline -- .github/workflows/` to see if any were introduced recently.
- Does `.claude/hooks/ship-rule-check.sh` actually block the 8-letter "promo…" word in commits, or is it documentation-only?
- Are there CODEOWNERS rules on `optionsr_logs/decisions/`?
- Is there branch protection enforcing the operator-only write scope?

### H. Single-sentence-per-section honest verdict
For each of the eight categories above, return one sentence with your honest read.

## Output format

Write your audit to `~/Documents/Projects/optionsrr/claude_code_audit_RESCOPE_ORATS.md` (workspace artifact — operator commits to `optionsr_logs/decisions/` if they want it tracked).

Structure:
1. **Repo reality** (Category A — quote code)
2. **Doctrine grounding** (Category B — quote LOCKs)
3. **Indicator library boundary** (Category C — quote imports)
4. **Per-item RED review** (Category D — table format, 7 rows)
5. **Pattern recognition** (Category E — your unique angle)
6. **Calendar reality** (Category F — your day estimate)
7. **CI + tooling enforcement** (Category G)
8. **Honest verdict** (one sentence per category, plus one overall verdict: GREEN / YELLOW / RED with specific delta from v2 synthesis)

End with:
- **"Top 3 things the v2 synthesis got wrong (if any)"**
- **"Top 3 things the v2 synthesis got right that aren't obvious from outside the repo"**
- **"Top 3 things both Fugu's audit and the v2 synthesis are likely to miss"** (your call — what does the in-repo agent see that no outside auditor would?)

Be blunt. Don't pattern-match to the expert audits — if you disagree, say so with code. If the rescope is fundamentally sound, say so. If the campaign is overcomplicated and a simpler path exists, say so.

Do not modify any files. Do not commit anything. Read-only audit.
