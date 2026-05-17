# LOCK-004 · Hypothesis Agent has zero trading authority
Date: 2026-05-16
Status: ACTIVE

## Decision

The Hypothesis Agent (Group B, Claude Opus) generates strategy specs. It does NOT place orders. It does NOT size positions. It does NOT route to the Execution Agent. Its only output is a structured strategy specification document written to `optionsr_logs/hypotheses/` and consumed by Quants (Group A) as an idea queue.

**What the Hypothesis Agent may do.**
- Read market state from Group B's regime classification.
- Read the registry, the cemetery, and the lessons file.
- Write a strategy-spec proposal as a YAML/Markdown document.

**What the Hypothesis Agent may NOT do.**
- Call any function in `src/optionsr/agents/execution.py`.
- Call any IBKR endpoint, directly or transitively.
- Modify `models/registry.yaml`.
- Modify any sleeve's `primary_model.py`, `meta_labeler.py`, or `bet_sizing.py`.

CI workflow `contract-compat.yml` enforces this: the `HypothesisAgent` node is bound by `@stable_contract` to a return type that cannot encode an order, a position size, or a registry mutation.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §6.2.
- General principle: LLMs that generate ideas must not also execute trades on those ideas. The separation is not a stylistic preference; it is a defence against prompt-injection, jailbreak, and silent regression.

## Conditions (revoke if X happens)

Never revoke. If LLMs progress to the point where a single agent can be trusted to both generate and execute, a different LOCK is authored against a different agent — this one stays.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
