# Fugu audit — RESCOPE_ORATS

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

## 1. Repo reality

- **Source availability is a hard limitation:** I found the two audit prompts in the repo root, but I did **not** find `OptionsRR_BuildCampaign_RESCOPE_ORATS_from_M1.md`, `OptionsRR_BuildCampaign_M0_M4_MassiveOnly.md`, any `expert_audit_v2_*.md`, or `expert_audit_v2_synthesis.md` in `/Users/charleslyding/Documents/Projects/optionsrr`, under `/Users/charleslyding` at practical search depth, or at `/home/user/workspace`. This audit therefore grounds the v2-synthesis items listed in the prompt against the repo and ORATS docs, but cannot verify the actual wording of the missing memo/synthesis files.
- **HEAD/state:** `main` is at `ba6e973` (`docs(master-plan): promote v2 with LOCK-040-am-1 + LOCK-043 + LOCK-043-am-1 (#171)`). Before writing this audit file, `git status --short --untracked-files=all` showed exactly **2 untracked files**, both audit prompts: `claude_code_audit_prompt_RESCOPE_ORATS.md` and `fugu_audit_prompt_RESCOPE_ORATS.md`. The claim of `~100` untracked files is false for Git-untracked files; there are many ignored files instead (`data/` cache, `.venv`, pyc/cache artifacts).
- **Massive writer identity is materially confused.** `scripts/backfill_massive.py` exists, but its own docstring says it is the sole writer to `s3://optionsrr-data-569016464204/historical/massive/`, not to `s3://optionsrr-massive-bars-569016464204`. Its default `CANONICAL_OUT` is the old `optionsrr-data` carve-out. The dedicated bars-lake bucket is configured in `config/massive_bars_lake.yaml` as `optionsrr-massive-bars-569016464204`, and the actual operator-gated bulk/top-up CLI for that lake is `scripts/backfill_massive_bars.py` (`--incremental --yes`, `--start 2016-06-20 --yes`). A stale sibling, `scripts/backfill_massive_lake.py`, also exists; it hardcodes a 134-ticker universe and writes local `data/cache/massive_lake/historical/` by default. So Data Eng Q1 is real, and the ambiguity is worse than just `backfill_massive.py` vs `backfill_massive_lake.py`: there are **three** Massive writers/eras in-tree.
- **`compute_regime_state.py` does not exist.** The prompt asks whether it contains a hardcoded Intrinio startup abort referencing `indicator_correction_yang_zhang_volatility_v1_intrinio_repin.md`; there is no `scripts/compute_regime_state.py`, no `agents/regime/`, and no such guard to quote. The only regime runtime I found is the older `src/optionsr/agents/regime.py` and `src/optionsr/agents/monitor.py`; the LOCK-043 `agents/regime/state.json` service is doctrine, not code.
- **The alleged 7 Intrinio backfill scripts do not exist.** `find scripts src tests data -iname '*intrinio*'` found only `data/static/intrinio_sector_allowlist.yml`; there are no `scripts/backfill_intrinio_*.py`, no `src/optionsr/research/data/query_intrinio.py`, and no `src/optionsr/gate/static_checks/no_intrinio_in_ladder_v1.py`. This is not a “dead stubs forwarding into a never-built library” situation; it is a **zero implementation** situation.
- **CI at `ba6e973`: exactly four push workflows were red, and the auditors’ list is accurate.** GitHub Actions for `ba6e973` on 2026-06-24 showed `pytest`, `lock_integrity`, `universe_lock`, and `guild_hook` failed; `secret_scan`, `per_ticker_guard`, `evidence_chain`, and `import_linter` passed. I did not find an additional failed HEAD push workflow. Failure causes:
  - `pytest`: 3 failures in `tests/swarm/test_allowlists_match_claude_md.py` because tests still expect `## Guild allow/deny` and old globs in `CLAUDE.md` after LOCK-042 removed that section.
  - `guild_hook`: same 3 allowlist drift failures after the bash hook itself passes.
  - `lock_integrity`: `LOCK-038_folded_into_LOCK-040.md` is present but not in `lock_manifest.txt`. The file says it intentionally has “no separate manifest entry,” but the workflow checks every `LOCK-*.md`, so doctrine and CI disagree.
  - `universe_lock`: `config/universe.yaml` hash drifted from LOCK-009 (`expected 71b269...`, `actual 186e57...`).
