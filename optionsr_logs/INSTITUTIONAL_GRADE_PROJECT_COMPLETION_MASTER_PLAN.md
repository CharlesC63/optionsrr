# OptionsRR — INSTITUTIONAL GRADE PROJECT COMPLETION MASTER PLAN

**Status:** LIVING MASTER PLAN — the single source of truth for project completion.
**Renamed 2026-07-19** (operator directive) from `optionsr_logs/MASTER_PLAN.md` → this file; the old path
holds a redirect stub. Every arc now carries an institutional-grade finish line: research **§9** · paper
**§10A** · live **§10B** · architecture/data-ops/indicators **§13** — the ALL-ARCS formula is at §13's foot.
**Supersedes** (folds in + replaces as the forward reference): `CONSOLIDATED_PLAN_2026-07-16.md`
(research → GATE 5), `PROJECT_COMPLETION_PLAN_2026-07-17.md` (whole-project arcs),
`INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md` (literature-grounded methodology). Those three remain
as historical/reference; this document is what a session reads to know where the project is and what to do next.

**Grounding:** consolidated 2026-07-17 (SESSION-13) from a fresh **repo-state audit at main HEAD `13f9c2f`**
(8 parallel arc auditors, cited to file:line/commit) + an expert-team verification pass. State claims below
are audited, not asserted. **Empirically-gated milestones are marked as such** — a null result (no survivor)
is a *chartered, successful* outcome of the constitution, not a failure.

**Amended 2026-07-19 (SESSION-15):** folds in the adversarially-hardened **data-sufficiency audit**
(verdict **INSUFFICIENT-UNTIL-FIXED**, `optionsr_logs/audits/DATA_SUFFICIENCY_AUDIT_2026-07-18.md`;
gap→task mapping in **§12**) and the **operator ruling 2026-07-19 on Unusual Whales**: UW is a
**paper/live-side source ONLY** — never a research-panel dependency (≈2 years of partial-endpoint
history at best; subscription currently canceled; returns at the paper/live phase together with the
**live ORATS intraday API**). Also records the loop's current credit-exhaustion pause + the launchd
credit-stop headroom fact (§0/§6/A0).

---

## HOW TO READ THIS PLAN (agent-agnostic — written for ANY model with zero session context)

**Reading order:** §0 (where we are) → §2 (milestone ladder) → §11 (what to do, in order) → §12
(data-sufficiency gaps → tasks). §1 is the audited per-arc state table; §3–§10 are the full detail behind
§11; §§5/8 are honesty registers. **If you act on this plan, act from §11.**

**Claim discipline:** every state claim cites a repo path (and usually a line). Verify positive claims with
`grep -Hn`; before declaring any cited path ABSENT, run the four-probe protocol in `CLAUDE.md`
("Verification protocol (K46/D48)") — exact path, basename find, parent-dir find, symbol grep. Numbers with
a date (e.g. "$51.66 spent, 2026-07-18") are snapshots from that date, not live values — re-measure before
relying on them.

**Naming scheme:** `A0–A9` = Track-A (research) tasks in §11; `B1–B6` = Track-B (Alpaca paper runtime);
`C1–C5`+`C-data` = Track-C (tastytrade live); `S1–S4` in §3 = the §11 research spine + outcomes, told at
design altitude (S1↔A1, S1b↔A1b, S2↔A2+A3, S3↔A8 `[empirical]`, S4↔A9 `[operator = GATE 5]`). `R1–R5` = the five methodology controls (§4).
`M1–M8` = the §2 milestone ladder rows. `ARCH-n` / `DATA-n` / `IND-n` = the §13 per-arc finish-line items
(architecture / data-ops / indicators); `-Sn` suffixes are their `[structural]` registers. `Q1–Q5` = the §11
build-queue BANDS (named Q, not B, so they never collide with Track-B task IDs B1–B5). Suffixed items
(A1b, A6b) were inserted 2026-07-19 without renumbering so older references stay valid. `DU-1…DU-4` = the
data-sufficiency audit's ranked "decisive unknowns" (§12 note). ⚠ Name collision to know: "**A1 pre-paper memo**" = the per-survivor promotion report
(`src/optionsr/agents/reporting/a1_pre_paper.py`) — NOT task A1.

**Tag legend (used on every task):** `[now]` = buildable immediately by an agent · `[op]` = requires a
human operator action (money, credentials, hand-commit) · `[LOCK]` = requires an operator-ratified decision
record under `optionsr_logs/decisions/` (agents may STAGE drafts under `decisions/_staging/` but never
ratify) · `[data/op]` = operator-run data action · `[survivor]` = unlocks only after the first GATE-5
survivor exists · `[empirical]` = an outcome to wait for, not a task · `[structural]` = closable only by
organizational scale/time/data breadth, not by code (§5) · `done` = verified complete.

### Glossary (term → meaning → canonical source)

