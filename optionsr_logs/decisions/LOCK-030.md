# LOCK-030 — Autonomous research loop (self-promote to paper; live capital human-gated)

**Date:** 2026-06-08
**Lock ID:** LOCK-030
**Status:** ACTIVE
**Scope:** `src/optionsr/agents/research/**` (the loop orchestrator, the injectable
Hypothesis + Board agents, the deterministic gate routing, the standing controls),
`scripts/research/**` (the disabled scheduler + one-cycle entry), `scripts/promote.py`
(loop-initiated promotion ceiling), `scripts/secret_scan.py` (`sk-ant-` pattern), and an
amendment of manual §16 for the **paper tier only**.
**Tagline (commit):** LOCK-023 charter amendment per decision record
**Authority:** operator-authorized 2026-06-08 — full-autonomy election ("make this full
autonomous ... from research to validate and paper trade ... as long as Opus signs it off
... only paper trading") + the autonomy-boundary confirmation "self-promote-to-paper, live
capital human-gated."
**Numbering note:** this autonomy LOCK is **LOCK-030**; **LOCK-029 is RESERVED for the
future live-risk charter** and is intentionally left unused here. The mechanically-next-free
number on `main` is 029 (head is LOCK-028, taken by PR-2), but 029 is already referenced as
the live-risk charter by LOCK-028, `docs/architecture/broker.md`, and
`AUTONOMOUS_FOUNDATION_ROADMAP.md`, so this record takes 030 and the gap at 029 is
deliberate. Named bare `LOCK-030.md` (consistent with LOCK-028) so the `contract-compat.yml`
LOCK-pairing `sed` resolves `030` if a future change touches `contracts.py`.

---

## Decision

### D1 — Bounded full autonomy, paper only

The research loop (`src/optionsr/agents/research/loop.py`) autonomously, with **no per-cycle
human action**: (1) drafts a hypothesis from the `EDGE_RESEARCH_CHARTER` backlog; (2) checks
the cemetery; (3) commits the prereg FIRST; (4) runs the campaign on the existing engines;
(5) evaluates the four-metric advancement gate; (6) increments the trial manifest;
(7) cemetery-writes failures; (8) on a gate-clearing survivor, obtains a **unanimous
three-Opus Board sign-off** and **self-promotes the sleeve to `current_paper`**; then
(9) self-launches the next campaign. Advancing to `current_live` (real capital) is
**PROHIBITED to the loop** — it stays human-gated behind a future live-risk LOCK + human
Opus signatures + operator merge. **There is no live-order path in this PR.**

### D2 — §16 amendment (PAPER TIER ONLY)

Manual §16 ("the single most important commitment") requires *three Opus signatures
(Auditor + Tester + Risk Reviewer)* before a signal enters paper, and §6.3 defines those
three as Opus reviewers. **This LOCK amends §16 for the `current_paper` tier ONLY** so those
three signatures MAY be produced **autonomously by the loop's Board agents** (machine
sign-off) instead of a human-initiated, operator-merged promotion PR. **Unchanged:** the
three-Opus-signature requirement itself (**all three must PASS — unanimity, per §6.3**); the
deterministic four-metric advancement gate as the binding pass/fail; and the immutable,
hash-logged signed record. **Amended:** who triggers the sign-off (the loop) and the absence
of a per-cycle human merge — for paper only.

The signed record is an append-only, hash-logged **auto-promotion record** at
`optionsr_logs/auto_promotions/AUTO-PROMO-<correlation_id>.md`, carrying the three agent
verdicts + their independent report URIs + the four-metric gate result + the campaign
`correlation_id`.

**This amendment does NOT extend to `current_live`.** Live keeps human Opus signatures +
operator merge + a future live-risk LOCK. Formal human `LOCK-NN.md` files remain the
governance instrument and the only path to live.

### D3 — The deterministic gate is binding; the Board is veto-only