- **ORATS code already exists, but not in `src/optionsr/orats/`.** There is no `src/optionsr/orats/` package, but there is substantial ORATS code: `scripts/backfill_orats.py`, `src/optionsr/ingest/orats/{schemas,pullers,paths,manifest,universe}.py`, `src/optionsr/data/orats_lake.py`, `src/optionsr/data/historical/orats_*.py`, `src/optionsr/signals/S_IV`, `src/optionsr/data/market_state_producer.py`, Strategy 005 ORATS loaders/sims, ORATS fixtures/tests, and `ORATS_AUDIT_2026-05-24.md`. It is an older REST/lake implementation with limited persisted fields, not the first ORATS line of code and not a ready M1 ORATS bulk substrate.
- **Existing ORATS implementation scope is narrower than the rescope needs.** Current schemas persist only selected fields such as `atm_iv_30d`, `iv_pctile_1y`, `skew_30d`, `iv_30d_smv`, `dlt25Iv30d`, `dlt75Iv30d`, strikes greeks, monies surfaces, dailies, hvs, earnings/divs/splits. They do **not** persist many fields the prompt/synthesis is evaluating (`exErnIv30d`, `orFcst20d`, `wksNextErn`, `mktWidthVol`, `contango`, full earnings-effect fields). Existing parser comments correctly document cores percent-to-decimal normalization, but only for the old field subset.
- **L1-L6 reality:** there is no `src/optionsr/ladder/`. L1, L2, L4, and L5 live under `src/optionsr/agents/broker/`: `intent.py`, `sizing.py`, `alpaca_adapter.py`/`tastytrade_adapter.py`, and reconciliation modules. L3 Risk is absent. A true L6 hard-exit monitor is absent; `src/optionsr/agents/monitor.py` is a soft regime-agreement emitter, not the ladder’s HARD-tier exit arm. `OrderSpec` supports one or more OCC option legs and a net limit price, but carries no Greeks timestamp, quote timestamp, option-chain provenance, or volatility-surface freshness metadata.
- **Master-plan repo reality disagrees with itself.** `docs/master_plan/MASTER_PLAN_v2.md` says LOCK-043 ratified and D31-D35 migrated, but `optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md` still begins `Status: DRAFT v2`. Master Plan §7.8 still contains the old “Phase 2 — LOCK-043 trigger: Massive options + indices arrive” text even though D26 says that trigger was superseded by the Intrinio pivot. The single-writer table lists `s3://optionsrr-intrinio-.../indices/` while LOCK-043 §I.index uses `index/eod/`. The plan repeatedly says the Massive bars-lake sole writer is `scripts/backfill_massive.py`, but the dedicated-bucket code path is `scripts/backfill_massive_bars.py`.

## 2. Doctrine grounding

### LOCK-042

I read LOCK-042. I found **no advancement-gate carve-out**. The closest relevant text is about authority/write-scope and explicitly says LOCK-042 is labels/docs only:

> “LOCK-042 modifies only the following live-config surfaces: 1. `CLAUDE.md` §"Guild allow/deny" 2. `docs/guilds/quants.md`, `docs/guilds/devs.md` 3. `memory/glossary.md` ... 4. `config/universe.yaml`, `config/costs.yaml`, `config/data_coverage.yaml` header `Owner:` lines”

> “LOCK-042 does **not** rename or move any file in `src/`, `tests/`, `scripts/`, `feature_registry/`, `models/`, or any other code path.”

> “LOCK-042 is a **labels + docs** retirement. It carries no enforcement code of its own — the enforcement (per-quant write_scope, operator-only paths) lives in LOCK-040 and LOCK-041.”

LOCK-042 does contain the “two senses of guild” clarification and says the build-time `.claude/guild_allowlists.yaml` surface survives, which explains why old guild tooling still exists. But that is not an advancement-gate exception.

### LOCK-040 amendment-001

LOCK-040 am-1 does **not** specify single-quant-sequential advancement semantics. It establishes peer quants and family mandates, and implies multiple quants may submit, but it does not prescribe whether submissions are serialized by quant, concurrent across quants, or queued by operator priority.

Relevant lines:

> “LOCK-040 established three peer quants (Q-A, Q-B, Q-C) with equal authority to submit strategies through the advancement gate.”

