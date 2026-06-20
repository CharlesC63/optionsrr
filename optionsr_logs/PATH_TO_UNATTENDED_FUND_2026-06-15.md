# OptionsRR — Path to the Unattended Fund (operational runbook)

**Date:** 2026-06-15 · **Baseline:** `origin/main @ a78fc59` (#164 merged).
**Where you are:** the autonomous-research *code* is complete and **proven end-to-end** — a
fund-invented edge (the HV-5d vol-overshoot proposal) was admitted, pre-registered, backtested, and
adjudicated by the gate (no-advance) in a supervised cycle. Everything left is **operational**, not code.

---

## Current state (verified on main)

| Piece | Status |
|---|---|
| Generative discovery (#163/#164) | ✅ merged + proven productive |
| Multiplicity deflation (LOCK-035) + durable fail-closed counter (LOCK-036) | ✅ merged |
| Persistence code — `scripts/persist/mirror_research_artifacts.py`, `lib/persist.py`, `verify_evidence_chain.py` | ✅ merged |
| Evidence mirror **running on a schedule** | ⚠️ not yet (script exists; not wired to run) |
| `evidence_chain.yml` CI | report-only (non-blocking by design) |
| Mac-mini nightly host (DEPLOY-MINI-033) | ❌ **not built** — handoff staged only; loop plist is `.disabled`, no `infra/mini` |
| Arm switches (`RESEARCH_LOOP_ENABLED` / `ENABLED` flag, `HYPOTHESIS_GENERATIVE`, launchd) | all OFF |
| `ANTHROPIC_API_KEY` in `~/.optionsrr/.env` | ✅ set |

---

## The home stretch — four phases (no data spend required)

### Phase A — Arm supervised, from main (do now; low-risk; the payoff)
Set `RESEARCH_LOOP_ENABLED=1` + `HYPOTHESIS_GENERATIVE=1` and run `scripts/research/run_loop_cycle.py`
**manually from main** a handful of times. Watch generated edges admit → adjudicate, and — if any
ADVANCEs — watch the three-Opus Board fire on a machine-invented edge. Scheduler stays off (human-invoked).
- **Risk: low.** Paper-only; roster + live stay human-LOCKed; ~cents/cycle; every guard is proven.
- **Note:** unlike the worktree smoke, this is the *real* loop — it increments main's real trial /
  generated-family counters and writes real prereg commits. That's intended (honest accounting starts now).
- **Prereq:** the `anthropic` extra installed in the env (`uv sync` with the extra #164 added) + the API
  key (✅). Best run via the Claude Code session so the env/invocation is handled.

### Phase B — Deploy evidence durability (before going unattended)
Wire `mirror_research_artifacts.py` to actually run (per-cycle or on a timer) so the nightly governance
history — cemetery, manifests, prereg commits, generated-edge registry, rejection log — mirrors
off-machine. Optionally flip `evidence_chain.yml` to blocking. This is the "don't lose the audit trail
once you stop watching" prerequisite.

### Phase C — Build + deploy the Mac-mini host (DEPLOY-MINI-033)
This handoff is **not built yet** — dispatch it once the mini is physically reachable. It needs: the
`infra/mini` bootstrap, the nightly launchd plist (the existing loop plist is `.disabled`), the rsync
mirror back to your MBP, `OPTIONSRR_NIGHTLY_ENABLED=0` until a manual smoke passes on the mini, and the
mini's own env (`anthropic` extra + `ANTHROPIC_API_KEY` in its `~/.optionsrr/.env`).

### Phase D — Go unattended
On the mini, after one manual smoke passes: load the launchd plist + set the enable/generative flags. The
loop now runs nightly, unattended, generating and adjudicating against the lake you already own, with the
Board watching every advance. **This is the stated end-state — reached with zero dollars on data.**

---

## Separate track — data resumption (unlocks *paper trading*, later)
When you turn ORATS/UW back on: harvest top-up (closes the 2025-05..06-30 blind tail → auto-re-arms
EDGE-01 / EDGE-13 from the retest queue), start UW forward capture day one, and begin forward paper
signals. Plus the **MOMO ThinkScript upload** unblocks Monster-MOMO. This converts "churning campaigns on
owned data" into "paper trading."

## Permanent human gates (never automated)
Arming the switches · merging PRs · book-roster membership LOCKs · live capital (LOCK-029, still unwritten;
tastytrade adapter hard-asserts `cert` until then).

---

## Recommended next move
**Phase A now.** It's the satisfying proof — watch the fund originate and adjudicate its own edges at
volume — and it validates the loop before you invest in the mini build. Then B → C → D for unattended,
with the data track running whenever you choose to resume subscriptions.
