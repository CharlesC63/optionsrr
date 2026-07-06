# Claude Code audit — OptionsRR M0→M4 ORATS-from-M1 rescope

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Mode:** READ-ONLY, code-grounded second opinion. No files modified, no commits, no scripts executed, no subagents, no S3, `optionsr_logs/` untouched.
**Repo state audited:** `main` @ `ba6e973a12966ec8468096a8039a7f8816c0a267`. Working tree clean except two untracked files (`claude_code_audit_prompt_RESCOPE_ORATS.md`, `fugu_audit_prompt_RESCOPE_ORATS.md`).
**Auditor advantage used:** direct repo grep/read, git history, and prior-audit memory (the 2026-06-23 six-dimension audit, obs 8281–8287, which actually *executed* the CI checks I am barred from running here).

---

## ⚠️ Scope caveat — what I could NOT read

The campaign artifacts the prompt lists (the rescope addendum `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md`, the equity-only memo, the five `expert_audit_v2_*.md`, and crucially **`expert_audit_v2_synthesis.md`**) live in `/home/user/workspace/` — which **does not exist on this machine** (`~/workspace` and `/home/user/workspace` both absent). LOCK-043 itself confirms this is where they live (it cites `/home/user/workspace/intrinio_audit/*` as supporting evidence, LOCK-043:12–18).

**Consequence:** I cannot read the v2 synthesis's exact "7 new RED-or-near-RED items," nor the memo's exact §4 forward-compat conditions, verbatim. Where the prompt asks me to ground-truth *the memo's wording*, I instead ground-truth **the repo against what the prompt quotes/summarizes from the memo** and against the LOCKs. Category D's 7 items are therefore **reconstructed** from (a) the prompt's explicit hints, (b) LOCK-043's own K-debt, and (c) the prior audit. I flag every inference. This is the honest limit of the audit; everything else below is direct code.

---

## 1. Repo reality (Category A — code-quoted)

### A.0 — Headline: LOCK-043 is 100% paper. None of its code exists.

This dominates everything. LOCK-043 enumerates exactly four sole-writer scripts plus a read tool, a service dir, and a gate. **Every single one is missing at `ba6e973`:**