> “Each quant is assigned exactly one **research family** at activation.”

> “Every strategy submitted by any quant must register a **hypothesis file** at `src/optionsr/agents/strategies/<strategy_id>/hypothesis.md` **before any backtest result is computed**.”

> “A quant’s family is **saturated** when no viable candidate strategy in that family can clear the correlation gate against the existing deployed set.”

So if auditors called the LOCK-042 carve-out ungrounded, I agree. If they claimed LOCK-040 am-1 settles single-quant-sequential vs multi-quant-concurrent semantics, I disagree; it sets equal authority and family constraints, not queue semantics.

### D32 and D33

D32 and D33 in both LOCK-043 and Master Plan §14.1 read:

> “D32 | Platform regime classifier service writes to `agents/regime/state.json` on four axes (vol, gamma, trend, skew) with documented proxies for axes pending canonical input; proxy-citation rule operative in hypothesis files. | LOCK-043 §R”

> “D33 | `query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`. | LOCK-043 §Q”

The descriptions are accurate as doctrine, but not as implementation: there is no `agents/regime/state.json`, no `scripts/compute_regime_state.py`, no `query_intrinio`, no `src/optionsr/ladder/`, and no static import check file.

### LOCK-043 / LOCK-043 am-1 substrate clauses

LOCK-043’s operative dormancy clauses are strong and matter for the rescope:

> “No research or live operation may consume Massive data during the dormancy; the L1–L6 ladder remains wired to Massive at the code level, but no live trading runs are executed while the substrate is dormant.”

> “D12 unchanged in spirit, extended in scope. ORATS remains dormant exactly as D12 records. The dormancy-and-preservation doctrine now applies symmetrically to Massive.”

> “Any future Massive options + indices ingest event will trigger LOCK-044 or a LOCK-043 amendment, not a second activation of this LOCK.”

This means an ORATS-from-M1 rescope cannot just “resume ORATS” as a code task; it must explicitly supersede or amend the dormancy doctrine and decide whether old LOCK-012 ORATS bucket semantics are revived, replaced, or migrated. LOCK-043 am-1 adds Security Master/Fundamentals doctrine and field allowlists, but it does not implement Intrinio or ORATS code.

## 3. ORATS substrate

- **ORATS historical reach to ~2007 is plausible and corroborated by the local ORATS skill.** The skill states EOD cores from 2007+ and dailies/hvs from 2006+, with intraday coverage much later (mostly Aug 2020+ / Jan 2022+ depending endpoint). This is consistent with options-data vendor norms: EOD equity-option analytics often have longer history than intraday chain snapshots.
- **The 100x unit-scaling claim is correct in substance.** The ORATS skill says cores/ivrank values are generally percent points (e.g., `28.8`) while summaries/monies/intraday are decimals (`0.288`) for IV families; existing repo code reflects this by dividing cores IV/HV fields by 100 while passing summaries fields through.
- **Field claims mostly match the skill, with one naming caution.** `iv30d`, `exErnIv30d`, `orFcst20d`, `wksNextErn`, `contango`, and market-width fields are real ORATS concepts. Exact market-width naming matters: cores uses `mktWidthVol` / `mktWidthVolInf`; summaries uses `mwAdj30` / `mwAdj2y`. I did not find `mktWidthVol30` as the canonical field name in the skill docs.
- **The repo’s ORATS code does not yet expose the needed field surface.** Existing ORATS schemas/pullers do not persist `exErnIv30d`, `orFcst20d`, `wksNextErn`, `contango`, `mktWidthVol`, earnings-effect fields, or a full expiry calendar. A rescope that depends on these should build a new ORATS field registry/query layer rather than stretch the old Strategy-005-era schema.
- **The existing ORATS code already solved some “new” risks.** `src/optionsr/ingest/orats/pullers.py` explicitly documents and tests cores-vs-summaries scaling, `hist/strikes` shared call-delta behavior, side expansion, and summaries `dlt25Iv30d`/`dlt75Iv30d`. Auditors should not treat ORATS as an untouched greenfield.
- **Expiry/calendar details are not currently platformized.** The skill flags `expiryTod`, duplicate index expirations by `(expirDate, expiryTod)`, strikes `dte = raw calendar DTE + 1`, hist monies lacking `dte`, AM-settled expiries, and no monthly tag. None of that is a first-class repo service today.

