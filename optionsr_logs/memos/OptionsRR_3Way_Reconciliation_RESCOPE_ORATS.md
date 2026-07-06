# OptionsRR — 3-Way Reconciliation: 5 Expert v2 + Claude Code + fugu

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Date:** 2026-06-25 (14:00 EDT)
**Repo state:** `main` @ `ba6e973a12966ec8468096a8039a7f8816c0a267`
**Subject:** Final reconciled findings for `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md`
**Inputs:**
- `expert_audit_v2_synthesis.md` (5-expert v2 round, 4 YELLOW + 1 GREEN-conditional)
- `claude_code_audit_RESCOPE_ORATS.md` (code-grounded, RED)
- `fugu_audit_RESCOPE_ORATS.md` (code-grounded + ORATS-skill-grounded, RED)

**Question being answered:** Does the rescope plan make sense, and if not, what changes are mandatory before M0.1 ships?

---

## 1. Convergent verdict

All three audit lanes — five Perplexity experts, Claude Code, fugu — independently reached the same destination by different routes:

- **Round 2 experts (Perplexity):** YELLOW overall, 7 RED-or-near-RED, 6 secondary YELLOW. Architecturally sound, pre-merge fixes needed.
- **Claude Code:** **RED.** The rescope describes a repo state that does not exist on `main` — LOCK-043 is 100% paper (0 of 10 mandated artifacts built), the critical-path bug is off the data axis entirely (`sizing_rules.py:117`), and the substrate boundary is internally inconsistent.
- **fugu:** **RED.** Same direction. ORATS is the most built-out vendor (not greenfield), Massive writer identity is wrong if memo cites `backfill_massive.py` for the bars lake, Intrinio implementation is absent (not "parked stubs"), tooling/governance drift is a larger campaign risk than the expert framing captured.

**Reconciled overall verdict: RED.**

The Perplexity experts ran the rescope through a doctrine + architecture lens and concluded YELLOW (fixable pre-merge). Claude Code + fugu ran it through a code + LOCK-text lens and concluded RED because the plan **mis-describes the state it is operating on**. Both verdicts are correct in their lane. The reconciled verdict has to be RED, because the experts' YELLOW assumes a memo state that the code does not back. Fix the framing, then most of the experts' YELLOW path becomes operative.

---

## 2. Where all three audits agreed independently

These are unanimous findings — not derived from one auditor leaking into another:

1. **ORATS unit scaling (cores % vs summaries decimals, 100×) is a real RED-class foot-gun.** Experts (Data Eng Q7), Claude Code (implicit via the existing `pullers.py` comment chain), fugu (skill + repo cross-check). **Mandatory:** golden-record CI fixture in PR-ORATS-LIB-001 before merge.

2. **L3 pre-trade veto must re-query Greeks at execution time.** Experts (Quant Arch §7), Claude Code (`OrderSpec` has no Greek/quote/chain timestamps), fugu (same — `OrderSpec` carries no provenance metadata). **Mandatory:** L3 Lead prompt (M2.3) requires fresh `query_orats` inside veto path with TTL check.

3. **Earnings contamination is the core Q-A risk.** Experts (Options Domain Q7), Claude Code (implicit via §A1 family identity), fugu (skill — `nextErn` is null and `wksNextErn=0` is ambiguous without `nextErnTod`). **Mandatory:** Q-A activation checklist uses `exErnIv30d`/`orFcst20d` + `wksNextErn > 3` + `nextErnTod` check (fugu adds the last item).

4. **Expiry-calendar awareness is a hidden substrate dependency missing from D32.** Experts (Options Domain Addition 1), Claude Code (implicit), fugu (skill — `expiryTod`, duplicate index expirations, AM-settled, hist monies lacking `dte`). **Mandatory:** PR-REGIME-001 adds typed expiry-calendar fields to `state.json`; expiry-calendar service is a first-class platform service, not a per-strategy concern.