| Term | Meaning | Source of truth |
|---|---|---|
| **Four-metric ship gate** | AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0 — a strategy must clear ALL FOUR to ship | constants ONLY in `src/optionsr/lib/afml/gates.py` (LOCK-027) |
| **DSR** | Deflated Sharpe Ratio (Bailey & López de Prado 2014) — Sharpe significance corrected for multiple testing | `src/optionsr/lib/afml/dsr.py` |
| **σ_trial (sigma_trial)** | Cross-trial dispersion of estimated Sharpes. THE viability number: ≈0.23 ⇒ gate satisfiable at ~100–150 clustered trials on 19y; ≈0.5 ⇒ unreachable everywhere. Currently UNMEASURED (n=4 pathological baseline) | `scripts/research/sigma_trial_baseline.py`; `optionsr_logs/build_2026_07_10/SIGMA_TRIAL_BASELINE_2026-07-16.md`; audit §4.1 |
| **n_study** | The per-study variant count actually passed to DSR deflation — NOT the programme-wide trial count. The gap between the two is the §12 row-2 policy question | `gates.py:473`, `dsr.py:53` |
| **trial_sharpes** | Optional `deflated_sharpe()` input for EMPIRICAL dispersion — coded but wired into no live gate call | `dsr.py:46`; call sites `gates.py:473/565` |
| **Tick** | One firing of the research loop by launchd (~10-min cadence) | job `com.optionsrr.research-cycle`; `scripts/research/run_loop_cycle.py` |
| **Tick outcomes** | `COMPLETED` (clean) · `SKIPPED` (guard chose not to run — still clean) · `HALTED` (mid-cycle R4 budget rail; by design but NOT a completed tick) · `CRASHED` (unhandled exception, e.g. credit-API 400) | `run_loop_cycle.py:1463-1468`; ledger `optionsr_logs/research/CYCLES_LEDGER.md` |
| **Quant Army** | N=3 ephemeral LLM quants spawned per tick, zero persistence, memo-only output | LOCK-048 D1; `src/optionsr/agents/research/quant_runner.py` |
| **GATE 4** | Research loop ARMED + LIVE (crossed 2026-07-17) | `optionsr_logs/RESEARCH_COMPLETE_EVIDENCE.md` |
| **GATE 5** | FIRST ship-rule survivor: four-metric PASS + binding falsification + independent replication + Board unanimous → operator squash-merge → first strategy sleeve in `current_paper`. **Empirical — may honestly never fire** | §2 M5; LOCK-030 am-001 |
| **DONE-LINE 5** | **CANONICAL definition (this row governs):** ≥3 CONSECUTIVE unattended clean ticks (COMPLETED/SKIPPED, **≥1 SKIPPED among them**), zero registry diffs, spend reconciles ≤10%. **Streak rule (conservative default):** any CRASHED or HALTED tick breaks consecutiveness — after the 2026-07-18 credit-outage window the streak restarts at 0, so ≥3 fresh clean ticks are needed post-A0 (operator may rule the external-credit CRASHED ticks excluded; until ruled, use this conservative reading). Historical best streak: 1 | §9-B; `CYCLES_LEDGER.md` |
| **R1–R5** | Methodology controls: R1 falsification audit (merged #269, report-only) · R2 K_eff/ΔZ + σ_trial (NOT BUILT — task A6) · R3 binding PBO/CPCV (HELD for operator LOCK) · R4 LLM look-ahead controls (merged #270, flags OFF) · R5 payoff-transport campaign (merged #271, NOT RUN — task A5). **Namespace:** write these `MC-R1`…`MC-R5` in new text — bare `R3`/`R4` also name the lake write rails (`RAIL-R3` byte-stability, `RAIL-R4` budget HALT — the sense used in the Tick outcomes row above) and per-audit recommendation ids. Resolution map: **LOCK-049 D3**. | §4 table |
| **Chain data / strikes** | ORATS end-of-day option chains, 2007-01-03 → 2026-06-24, 12,252 chain-bearing tickers (~19.47y) | `config/data_coverage.yaml` `datasets.strikes`; lake `historical/{TICKER}/strikes/` |
| **Bars** | Massive daily stock OHLCV — vendor entitlement floor **2016-07-05** (~10y; NOT extendable from owned data) | `config/data_coverage.yaml` `datasets.bars` |
| **iv_surface** | Chain-DERIVED per-(ticker,date) IV features. v1 columns DONE (1,029,518 rows); **v2 columns NOT YET DERIVED** (`--derivation-version 3` pending) | `config/data_coverage.yaml` `datasets.iv_surface` |
| **underlying_features** | Bars-DERIVED features incl. `idio_vol_21d` (the Cao-Han anchor). Status `pending-first-derivation`; ~1,056 of 12,252 tickers on disk (8.6%) — first run R4-HALTED at the old S3 ceiling; **am-003 authorized the resume (un-run)** | `config/data_coverage.yaml` `datasets.underlying_features`; LOCK-048 am-003 |
| **Bars floor** | The default loop binds discovery windows on `(iv_surface, strikes, bars)` — bars clip every window to 2016-07+ (a real campaign mined 8.61y). Fix = task A1b (chain-only decoupled campaign) | `optionsr.agents.research.windows.resolve_windows`; §12 row 3 |
| **Payoff-transport gap** | ALL published signal evidence is delta-hedged/straddle returns; this programme trades defined-risk verticals/condors. Literature confirmed SILENT on that payoff — only the in-house R5 campaign can close it | audit §0; `_staging/LOCK-035-am-DRAFT-r5*` |
| **Capital-at-risk basis** | Gate returns currently = `net_pnl / premium_notional` (inflated basis); correct basis = max-loss (width − credit). Fix = task A6b | audit §4.3 |
| **UW (Unusual Whales)** | Options-flow vendor. **Operator ruling 2026-07-19: paper/live-side ONLY** — ≈2y partial-endpoint history, never a research-panel input; currently canceled; returns with the live ORATS intraday API | §6; §8.9–8.10 |
| **LOCK / amendment** | Operator-ratified decision records. `optionsr_logs/decisions/**` is OPERATOR-ONLY; agents stage drafts in `decisions/_staging/` | CLAUDE.md; LOCK-040 |
| **am-001/002/003** | LOCK-048 amendments: universe expansion doctrine / derived columns + free mirrors / raised publish ceilings (4M req / 30 GB iv_surface, 4M / 15 GB underlying_features) | `optionsr_logs/decisions/LOCK-048_amendment_00{1,2,3}*.md` |
| **P1.5 / P3.1 / P3.5** | Loop phases: data audit / no-new-data guard (SKIPs ticks until coverage advances) / crash-recovery preflight | `scripts/research/run_loop_cycle.py`; `src/optionsr/agents/research/` |
| **CPCV / PBO / K_eff / ΔZ / MDE** | Combinatorial Purged Cross-Validation · Probability of Backtest Overfitting · effective number of independent trials · selection-inflation z-shift · Minimum Detectable Effect (Sharpe) | AFML (manual §5, LOCK-027); `INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md` §B |
| **`current_paper` / `current_live`** | Registry promotion tiers. Today: `current_live = {}`; `current_paper = {regime_v0_1_0}` — the LOCK-006 regime CLASSIFIER, not a strategy sleeve | `models/registry.yaml` (write path: `scripts/promote.py` only) |
| **Board** | Three read-only reviewers (Auditor / Tester / Risk-Reviewer) — all must PASS to merge a promotion PR | `docs/architecture/three_groups.md` §6.3 |
| **Credit-stop / LLM ceiling** | Monthly LLM spend cap enforced by the loop: env `RESEARCH_LLM_MONTHLY_CEILING_USD` (default 300.0; set to **55.00** in the launchd plist). Snapshot 2026-07-18: $51.66 spent | `~/Library/LaunchAgents/com.optionsrr.research-cycle.plist:35-36`; `src/optionsr/agents/research/spend_ledger.py:37` |

---

## 0. The honest framing (what "institutional-grade" means here)

> **YOU ARE HERE** (main @ current HEAD; state audited @ 13f9c2f): the research/validation/governance loop is
> **BUILT, ARMED, and LIVE** (GATE 4 ✅). **DONE-LINE 5 = 1 of ≥3** unattended ticks — the ledger holds exactly one
> COMPLETED tick whose 3 admits all failed the four-metric gate. **GATE 5 (first survivor) is NOT reached** — 0
> strategies shipped; `gates.py` untouched (LOCK-027 constants unchanged). Registry: `current_live = {}`;
> `current_paper = {regime_v0_1_0}` **only** — the LOCK-006 *classifier*, not a ship-rule strategy sleeve.
> Methodology R1/R4/R5 are **merged but report-only / default-OFF** (#269/#270/#271, inert); R2 not built; R3 HELD.
> **Data-sufficiency (audited 2026-07-18): INSUFFICIENT-UNTIL-FIXED** — the 19.47y chain panel is real and
> quality-certified, but the gate as-wired is **bars-floored** (a real campaign mined an 8.61y window); σ_trial is
> **unmeasured + unwired**; the defined-risk payoff-transport is unproven; capital-at-risk basis absent (§12).
> **Loop status (2026-07-19):** launchd fires on cadence but **every tick since 2026-07-18T09:17:24Z is CRASHED —
> console credit exhaustion** (last clean-exit tick: HALTED 09:07:16Z); +$50 top-up planned. NOTE: the plist
> credit-stop `RESEARCH_LLM_MONTHLY_CEILING_USD=55.00` has **~$3.34 July headroom** at $51.66 spent — observed
> cycle costs run **$7–15** (last COMPLETED $7.39; last three army ticks $14.17/$13.99/$15.24) — **raise the
> ceiling to ≥~$102 with the top-up or the loop halts immediately** (§6, A0). The last three real ticks (2026-07-18 morning) were army cycles ending
> **HALTED** (mid-cycle R4 budget rail — by design; not completed ticks, so DONE-LINE 5 stays 1 of ≥3) with
> honest admits failing the gate (`gate_fail`/`gate_underpowered`). **Immediate autonomous step (after A0):** ≥2 more clean ticks → DONE-LINE-5 proof.
> **The institutional-grade finish lines are §9 (research), §10A (paper), §10B (live), and §13 (architecture ·
> data-ops · indicators) — all separate from the empirical GATE-5 survivor draw; the combined ALL-ARCS formula
> sits at §13's foot.**

Two things are simultaneously true and this plan holds both:
1. **The methodology + governance backbone is at or above institutional practice.** Re-audit (committed
   `optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-17_reaudit.md`): **EXCEEDS 9 / MEETS 25 /
   PARTIAL 37 / GAP 5** (76 criteria; up from 9/19/41/7). This session's merges (batch #262–267 + R1/R4/R5)
   move several PARTIAL→MEETS but the doc has not yet been recomputed.
2. **"Institutional-grade" is not only methodology.** ~19 of the remaining criteria are *structural residual*
   — single-operator scale, data breadth, no true OOS until paper/live, and an independent-organization
   validation function — that **no code change retires** (`INSTITUTIONAL §4`). Target: institutional-grade
   *methodology and governance* around a single-operator autonomous engine, honest about the scale/data/
   track-record ceiling, with a funded path to cross it at paper/live.

**The machine is ~built and LIVE; the fund does not exist yet.** We armed the hardest, most novel part —
the research/validation/governance engine — but it has produced **zero shippable strategies**, and the
execution half is scaffolded, not running. Roughly **halfway to a working *paper* fund; well short of live.**
The remaining distance is gated on an **empirical unknown** (does the frozen 19-year panel hold a survivable
edge at the DSR bar?), not just engineering.

---

## 1. Current state by arc (audited @ 13f9c2f)

| Arc | State | Read |
|---|---|---|
| **Governance / constitution / infra** | **~88–92%** | Institutional-grade: three-group + six-guild allow/deny (machine-mirrored), per-quant charter/write_scope (LOCK-040/041), `@stable_contract`+`mypy --strict` on contracts.py (+ a second strict override on `lib/afml` per pyproject), promote.py-only registry write path, CODEOWNERS, **live main ruleset with 9 required checks**. Residuals hygiene-grade (see §8). |
| **Data substrate** | **~80–85% landed; INSUFFICIENT-UNTIL-FIXED for the gate** | Core landed + **audited PASS** (DATA_AUDIT_703_2026-07-16, 6 dims/**34 checks**): strikes 2007→2026-06 (12,252 chain-bearing tickers), bars 2016→2026 gap-free, **iv_surface v1** (1,029,518 rows). Forward layers **incomplete**: iv_surface **v2** (deriv-version 3, stall frontier ~411 tickers) + underlying_features (~1,056 of 12,252 chain universe = **8.6%**) jobs **STALLED** — underlying_features status literally `pending-first-derivation`, iv_surface v2 = NOT-YET-DERIVED comment stamp (am-003 resume authorized, un-run); of the free mirrors **only CBOE (`cboe_index`) landed** (sec_master/8-K/FRED/FINRA/Form4/13F = merged code, no operator-run ingest). **Data-sufficiency audit 2026-07-18: INSUFFICIENT-UNTIL-FIXED — quantity ≠ gate-reachability (§12).** |
| **Research/discovery engine + arming** | **~85–90% built, LIVE** | GATE 4 crossed; launchd `com.optionsrr.research-cycle` loaded, last-exit-0; quant army + campaign_runner + four-metric gate + Board + promotion bridge + loop all built. **DONE-LINE 5 = 1 of ≥3 unattended ticks.** GATE 5 (survivor) **empirical, unproven** (first tick's 3 admits all failed). |
| **Methodology §1 A–H** | **~70–78%** | 5 of 8 merged **report-only/config-gated non-binding** (A/D/E/F/G). C (binding PBO/CPCV) **HELD for operator LOCK**. B (K_eff/ΔZ) **not built**. H **doc written** 2026-07-20 (`docs/architecture/model_risk_framework_sr26-2.md`); replication validator #261 merged + wired pre-Board (A2 done). See §4. |
| **Signals + indicators** | **~80–88% (code-complete)** | 21 clean-room indicators (13 TOS/225 + 8 TSP/112) + price_channels reconcile exactly; all 6 signal sleeves coded. **S-IV (ORATS) fully live** against the lake — **the ONLY research-panel signal sleeve.** The **5 UW sleeves are PAPER/LIVE-side only** (operator ruling 2026-07-19): UW carries ≈2y of partial-endpoint history — never sufficient for, and never an input to, the frozen 2007–2026 research panel; subscription currently canceled, returns at the paper/live phase alongside the live ORATS intraday API (forward-capture accrues from then). **No research milestone waits on UW.** |
| **Strategy sleeves** | **~25% (by design)** | H0–H3 rosters fixed; **3 of ~16 systems built** (H3 squeeze_ultra, H2 weekly_wires, H2 raf_full — real composite scores, registered). H0/H1 unbuilt (data/source-blocked). By design — the loop generates rule-based campaigns, not hand-built sleeves. |
| **Paper execution runtime** | **~35% (scaffolding)** | All six ladder nodes (L1 intent → L6 monitor) exist as real, unit-tested components with a hard **paper-only** boundary (LOCK-034 D4). **No orchestrator** wires L1→L6 into a running loop; no e2e ladder test; `state.db` not initialized (an init script exists). **The confirmed NEXT build directive.** |
| **Live (tastytrade)** | **~5% (arc); adapter COMPLETE** | The tastytrade **adapter is fully built** (~413 LOC, cert-sandbox hard boundary, LOCK-028 SDK pin) — *not* a stub. What is ~5% is the live **arc**: the reserved live-risk LOCK charter, risk caps, kill switch, correlation limits, SR-26-2 sign-off, httpx unification. |
| **Discretionary-support branch** | **~40%** | Recommendations-only, read-only, no broker creds (LOCK-034 D7), boundary enforced 3 ways. **Component 2 (scanner/radar) built + tested**; Components 1 (GEX/positioning), 3 (trade card + structure policy), 4 (alpha-mining) unbuilt. |
| **Actual output — strategies shipped / capital deployed** | **0%** | No system has passed the ship rule; no paper trade placed. |

---

## 2. The unified gate/milestone ladder

| # | Milestone | Gate | Status |
|---|---|---|---|
| 1 | Research loop ARMED + first tick RUNs clean | GATE 4 | ✅ 2026-07-17 |
| 2 | **DONE-LINE 5** — ≥3 consecutive unattended clean ticks (canonical definition + streak rule: glossary row) | — | 🔵 **best streak 1 — PAUSED, conservative restart post-A0**: every tick since 2026-07-18T09:17:24Z **CRASHED** (console credit exhaustion); resumes after **A0** (top-up + ceiling raise + loop-health verify, §11) |
| 3 | Falsification gate + K_eff live (binding) | R1-bind + R2 | ⏳ R1 built (report-only; final stance = A3); R2 not built (→ **A6**: wire `trial_sharpes` + measure σ_trial + n_study policy) |
| 4 | Binding PBO/CPCV | R3 (operator LOCK) | ⏸️ **HELD** for LOCK call |
| 5 | First ship-rule survivor **+ binding falsification + independent replication** → operator squash-merge → first `current_paper` **strategy sleeve** | **GATE 5** | ⏳ **empirical, uncertain** |
| 6 | Paper runtime wired + validated (Alpaca L1→L6) | Phase P | ⏳ next build directive |
| 7 | 30d clean paper + SR-26-2 sign-off → live LOCK charter | Phase L | ⏳ reserved, human-gated |
| 8 | First live trade (tastytrade) | human | ⏳ far |

Milestones 5–8 are **empirically gated** — sound methodology is necessary, not sufficient. The falsification
gate (R1) exists precisely to make "no survivor" the honest, frequent answer.

> **Ladder note (sequence correctness).** Rungs 3–4 (R2 K_eff, R3 PBO/CPCV) are a **parallel methodology-hardening
> lane, NOT spine rungs** — of the three shipped controls, **only R1-binding is a GATE-5 pass-condition**; R2/R3 do
> not block GATE 5. `current_paper` **already holds `regime_v0_1_0`** (the LOCK-006 classifier, not a strategy
> sleeve), so M5 is the first *strategy sleeve* there. The single critical path to GATE 5 is in §3 Track-1.

---

## 3. Forward plan (by track; every item tagged by what gates it)

Gating legend: **[now]** buildable immediately · **[LOCK]** needs an operator LOCK decision ·
**[survivor]** unlocks on first GATE-5 survivor · **[empirical]** an outcome, not a task ·
**[data/op]** needs an operator data action.

### TRACK 1 — Research side → GATE 5 (ACTIVE)

**Critical path — the single spine to GATE 5** (everything else in Track 1 is parallel/off-spine):
- **S1 `[now/data]` Data finish → coverage advance.** Un-stall iv_surface v2 + underlying_features (compute-only
  on the local mirror = `[now]`; **sidecar-only resume under the am-003 ceilings** — 4M req/30 GB iv_surface,
  4M/15 GB underlying_features); operator re-mirrors + runs the free mirrors `[data/op]`; re-run P1.5 to PASS.
  *Why it is the spine:* under the dry-guard (`src/optionsr/agents/research/dry_guard.py`, which supersedes the
  plain P3.1 "coverage not advanced → SKIPPED" rule), ticks keep RUNNING on the frozen window and only go
  `SKIPPED_DRY` once coverage is unchanged AND recent completed cycles admitted zero novel hypotheses against the
  same coverage fingerprint — so without S1 the loop can only re-mine the frozen (bars-floored) window until dry;
  a NEW-window survivor is impossible without S1.
- **S1b `[now]` Decouple a chain-only campaign from the bars floor** (audit §0/§2 — the gate never sees the 19.47y
  asset as-wired). The default loop binds discovery windows on `(iv_surface, strikes, bars)` → the 2016-07 bars
  floor; a real campaign mined an **8.61y** window — structurally un-passable at the DSR bar. Build an explicitly
  iv_surface+strikes-bound campaign path so the 19.47y chain panel can reach the gate; document honestly the
  **~17.1y-after-warm-up/OOS shortfall vs the 17.9y budget** and the **delta-1 OOS DSR>0.95 second hurdle**.
- **S2 Wire the two unenforced GATE-5 pass-conditions** (both required by M5, neither enforced today):
  (a) `[now]` wire `replication.py` (#261) as a **pre-Board** prerequisite; (b) `[LOCK→now]` **operator ratifies
  the final R1 stance — binding recommended** (`falsification_binding=True` + ratify the staged LOCK-035 R1
  amendment; = §11 A3) — today report-only, so a *falsified* survivor would still reach the promo PR.
- **S3 `[empirical]`** loop mines the advanced window → four-metric gate PASS → **binding** falsification PASS →
  independent replication PASS → Board unanimous → held-record → auto promo PR.
- **S4 `[operator = GATE 5]`** operator web-UI squash-merge → `promote.py --from-merged-manifest` → registry PR →
  first `current_paper` **strategy sleeve**.

*Off-spine (must NOT be drawn as GATE-5 prerequisites):* DONE-LINE 5 (autonomous, proves the loop runs); R2 K_eff
(build now, matures with trials); R3 binding PBO/CPCV `[LOCK]`; R5 campaign run; SR-26-2 doc; Phase-E `[now]`
hygiene; Lucky-Factors + ML-activation `[survivor]`; Phase P (survivor-triggered, buildable ahead).

- **DONE-LINE 5 accumulation** [empirical/autonomous]: let the launchd loop fire ≥2 more unattended ticks;
  then write the `RESEARCH_COMPLETE_EVIDENCE.md` DONE-LINE-5 machine proof.
- **Data finish (Phase B)** [data/op + now]: resume the **stalled iv_surface v2 + underlying_features**
  derivations (they halted at a few-hundred tickers); run the remaining free-source mirrors (sec_master,
  8-K, Form4/13F need runs; FRED needs an API key; FINRA needs dissemination dates); heal the 83 truncated
  strike-day zips (operator re-mirror); close the two open ORATS-summaries coverage gaps. Re-run P1.5 audit
  to PASS on the expanded substrate.
- **Methodology activation:**
  - **R2 — K_eff/ΔZ deflation + σ_trial measurement + n_study policy** [now → LOCK] (audit DU-1:
    σ_trial): build effective-multiplicity on signals (not raw scores); **WIRE `deflated_sharpe(trial_sharpes=…)`
    into the live gate calls** — the empirical path is coded (`dsr.py:46`) but `gates.py:473/565` pass no
    `trial_sharpes` today; **reconcile units first** (per-period vs annualized dispersion); **measure σ_trial on
    ~100 comparable clustered trials** (current baseline: n=4 pathological — UNMEASURED) and **publish detection
    power** alongside the point DSR; **decide the n_study policy** `[LOCK]` — the gate deflates on the per-study
    variant count, not the programme-wide clustered count (audit §1 two-edged crux: leniency rescues short panels
    but under-penalizes true multiplicity). **σ_trial viability threshold (the "single number that decides
    viability"):** σ_trial ≈ 0.23 → programme viable at ~100–150 clustered trials on the 19y panel; ≈ 0.5 → the
    DSR bar is unreachable → **escalate to operator (programme redesign).**
    (Supersedes CONSOLIDATED ledger P-4 DSR-N semantics — K_eff replaces the naive cumulative trial count.)
  - **Capital-at-risk return basis + borrow exclusion** [now → LOCK] (audit DU-3: capital-at-risk): gate returns
    are computed as `net_pnl / premium_notional` (return-on-**premium** — the inflated basis); re-base on
    **max-loss (width − credit)** and wire the HTB/borrow exclusion filter (`borrow_30d` is derived but feeds no
    sim). Costs themselves ARE already charged conservatively in-gate (2-leg far-touch + fees + spread-stress) —
    the audit softened that worry. Changing the return basis changes what the gate measures → **operator LOCK
    (LOCK-027 territory) before it binds.**
  - **R3 — binding PBO/CPCV** [LOCK]: promote PBO from report-only to a gate and/or make purged-CPCV the
    binding validation path. Biggest trust lever; **changes the binding validation path → operator LOCK.**
  - **Binding-flip decisions for R1/R4/R5** [LOCK]: the three shipped controls are report-only/inert by
    default; ratify the three staged `_staging/LOCK-035*` drafts if/when flipping any to binding
    (`RESEARCH_FALSIFICATION_BINDING`, the R4 flags, the R5 campaign).
  - **R5 payoff-transport campaign RUN** [now/op]: execute the pre-registered Cao-Han→vertical campaign
    (`scripts/run_r5_payoff_transport.py`) and surface the Board-visible transport verdict.
- **Phase E post-arming backlog** (ordered; none invalidates early cycles) [mixed]: effective-N into DSR
  (R2); un-park the 26 conftest-ignored tests [now]; incremental-contribution (Lucky-Factors) gate
  [survivor]; independent-replication in the promotion path (validator merged — wire as pre-Board) [now];
  spread-stress remainder + **costs.yaml broker refresh (still pins retired IBKR)** + early-assignment
  modeling [now]; promo-packet A1-pre-paper-memo benchmark/regime/structural-break additions [now] (the
  reporting memo `a1_pre_paper.py`, NOT §11 task A1); ML-activation checklist
  [survivor]; planted-look-ahead backport to squeeze_ultra/raf_full [now]; capped fundamentals family
  [LOCK]; **governance hygiene batch [now]** — the 8 sub-items: import-linter retired-sleeve cleanup;
  registry_guard trailer-note; R7 `new_quant.sh` smoketest fixes; feature_registry hygiene (ALL_40_UNIVERSE
  scopes, 121 empty `per_ticker` stubs, strategy_005 card desync); PYTHONHASHSEED test fixture; charter-validator
  tmp_path; two-way guild-allowlist parity test (§8.7); chaos-replay.yml missing-script fix (§8.8);
  **delisted-underlier retention verification** (option payoffs modeled through delist, Shumway-style —
  short-gamma convexity makes survivorship worse for options than equities; audit DU-4) [now];
  **widen the iv_surface validation past the 2-ticker QQQ/SPY spot check** (SPY `iv_pctile_1y` r=0.4735) [now].
- **Forward earnings calendar purchase** [data/op, paper-phase]: deferred to the paper/live phase (a cheap
  Zacks-class product or entitled ORATS/WSH fields); not needed for research-side solidification.
- **Panel-length primacy (window policy)** [now]: treat the 19-year panel as the scarce resource — window
  derivation needs ~18/19 years at N≈100 trials; favor CPCV-class reuse over walk-forward when ML activates.
  - **Wire independent replication into the pre-Board promotion path** [now]: `replication.py` (#261) is
    merged but is **not yet a promotion prerequisite** — GATE 5 requires it, so wire + test it before a survivor.
  - **Write the SR-26-2 model-risk framework doc** [now]: the H upgrade's written framework (three lines of
    defense: generator → independent validation → Board/operator) is unwritten — a [now] deliverable, distinct
    from the Track-3 SR-26-2 *sign-off* gate.
- **Exit:** a survivor clears the four-metric gate **and** the falsification audit **and** independent
  replication → operator squash-merge (**GATE 5**).

### TRACK 2 — Paper execution runtime (NEXT BUILD DIRECTIVE; Phase P) [survivor-triggered, buildable ahead]
Wire the six `agents/broker/` nodes into a **running, validated Alpaca paper** L1→L6 runtime: an orchestrator/
driver, e2e ladder integration test, `state.db`, reconciliation + TCA vs the sim's assumed fills, execution
guards (spread/leverage), equity circuit breakers, kill switch. Strict paper-parameter lock (no tuning in
paper). Scope gate: **paper-only** (LOCK-034 D4). Trigger: first survivor in `current_paper`; can be built ahead.
**Cross-track gate:** LOCK-029 D3 requires the httpx≥0.28 unification (Track-C item C1) **before any paper tier
is built** — see the §11 Track-B pre-gate.

### TRACK 3 — Paper → live (Phase L; reserved, human-gated) [LOCK]
After ~30 clean paper sessions: the reserved **live-risk LOCK charter** (a future not-yet-numbered LOCK — see
§8 LOCK-029 naming note), SR-26-2 model-risk sign-off, human-signature Board, operator merge, tastytrade
**cert→prod** enablement + live risk caps + portfolio correlation limits, and the **httpx≥0.28 data-stack
unification** (LOCK-029 D3 hard-ordering prerequisite for any live/paper/second-broker expansion).

### TRACK 4 — Discretionary-support branch (PARALLEL, independent) [now]
Finish Components 1 (GEX/gamma/max-pain positioning), 3 (IV-conditioned trade card + structure policy,
LOCK-034 D3), 4 (alpha-mining surfacing). Recommendations-only; no broker creds; read-only. Advances on its
own cadence.

### TRACK 5 — Steady-state operation (ONGOING) [now]
Weekly indicator-discovery rhythm (≤5/wk, LOCK-008); monthly Board sweeps; quarterly chaos-replay (fix the
missing script first, §8); Monitor-agent drift auto-pause.

---

## 4. Methodology §1 A–H status (institutional upgrades)

| Key | Upgrade | Status @ 13f9c2f |
|---|---|---|
| **A** | Falsification audit + 5 synthetic nulls (**R1**) | ✅ **merged** (#269), report-only/config-gated non-binding |
| **B** | K_eff/ΔZ effective-multiplicity deflation (**R2**) | ❌ **not built**, AND the coded `trial_sharpes`→DSR path is **unwired** (`gates.py:473/565` pass none; `dsr.py:46` has the param) — **task A6 `[now→LOCK]`**: wire + measure σ_trial (~100 clustered trials) + n_study policy; LOCK-035 amendment; σ matures as trials accrue |
| **C** | Binding PBO/CPCV (**R3**) | ⏸️ **HELD for operator LOCK**; only report-only PBO diagnostic (P-2) exists |
| **D** | LLM look-ahead control — FinCAD + ensemble + pre-2007 citation (**R4**) | ✅ **merged** (#270), all flags default OFF; complements detection harness #260 |
| **E** | Payoff-transport validation (**R5**) | ✅ **merged** (#271), report-only; campaign not yet *run* |
| **F** | Options-data hygiene / no-arb quote battery | ✅ **merged** (#267 via batch #268) |
| **G** | Multiple-testing hurdle — Harvey-Liu haircut + Lo serial-corr Sharpe | ✅ **merged** (#264/#263 via batch), report-only |
| **H** | Model governance / independent validation (SR-26-2) | 🟢 **doc written** `docs/architecture/model_risk_framework_sr26-2.md` (2026-07-20, task A5/C2 — SR 26-2/OCC 2026-13, 3 components, tier inventory, TLoD honesty register, LLM-layer governance, structural residuals); replication validator (#261) merged. Residual: wire replication as pre-Board = A2 `done`. |

The base **LOCK-035** (generated-family multiplicity) is already **ACTIVE** (Board-ratified in
`decisions/`); the three `_staging/LOCK-035*` **amendment** drafts (R1/R4/R5 treatment) await operator
ratification and wire nothing until then (`decisions/**` is operator-only). R2 (K_eff/ΔZ) is likewise a
LOCK-035 amendment when built.

---

## 5. Honest structural ceiling (what no code closes)
Per the re-audit's ~19 structural-residual criteria: per-hypothesis method-matching, a design-choice
multiverse, elevated MHT governance, **independent human peer review + separation of duties**, frozen-panel
**data breadth** (survivorship-free construction, delisting terminal-return modeling, CUSIP lineage), and a
**forward track record** need organizational scale, broader/vintage vendor data, and real paper/live
outcomes. Even a passed audit is *necessary, not sufficient* (`[Nikolopoulos-26]`); index-option edges are
capacity-bounded for institutions (`[Post-21]`). This plan closes everything code and near-term data can
close and **names** the rest as a funding/scale/time roadmap.

---

## 6. Standing operator dependencies (carry across sessions)
- **Data (research-side):** re-mirror the 83 truncated strike-day zips; strikes/bars mirror top-ups (auto
  re-open ticks + P3.4 lifts); FRED API key; FINRA dissemination dates; run sec_master/8-K/Form4/13F ingests;
  ORATS summaries 2025-05→06 top-up (subscription-pause gap).
- **Data (paper/live-phase — explicitly NOT research dependencies):** **Unusual Whales re-subscription** —
  operator ruling 2026-07-19: UW is **paper/live-side only** (conditioning + forward capture for the 5 UW
  sleeves; ≈2y partial-endpoint history — it never backfills the frozen 2007–2026 research panel; currently
  canceled). Returns together with the **live ORATS intraday API** (which, if historical intraday is also
  entitled, additionally unblocks the H0 book's research). Forward earnings calendar (cheap Zacks-class
  product or entitled ORATS/WSH fields) — same phase.
- **Loop (A0 — the FIRST action when credits land):** add **+$50 console credits** (planned 2026-07-19)
  **AND raise the launchd credit-stop** `RESEARCH_LLM_MONTHLY_CEILING_USD` in
  `~/Library/LaunchAgents/com.optionsrr.research-cycle.plist` (currently **55.00 with $51.66 already spent —
  ~$3.34 headroom**, while observed cycle costs run **$7–15** (last COMPLETED $7.39; last three army ticks
  2026-07-18: $14.17/$13.99/$15.24) — raise to **≥~$102** so the full top-up is usable in July, expect
  **~3–6 cycles from $50**; without the raise the loop BUDGET-HALTs on the first post-top-up cycle; reload the
  job after editing). Then run the **A0 loop-health verification** (§11). The launchd job must keep firing
  unattended for DONE-LINE 5.
- **Gates:** **GATE 5** web-UI squash-merge when the first survivor's promo PR appears.
- **Next arcs (operator-initiated):** the Track-2 paper-execution build directive; the Track-3 live LOCK charter.

## 7. Open decisions ledger (operator-owned)
| # | Decision | Options | Recommendation |
|---|---|---|---|
| R3 | Binding PBO/CPCV | promote PBO to a gate / make CPCV binding / keep report-only | LOCK discussion — biggest trust lever |
| R1/R4/R5 binding | Flip any shipped control to binding | ratify staged LOCK-035 draft(s) / keep report-only | **R1: rule the FINAL stance before mining resumes (with A0; binding recommended — A3)**; R4/R5: keep report-only until DONE-LINE 5 + more trials |
| R2 | K_eff/ΔZ semantics | build now / defer to trial accumulation | build the estimator now, amend LOCK-035 when trials support σ |
| hermes | Missing quant charter | commit `quants/hermes/charter.yaml` / de-list from `_registry.yaml` | reconcile (charter referenced but never committed) |
| costs.yaml | Broker cost refresh | IBKR→tastytrade/Alpaca schedules (LOCK-005 amendment) | refresh (still pins retired IBKR) |
| LOCK-029 naming | Doctrine drift (see §8) | renumber live charter / relabel docs | operator ruling |
| `regime_v0_1_0` | The only `current_paper` entry — a LOCK-006 classifier, not a strategy sleeve | exempt-LOCK note (infra classifier) / demote to RESEARCH | exempt note |
| n_study policy | Gate deflates on per-study variants, not the clustered programme count (audit §1 crux) | keep per-study / feed the clustered count / hybrid floor | decide alongside the R2 σ_trial measurement — LOCK |
| Capital-at-risk basis | Gate returns ÷ premium_notional vs ÷ max-loss (width − credit) | re-base (LOCK-027-territory amendment) / keep + disclose | **rule (either way) before any survivor binds** — re-base recommended; the build (A6b) is non-blocking, the RULING is a pre-survivor condition |
| LLM ceiling | July credit-stop $55.00 nearly spent ($51.66) | raise plist ceiling with the +$50 top-up / wait for the Aug rollover | raise now — DONE-LINE 5 is blocked otherwise |

*Closed ledger notes:* **P-4** (DSR-N semantics) — superseded by R2 K_eff (§3). **P-5** (Stage-A FDR) — resolved
**keep BH + PRDS rationale** (BH controls FDR under positive regression dependence; revisit only if a grid mixes
anti-correlated statistic families).

---

## 8. Discrepancy register (audit found; verify/correct — do not paper over)
These are gaps between what docs/handoffs *claimed* and what the repo *shows* @ 13f9c2f:
1. **`sec_master` "done" is false** — only the CBOE mirror actually landed; sec_master/8-K/FRED/FINRA/
   Form4/13F have merged code but **no operator-run ingest** (four-probe of `data/cache/mirrors/`).
2. **iv_surface v2 + underlying_features are STALLED**, not complete — v2 stall frontier ~411 tickers,
   underlying_features ~1,056; config stamps still `pending-first-derivation` / NOT-YET-DERIVED.
3. **Audit tally is GAP 5**, not GAP 3 — the committed `INSTITUTIONAL_GRADE_AUDIT_2026-07-17_reaudit.md`
   says EXCEEDS 9/MEETS 25/PARTIAL 37/**GAP 5** (76 total); the SESSION-12 handoff's "GAP 3" was wrong.
   (Expert-verified against the committed doc.)
4. **The tastytrade adapter is fully built, not "adapter stub only"** (plans mischaracterize it, PROJECT
   Track 3); the ~5% is the live *arc* (charter/caps/kill-switch), not the adapter.
5. **"LOCK-029" naming drift** — LOCK-029 is the *broker-stack-closure* lock (tastytrade-only, cert-only);
   the reserved *live-risk charter* is a **future not-yet-numbered LOCK**, yet CLAUDE.md + all three plans
   (and `tastytrade_adapter.py:151`, which names "a future LOCK-029 live" gate) call LOCK-029 the
   "reserved live-risk charter." Operator ruling needed (§7). Also: LOCK-029 D7.2's "grep alpaca returns no
   matches" acceptance criterion is now stale (`alpaca_adapter.py` exists).
6. **PR #262 badge shows CLOSED, but its code landed** — the reproducibility-manifest (`_reproducibility_
   manifest`) is on main via batch #268 (commit 251f44e is an ancestor of main); the CLOSED badge is the
   "Closes #262" keyword artifact, not "unlanded." (Verify in the expert pass.)
7. **Guild-allowlist parity is effectively one-way** (`test_allowlists_match_claude_md.py` enforces
   CLAUDE.md↔YAML token presence, but not full two-way glob parity — YAML-only globs aren't reverse-checked);
   CONSOLIDATED Phase E #8 "two-way parity test" is still **open**.
8. **`chaos-replay.yml` references a missing script** (`scripts/chaos_replay.py` absent) — the quarterly
   chaos-replay would fail if triggered.
9. **UW doctrine drift** — CLAUDE.md and `docs/signals/catalog.md` still say UW has "no historical API" /
   is research-capture-dependent. **Operator ruling 2026-07-19 supersedes:** UW carries ≈2y of
   partial-endpoint history, is **paper/live-side only**, and is currently canceled (returns with the live
   ORATS intraday API). This plan is amended; the two RULE docs still carry the stale phrasing — patch via
   a catalog/CLAUDE.md PR (operator-approved wording).
10. **This plan previously listed the UW resume as a §6 research-side dependency** ("unblocks 5 of 6 signal
    sleeves") — corrected 2026-07-19: moved to the paper/live-phase list; no research milestone waits on UW.

---

## 9. Research side is institutional-grade **SOLIDIFIED** when ✓ … (a PROCESS milestone — NOT the GATE-5 survivor draw)

**Read this first.** SOLIDIFIED (this §9) = the research/validation/governance **methodology** is complete and
hardened to institutional grade — reachable, checkable against the repo, and **independent of any empirical
outcome**. **GATE 5** (§2 M5 — first ship-rule survivor squash-merged to `current_paper`) is a **separate,
empirical** milestone. **A solidified research side can honestly, repeatedly draw ZERO survivors** — a chartered
success of the falsification-first constitution, not a failure. The source plans' "research side is DONE at that
merge" (CONSOLIDATED:183, RESEARCH_COMPLETE:324) is hereby scoped: **that merge is GATE 5, not §9.** Do not report
GATE 5 as the research-side finish line.

Tags: `done` · `[now]` buildable today · `[LOCK]` operator ruling · `[survivor]` unlocks on first survivor ·
`[structural]` no code closes it, deliberately excluded.

- **A. Data substrate served + audited** (DONE-LINE 1–2): iv_surface v2 + underlying_features **un-stalled**
  (partition for every (ticker,month) with a strikes partition) `[now/data]` (today ~411/~1,056; underlying_features
  `pending-first-derivation`, iv_surface v2 NOT-YET-DERIVED; am-003 sidecar resume authorized, un-run); **P1.5 audit re-run to PASS on the expanded substrate** `[now/data]`
  (current PASS is v1; widen the iv_surface validation past the 2-ticker spot check); free-source mirrors run or
  explicitly waived `[data/op]` (only `cboe_index` landed); **a chain-only decoupled campaign path exists** so the
  gate can actually run on the 19.47y chain panel (S1b) `[now]`; **delisted-underlier retention verified** `[now]`.
  *(UW is NOT on this list — paper/live-side only, operator ruling 2026-07-19.)*
- **B. Loop unattended-stable** (DONE-LINE 5): ≥3 consecutive unattended clean ticks (≥1 SKIPPED), zero registry
  diffs, spend reconciles ≤10% `[empirical/autonomous]` (historical best streak **1**; conservative restart
  post-A0 — the glossary DONE-LINE-5 row carries the canonical definition + streak rule).
- **C. Isolation + governance proofs** (DONE-LINE 3/4/7): R8 no-vendor-endpoint proof `done/[now-verify]`
  (the re-verify is owned by §11 **A5**); ETF-era retirement proof `done`; LOCK-048 am-001 + LOCK-030 am-001
  ratified + branch protection (9 checks) `done`.
- **D. Methodology §1 A–H in BINDING/WIRED form** (the crux — *merged-report-only does NOT by itself satisfy this*):
  **A** R1 falsification — `[LOCK]` ratify the staged LOCK-035 amendment to flip binding, OR rule report-only the
  deliberate final stance — **the report-only branch must amend the M5/GATE-5 "binding falsification"
  pass-condition in the SAME LOCK, else GATE 5 as defined can never pass** (today default-inert); **B** R2 K_eff/ΔZ — build estimator + **WIRE**
  `deflated_sharpe(trial_sharpes=…)` into the live gate calls (`gates.py:473/565` pass none today) + **measure
  σ_trial (~100 clustered trials, publish detection power) + n_study policy** `[now→LOCK]`, σ matures `[survivor]`
  (today NOT built/unwired — audit DU-1: σ_trial); **C** R3 binding PBO/CPCV — flip to a gate OR ratify
  report-only `[LOCK]` (full method-matched multiverse #44/#73/#24/#65 is `[structural]`, NOT retired by the flip);
  **D** R4 look-ahead — LOCK ruling on the OFF-by-default flags `[LOCK]`; **E** R5 — **RUN the Cao-Han→vertical
  campaign** with a Board-visible transport verdict `[now/op]` (driver operator-run), binding-flip `[LOCK]`; **F** quote/no-arb battery `done`
  (report-only is the correct terminal for an intake filter); **G** Harvey-Liu/Lo Sharpe surfacing `done` (correct
  terminal for a surfaced diagnostic); **H** wire `replication.py` (#261) as a **pre-Board prerequisite** `[now]` +
  write the **SR-26-2 model-risk framework doc** `[now]`; **I** capital-at-risk basis **RULED by LOCK before any
  survivor binds** — re-base (÷ max-loss, not premium) recommended — with the HTB/borrow exclusion wired
  `[now→LOCK]` (audit DU-3: capital-at-risk; the build is non-blocking, the ruling is the pre-survivor condition).
- **E. Audit bucket-(a) closed + re-scored**: ~11 code-closeable items merged (this session — #260/#261/#262-267) `done`;
  **re-score + commit the INSTITUTIONAL_GRADE_AUDIT** reflecting all merges `[now]` (stop citing GAP 5 as current);
  un-park the 26 conftest-ignored tests `[now]`.
- **F. Station ⑤ capability proven** (DONE-LINE 6a): bridge wired + a **dry-run** promo PR generated and the
  path-allowlist CI check tested `[now]`. (DONE-LINE 6b, the operator squash-merge of a *real* survivor, **is GATE 5** —
  outside §9.)
- **G. Out-of-scope, declared in writing**: bucket-(b) survivor/data-gated (effective-N empirical Var[SR] #10/#19/#20/#40,
  Lucky-Factors #14, IS→OOS shrinkage/decay/crowding/outcomes #31/#75/#7/#33) are `[survivor]`; the ~19 bucket-(c)
  structural residuals (independent human peer review + separation of duties + model inventory/tiering #16/#35/#36,
  elevated MHT t≥3/BH→BY #24/#65, spec-curve multiverse #73, power/Type-II #26, frozen-panel data breadth) are
  `[structural]` — retired only by org scale, vintage/broader data, and a real forward track record (§5).
  **§13 cross-note (2026-07-19):** model-inventory (#36) and role/credential separation (#16/#35) are
  PARTIALLY code/config-retirable per §13 ARCH-10/DATA-2; the genuinely structural remainder (an independent
  validation FUNCTION) stays here.

**When A–G are all ✓, the research side is institutional-grade SOLIDIFIED.** GATE 5 stays open until an empirical
survivor is drawn — and may stay open indefinitely without impugning §9.

## 10. Trading side is institutional-grade **SOLIDIFIED** when ✓ … (two venues; separate from any P&L/track-record outcome)

Same discipline as §9: these are **process/engineering finish lines**, separate from the empirical "did it make money"
outcome. A null forward result is a chartered success, not a failure.

### 10A — Alpaca **PAPER** execution runtime (Phase P / Track 2) — *~30–35%; components built, runtime absent*
The six ladder nodes (L1 intent → L6 monitor) exist unit-tested with a hard paper-only boundary; **no orchestrator
wires them, no e2e test, `state.db` not stood up, no TCA, no execution guards/circuit-breaker, no param-lock.**
Buildable **ahead** of a survivor:
- `[now]` L1→L6 **orchestrator/driver** (the keystone) + single entrypoint · **e2e ladder integration test** ·
  **`state.db` stood up** (init script exists) + **crash-recovery** proven (idempotent replay, no double-submit) ·
  **reconciliation + TCA vs the sim's ASSUMED fills** (clean-up-cost-aware, [Kolm-21] — the paper-vs-sim slippage/latency truth) ·
  **execution guards** (max-spread/leverage/liquidity, fail-closed in L3) · **equity circuit breaker** (drawdown/daily-loss auto-halt) ·
  **ladder-wide kill switch** (KILL → L1 stops, L3 rejects, L6 disarms) · **strict paper-parameter lock** (params hash-pinned at
  `current_paper` entry; CI fails on drift — no tuning in paper) · **L6 Monitor wired LIVE** (per-cycle CUSUM/Page-Hinkley/SPRT
  drift auto-pause) · **reproducible run manifest** (config/git/param hashes + seed).
- `[LOCK]` operator supplies numeric `risk_limits.yaml` thresholds + canonical kill/halt paths (today null fail-closed scaffold).
- `[survivor]` a survivor exists in `current_paper`; TCA populated from **real** fills within a **pre-registered** slippage tolerance;
  **~30-session CLEAN paper track record** per strategy (no unresolved reconciliation breaks / unexplained auto-pauses).
- `[structural]` genuinely independent human/organization forward-validates the record beyond the 30-session floor.

### 10B — tastytrade **LIVE** path (Phase L / Track 3) — *~5% arc; adapter COMPLETE, live path absent, HUMAN-GATED end to end*
- `done`: cert-sandbox hard boundary (un-bypassable `_assert_cert`), SDK `is_test` cross-validation, `BrokerAdapter`
  `@stable_contract`, banned-imports guard (ib_insync/ib_async/polygon/thetadata) — now ENFORCED by `tests/test_retired_vendor_imports_banned.py` in the required `pytest` check (#286), no longer doctrine-only.
- `[now]` (no survivor needed): **httpx≥0.28 data-stack unification** — the LOCK-029 D3 **hard-ordering gate** that
  nothing live/paper/second-broker may overtake · **draft the reserved live-risk LOCK charter** + resolve the LOCK-029
  naming drift (§8.5) · **author the live risk-cap schema** (per-position/max-contract caps, daily-loss kill, portfolio
  correlation limits, gross/net exposure) · **write the SR-26-2 model-risk framework doc** (shared with §9-H) ·
  **refresh `costs.yaml` off retired IBKR** to the tastytrade live schedule · the Phase-P orchestrator/state.db/e2e spine
  (inherited from 10A).
- `[survivor]` guards/kill switch **live-fired in paper** (actually halt on breach) · ≥30 clean paper sessions under the
  param-lock · TCA within a pre-declared tolerance over the record · risk caps/correlation limits **calibrated from the real
  paper record**, not guessed.
- `[LOCK]` **live-risk LOCK charter RATIFIED** (names the prod tier + live credentials) · binding validation gates ratified
  (R3 + LOCK-035 amendments) · per-strategy **SR-26-2 sign-off** (replication validator = second line) · **human-signature
  Board + operator squash-merge** for the specific strategy (live is human-gated end to end).
- `[structural]` separation of duties / role+credential separation (live creds segregated from paper + research) · SR-26-2
  model inventory + risk tiering (living register) · genuinely independent validation function · **forward LIVE track record**
  (real OOS P&L, capacity/quote-size tested [Post-21]) — the only true OOS the constitution can produce.

**Out of scope for §10** (owned elsewhere / empirical): producing the survivor (GATE 5, §9/§2); the forward P&L outcome;
data-breadth structural residuals (§5); the discretionary branch (Track 4, no broker creds); second-broker/Protocol
extensions (LOCK-029 D8).

---

## 11. EXECUTION ORDER — the properly-sequenced path to institutional-grade completion

> **⛔ SESSION-17 (2026-07-22) — THE LOOP IS HARD-PAUSED; the near-term critical path is the
> DATA FOUNDATION REBUILD in §12A (DF-1…DF-6), NOT this queue.** SESSION-16 proved the loop is
> idea-rich but data-starved (every campaign BLOCKED-ON-DATA/UNDERPOWERED). Do the §12A data-foundation
> sequence — purge the false-negative cache, ORATS field-recovery into a versioned `strikes_ext` (LOCK-048 am-005 — NOT an in-place re-transcode), realized-vol/volume unblock,
> and IND-10 (indicators→lake as discovery features) — BEFORE resuming/refuelling the loop. Those four are necessary, NOT sufficient: the binding resume gate is DF-6 (§12A) = DF-1…DF-4 **plus** A3 / MC-R4 flags ON / A6-slice / DU-4. The Q3
> arc-closure items below stay ∥-available.

Three tracks run in parallel (A research, B paper, C live), each internally ordered; cross-track dependencies
are called out. **Empirical gates** (a survivor; a clean paper record) are *outcomes, not tasks* — they cannot be
forced. **Structural residuals** (§5) are out of scope for code. Tags as §3/§9/§10.
Each track ends at its institutional-grade **SOLIDIFIED** checkpoint (§9 / §10A / §10B).

### TRACK A — Research (to §9 SOLIDIFIED, and toward the GATE-5 empirical draw). Start now.
A-spine (the survivor-gating set. **A1 ∥ A1b ∥ A2 ∥ A3 are mutually independent tasks — their JOINT
COMPLETION, not their order, is what gates a survivor.** The one true ordering constraint: A2 and the A3
ruling must be in place BEFORE mining resumes at A0 — see the A0 warning):
- **A0 `[op → now]` Restore the loop's fuel, then verify health.** Operator: **+$50 console credits** AND
  **raise `RESEARCH_LLM_MONTHLY_CEILING_USD`** in the launchd plist to **≥~$102** ($51.66/$55.00 spent —
  ~$3.34 headroom vs **~$14–15/cycle measured**; without the raise the first post-top-up cycle BUDGET-HALTs;
  reload the job after editing). Then verify (agent, read-only): the next ticks reach **real outcomes**
  (COMPLETED/SKIPPED — note HALTED = mid-cycle R4 rail, by design but NOT a completed tick,
  `run_loop_cycle.py:1463-1468`), zero registry diffs, `llm_spend_ledger` reconciles, and the P3.5
  crash-recovery preflight has cleared any stale locks/partial scratchpads from the CRASHED window
  (first CRASHED tick 2026-07-18T09:17:24Z; last clean-exit tick HALTED 09:07:16Z; pre-checked 2026-07-19:
  no KILL file, ENABLED armed, no LLM_BUDGET_NOTICE — the crashes are external credit-API 400s, the loop
  machinery itself is healthy and fired on cadence throughout).
  **⚠ SEQUENCING WARNING: mining resumes the MOMENT A0 lands.** Under the dry-guard
  (`dry_guard.py` — ticks RUN on the frozen window; `SKIPPED_DRY` only after coverage-unchanged AND recent
  completed cycles admit zero novel hypotheses), the loop will mine immediately — so **land A2 (replication
  pre-Board wire) and press the A3 R1-stance ruling BEFORE or simultaneously with A0**, or a survivor drawn
  in the early window reaches a promotion PR unreplicated and non-bindingly falsified — exactly the failure
  S2 exists to prevent. **DONE-LINE-5's streak restarts here (conservative rule — ≥3 fresh consecutive clean
  ticks post-A0; glossary row).** *Hard prerequisite for A8 and every tick-dependent item; all other A-items
  are buildable in parallel without credits.*
- **A1 `[now/data]` Un-stall data → coverage advance.** Resume iv_surface v2 + underlying_features (**am-003
  sidecar-only resume**, authorized 2026-07-17, un-run); re-run the P1.5 audit to PASS. *Why on the spine:*
  under the dry-guard (`dry_guard.py`; supersedes the plain P3.1 "coverage not advanced → SKIPPED" rule) the
  loop keeps re-mining the FROZEN (bars-floored) window until it goes `SKIPPED_DRY` — coverage advance is what
  re-opens fresh windows, so a NEW-window survivor is impossible without A1. (Operator, parallel: re-mirror
  the 83 zips; run the free mirrors.)
  **✓ =** `config/data_coverage.yaml` `iv_surface` v2 + `underlying_features` stamps flip from
  `pending-first-derivation` to dated coverage windows spanning the full chain universe (~12,252 tickers), AND a
  committed P1.5 re-audit artifact reads PASS on the expanded substrate.
- **A1b `[now]` Decouple a chain-only campaign from the bars floor** (= §3 S1b; audit "gate never sees the
  19.47y asset"). Explicit iv_surface+strikes binding; document the ~17.1y shortfall vs 17.9y and the delta-1
  OOS DSR hurdle. *Without A1b the gate mines 8.61y windows regardless of A1.*
  **✓ =** a campaign path exists whose binding datasets are exactly `(iv_surface, strikes)` (no bars), a recorded
  discovery window ≥ ~17y appears in its prereg/window artifact, and the campaign memo documents the residual
  shortfall + the delta-1 OOS DSR>0.95 hurdle in writing.
- **A2 `done` (#273, 2026-07-20) Wire `replication.py` (#261) as a pre-Board promotion prerequisite** (a
  GATE-5 pass-condition) **+ Station ⑤ (§9-F / DONE-LINE 6a): DRY-RUN promo PR + path-allowlist CI test.**
  **✓ =** the loop invokes `replication.py` BEFORE `run_board` as a hard prerequisite (replication FAIL blocks the
  promotion path), with a test proving a failing replication blocks promotion; AND a dry-run promo-PR artifact +
  a passing path-allowlist CI-check test exist; **AND an integration test drives the REAL production seam
  (`_make_replication_fn`) end-to-end against a committed prereg + a runner-produced `file://` artifact and
  asserts a LEGITIMATE survivor returns `REPRODUCED`.** ✅ *(2026-07-20: fugu's first build (#273) had the
  structure right but the production seam parked EVERY survivor — the prereg-first `git commit` advances HEAD
  past the pinned "campaign start" commit → `check_provenance` MISMATCH → `CANNOT_VERIFY` → `replication_blocked`
  for 100% of survivors, GATE 5 unreachable; stub-only tests missed it. **FIXED in the same PR:** the seam now
  replicates against a detached worktree at the pinned commit (fail-closed), + the real-seam integration test
  above. Verdict verified REPRODUCED on a legitimate survivor.)*
- **A3 `[LOCK→now]` Operator ratifies the FINAL R1 falsification stance — before any survivor.** Either
  **(recommended)** flip to binding: ratify the staged LOCK-035 R1 amendment + set `falsification_binding=True`;
  OR rule report-only the deliberate, LOCK-recorded final stance (which amends the M5 pass-condition by that
  same LOCK — §9-D-A grants this branch). (A2 ∥ A3.)
  **✓ =** a ratified LOCK in `decisions/` records the final R1 stance; if binding: the flag defaults True and a
  test proves a falsification-FAIL candidate cannot reach the promotion PR.
  → *After A0–A3 **+ the A7 capital-at-risk RULING (see A6b)**: the loop is fueled, mines advanced 19y chain
  windows, and any survivor is correctly gated. GATE 5 is reachable. (Joint completion, not order, is what
  gates the survivor — see the spine intro.)*

A-solidify (parallel to the spine; **none blocks GATE 5, with ONE carve-out: the A6b capital-at-risk RULING
(A7) must land before any survivor binds** (§7, §9-D-I) — the A6b *build* itself is non-blocking):
- **A4 `[now]` Re-score the institutional audit** (reflect this session's merges; stop citing GAP 5) — do this first, it's cheap.
  **✓ =** a re-scored `INSTITUTIONAL_GRADE_AUDIT_*` doc is committed that supersedes the GAP-5 tally, and this
  plan's §1/§8 references are updated to cite it.
- **A5 `[now]` Write the SR-26-2 model-risk framework doc** (shared with C2) · **run the R5 payoff-transport campaign**
  `[now/op]` (driver operator-run per PR #271; Board-visible verdict — audit DU-2: payoff transport; the ONE
  gap no data purchase can close) · **un-park the 26
  conftest tests** · **governance hygiene 8-item batch** · **costs.yaml broker refresh** · **delisted-underlier
  retention verification** · **widen the iv_surface validation past the 2-ticker spot check** · **re-verify the
  R8 no-vendor-endpoint proof (§9-C `[now-verify]`)** · promo-packet **A1 pre-paper memo** additions
  (benchmark/regime/structural-break — the reporting memo, NOT task A1).
  **✓ =** each named artifact exists: the SR-26-2 doc committed **✅ (`docs/architecture/model_risk_framework_sr26-2.md`, 2026-07-20)**; an R5 campaign report with a Board-visible
  transport verdict (`scripts/run_r5_payoff_transport.py` output); the conftest ignore-list emptied of the 26;
  the 8 hygiene sub-items merged; `config/costs.yaml` cites tastytrade/Alpaca schedules (not IBKR); a
  delist-retention verification memo; the widened iv_surface validation lands in the next P1.5 run.
- **A6 `[now→LOCK]` Build + WIRE the R2 K_eff/ΔZ estimator** (audit DU-1: σ_trial): wire
  `trial_sharpes=` into the live gate calls (`gates.py:473/565`), reconcile units, **measure σ_trial on ~100
  comparable clustered trials**, publish detection power, **decide the n_study policy** `[LOCK]` + LOCK-035
  amendment (σ matures with trials).
  **✓ =** every live `deflated_sharpe(...)` gate call passes `trial_sharpes=`; a units-reconciliation note
  (per-period vs annualized) is committed; a σ_trial measurement memo exists with the value + detection power;
  the n_study policy is a staged-or-ratified LOCK-035 amendment.
- **A6b `[now→LOCK]` Capital-at-risk re-basing + borrow exclusion** (audit DU-3): gate returns ÷ max-loss
  (width − credit) instead of ÷ premium_notional; wire the HTB filter. Return-basis change → operator LOCK.
  **✓ =** the sim/gate can compute return-on-max-loss (config-gated OFF until the LOCK ratifies), the HTB/borrow
  exclusion filter is wired into the campaign path, and the LOCK draft is staged.
- **A7 `[LOCK]` Operator rulings:** R3 binding PBO/CPCV; R4/R5 binding flips; regime_v0_1_0 disposition; hermes
  charter; LOCK-029 naming; **n_study policy** (with A6); **capital-at-risk basis** (with A6b); **LLM ceiling raise** (with A0).
  → **§9 SOLIDIFIED when A0+A1+A1b+A2+A3+A4+A5+A6+A6b+A7 done AND DONE-LINE 5 (≥3 ticks) complete** (A2
  includes the §9-F dry-run proof; A5 includes the §9-C R8 re-verify — so the formula covers §9 A–G in full).
  *Research side is institutional-grade. Independent of any survivor.*

A-empirical (outcomes, not tasks):
- **A8 `[empirical/autonomous]` DONE-LINE 5** accrues (≥3 unattended ticks); the loop mines → *maybe* a survivor.
- **A9 `[operator = GATE 5]`** on a survivor: squash-merge → first `current_paper` **strategy sleeve**. *May never fire — a chartered success.*

### TRACK B — Alpaca paper runtime (to §10A SOLIDIFIED). In parallel with Track A (does NOT wait for a survivor) — but behind ONE cross-track gate:
**Pre-B gate = C1 (httpx≥0.28 unification).** LOCK-029 D3 verbatim: *"Before any second broker adapter, any
paper tier, or any live tier may be **built**, the data stack MUST be unified to `httpx>=0.28`"*
(`LOCK-029_broker_stack_closure.md:72-78`). The six ladder *components* already exist on main; whether D3 reads
as gating further paper code or the running paper runtime, **under either reading C1 must precede B1.** (The
operator may alternatively record an explicit LOCK-029 amendment re-scoping D3 — until then this plan treats
C1 → B1 as binding.)
- **B1 `[now]` Stand up `state.db`** (init script exists) → **build the L1→L6 orchestrator/driver** (the keystone every other item hangs off).
- **B2 `[now]` e2e ladder integration test** + **crash-recovery** (idempotent replay, no double-submit).
- **B3 `[now]` Reconciliation + TCA vs the sim's assumed fills** (clean-up-cost-aware, [Kolm-21]).
- **B4 `[now]` Execution guards** (spread/leverage/liquidity) + **equity circuit breaker** + **ladder-wide kill
  switch** + **strict paper-parameter lock** + **L6 Monitor wired live** + **reproducible run manifest**.
- **B5 `[LOCK]` Operator supplies** numeric `risk_limits.yaml` thresholds + canonical kill/halt paths.
  → **Paper ENGINEERING solidified when B1–B5 done** (ready for a survivor).
- **B6 `[survivor]` (needs A9)** first survivor trades paper → TCA from REAL fills within a pre-registered tolerance
  → **~30-session clean record** per strategy. → **§10A SOLIDIFIED.**

### TRACK C — tastytrade live (to §10B SOLIDIFIED). Human-gated end to end; after paper.
- **C-data `[data/op, future]`** — the paper/live-phase data arrivals land HERE, not in Track A: **UW
  re-subscription** (operator ruling 2026-07-19: live/paper conditioning + forward capture only; ≈2y
  partial-endpoint history) and the **live ORATS intraday API**. Neither is a dependency of any research
  milestone (§2/§9); the ORATS intraday API additionally carries the conditional H0-book research unblock
  *if historical intraday is also entitled* (§6).
- **C1 `[now]` httpx≥0.28 data-stack unification** — the LOCK-029 D3 **hard-ordering gate**: per the LOCK's
  verbatim text it must complete before ANY paper tier is built (i.e., **before B1**, see the Track-B pre-gate),
  not merely before live enablement. Homed here because Track C owns the broker stack; it fires first.
- **C2 `[now]` Draft the reserved live-risk LOCK charter** (+ resolve LOCK-029 naming, §8.5) · **author the live
  risk-cap schema** (caps, daily-loss kill, portfolio correlation limits, exposure) · **SR-26-2 doc** ✅ (shared w/ A5, `docs/architecture/model_risk_framework_sr26-2.md`).
- **C3 `[survivor + 30d paper]` (needs B6)** guards live-fired in paper; risk caps/correlation limits **calibrated
  from the real paper record**.
- **C4 `[LOCK]`** ratify the live-risk LOCK charter; per-strategy SR-26-2 sign-off; **human-signature Board +
  operator squash-merge** for that strategy.
- **C5 `[human/live]`** first live trade (tastytrade cert→prod). → **§10B SOLIDIFIED when C1–C4 done + a strategy passes.**

### TRACK D — Parallel / ongoing (independent of A/B/C)
- Discretionary Components 1/3/4 (recommendations-only) · Steady-state ops (weekly discovery ≤5/wk; monthly Board;
  quarterly chaos-replay — **fix the missing `scripts/chaos_replay.py` first**, §8.8; Monitor drift auto-pause).

### OUT OF SCOPE — no code closes these (§5 structural residuals)
Independent human peer review + separation of duties + model inventory/tiering + third-line audit; frozen-panel
data breadth (survivorship-free construction, delisting terminal-return, CUSIP lineage); a forward LIVE track
record. **Named, not scheduled** — they need org scale, vendor/vintage data, and real time.

### THE FULL TASK SEQUENCE — the single consolidated queue (spine + §13 arcs + operator lane + empirical)

**This subsection is the canonical execution queue.** Any builder — a session agent or fugu — executes the
AGENT BUILD QUEUE top-down, skipping items already `done` and items whose ✓-criterion is already met.
Every task ID resolves to its full definition (scope + ✓-criterion) in §11 Tracks A–D or §13.

> **SESSION-15 END (2026-07-20): see `optionsr_logs/SESSION_HANDOFF_2026-07-20.md` for the full delta + the DECIDED IND-9 spec.** Also merged direct: SR-26-2 doc (#277), IND-2 (#278), ARCH-8 (#279).
>
> **SESSION-16 (2026-07-20): 6 PRs merged to `main`** — IND-9 (#281), ARCH-6 (#282), ARCH-9 (#283), IND-3 (#284), DATA-4 build (#285), + the §10B banned-imports guard (#286, from the complete audit). A full project audit (2026-07-20, 18 agents) verdict = **on-correct-path, yes-with-caveats**; this commit syncs the plan to that audit (status flips + drift fixes). Still operator-owed and unchanged: **A0** (credits + ceiling ≥~$102 + reload) · **A3** (R1 stance) · push the 6 loop-trial commits.
>
> **PROGRESS (2026-07-20, fugu build round 1 — all merged to `main`):** ✅ **A2** `done` (#273 — replication
> pre-Board wire + §9-F dry-run packet + the provenance-against-pinned-commit **fix** so survivors aren't all
> parked) · ✅ **ARCH-7** `done` (#274) · ✅ **IND-8** `done` (#275). **NEXT for the builder:** Q2 = **A1/A1b**
> (needs the operator data actions in §6) then **A6/A6b/A5**; Q3 remaining (after SESSION-16) = **ARCH-2, ARCH-5, IND-1, IND-6, IND-7, DATA-5, DATA-9, ARCH-10**. Still operator-gated and
> unchanged: **A0** (credits + ceiling ≥~$102) and **A3** (R1 stance) must both land before the loop refuels —
> A2 being `done` satisfies the code half of rule 1, the A3 ruling is still owed.

**Hard ordering rules (verified against the repo — violating either breaks a LOCK or the gate's integrity):**
1. **A2 + the A3 ruling in place BEFORE or simultaneously with A0 — i.e., before mining resumes.** The
   dry-guard (`dry_guard.py`) resumes mining the moment credits land; an early survivor must not reach a
   promo PR unreplicated / non-bindingly-falsified.
2. **C1 BEFORE B1.** LOCK-029 D3 verbatim: httpx≥0.28 unification precedes ANY paper tier being built
   (`LOCK-029_broker_stack_closure.md:72-78`).
3. Items marked ∥ are order-free within their band — **joint completion, not sequence, is what gates.**

**AGENT BUILD QUEUE** (priority order; all `[now]` unless tagged; bands **Q1–Q5** — named Q, not B, to avoid
colliding with the Track-B task IDs B1–B5; Q2–Q5 are ∥-safe internally):

| Band | Seq | Tasks | What lands |
|---|---|---|---|
| **Q1 — pre-fuel (before A0)** | 1 | **A2** | `replication.py` pre-Board wire + §9-F dry-run promo PR + path-allowlist CI test |
| | 2 | **A4** | re-scored institutional audit committed (stop citing GAP 5) |
| — | ⏸ | *(A0/A3 = operator; queue continues without waiting)* | |
| **Q2 — gate-integrity** | 3 | **A1** `[now/data]` ∥ **A1b** | derivations resumed (am-003) → P1.5 PASS · chain-only campaign off the bars floor |
| | 4 | **A6** `[now→LOCK]` ∥ **A6b** `[now→LOCK]` | `trial_sharpes`→DSR wire + σ_trial measurement + n_study draft · capital-at-risk re-base + HTB filter (config-gated OFF until LOCK) |
| | 5 | **A5** | SR-26-2 doc ✅ (`docs/architecture/model_risk_framework_sr26-2.md`) · **run R5** `[now/op]` (driver is operator-run per PR #271 — agent prepares, operator executes) · un-park 26 tests · hygiene 8-batch · costs.yaml refresh (staging the LOCK-005 successor draft = the agent's share of the ✓; completes at ratification) · delist verification · iv-validation widening · R8 re-verify · A1-pre-paper-memo additions |
| **Q3 — §13 arc closes** | 6 | **ARCH-2, ARCH-5, ARCH-6, ARCH-8, ARCH-9** ∥ (ARCH-7 `done` PR #274 pending merge; **ARCH-3** now `[op]` — audit doc already tracked, residual is operator-only) | pre-commit dispatcher · workflows self-write hole (ARCH-5 push-ruleset leg completes after operator ARCH-4) · SHA-pin actions · secret-scanner widening · ruleset export/drift check |
| | 7 | **IND-1, IND-3, IND-4 (harness build only), IND-6, IND-7, IND-9 (IND-2 `done`, IND-8 `done`)** ∥ | roster-census guard · originals hash-pin · 21/21 frozen pins · parity-harness build (export feeds stay operator-lane) · LOCK-008 cap check · card re-pointing · legacy-freeze import contract · truncation-probe hardening |
| | 8 | **DATA-4, DATA-5, DATA-9** ∥ | QA cadence · DR runbook + drill (mirror leg now, raw leg after DATA-1) · vendor-schema probe |
| | 9 | **ARCH-10** `[now→LOCK]` | model-inventory schema + CI (tier classification LOCK → operator lane) |
| **Q4 — broker-stack gate** | 10 | **C1** | httpx≥0.28 unification (rule 2 — must precede band Q5) |
| **Q5 — paper runtime** | 11 | **B1→B4** (Track B) | state.db + L1→L6 orchestrator → e2e + crash-recovery → reconciliation/TCA → guards + circuit breaker + kill switch + param-lock + L6 Monitor + run manifest |
| | 12 | **C2** | live-risk LOCK charter DRAFT (staged) + risk-cap schema + LOCK-029 naming-resolution draft |
| **∥ any time — Track D** | — | discretionary Components 1/3/4 · `scripts/chaos_replay.py` fix | recommendations-only lane, independent |

**OPERATOR LANE** (★ = gates adjacent agent/loop work; full definitions in §6/§7/§11/§13):
- ★ **A0** — +$50 console credits + raise `RESEARCH_LLM_MONTHLY_CEILING_USD` → ≥~$102 + reload job → A0
  health-verify runs. Unblocks A8 ticks. **Do A3 in the same sitting** (rule 1).
- ★ **A3** — final R1 falsification stance (binding recommended; report-only-final must amend M5 in the same LOCK).
- ★ **A7 capital-at-risk ruling** — before any survivor binds (with A6b). Rest of A7: n_study policy (with A6),
  R3 PBO/CPCV, R4/R5 flips, regime_v0_1_0, hermes charter, LOCK-029 naming, LLM ceiling, **ARCH-10 tier LOCK**
  (3-tier classification + revalidation cadence, with the ARCH-10 schema build).
- **ARCH-1** (make write-scope/secret-scan/guild_hook merge-blocking) · ★ **ARCH-4** (push ruleset — gates
  ARCH-5's ✓, whose push-ruleset leg waits on it).
- **DATA-1** (upload the 169 GB raw ORATS archive — single-copy risk) · **DATA-2** (IAM RW/RO bootstrap) ·
  **DATA-3** (lifecycle policy) · **DATA-6** (topology LOCK) · **DATA-7** (credential rotations) ·
  **DATA-8** (evidence-chain ruling).
- **§6 research-side data actions** (83-zip re-mirror · free-mirror ingests · FRED key · FINRA dates · ORATS
  summaries top-up) — these gate A1's FULL ✓; the compute-only resume proceeds without them. `[future]`:
  the Track C-data arrivals (UW re-subscription + live ORATS intraday) land at the paper/live phase.
- **IND-4 export feeds / IND-5** (vendor chart exports — the IND-4 harness itself is queued, seq 7) ·
  **B5** (numeric `risk_limits.yaml` thresholds).
- **GATE 5** — web-UI squash-merge when a real survivor's promo PR appears.

**EMPIRICAL — outcomes, not tasks (cannot be forced or built):**
**A8** DONE-LINE 5 (≥3 fresh consecutive clean ticks post-A0, conservative streak rule) → *maybe* **A9 = GATE 5**
(first survivor; may honestly never fire) → **B6** (survivor trades paper → ~30-session clean record → §10A
SOLIDIFIED) → **C3–C5** (live path, human-gated end to end → §10B SOLIDIFIED).

**Terminal state:** the **ALL-ARCS INSTITUTIONAL-GRADE** formula at §13's foot.

---

## 12. Data-sufficiency verdict (2026-07-18 audit) — every gap mapped to a task

**Verdict: INSUFFICIENT-UNTIL-FIXED** (adversarially hardened; full report
`optionsr_logs/audits/DATA_SUFFICIENCY_AUDIT_2026-07-18.md`). Three thresholds: honest research =
**qualified yes, only on a chain-only decoupled campaign** (not wired today, A1b); **expect a survivor — NO**;
**institutional/live — NO**. The data owned is a genuine asset (19.47y certified chain panel, 12,252 tickers);
the blockers are *measure/wire/validate*, *not* "buy more data."
*(Numbering note: the audit's ranked "decisive unknowns" **DU-1…DU-4** — σ_trial, payoff-transport,
capital-at-risk, delisted-underlier — correspond to table rows **1, 4, 5, 7** below; row numbers are this
table's own frame.)*

| # | Audit gap | Audit verdict | Plan item |
|---|---|---|---|
| 1 | σ_trial unmeasured (n=4 pathological) + empirical `trial_sharpes`→DSR path coded but UNWIRED (`gates.py:473/565`) | UNKNOWN-UNTIL-MEASURED — the single viability decider | **A6** |
| 2 | n_study vs programme multiplicity (gate deflates per-study; two-edged crux) | policy undecided | **A6 + A7 `[LOCK]`** |
| 3 | Gate never runs on the 19.47y chain asset (bars-floored loop; real campaign = 8.61y window; decoupled ≈17.1y < 17.9y + delta-1 OOS hurdle) | INSUFFICIENT-AS-WIRED | **A1b** |
| 4 | Payoff-transport (delta-hedged/straddle evidence → defined-risk vertical/condor payoff) — literature confirmed SILENT | INSUFFICIENT — no data purchase closes it | **A5 (run R5)** |
| 5 | Capital-at-risk basis (÷ premium_notional, not ÷ max-loss) + borrow placeholder unwired | PARTIAL | **A6b** |
| 6 | Derived features stalled: underlying_features 1,056/12,252 (8.6%, status `pending-first-derivation`); iv_surface v2 NOT-YET-DERIVED (am-003 resume authorized, un-run) | INSUFFICIENT | **A1** |
| 7 | Delisted-underlier retention unverified (short-gamma convexity worsens survivorship for options) | UNVERIFIED | **A5** |
| 8 | iv_surface validation = 2-ticker QQQ/SPY spot check (SPY r=0.4735) | thin | **A5** |
| 9 | Bars 9.99y (vendor floor 2016-07-05, un-reconstructable) — bars-derived families length-short; "fails" conditional on rows 1–2 (σ_trial, n_study) | INSUFFICIENT on length | **two-track certification stands (am-002 A1.3); A6 decides viability** |
| 10 | Loop fuel: console credits exhausted (ticks CRASHED since 2026-07-18) + plist ceiling ~$3.34 headroom | operational | **A0** |

**Softened by the audit:** execution costs ARE charged in-gate conservatively (2-leg far-touch + fees +
spread-stress past full quoted spread) — the "no cost gauntlet" worry was overstated.
**Irrelevant to every row above:** Unusual Whales (operator ruling 2026-07-19 — paper/live-side only; §6, Track C-data).

---

## 12A. DATA FOUNDATION REBUILD — the gate to resuming the loop (SESSION-17, 2026-07-22)

**Why this section exists.** SESSION-16 refueled the research loop; it ran ~17 hrs / ~$150 and generated 4
high-quality, mechanism-grounded hypotheses — but **every campaign returned BLOCKED-ON-DATA or UNDERPOWERED**
(0 gate verdicts, 0 survivors, 0 cemetery deaths). The loop is **idea-rich and data-starved.** An 11-agent
lake-confirmation audit (2026-07-22, registry-claim vs actual-S3 vs reader-loadable, adversarially verified)
mapped exactly what the lake has vs what the campaigns need, and the operator issued three build directives.
**The loop is HARD-PAUSED** (`optionsr_logs/research/KILL` dropped + `launchctl bootout` of
`com.optionsrr.research-cycle`) and must NOT resume until the **full DF-6 gate** clears — **DF-1…DF-4** land **AND** A3 (the MC-R1 falsification stance) ruled binding, MC-R4 look-ahead flags ON, the A6 minimum slice built, DU-4 verified (the DF-6 row in the task-sequence table below is the binding statement). Standing caveat (unchanged from
§12): *"the loop running ≠ a survivor is coming"* — this rebuild makes the research HONEST on data we already
own; it does not promise an edge.

**Lake confirmation results:**

| Dataset | Reality | Gap |
|---|---|---|
| Massive **stocks** bars | ✅ PRESENT — all source cols (OHLC + `volume` + `transactions`), 2016-07→2026-07, ~23,452 tickers | none |
| Massive **indices** | ✅ PRESENT — `day_aggs` (OHLC; indices have no volume) + `minute_aggs` 2025-26 | none |
| ORATS **strikes** | ✅ coverage-complete 2007-2026 (manifest matches to the row) BUT only **14 of 39** columns transcoded | 25 dropped fields (`smoothSmvVol`, `extVol`, IV bid/ask, rates, theos, `stkPx`) — **recoverable from the LOCAL 169 GB bulk, no API** |
| **iv_surface** v1 | ✅ PRESENT + validation-PASSED, full 12,252 tickers | v2 vol family only an `A*`-prefix sliver |
| **underlying_features** (hv / dollar-vol) | ⚠️ PARTIAL — 1,000/12,252 tickers derived 2026-07-17 (registry says "pending" = stale) | 11,252 tickers absent; cross-section non-canonical |
| **hvs** (realized vol) + **dailies** (volume) | ❌ MISSING from S3 — only a stale **SPY-only** local cache | **the binding blocker.** NOT in the ORATS Strikes bulk (separate datasets) → derive from Massive bars |
| **21 clean-room indicators** | ❌ NOT in the lake; the research loop cannot see them | operator directive: materialize as **discovery** features |

**The live trap:** the stale SPY-only `data/cache/orats_lake` lets ETF/index campaigns "run" degenerately off
one warm ticker (CAMP-9159 fired 150 unconditional long-puts, pre-gate Sharpe −1.07) while single-name
campaigns block cleanly → **the loop currently produces FALSE NEGATIVES, not honest blocks.** Purge/gate first.

**Signal-layer reality (informs why this matters):** of the 6 signal sleeves, only **S-IV** (ORATS/IV-surface)
is backtestable against the lake; the other 5 (S-FLOW/S-GEX/S-NETP/S-DP/S-SM) are **Unusual-Whales
capture-dependent** (no historical API) — **set aside by operator, 2026-07-22**, a forward-only paper-phase
build. So near-term signal DISCOVERY = **S-IV data-features + the 21 indicators**, over owned data only.

**Operator directives (2026-07-22):** (1) recover **all 39** ORATS Strikes columns; (2) confirm Massive
stocks+indices carry all columns (✅ verified complete); (3) **add the 21 indicators into the lake** as
loop-visible discovery features.

### DATA FOUNDATION TASK SEQUENCE — the loop stays paused until the DF-6 gate clears (DF-1…DF-4 **plus** A3 / MC-R4-ON / A6-slice / DU-4)

| # | Task | Owner | What lands |
|---|---|---|---|
| **DF-0** | `done` Hard-pause the loop | agent | KILL flag + `launchctl bootout`; zero credit burn on the bad-data state |
| **DF-1** | `done` Kill the stale-cache trap + honest data-gate | **agent** | purge/ignore `data/cache/orats_lake`; a preflight that **BLOCKS** any campaign whose trigger dataset is not materialized in S3 (ends false negatives immediately) |
| **DF-2** | ORATS Strikes field-recovery (**LOCK-048 am-005**) | **agent build → operator S3 write** | recover the ~25 dropped SMV fields (`smoothSmvVol`, `extVol`, IV bid/ask, rates, theos, `stkPx`/`spot_px`) from the **local bulk** (no API) into a **NEW versioned per-contract derived dataset** `strikes_ext` keyed 1:1 to `strikes` — **frozen `strikes` v1 stays byte-identical** (am-002 R3; the earlier "widen the transcode / re-upload" wording is superseded by am-005 — an in-place rewrite the ratified LOCK forbids). Roles/aliases/provenance pinned at build; update `config/data_coverage.yaml` |
| **DF-3** | Realized-vol + volume unblock (**binding**) | **agent build → operator run** | (a) finish `underlying_features` full-roster derivation from Massive bars — compute `hv_20d`/`hv_60d` BOTH close-to-close (ORATS-convention parity) **AND range-based (Yang-Zhang, optionally Garman-Klass)** from the same Massive OHLC (~5-7x precision, removes the errors-in-variables attenuation on every vol-regime feature — Fable audit R4 / Molnár 2012); `derive_underlying_features.py`, v=2, operator-run (needs corpactions + budget ceilings); (b) rewire the ETF-volume campaign to Massive `volume` (already in lake) |
| **DF-4** | **IND-10** — materialize the 21 indicators into the lake | **agent build → charter LOCK** | (a) PIT-safe pipeline computes the 337 sub-parts (13 TOS/225 + 8 TSP/112) per (ticker, date) from Massive bars → a versioned derived layer (clean: indicators are already causal (IND-9) + regression-pinned (IND-3)); (b) register the sub-parts in the hypothesis-generator feature catalog so the loop mines them; (c) **multiplicity control (Fable audit R1/R7):** pre-register the 337 sub-parts' feature **taxonomy** (21 clusters + declared families), estimate **K_eff** by correlation-clustering (López de Prado–Lewis 2019), **activate the empirical `trial_sharpes` path** (LOCK-035 am-002 plumbed it into BOTH `deflated_sharpe(...)` calls in `gates.py`, but `CampaignResult.trial_sharpes`/`.oos_trial_sharpes` are still unpopulated, so σ_SR is still noise-only — LOCK-051 D7), publish BOTH the raw cumulative-configuration floor AND K_eff with every gate verdict; (d) **finite discovery budget — see LOCK-051 D2/D3/D4/D5 (BINDING; this clause no longer states the number).** The earlier wording here ("minBTL exceeds the 10y bars panel at ~1,000 cumulative configurations; aim the widest searches at the 19.47y chain panel") was wrong in two ways and is STRUCK: the gate never evaluates on a raw 10y panel, and the 19.47y chain-panel headroom is unavailable to bars-derived features. LOCK-051 D3 states the ceiling as a RULE recomputed per campaign from `windows.resolve_windows()`, and identifies the **disjoint delta-1 OOS window** — not the discovery window — as the binding leg. LOCK-051 D4 records that IND-10 therefore has **no ADVANCE path** under the current wiring and is chartered DISCOVERY-ONLY; (e) **LOCK**: promote indicators confirmation-only (LOCK-034 D2) → **discovery-eligible** — record any deviation from these conditions IN the LOCK |
| **DF-5** | Registry reconciliation | **agent** | fix `data_coverage.yaml` drift: `underlying_features` pending→partial, `iv_surface` v2 stale, add `hvs`/`dailies`/indicator vocabulary, bars ticker-count/coverage-end stamps |
| **DF-6** | Resume the loop | **operator** | ONLY after DF-1…DF-4 **AND the statistical guards bind (Fable audit R1 — preconditions, not parallel work):** **A3** R1-falsification ruled **binding**; **R4** LLM-look-ahead flags **ON** (generated + indicator-feature campaigns); the **A6 minimum slice** (`trial_sharpes` wired + σ_trial measured on the first ~100 clustered trials + K_eff built + n_study hybrid-floor policy ruled); **DU-4** delisted-underlier retention verified (Massive bar histories include delisted tickers — bars-derived features are where survivorship bias bites). THEN remove KILL, `launchctl bootstrap`, refuel + raise ceiling. Opening the 337-feature search before these bind is how false discoveries are manufactured |

**Sequencing.** DF-1 immediately (stops false negatives). DF-2 ∥ DF-3 ∥ DF-4 are agent-build in parallel;
their operator steps (the S3 uploads, the `underlying_features` derivation, the IND-10 charter LOCK) gate DF-6.
DF-5 anytime. DF-6 last.

**DF-1 landed (SESSION-18, `build/df1-honest-data-gate`).** The honest data-gate is a new import-light
module `src/optionsr/agents/research/data_gate.py` plus a fail-CLOSED `_materialization_block` in
`EdgeCampaignRunner.run()` (a new injectable `dataset_materialized` seam mirroring the existing
`gex_history_available` predicate). A campaign whose trigger DATASET is not materialized in S3 is
`blocked_on_data` BEFORE any load/sim, keyed on a cache-**BYPASSED** (`cache_dir=None`) S3 probe — so a
stale SPY-warm `data/cache/orats_lake` partition can never mask an empty lake. Dataset-level only: a
missing trigger COLUMN on a *materialized* dataset still routes through the pre-existing honest
missing-column block (unchanged path + reason). Verified against the REAL lake (2026-07-22):
`hvs`/`dailies` → BLOCKED; `iv_surface`/`strikes`/`underlying_features` → RUN; SPY `hvs` from S3
(cache-bypassed) = **0 rows** (the exact CAMP-9159 false negative) vs SPY `iv_surface` = 62 rows.
Companion `scripts/purge_stale_orats_cache.py` (dry-run default; **operator** runs `--apply`, coordinated
with DF-3 so a superseded local partition can't short-circuit the new S3 data) removes the S3-absent cache
datasets — a real dry-run flagged exactly `cores/dailies/hvs/ivrank/monies_forecast/monies_implied/summaries`
(7 datasets, 13 dirs, 15 MiB), leaving the 3 genuine S3 mirrors. 20 new tests; the full research + script
suites pass CI-hermetic (686 pass with AWS creds neutralized); grimp 9/9; ruff clean; no new mypy errors.
The loop stays **HARD-PAUSED** — DF-1 makes blocks HONEST, it resumes nothing.

*DF-1 hardening (follow-up, post-merge adversarial 4-lens review of #290 — bypass-completeness came back
clean, no false-negative/bypass defect).* The probe now returns a `MaterializationProbe(materialized,
confirmed_absent, reason)` so the two consumers read one probe differently: the campaign GATE still fails
CLOSED (blocks on `not materialized`, errors included), but the destructive PURGE now fails SAFE — it deletes
only on `confirmed_absent` (every probed ticker cleanly empty, **zero** probe errors), so a transient S3 error
can never delete a legitimate dataset's only local copy. Also: negative (universe-scoped) gate verdicts are no
longer memoised (only positive dataset-level `True` is cached), so a data-less-universe campaign on a reused
runner can't poison a later data-bearing campaign of the same dataset. Both are fail-safe-direction over-block
fixes surfaced by the review (the review's higher-severity claims were refuted on the real production path);
DF-1's mission (end false negatives) was verified correct end-to-end against real S3 before and after.

**Owner-split honesty.** The agent builds + validates every transcode / derivation pipeline / gate; the
**operator** runs the S3 writes (lake write path is operator-only per LOCK-040), the `underlying_features`
derivation (operator-run + corpactions + budget), and ratifies the IND-10 charter LOCK. **No ORATS or UW
subscription is required for any of DF-1…DF-6** — everything comes from data already on disk / in S3.

**Relationship to the existing task IDs.** DF-2 supersedes the "strikes forward-freshness top-up" note (adds
field-completeness); DF-3 is the concrete form of **A1** (feature derivation) + the §12 row-1/row-6 (σ_trial /
stalled features) unblock; DF-4 is the new **IND-10**; DF-1/DF-5 are new data-integrity guards. The §11 AGENT
BUILD QUEUE is superseded near-term by this sequence: **the loop is paused, so DF-1…DF-6 is the critical path**
until the lake is testable; the Q3 arc-closure items (ARCH-2, IND-1/6/7, ARCH-10) remain ∥-available agent work.

### §12A audit conditions — Fable 5 independent review (2026-07-22): SOUND-WITH-CONDITIONS

An independent Fable-5 institutional audit (full report:
`optionsr_logs/audits/FABLE5_DATA_FOUNDATION_AUDIT_2026-07-22.md`; 39 peer-reviewed/preprint citations via
Consensus + alphaXiv) verdicts the sequence **SOUND-WITH-CONDITIONS**. Binding conditions are folded into
DF-3/DF-4/DF-6 above; the substance:

- **The multiplicity/look-ahead controls are DF-6 PRECONDITIONS, not parallel work** (audit risk #1).
  the empirical `trial_sharpes` path is PLUMBED but UNPOPULATED (LOCK-035 am-002 wires both legs in
  `gates.py`; nothing assigns the campaign arrays) → the gate currently assumes trials differ ONLY
  by noise, which an LLM mining 337 heterogeneous features violates. **A3** (R1 binding), **R4** (LLM
  look-ahead ON), and the **A6** σ_trial/K_eff slice must bind before the loop reopens.
- **The discovery budget is FINITE — and far smaller than this document previously claimed.**
  Superseded by **LOCK-051 D2/D3/D4** (binding). The binding leg is the disjoint **delta-1 OOS**
  window, not the discovery window: `evaluate_gate` (`gate.py`) routes the same `n_study` into
  `delta1_oos_verdict`, and its `advanced = stage_b.verdict == "ADVANCE" and delta1.verdict ==
  "SURVIVE"` conjunction requires it to SURVIVE. The earlier "~1,000 cumulative
  configurations against a 10y bars panel" and "point the widest searches at the 19.47y chain panel"
  are both STRUCK — the gate never evaluates on a raw 10y panel, and the chain panel is unavailable
  to bars-derived features. LOCK-051 states the ceiling as a rule recomputed per campaign, not as a
  scalar, and records the no-ADVANCE finding.
- **Range-based realized vol** (Yang-Zhang / Garman-Klass) in DF-3 — free ~5-7x precision from OHLC already
  in the lake; removes an attenuation bias from every vol-regime feature.
- **DU-4 (delisted-underlier retention)** is a precondition for indicator-family campaigns — bars-derived
  features are exactly where survivorship bias bites (short-premium payoffs worst).
- **Payoff-transport (R5) still open:** the VRP/gamma evidence is delta-hedged/straddle/variance-swap; the
  literature is SILENT on the defined-risk verticals/condors the fund trades — R5 is the only closer.

**Validated by the audit (unchanged, load-bearing):** the DSR/minBTL implementation is faithful
(Bailey–López de Prado, checked line-by-line); the prereg / no-look-ahead apparatus EXCEEDS most published
practice; **"expect a survivor: NO" is correctly calibrated** — arguably the only defensible prior given the
replication/decay literature. The plan is directionally right and honest; the fix is **sequencing** (enforce
the named guards before opening the search), not redesign.

---


---

## 13. Per-arc institutional-grade finish lines (architecture · data-ops · indicators)

**Why this section exists.** The three outcome-bearing arcs already carry their institutional-grade finish
lines: **research = §9**, **paper = §10A**, **live = §10B**. §13 completes the set for the remaining arcs —
**ARCH** (governance / CI / infra platform), **DATA** (the *operational* data layer: lineage, PIT enforcement,
QA cadence, backup/DR, vendor-change monitoring, access control — §12 owns data *sufficiency*; §13-DATA owns
data *operations*), and **IND** (the 21-indicator clean-room layer). Same discipline as §9/§10: **process/
engineering finish lines, independent of any empirical outcome.** Grounding: a 3-arc repo audit @ HEAD
`31bbb04` (2026-07-19 — live `gh api` ruleset probe + live `aws` bucket/IAM probes; every absence claim
four-probed per CLAUDE.md K46/D48) + a verified literature sweep. Anchors: the **76-criterion rubric**
(`optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-17_reaudit.md`; `#nn` refs below) and current
standards — **SR 26-2 / OCC Bulletin 2026-13** (supersedes SR 11-7/OCC 2011-12 as of **2026-04-17**:
conceptual soundness · outcomes analysis · ongoing monitoring; risk-tiered model inventory; trigger-event
revalidation), **RTS 6 (EU 2017/589)- and SEC 15c3-5-*aligned*** controls for anything touching execution
(voluntary adoption — the repo must never claim "15c3-5 compliant", only "-aligned"; §10B owns the
trading-side instances), and the data-governance canon (**DAMA-DMBOK** six DQ dimensions · **W3C PROV-DM**
lineage · **NIST SP 800-34 / 800-53 CP-4** + **CISA 3-2-1** backup/DR).

**Boundary discipline (do NOT double-schedule):** §8 hygiene rows, §9/§10 finish-line items, §11 tasks, and
§12 sufficiency rows are **referenced, never repeated** here. Owned elsewhere: data sufficiency (σ_trial,
bars floor, stalled derivations, delisted-underlier retention, iv-validation widening) = §12 → A1/A1b/A5/A6/A6b ·
83-zip re-mirror + free mirrors = §6/A1 · missing `scripts/chaos_replay.py` = §8.8/Track D · the two-way
allowlist parity **test** = §8.7/A5 (ARCH-5 adds only the NEW workflow-coverage piece) · the SR-26-2 framework
**doc** = A5/C2 (§13 adds a content spec-rider below, not a second doc) · hermes charter = §7/A7 (pressed
there — until ruled, the LOCK-040/041 write-scope machinery has ZERO registered charters to enforce against,
`quants/_registry.yaml:3-9`). Naming: `ARCH-n` / `DATA-n` / `IND-n` extend the §11 scheme; **none is on the
GATE-5 spine** — §11's execution order is unchanged; ARCH/IND `[now]` items are credit-independent parallel
work, DATA `[op]` items join §6's standing operator dependencies. **Landing this section also lands the §9-G
cross-note:** model-inventory (#36) and role/credential separation (#16/#35) are PARTIALLY code/config-retirable
per ARCH-10/DATA-2 — the genuinely structural remainder (an independent validation FUNCTION) stays in §9-G.

**Spec-rider on the A5/C2 SR-26-2 framework doc** (content requirements from the literature sweep — enriches
A5, not a new task): (1) cite **SR 26-2/OCC 2026-13 as the current guidance** — any doc anchoring governance
to SR 11-7 alone now cites superseded guidance; (2) enumerate the **SR-26-2 trigger events** that force
revalidation (regime flip · ORATS/Massive schema change · universe amendment · broker/SDK change ·
gate-metric breach), each naming its revalidation scope, wired to the existing schema-drift tests;
(3) carry the **three-lines-of-defense / BCBS-239 honesty register** — claim the *approximation* (1st = dev
agents, 2nd = deterministic gates + Board, 3rd = operator + external fugu audits) with its named failure mode
(self-review capture; Roussy & Rodrigue 2016/2018 (JBE) shows third-line independence degrades even in staffed firms), never
"compliance"; (4) a **separate governance section for the LLM-agent layer** (`models/registry.yaml:2-33`
`claude_models`) — SR 26-2 explicitly EXCLUDES GenAI/agentic AI from scope, so the agent layer cannot inherit
the model-risk umbrella and must be governed explicitly; (5) note the **narrowed SR-26-2 model definition**:
the rule-based composite primaries (LOCK-034 D2) sit OUTSIDE "model" scope, meta-labelers INSIDE, and the
deterministic gate is a **control, not a model** — the repo's operationalization of effective challenge;
(6) per de Jongh 2017: governance/policy/process **in writing** + a scorecard checklist to self-assess the
validation framework itself annually.

### 13-ARCH — Architecture / governance platform (the repo's strongest arc; ~88–92% per §1)

**Already institutional** (`done`, evidence — this is the bar the other arcs are being raised to):
- `done` **One-way import chain enforced at merge, not convention:** 9 grimp contracts (9th = the IND-8 legacy-freeze `forbidden` contract, #275) — three-groups layers
  (`pyproject.toml:180-190`), sleeve mutual-independence (`:196-211`), dashboard read-only wall with the
  residual honestly annotated in-line (`:287-295`), UW-free research wall (`:315-340`) — merge-blocking via
  the required `import_linter` check (`.github/workflows/import_linter.yml:37`).
- `done` **Registry write path:** single legal writer `scripts/promote.py` with `X-Promoted-By` /
  `X-Promote-Mode` audit trailers (`scripts/promote.py:233-234,259-261`), atomic `os.replace`, required
  `registry_guard` check inspecting EVERY registry-touching commit (`registry_guard.yml:36-48`).
- `done` **LOCK-ledger tamper evidence:** 140-entry sha256 manifest (`optionsr_logs/decisions/lock_manifest.txt`)
  + required `lock_integrity` check; ratification-completeness + disk↔ledger sync workflows.
- `done` **Live branch protection:** ruleset `main-protection` id 16496621 ACTIVE — PR-only, squash/rebase,
  linear history, no force-push/delete, **9 strict required checks** (gh-api-verified 2026-07-19; doctrine
  verbatim at `docs/architecture/promotion_flow.md:88-111`, incl. "the loop credential must never hold that
  bypass" `:111`); promo-smuggling firewall (`scripts/ci/check_promo_branch.py:45,97-101`, required
  `promo_branch_guard`).
- `done` **Per-quant least privilege is structural:** authority classes + write_scope (LOCK-040 §D4),
  operator-only FORBIDDEN_PATTERNS incl. the gates.py shadow-path guard (`scripts/lint_quant_write_scope.py:51-62`),
  branch→charter binding in CI (`quant_write_scope.yml`).
- `done` **Contract stability:** 16 `@stable_contract` models in contracts.py — 17 applications repo-wide
  (`src/optionsr/contracts.py:51` ff.), required
  `contract-compat` check + `mypy --strict` on contracts.py with a second strict override on `lib/afml`
  (`pyproject.toml:131-150`).
- `done` **Secrets + venue fundamentals:** `.env` gitignored (`.gitignore:2-4`); un-bypassable `_assert_cert`
  / `_assert_paper` + hardcoded paper base (`tastytrade_adapter.py:139`; `alpaca_adapter.py:56,357`) — the
  RTS-6-Art-7 / 15c3-5-aligned production/test separation §10B builds on; CI secret scan with
  sha256-allowlisted dead tokens (`scripts/secret_scan.py:71-87`).
- `done` **Reproducible substrate:** `uv.lock` consistent (`uv lock --check`, 175 packages), `--frozen` in 5
  of the 7 dep-syncing workflows (remainder = ARCH-7), SDK pins with the httpx conflict honestly documented
  (`pyproject.toml:28-33`); CODEOWNERS anchored, self-protecting, doctrine-scoped (`.github/CODEOWNERS`).

**To close** (`[now]`/`[op]`/`[LOCK]`):
- **ARCH-1 `[op]` Make the LOCK-041 enforcement plane merge-blocking.** `guild_hook`, the write-scope check
  (live context string = the job name **"check write_scope against charter"**, `quant_write_scope.yml:13-14`
  — rename to a stable slug first if preferred), and `secret_scan` run on PRs but are NOT among the ruleset's
  9 required contexts — a failing write-scope or secret-scan run does not block merge. One ruleset edit adds
  the 3 contexts (`evidence_chain` joins ONLY if DATA-8 rules it blocking). (rubric #16/#35 family; RTS 6
  Art 1 approval-procedure enforcement)
  **✓ =** `gh api …/rulesets/16496621` lists ≥12 required contexts incl. the 3 named (by their exact live
  context strings); ARCH-9's committed export reflects it.
- **ARCH-2 `[now]` Build the local pre-commit dispatcher.** `.git/hooks/pre-commit` symlinks ONLY
  `quant-charter-check.sh`; `.claude/hooks/quant-write-scope-check.sh` exists but is neither chained nor
  installed — LOCK-041 §D4 Point 1 is dormant on this clone (compounded with ARCH-1: NEITHER write-scope
  enforcement point is currently hard).
  **✓ =** a dispatcher hook chains charter-check + write-scope-check, and a deliberately out-of-scope staged
  file is rejected locally (test or recorded demo).
- **ARCH-3 `[op]` Version the cited governance evidence.** `DATA_SUFFICIENCY_AUDIT_2026-07-18.md` — the
  basis of §12's INSUFFICIENT-UNTIL-FIXED verdict — was **force-added and is now tracked on `origin/main`**
  (PR #272; `git ls-tree origin/main` confirms), so the tracked-evidence half is `done`. The residual is
  the per-clone `.git/info/exclude:27` rule (a local file, **not** PR-fixable — operator removes it) plus the
  policy migration of the `audits/` ignore rule into a versioned `.gitignore` with explicit tracked
  exceptions so future audit docs aren't silently ignored. (SR 26-2 documentation standards; LOCK-040 am-002
  §44 durability rule)
  **✓ =** `git ls-files` shows the audit doc (`done`); operator has removed the `.git/info/exclude` audits/
  rule and the ignore policy lives in versioned `.gitignore`.
- **ARCH-4 `[op]` Add the push ruleset for doctrine paths.** CODEOWNERS' own header prescribes it
  (`.github/CODEOWNERS:7-12`) and the rulesets API returns none; scope = `decisions/**`, `gates.py`,
  `contracts.py`, `registry.yaml`, `risk_limits.yaml` **+ `/.github/workflows/**` (ARCH-5)**. The header's
  OTHER step — required code-owner review — is meaningless for one human → ARCH-S2.
  **✓ =** a push ruleset exists covering the doctrine set incl. workflows (gh-api-verifiable).
- **ARCH-5 `[now]` Close the enforcement-plane self-write hole.** lead-platform holds THREE YAML-ONLY globs —
  `'.github/**'`, `'.claude/hooks/**'`, `'tests/**'` (`.claude/guild_allowlists.yaml:43-45` — all absent from
  CLAUDE.md's platform section, exactly what §8.7's two-way parity test would surface), and CODEOWNERS has no workflows glob — a Platform
  session can rewrite `guild_hook.yml` or `guild-check.sh` itself. NEW piece here: CODEOWNERS + ARCH-4
  push-ruleset coverage of `/.github/workflows/**`; the parity test itself stays §8.7/A5.
  **✓ =** CODEOWNERS and the push ruleset cover workflows; the §8.7 test (landed via A5) fails on any
  YAML-only glob.
- **ARCH-6 `done` (#282, 2026-07-20) SHA-pin third-party GitHub Actions.** (+ CI regression guard `tests/test_actions_sha_pinned.py`) All 34 `uses:` refs are tag-pinned
  (checkout@v4 ×21, setup-uv@v3 ×6, setup-python@v5 ×4, upload-artifact@v4 ×2, github-script@v7 ×1) — a
  compromised tag executes inside the CI that guards the registry and the LOCK ledger. (rubric
  #34/#71-adjacent supply chain; RTS 6 Art 18 compensating control)
  **✓ =** every `uses:` in `.github/workflows/` pins a full 40-char commit SHA (tag kept as comment).
- **ARCH-7 `done` (#274, 2026-07-20) Uniform `--frozen` CI installs.** `pytest.yml` + `guild_hook.yml` now
  run `uv sync --frozen --extra dev`; the 5 sibling workflows already pinned. (Residual, not part of this
  item: `evidence_chain.yml` / `quant_write_scope.yml` still use plain `pip install` — fold into ARCH-8's
  scanner-widening or a follow-up.) (#34/#71)
  **✓ =** every `run: uv sync` in `.github/workflows/` carries `--frozen`. ✅
- **ARCH-8 `done` (#279, 2026-07-20) Widen the secret scanner.** Now covers GitHub PATs (`ghp_`/`github_pat_`/`gh[osu]_`) + the 8 vendor/broker credential families (ORATS/UW/tastytrade/Alpaca); false-positive-safe (no broad high-entropy fallback — the repo has many legit sha256 pins). Residual (history scan, gitleaks-class) deferred. ✅ Original note: `_PATTERNS` covers AWS/PEM/`sk-ant-`
  only (`scripts/secret_scan.py:22-29`) while `.env.example` enumerates TT_/ALPACA_/ORATS/UW tokens the
  scanner cannot detect; no `ghp_`/`github_pat_`, no high-entropy fallback, no gitleaks-class history scan.
  (RTS 6 Art 18 compensating control — the pen-test residual is registered in ARCH-S2/DATA-S1)
  **✓ =** patterns cover every credential family the repo actually handles + a green history-scan job exists.
- **ARCH-9 `done` (#283, 2026-07-20) Machine-readable governance-state export + drift check.** (`docs/architecture/rulesets/main-protection.json` + `scripts/ci/check_ruleset_drift.py`) The ruleset is documented only
  as prose that is ALREADY one edit stale (`promotion_flow.md:98` says "8 contexts"; live = 9). Commit a
  canonical ruleset JSON export + a small `gh api` diff script (session-start or scheduled) — ruleset drift
  detected the way allowlist drift already is. (DR of governance state)
  **✓ =** in-repo JSON matches the live ruleset; the verify script exits nonzero on drift;
  `promotion_flow.md:98` corrected.
- **ARCH-10 `[now→LOCK]` SR-26-2 model inventory on the registry.** Every `models/registry.yaml` entry
  carries purpose · owner (quant id) · risk tier · validation_status · last_review · lock_ref
  (`regime_v0_1_0` has lock_ref/metrics/hashes; the rest of the fields are missing), enforced by a CI schema
  test + a check that any registry diff's `lock_ref` resolves to an existing `decisions/LOCK-*.md`; keep
  `model_card.md` schema-mandatory + hash-pinned per the regime_v0_1_0 pattern (`models/registry.yaml:41`)
  with limitations/evaluation sections non-empty (empirically the least-completed sections — Liang 2024).
  The `[LOCK]` half: 3-tier classification (T1 live / T2 paper / T3 research) + tier-proportional
  revalidation cadence recorded in `last_review`. This PARTIALLY retires rubric **#36** by code — contra
  §9-G's all-structural framing; the genuinely structural remainder (an independent validation FUNCTION)
  stays in the register. (SR 26-2 inventory contents; PRA SS1/23 P1; Mitchell 2019 model cards)
  **✓ =** schema test green across all entries; an unresolvable lock_ref fails CI; the tier LOCK
  ratified-or-staged.

**`[structural]` register (name, never claim closed):**
- **ARCH-S1 `[structural]` Admin bypass is always-on and self-editable:** sole bypass actor =
  RepositoryRole admin, `bypass_mode: always`, `current_user_can_bypass: always` (gh-api-verified 2026-07-19)
  — no configuration removes this for a one-human org. Compensating controls: the loop credential never
  holds the bypass (`promotion_flow.md:111`), linear history + attribution trailers. (#16/#35/#36)
- **ARCH-S2 `[structural]` Single identity across all roles:** quant branches, operator branches, the loop,
  promo PRs, and CI all act under one GitHub identity; `required_approving_review_count: 0` (self-review
  impossible); `.env.example` co-locates research/paper/live-capable creds in one operator-held file.
  Genuine three-lines-of-defense independence is unattainable at this scale — and empirically degrades even
  in staffed institutions (Roussy & Rodrigue 2016/2018 (JBE)) — so the A5/C2 doc claims the approximation with its named failure
  mode, never "TLoD compliance". (#16/#35/#36; already named §9-G/§10B — this is the arc instance)

### 13-DATA — Data-ops (operational layer ONLY — §12 owns sufficiency; none of its rows re-raised)

**Already institutional** (`done`, evidence):
- `done` **Partition-level lineage (PROV-grade entity/activity/agent):** sha256-pinned per-partition
  manifests, (parquet, manifest) = the idempotency unit (`src/optionsr/ingest/orats/manifest.py:1-19`);
  month sidecars with crash-resume (`strikes_transcode.py:31-35,481-484`); reconciled in-audit
  (strikes_manifest_vs_sidecars PASS, `DATA_AUDIT_703_2026-07-16/report.md`).
- `done` **PIT enforced at three layers, not by convention:** reader-enforced `(event_date, published_at)`
  pit_filter refusing null/naive timestamps (`src/optionsr/ingest/mirrors/rail.py:103-111,161-171`; test
  `tests/ingest/mirrors/test_rail.py:87`); R9 t+1 entry shift (`campaign_runner.py:96-97,1225-1233` +
  dedicated test); d3_pit audit dimension incl. the future-dated-manifest check
  (`src/optionsr/data/audit/d3_pit.py:1-40`) — the Fonseca/Duarte filtration-test standard, implemented.
- `done` **DAMA-grade QA construction:** 34 checks / 6 dimensions, thresholds pre-declared in code,
  deterministic no-RNG sampling (`src/optionsr/data/audit/types.py:203-209`), budget-capped S3 reads that
  HALT loud (`scripts/audit_research_lake.py:61-76,123`), committed PASS artifacts — construction is
  institutional; the missing CADENCE is DATA-4.
- `done` **Bucket security baseline (live-verified 2026-07-19):** versioning Enabled, PublicAccessBlock
  all-true, SSE-AES256 default on `optionsrr-703-research-569016464204`.
- `done` **Evidence durability:** per-cycle S3 artifact mirror wired + FRESH
  (`scripts/research/run_loop_cycle.py:1140,1450,1484`; last upload 2026-07-19T06:11Z), versioned uploads +
  `.latest` pointers; evidence-chain verifier + CI (report-only → DATA-8).
- `done` **Fail-loud vendor-drift gates at every entry point:** unknown-column rejection for ORATS
  (`src/optionsr/ingest/orats/schemas.py:576-579`) + Massive (`massive/schemas.py:127-130`), 0DTE schema
  ValueError (`capture_spx.py:394`), cross-vendor recon in d5 (stkpx_vs_massive_close) — the Ljungqvist
  "Rewriting History" defense at ingest; the missing SCHEDULED probe is DATA-9.
- `done` **Repo-side write control:** `src/optionsr/ingest/**` in NO guild allowlist;
  `config/data_coverage.yaml` operator-owned, consumed read-only (`:12-13`); `decisions/**` sha-pinned.

**To close:**
- **DATA-1 `[data/op]` End the raw-ORATS single-copy condition.** `orats-strikes/raw/` is EMPTY
  (live-listed null 2026-07-19), the predecessor bucket was deleted unreplicated
  (`LOCK-045_amendment_003_bucket_successor.md:60-62`), and the ONLY copy is 169 GB on the operator's
  Desktop while the runbook's documented cold-backup path does not exist on disk
  (`docs/runbooks/M1.0_orats_bulk_upload.md:415`). Loss today = re-purchase from ORATS. Upload raw per the
  LOCK-045 design + execute/correct the cold-backup relocation. (Distinct from §6/A1's 83-zip re-mirror —
  that is truncated DAYS; this is archive DURABILITY.) (CISA 3-2-1; NIST SP 800-34)
  **✓ =** the raw/ prefix lists the archive with manifest hashes AND a second copy exists at the documented
  cold path.
- **DATA-2 `[op]` Bootstrap the LOCK-045 IAM split.** Both RW(MacBook)/RO(Mac-mini) roles return
  NoSuchEntity — everything, incl. the read-only-by-doctrine research loop, runs on ONE full-access profile
  that can PutObject/DeleteObject the entire lake (`infra/iam/optionsrr_lake_iam_state.json:26`
  `pending_operator_bootstrap`; `scripts/bootstrap_lake_iam.py:66-80`). PARTIALLY retires #16/#35/#36
  role/credential separation by config — contra the rubric's all-structural framing.
  **✓ =** both roles exist (live `aws iam get-role`), the loop env holds the RO principal, and the
  full-access key is out of the loop path.
- **DATA-3 `[op]` Apply the ratified lifecycle policy.** GetBucketLifecycleConfiguration →
  NoSuchLifecycleConfiguration; the LOCK-045 JSON + apply script both exist
  (`infra/lifecycle/optionsrr_lake_lifecycle.json`; `scripts/apply_lake_lifecycle.py:36-52`) — one operator
  run. (Cost, not integrity: noncurrent versions accumulate unboundedly.)
  **✓ =** the live bucket returns the LOCK-045 lifecycle configuration.
- **DATA-4 `done`-build (#285, 2026-07-20) · `[op]` arm. Stand up the QA cadence.** The 34-check audit is repeatable but scheduled NOWHERE
  (four-probed at plan time). The launchd cadence is now BUILT (#285: `com.optionsrr.lake-qa.plist.template`
  + `arm_lake_qa.sh` + a structural test); the read-budget guard already caps spend. **Operator `arm` +
  first cadence run remain** ([op]). (SR 26-2 ongoing
  monitoring; distinct from §9-A's event-driven P1.5 re-run on the EXPANDED substrate)
  **✓ =** a scheduler entry or loop phase invokes `audit_research_lake` on a declared cadence and each run's
  artifact lands under `optionsr_logs/audits/`.
- **DATA-5 `[now]` Write + drill the DR/restore runbook.** Bucket teardown is a PROVEN in-repo hazard
  (am-003), yet no document describes rebuild-from-raw+manifests, research_mirror restore, or
  mirror-completeness verification; the one-off `optionsr_logs/local_state_backup_2026-06-12` (740K) is not
  a system. Then EXECUTE a restore drill — an untested backup is a hypothesis (NIST SP 800-53 CP-4).
  **✓ =** committed runbook (RPO/RTO + exact restore commands) AND a dated drill entry in `MASTER_LOG.md`
  with hash-compare PASS (the raw-archive leg of the drill runs after DATA-1 lands; the research_mirror
  restore leg is drillable immediately).
- **DATA-6 `[LOCK→op]` Delete-protection topology ruling.** Single-bucket single-region + versioning does
  not survive bucket teardown or credential-holder mass-delete (the exact am-003 failure mode,
  `LOCK-045_research_lake_substrate_and_facade.md:85-100`). Rule cross-account/cross-region replication vs
  bucket-policy delete-deny (cost/posture — a LOCK-045 amendment), then apply.
  **✓ =** ratified amendment + the chosen control live-verifiable via `aws s3api`.
- **DATA-7 `[op]` Execute the queued credential rotations.** The compromised Massive key rotation "remains
  queued and un-executed" (`LOCK-045_amendment_002_vendor_mirror_bucket.md:181`); ORATS + UW rotations
  pending (`MASTER_LOG.md:403-404,792`). Impact while un-rotated: the circulated vendor credentials permit
  unauthorized Massive flat-files pulls and ORATS/UW API use on the operator's accounts (quota/billing/ToS
  exposure) — they are vendor-side keys and CANNOT write the lake (the lake-write exposure is DATA-2's
  single-profile condition, not these keys).
  **✓ =** rotation dates logged in MASTER_LOG; old keys verified inactive.
- **DATA-8 `[LOCK]` Press the evidence-chain blocking ruling.** `evidence_chain.yml:6-9` always succeeds
  (continue-on-error) by declared design — "a deliberate later operator decision". Rule it: blocking (the
  context joins ARCH-1's required set) or report-only recorded as the deliberate final stance.
  **✓ =** a ratified ruling exists; if blocking, the context is required in the ruleset.
- **DATA-9 `[now]` Schedule the vendor-schema probe.** `scripts/audit/probe_orats_endpoints.py` +
  `build_schema_bible.py` run on demand only; vendor drift currently surfaces only when the next ingest
  fails loud. Low severity while R8 seals the research path (drift can enter only at operator top-ups,
  which the unknown-column gates already reject) — REQUIRED before the paper/live phase (UW capture + live
  ORATS intraday, Track C-data). (SR 26-2 vendor/third-party oversight; Ljungqvist sentinel-diff rationale)
  **✓ =** a scheduled job runs both, emits a dated drift report, and nonzero drift alerts.

**`[structural]` register:**
- **DATA-S1 `[structural]` Enterprise data-governance organizational controls** (BCBS 239 / EDM-Council
  DCAM: independent DQ validation function, data-ownership council, dual control over data changes,
  segregation of duties) are organizationally infeasible for a single operator and must NOT be claimed met.
  Register them in the A5/C2 SR-26-2 doc with the compensating repo controls (deterministic gates,
  hash-pinned vintages/manifests, four-probe protocol, LOCK-gated constants) + the trigger note: **outside
  capital activates GIPS-style performance substantiation and adviser books-and-records obligations** — the
  upgrade path if the fund ever takes outside money. (#16/#35/#36 family)

### 13-IND — Indicators (21 clean-room: 13 TOS/225 + 8 TSP/112 + price_channels)

**Already institutional** (`done`, evidence):
- `done` **Look-ahead enforcement EXCEEDS common model-governance practice:** truncation invariance
  parametrized over EVERY numeric sub-part of EVERY roster indicator
  (`tests/indicators/tos/test_truncation_invariance.py:100`; tsp `:96`) with a planted-look-ahead self-test
  proving the probe non-vacuous (tos `:185`, tsp `:115`), anti-NaN-vacuity guard (tos `:160-184`),
  chartered param variants held to the same bar (`:117-157`), intraday branches covered
  (`test_intraday_branches.py:95`), a separate as-of-invariance gate for event-frame components documented
  as a design split (`docs/indicators/catalog.md:154-166`); runs in default CI (`pytest.yml:40`); ZERO
  indicator tests conftest-parked (`conftest.py:24-51`). (Sudjianto §2.1 conceptual soundness, exceeded)
- `done` **Spec provenance:** verbatim vendor originals committed read-only (3,662 lines;
  `ORIGINALS_thinkscript.md:1-4`) + per-indicator line-range mapping (`catalog.md:19-33`) + a BINDING
  replicability classification with Group-C black boxes EXCLUDED, no pseudo-rebuilds (`catalog.md:126-132,212-224`).
- `done` **Deviations documented with rationale:** SwingLevels causal-by-confirmation + True-Momentum
  leak-free weekly cadence (`catalog.md:69-96`), TSP causality conventions (`:168-180`),
  NOT-vendor-verified interpretations explicitly flagged (`:202-210`).
- `done` **Regression pins where code was touched:** EmaFibStack + QuantPivots byte-identical-at-generation,
  independently re-verified bit-for-bit vs a clean checkout of d23f6e3 (`test_ema_fib_stack.py:305-316`;
  `test_quant_pivots.py:497-510`).
- `done` **Vendor golden with teeth:** the one-time TOS screen golden caught + pinned a real ~5x EMA-cadence
  bug (`test_true_momentum_golden_uw.py:1-40`; `catalog.md:81-96`); dark-pool cross-vendor validation vs
  MobyTick (`docs/indicators/dark_pool_cross_vendor_2026-06-04.md:1`).
- `done` **Intake control:** LOCK-008 ACTIVE — 5/ISO-week cap explicitly tied to DSR trial-count inflation,
  intake disqualifiers incl. future-bar/survivorship rejection (`LOCK-008.md:16-23`); budget draws logged
  (`catalog.md:243`) — the multiplicity-governance control the DSR gate depends on.
- `done` **Import-graph isolation:** one-way layers contract + research-loop UW wall forbidding the 2
  capture-dependent TSP components (`pyproject.toml:178-190,315-333`).

**To close:**
- **IND-1 `[now]` Roster-census CI guard.** Nothing asserts 13/225 + 8/112 or the roster name sets — the
  CLAUDE.md hard rule "no silent additions; roster changes only via LOCK" is human-review-enforced only,
  while quant guilds MAY write `src/optionsr/indicators/**` (`.claude/guild_allowlists.yaml:26`): an
  un-LOCKed indicator PR passes CI today. (SR 26-2 inventory discipline at the feature layer)
  **✓ =** a census test pins roster names + per-indicator sub-part sets + the 225/112 totals in default CI;
  adding a sub-part without updating the LOCK-referenced census fails.
- **IND-2 `done` (#TBD, 2026-07-20) Hash-pin the originals ground truth.** `docs/indicators/originals/ORIGINALS_MANIFEST.sha256`
  pins the 3 ground-truth files; `tests/indicators/test_originals_integrity.py` (in the required `pytest` check)
  fails on a silent edit, a new unpinned originals file, or a stale manifest entry. Non-vacuous (planted-drift
  proven).
  **✓ =** a sha256 manifest covers the originals files + a CI check fails on any edit. ✅
- **IND-3 `done` (#284, 2026-07-20) Extend frozen-output pins 2/21 → 21/21.** (`tests/indicators/test_output_regression_pins.py` + 21 fixtures; verified byte-identical on Linux CI) Only the two touched indicators carry
  generation-pinned fixtures (`tests/indicators/tos/fixtures/`); the other 11 TOS + 8 TSP rely on
  unit/spec/golden tests — subtle numeric refactor drift would not be byte-caught. Mechanical.
  (#34/#71-adjacent)
  **✓ =** a committed fixture CSV per roster indicator, CI-compared under the documented 1e-12 tolerance
  pattern (`test_ema_fib_stack.py:305-316`).
- **IND-4 `[data/op]` Recurring vendor-parity cadence.** Parity evidence is one-time (2-ticker TOS screen
  2026-06-02; one dark-pool pull 2026-06-04); no scheduled parity job exists. The comparison harness is
  agent-buildable NOW; fresh readouts are operator-fed by construction (TOS/TrendSpider export no API).
  (SR 26-2 ongoing monitoring / outcomes analysis)
  **✓ =** a parity harness ingests operator chart/CSV exports and a dated parity artifact exists on a
  declared cadence (quarterly recommended), logging per-indicator deltas vs tolerance.
- **IND-5 `[op]` Resolve the legacy parity auto-skip.** 7 legacy-layer parity tests have NEVER executed —
  their fixture dir is absent so the >99% bar-match assertions perpetually skip
  (`tests/indicators/test_hi_lo_pro.py:22,130-132`; marker doc `pyproject.toml:121`). Supply the TOS exports
  OR formally retire the harness with the frozen layer — silent perpetual skip is the dishonest middle.
  **✓ =** fixtures exist and the assertions run green, OR a dated retirement note lands and the auto-skip
  tests are removed.
- **IND-6 `[now]` Machine-check the LOCK-008 cap.** No CI counts feat(indicator) merges per ISO-week; the
  one real intake (price_channels) logged its 1/5 draw manually (`catalog.md:243`). (The protocol's artifact
  dirs — `docs/indicators/proposals/`, `optionsr_logs/indicator_eval/` — materialize when the discovery
  swarm first runs; four-probed absent, not a gap today.)
  **✓ =** a CI check fails the 6th roster-affecting merge in one ISO week absent an explicit LOCK override
  reference.
- **IND-7 `[now]` Bind feature cards to code versions + retire stale legacy pointers.** The card schema
  validates `implementation_uri` as a non-empty string only (`scripts/feature_card_lint.py:81`); 81
  indicator cards point at the FROZEN legacy modules (measured: `grep -rln 'implementation_uri.*optionsr/indicators/'
  feature_registry/cards/ | wc -l`); the tos/tsp sub-parts carry no cards BY DOCUMENTED
  DEFERRAL (`catalog.md:110-112` — deliberately NOT scheduled here). Honest `[now]` slice: add an
  implementation-hash field + re-point or retire the stale legacy cards. (#36-adjacent inventory)
  **✓ =** the schema requires an implementation hash; zero cards reference frozen legacy paths without a
  retirement marker.
- **IND-8 `done` (#275, 2026-07-20) Enforce the legacy freeze at the import graph.** A `forbidden` import-linter
  contract now names the 9 frozen ThinkScript-family roots (source = clean-room tos/tsp/price_channels +
  agents.research + signals + v2 sleeves H0–H3; `sleeves.A`/`_base`/`regime_axes` correctly excluded);
  non-vacuous (planted violation breaks it) and non-breaking (baseline 9 kept / 0 broken).
  **✓ =** the forbidden contract is in `pyproject.toml` importlinter and a violating import fails CI. ✅
- **IND-9 `done` (#281, 2026-07-20) Harden the truncation probe — DECIDED + spec'd in `optionsr_logs/SESSION_HANDOFF_2026-07-20.md`.** The hardening surfaced that SwingLevels `swing_high_pivot`/`swing_low_pivot` are documented hindsight repaint markers (not features; 0 OTHER sub-parts repaint — verified); resolution: exclude those 2 from the causal assertion + dense 2-frame probe for the rest + pin their repaint-by-design. ORIGINAL note: Sound + non-vacuous, but samples 4 fixed cuts on one
  900-bar synthetic frame at TOL 1e-6 (`test_truncation_invariance.py:32-34`) — randomized/denser cuts + a
  second regime frame raise detection power against look-ahead manifesting only at unsampled horizons.
  (#26-adjacent power/Type-II)
  **✓ =** the probe samples deterministic, CI-reproducible dense cuts (~15 across 300→N-1) over ≥2 regime frames, comparing the WHOLE [0..t] overlap (not just the cut bar), and the planted-look-ahead self-test
  still trips.

**`[structural]` register:**
- **IND-S1 `[structural]` Exact vendor parity for TSP Group-B is unverifiable in principle:** the platform
  is proprietary with no export API, so the flagged canonical interpretations (MA-lines triggers, Daily
  Pivots params, Chande mapping, Turtle fill — `catalog.md:202-210`) can NEVER be proven bit-equal to the
  vendor. The repo's explicit class-B flagging (`catalog.md:126-132`) IS the terminal honest state — no code
  closes it.

---

**ALL-ARCS INSTITUTIONAL-GRADE when ✓ =** §9 SOLIDIFIED (A0+A1+A1b+A2+A3+A4+A5+A6+A6b+A7 + DONE-LINE 5) **+**
§10A SOLIDIFIED (B1–B5 engineering + B6 survivor record) **+** §10B SOLIDIFIED (C1–C4 + C5) **+** §13 complete
(ARCH-1…10, DATA-1…9, IND-1…9 all `done`), with every remaining `[structural]` row (ARCH-S1/S2, DATA-S1,
IND-S1, §5, §9-G, §10 tails) **named — as approximations with compensating controls, never as compliance — in
the A5/C2 SR-26-2 framework doc.** Independent of any survivor draw or P&L outcome.

---

## References
- Superseded source plans: `CONSOLIDATED_PLAN_2026-07-16.md`, `PROJECT_COMPLETION_PLAN_2026-07-17.md`,
  `INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md` (literature keys `[Nikolopoulos-26]`…`[POMDP-26]` live in the
  last of these, §6).
- Audit basis: `optionsr_logs/audits/DATA_AUDIT_703_2026-07-16/`,
  `optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-17_reaudit.md`, the SESSION-13 8-arc repo-state
  audit (this document's grounding), and `optionsr_logs/audits/DATA_SUFFICIENCY_AUDIT_2026-07-18.md`
  (SESSION-15, adversarially-hardened data-sufficiency verdict — §12).
- Loop/gate constants: `src/optionsr/lib/afml/gates.py` (LOCK-027, the ONLY home for the four ship constants).
- Governing LOCKs: **LOCK-027** (gate constants) · **LOCK-035** (generated-family multiplicity, ACTIVE) ·
  **LOCK-048**+am-001/002/003 (substrate / universe / derived columns) · **LOCK-040/041** (per-quant authority
  + write_scope) · **LOCK-034** (Charter v2: four books, six signals, indicators) · **LOCK-030**+am-001
  (operator squash-merge promotion) · **LOCK-029** (broker-stack closure; see §8.5 naming note) · **LOCK-005**
  (costs). `decisions/**` is operator-only; amendments stage under `decisions/_staging/`.

---

*This plan was expert-verified against the repo at `13f9c2f` (SESSION-13, 5-agent adversarial panel): the
state table and discrepancy register survived fact-check — no falsely-optimistic "done" claim was found;
the corrections folded in here are precision refinements (34 vs 37 audit checks; ~411/~1,056 stall frontiers;
mypy/lib-afml; LOCK-035-base-active vs amendment drafts; replication-wiring + SR-26-2-doc + UW-resume added
(the UW-resume item has since been re-scoped to the paper/live phase — see §8.10)).*

*Literature-verified (SESSION-13, 2026-07-18, via Consensus + alphaXiv — FULL SWEEP, all 23 refs): every §6
methodology citation is REAL at its exact arXiv ID / journal and correctly characterized. Zero fabrications.
2026-arXiv IDs confirmed: `[Nikolopoulos-26]` 2604.15531 · `[AlgoXpert-26]` 2603.09219 · `[Li-26]` FinCAD
2605.24564 · `[DatedGPT-26]` 2603.11838 · `[Wizman-26]` 2605.22792 (Aaron Wizman; ARIES/SEDEx verbatim) ·
`[SR262-26]` 2607.04103 · `[POMDP-26]` 2606.17383. Journal/classic confirmed: `[Cao-17]` RFS-2017 + Cao-Han
JFE-2013 (216 cites) · `[LdP-18]` (+ effective-N LdP-2019 + Bailey-LdP DSR-2014) · `[Harvey-Liu-20]` JF-2020 ·
`[BY-01]` Ann.Stat-2001 · `[Feng-Giglio-Xiu]` JF-2019 (518 cites) · `[Duarte-24]` · `[Post-21]` Oper.Res-2021
("elusive for institutional investors… limited quote size") · `[Cohen-20]` (S.N. Cohen) · `[Moussa-25]`
Quant.Finance-2025 · `[Kolm-21]` · `[Chen-Zimmermann-22]` (10–15% shrinkage) · `[Clark-19]` JAM-2019 ·
`[Glasserman-23]` 2309.17322 · `[Chrono-25]` 2502.21206 · `[FINSABER-25]` 2505.07078 · `[Zhu-21]`. Only residual
nuance: `[Li-26]`'s "Context-Aware Decoding" method-name label (paper real + on-topic; exact CAD label = a body check).*
