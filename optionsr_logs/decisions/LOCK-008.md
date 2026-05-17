# LOCK-008 · Indicator-Discovery Swarm protocol; promotion rate-limited to 5 new indicators/week
Date: 2026-05-16
Status: ACTIVE

## Decision

When Charles invokes the Indicator-Discovery Swarm (verbally "run the indicator-discovery swarm" or `/indicator-swarm` in Claude Code), the following protocol runs in order:

1. **Coordinator (Sonnet, main thread)** opens `docs/indicators/discovery_inbox.md`, lists existing pending candidates, accepts N new ideas from the prompt.
2. **Researcher Quants (Opus, parallel, read-only)** — one subagent per candidate. Each produces `docs/indicators/proposals/<indicator_name>.md` containing: literature search (≥3 sources from SSRN / arXiv q-fin / canonical AFML-Bouchaud-Hasbrouck), mathematical specification, economic rationale, failure-mode list. **No code yet.**
3. **Skeptic LLM (Opus, single subagent)** — reviews all proposals together. Produces `docs/indicators/skeptic_report.md` with PASS / REVISE / REJECT per proposal.
4. **Implementation** — for each PASSed proposal, a Quants Guild Lead with sub-agent implements `src/optionsr/indicators/<name>.py` plus `tests/indicators/test_<name>.py` (19-test pattern) plus `feature_registry/cards/<sub_part>.yaml` per sub-part. PR titled `feat(indicator): add <name>`. CI gates: tests green, ruff green, mypy on contracts green, registry-lint green.
5. **Importance check** — once merged, the Quant owning the target sleeve runs MDA + SFI on a single CPCV fold using the existing meta-labeler enriched with the new sub-parts. Result logged in `optionsr_logs/indicator_eval/<indicator>.md`. The indicator does NOT need to clear the ship rule by itself — only non-redundant and non-leaky.
6. **Production status** — the indicator becomes `production_strategies: [<sleeve_id>]` for each sleeve whose ship-rule-passing PR uses it. The registry tracks this automatically via `scripts/promote.py`.

**Rate limit.** No more than **5 new indicators promoted to the candidate pool per ISO-week** (Monday 00:00 UTC to Sunday 23:59:59 UTC). The discovery swarm itself may run as often as Charles wants — what is rate-limited is the merge of `feat(indicator): add …` PRs into `main`. Every promoted indicator inflates trial count N for DSR; the limit is the project's defence against silent over-fitting via feature proliferation.

**Immediate disqualifiers** (intake-time rejection, no Opus dispatched):
- Uses future bars (any reference to t+k with k≥0 against labelled bar t).
- Uses survivorship-biased data (e.g., current-S&P-500 historical universe).
- Mathematically identical to an existing sub-part up to a constant or monotonic transform.
- Cannot be implemented in pure pandas / numpy (or with a single bounded numerical optimisation per row).
- Computation depends on data not in the OptionsRR data lake.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §4 (Indicator Research), §8.
- The protocol mirrors the spec/skeptic/implementer pattern used successfully in OptionsR's `experiments/sleeve_a/`, with two upgrades: parallel Researcher subagents replace the prior sequential design, and the 5/week rate limit replaces an earlier ad-hoc cap.

## Conditions (revoke if X happens)

Revoke only if the Indicator-Discovery Swarm is replaced wholesale (e.g., by an automated symbolic-regression pipeline that does not use LLM subagents). The rate limit, the immediate disqualifiers, and the "non-redundant and non-leaky" promotion bar must survive any successor protocol.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