5. **Doctrine path desync between LOCKs and code is real and silently disables enforcement.** Experts (implicit in §4 forward-compat audit), Claude Code (3 paths: `ladder/`, `research/indicators/`, `agents/strategies/`), fugu (same 3 paths + `compute_regime_state.py` doesn't exist). **Mandatory:** doctrine-path-cleanup PR before M2 starts. A gate scanning a nonexistent directory passes vacuously — this is enforcement theater.

6. **LOCK-044 must not be drafted in one pass.** Experts (Risk+Gov Q7), Claude Code (LOCK-044 doesn't exist as referenced; treating it as written is a misread), fugu (LOCK-044-or-amendment is reserved future-trigger, not a present container). **Mandatory:** two-pass M4.1 — items (a)-(f) pre-M3 substrate facts, items (g)-(i) post-M3 evidence. Also: pre-work to clean LOCK-043 DRAFT-vs-ratified status before LOCK-044 stacks.

---

## 3. Where Claude Code + fugu sharpen the v2 synthesis

These are corrections to the v2 synthesis's framing, validated by both code-grounded audits:

### 3.1 Critical-path bug is off the data axis (Claude Code primary; fugu corroborates the OrderSpec gap)

`src/optionsr/agents/broker/sizing_rules.py:117` reads `package_cost = abs(limit_price) * _CONTRACT_MULTIPLIER`. For a credit spread, `limit_price` is the **net credit**, not max loss `(width − credit) · 100`. Under a $25k cap with $100k equity, $1.00 credit on a 5-wide → **250 spreads ≈ $125k width exposure inside the cap**. Five-times under-bounded.

This bug:
- Gates the **entire** Q-A premium-collection family the rescope exists to unlock (credit verticals, iron condors, short strangles).
- Is **fixable today** via `src/optionsr/symbology.py:120` (`parse_occ().strike` already exists).
- Has **zero data dependency** — buying ORATS does nothing about it.
- Requires Three-Opus Board re-validation (the strategy advancement gate the repo never bypasses).

**v2 synthesis treatment:** Not surfaced. The synthesis's 7 RED items assume the data layer is the critical path.

**Reconciled action:** Add to M2.2 (PR-L2-Sizing-001) as the leading fix, **and** call out in §1 of the patched v2 memo that the critical-path blocker for Q-A is off the data axis. Board re-validation is a wall-clock cost that anchors the calendar floor.

### 3.2 ORATS is NOT greenfield (fugu primary; Claude Code corroborates)

Both audits independently inventoried existing ORATS code:
- `scripts/backfill_orats.py` (sole writer to `s3://optionsrr-orats-569016464204/historical/`, 13 sources, LOCK-012)
- `src/optionsr/ingest/orats/{schemas,pullers,paths,manifest,universe}.py`
- `src/optionsr/data/orats_lake.py`
- `src/optionsr/data/historical/orats_*.py`
- `src/optionsr/signals/S_IV/`
- `src/optionsr/data/market_state_producer.py` (live ORATS)
- `src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py`
- ORATS fixtures + tests + `ORATS_AUDIT_2026-05-24.md`

**v2 synthesis treatment:** Treats ORATS as a forward-pull of *new* M1 capability. Wrong.

**Reconciled action:** M1.4 (PR-ORATS-LIB-001) re-framed as **field-surface expansion + unit-registry layer + expiry-calendar service**, not greenfield. Existing schemas persist `atm_iv_30d`, `iv_pctile_1y`, `skew_30d`, `iv_30d_smv`, `dlt25Iv30d`, `dlt75Iv30d`, strikes greeks, monies surfaces, dailies, hvs. **Missing fields needing new ingest:** `exErnIv30d`, `orFcst20d`, `wksNextErn`, `nextErnTod`, `contango`, `mktWidthVol` (cores) / `mwAdj30` / `mwAdj2y` (summaries), full earnings-effect fields.

The ORATS half is *cheaper* than feared. The Intrinio half (if it ever resumes) is *far more expensive* than the symmetric framing implied.

### 3.3 Massive script identity is THREE writers, not two (fugu primary)

| Script | Target | Status |
|---|---|---|
| `scripts/backfill_massive.py` | `s3://optionsrr-data-569016464204/historical/massive/` (old carve-out) | Active, LOCK-014 v2 |
| `scripts/backfill_massive_bars.py` | `s3://optionsrr-massive-bars-569016464204` (bars lake) | Active, PR-MASSIVE-BARS-LAKE |
| `scripts/backfill_massive_lake.py` | Local disk `data/cache/massive_lake/historical/` (134-ticker hardcoded) | Stale |

**v2 synthesis treatment:** Mentions ambiguity as `backfill_massive_lake.py` vs `scripts/backfill_massive.py`. Two-way.

**Reconciled action:** PR-CLEAN-002 must resolve all three writers. PR-MASSIVE-TOPUP-001 must call out **`scripts/backfill_massive_bars.py --incremental --yes`** explicitly. The wrong script in a Lead prompt writes to the wrong bucket and confuses the substrate-dormancy story.

### 3.4 Intrinio implementation is ZERO, not "parked stubs" (Claude Code + fugu both)

`git grep -il intrinio -- src/ scripts/` returns nothing. The only Intrinio artifacts are:
- `data/static/intrinio_sector_allowlist.yml`
- `optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md`

**v2 synthesis treatment:** Implicitly assumes Intrinio has 7 backfill scripts (from the rescope memo's framing).

**Reconciled action:** Update the rescope memo to state "zero Intrinio implementation exists" and "PR-CLEAN-002 has no stubs to archive — there is nothing to archive." If Intrinio is ever resumed post-pivot, it is a full greenfield build from LOCK-043 + LOCK-043-am-1.

### 3.5 LOCK-043 status mismatch — never actually ratified by its own rules (Claude Code primary; fugu corroborates)

`LOCK-043:3` at `ba6e973` reads: `Status: DRAFT v2 (post-adversarial review; awaiting operator ratification)`. Commit `2e9732e` ("LOCK-043: ratify…") added the file *new* with that DRAFT status and changed only 2 files: the LOCK + 1 manifest line. LOCK-043's own ratification checklist (LOCK-043:341–359) requires **seven** actions and states *"Any commit that fails to perform all seven actions is incomplete."* The ratify commit did **one**. Meanwhile LOCK-043-am-1 is `Status: ACTIVE` — an active amendment hanging off a DRAFT parent.

**v2 synthesis treatment:** Not surfaced.

**Reconciled action:** **Block LOCK-044 drafting until LOCK-043 status is reconciled.** Either (a) complete the 7 mandated actions and flip to ACTIVE, or (b) operator decides LOCK-043 is paused-pending-Intrinio-pivot-resolution and explicitly re-labels it `Status: PAUSED — Intrinio pivot halted; substrate dormancy doctrine operative; ORATS-from-M1 rescope governs M1-M4`. Either route — but not "treat as ratified" while text says DRAFT.

### 3.6 `market_state_producer.py` runs live ORATS despite dormancy (fugu primary)

`src/optionsr/data/market_state_producer.py` builds `MarketState` from live ORATS `/tickers`, `/cores`, `/hist/dailies` plus UW. LOCK-043 D34/D11 declared ORATS symmetrically dormant.

**v2 synthesis treatment:** Not surfaced.

**Reconciled action:** Add to PR-CLEAN-002 — explicit park-or-refit decision before M1.4 ORATS re-activation lands. Cannot have live ORATS reads *and* dormancy doctrine *and* an ORATS-from-M1 reactivation campaign running on the same `main`.

### 3.7 Operator-only write scope is NOT repository-enforced (fugu primary; Claude Code corroborates)

- No CODEOWNERS file (`find -iname CODEOWNERS` → empty)
- No branch protection on `main` (HTTP 404 from GitHub API)
- Pre-commit hook IS installed (`.git/hooks/pre-commit` → `.claude/hooks/quant-charter-check.sh`) but only validates `quants/<id>/charter.md` — zero protection for `optionsr_logs/decisions/**`
- `lock_integrity` is hash-drift, not identity
- `lint_quant_write_scope.py` only runs on `quant/<id>` branches
- `ship-rule-check.sh` gates prompts, not commits

**Net:** `optionsr_logs/decisions/**` operator-only is doctrine + partial CI, NOT repository-enforced. Any operator/feature branch can write decisions files. This is exactly how a DRAFT-labeled LOCK got "ratified" in a single self-commit.

**Reconciled action:** Track as a campaign-parallel item (not blocking M0.1, but mandatory before M4.2 LOCK-044 commit). Either add CODEOWNERS + branch protection, or accept doctrine-only enforcement and document the gap in LOCK-044.

### 3.8 CI failure count: 3 (Claude Code) vs 4 (fugu + prior expert work)

**Claude Code:** 3 distinct RED workflows — `lock_integrity`, `universe_lock`, `guild_hook` (pytest portion = 3 of 23). The 4th is "most likely a double-count of `guild_hook`'s bash-vs-pytest portions."

**fugu:** 4 RED — `pytest`, `lock_integrity`, `universe_lock`, `guild_hook`. Lists `pytest` and `guild_hook` separately, both failing on the same 3 allowlist tests after LOCK-042 D3 renamed CLAUDE.md `## Guild allow/deny` → `## Authority & write_scope`.

**Reconciliation:** Both are pointing at the same underlying failures. Whether to call it 3 or 4 depends on whether you count the `pytest` workflow and the `guild_hook` workflow as separate when they share root cause. Practically:
- 1 root cause = LOCK-042 D3 rename → 3 allowlist tests fail → fails BOTH `pytest` and `guild_hook` workflows
- 1 root cause = LOCK-038 manifest doctrine clash → `lock_integrity` fails
- 1 root cause = LOCK-042 D4 Owner-header edit → `config/universe.yaml` hash drift → `universe_lock` fails

**Three root causes, manifesting as four workflow REDs.** PR-CI-BASELINE-001 must fix three things to clear four reds.

---

## 4. Where the v2 synthesis was right and the code-grounded audits validated

These are findings the v2 synthesis got right that an outside auditor without repo access could not have grounded:

1. **The architecture of the rescope (pulling ORATS to M1) is correct.** All three audit lanes agree: re-pointing the substrate fixes 3 of the 5 v1 RED items (Q-A dormancy, Q-C empty batch, D35 sentinel). The rescope direction is not the problem; the framing of *what state the repo is in* is the problem.

2. **The substrate is genuinely paused/dormant in doctrine.** D34/D11 do declare both Massive lakes and ORATS dormant. The "paused not retracted" framing is doctrinally accurate.

3. **LOCK-040 am-1 family-mandate concurrency is real and load-bearing.** Three orthogonal families enforced at the gate. Q-A premium-collection family is the one the substrate work feeds.

4. **The 7-condition expanded forward-compatibility table in §3 of the rescope is correct in shape**, even if some specific paths cited need correction.

5. **ORATS coverage probes before D35 wires (Y3) is the right gating discipline.** All three audits agree five probes must pass: symbol overlap with UNIVERSE_134, history depth (≤ 2007-01-31 + SPY continuity), EOD-vs-intraday scope, IV surface completeness (`confidence > 0.3`, non-zero `iv30d` ≥ 90% of trading days), operational feed freshness baseline.

---

## 5. Reconciled calendar estimate

| Source | Estimate | Lens |
|---|---|---|
| Execution Skeptic v2 | 39–64 calendar days | Optimistic critical-path |
| Claude Code | ~55–80 working days | Code-grounded with risk fix + Board re-validation |
| fugu | 55–85 calendar days (or 25–40 substrate-only) | Code + tooling + doctrine cleanup |

**Reconciled estimate:** **55–80 working days for full M0→M4 substrate alive end-to-end with first paper options trade.**

Substrate-only slice (M0–M2, no M3 first-strategy): **25–40 working days.**

**Two wall-clock anchors that cannot compress:**
1. ORATS bulk backfill (`backfill_orats.py:45` self-estimates 15–25 hours wall clock; rate-limited per-ticker pulls).
2. Three-Opus Board re-validation after credit-spread sizing fix (gates Q-A activation; wall-clock dependent on Board scheduling).

The Execution Skeptic's 39–64 is achievable only for a happy-path substrate prototype without governance cleanup. The honest end-to-end number is 55–80.

---

## 6. The single new RED that emerged from 3-way reconciliation

**Critical-path inversion:** The rescope is built to unlock the Q-A premium-collection family. Every Q-A strategy is a credit structure. `sizing_rules.py:117` under-bounds credit-spread max loss by multiples. **No amount of data work unblocks Q-A while this bug exists.**

This finding was invisible from outside-the-repo audit (Perplexity experts) and invisible from the rescope memo's framing, but lands hard from inside the repo (Claude Code + fugu's `OrderSpec`-lacks-provenance corroboration).

**This must be M2.2's leading fix.** And the patched v2 memo must say in §1: *"The critical-path blocker for Q-A is off the data axis — `sizing_rules.py:117` mis-bounds credit-spread max loss. M2.2 fixes this; Three-Opus Board re-validation gates Q-A activation."*

---

## 7. Final 14 actions to GREEN (reconciled from 13 in v2 synthesis)

**Pre-M0 reconciliation (this session and the next):**

1. **Reconcile LOCK-043 status** — either complete 6 missing ratify actions OR explicitly re-label `Status: PAUSED — Intrinio pivot halted; ORATS-from-M1 governs`. Block LOCK-044 drafting until done. *(NEW from Claude Code §B.5)*
2. Patch rescope memo to v2 with all reconciled fixes → `OptionsRR_BuildCampaign_RESCOPE_v2.md`. Must explicitly state: 0 Intrinio scripts (not 7), ORATS is most built-out vendor (not greenfield), 3 Massive writers (not 2), critical-path bug is off-data-axis.
3. Pre-draft LOCK-042 advancement-gate carve-out text as workspace artifact (LOCK-044 (g) inscribes verbatim).
4. Update D38 draft text for ORATS-active framing.

**M0 hardening:**

5. M0.1 — operator commits §14.5 status entry (Massive ACTIVE + ORATS IN-FLIGHT framing).
6. M0.2 — PR-CLEAN-002 resolves 3-writer Massive ambiguity; no Intrinio stubs to archive (revise memo); `market_state_producer.py` park-or-refit decision included.
7. M0.3 — PR-CI-BASELINE-001 fixes 3 root causes (LOCK-038 manifest, universe.yaml hash, allowlist-test drift) → 4 workflows green.

**M1 hardening:**

8. PR-ORATS-LIB-001 golden-record CI fixture (cores+summaries unit-scaling round-trip); field-surface expansion targeting `exErnIv30d/orFcst20d/wksNextErn/nextErnTod/contango/mktWidthVol/mwAdj30` — NOT `mktWidthVol30` (fugu warning).
9. PR-REGIME-001 greenfield service (NOT "remove Intrinio gate"); adds `days_to_nearest_monthly_expiry: int` + `is_opex_week: bool` + expiry-calendar fields; defines `state.json` schema, 4 axes, output writer, tests, relation to existing `src/optionsr/agents/regime.py`.
10. Five ORATS coverage probes pass before M1.6 wires D35.
11. Doctrine path desync fixes (parallel) — D33's `src/optionsr/ladder/` → `agents/broker/`, §A5 indicator library path, §A2 hypothesis-file path.

**M2 hardening:**

12. **M2.2 CRITICAL** — `sizing_rules.py:117` credit-spread max-loss fix via `symbology.parse_occ().strike`; Three-Opus Board re-validation triggered; cash-secured-put margin + `mktWidthVol` liquidity filter included.
13. M2.3 L3 fresh `query_orats` at veto; OrderSpec gains Greek-timestamp, quote-timestamp, chain-provenance, vol-surface-freshness metadata.
14. M2.1 L1 multi-leg `OptionsLegIntent` schema (Option B per Options Domain Q4).

**M3 hardening:**

15. M3.5 expanded to 9 pre-trade checks (5 base + 4 for tastytrade cert sandbox).
16. Q-A activation checklist mandates `exErnIv30d / orFcst20d` + `wksNextErn > 3` + `nextErnTod` check.
17. M3 exit criterion: "first paper options trade is a structurally valid instance of the quant's research family, not a single-leg placeholder."

**M4:**

18. Two-pass LOCK-044 drafting (items a-f pre-M3, items g-i post-M3). Pre-work: LOCK-043 status reconciled, §7.8 stale Massive-trigger text cleaned, single-writer table corrected.

**Parallel / governance:**

19. CODEOWNERS + branch protection on `optionsr_logs/decisions/**` decision (accept doctrine-only OR add repository enforcement; document choice).
20. `config/costs.yaml` + `config/data_coverage.yaml` YAML `owner:` fields updated to match LOCK-042 header retirement (still says `Lead-Platform`/`Lead-Runtime`).

---

## 8. Open questions for operator (pre-M0.1)

1. **LOCK-043 reconciliation choice:** complete 6 missing ratify actions, OR re-label `Status: PAUSED`? Cannot stay DRAFT-with-ACTIVE-child indefinitely.
2. **`market_state_producer.py` disposition:** park (rename to `_dormant_market_state_producer.py`) or refit (re-wire to operate during ORATS-from-M1 reactivation)?
3. **CODEOWNERS posture:** accept doctrine-only enforcement and document in LOCK-044, OR add repository-level enforcement before LOCK-044 commit?
4. **CI baseline scope:** fix all 3 root causes in one PR-CI-BASELINE-001, or split into 3 small PRs?
5. **Calendar acceptance:** confirm 55–80 working day estimate, or scope-cut to 25–40 day substrate-only slice and defer M3+M4?

---

## 9. What changes in the patched v2 rescope memo

Concrete edits when `OptionsRR_BuildCampaign_RESCOPE_v2.md` is written:

- **§1 framing rewrite** — surface credit-spread sizing as critical path; state ORATS is reactivation not greenfield; state Intrinio is zero-implementation.
- **§2 substrate inventory** — replace "7 Intrinio backfill scripts" framing with "zero Intrinio implementation"; enumerate 3 Massive writers explicitly.
- **§3 forward-compat** — keep 7 conditions; correct any path references to match actual code locations.
- **§4 M0** — PR-CLEAN-002 scope expands (3-writer Massive resolution + `market_state_producer.py` decision + no Intrinio stubs); PR-CI-BASELINE-001 calls out 3 root causes.
- **§5 M1** — PR-ORATS-LIB-001 framed as field-surface expansion; correct field names (`mktWidthVol` not `mktWidthVol30`); PR-REGIME-001 framed as greenfield service.
- **§6 M2** — M2.2 leads with `sizing_rules.py:117` fix + Board re-validation; L3 OrderSpec provenance metadata.
- **§7 M3** — Q-A first batch requires `exErnIv30d`/`orFcst20d`/`wksNextErn > 3`/`nextErnTod`; expanded 9 pre-trade checks.
- **§8 M4** — Two-pass LOCK-044 drafting; LOCK-043 status reconciliation as pre-work.
- **§9 calendar** — 55–80 working days end-to-end, 25–40 substrate-only.
- **§10 parallel items** — doctrine path desync + CODEOWNERS + YAML owner fields + `market_state_producer.py`.

---

## 10. Reconciliation matrix (single table for operator scan)

| Topic | Experts v2 | Claude Code | fugu | Reconciled |
|---|---|---|---|---|
| Overall verdict | YELLOW | RED | RED | **RED** (memo mis-describes repo state) |
| ORATS as greenfield | Implicit yes | NO — most built-out | NO — old/narrow but real | **Reactivation, not greenfield** |
| Intrinio script count | Implicit 7 stubs | 0 | 0 | **0 — nothing to archive** |
| Massive writers | 2 | 3 | 3 | **3 writers, 2 buckets** |
| Critical path | Data axis | Off-axis (sizing bug) | Data + tooling/gov | **Off-axis (sizing) + data** |
| LOCK-043 status | Treated as ratified | DRAFT, 1 of 7 actions | DRAFT vs master plan ratified | **Must reconcile pre-LOCK-044** |
| CI red count | 5 PRs blocked by lock_integrity | 3 root causes | 4 workflows | **3 causes → 4 workflows** |
| ORATS unit scaling | 100× — RED | Implicit confirm | 100× — RED | **RED, mandatory CI fixture** |
| Earnings contamination | RED | Implicit | RED + `nextErnTod` | **RED, add `nextErnTod`** |
| Expiry calendar | Missing | Implicit | Missing + AM-settled detail | **First-class platform service** |
| Doctrine path desync | Implicit | 3 paths | 3 paths | **Block M2 until cleaned** |
| Operator-write enforcement | Not surfaced | Not surfaced | NOT enforced | **CODEOWNERS decision needed** |
| LOCK-044 scope | Two-pass | Doesn't exist yet | Two-pass | **Two-pass, with LOCK-043 cleanup pre-work** |
| Calendar | 39–64 cal | 55–80 working | 55–85 cal / 25–40 substrate | **55–80 working full / 25–40 substrate** |
| `market_state_producer.py` | Not surfaced | Not surfaced | Dormancy contradiction | **Park-or-refit before M1.4** |

---

## 11. Bottom line

**The rescope's architecture is sound. Its description of the repo is wrong. The critical path is not the data buy.**

Pre-M0.1 work: operator answers the 5 questions in §8, then the patched v2 memo can be written with code-grounded framing. Once the memo is honest about (a) zero Intrinio implementation, (b) ORATS as reactivation, (c) 3 Massive writers, (d) the off-data-axis critical-path bug, and (e) the LOCK-043 status reconciliation pre-work — the experts' YELLOW path becomes operative, and the campaign can execute.

---

*Reconciliation memo. Inputs: 5 expert v2 audits + Claude Code audit + fugu audit. No new code, no commits, no scripts executed. Findings only.*