## 4. Per-item RED review

| # | Item | Plausibility | Mitigation adequacy | Missed / repo-grounded nuance |
|---:|---|---|---|---|
| 1 | ORATS unit scaling | **High.** Skill and repo both confirm this is a real foot-gun. | Adequate only if implemented as schema-level unit metadata plus tests for every consumed field, not prose. Existing code covers only old field subsets. | Exact names matter: `mktWidthVol`/`mwAdj30`, not `mktWidthVol30`; ivrank `iv` is not simply raw `iv30d`; earnings-adjusted fields differ by endpoint. |
| 2 | L3 stale Greeks at veto | **High.** L3 does not exist, and `OrderSpec` lacks quote/Greek timestamps. | A TTL/freshness check is adequate only if L3 fetches/revalidates near-order quotes/greeks from a live/paper-capable source; EOD ORATS cannot validate intraday paper/live greeks by itself. | L4 can route paper options, but no risk node currently enforces Greek freshness, NBBO width, chain staleness, or surface provenance. |
| 3 | Earnings contamination of Q-A signal | **High.** Premium-collection signals are badly contaminated by earnings IV. | Adequate if Q-A uses `exErn*` fields, `wksNextErn` + `nextErnTod`, and a hard earnings-window gate in hypothesis/gate code. | Current ORATS repo schema does not persist those fields. Skill warns `nextErn` is null and `wksNextErn=0` is ambiguous without `nextErnTod`; ETFs/indices differ. |
| 4 | L4 options scaffold on first-ever ORATS code | **Partly overstated.** It is not first-ever ORATS code; repo has substantial ORATS history. | Mitigation should still require ORATS→OrderSpec→L3/L4 integration smokes before any options paper claim. | L4 scaffold is real but isolated: OCC symbols/net price only. Alpaca paper rejects cash-settled index options; tastytrade cert is separate. The missing layer is ORATS chain/expiry/risk integration, not mere ORATS existence. |
| 5 | LOCK-044 scope overreach | **Plausible.** LOCK-043 says future Massive options+indices triggers LOCK-044 or a LOCK-043 amendment; scope can easily sprawl. | Adequate only if LOCK-044 is a narrow substrate/dormancy decision and implementation PRs remain separate. | Before writing LOCK-044, clean the LOCK-043 status mismatch (`DRAFT v2` file vs ratified master plan) and the stale §7.8 trigger text. |
| 6 | Expiry-calendar missing from D32 | **High.** D32 is only a regime-state decision; it says nothing about expiries. | Adequate fix is a canonical options-calendar/expiry service with `expiryTod`, DTE convention, holiday handling, weekly/monthly classification, and chain availability. | This is a larger hidden dependency than it looks: ORATS hist monies lacks `dte`; cash-index expiries duplicate dates; AM-settled index options stop trading the day before. |
| 7 | Three v1 blockers still open | **High.** Repo confirms multiple open blockers independent of the missing memo. | Adequate only if tracked as PRs with pass/fail artifacts, not rolled into prose. | Confirmed blockers include red CI, absent Intrinio implementation, absent regime service/static gate, stale guild tooling after LOCK-042, and script identity drift around Massive. |

## 5. Things the experts missed

