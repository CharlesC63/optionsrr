# OptionsRR — MASTER PLAN (institutional-grade completion)

**Status:** LIVING MASTER PLAN — the single source of truth for project completion.
**Supersedes** (folds in + replaces as the forward reference): `CONSOLIDATED_PLAN_2026-07-16.md`
(research → GATE 5), `PROJECT_COMPLETION_PLAN_2026-07-17.md` (whole-project arcs),
`INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md` (literature-grounded methodology). Those three remain
as historical/reference; this document is what a session reads to know where the project is and what to do next.

**Grounding:** consolidated 2026-07-17 (SESSION-13) from a fresh **repo-state audit at main HEAD `13f9c2f`**
(8 parallel arc auditors, cited to file:line/commit) + an expert-team verification pass. State claims below
are audited, not asserted. **Empirically-gated milestones are marked as such** — a null result (no survivor)
is a *chartered, successful* outcome of the constitution, not a failure.

---

## 0. The honest framing (what "institutional-grade" means here)

> **YOU ARE HERE** (main @ current HEAD; state audited @ 13f9c2f): the research/validation/governance loop is
> **BUILT, ARMED, and LIVE** (GATE 4 ✅). **DONE-LINE 5 = 1 of ≥3** unattended ticks — the ledger holds exactly one
> COMPLETED tick whose 3 admits all failed the four-metric gate. **GATE 5 (first survivor) is NOT reached** — 0
> strategies shipped; `gates.py` untouched (LOCK-027 constants unchanged). Registry: `current_live = {}`;
> `current_paper = {regime_v0_1_0}` **only** — the LOCK-006 *classifier*, not a ship-rule strategy sleeve.
> Methodology R1/R4/R5 are **merged but report-only / default-OFF** (#269/#270/#271, inert); R2 not built; R3 HELD.
> **Immediate autonomous step:** ≥2 more clean ticks → DONE-LINE-5 proof. **The three institutional-grade finish
> lines are §9 (research), §10A (paper), §10B (live) — all separate from the empirical GATE-5 survivor draw.**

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
| **Data substrate** | **~80–85%** | Core landed + **audited PASS** (DATA_AUDIT_703_2026-07-16, 6 dims/**34 checks**): strikes 2007→2026-06 (12,252 chain-bearing tickers), bars 2016→2026 gap-free, **iv_surface v1** (1,029,518 rows). Forward layers **incomplete**: iv_surface **v2** (deriv-version 3, stall frontier ~411 tickers) + underlying_features (~1,056) jobs **STALLED**, config `pending-first-derivation`; of the free mirrors **only CBOE (`cboe_index`) landed** (sec_master/8-K/FRED/FINRA/Form4/13F = merged code, no operator-run ingest). |
| **Research/discovery engine + arming** | **~85–90% built, LIVE** | GATE 4 crossed; launchd `com.optionsrr.research-cycle` loaded, last-exit-0; quant army + campaign_runner + four-metric gate + Board + promotion bridge + loop all built. **DONE-LINE 5 = 1 of ≥3 unattended ticks.** GATE 5 (survivor) **empirical, unproven** (first tick's 3 admits all failed). |
| **Methodology §1 A–H** | **~70–78%** | 5 of 8 merged **report-only/config-gated non-binding** (A/D/E/F/G). C (binding PBO/CPCV) **HELD for operator LOCK**. B (K_eff/ΔZ) **not built**. H **partial** (replication validator #261 merged; SR-26-2 framework doc unwritten). See §4. |
| **Signals + indicators** | **~80–88% (code-complete)** | 21 clean-room indicators (13 TOS/225 + 8 TSP/112) + price_channels reconcile exactly; all 6 signal sleeves coded. **S-IV (ORATS) fully live** against the lake; the **5 UW sleeves capture-dependent** (no historical API — blocked-on-data until the subscription resumes + forward-capture accrues). Residual is data-dependency, not engineering. |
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
| 2 | **DONE-LINE 5** — ≥3 consecutive unattended ticks, zero registry diffs, spend reconciles | — | 🔵 **1 of ≥3** (autonomous, ~2 more days) |
| 3 | Falsification gate + K_eff live (binding) | R1-bind + R2 | ⏳ R1 built (report-only); R2 not built |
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
  on the local mirror = `[now]`); operator re-mirrors + runs the free mirrors `[data/op]`; re-run P1.5 to PASS.
  *Why it is the spine:* the P3.1 no-new-data guard SKIPs every tick until coverage advances — without S1 the loop
  mines no new window and can never draw a new survivor.
- **S2 `[now]` Wire the two unenforced GATE-5 pass-conditions** (both required by M5, neither enforced today):
  (a) wire `replication.py` (#261) as a **pre-Board** prerequisite; (b) **flip R1 falsification to BINDING**
  (`falsification_binding=True` + ratify the staged LOCK-035 R1 amendment) — today report-only, so a *falsified*
  survivor would still reach the promo PR.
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
  - **R2 — K_eff/ΔZ deflation** [now → LOCK]: build effective-multiplicity on signals (not raw scores),
    feed empirical σ into `deflated_sharpe(trial_sharpes=…)`, report ΔZ. Plumbing (`trial_sharpes=`) exists;
    the estimator + LOCK-035 amendment do not. Activates as trials accumulate. **σ_trial viability threshold
    (the "single number that decides viability"):** σ_trial ≈ 0.23 → programme viable at ~100–150 clustered
    trials on the 19y panel; ≈ 0.5 → the DSR bar is unreachable → **escalate to operator (programme redesign).**
    (Supersedes CONSOLIDATED ledger P-4 DSR-N semantics — K_eff replaces the naive cumulative trial count.)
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
  modeling [now]; A1 benchmark/regime/structural-break additions [now]; ML-activation checklist
  [survivor]; planted-look-ahead backport to squeeze_ultra/raf_full [now]; capped fundamentals family
  [LOCK]; **governance hygiene batch [now]** — the 8 sub-items: import-linter retired-sleeve cleanup;
  registry_guard trailer-note; R7 `new_quant.sh` smoketest fixes; feature_registry hygiene (ALL_40_UNIVERSE
  scopes, 121 empty `per_ticker` stubs, strategy_005 card desync); PYTHONHASHSEED test fixture; charter-validator
  tmp_path; two-way guild-allowlist parity test (§8.7); chaos-replay.yml missing-script fix (§8.8).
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
| **B** | K_eff/ΔZ effective-multiplicity deflation (**R2**) | ❌ **not built** (four-probe negative); LOCK-035 amendment, activates as trials accrue |
| **C** | Binding PBO/CPCV (**R3**) | ⏸️ **HELD for operator LOCK**; only report-only PBO diagnostic (P-2) exists |
| **D** | LLM look-ahead control — FinCAD + ensemble + pre-2007 citation (**R4**) | ✅ **merged** (#270), all flags default OFF; complements detection harness #260 |
| **E** | Payoff-transport validation (**R5**) | ✅ **merged** (#271), report-only; campaign not yet *run* |
| **F** | Options-data hygiene / no-arb quote battery | ✅ **merged** (#267 via batch #268) |
| **G** | Multiple-testing hurdle — Harvey-Liu haircut + Lo serial-corr Sharpe | ✅ **merged** (#264/#263 via batch), report-only |
| **H** | Model governance / independent validation (SR-26-2) | 🟡 **partial**: replication validator (#261) merged; **written SR-26-2 model-risk framework doc unwritten** |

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
- **Data:** re-mirror the 83 truncated strike-day zips; strikes/bars mirror top-ups (auto re-open ticks +
  P3.4 lifts); FRED API key; FINRA dissemination dates; run sec_master/8-K/Form4/13F ingests; ORATS
  summaries 2025-05→06 top-up (subscription-pause gap); **resume the Unusual Whales subscription** (unblocks
  5 of 6 signal sleeves — no historical API, so forward-capture must then accrue before they are backtestable).
- **Loop:** the launchd job must keep firing unattended for DONE-LINE 5; console credit top-up for longer
  mine-until-dry runs (~$8/cycle).
- **Gates:** **GATE 5** web-UI squash-merge when the first survivor's promo PR appears.
- **Next arcs (operator-initiated):** the Track-2 paper-execution build directive; the Track-3 live LOCK charter.

## 7. Open decisions ledger (operator-owned)
| # | Decision | Options | Recommendation |
|---|---|---|---|
| R3 | Binding PBO/CPCV | promote PBO to a gate / make CPCV binding / keep report-only | LOCK discussion — biggest trust lever |
| R1/R4/R5 binding | Flip any shipped control to binding | ratify staged LOCK-035 draft(s) / keep report-only | keep report-only until DONE-LINE 5 + more trials |
| R2 | K_eff/ΔZ semantics | build now / defer to trial accumulation | build the estimator now, amend LOCK-035 when trials support σ |
| hermes | Missing quant charter | commit `quants/hermes/charter.yaml` / de-list from `_registry.yaml` | reconcile (charter referenced but never committed) |
| costs.yaml | Broker cost refresh | IBKR→tastytrade/Alpaca schedules (LOCK-005 amendment) | refresh (still pins retired IBKR) |
| LOCK-029 naming | Doctrine drift (see §8) | renumber live charter / relabel docs | operator ruling |
| `regime_v0_1_0` | The only `current_paper` entry — a LOCK-006 classifier, not a strategy sleeve | exempt-LOCK note (infra classifier) / demote to RESEARCH | exempt note |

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
  (partition for every (ticker,month) with a strikes partition) `[now/data]` (today ~411/~1,056, `pending-first-derivation`);
  **P1.5 audit re-run to PASS on the expanded substrate** `[now/data]` (current PASS is v1); free-source mirrors run or
  explicitly waived `[data/op]` (only `cboe_index` landed).
- **B. Loop unattended-stable** (DONE-LINE 5): ≥3 consecutive unattended ticks (≥1 SKIPPED), zero registry diffs,
  spend reconciles ≤10% `[empirical/autonomous]` (now **1 of ≥3**).
- **C. Isolation + governance proofs** (DONE-LINE 3/4/7): R8 no-vendor-endpoint proof `done/[now-verify]`;
  ETF-era retirement proof `done`; LOCK-048 am-001 + LOCK-030 am-001 ratified + branch protection (9 checks) `done`.
- **D. Methodology §1 A–H in BINDING/WIRED form** (the crux — *merged-report-only does NOT by itself satisfy this*):
  **A** R1 falsification — `[LOCK]` ratify the staged LOCK-035 amendment to flip binding, OR rule report-only the
  deliberate final stance (today default-inert); **B** R2 K_eff/ΔZ — build estimator + feed `deflated_sharpe(trial_sharpes=…)`
  `[now→LOCK]`, σ matures `[survivor]` (today NOT built); **C** R3 binding PBO/CPCV — flip to a gate OR ratify
  report-only `[LOCK]` (full method-matched multiverse #44/#73/#24/#65 is `[structural]`, NOT retired by the flip);
  **D** R4 look-ahead — LOCK ruling on the OFF-by-default flags `[LOCK]`; **E** R5 — **RUN the Cao-Han→vertical
  campaign** with a Board-visible transport verdict `[now]`, binding-flip `[LOCK]`; **F** quote/no-arb battery `done`
  (report-only is the correct terminal for an intake filter); **G** Harvey-Liu/Lo Sharpe surfacing `done` (correct
  terminal for a surfaced diagnostic); **H** wire `replication.py` (#261) as a **pre-Board prerequisite** `[now]` +
  write the **SR-26-2 model-risk framework doc** `[now]`.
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
  `@stable_contract`, banned-imports guard (ib_insync/ib_async/polygon/thetadata).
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

Three tracks run in parallel (A research, B paper, C live), each internally ordered; cross-track dependencies
are called out. **Empirical gates** (a survivor; a clean paper record) are *outcomes, not tasks* — they cannot be
forced. **Structural residuals** (§5) are out of scope for code. Tags as §3/§9/§10.
Each track ends at its institutional-grade **SOLIDIFIED** checkpoint (§9 / §10A / §10B).

### TRACK A — Research (to §9 SOLIDIFIED, and toward the GATE-5 empirical draw). Start now.
A-spine (the only hard sequence; unblocks a survivor):
- **A1 `[now/data]` Un-stall data → coverage advance.** Resume iv_surface v2 + underlying_features; re-run the
  P1.5 audit to PASS. *Hard prerequisite:* the no-new-data guard SKIPs every tick until coverage advances — no
  survivor is possible without A1. (Operator, parallel: re-mirror the 83 zips; run the free mirrors.)
- **A2 `[now]` Wire `replication.py` (#261) as a pre-Board promotion prerequisite.** (A GATE-5 pass-condition, unenforced today.)
- **A3 `[LOCK→now]` Flip R1 falsification to binding** (operator ratifies the staged LOCK-035 R1 amendment; set
  `falsification_binding=True`). (The other GATE-5 pass-condition. A2 ∥ A3, both before any survivor.)
  → *After A1–A3: the loop mines advanced windows and any survivor is correctly gated. GATE 5 is reachable.*

A-solidify (parallel to the spine; **none blocks GATE 5** — these make §9 true):
- **A4 `[now]` Re-score the institutional audit** (reflect this session's merges; stop citing GAP 5) — do this first, it's cheap.
- **A5 `[now]` Write the SR-26-2 model-risk framework doc** (shared with C2) · **run the R5 payoff-transport campaign**
  (Board-visible verdict) · **un-park the 26 conftest tests** · **governance hygiene 8-item batch** · **costs.yaml
  broker refresh** · A1-memo additions.
- **A6 `[now→LOCK]` Build the R2 K_eff/ΔZ estimator** + LOCK-035 amendment (σ matures with trials).
- **A7 `[LOCK]` Operator rulings:** R3 binding PBO/CPCV; R4/R5 binding flips; regime_v0_1_0 disposition; hermes charter; LOCK-029 naming.
  → **§9 SOLIDIFIED when A1+A2+A3+A4+A5+A6+A7 done AND DONE-LINE 5 (≥3 ticks) complete.** *Research side is institutional-grade. Independent of any survivor.*

A-empirical (outcomes, not tasks):
- **A8 `[empirical/autonomous]` DONE-LINE 5** accrues (≥3 unattended ticks); the loop mines → *maybe* a survivor.
- **A9 `[operator = GATE 5]`** on a survivor: squash-merge → first `current_paper` **strategy sleeve**. *May never fire — a chartered success.*

### TRACK B — Alpaca paper runtime (to §10A SOLIDIFIED). Start now, in parallel with Track A (does NOT wait for a survivor).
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
- **C1 `[now]` httpx≥0.28 data-stack unification** — the LOCK-029 D3 **hard-ordering gate**: nothing live/paper/
  second-broker may overtake it. Can start now; must complete before any live enablement.
- **C2 `[now]` Draft the reserved live-risk LOCK charter** (+ resolve LOCK-029 naming, §8.5) · **author the live
  risk-cap schema** (caps, daily-loss kill, portfolio correlation limits, exposure) · **SR-26-2 doc** (shared w/ A5).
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

### Recommended linear order for the next work block (one builder)
**1.** A4 re-score (fast) → **2.** A1 un-stall data (unblocks the loop) → **3.** A2 wire replication →
**4.** A5 (SR-26-2 doc + run R5) + A6 (R2 estimator) → **5.** B1 paper orchestrator (start Track B in parallel).
Operator, whenever: A3 R1-binding flip, A7 rulings, B5 thresholds. Autonomous: A8 ticks. Can't force: A9 survivor.

---

## References
- Superseded source plans: `CONSOLIDATED_PLAN_2026-07-16.md`, `PROJECT_COMPLETION_PLAN_2026-07-17.md`,
  `INSTITUTIONAL_COMPLETION_PLAN_2026-07-17.md` (literature keys `[Nikolopoulos-26]`…`[POMDP-26]` live in the
  last of these, §6).
- Audit basis: `optionsr_logs/audits/DATA_AUDIT_703_2026-07-16/`,
  `optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-17_reaudit.md`, and the SESSION-13 8-arc repo-state
  audit (this document's grounding).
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
mypy/lib-afml; LOCK-035-base-active vs amendment drafts; replication-wiring + SR-26-2-doc + UW-resume added).*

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
