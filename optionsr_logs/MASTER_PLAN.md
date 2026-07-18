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
| 5 | First ship-rule survivor **+ falsification + independent replication** → operator squash-merge → first `current_paper` | **GATE 5** | ⏳ **empirical, uncertain** |
| 6 | Paper runtime wired + validated (Alpaca L1→L6) | Phase P | ⏳ next build directive |
| 7 | 30d clean paper + SR-26-2 sign-off → live LOCK charter | Phase L | ⏳ reserved, human-gated |
| 8 | First live trade (tastytrade) | human | ⏳ far |

Milestones 5–8 are **empirically gated** — sound methodology is necessary, not sufficient. The falsification
gate (R1) exists precisely to make "no survivor" the honest, frequent answer.

---

## 3. Forward plan (by track; every item tagged by what gates it)

Gating legend: **[now]** buildable immediately · **[LOCK]** needs an operator LOCK decision ·
**[survivor]** unlocks on first GATE-5 survivor · **[empirical]** an outcome, not a task ·
**[data/op]** needs an operator data action.

### TRACK 1 — Research side → GATE 5 (ACTIVE)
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
    the estimator + LOCK-035 amendment do not. Activates as trials accumulate.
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
  [LOCK]; governance hygiene batch (§8).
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