- **Campaign artifacts are workspace-only or absent.** The repo does not contain the rescope memo, original memo, expert v2 audits, or v2 synthesis. Any claim that the repo already carries the campaign spec is false.
- **The “first ORATS code” framing is wrong.** ORATS has a full old ingest/read/test ecosystem. The real task is field-surface expansion, bulk ingestion/query design, unit registry, expiry-calendar service, and doctrine cleanup.
- **The shared indicator library from LOCK-040 am-1 is not implemented.** The LOCK names `src/optionsr/research/indicators/`; that path does not exist. The repo has `src/optionsr/indicators/`, plus old TOS/TSP layers, and some indicator/display components import data clients directly. The clean platform indicator boundary is not yet the boundary the campaign assumes.
- **D33 enforcement names the wrong path.** It rejects `query_intrinio` imports inside `src/optionsr/ladder/`, but the ladder lives under `src/optionsr/agents/broker/`. Even if `query_intrinio` existed, the stated static check would miss the actual L1-L6 modules unless amended.
- **Old live ORATS code still exists despite dormancy doctrine.** `src/optionsr/data/market_state_producer.py` builds `MarketState` from live ORATS `/tickers`, `/cores`, and `/hist/dailies`, plus UW. If ORATS is reactivated, this may be useful; if the doctrine says all live ORATS is dormant, this is stale code that should be explicitly parked or refit.
- **`.claude` enforcement is internally inconsistent.** `CLAUDE.md` has `Authority & write_scope`, while `.claude/guild_allowlists.yaml`, `.claude/agents/*.md`, and tests still reference retired guild allow/deny doctrine. This is the direct cause of the red `pytest`/`guild_hook` checks.
- **Active Claude hooks can conflict with read-only/operator-only work.** `.claude/settings.json` activates `progress-required.sh`, which blocks session stop unless `PROGRESS.md` is updated; that conflicts with read-only audits and with operator-only write surfaces. `ship-rule-check.sh` blocks prompts containing promotion/ship language unless a fresh passing `ship_runs/*.json` exists; rescope lead prompts that use “promote”, “promotion”, or “ship” loosely may trip it.
- **No infrastructure-as-code backs the referenced AWS resources.** The repo references S3 buckets (`optionsrr-orats-...`, `optionsrr-data-...`, `optionsrr-massive-bars-...`, `optionsrr-models`) and Secrets Manager names (`optionsr/prod/orats/token`, `optionsr/prod/uw/token`), but there is no `infra/` directory in the checkout. The campaign should not assume Terraform/account state is represented in-repo.
- **Config owner metadata is stale.** `config/costs.yaml` and `config/data_coverage.yaml` headers say operator-owned after LOCK-042, but their YAML `owner:` fields still say `Lead-Platform` / `Lead-Runtime`.
- **Ignored local data is huge and can fool audits.** There are ~79,900 ignored `data/` files and >100k ignored files total. This is not Git-untracked debt, but it can make naive `find`/grep audits slow and can hide stale caches that tests accidentally consult.
- **LOCK/documentation drift is itself a blocker.** LOCK-043 is hash-pinned but says DRAFT; master plan says ratified. Master Plan §7.8 still has superseded trigger text. The single-writer rows and script names disagree with code. If the campaign starts by adding LOCK-044 on top of this, it compounds drift.

## 6. Calendar reality

- **PR-MASSIVE-TOPUP-001 is “no new code” only if it uses the right script and the subscription/bucket are active.** The existing `scripts/backfill_massive_bars.py --incremental --yes` path is credible for a current-year top-up. But if the prompt says `scripts/backfill_massive.py`, it is the wrong writer for `optionsrr-massive-bars-569016464204`; if it says `scripts/backfill_massive_lake.py`, it is stale/local/hardcoded. LOCK-043 also says Massive is dormant and no research/live operation may consume it during dormancy, so a top-up requires a substrate status decision or operator status-log entry first.
- **PR-REGIME-001 is not a small “remove Intrinio gate + repoint input” change.** There is no Intrinio gate code to remove and no `compute_regime_state.py` to repoint. A real PR must define the service, the `agents/regime/state.json` schema, the four axes, the output writer, the tests, and how the old `RegimeState`/`src/optionsr/agents/regime.py` model relates to the new state file.
- **Biggest hidden iceberg:** the ORATS substrate/query layer, not L4. Existing ORATS code is old and useful, but insufficient for the rescope’s fields, expiry calendar, earnings discipline, unit registry, optionable universe, and backtest query semantics. The second iceberg is governance/tooling cleanup: CI red, branch protection absent, stale guild tooling, and inconsistent LOCK/master-plan text.
- **My estimate:** Execution Skeptic’s 39–64 calendar days is plausible only for a narrow, happy-path prototype. For a repo-clean, CI-green, ORATS-from-M1 substrate with expiry calendar, field-unit registry, earnings-safe Q-A, regime service, and first strategy chartering, I would budget **55–85 calendar days**. If the operator accepts doctrine debt and no first strategy, the substrate-only slice can be nearer **25–40 days**, but that is not “M0→M4 substrate alive end-to-end.”

## 7. Operator-write enforcement