The binding pass/fail is the deterministic recompute + the four-metric advancement gate via
`lib/afml/gates.py` ONLY (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0), with the
minBTL/UNDERPOWERED guard, the mandatory disjoint-OOS confirmation window (#113 lesson), and
BH-FDR across the campaign's cells. **No module hand-rolls a gate literal** (LOCK-027 §7).
The three LLM Board agents may **BLOCK (veto)** but can **NEVER** turn a deterministic FAIL
into a pass. Any CONCERNS/FAIL from any Board agent → no promotion.

### D4 — The standing controls ARE the safety boundary

With no per-cycle human checkpoint, the standing controls are the operative safety boundary
— hard requirements, hermetically tested, present before the scheduler is ever armed:
- a **global enable flag** (the scheduler ships DISABLED / dry-run; the loop never self-arms
  — arming is a separate, explicit operator action);
- a **kill file** the loop checks at the top of every cycle (present → halt immediately,
  mid-cycle);
- a **per-period promotion cap** (loop halts when the cap is hit, awaiting operator review);
- **halt-on-anomaly** (metric/data/registry drift, a Board-agent error, or repeated dissent
  → freeze + alert).

### D5 — Preconditions the loop refuses to start without

PR-3 green-light gate present; cemetery present; **regime conditioning OFF unless the regime
verdict is GREEN** (re-earned post-#120) — otherwise the loop runs regime-agnostic.

### D6 — Agent auth (LLM agents only)

The LLM agents (the Hypothesis agent + the three Board reviewers) call Claude headless on a
scheduler, where Max OAuth does not apply, so they authenticate via `ANTHROPIC_API_KEY`
resolved from `~/.optionsrr/.env` **ONLY** — same hygiene as `MASSIVE_API_KEY` /
`UW_API_KEY` (env/dotfile, never hardcoded, fail-loud if absent). **Never committed**; the
`sk-ant-` pattern is added to `scripts/secret_scan.py` so CI catches an accidental commit.
The deterministic pipeline (campaign, four-metric gate, Tester recompute) makes **no LLM
calls** and needs no key. The `anthropic` SDK is lazy-imported (the loop core and all
hermetic tests are SDK-free); it is httpx-compatible with the pinned data stack
(`anthropic` requires `httpx<1,>=0.25.0`), but it is kept out of the resolved dependency set
in this PR and installed in the scheduler/execution environment only.

### D7 — Live paper execution deferred

Actual paper *execution* (forward quote capture / paper orders) depends on the broker
(PR-2 / LOCK-028, now merged) and remains a separate, operator-armed follow-up. This PR
ships the research → gate → Board → self-promote-to-`current_paper` machinery with the
scheduler DISABLED.

## Why

The operator elected full autonomy for the paper tier, conditioned on Opus sign-off, with
live capital human-gated. This reconciles (not bypasses) manual §16: the three required Opus
signatures are produced by the loop's Board agents for paper only, while the deterministic
gate remains the binding check and live stays fully human-gated. The build that *creates*
the loop is operator-merged (same as #116–#122); the loop self-promotes at runtime only
after the scheduler is explicitly armed.

## Public API (new + changed)

```python
# scripts/promote.py — loop-initiated promotion ceiling (new)
class LoopLivePromotionRejected(RuntimeError): ...   # raised when initiated_by=="research_loop" and slot=="current_live"
def promote(..., initiated_by: str | None = None) -> None   # records promoted_by; rejects loop-initiated current_live

# src/optionsr/agents/research/ (new package, injectable seams)
class HypothesisAgent(Protocol): def propose(self, ...) -> Hypothesis | None: ...   # mechanism required, else None
class BoardReviewer(Protocol):   def review(self, *, role: str, context: str) -> BoardVerdict: ...
class CampaignRunner(Protocol):  def run(self, hypothesis: Hypothesis) -> CampaignResult: ...
def run_cycle(...) -> CycleOutcome   # one full cycle; deterministic gate is binding
```

## Manifest re-pins (governance)

- This record, `LOCK-030.md`, is appended to `optionsr_logs/decisions/lock_manifest.txt`
  (sha256, two-space, sha256sum-style) per `lock_integrity.yml`.
- `scripts/promote.py` and `scripts/secret_scan.py` are not hash-pinned, so editing them
  requires no manifest re-pin.

## Cross-references

- Amends manual §16 (paper tier only); §6.3 (the three Board reviewers) unchanged.
- LOCK-027 — `lib/afml/gates.py` single-source gate + §7 no-hand-rolled-literals tripwire.
- LOCK-028 — broker (tastytrade); the loop never touches the live-order path.
- `optionsr_logs/policies/OBSERVABILITY_POLICY.md` — every loop action is durably logged.
- `docs/zero_dte/EDGE_RESEARCH_CHARTER.md` — the 12-edge backlog + mechanism-statement rule.
- `optionsr_logs/handoffs/PR-Autonomous-Research-Loop_Lead_prompt.md` — the build spec.

## Conditions (revoke / amend if)

- `current_live` requires a future **live-risk LOCK** + human Opus signatures + operator
  merge; the loop's `current_live` path stays rejected until then.
- Two human gates remain non-delegable: the operator arms the scheduler (the loop never
  self-arms), and `current_paper` → `current_live` stays fully human-gated.
- If the deterministic gate, the unanimity requirement, or the immutable signed record is
  weakened, this LOCK is void and must be superseded by a new decision record.

## Signatures (Group C Governance Board)

This build PR creates the loop machinery; it does not itself promote a sleeve. Per the §6.3
convention for machinery PRs, Board review is optional and operator merge governs. The
load-bearing safety (deterministic-gate-is-binding, Board-veto-only, loop-can-never-promote-
`current_live`, scheduler-ships-disabled, kill-switch/cap/anomaly) is enforced by hermetic
CI tests, not by reviewer attestation. At *runtime*, every paper promotion requires the
loop's unanimous three-Opus Board sign-off (§16 as amended, paper only).
