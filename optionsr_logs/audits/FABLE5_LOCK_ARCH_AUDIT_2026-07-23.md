# FABLE-5 CONSOLIDATED INSTITUTIONAL AUDIT — OptionsRR Quant Fund (Five-Facet Independent Review)

**Auditor:** Fable 5 LEAD (model `claude-fable-5`), consolidating five independent facet audits: (i) governance/LOCK layer, (ii) task sequence (§12A DF-0…DF-6 + §9–§13 research→paper→live arc), (iii) research methodology (AFML gate fidelity), (iv) architecture (three-group topology, substrate, contracts, ODD), (v) literature sweep (investment & methodology priors).
**Date:** 2026-07-23. **Repo state audited:** origin/main `7b337d5` (DF-1 merged), local main `43716e1` (diverged, +8/−2), PR #292 (DF-3) OPEN, loop HARD-PAUSED.
**Commissioned:** operator, as governance evidence per the SR-26-2 / OCC 2026-13 model-risk framework (independent review of material methodology and governance decisions). Companion to `optionsr_logs/audits/FABLE5_DATA_FOUNDATION_AUDIT_2026-07-22.md`.
**Verdict:** **NEEDS-WORK** (narrowly and repairably — see §1).

---

## 1. HEADLINE VERDICT

**NEEDS-WORK.** The research core of this fund is genuinely institutional-grade — the DSR/minBTL implementations are line-faithful to Bailey–López de Prado [1][2], the import-graph firewalls and PIT/data-honesty engineering exceed typical institutional practice, the "expect no survivor" prior is exactly what the decay literature demands [26][27][28][29], and the DF-0→DF-6 sequencing with a physically enforced loop pause is honest, well-ordered work — but the **system of record that everything else depends on needs repair before any further execution**. Three defects force the verdict above SOUND-WITH-CONDITIONS: (a) the execution surface itself is unsafe — local main diverged from origin without the DF-1 honest-data gate and carries 8 tainted trial commits plus a dirty cemetery/ledger working tree (the only thing containing this is the pause); (b) the master plan's DF-2 row directs an in-place strikes rewrite that ratified LOCK-048 am-002 R3 explicitly forbids, with no authorizing amendment anywhere in the repo — a live, unacknowledged contradiction between the fund's two decision channels, confirmed independently by two facets; and (c) the LOCK manifest — the fund's central evidentiary claim — verifies perfectly today but is demonstrably mutable in history (entries pruned, post-ratification hashes refreshed), so the ledger proves integrity of *state*, not integrity of *history* [82][83]. All three are pre-execution, none is irreversible, and the pause has held; the fix is roughly one rebase, three or four short LOCK amendments, and two CI hardenings. Until they land, DF-2 must not build, the S3 upload must not occur, and the loop must not resume.

---

## 2. CROSS-FACET CONSISTENCY & COMPLETENESS REVIEW (LEAD critic pass)