- **`optionsr_logs/decisions/**` operator-only is mostly doctrine, not enforced identity.** LOCK-040/041 doctrine forbids non-operator quants from decisions, and `scripts/lint_quant_write_scope.py` blocks `optionsr_logs/decisions/**` for quant branches. But that CI workflow only enforces `quant/<id>` branches and explicitly skips non-quant/operator feature branches.
- **No CODEOWNERS.** I found no CODEOWNERS file.
- **A local `pre-commit` Git hook IS installed, but it does not guard `optionsr_logs/decisions/**`.** `.git/hooks/pre-commit` is a symlink to `.claude/hooks/quant-charter-check.sh` (LOCK-040 charter lint). It only validates staged `quants/<id>/charter.md` files via `scripts/lint_quant_charter.py` and exits 0 whenever no charter file is staged, so it offers zero protection for decision files, configs, or any other path — including operator-only `optionsr_logs/decisions/**`. (This corrects an earlier draft of this audit that stated `.git/hooks/` contained only sample hooks; verification found the installed `pre-commit` symlink. The Category-G conclusion is unchanged: operator-only write scope is not repository-enforced.) No other `.claude/hooks/` script is wired as a Git hook; the rest run only via Claude Code `settings.json` (`session-start-marker`, `ruff-after-edit`, `progress-required`, `ship-rule-check`) or CI.
- **No branch protection on `main`.** GitHub’s branch-protection API returned `Branch not protected (HTTP 404)` for `main`.
- **`lock_integrity` is a hash-drift guard, not an operator-identity guard, and it is currently failing.** It can reject modified/new LOCK files without manifest rows, but it cannot prove the operator authored a decisions-file change, and right now it blocks on the LOCK-038 marker-file doctrine mismatch.

## 8. Honest verdict

- **Repo reality:** The repo is much rougher than a clean rescope memo likely implies: ORATS code exists but is old/narrow, Intrinio/regime code is absent, Massive writer identity is wrong in docs, and CI is red for known but real reasons.
- **Doctrine grounding:** The Risk/Gov concern about an ungrounded LOCK-042 gate carve-out is correct; LOCK-040 am-1 gives peer/family governance but not queue semantics; D32/D33 are binding prose but unimplemented.
- **ORATS substrate:** The ORATS vendor/field/units thesis is mostly sound, but the repo needs a new normalized field registry/query layer and expiry calendar before M1 can depend on it.
- **Per-item RED review:** Six of the seven risks are real; the “first-ever ORATS code” item is overstated, but the integration risk behind it remains real.
- **Things missed:** Tooling/governance drift (`.claude`, CI, branch protection, stale LOCK/master-plan text) is a larger campaign risk than the expert framing appears to capture.
- **Calendar reality:** 39–64 days is optimistic for end-to-end M0→M4; I would plan 55–85 days unless scope is cut to substrate-only.
- **Operator-write enforcement:** Operator-only decisions are doctrine plus partial CI, not repository-enforced authority.
- **Overall verdict:** **RED**, not because ORATS-from-M1 is conceptually wrong, but because the repo is not in the state the rescope appears to assume; delta from v2 synthesis is “more implementation/tooling red, less greenfield-ORATS red.”

## Top 3 things the v2 synthesis got wrong (if any)

1. **ORATS is not first-ever in this repo.** There is substantial existing ORATS ingest/read/test/strategy code; the problem is insufficiency and mismatch, not absence.
2. **Massive writer identity is wrong if it names `scripts/backfill_massive.py` for the dedicated bars lake.** The dedicated bucket path belongs to `scripts/backfill_massive_bars.py`; `backfill_massive.py` writes the old `optionsrr-data` carve-out, and `backfill_massive_lake.py` is stale/local.
3. **The Intrinio/regime implementation is not “parked stubs” or “remove a gate”; it is absent.** No `backfill_intrinio_*`, no `query_intrinio`, no `compute_regime_state.py`, no `agents/regime/state.json`.

## Top 3 things the v2 synthesis got right that aren't obvious

1. **ORATS unit scaling is a genuine RED-class foot-gun.** The skill and existing code both confirm endpoint-level percent-vs-decimal differences.
2. **Earnings contamination is a core Q-A risk.** Premium-collection signals must use ex-earn IV and earnings gates; current repo schemas do not persist enough ORATS earnings/ex-earn fields.
3. **Expiry-calendar/`expiryTod`/DTE handling is a hidden substrate dependency.** It is easy to miss if you only inspect summaries/cores, but options backtests and L3/L4 routing need it before trustworthy paper trading.
