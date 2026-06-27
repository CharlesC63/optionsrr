# OptionsRR Master Plan — Delta Patch — 2026-06-26 15:39 EDT — M1.3 fugu R2

Append to `docs/master_plan/MASTER_PLAN_v2.md` §14.5 status-log (operator inscription).

---

## §14.1 — new doctrine deltas

### D48 (proposed) — Round-1 verification protocol failure (M1.3)

**Trigger.** Lead prompt PR-REGIME-001 R1 was drafted on the verdict that fugu's dangling-card claim (`feature_registry/cards/regime_state.yaml`) was fabricated. Operator re-verification showed the card exists at the repo-root `feature_registry/`; the agent had searched `src/optionsr/feature_registry/`. Lead prompt R1 invalidated.

**Rule (new).** Before declaring any path absent in a fugu / expert claim, the agent runs **all four** probes:
1. Exact path as cited (`ls -la <exact-path>`)
2. Repo-root-broad find by basename (`find . -name <basename>`)
3. Repo-root-broad find by parent dir (`find . -name <parent-dir> -type d`)
4. Cross-grep for any exported symbol the path is supposed to expose

Only after all four return empty may a path be declared absent.

**Conflict-resolution rule.** When agent and fugu disagree on a repo fact, fugu is presumed correct until the four-probe negative is complete. The agent does not publish a contradicting verdict on a single negative probe.

**Auto-invalidation rule.** If any disagreement-with-fugu (or with experts) is later revised after verification, the Lead prompt drafted on the original verdict is automatically invalidated and must be redrafted. No partial patches.

### K46 (proposed) — Four-probe path verification protocol

K-debt entry: codifies §D48 as the canonical agent verification protocol for any cross-source repo claim. Applies to agent ↔ fugu, agent ↔ expert, agent ↔ operator. Closes K46 when written into `CLAUDE.md` (or successor agent runbook) §verification-protocol.

---

## §14.5 — status-log row

> **2026-06-26 15:39 EDT — M1.3 R1 invalidation; fugu R2 dispatched.**
> Lead prompt PR-REGIME-001 R1 (drafted on synthesis + fugu-R1) was invalidated by operator review when re-verification showed `feature_registry/cards/regime_state.yaml` exists at repo root (not under `src/optionsr/feature_registry/`). The dangling card declares a 6-vec at `signals/regime.py::compute_regime_state` whose implementation does not exist, conflicting with both the LOCK-006 5-label `agents/regime.py` artifact and the RESCOPE-v2:136 4-axis brief. Three regime surfaces in tension. Fugu R2 re-prompt staged at `/tmp/PR-REGIME-001_fugu_reprompt.md` (sha256 `e310e26bae9d40cbbc2f9358edf804167ffdf3ee25f3c4ecda98503acfd325fc`) asking fugu to pick R1/R2/R3/R4 and resolve all 9 §3 questions. Preventive guard D48 + K46 recorded. Lead prompt R2 will redraft against fugu R2 verdict.

---

## §M1.3 — design-decision register

Append under `OptionsRR_BuildCampaign_RESCOPE_v2.md` M1.3 section after fugu R2 lands:

| Decision | Source | Status | Resolves |
|---|---|---|---|
| Producer path (HistoricalMarketStateProvider reuse vs producer rewrite) | Fugu R1 §A | Open pending R2 | M1.3 §3.5 |
| Feature contract (new RegimeFeatures Pydantic vs realize dangling card vs delete card) | Fugu R2 §B | Open pending R2 | M1.3 §3.1 + §3.2 |
| Calendar home (standalone module vs MarketState fields) | Fugu R1 §A + RESCOPE-v2:138 | Open pending R2 (RESCOPE-v2 says state.json fields; fugu says standalone) | M1.3 §3.4 |
| Axis vocabulary (6-vec card vs 4-axis RESCOPE-v2 vs hybrid) | Fugu R2 §A | Open pending R2 | M1.3 §3.3 |
| Output target (in-memory Pydantic vs `agents/regime/state.json` JSON writer) | Fugu R2 §E | Open pending R2 | M1.3 §3.1 |
| LOCK-007 layer (signals vs agents) | Fugu R2 §G | Open pending R2 | M1.3 §3.3 location |
| Relation to `agents/regime.py` (deprecate / merge / parallel) | RESCOPE-v2:140 + Fugu R2 §F | Open pending R2 | M1.3 §1 mandate |
| PR-CLEAN-002 sequencing (before / after / parallel to M1.3) | Fugu R2 §H | Open pending R2 | M0.2 dispatch |

---

**End of delta patch.** Operator inscribes D48 + K46 + §14.5 row in next commit batch alongside the queued D45/D46/D47 + K41/K42/K43/K44 + earlier §14.5 rows.