### 2.1 Where facets agree (mutually confirming — highest confidence)
- **DF-2 vs LOCK-048 am-002 R3:** independently confirmed by the governance facet (four-probe negative for any authorizing amendment; only staged 048 amendment anywhere is am-004 in the df-3 worktree) and the task-sequence facet (grep of plan §12A lines 756–820 for LOCK-048/am-002/byte/amendment returns empty; the transcoder's own guard at `strikes_transcode.py:461,476` enforces the prohibition). Two facets, two probe methods, same conclusion. **CONFIRMED.**
- **σ_SR/trial_sharpes inert at `gates.py:473/565`:** confirmed by the methodology facet (this session, code-level) and re-verified independently by the task-sequence facet ("re-verified this session"). Matches the prior audit. **CONFIRMED.**
- **Payoff-transport gap (R5 built, un-run, non-binding):** methodology facet (repo: `payoff_transport.py:29-38,104-117`, `binding: false`) and literature facet (no peer-reviewed net-of-cost evidence for single-name verticals/condors) converge from opposite directions. **CONFIRMED.**
- **Survivor prior "NO" correctly calibrated:** methodology + literature + task-sequence all endorse with overlapping but distinct citation sets [26][27][28][29][31].

### 2.2 Where facets disagree (flagged, adjudicated)
1. **CLAUDE.md guild section severity.** Governance rates it HIGH (a plain docs commit `71b44f4` re-added a section that ratified LOCK-042 D3/D7.1/D7.3 removed — a supersession violation); architecture rates the same surface MEDIUM ("governance-doc ambiguity" between two authority vocabularies). **Adjudication: governance is right on severity.** Architecture audited the *coexistence*; governance audited the *history* and found the section was re-added post-ratification without any amendment, plus the "drift fails CI" claim is one-directional (`tests/swarm/test_allowlists_match_claude_md.py:19-60` asserts subset only). A ratified-LOCK violation sitting in the project's constitution file is HIGH.
2. **Residual LLM look-ahead severity after R4-flags-ON.** The task-sequence facet treats the DF-6 precondition set (R4 flags ON, A6 slice, A3 binding) as closing the prior audit's #1 risk (rated it a strength); the literature facet rates LLM pretraining look-ahead **CRITICAL** and argues flags cannot fully close it — the hypothesis itself is the leak channel, so pre-cutoff backtest evidence is a contaminated prior and only post-cutoff paper trading is clean evidence [20][21][22][23][24]. **Adjudication: both are right at different layers.** The *sequencing* fix is real and binding (a validated strength); the *epistemic* residual survives it. Consolidated treatment: keep DF-6 preconditions as-is AND adopt the literature facet's evidence-class rule (recommendation R9). Severity carried forward: HIGH (not CRITICAL, because the four-metric gate + replication + paper-stage kill rule already discount backtest evidence; CRITICAL would imply no compensating control exists).
3. **PBO threshold.** Methodology recommends PBO ≤ 0.5 (or a pre-registered threshold) as a candidate fifth gate leg; literature recommends PBO < 0.2 as a reported diagnostic. **Adjudication: do not resolve by auditor fiat — this is exactly what preregistration is for.** The recommendation (R11) is to pre-register ONE threshold in the LOCK that binds it, before any indicator campaign runs.
4. **"R3" identifier collision — three-way, worse than any single facet stated.** "R3" currently means (a) am-002's byte-stability rail, (b) the prior audit's PBO/CPCV recommendation, and (c) the prior audit's "panel-reuse HELD" item. The governance facet caught (a)-vs-(b); the LEAD pass notes (c) as well. One identifier, three referents, two of them in binding documents. Recommendation R3 covers renaming.

### 2.3 Material areas NO facet covered (completeness gaps)
- **Paper-venue ↔ live-venue transportability.** Paper = Alpaca, live = tastytrade (LOCK-034 D4 / LOCK-028). No facet audited whether Alpaca paper fills constitute valid evidence for tastytrade live execution (different fill models, no real options fill quality on Alpaca paper). Given the payoff-transport finding hinges on multi-leg fill costs, this is a real uncovered seam. Flagged for the next audit cycle or the B-track build.
- **Runtime risk controls beyond broker asserts:** position sizing, per-book exposure limits, drawdown kill-switches, margin modeling at the account level. The broker-layer hard-asserts were audited (strength); the risk layer above them was not.
- **Secrets/credential lifecycle** (rotation, storage, scope of the single RW IAM principal) — architecture noted the single-principal SPOF but no facet audited credential handling itself.
- **Repo-hosting SPOF:** manifest chaining (R2) protects the ledger's content, but nothing was audited about GitHub-org recovery, branch-protection settings, or admin-account compromise.
- **DF-5 substance and the LOCK-046 regime surface** were touched only incidentally.
- **Overall CI/test-suite health** (pass rates, flakiness) — individual workflows were audited; the aggregate was not.

### 2.4 Findings asserted on weaker evidence (lower-confidence markers — honestly disclosed by the facets themselves)
- Saltzer & Schroeder (1975) [81], Bailey et al. Pseudo-Mathematics [2] (this run), Yang & Zhang (2000) [66], Brown et al. (1992) [75], and Bailey/LdP PBO-2015 (architecture facet) were **named from canon or the committed prior audit, not connector-retrieved this run**. All are canonical; treat as high-prior but unverified-this-run.
- The literature facet's characterization of the practitioner GEX construct ("all calls sold-to-open, all puts bought-to-open" sign assumptions) is practitioner knowledge with **no paper citation** — directionally standard, but mark lower-confidence; the substantive conclusion (GEX has no peer-reviewed empirical validation) stands on the connector sweep's null result.
- A handful of Consensus URLs in the literature facet were supplied as unpaired lists; title↔URL pairing for those entries in §8 is positional (noted per entry).
- The architecture facet's claim that QueryLake/orats_lake cache duality was "a proximate cause of the SESSION-16 stale-cache false negatives" is consistent with the DF-1 record but was not independently re-traced this run — PLAUSIBLE, not CONFIRMED.

---

## 3. PER-AXIS FINDINGS

### 3.1 Governance / LOCK layer — **NEEDS-WORK**

Ranked findings (severity, then confidence):

**G1 — HIGH (CONFIRMED). DF-2 directs what ratified LOCK-048 am-002 R3 and base D2.4 forbid; no authorizing amendment exists.** Am-002 pins "existing transcoded strikes partitions are NEVER rewritten (R3 byte-stability); all new material lands in the versioned derived dataset only" (`LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md:88-90`); base D2.4 pins "legacy REST-built partitions remain byte-untouched" (`LOCK-048_quant_army_activation_and_strikes_universe.md:72-73`). The master plan nonetheless orders "widen the transcode to keep all 39 ORATS columns … re-upload" (`INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md:799`). Four-probe verification found no am-005 anywhere (only am-004, df-3 worktree only). The df-2 worktree is clean at `7b337d5` — the conflict is live but not yet executed. The preregistration literature identifies exactly this failure mode: deviations are near-universal and mostly undisclosed unless a mechanism forces them into the record [76][77]; deviation is legitimate only via explicit, documented amendment [78]. *See Top Risk #2, Recommendation R1.*

**G2 — HIGH (CONFIRMED). CLAUDE.md `## Guild allow/deny` re-added five days after ratified LOCK-042 removed it; drift test is one-directional.** LOCK-042 D3 mandated no inline deny-path list; D7.1/D7.3 required the section header gone (`LOCK-042_retire_guilds.md:69,135,137`); commit `71b44f4` (2026-06-26) re-added it with no LOCK. The section's "any drift … fails CI" claim is false in one direction: `tests/swarm/test_allowlists_match_claude_md.py:19-60` asserts subset-only, so YAML-only grants (`.github/**`, `.claude/hooks/**` at `.claude/guild_allowlists.yaml:44-45`) are invisible to both the test and CLAUDE.md. *Recommendation R5.*

**G3 — HIGH (CONFIRMED). Fail-open: lead-platform's YAML allowlist includes the enforcement surfaces themselves.** `.claude/guild_allowlists.yaml:44-45` grants write access to `.github/**` and `.claude/hooks/**` — the homes of `guild-check.sh`, the write-scope hooks, and `lock_integrity.yml`. The enforced party owns both enforcement points, violating least-privilege/separation-of-mechanism [81]. The am-004 A6 self-report (roles documented-but-unenforced defaulting to trigger-eligible) already demonstrated the same fail-open pattern benignly. *Recommendation R6.*

**G4 — HIGH (CONFIRMED). The manifest is append-only in name, mutable in practice; CI checks only current state.** All 140 lines verify today (`shasum -c`: zero failures) — a real strength — but git history shows: `fad6f5e` pruned 23 pinned entries + refreshed 2 LOCK-043 hashes; `aa414f1` re-pinned LOCK-040 am-002 after a post-ratification edit; `5c1660d` changed LOCK-048 am-001's hash the day it was ratified; charter_v2 YAML pins were replaced while CLAUDE.md:146-147 asserts "hash-pinned, untouched." `lock_integrity.yml:3-6` claims to reject modification of existing LOCKs but (`:50-58`) only compares current files to the current manifest — an edit+rehash in one diff passes. This is integrity-of-state without forward integrity; tamper-evident logging exists precisely for this gap [82][83]. *Top Risk #5, Recommendation R2.*

**G5 — MEDIUM (CONFIRMED). hermes operates outside the LOCK-040 §D5 ratification gate; its registry mutation contradicts LOCK-041 §D6 immutability.** No committed charter on main, no BOARD-charter review, no manifest pin, lock_ref points at a LOCK (041) whose §D9 explicitly excludes the first quant; authority_class was mutated llm_advisory→hybrid against §D6's IMMUTABLE declaration, retro-ratified by LOCK-048 D1.4 without amending §D6 — two ratified texts now directly disagree. (`quants/_registry.yaml:3-9`; `LOCK-040:38-41,100-111`; `LOCK-041:213-231,296-299`; `LOCK-048:36-44`.) *Recommendation R7.*

**G6 — MEDIUM (CONFIRMED). Supersession inversion: ACTIVE ratified amendments sit on permanently-DRAFT bases (LOCK-045, LOCK-046), and the completeness CI was allowlisted to tolerate it** (`lock-ratification-completeness.yml:48-55`). Amendment authority chains terminate in documents the operator never ratified; ambiguous registration status undermines the transparency function [79][80]. *Recommendation R7.*

**G7 — MEDIUM (CONFIRMED). A parallel ratification channel exists.** MASTER_PLAN_v2 §14 ledger row D56 retired a manifested LOCK (LOCK-043) and voided its amendment outside the LOCK system (`LOCK-043…md:8`; `MASTER_PLAN_v2.md:2506`); the §12A HARD-PAUSE, the 5-sleeve set-aside, and the 2026-07-22 operator directives likewise bind from plan text with no LOCK. Two channels that can each bind is precisely how G1 arose. DF-4, by contrast, routes its LOCK-034 D2 change correctly through a charter LOCK (`plan:801`) — the correct pattern exists in-house. *Recommendation R4.*

**G8 — MEDIUM (CONFIRMED). Ratification identity proof is weaker at the constitutional layer than at the promotion layer.** Ledger ratification commits are unsigned (`git log --show-signature b7e147c`: none), executed "on the operator's explicit direction" possibly by the build agent; LOCK-030 am-001 demands a machine-verifiable web-flow signature for mere paper promotion (`LOCK-030_amendment_001…md:28-31`). *Recommendation R2(b).*

**G9 — MEDIUM (CONFIRMED). Phantom/reserved numbers:** CLAUDE.md:36 anchors a hard rule to "pending LOCK-033" which LOCK-035:20 declares unused (four-probe negative for any file); LOCK-047 (Data Validation Doctrine) remains reserved-but-unwritten while its substance accretes in am-002 A3 and §12A. *Recommendation R8.*

**G10 — LOW (CONFIRMED). charter.md vs charter.yaml reconciled only in a lint docstring** (`scripts/lint_quant_charter.py:4-12` vs LOCK-040:38-77, LOCK-041 "Amends: none") — a textbook silent supersession, coherent in practice. **G11 — LOW (CONFIRMED).** Inconsistent pinning of non-LOCK decision records (SHIP_RULE_YAML_PIN_2026-07-17 unpinned) and staged amendments invisible on main (am-004 exists only in the df-3 worktree).

### 3.2 Task sequence (§12A + §9–§13 arc) — **SOUND-WITH-CONDITIONS (A−)**

**T1 — HIGH (CONFIRMED). DF-2 silently assumes the strikes rewrite** — same defect as G1 seen from the plan side; additionally: an in-place byte rewrite of 2007–2026 partitions un-pins the replication substrate for every past and in-flight campaign (pre-Board replication replays at the pinned commit against the lake, `plan:842,551-562`) — R3 byte-stability existed precisely to keep the frozen panel reproducible. DF-3 (PR #292) already demonstrates the correct pattern: version bump under the R3′ guard + staged LOCK-048 am-004. DF-2 has no equivalent. *Top Risk #2, Recommendation R1.*

**T2 — MEDIUM (CONFIRMED). DF-4's chain-panel mitigation cannot apply to the 337 bars-derived sub-parts.** DF-4(a) computes sub-parts from Massive bars (vendor floor 2016-07, `plan:747`), so "aim the widest searches at the 19.47y chain panel" (`plan:801(d)`) is unactionable for the indicator family — it is structurally confined to the ≤10y panel under the LOCK-035 cumulative floor (`config/generated_multiplicity.yaml:35`). Omitted arithmetic: ~1,000 lifetime configs ÷ 337 sub-parts < 3 configurations per sub-part before permanent UNDERPOWERED. Finite-budget FDR and correlated-feature inflation literature applies [15][13][14]; K_eff/ONC must be the unit of account [9][10]. *Top Risk #4, Recommendation R10.*

**T3 — MEDIUM (CONFIRMED). Resume-gate wording drift.** The binding gate (`plan:803`) requires DF-1..DF-4 **plus** A3/R4-ON/A6-slice/DU-4; three prominent restatements (`plan:763-764`, `:793`, `:502-507`) say only "until DF-4" — a real misread channel for the plan's own zero-context-reader design (`plan:27`). *Recommendation R12.*

**T4 — LOW (CONFIRMED). Tainted pre-DF-1 trial disposition is open and touches the multiplicity floor's integrity.** 8 unpushed trial commits from the dishonest substrate (PROGRESS.md:11345-11353; dirty cemetery/ledger in git status). Dropping them would un-count configurations already run — a monotonicity violation that quietly lowers every future deflation floor [8][6]. *Recommendation R13.*

**T5 — LOW (CONFIRMED). DF-4(a)'s "indicators are already causal (IND-9)" overstates:** truncation-invariance proves transform causality, not input-side PIT (back-adjustment rewrites, delisting retention, as-of membership) — prior audit claim 3 applies with full force [70][71][75]; DF-3/PR#292's adjustment-invariance discipline is the template. *Recommendation R14.*

**Strengths (validated):** DF-0→DF-6 dependency ordering is correct; DF-1 landed adversarially verified with a non-vacuity proof (reverting the gate makes the trap test fail; PRs #290/#291); the pause is physically enforced (KILL file + launchctl bootout); the prior audit's #1 risk (controls named but not gate-bound) is **fixed** — DF-6 preconditions now bind and were independently re-verified as real, not already-satisfied theater (`gates.py:473/565` still lack `trial_sharpes`); DF-3 scoping matches both the audit conditions and the volatility literature [63][64][65]; the research→paper→live arc has no path by which capital is armed before a gated survivor + clean paper record + human signature (`plan:395-403,451-452,459-492,640-642`).

### 3.3 Research methodology (AFML gates) — **SOUND-WITH-CONDITIONS**

**M1 — HIGH (CONFIRMED). trial_sharpes → σ_SR path coded but inert at both gate call sites.** `deflated_sharpe` accepts `trial_sharpes` (`dsr.py:46,133-138`) but `gates.py:473` and `:565` pass only `trial_count`, so σ_SR falls back to estimation noise — the assumption that all N trials differ only by noise, which a heterogeneous LLM-mined grid violates; DSR becomes anti-conservative in the false-positive direction [1]. Per-trial Sharpes are already persisted (`campaign_runner.py:110-123`); consumption deferred to backlog E1 (`a1_pre_paper.py:353-359`). The fund's own plan calls σ_trial "the single viability decider" (`plan:844-846`). *Top Risk #3, Recommendation R9(a).*

**M2 — HIGH (CONFIRMED). Programme-wide multiplicity is ADVISORY-only for curated campaigns.** Curated campaigns gate at n_study=1 (`campaign_runner.py:403`); the LOCK-035 cumulative floor applies only `if campaign.generated` (`loop.py:799-830`); the global trial manifest is explicitly advisory (`a1_pre_paper.py:353-357`). A curated edge adjudicated after dozens of programme trials receives zero deflation from them — the unreported-trials failure mode [2][4][5]. The asymmetry rewards labeling an edge "curated." *Top Risk #3, Recommendation R9(b).*

**M3 — HIGH (CONFIRMED). Payoff-transport gap: evidence base is delta-hedged/straddle; traded payoff is defined-risk condors/verticals; R5 is built, un-run, non-binding** (`payoff_transport.py:29-38,104-117` `binding: false`; `model_risk_framework_sr26-2.md:68-70`). Cost transport alone can annihilate a genuine vol edge [58]; the surviving-net-of-cost evidence is for delta-hedged structures, not 4-leg condors [46]. *Top Risk #4 (merged with L2), Recommendation R11(a).*

**M4 — MEDIUM (CONFIRMED). CPCV purges by fixed 1% embargo only; t1 label-interval purging is an acknowledged TODO** (`cpcv.py:56-68,110`; `walk_forward.py:205`) — overlapping-label leakage risk for H2/H3 multi-week holds. **PBO/CSCV is faithful (`pbo.py:34-103`) but report-only** (`campaign_runner.py:159-221`), despite demonstrated discriminating power [3][11]. *Recommendation R11(b,c).*

**M5 — MEDIUM (CONFIRMED/PLAUSIBLE mix). LLM-amplified search multiplicity partially uncounted:** no K_eff machinery in src (grep negative — CONFIRMED); the hypothesis agent's considered-and-discarded candidates enter no manifest (CONFIRMED by design reading); the *net direction* of the two offsetting errors (raw-N overcounting vs uncounted implicit search + noise-σ fallback) is unquantified (PLAUSIBLE). [2][4][5][7] *Recommendation R9(c).*

**Strengths (validated):** DSR variance formula, E[maxSR] hurdle with Euler–Mascheroni term, and minBTL are line-faithful [1][2]; UNDERPOWERED-not-FAIL semantics prevent Type-II cemetery pollution [6]; the four-metric stack + drift-null binomial + HAC minimum-effect + BH-FDR + disjoint-OOS + replication + Wilson-80 paper kill rule structurally addresses all five pitfalls of Sharpe inference [12]; the honest soft spot (AUC/path-IC auto-pass as N/A for constant-edge rule-based triggers, `gates.py:407-411,504-505`) is disclosed — Board materials should name the reduced effective rule (Recommendation R15).

### 3.4 Architecture — **SOUND-WITH-CONDITIONS**

**A1 — CRITICAL (CONFIRMED). Local main diverged from origin/main and lacks the DF-1 gate.** Local `main` HEAD `43716e1` (8 ahead/2 behind; merge-base `075cd5c`); `git merge-base --is-ancestor 7b337d5 main` fails; `src/optionsr/agents/research/data_gate.py` absent from the main checkout (four-probe verified; present only in df-2/df-3 worktrees). The branch that produced the last 8 trial commits does not contain the guard the plan says ends SESSION-16-style false negatives (`plan:764,798`); working tree dirty (cemetery, MASTER_LOG). Contained only by the HARD-PAUSE. *Top Risk #1, Recommendation R13.*

**A2 — HIGH (CONFIRMED). Import-linter independence contract still encodes the retired v1 sleeve taxonomy;** H0–H3 books have no mutual-independence enforcement (`pyproject.toml:195-211` vs `:354-357` — drift, not ignorance). **A3 — HIGH (CONFIRMED). Layer chain covers 7 of 15 package roots;** `ingest` (now hosting substantive derivation + budget rails), `promotion`, `strategies`, `sims`, `features` are outside it (`pyproject.toml:180-191`). *Recommendation R16.*

**A4 — MEDIUM (CONFIRMED). Substrate documentation self-admittedly historical after the 2026-07-04 root-user bucket deletion; Object Lock NOT enabled** (`data_dictionary.md:3-7`; LOCK-045:59-62) — the deletion event itself demonstrates destructibility. **A5 — MEDIUM (CONFIRMED). Facade duality** (QueryLake "sole read-path" vs operative orats_lake/MirrorReader + 14 grandfathered boto3 clients; `query_lake.py:2-5`, `tests/test_lake_access_allowlist.py:7-14`). **A6 — MEDIUM (CONFIRMED). Retired semantics frozen in @stable_contract golden fixtures** ("IBKR account identifier", "One of the 12 strategy sleeves", `contracts.py:198,206,225`) plus first-run golden auto-write. **A7 — MEDIUM (CONFIRMED). Concentrated SPOFs:** one bucket (prefix-level isolation), one execution host, one writer principal, one human; mypy --strict on one file. [84][85] **A8 — LOW (CONFIRMED). Write-side manifests are never verified at read time** (`orats_lake.py` read path has no sha/verify; `strikes_transcode.py:600-605` writes them) [88][89]. *Recommendations R17–R19.*

**Strengths (validated):** nine import-linter contracts make the three-group boundary a checkable graph property, with the grimp-invisible residual honestly documented and covered by a runtime test [90]; PIT engineering (reader-enforced R9′ publication-time rail, split-convention and 100× IV landmines documented with numeric proofs, disclosed residual universe bias) exceeds institutional par [16]; R3/R3′/R4 write rails are deterministic, versioned, budget-capped with HALT-on-overrun [91][86][87]; broker safety is defense-in-depth (cert hard-assert with no bypass, `tastytrade_adapter.py:139-146`; Literal['paper'] Alpaca typing; dashboard read-only as import-graph law); contract change control is triple-gated (golden bytes + LOCK-diff CI + strict types) [92].

### 3.5 Literature / priors — **SOUND-WITH-CONDITIONS**

**L1 — HIGH (CONFIRMED, adjudicated down from CRITICAL — §2.2 item 2). LLM pretraining look-ahead contaminates hypothesis generation itself; preregistration does not immunize.** Existence is settled in the 2025–26 literature [20][21][22][23][24]; adaptive specification search manufactures significant backtests under martingale nulls [16]. Double hazard for OptionsRR: hypotheses on a ~19y panel encode Volmageddon/COVID/2022 knowledge, and the LLM's implicit in-context search is uncountable, so n_trials is a structural undercount. *Top Risk #3, Recommendation R9.*

**L2 — HIGH (CONFIRMED). No literature establishes net-of-cost edge for single-name verticals/condors.** Index option-writing benchmark alpha exists [40]; short-option Sharpe is severely conditioned by costs/margin [54]; the VRP is concentrated in the jump-tail [37], and buying wings sells back exactly that premium while paying 2–4 legs of spread; Baltussen-style cost erosion consumed all option-information-strategy profit outside the most liquid names [53]; the delta-hedged counterexamples [46][57] do not transport. The fund runs an unvalidated transport assumption. *Top Risk #4, Recommendation R11(a).*

**L3 — HIGH (CONFIRMED). Cross-sectional options predictability is robust GROSS, contested NET, and low-dimensional:** the true independent dimensionality of the option-surface feature space is likely single-digit [51][52][53] — most of the 337 sub-parts are redundant recombinations and overfitting fuel. *Recommendation R10(c).*

**L4 — HIGH (CONFIRMED). Delisting/survivorship is a live, asymmetric threat because the fund sells single-name downside** — the truncated tail is where a put-spread seller's losses live [70][71][72][73][74]. ORATS coverage of delisted underliers must be verified alongside Massive. *Recommendation R14; DU-4 already a DF-6 precondition (partial mitigation).*

**L5 — MEDIUM (CONFIRMED). Gamma-flow/GEX has no peer-reviewed empirical foundation** — preprint-tier and theoretical [59][60][61]; adjacent order-flow evidence exists [62] but is not GEX. Keep as exploratory confirmation features only. **L6 — LOW (CONFIRMED). Range-based RV upgrade is material, cheap, supported [63][64][66][67]** — already being delivered by DF-3/PR #292; standardize the estimator as a locked param so it never becomes a mined degree of freedom [68].

**Strengths (validated):** the short-premium orientation stands on the strongest empirical fact in options finance — the VRP is real, robust, international, jump-tail-concentrated [34][35][36][37]; VRP-as-timing is correctly down-weighted [38][41][42][43]; the "expect no survivor" prior matches the decay base rates precisely — 26%/58% OOS/post-publication decay [26], ~50% OOS retention [27], median 73% backtest→live Sharpe deterioration [28], backtest Sharpe R²<0.025 for OOS [29], average anomaly netting ~4bps/month [31]. High kill-rates are evidence the gate works; pressure to "find something shippable" is the failure mode.

---

## 4. TOP RISKS (ranked across all facets, deduplicated)

1. **CRITICAL — Execution-surface divergence (A1).** Local main lacks the DF-1 honest-data gate, carries 8 tainted trial commits, and the working tree holds uncommitted cemetery/ledger state. The only containment is the HARD-PAUSE. Any resume — accidental or deliberate — on this checkout re-opens the SESSION-16 false-negative regime. *Fix: R13 (rebase + preflight hard-assert), before anything else.*
2. **HIGH — DF-2 vs LOCK-048 am-002 R3 strikes conflict (G1+T1, dual-confirmed).** The plan directs an in-place rewrite a ratified LOCK forbids and the transcoder's own guard blocks; executing as written either breaches the LOCK (and un-pins every campaign's replication substrate) or stalls mid-build. No authorizing amendment exists anywhere. *Fix: R1 (am-005, versioned v2 layer — the DF-3 pattern), before any DF-2 build or S3 write.*
3. **HIGH — Multiplicity/look-ahead residual (M1+M2+M5+L1, merged).** Three compounding under-deflation channels: inert trial_sharpes (σ_SR = noise-only, anti-conservative), curated campaigns exempt from the cumulative floor, and uncountable LLM implicit search atop pretraining hindsight. The DF-6 precondition set closes the *sequencing* half (validated); the *evidence-class* half needs R9. This is the single most safety-critical methodology item in the fund.
4. **HIGH — Payoff-transport gap (M3+L2, dual-confirmed).** Every robust edge citation is delta-hedged/straddle; the traded structure is 4-leg defined-risk; R5 — the cheapest decisive experiment in the backlog — is built but un-run and non-binding. A survivor could reach the Board carrying an unvalidated transport assumption the literature gives real reason to doubt [58][53][54]. *Fix: R11(a).*
5. **HIGH — Ledger mutability + parallel ratification channel (G4+G7+G8, merged).** The manifest's history is rewritable, ratification commits are unsigned, and a second channel (master-plan ledger rows) has already retired a manifested LOCK. Together these undercut the fund's core evidentiary claim — and produced Risk #2. *Fix: R2+R4.*
6. **MEDIUM-HIGH — Indicator-family discovery budget (T2+L3, merged).** 337 bars-confined sub-parts × ~1,000 lifetime configs < 3 configs/sub-part; true feature dimensionality likely single-digit. An unrationed first campaign burns the family's statistical budget permanently. *Fix: R10.*
7. **MEDIUM — Fail-open enforcement surfaces (G2+G3).** lead-platform can rewrite its own firewall and the LOCK-integrity CI; the drift test is blind in exactly that direction; the granting section itself violates a ratified LOCK. *Fix: R5+R6.*
8. **MEDIUM — Survivorship on the short-put side (T5+L4).** Input-side PIT (delisted names in both Massive AND ORATS panels, back-adjustment policy) is not yet verified, and the payoff asymmetry concentrates the bias exactly where the fund loses money. Partially mitigated: DU-4 is already a DF-6 precondition. *Fix: R14.*

---

## 5. CONCRETE RECOMMENDATIONS (numbered; owner in brackets)

**Blocking — before DF-2 builds, any S3 write, or loop resume:**
- **R1 [operator + LOCK-048 am-005].** Stage and ratify am-005 resolving DF-2: ship the 39-column layer as a **versioned strikes schema-v2 dataset alongside byte-untouched v1** (the DF-3/PR#292 R3′ pattern), never an in-place rewrite; pin the 25 recovered columns' provenance; record per-campaign schema binding in `config/data_coverage.yaml`; edit plan §12A DF-2 to cite the amendment. Alternatively rescope DF-2 to additive-columns-only in the derived dataset.
- **R13 [operator].** Reconcile the execution surface: rebase local main onto `7b337d5`; add a loop preflight that hard-asserts the running checkout contains `data_gate.py` and is not behind origin/main; commit-or-discard the dirty cemetery/ledger state; and rule in the same sitting that **tainted pre-DF-1 trials remain counted** in the cumulative-configuration floor (results void, multiplicity spend not) — one line in the IND-10 or LOCK-035 amendment.
- **R9 [lead-platform + operator; LOCK amendment to LOCK-035/E1].** Close the deflation gaps: (a) wire `trial_sharpes` at `gates.py:473/565` with the σ_SR units-reconciliation blocking check; until wired, annotate every DSR as "estimation-noise σ_SR (lower-bound hurdle)"; (b) end the curated/generated asymmetry — apply a cumulative-campaigns n_study floor to ALL campaigns from the global manifest with the LOCK-036 fail-closed monotonic guard; (c) require the hypothesis agent to log candidate fan-out (considered, not just proposed) as an auditable multiplicity input; (d) adopt the evidence-class rule: pre-model-cutoff backtest evidence is a contaminated prior — only post-cutoff paper trading can upgrade a system past RESEARCH; consider cross-model disagreement as a cheap memorization screen [24].

**Before the first indicator campaign (IND-10 charter LOCK):**
- **R10 [operator, IND-10 LOCK].** Pre-commit the rationed design: (a) screen at CLUSTER level (21 pre-registered clusters, one champion sub-part each, K_eff-counted [9][10]); (b) hard per-campaign grid caps in the LOCK; (c) anchor on the literature-validated primitives (IV-RV gap, call-put IV spread, IV innovations, skew, vol-of-vol) and require sub-parts to show incremental value orthogonalized against them [51]; (d) strike/reword the "aim at the 19.47y chain panel" clause for bars-derived families and state the <3-configs-per-sub-part arithmetic so the operator ratifies knowing the real budget.
- **R11 [lead-a/b/c + operator].** (a) Run **R5 payoff transport now** — the cheapest decisive experiment — with pre-registered SURVIVES/ATTENUATED/DOES_NOT_TRANSPORT cutoffs, and LOCK a rule that no delta-hedged-evidence survivor reaches the Board without a structure-matched transport verdict; backtest both proxy and charter structures per signal and report edge retained; bias the roster toward index/ETF and top-liquidity names [53]. (b) Implement t1-based purging (AFML §7.4.2) before any H2/H3 meta-labeler trains through PurgedCPCV. (c) Pre-register ONE PBO threshold (the facets split 0.5 vs 0.2 — resolve by LOCK, not fiat) as a fifth gate leg or mandatory packet diagnostic for grid campaigns.
- **R14 [lead-infra + DU-4].** Verify delisted optionable symbols 2016–2026 exist in BOTH Massive bars and ORATS panels through delist dates; pin adjusted-vs-unadjusted input policy per indicator with an adjustment-invariance test class (the DF-3 template); make PIT universe membership a CI invariant.

**Governance repairs (short LOCK amendments, this cycle):**
- **R2 [operator].** Make ledger history verifiable: chain the manifest (each appended line hashes the previous state) or add a CI job diffing the manifest against its origin/main parent, failing on any removed/modified line absent a citing amendment; (b) require signed (GPG/SSH or web-flow) commits for anything touching `optionsr_logs/decisions/**`, matching the LOCK-030 am-001 standard; ban in-place edit+rehash — post-ratification changes are amendment files only; correct CLAUDE.md:146-147.
- **R3 [operator, one-line notes].** Rename the colliding identifiers: am-002's byte-stability rail vs the prior audit's "R3" (PBO/CPCV) vs "R3 HELD" (panel reuse) — one identifier, three referents, two binding.
- **R4 [operator, omnibus LOCK].** Inscribe the one-way rule: plan/ledger rows PROPOSE and RECORD; only LOCKs/amendments BIND changes to manifested LOCK status, data contracts, and standing-process gates. Retroactively ratify D56, the HARD-PAUSE, the 5-sleeve set-aside, and the 2026-07-22 directives in one short omnibus LOCK.
- **R5 [operator, LOCK-042 amendment].** Either re-legitimize CLAUDE.md's guild section as the Sense-2 build-time surface (superseding D3) or remove it and make the YAML canonical; make the drift test bidirectional (set-equality against a pinned spec).
- **R6 [operator, LOCK-040 §D4 addition].** Move `.claude/hooks/**` and `.github/**` to operator-only, or deny-glob `guild_hook.yml`, `lock_integrity.yml`, and the four check hooks for every guild — the enforcer must not be writable by the enforced [81].
- **R7 [operator].** Complete hermes's D5 ceremony in one PR (charter to main, BOARD-charter record, manifest pin, corrected lock_ref) + one sentence permitting authority_class correction via LOCK; ratify or re-issue LOCK-045/046 and delete the DRAFT allowlist from `lock-ratification-completeness.yml`; add the rule that no amendment ratifies against a non-ACTIVE base.
- **R8 [operator].** Fix CLAUDE.md:36 (cite LOCK-048 D2 or write LOCK-033 retroactively); write LOCK-047 consolidating am-002 A3 + §12A validation conditions + DU-4, or release the number with a sequence note.
- **R12 [any quant, docs PR].** One-line edits aligning the three "paused until DF-4" restatements (`plan:763-764,793,502-507`) with the true DF-6 precondition set.

**Architecture hygiene (non-blocking, this quarter):**
- **R15 [lead-platform].** Board-template sentence naming the effective gate when `auc_na_by_design` is true. **R16.** Add H0–H3 independence + the 8 unlisted package roots to import-linter; CI-assert every root appears in ≥1 contract. **R17.** Land the LOCK-047-era data-dictionary rewrite; enable Object Lock or cross-region replication; remove root-user operational access. **R18.** Documentation-only contract PR under a new LOCK fixing IBKR/12-sleeve descriptions; make golden first-run FAIL instead of auto-write. **R19.** Read-time partition verification (ETag/manifest sha vs coverage manifest, default-on for campaign runs); unify cache-invalidation across QueryLake/orats_lake and schedule retirement of the grandfathered boto3 baseline. Push am-004 (and all staged amendments) to main's `_staging/` so drafts are visible to auditors of main.

---

## 6. VALIDATED STRENGTHS (genuinely institutional-grade)

1. **The manifest verifies perfectly today** — 140/140 byte-for-byte — guarded by four dedicated CI workflows, and the amendment ceremony is explicit, repeatable, and self-documenting (am-003 supersedes ONE named condition with measured evidence: the R4 budget HALT fired at 100,001/100,000 and nothing degraded; am-002 records inter-track disagreements rather than silently resolving them — exceeding the documented-deviation standard [77]). The fix for §4 Risk 5 is chaining and signing, **not redesign**.
2. **The LLM-authority boundary is ahead of current practice:** LOCK-040 D6's NEVER table, LOCK-030 am-001's removal of every code path from research loop to registry write, LOCK-048's six-tool ephemeral-quant contract with code-enforced budgets.
3. **Precondition binding held:** the prior audit's #1 risk is fixed in the plan text — DF-6's gate now names A3/R4/A6-slice/DU-4 as hard preconditions, and this consolidation independently re-verified they are real and still unmet, not theater.
4. **DF-1 is the house verification bar:** fail-CLOSED cache-bypassed preflight, adversarial 4-lens hardening, end-to-end real-S3 verification, and a non-vacuity proof (reverted gate makes the trap test fail). Hold DF-2's build to exactly this bar.
5. **DSR/minBTL line-faithful [1][2]; UNDERPOWERED-not-FAIL semantics; the four-metric stack + BH-FDR + disjoint-OOS + replication + Wilson-80 kill rule** structurally answer the five Sharpe-inference pitfalls [12].
6. **Import-graph law, not convention:** nine contracts, the honest grimp-blind-spot disclosure with a covering runtime test, the UW-free research loop, the read-only discretionary branch [90].
7. **PIT engineering above par:** reader-enforced publication-time rail, documented split/IV landmines with numeric proofs, disclosed residual biases.
8. **Broker defense-in-depth:** cert hard-assert with no bypass path, credential cross-validation, Literal-typed paper venue.
9. **The economic core and the pessimistic prior are both literature-correct:** VRP harvesting at 20–120d horizons is the strongest-founded options edge [34][35][36][37]; "expect a survivor: NO" matches the decay base rates [26][27][28][29][31] — a pipeline that kills nearly everything is behaving correctly.
10. **DF-3/PR #292 is the model deliverable:** estimator triple from one adjusted OHLC source [63][64][66], version-bumped under R3′, staged amendment for ratification, alias-folded to avoid multiplicity inflation, a closed fail-open (A6) self-reported.

---

## 7. WHAT COULD NOT BE VERIFIED

- **S3/lake contents directly** (both this consolidation and the facets relied on repo-side manifests, the DF-1 verification narrative, and the prior audit's 11-agent lake confirmation).
- **Whether Massive bars and ORATS panels retain delisted underliers through delist dates** (DU-4) — open; now Recommendation R14 and a DF-6 precondition.
- **σ_trial's actual value** — still unmeasured (n=4 pathological); precisely why A6 gates DF-6.
- **The net direction of the offsetting multiplicity errors** (raw-N overcount vs uncounted implicit search) — unquantifiable until K_eff and fan-out logging exist.
- **Operator identity behind ledger ratification commits** — unsigned; only the author string attests (G8).
- **PR #292's runtime behavior** — audited from PR body, plan, and PROGRESS narrative; not executed (it is OPEN, not merged; "shipped" ≠ done).
- **Alpaca-paper → tastytrade-live fill transportability** — a completeness gap no facet covered (§2.3); unaudited, not verified absent.
- **Title↔URL pairing for a minority of Consensus records** supplied as unpaired lists by the literature facet — pairing below is positional where marked; exact pairings live in the facet records.
- **Connector disclosure:** Consensus and alphaXiv were available and used across facets; one Consensus query (minimum backtest length under multiple trials) was rate-limited and not re-run — the minBTL claim rests on the prior audit's line-by-line verification of `minbtl.py` against [2]. Canon-named (not connector-retrieved this run): [2][66][75][81] and the PBO-2015 mention in §3.4 — all canonical, marked lower-confidence per protocol.

---

## 8. REFERENCES

*Multiplicity, backtest validity, and inference*
1. Bailey & López de Prado (2014), "The Deflated Sharpe Ratio", J. Portfolio Management — https://consensus.app/papers/details/378afd063fd15487a4fcb21af0850767/
2. Bailey, Borwein, López de Prado & Zhu (2014), "Pseudo-Mathematics and Financial Charlatanism" (False Strategy Theorem), Notices of the AMS — https://consensus.app/papers/details/11ac7861e83a581d8439f77fdbb35caa/
3. Bailey, Borwein, López de Prado & Zhu (2016), "The Probability of Backtest Overfitting", J. Comp. Finance — https://consensus.app/papers/details/f5ef21e8509b544fba76ccc9aa2de55c/
4. Harvey & Liu (2015), "Backtesting", J. Portfolio Management — https://consensus.app/papers/details/26c79e6752075f64842d5bd2e1a67f72/
5. Harvey, Liu & Zhu (2016), "… and the Cross-Section of Expected Returns", Rev. Financial Studies — https://consensus.app/papers/details/3568af295ac75e38b7e082106da51311/
6. Harvey & Liu (2020), "False (and Missed) Discoveries in Financial Economics", J. Finance — https://consensus.app/papers/details/ffbf7057f48e5d65b7507d5d9200ebe2/
7. Harvey & Liu (2020), "An Evaluation of Alternative Multiple Testing Methods", Rev. Asset Pricing Studies — https://consensus.app/papers/details/0b909de8bb8a51b7a451c79e7eaef4cf/
8. López de Prado (2018), "A Practical Solution to the Multiple-Testing Crisis in Financial Research" — https://consensus.app/papers/details/a1a33982cc375ca7bfe9a4d3352559de/
9. López de Prado & Lewis (2019), "Detection of false investment strategies using unsupervised learning" (correlation-cluster K_eff), Quant. Finance
10. Andrews (2023), "A Practitioner's Guide to the Optimal Number of Clusters Algorithm" — https://consensus.app/papers/details/4bd802da17075375aa19beb3dd29181b/
11. Arian et al. (2024), "Backtest overfitting in the ML era", Knowledge-Based Systems — https://consensus.app/papers/details/74befee8949a5747b0839780019057a5/
12. López de Prado, Lipton & Zoonekynd (2026), "Sharpe Ratio Inference: A New Standard" — https://consensus.app/papers/details/a5bf04463c2f5b8e8d1a6b474c79443f/
13. Benjamini & Yekutieli (2001), FDR control under dependency, Annals of Statistics — https://consensus.app/papers/details/a274ce81e9d8570c87a2706811fb1f28/
14. Kanduri et al. (2025), intra-correlation inflates false discoveries under BH, Genome Biology — https://consensus.app/papers/details/43100b65051b5266bbff24bcc85ae76f/
15. "Finite Resources FDR Control in Structured Hypothesis Spaces" (2026) — https://www.alphaxiv.org/abs/2606.15393
16. "Spurious Predictability in Financial Machine Learning" (2026) — https://www.alphaxiv.org/abs/2604.15531
17. Zhu (2021), empirical-Bayes hurdles; 18. Chen & Zimmermann (2019), "Publication Bias and the Cross-Section of Stock Returns", RAPS; 19. Chen (2022), raised t-hurdles weakly identified, Mgmt Sci — Consensus records as supplied by the literature facet (pairing positional): https://consensus.app/papers/details/ce725e9d01e350deaefa6adee78aec92/, https://consensus.app/papers/details/9b475963b82a526097fc2540b9fa6afb/, https://consensus.app/papers/details/f1abe31478975c09bc00922b1c1a85f7/, https://consensus.app/papers/details/5cf635af458c5d7fbd88900cb4a89036/

*LLM look-ahead and safe alpha discovery*
20. "Summoning the Oracle to Slay It: Mitigating Look-Ahead Bias in Financial Backtesting with LLMs" (2026) — https://www.alphaxiv.org/abs/2605.24564
21. "HindsightBench" (2026) — https://www.alphaxiv.org/abs/2607.18867
22. "Look-Ahead-Bench" (2026) — https://www.alphaxiv.org/abs/2601.13770
23. "DatedGPT" (2026) — https://www.alphaxiv.org/abs/2603.11838
24. "MemGuard-Alpha" (2026) — https://www.alphaxiv.org/abs/2603.26797
25. "Hubble: LLM-Driven Agentic Framework for Safe Alpha Factor Discovery" (2026) — https://www.alphaxiv.org/abs/2604.09601

*Alpha decay and survivor calibration*
26. McLean & Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?", J. Finance — https://consensus.app/papers/details/91c15861c4fc5b96bc84c44174fcd8ec/
27. Falck, Rej & Thesmar (2022), "When do systematic strategies decay?", Quant. Finance — https://consensus.app/papers/details/3f132ae86a2158c7880b6d253774e670/
28. Suhonen, Lennkh & Perez (2017), "Quantifying Backtest Overfitting in Alternative Beta Strategies", JPM — https://consensus.app/papers/details/df15834241b85f16a52df4f546753386/
29. Wiecki et al. (2016), "All That Glitters Is Not Gold", J. Investing — https://consensus.app/papers/details/cbf1b88914f55668987babb345905af4/
30. Jacobs & Müller (2020), post-publication decay is a US phenomenon, JFE — https://consensus.app/papers/details/eae18571c78b55a8b4cc1738688b7200/
31. Chen & Velikov (2020), "Zeroing In on the Expected Returns of Anomalies", JFQA — https://consensus.app/papers/details/1b9890ae7d465ddb99736db894bd3b79/
32. Pénasse (2022), "Understanding Alpha Decay", Mgmt Sci — https://consensus.app/papers/details/9c865587c4bc525a81e07389f533b808/
33. Azevedo et al. (2024), nonlinear ML combinations retaining net alpha — https://consensus.app/papers/details/b14f51e7be805786b4181f397894849c/

*Variance risk premium and options predictability*
34. Carr & Wu (2009), "Variance Risk Premiums", RFS — https://consensus.app/papers/details/aa330c81450d5cf6b34212059cd0fbb0/
35. Bollerslev, Tauchen & Zhou (2009), RFS — https://consensus.app/papers/details/ec54a04e5a2f5bdb8ead82d72efcb84b/
36. Bollerslev, Marrone, Xu & Zhou (2011), JFQA — https://consensus.app/papers/details/9f2114c61fb25334841c1db9e505544d/
37. Bollerslev, Todorov & Xu (2014), jump-tail VRP, JFE — https://consensus.app/papers/details/5342ae0976fe5647aa93e50b3074a70d/
38. Pyun (2019), VRP timing weak OOS, JFE — https://consensus.app/papers/details/cf34b59353455cc5a33bb0fa99a7f02c/
39. Byun et al. (2018), OOS VRP predictability across asset classes, J. Futures Markets — https://consensus.app/papers/details/8009c3e7124459bcb850a55efda3b30d/
40. Black & Szado (2022), CBOE option-selling benchmark indices — https://consensus.app/papers/details/3ecb54e23eab53a499f32d09b7be787f/
41. Kuang et al. (2023), state-dependent VRP decay, Applied Economics Letters; 42. Azimi et al. (2026), plain VRP fails in recent data, Finance Research Letters; 43. Papagelis et al. (2025), overnight VRP concentration, JFM — https://consensus.app/papers/details/de14e99c87525872b1e7f6ed163539a2/ (remaining pairings preserved in facet record)
44. Bakshi & Kapadia (2003), "Delta-Hedged Gains and the Negative Market Volatility Risk Premium", RFS — https://consensus.app/papers/details/a5554d9ab6af5078a188ca0cc34d6a46/
45. Cao & Han (2013), idiosyncratic vol and delta-hedged returns, JFE — https://consensus.app/papers/details/7a10ffdf3e705c9ab150f5dc63f4b2d6/
46. Cao, Goyal et al. (2017), "Option Return Predictability", RFS — https://consensus.app/papers/details/0dafce41f1e3521b8590bb0b342400f7/
47. Goyal & Saretto (2009), RV-IV straddle spreads, JFE — https://consensus.app/papers/details/ee2f68ff9d245143b15c8d369335bedd/ (positional)
48. Ruan (2019), vol-of-vol, J. Financial Markets — https://consensus.app/papers/details/fa6b2381ce045066a0cfb3e729090afb/ (positional)
49. Bali & Hovakimian (2009), Mgmt Sci — https://consensus.app/papers/details/ac43fe9c863552d5b298e6f027abf400/ (positional)
50. An et al. (2014), J. Finance — https://consensus.app/papers/details/2b64588090c85ae8a90785c91765c49b/ (positional)
51. Neuhierl et al. (2025), incremental option characteristics, Mgmt Sci — https://consensus.app/papers/details/5ade8e656af453229038ed5f7a7659bd/ (positional)
52. Zhang et al. (2024), FX options characteristics → 3 factors, Rev. Finance
53. Baltussen et al. (2012), cost consumption of option-information strategies, FAJ — https://consensus.app/papers/details/858b89720f7458ada30e0fe51b8ba36a/ (positional)
54. Santa-Clara & Saretto (2009), "Option Strategies: Good Deals and Margin Calls" — https://consensus.app/papers/details/f2704c91a8d85eae9eb3cfe896afb071/ (positional)
55. Perz (2024), 0DTE SPX iron condors — https://consensus.app/papers/details/07edc9db87e957b19b08c4c91b59ee3a/ (positional)
56. Niblock (2017), single-stock condors — https://consensus.app/papers/details/f1fa8c83af675952830fc0b359f9b262/ (positional)
57. Xu et al. (2025), cost-resilient IV-mispricing signals, JFM
58. Bhat (2021), short-vol profits vanish net of bid-ask, Global Business Review — https://consensus.app/papers/details/223b89b3581656348160697580e1a809/

*Gamma / dealer flow*
59. "Beta-Dependent Gamma Feedback and Endogenous Volatility Amplification in Option Markets" (2025) — https://www.alphaxiv.org/abs/2511.22766
60. LLM-methodology GEX testbed (2025) — https://www.alphaxiv.org/abs/2512.17923
61. Cont et al. (2022), "Option Volume Imbalance" — https://www.alphaxiv.org/abs/2201.09319
62. Chordia et al. (2020), "Index Option Trading Activity and Market Returns", Mgmt Sci — https://consensus.app/papers/details/c6c3a9f0d1c55f608c8320caeb1e3dee/

*Realized-volatility estimation*
63. Garman & Klass (1980), J. Business — https://consensus.app/papers/details/0e580f56f4fd5df1a64a25f62ea9f11b/
64. Shu & Zhang (2006), J. Futures Markets — https://consensus.app/papers/details/40f01f0e669c5e638724f6a6ecce4e85/
65. Molnár (2012), Int. Rev. Financial Analysis — https://consensus.app/papers/details/8478b832566158a086b6f23ad2468f97/
66. Yang & Zhang (2000), drift/overnight-robust OHLC estimator (canonical; surfaced via derivative works)
67. Raju et al. (2017), Applied Economics — https://consensus.app/papers/details/8541d25b8ffc5ad092a7103e6093a09b/ (positional)
68. Parkash et al. (2018), estimator choice flips conclusions — https://consensus.app/papers/details/16fb3178fd9d57ca9f25ee9bbd02b787/ (positional)
69. Alizadeh, Brandt & Diebold (2002), J. Finance

*Delisting / survivorship*
70. Shumway (1997), "The Delisting Bias in CRSP Data", J. Finance — https://consensus.app/papers/details/8a726f253774536482f55e4e75289a3a/
71. Shumway & Warther (1999), J. Finance — https://consensus.app/papers/details/81222fbcae355b51a47603a0055dc6c4/
72. Beaver, McNichols & Price (2007), JAE — https://consensus.app/papers/details/4e5c3b93ba3351449fa241fcecb32a53/ (positional)
73. Boynton & Oppenheimer (2006), J. Business — https://consensus.app/papers/details/4bc3d30a64e05ecc8508990095652d0e/ (positional)
74. Ranse (2026), survivor-only backtesting overstatement — https://consensus.app/papers/details/efc208bf0822533aba484c73787a83b0/ (positional)
75. Brown, Goetzmann, Ibbotson & Ross (1992), "Survivorship Bias in Performance Studies", RFS (via prior audit)

*Preregistration / governance*
76. Claesen, Gomes, Tuerlinckx & Vanpaemel (2021), "Comparing dream to reality…", Royal Society Open Science — https://consensus.app/papers/details/c7d95eb4659b5646b39b7670cefa88d8/
77. Willroth et al. (2024), "Best Laid Plans: A Guide to Reporting Preregistration Deviations", AMPPS — https://consensus.app/papers/details/e9a3dbb34ccb5adeaa09e782d9f3d5fd/
78. Lakens (2024), "When and How to Deviate From a Preregistration", Collabra: Psychology — https://consensus.app/papers/details/9f14398ef3285f55b103d7989f0f9bfa/
79. Hardwicke & Wagenmakers (2023), Nature Human Behaviour — https://consensus.app/papers/details/67f6e48f7a2d568590e3488f4b83c4c3/
80. van den Akker et al. (2024), Psychological Methods — https://consensus.app/papers/details/042232d9abd55720b31dd4c3d5e649ee/

*Security, reproducibility, determinism*
81. Saltzer & Schroeder (1975), "The Protection of Information in Computer Systems", Proc. IEEE (canonical; named from knowledge, not connector-retrieved)
82. Bellare & Yee (1997), "Forward Integrity For Secure Audit Logs" — https://consensus.app/papers/details/d8461daa7b6c51618a6a40b0f899a21c/
83. Crosby & Wallach (2009), "Efficient Data Structures For Tamper-Evident Logging" — https://consensus.app/papers/details/ec9fa840998950a18864a6c11bdb5147/
84. Stodden et al. (2016), "Enhancing reproducibility for computational methods", Science
85. Ziemann et al. (2023), "The five pillars of computational reproducibility"
86. Beaulieu-Jones & Greene (2017), continuous analysis, Nature Biotechnology
87. Trisovic et al. (2021), large-scale study on research code execution, Scientific Data
88. Uehlein et al. (2026), "From Code to Figure: A FAIR-Aligned Data Provenance Chain"
89. Pritchard et al. (2024), "Formal Definition and Implementation of Reproducibility Tenets for Computational Workflows"
90. "Look-Ahead-Freedom as Temporal Non-Interference" (2026) — https://www.alphaxiv.org/abs/2607.04958
91. "Implementation Risk in Portfolio Backtesting: A Previously Unquantified Source of Error" (2026) — https://www.alphaxiv.org/abs/2603.20319
92. "From Accuracy to Auditability: A Survey of Determinism in Financial AI Systems" (2026) — https://www.alphaxiv.org/abs/2605.23955

---

*End of consolidated audit. Facet-level records (verbatim findings, full evidence trails, and unpaired citation lists) are preserved in the commissioning workflow's transcript and should be committed alongside this report if the Board requires the raw layer.*

---

## ADDENDUM A — R11(c) / R9(d) corrections and evidence (appended 2026-07-23)

*Appended, not edited: no line above this marker is altered. Filed by the
governance-remediation session while preparing the operator decision packet at
`optionsr_logs/decisions/_staging/JUDGMENT_DECISION_PACKET_2026-07-23.md`. Every
line reference below is verified against `c3f4d85`. Corrections belonging to
recommendations other than R11(c)/R9(d) are out of this addendum's scope.*

**A.1 — Stale citation in M4.** M4 (line 94 above) cites report-only PBO at
`campaign_runner.py:159-221`. At `c3f4d85` the block is **163–228**: the
explanatory comment begins at `:163`, `def _grid_pbo` is at `:177`, the function
ends at `:228`, and the single call site is `:700`. The companion citation
`pbo.py:34-103` is correct (`compute_pbo` spans exactly those lines).

**A.2 — R11(c) is posed without the empirical record that already exists.** Six
real CSCV PBO values have been produced by this repo's own GENERATED grid
campaigns and none is cited anywhere in this audit: 0.000000, 0.047619,
0.333333, 0.500000, 0.666667, 0.849206, at `n_configs` 3–4 and `n_days` 4–1899.
They are transcribed with per-file sha256 in
`optionsr_logs/decisions/_staging/PBO_OBSERVATIONS_2026-07-23.json`. **Their
source artifacts are excluded from git** by the per-clone rule
`.git/info/exclude:35` (`optionsr_logs/research/`), which is presumably why the
audit missed them — and is itself worth recording, since the fund's only
empirical PBO record is currently uncommitted and exists on one machine.

**A.3 — CSCV PBO is not a well-defined test at the grid widths this fund runs.**
`pbo.py:94` scores the in-sample winner's OOS relative rank over only `n`
admissible ranks and `pbo.py:97` counts a loss at rank ≤ 0.5, so the NULL CENTRE
alternates with the parity of `n`: ~0.33 at n=3, ~0.49–0.51 at n=2,4,6,8.
Measured against the repo's own `compute_pbo` at 5000 replications
(`scripts/research/pbo_null_calibration.py`, seed 20260723, T=150; output
committed at `optionsr_logs/decisions/_staging/PBO_NULL_CALIBRATION_2026-07-23.json`;
binomial standard error ≤ ±0.007), a pure null passes "PBO ≤ 0.5" **76%** of the
time at n=3 and **51%** at n=4. The best signal-vs-noise separation (Youden J)
measured at any width, for either candidate threshold, is **0.29**. Adjudicating
"0.5 vs 0.2" without this risks ratifying a threshold that is near-vacuous on
exactly the campaign shapes the fund produces.

**A.4 — R9(d) is written as if no post-model-cutoff machinery exists. It does.**
`src/optionsr/agents/research/lookahead.py` implements a post-cutoff subsample
probe (`:300`) and a parametrization-brittleness probe (`:441`), with a reusable
entry `run_lookahead_harness` (`:638-646`), an operator-owned config
`config/model_knowledge_cutoffs.yaml` (`lookahead.py:108`; `config:39 owner:
"operator"`) and a CLI driver `scripts/research/llm_lookahead_probe.py`. It is
CLI-only and report-only, wired into no loop, gate or promotion path. Stated
precisely: this audit uses the phrase "post-cutoff" **twice** (lines 26 and 144
— line 144 is R9(d) itself) and "look-ahead" **seven** times, but never names
`lookahead.py`, `run_lookahead_harness`, or `config/model_knowledge_cutoffs.yaml`
(`grep -ic lookahead` → 0; `grep -ic run_lookahead_harness` → 0; `grep -ic
model_knowledge_cutoffs` → 0). **R9(d) is therefore a wiring-and-policy request
against machinery that already exists, not a build request** — which changes the
option set materially and makes the cheap options far cheaper than this audit
implies.

**A.5 — R9(d) has a blocking wiring defect not visible from the audit's
vantage.** Any deterministic evidence-class label computed on the reporting path
would be permanently the most-conservative class:
`a1_pre_paper._generating_model_and_cutoff` (`:261-290`) resolves the cutoff
ONLY from `models/registry.yaml` (`:281`, `:285`), where `knowledge_cutoff` does
not exist (`grep -n knowledge_cutoff models/registry.yaml` → rc=1);
`config/model_knowledge_cutoffs.yaml` has exactly ONE consumer under `src/`
(`lookahead.py:108`); and `a1_pre_paper.py` never imports `lookahead`. Extending
the registry is not the fix — `registry_guard.yml:45-48` requires a
`Signed-off-by: promote.py` trailer on any commit touching it.

**A.6 — Both LLM look-ahead controls are grid-only, on the same campaign
class.** `_grid_pbo` runs only on the grid path (`campaign_runner.py:700`) and
`lookahead.select_cell` raises `"campaign artifact has no grid block"` on a
single-threshold artifact (`lookahead.py:586`). Curated single-threshold
campaigns get NEITHER control. This is the same structural hole as M2 (line 90
above) and should be treated as one finding, not two.

**A.7 — Scope correction on R9(d)'s filing.** R9 is filed as "LOCK amendment to
LOCK-035/E1" (line 144 above). LOCK-035 governs how `n_study` is sourced for the
generated family and disclaims gate math. The evidence-class rule is a
PROMOTION-AUTHORITY rule and belongs against LOCK-030 (self-promote to paper)
and LOCK-034 (Charter-v2 status ladder). Filing it against LOCK-035 would put a
promotion ceiling inside a multiplicity record.

**A.8 — R11(c) omits the standing ruling it would overturn.** No LOCK has ever
made any PBO binding. The standing ruling is **LOCK-025 §D5**, which DEMOTED the
single-strategy PBO proxy to informational
(`LOCK-025_phase0_gate_hardening.md:76`) and described the CSCV version as
merely "available" (`:83-84`); LOCK-027 never mentions PBO
(`grep -ic pbo LOCK-027_validation_recalibration.md` → 0). Any binding PBO leg
must name LOCK-025 §D5 in its `Amends:` line or it partially contradicts a
ratified record without saying so.

**A.9 — R11(c) omits a live doctrine/code divergence.**
`docs/manual/OptionsRR_CLAUDE_MANUAL.md:375` pins PBO to "the same 6×2
partition" (C(6,3)=20 splits) while `pbo.py:62` uses `S = max(2, min(10, T //
2))` → 252 splits at T ≥ 20. Manual `:85` simultaneously says a strategy
skipping any AFML stage "cannot be promoted no matter how good they look on a
notebook". Whichever PBO option is ratified must resolve this, or the manual and
the code stay in unacknowledged conflict.

**A.10 — A strict reading of R9(d) collides with a live registry entry.**
`models/registry.yaml:36 regime_v0_1_0` sits in `current_paper` (`:35-36`) under
`lock_ref: LOCK-006` (`:45`). It is a REGIME-CLASSIFIER infrastructure model,
not an alpha system. Any ratified evidence-class text needs an explicit
infrastructure-model carve-out or it reads as an implicit demotion of a model
that was never an alpha system.

*End of Addendum A.*