| Artifact LOCK-043 mandates | LOCK-043 ref | Exists? |
|---|---|---|
| `scripts/compute_regime_state.py` | §R, §7.6 | **MISSING** |
| `scripts/backfill_intrinio_stocks.py` | §I.stocks, §7.6 | **MISSING** |
| `scripts/backfill_intrinio_options.py` | §I.options, §7.6 | **MISSING** |
| `scripts/backfill_intrinio_indices.py` | §I.index, §7.6 | **MISSING** |
| `src/optionsr/research/data/query_intrinio.py` | §Q | **MISSING** (`src/optionsr/research/` does not exist) |
| `src/optionsr/research/regime/` | §R | **MISSING** |
| `src/optionsr/gate/static_checks/no_intrinio_in_ladder_v1.py` | §Q | **MISSING** (`src/optionsr/gate/` does not exist) |
| `src/optionsr/ladder/` (the path §Q's gate scans) | §Q | **MISSING** (ladder lives at `src/optionsr/agents/broker/`) |
| `agents/regime/state.json` | §R, §7.6 | **MISSING** |
| `optionsr_logs/decisions/indicator_correction_yang_zhang_volatility_v1_intrinio_repin.md` | §R, K23 | **MISSING** |

### A.1 — The "7 Intrinio backfill scripts / dead stubs forwarding into never-built `optionsr.intrinio.*`" claim is **false**.

There are **zero** Intrinio scripts and **zero** `optionsr.intrinio.*` (or `optionsr.research.*`) modules. The only two tracked files that mention Intrinio at all are:

```
data/static/intrinio_sector_allowlist.yml          # the one real artifact LOCK-043-am-1 created
optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md
```

`git grep -il "intrinio" -- src/ scripts/` returns **nothing**. So whatever state the memo/auditors described ("7 dead stubs") is not `main` — it is an imagined, a worktree, or an unmerged branch. On `main` the Intrinio script count is **0**, not 7, and they are not "dead stubs forwarding into a never-built module" — they were never written.

### A.2 — `compute_regime_state.py` Intrinio-gate "startup abort": the file doesn't exist; the real regime service has no such gate.

The memo's "startup abort" is a real *specification* — LOCK-043 §R:79 says verbatim:

> "The regime service has a startup guard that aborts if the re-pinning artifact is absent."

But that guard was specified for `scripts/compute_regime_state.py`, **which does not exist**. The *actual* committed regime service is `src/optionsr/agents/regime.py`, and it has **no Intrinio dependency of any kind**. It loads an HMM + LightGBM bundle from S3 via the `models/registry.yaml` pointer `current_paper.regime_v0_1_0` and builds its 7-feature vector from `MarketState` (VIX/GEX/SPY), `regime.py:579–588`, `:621–631`. There is no `import intrinio`, no re-pin check, no Yang-Zhang gate. The memo's claim is doubly unfounded: wrong file, and the right file has no gate.

The whole §R gate chain is unbuilt **transitively**: `compute_regime_state.py` (missing) → guarded by a yang_zhang re-pin artifact (missing) → which re-pins `tests/test_yang_zhang_volatility_v1.py` (missing) → against `query_intrinio_stocks` (missing) → reading `backfill_intrinio_stocks.py` output (missing). And the indicator at the root of the chain, `yang_zhang_volatility_v1.py`, **exists nowhere** — `git ls-files | grep yang_zhang` is empty. The only vol indicator in the tree is `src/optionsr/indicators/ts_vrp.py`.

### A.3 — Script-identity ambiguity (`backfill_massive.py` vs `backfill_massive_lake.py`): **CONFIRMED, and worse than framed** — it's three scripts and two buckets.

| Script | Target | Auth |
|---|---|---|
| `scripts/backfill_massive.py` | **S3** `s3://optionsrr-data-569016464204/historical/massive/` (indices + equities) | LOCK-014 v2 (`backfill_massive.py:1–7`) |
| `scripts/backfill_massive_lake.py` | **local disk** `data/cache/massive_lake/historical/` (134-ticker, day_aggs) | `backfill_massive_lake.py:1–18` |
| `scripts/backfill_massive_bars.py` | the `s3://optionsrr-massive-bars-569016464204` lake | PR-MASSIVE-BARS-LAKE (`b36320b`) |

Three scripts, similar names, three destinations. And the canonical *live* bucket per LOCK-029 — the bars lake `optionsrr-massive-bars-569016464204` — is **declared dormant** by LOCK-043 D34/D11 (LOCK-043:300–304, 382). So any "Massive top-up run" is (a) ambiguous across three scripts and two S3 buckets, and (b) doctrinally frozen during dormancy. A memo that says "just run the Massive backfill" is under-specified by a factor of three.

### A.4 — Pre-existing ORATS code: **the auditors' assumption that none exists is flatly wrong.** ORATS is the *most* built-out vendor layer.

```
scripts/backfill_orats.py            # sole writer to s3://optionsrr-orats-569016464204/, 13 sources, LOCK-012
scripts/probe_orats_s3.py, probe_orats_tables.py
src/optionsr/ingest/orats/{manifest,paths,pullers,schemas,universe}.py
src/optionsr/data/orats_lake.py
src/optionsr/data/historical/{_orats_base,orats_cores,orats_gex_proxy,orats_gex_real,orats_darkpool_proxy}.py
src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py
```

`backfill_orats.py:1–6` calls itself the "sole legal writer to `s3://optionsrr-orats-569016464204/historical/`" with 13 sanctioned sources. This is a **re-activation + buy + re-point** problem, not a greenfield build. The rescope's framing of ORATS as a forward-pull of *new* M1 capability badly understates what already exists. The real work is: buy the EOD bulk, run the existing (dormant) ingest, and close the two known ORATS coverage gaps already journaled in `config/data_coverage.yaml:22–47` (`orats-summaries-2025-05-06` never harvested; `orats-iv-fcst-ratio-blind-tail`).

### A.5 — L1–L6 ladder state: drafted as scaffolding under `agents/broker/`, **not** under `src/optionsr/ladder/`.

The ladder is `src/optionsr/agents/broker/`: `intent.py` (L1, #168), `sizing.py`+`sizing_rules.py` (L2, #169), `alpaca_adapter.py`+`tastytrade_adapter.py` (L4, #167), `reconciliation*.py`+`account_state.py` (L5, #170), `../monitor.py` (L6), `../regime.py` (regime service). L3 Risk and L6 Monitor build were **paused** (LOCK-043:337). LOCK-043 §Q's static gate targets `src/optionsr/ladder/` — **a path that does not exist** — so even if built per spec it would scan an empty/absent directory and silently pass. The rescope inherits this wrong-path bug.

### A.6 — The "~100 untracked files" claim is **false** for `main` @ `ba6e973`.

`git status` shows exactly **two** untracked files, both audit prompts. The src tree is clean (`git status --porcelain src/` empty). Notably, the prior audit's "9 untracked dup files in `agents/broker/` (`alpaca_adapter 2.py`, etc.)" (obs 8286) is **no longer reproducible** — those are gone. So either the ~100-file count came from a dirty worktree the memo author was sitting in, or it is stale. On the canonical branch it is wrong by ~50×.

---

## 2. Doctrine grounding (Category B — LOCK-quoted)

### B.1 — LOCK-042 advancement-gate carve-out: **genuinely absent — because LOCK-042 has nothing to do with the gate.**

I read LOCK-042 in full. It is a **labels + docs retirement** of the guild org-unit and nothing else — D1 (scope), D2 (move `docs/guilds/` to archive), D3 (rename CLAUDE.md `## Guild allow/deny` → `## Authority & write_scope`), D4 (relabel 3 config `Owner:` headers), D5 (glossary), D6 ("does **not** rename or move any file in `src/`… No code changes"), D7–D11. The word "advancement," "gate," "AUC," "DSR," "ship rule," and "carve-out" appear **zero times**. LOCK-042:190 is explicit: *"LOCK-042 is a **labels + docs** retirement. It carries no enforcement code of its own."*

So if the Risk+Gov RED was "LOCK-042 contains no advancement-gate carve-out," that is **trivially confirmed but mis-aimed** — you would never expect one there. The dormancy-period *gate* logic that a carve-out would express actually **does exist**, but in LOCK-043, not LOCK-042: LOCK-043's "Dormancy-period gate operability" section (LOCK-043:329–335) states the LOCK-040-am-1 §A3 correlation gate is *"vacuously satisfied"* during dormancy (zero deployed strategies, zero live PnL) and the replacement-candidate path is *"structurally inert."* That is the de-facto carve-out. The RED finding looked in the wrong LOCK.

### B.2 — LOCK-040 am-1 research_governance: quants self-generate; **multi-quant-concurrent**, not single-sequential. Operator picks the *family*, not the *strategy*.

LOCK-040-am-1 is **ACTIVE** (`:3`, "Ratified by operator 2026-06-22", `:201`). The semantics:

- **Multi-quant-concurrent.** §Context:16 — *"LOCK-040 established three peer quants (Q-A, Q-B, Q-C) with equal authority to submit strategies through the advancement gate."* §A1 assigns three economically-orthogonal families (Q-A premium/vol-selling, Q-B directional/momentum, Q-C mean-reversion/dispersion), each *"locked at quant activation"* (§A1:40). Three quants run in parallel, each in one family. This is **not** single-quant-sequential.
- **Operator does not pick the strategy.** §A1:40 — a quant *"may not silently drift into another family… the advancement gate rejects such submissions."* The *gate* (deterministic + Board), not the operator, admits strategies. The operator's only picking acts are: assigning the family at activation, **re-mandating** via a later LOCK amendment (§A4:85), and signing **replacement** candidates (§A4:93, *"the operator's signature is required"*). So "operator does not pick" is true at the **per-strategy** level; the operator *does* pick the **family mandate**. Any synthesis claim that the operator is fully hands-off overstates it; any claim that the operator picks strategies understates the gate.

### B.3 — D32 + D33 verbatim (they exist; in master plan §14.1 and LOCK-043).

> **D32** — *"Platform regime classifier service writes to `agents/regime/state.json` on four axes (vol, gamma, trend, skew) with documented proxies for axes pending canonical input; proxy-citation rule operative in hypothesis files."* (`MASTER_PLAN_v2.md:2389`, `LOCK-043:380`)

> **D33** — *"`query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`."* (`MASTER_PLAN_v2.md:2390`, `LOCK-043:381`)

Both match the likely auditor descriptions. Both reference code that **does not exist** (regime service / `state.json` / `query_intrinio` / the `src/optionsr/ladder/` gate target — see §A.0/§A.5). D33 in particular bakes in the wrong ladder path.

### B.4 — LOCK-043 "paused, not retracted… operative substrate clauses superseded by LOCK-044": **the supersession framing is a misreading, and LOCK-044 does not exist.**

The operative substrate clauses are §I.stocks, §I.options, §I.index, §Q, §R, §D. **None of them is "superseded by LOCK-044."** The *only* LOCK-044 reference in LOCK-043 is the **trigger** restatement: a *future Massive options+indices arrival* would activate "LOCK-044 or a LOCK-043 amendment, not a second activation of this LOCK" (D26 amended, LOCK-043:310; §7.8 restated, :314; D34, :382; open items, :405 — *"LOCK-044 (provisional name): any future live-trading substrate decision… LOCK-043 explicitly preserves the optionality."*).

So:
- **LOCK-044 is an unwritten, reserved name.** `git ls-files | grep LOCK-044` → none. It is referenced as a future placeholder in 5 files (master plan, LOCK-029-am-1, LOCK-041, LOCK-043, a test) but no such LOCK has been authored or ratified.
- The Intrinio substrate clauses are **operative-but-unbuilt**, not superseded. Saying they are "superseded by LOCK-044" inverts the doctrine: LOCK-044 (if ever written) would govern the *return to live Massive*, leaving Intrinio research substrate intact.
- **Clause the v2 synthesis likely never addressed:** the §I.financial_sector_declaration **hard-stop survivorship gate** (LOCK-043:145–155) — a gate that parses every hypothesis file for the literal phrase *"survivorship bias for FDIC and bankruptcy delistings"* and rejects on absence — is unbuilt, depends on a `gics_sector` column that doesn't exist (K26), and would block the *entire* `liquid_priced`/`optionable_liquid` universe (any GICS 40/60 member triggers it). It is the most invasive unbuilt gate in the LOCK and easy to miss from outside.

### B.5 — The status inconsistency the synthesis cannot see: LOCK-043 says **DRAFT**, the commit says **ratify**, and 6 of 7 ratification actions were skipped.

`LOCK-043:3` reads, **as committed at `ba6e973`**: *"**Status:** DRAFT v2 (post-adversarial review; awaiting operator ratification)."* Yet `git show 2e9732e` ("LOCK-043: ratify…") added the file *new* with that DRAFT status and changed only **2 files: the LOCK + 1 manifest line** (`412 insertions`). LOCK-043's own ratification checklist (LOCK-043:341–359) requires the ratify commit to perform **seven** actions and states: *"Any commit that fails to perform all seven actions is incomplete and must be rejected at PR review."* The ratify commit did **one** (manifest append). The commit message itself admits *"§S07 + §S14 promotion deferred to PR-DOCS-001."* The §14.5 status-log entry, the §7.6/7.8/7.10 S07 edits, and the DRAFT→ACTIVE flip were all skipped. Meanwhile its child, **LOCK-043-am-1, is `Status: ACTIVE`** (`:3`) — an ACTIVE amendment hanging off a parent whose own body still says "awaiting ratification." The campaign's "ratified" premise is, on the canonical text, unproven.

---

## 3. Indicator library boundary (Category C — imports quoted)

The §4 forward-compat condition assumes `optionsr.indicators.*` is a clean substrate boundary. **Mostly true, with two real qualifications, and one path that contradicts the governance.**

- **Clean against vendors.** No indicator under `src/optionsr/indicators/**` imports `optionsr.ingest.massive`, `optionsr.ingest.orats`, or anything Intrinio. They are `@dataclass` transforms over passed-in frames/arrays. So an Intrinio swap does not, on its face, touch the indicator layer. Good.
- **Leak #1 — UW coupling.** `tsp/dark_pool_levels.py:99,376` and `tsp/flow_panel.py:98,679` import `from optionsr.data.uw import UwClient`. These are `TYPE_CHECKING`/lazy-in-function imports, so the *import graph* stays clean, but two TSP indicators are not substrate-agnostic — they expect a UW client. Any "indicators are vendor-free" claim is 90% true, not 100%.
- **Contradiction — the governance points at a different, non-existent library.** LOCK-040-am-1 §A5.1 mandates the shared indicator library at **`src/optionsr/research/indicators/`** with `yang_zhang_volatility_v1.py` etc. (LOCK-040-am-1:103–112). That directory **does not exist** (`src/optionsr/research/` is absent). The real indicators are at `src/optionsr/indicators/` (the 13 TOS / 8 TSP clean-room set). So the boundary the rescope's §4 leans on is referenced under **two different paths by two different authorities**, and the specific indicator the regime/Intrinio chain needs (`yang_zhang_volatility_v1`) exists in **neither**. The boundary is "clean" only because half of it hasn't been built.

Similarly, LOCK-040-am-1 §A2 puts hypothesis files at `src/optionsr/agents/strategies/<id>/hypothesis.md` — **`src/optionsr/agents/strategies/` does not exist** either (strategies live at `src/optionsr/strategies/`, which contains only `strategy_005_vrp_ic_index` + `validator.py`). The doctrine's path map and the code's path map have diverged in at least three places (`research/`, `agents/strategies/`, `ladder/`).

---

## 4. Per-item RED review (Category D — 7 rows, **reconstructed**; v2 synthesis not available)

Because `expert_audit_v2_synthesis.md` is unreadable here, the seven items below are my **best reconstruction** of the synthesis's "new RED-or-near-RED" set, inferred from the prompt's hints + LOCK-043 K-debt + the prior audit. Treat the *item names* as inferred; the *verdicts/citations* are direct.

| # | Reconstructed RED item | Code-grounded verdict | Evidence |
|---|---|---|---|
| 1 | LOCK-042 lacks an advancement-gate carve-out for dormancy | **REAL but mis-aimed.** No gate language in LOCK-042 at all; the actual dormancy-gate logic lives in LOCK-043:329–335 (correlation gate "vacuously satisfied"). Downgrade from RED to "documentation pointer." | LOCK-042 full read; LOCK-043:329–335 |
| 2 | LOCK-043 substrate clauses "superseded by LOCK-044" | **FALSE PREMISE — escalate.** LOCK-044 does not exist; the only supersession is the future-Massive *trigger*, not the Intrinio clauses. The substrate is operative-but-unbuilt. | LOCK-043:310,314,405; `git ls-files` |
| 3 | Regime service Intrinio startup-abort gate (the "compute_regime_state.py abort") | **VACUOUS.** Script doesn't exist; real `regime.py` has no Intrinio gate; the whole K23 re-pin chain is unbuilt down to a missing `yang_zhang_volatility_v1`. RED is real but for the opposite reason (nothing is built, so nothing aborts). | regime.py:579–631; LOCK-043:79; `grep yang_zhang`→∅ |
| 4 | 7 Intrinio backfill scripts as dead stubs | **FACTUALLY WRONG.** 0 Intrinio scripts exist; not 7, not stubs. | `git grep intrinio -- src scripts`→∅ |
| 5 | `query_intrinio`-in-ladder static gate enforces research-only | **UNBUILT + WRONG PATH.** `no_intrinio_in_ladder_v1.py` missing; targets `src/optionsr/ladder/` which doesn't exist (ladder is `agents/broker/`). Enforcement is currently zero, and would be zero even if built per spec. | §A.0, §A.5; LOCK-043:294 |
| 6 | Survivorship-bias hard-stop gate over financial sector | **UNBUILT + BLAST RADIUS.** Phrase-parsing hard-stop gate (LOCK-043:155) is unbuilt; depends on missing `gics_sector` (K26); would block the whole `liquid_priced` universe. Highest-friction unbuilt item; likely under-weighted by outside auditors. | LOCK-043:145–155; K26:396 |
| 7 | Credit-spread max-loss / sizing risk gap (the risk-design BLOCKER) | **CONFIRMED HIGH — and the real critical-path item.** `sizing_rules.py:117` `package_cost = abs(limit_price)*_CONTRACT_MULTIPLIER`; sizing reads only `abs(limit_price)` = **net credit**, not (width−credit)·100 max loss. A $25k cap on $100k equity at $1.00 credit → 250× 5-wide spreads ≈ $125k width exposure inside the cap. **Fixable on-disk today** via `symbology.parse_occ().strike` (`symbology.py:120`); **no ORATS/Intrinio dependency.** | sizing_rules.py:18,117; symbology.py:120; obs 8286 |

**The load-bearing conclusion of Category D:** the one RED that is both real and squarely on the rescope's critical path (#7) is **independent of the data buy.** The rescope is built to unlock the Q-A premium-collection family (credit verticals, iron condors, short strangles — LOCK-040-am-1 §A1). Every one of those is a credit structure that the L2/risk path currently mis-sizes by *multiples*. Buying ORATS does nothing about that.

---

## 5. Pattern recognition (Category E — the in-repo view)

I have watched this repo through several pivots. This rescope rhymes with the failure modes of all of them:

- **"Ratified" LOCK with embedded K-debt that then sits.** This is the dominant pattern, and it is *already happening to LOCK-043 itself*: ratified 2026-06-23 with **K19–K29 (eleven debts)** and **zero code**, body still says DRAFT, 6/7 ratification actions deferred to a never-landed "PR-DOCS-001." Precedent: LOCK-038 was "folded into LOCK-040" via a marker file (`fc73ecd`) that was never added to the manifest — and that omission is **still red in CI two LOCKs later** (§7). The repo has a consistent habit of ratifying doctrine faster than it reconciles the enforcement surface. LOCK-043 is the largest instance yet.
- **"No new code, just a top-up run" PRs that balloon.** Memory is explicit: PR-PERSIST-034's worktree carried **114 modified files beyond intended scope** (obs 5537); the "just map S3 conventions" task spidered into a full build-surface recon (obs 5391/5394). The rescope's "pull ORATS forward, run the backfill" framing is exactly this shape — and ORATS's ingest correctness (manifests, sha256, idempotent skip, 13 sources, the two known coverage gaps in `data_coverage.yaml`) plus Intrinio's 12-blocker correctness rules guarantee the "run" is a build.
- **Lead prompts that re-aim correctly but miss a transitive substrate dependency.** The clearest current instance: the regime/Q-A chain re-aims at Intrinio cleanly at the top, but the transitive dependency (`yang_zhang_volatility_v1` indicator → its pinned test → the re-pin correction artifact → `query_intrinio_stocks` → `backfill_intrinio_stocks` output) is **five unbuilt links deep**, and the bottom link (the indicator) doesn't exist in either the real or the doctrinal library path. A Lead prompt that says "build the regime service on Intrinio" will discover this only mid-flight.
- **Doctrine velocity ≫ code velocity.** On 2026-06-23, the team shipped LOCK-040-am-1 + LOCK-043 + LOCK-043-am-1 + a master-plan v2 promote in **one ~5-hour evening** (`5b23016`→`ba6e973`, 18:45–23:33). Net working data-pipeline code produced by that burst: **zero.** The rescope will be authored in an evening; it will be *built* in weeks.

---

## 6. Calendar reality (Category F — my honest day estimate)

**Observed velocity at `ba6e973`:**
- Wave α = 4 ladder *scaffolding* PRs (L1 #168, L2 #169, L4 #167, L5 #170) merged across **2026-06-21 → 06-22** (L1/L2/L5 all within ~20 min on the night of 06-22). Fast — but these are node skeletons (allowlist, sizing rules, adapter, db schema), not data pipelines or backtests.
- Doctrine burst (#171 + 3 LOCKs): one evening, 06-23.

**The Execution Skeptic's 39–64 days is optimistic given that *nothing* of LOCK-043 exists.** My honest estimate for the rescope as scoped (Intrinio stocks+options+index ingest with the 12-blocker correctness rules + `query_intrinio` + adjustment math + regime service + `yang_zhang_v1` + its re-pin + the two static/survivorship gates + ORATS resume/buy/re-point + fixing the 3 CI reds + fixing the credit-spread risk bug + Board re-validation): **~55–80 working days**, with wide variance driven by two wall-clock constraints velocity cannot compress.

**Biggest underestimate (two of them):**
1. **The options backfill is wall-clock, not effort.** Intrinio options are API-rate-limited with no bulk export (K22), and **`QA_MIN_OPTIONS_BACKFILL_TRADING_DAYS = 252`** (K28) is a hard chartering gate — the Q-A family literally cannot submit until ~1 year of options history is ingested per universe. `backfill_orats.py:45` already self-estimates **"~15–25 hr wall clock"** for a single ORATS backfill. No staffing compresses a 252-trading-day coverage floor or a rate-limited per-ticker pull.
2. **The critical-path item isn't data at all.** The credit-spread max-loss bug (§4 #7) gates the *entire* premium-collection family the rescope exists to unlock, is fixable today, but needs L2+risk rework **plus** Three-Opus Board re-validation (the gate the repo never bypasses for strategy promotion). Any day-estimate anchored on data ingest silently assumes Q-A can ship once data lands — it can't, until risk is fixed and re-blessed. That dependency is invisible from the data-centric framing.

---

## 7. CI + tooling enforcement (Category G)

**The "4 pre-existing CI failures" is a slight overcount: the code-grounded number is 3 distinct RED workflows, all collateral damage from the LOCK-040/042 governance migration (2026-06-20/06-21), none from the recent rescope-adjacent commits.** `git log --oneline -- .github/workflows/` shows the workflows were last touched at `4902c63` (LOCK-041) — well *before* `ba6e973` — so no failure was freshly introduced; they are structural debts from the doctrine churn. The prior audit (which executed them) states verbatim "all 3 RED CI checks confirmed pre-existing."

1. **`lock_integrity` — RED.** 147/147 manifest hashes verify, but the per-file coverage loop (lock_integrity.yml:59–66, `for f in LOCK-*.md … grep … lock_manifest.txt`) fails: **`LOCK-038_folded_into_LOCK-040.md` is present but absent from the manifest** (created by `fc73ecd`; I confirmed `grep -i LOCK-038 lock_manifest.txt` → empty). Fix: one manifest line. *Verified statically by me.*
2. **`universe_lock` — RED.** `config/universe.yaml` drifted from its LOCK-009 pin (expected `71b2698…` → actual `186e57a…`) because **LOCK-042's own enforcement commit `44d38c6` (D4 owner-relabel) edited the `Owner:` header**, changing the file's sha256. LOCK-042 D6 claimed "no code changes" and didn't anticipate that a one-line header edit would break a hash-pinned config check. *Root cause from prior audit; mechanism verified against universe_lock.yml:27–66.*
3. **`guild_hook` — RED (pytest portion, 3/23).** `test_quants_globs_match_claude_md`, `test_platform_infra_runtime_globs_*`, `test_claude_md_has_guild_section` fail because **LOCK-042 D3 renamed CLAUDE.md's `## Guild allow/deny` → `## Authority & write_scope`** (I confirmed: `CLAUDE.md:42` is now `## Authority & write_scope`), while `tests/swarm/test_allowlists_match_claude_md.py` (last touched `9fff6ee`, Phase A1) was never updated. The bash portion (`test_guild_check.sh`) and `test_guild_check.py` still pass.

If the memo insists on "4," the 4th is most likely a double-count of `guild_hook`'s bash-vs-pytest portions, or a miscount; I find **no fourth failing workflow** on `main` (`import_linter` PASSes — 7 contracts kept; `quant-write-scope` only runs on `quant/<id>` PR branches and skips otherwise).

**`ship-rule-check.sh`:** It is a **functional `UserPromptSubmit` hook, not documentation-only — but it gates *prompts*, never commits/CI.** It blocks a Claude-Code prompt matching `\b(promote|promotion|ship to (paper|live)|ship the sleeve|ship sleeve)\b` unless a fresh (<24h) `optionsr_logs/ship_runs/*.json` passes all four metrics (ship-rule-check.sh:51, :107–115), with a LOCK-006 regime exemption (:58) and a `promote.py`-path exemption (:66). It does **not** scan commit messages, so the literal 8-letter "promo…" stem in a commit is unaffected; the LOCK-043 "ratify" self-commit sailed through precisely because nothing gates commits. It is trivially bypassed by any non-Claude-Code git operation.

**CODEOWNERS:** **none exists** (`find -iname CODEOWNERS` → empty). There is **no CODEOWNERS rule on `optionsr_logs/decisions/`.** The ledger is writable by anyone on a non-`quant/*` branch.

**Branch protection on operator-only write scope:** No in-repo config enforces it. The only path-scope enforcement is the per-quant write_scope linter+hook+CI (LOCK-041), and `quant_write_scope.yml:31` **skips entirely for any branch not matching `^quant/<id>$`** — i.e., operator/feature branches are unconstrained. True GitHub branch-protection rules live server-side and I did not query them (read-only constraint), but **nothing in the repo enforces operator-only write scope**, which is exactly how a DRAFT-labeled LOCK got "ratified" in a single self-commit.

---

## 8. Honest verdict (one sentence per category + overall)

- **A — Repo reality:** The memo describes a repo that doesn't exist on `main` — LOCK-043 is 100% paper (0 of 10 artifacts built, 0 Intrinio scripts vs the claimed 7), `compute_regime_state.py` and its abort gate are fictional, ORATS is the *most* mature vendor layer (not absent), and there are 2 untracked files, not ~100.
- **B — Doctrine grounding:** LOCK-042 has no gate carve-out because it isn't about the gate; LOCK-040-am-1 is multi-quant-concurrent with operator picking families (not strategies); D32/D33 are real but point at unbuilt code; and "superseded by LOCK-044" is a misreading of a LOCK that doesn't exist — compounded by LOCK-043 still reading **DRAFT** with 6/7 ratification actions skipped.
- **C — Indicator boundary:** Clean against vendors and safe for an Intrinio swap, but the governance points the substrate boundary at `optionsr.research.indicators.*` (nonexistent) while code lives at `optionsr.indicators.*`, and the one indicator the rescope needs (`yang_zhang_volatility_v1`) exists in neither.
- **D — Per-item RED review:** Of the seven (reconstructed) REDs, most are "real because nothing is built," two are mis-aimed/false-premise, and the only one squarely on the critical path (credit-spread max-loss sizing) is fixable today and **independent of the data buy.**
- **E — Pattern recognition:** This is the repo's signature move — ratify doctrine in an evening, defer the enforcement reconciliation indefinitely (LOCK-038's marker is *still* red two LOCKs later), and frame a build as "just a run."
- **F — Calendar reality:** 39–64 days is optimistic; ~55–80 working days is honest, and the two biggest underestimates are the rate-limited 252-trading-day options floor (wall-clock, uncompressible) and the off-data-path risk fix + Board re-validation that actually gates Q-A.
- **G — CI + tooling:** 3 (not 4) pre-existing reds, all LOCK-040/042 collateral and trivially fixable; the ship-rule hook gates prompts not commits; no CODEOWNERS and no in-repo branch protection guard the decisions ledger.

### Overall: **RED** (concurring with the Risk+Gov direction, but for sharper and partly different reasons).

**Delta from the v2 synthesis (as best I can infer it):** the synthesis appears to treat the rescope as *risky-but-grounded* — auditing a substrate that exists and needs forward-pulling. The code says the substrate **does not exist at all**: LOCK-043 is an unbuilt, self-contradictory (DRAFT-vs-ratified) decision with 11 open debts, its enforcement gates target nonexistent paths, and its "supersession" cites a nonexistent LOCK. The rescope is therefore not "pull ORATS forward into M1"; it is "build the entire Intrinio substrate from zero, *and* fix a present-tense full-account-blow-up risk bug, *and* reconcile three CI reds and a never-ratified LOCK — before the family the rescope targets can ship." My RED is **harder** than the synthesis's and relocates the critical path **off the data axis** onto risk + governance hygiene.

---

## Top 3 things the v2 synthesis got *wrong* (if any)

1. **Treating any of the LOCK-043 Intrinio code as existing (dead stubs or otherwise).** It exists nowhere on `main`. The "7 backfill scripts," the abort gate, `query_intrinio`, the `research/` tree — all zero. The audit's frame ("characterize the stubs") presumes a codebase state that isn't real.
2. **Assuming no pre-existing ORATS code.** ORATS is the most built-out vendor layer in the repo (`backfill_orats.py`, full `ingest/orats/`, `data/orats_lake.py`, `data/historical/orats_*`, strategy_005 loader). The rescope is re-activation, not greenfield — which makes the ORATS half *cheaper* than feared and the Intrinio half *far more expensive* than the symmetric framing implies.
3. **Counting 4 CI failures and (likely) anchoring the calendar on data ingest.** It's 3 reds, all governance-migration collateral; and the true critical-path blocker (credit-spread sizing + Board re-validation) is not a data problem at all.

## Top 3 things the v2 synthesis got *right* that aren't obvious from outside the repo

1. **The risk-design FAIL-as-gate for short-premium is the real one.** `sizing_rules.py:117` confirms sizing reads `abs(limit_price)` (net credit), under-bounding credit-spread max loss by multiples — and `symbology.parse_occ().strike` (symbology.py:120) means it's fixable today. An outside auditor with no `agents/broker/` access could not have grounded this.
2. **The substrate is genuinely paused/dormant in doctrine.** D34/D11 (LOCK-043:300–304,382) really do declare both Massive lakes and ORATS dormant; the "paused not retracted" framing is doctrinally accurate even though the *supersession* clause is a misread.
3. **LOCK-040-am-1's family-mandate concurrency is real and load-bearing.** Three orthogonal families enforced at the gate (not advisory) is exactly what the code/doctrine says, and it correctly identifies Q-A premium-collection as the family the substrate work is meant to feed.

## Top 3 things both Fugu's audit and the v2 synthesis are likely to *miss* (the in-repo view)

1. **LOCK-043 was never actually ratified by its own rules.** Body says `DRAFT v2 … awaiting operator ratification` at `ba6e973`; the "ratify" commit did 1 of 7 mandated actions and deferred the rest to a phantom "PR-DOCS-001"; its child amendment is ACTIVE over a DRAFT parent. The entire campaign rests on a LOCK that, read literally, hasn't been ratified — and **no CI or CODEOWNERS gate would have caught it** (no decisions-ledger CODEOWNERS; ship-rule hook gates prompts not commits; lock_integrity checks hashes, not Status fields).
2. **The doctrine's path map has desynced from the code in ≥3 places**, all of which silently no-op the rescope's enforcement: `src/optionsr/ladder/` (D33's gate target — absent; ladder is `agents/broker/`), `src/optionsr/research/indicators/` (the §A5 library — absent; real one is `optionsr/indicators/`), `src/optionsr/agents/strategies/` (the §A2 hypothesis-file home — absent; strategies are `optionsr/strategies/`). A gate scanning a nonexistent directory passes vacuously — enforcement theater.
3. **The unbuilt dependency chain bottoms out on a missing indicator, in BOTH library locations.** `yang_zhang_volatility_v1` — the foundation of the regime re-pin gate (K23) and an example in the §A5 library spec — exists in neither `optionsr/indicators/` nor the doctrinal `optionsr/research/indicators/`. The only vol indicator present is `ts_vrp.py`. The regime-on-Intrinio story cannot start until an indicator that appears in two LOCKs but zero files is written. An outside auditor reading the LOCKs would assume it exists; it does not.

---

*Read-only audit. No files modified, no commits, no scripts executed, no subagents spawned. Findings only. Audited without the `/home/user/workspace/` campaign artifacts (unavailable on this machine); Category D items are reconstructed and flagged as such.*
