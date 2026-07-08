# OptionsRR Checkpoint — 2026-06-26 15:39 EDT — M1.3 fugu R2 reconciliation

**Base:** `main@4a5cfd8` (PR #176 M1.2 merged)
**Status:** M1.3 design unresolved; fugu R2 dispatch staged; Lead prompt R1 invalidated.

---

## §1 What landed before M1.3

- M0 + LOCK-045 ratified `81bc4fe`
- M1.0 PR #174 MERGED `011aacd` (ORATS bulk + IAM + lifecycle + provenance)
- M1.1 PR #175 MERGED `0258670` (Massive stocks top-up writer)
- M1.2 PR #176 MERGED `4a5cfd8` (Massive indices sole-writer; 17 files +1701 LOC)
- 4-expert team unanimous Path (e) Hybrid (Quant-PM / ML-research / Options-micro / Software-arch — all High)
- Fugu R1 opinion landed (`PR-REGIME-001_fugu_opinion.md`, 16,659 bytes) — picks `(b' + a')` named hybrid with 3 disagreements vs synthesis
- Lead prompt R1 drafted at `/tmp/PR-REGIME-001_Lead_prompt.md` (sha256 `3dd1b2f965aad44d47fb22272211db18cf8a0f39d4942734dac0378f4045f87a`) — **INVALIDATED**

## §2 Why Lead prompt R1 is invalidated

Operator pushed back on my claim that fugu's disagreement #2 (the dangling regime card) was fabricated. Re-verification showed:

- I searched `src/optionsr/feature_registry/` (which does not exist)
- The card lives at the repo-root path `feature_registry/cards/regime_state.yaml` (which DOES exist)
- The card declares `implementation_uri: src/optionsr/signals/regime.py::compute_regime_state` — file and function do NOT exist
- Fugu was right; my "fabricated" verdict was wrong

The card declares a **6-vec** (gex_sign / gex_distance / term_structure / tide_z / iv_percentile_1y / dp_share) which is a different shape from RESCOPE-v2:136's 4-axis quartet (vol / gamma / trend / skew) which is a different shape from `agents/regime.py`'s 5-label HMM+LightGBM.

Fugu R1 conflated the card surface with the RESCOPE-v2 brief by recommending "realize the card with trend+vol axes today" — but the card's declared axes are not trend+vol. And most of the card's declared axes are UW-live or ORATS-transcoded dependent — the same substrate-uncomputability trap fugu used to kill the original 4-axis brief.

## §3 Three competing regime surfaces (the actual M1.3 problem)

| Surface | Lives at | Shape | Authority | Status |
|---|---|---|---|---|
| 1. RegimeState classifier output | `agents/regime.py` + `regime_v0_1_0` artifact | 5 discrete labels + probabilities | LOCK-003 contract, LOCK-006 validated | Operational |
| 2. Dangling 6-vector card | `feature_registry/cards/regime_state.yaml` → `src/optionsr/signals/regime.py::compute_regime_state` | gex_sign, gex_distance, term_structure, tide_z, iv_percentile_1y, dp_share | None yet (`trial_count: 0`) | **DANGLING — file/function do not exist** |
| 3. RESCOPE-v2 4-axis brief | `agents/regime/state.json` (per RESCOPE-v2:136) | vol, gamma, trend, skew + 2 calendar fields | Doctrine in RESCOPE-v2 | Brief only |

Fugu R2 is being asked to reconcile these into a single coherent design (options R1/R2/R3/R4 specified in re-prompt).

## §4 Staged artifacts (sandbox + Mac)

| Artifact | Path | Size | SHA256 |
|---|---|---|---|
| Fugu R2 re-prompt | `/home/user/workspace/PR-REGIME-001_fugu_reprompt.md` | 10,408 | `e310e26bae9d40cbbc2f9358edf804167ffdf3ee25f3c4ecda98503acfd325fc` |
| Fugu R2 re-prompt (Mac) | `/tmp/PR-REGIME-001_fugu_reprompt.md` | 10,408 | (same) |
| Lead prompt R1 (INVALIDATED) | `/home/user/workspace/PR-REGIME-001_Lead_prompt.md` | 22,554 | `3dd1b2f965aad44d47fb22272211db18cf8a0f39d4942734dac0378f4045f87a` |
| Fugu R1 opinion (on Mac) | `~/Documents/Projects/optionsrr/PR-REGIME-001_fugu_opinion.md` | 16,659 | n/a |
| Expert synthesis | `/home/user/workspace/regime_review/SYNTHESIS.md` | 15,121 | n/a |

## §5 Operator next actions

1. `mv /tmp/PR-REGIME-001_fugu_reprompt.md ~/Documents/Projects/optionsrr/PR-REGIME-001_fugu_reprompt.md`
2. Verify sha256 matches `e310e26bae9d40cbbc2f9358edf804167ffdf3ee25f3c4ecda98503acfd325fc`
3. Dispatch fugu codex CLI (paste-ready text in chat above)
4. Fugu output expected at `~/Documents/Projects/optionsrr/PR-REGIME-001_fugu_opinion_v2.md`
5. Return to chat — I redraft Lead prompt R2 against fugu's chosen path

## §6 Guard against the round-1 file-search miss (preventive)

The root cause was a **wrong search-root assumption** combined with a **negative-result false-positive**. When I called `find src/optionsr/feature_registry/...` and got "no such file or directory," I treated that as "the path does not exist in the repo" instead of "the path does not exist at this specific location." Fugu used a repo-root-relative path; I assumed package-relative.

Two-part guard going forward:

### §6.1 Verification protocol for any fugu / agent claim about a repo path

Before declaring any cited path absent, run **all four** of these probes:

```zsh
# 1. Exact path as cited
ls -la <exact-path-cited>

# 2. Repo-root-broad find for the basename
find . -path ./.git -prune -o -name "<basename>" -print 2>/dev/null

# 3. Repo-root-broad find for the parent directory
find . -path ./.git -prune -o -name "<parent-dir>" -type d -print 2>/dev/null

# 4. Cross-grep for any symbol the path is supposed to expose
grep -rn "<exported-symbol>" --include="*.py" --include="*.yaml" --include="*.md" .
```

Only after all four return empty may a path be declared absent.

### §6.2 Default to fugu's path interpretation

Fugu reads the repo. The Perplexity agent reads it through `pc bash`. **When a citation conflict arises, fugu's interpretation is presumed correct** until a four-probe negative is complete. The agent does NOT publish a contradicting verdict (especially "fabricated") on a single negative probe — that's the failure mode that produced this round-1 error.

### §6.3 Lead-prompt invalidation rule

If any disagreement with fugu / experts gets revised after verification, the Lead prompt drafted against the original verdict is **automatically invalidated** and must be redrafted. No partial patches. The chat record names the invalidation explicitly so downstream readers do not act on the stale draft.

### §6.4 Self-check before drafting

Before any Lead-prompt draft, run this two-question gate against my own working memory:

1. **Have I done the four-probe verification on every path I'm relying on or contradicting?** If no, do it.
2. **Does my draft contradict any artifact fugu / experts cited?** If yes, surface the contradiction explicitly in the draft's §0 or rerun fugu before drafting.

### §6.5 Hostname-search hygiene (sandbox vs Mac)

Sandbox `bash` cannot see the Mac filesystem. `pc bash` runs on the Mac. When searching for repo files, **always use `pc bash` with explicit `cd ~/Documents/Projects/optionsrr` and run `find` from that root, never from a deeper subdirectory** unless I have already confirmed the file is in that subtree. The round-1 miss was scoping a `find` to `src/optionsr/feature_registry/` when the file was at `feature_registry/`.

## §7 What is NOT changing

- All M0 / M1.0 / M1.1 / M1.2 merged states intact
- Expert synthesis (4 lenses, unanimous High) remains the contract-shape reference
- Fugu R1 opinion remains the substrate-grounded reference; its disagreements with synthesis stand pending R2 reconciliation
- Doctrine inscription queue (D45/D46/D47, K41-K44, §14.5 rows) still pending operator
- ORATS 175GB + Massive stocks + Massive indices backfills still pending operator
- 55-80 day M0→M4 calendar intact

## §8 Outstanding doctrine deltas for `proposed_doctrine_updates.md`

Add a new entry under `§14.5 status-log` (operator inscription):

> **2026-06-26 — M1.3 R1 invalidation.** Lead prompt draft against expert+fugu-R1 synthesis was invalidated by operator review when re-verification showed `feature_registry/cards/regime_state.yaml` exists at repo root (not under `src/optionsr/feature_registry/` as the agent had searched). Fugu R2 dispatched to reconcile three competing regime surfaces. Preventive guard recorded in checkpoint §6: four-probe path verification, default-to-fugu on conflict, automatic Lead-prompt invalidation on disagreement-revision. K-debt candidate: K46 — "verification protocol: four-probe rule before declaring a repo path absent."

---

**End of checkpoint.**
