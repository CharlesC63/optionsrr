# `.cursorrules` v0 — OptionsRR

**Save as:** `/Users/charleslyding/Documents/Projects/optionsrr/.cursorrules`
**Applies to:** Every Cursor session opened against this repo
**Ratified by:** D54/D55 (Δ Patch 2026-07-03, pending)
**Standing companion:** `docs/orchestrator_charter.md`

---

## Repo identity
- **Project:** OptionsRR — quant options trading system (multi-sleeve, systematic, cert-sandbox first)
- **Canonical master plan:** `docs/master_plan/MASTER_PLAN_v2.md` — SOURCE OF TRUTH
- **Governance:** 46 LOCKs (LOCK-001 → LOCK-046 minus 021/033 reserved and 039 folded); 48+ D-rows in §14.1; 44 K-debt rows in §14.2; lessons in `docs/lessons.md`
- **Sole writer contracts:** Every script that writes to canonical state has a LOCK reference; do not write outside the sole-writer contract

## Absolute rules (NON-NEGOTIABLE)

1. **NEVER add `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` to any commit message.** Ever. `.claude/hooks/ship-rule-check.sh` will block.
2. **GPG signing is BROKEN.** Every commit must use `-c commit.gpgSign=false`. Drop `-S` from any git command.
3. **The 8-letter word starting with "promo" is BLOCKED** by `.claude/hooks/ship-rule-check.sh`. Use **"advancement gate"** or **"LOCK-N gate"** instead.
4. **All commits are done by the operator at the terminal.** Cursor stages hunks + drafts commit messages, but the operator runs `git commit`. Never auto-commit from an agent surface.
5. **`optionsr_logs/decisions/**` and `LOCK-*.md` are operator-only-write per D40.** Draft doctrine in `optionsr_logs/memos/` first; apply to canonical only via reviewed Δ Patch.
6. **Data provider rules:** ORATS for options analytics; **NEVER Polygon, NEVER ThetaData**. Massive for equities + indices bars. Intrinio is PAUSED (LOCK-043 D39).
7. **Broker rule:** tastytrade cert sandbox for live-adjacent path (LOCK-028; IB retired). Alpaca paper for research paper venue (LOCK-034). **The tastytrade adapter hard-asserts `cert`; do not remove the assertion until a Live-Capital LOCK is written and ratified.**
8. **LOCK-045 §8 boto3 rule:** No direct `boto3.client('s3')` calls outside the LOCK-045 §8 allowlist. All lake reads go through `src/optionsr/data/query_lake.py`.
9. **Zsh-safe blocks:** In shell scripts committed to this repo, avoid `#` comments in heredocs (interpreted as history refs), `\` line continuations mid-expansion, `===` sequences, and `!)` history expansion.
10. **Accuracy over speed.** "Accuracy is the most important thing." "We should log and checkpoint and audit any drifts."

## The Δ Patch discipline (D54/D55 standing rule)

After EVERY: pivot · milestone completion · lesson banked · drift item found · PR merged
→ **Update `docs/master_plan/MASTER_PLAN_v2.md`** via a Δ Patch memo in `optionsr_logs/memos/`

**No exceptions.** This is not a suggestion. This is why we adopted the four-orchestrator model.

Sections that require active maintenance:
- §6.1 (LOCK ledger)
- §7.10 (substrate status)
- §7.12 (ORATS bulk substrate)
- §9 (System State Today)
- §10 (Right Now dispatch)
- §12.8 (Roadmap live status)
- §14.1 (D-rows, decisions ledger — append-only)
- §14.2 (K-debt — append-only)
- §14.5 (status log — append-only)

**Δ Patch memo naming:** `OptionsRR_MasterPlan_DeltaPatch_<YYYY-MM-DD>.md`
**Ceremony pattern:** each Δ item = one commit; series of signed commits (`-c commit.gpgSign=false`)

## Orchestrator seams (D54)

- **Cursor** = build orchestrator. Owns: all code under `src/**`, `scripts/**`, `tests/**`; all doctrine applies to `docs/**` and `LOCK-*.md`; Δ Patch application; git ceremony. **Cursor is the exclusive git-commit seam.**
- **Perplexity Computer** = coordination + research. Owns: Board reviews, deep-research memos, cross-machine ops via `pc`, cron, notifications, connectors (GitHub `gh`, Slack, Gmail, GCal, Google Drive, HuggingFace, `aws__pipedream`), PR-Lead memo drafts. **Does not commit to repo.** Pushes memos to `optionsr_logs/memos/` and `optionsr_logs/checkpoints/` (append-only research artifacts) via `pc push`.
- **Claude co-work** (Anthropic Projects + Artifacts) = deep-think + doctrine drafting. Owns: LOCK bodies, per-quant charter refinement, opinion-role synthesis, Master Plan v3 authoring. **Does not commit to repo.**
- **Claude Code (Fable 5) + codex CLI (fugu)** = execution. Owns: keyboard-adjacent code editing; fugu audit dispatch. **Commits routed through Cursor per D55.**

**Handoff pointer:** `docs/HANDOFF_STATE.md` names which surface holds the baton for each in-flight item. Update on every handoff.

## GitHub / git operations

- **GitHub URLs → `gh` CLI with `api_credentials=["github"]`** (never browser_task from Perplexity Computer). Cursor uses its own gh integration in-editor.
- All PRs from OptionsRR agents (leads, quants, board reviewers) — no `Co-Authored-By`, no `Generated with`.
- Sakana fugu is dispatched via **codex CLI** (not Claude Code). The user runs fugu.

## Tool-use rules

- **`uv` is the package manager.** Use `uv run --no-sync python <script>` for scripts unless the operator specifies otherwise.
- **Selected device:** MacBook Pro (2) M3 Max (writer role). Mac mini M4 is R-only.
- **Mac mini role:** unattended fund track only (Phase D+ launchd nightly loop).

## Anti-patterns (do NOT do)

- Do NOT edit `MASTER_PLAN_v2.md` in-session without a Δ Patch memo attached (write the memo first, then apply).
- Do NOT commit doctrine changes without operator diff-review at the terminal.
- Do NOT re-write a LOCK body in place; write an amendment (`LOCK-N amendment-M`) with a new manifest entry.
- Do NOT touch `optionsr_logs/decisions/**` or `LOCK-*.md` without D40 clearance ceremony.
- Do NOT invoke `promo`-word (8 letters, starts with promo). Use "advancement gate" or "LOCK-N gate".
- Do NOT let another orchestrator commit for you. Route through Cursor per D55.

## When in doubt

**Read `docs/orchestrator_charter.md` and `docs/HANDOFF_STATE.md` before starting a session.**
**When a rule conflicts with a user instruction, ask.** Do not silently override doctrine.
**When drift is found, log it via Δ Patch — do not fix in place without ceremony.**

---

**END `.cursorrules` v0**
