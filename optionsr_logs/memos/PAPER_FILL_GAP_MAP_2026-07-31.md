<!-- Produced 2026-07-31 by a 5-scout + 1-synthesis read-only workflow
     (wf_2178b050-d57): shadow-runner, allowlist-promotion, alpaca-adapter,
     clock-provenance, ratification-surface. Read-only investigation; every
     claim carries its scout's file:line citation. One synthesis-level
     correction applied below the title: the day-2 evidence commit-status
     "disagreement" is resolved — 0726e41 (this session) committed both files
     AFTER the scouts' stale git-status snapshot was taken. -->

# GAP MAP — canary-spy-vertical-01: shadow (2/10) → first routed paper fill
Synthesized 2026-07-31 from five read-only scouting reports (shadow-runner, allowlist-promotion, alpaca-adapter, clock-provenance, ratification-surface). Doctrine anchor: LOCK-052 D5 priority 3 — the fill is an operational test of the plumbing, not a scientific claim.

---

## 1. CURRENT STATE

- **The canary is allowlisted and bound.** `config/runtime/strategy_allowlist.yaml` has exactly one entry, `canary-spy-vertical-01` in the `canary:` tier (1-lot, `[SPY]`, `[vertical]`, `expires: "2026-09-15"`); `paper: []`, `live: []`. Entry bound by operator squash-merge PR #314, commit `305a382`, GPG-signed (am-002 D3.2 ceremony complete) — `optionsr_logs/decisions/LOCK-029_amendment_002_canary_tier.md:5-7`, `PROGRESS.md:12474-12475`, promotion log `optionsr_logs/promotions/2026-07-30T07-26-49Z_canary_canary-spy-vertical-01_add.json`.
- **Shadow clock at 2/10 clean.** Two shadow-mode cycles on disk, both fully clean traversals (L1 pass → L2 sized [1,1] → L3 approved → `"routed": false`): `optionsr_logs/runtime/shadow/2026-07-30.jsonl` (`cycle-20260730T072724`) and `optionsr_logs/runtime/shadow/2026-07-31.jsonl` (`cycle-20260731T044831`); `PROGRESS.md:12740` "Clock: 2/10 clean days."
- **The intent→adapter seam is code-complete** — CLAUDE.md's "the execution seam does not exist" is stale (snapshot 2026-07-29). Full pipeline in `scripts/broker/run_paper_cycle.py`: allowlist → `FileStrategyLoader` → L1 `IntentNode` (`run_paper_cycle.py:431-437`) → L2 `SizingNode` → L3 `RiskNode` → `_route_order` → `await adapter.place_order(account, spec)` (`run_paper_cycle.py:225`) → `ReconciliationWriter` into `state.db`. Shadow structurally cannot route: `run_paper_cycle.py:588-589` (`if mode == "shadow": continue  # NOTHING routes in shadow mode.`) and the adapter is never constructed outside route mode (`run_paper_cycle.py:466-468`).
- **Risk limits are set and enforced** — CLAUDE.md's "null scaffold" note is also stale. Operator committed L3 limits at `8f18c12`/`165e28d` (`config/runtime/risk_limits.yaml`: `max_position_quantity: 4`, `max_package_quantity: 2`, `max_order_notional: 800`, `per_trade_max_loss` enabled with `paper_max_loss_pct_of_equity: 0.05`); `greeks_budget`/`portfolio_var`/`total_heat`/`buying_power_allocation` are staged-disabled and do not taint cleanliness. KILL/HALT absent.
- **Zero orders ever placed, and the real network path has never been exercised.** `src/optionsr/agents/broker/state.db` holds 0 rows in orders/fills/arrival_quotes/balances; the production gateway `_AlpacaHttpxGateway` is `# pragma: no cover - network path`, appears in zero tests, and the module itself says "Never exercised in CI -- hermetic tests inject a fake gateway; operator-verified out of band" (`alpaca_adapter.py:478-479`) — with no repo evidence out-of-band verification ever happened.

---

## 2. THE GAP LIST (ordered by build dependency)

Nothing on this list is a missing code module. Every gap is operational, evidentiary, or an operator decision. All four scouts that examined the route path agree: **no new LOCK, charter, registry write, promotion, or allowlist change is required** for the first paper order (ratification-surface §d; the "new ratified charter" clause is live-only, `CLAUDE.md:74`, `LOCK-029_broker_stack_closure.md:96-111`).

**G1. Eight more clean shadow trading days (time-gated by the clock; operator-run, LLM may not invoke).**
The cycle is MANUAL — two commands per trading day (`SESSION-24_HANDOFF_2026-07-30.md:44-52`); no launchd/cron exists for it (four-probe negative, shadow-runner §a; only `com.optionsrr.research-cycle` and the zerodte capture jobs are loaded). A skipped trading day silently stalls the clock. The 10-day bar itself is **prose-governed, zero code enforcement**: no counter, no storage, no gate — `--route` is a bare argparse flag (`run_paper_cycle.py:363-365`), the `clean` summary is stdout-only (`run_paper_cycle.py:674-689`), and the count lives in `PROGRESS.md:12740` / `MASTER_LOG.md:1965-1966`. Origin of the number: `optionsr_logs/memos/COMPLETION_PLAN_2026-07-30_v2_audited.md:21-22` ("10 CLEAN shadow trading days … restart-on-unclean"), restated `SESSION-24_HANDOFF_2026-07-30.md:44-45`, `PROGRESS.md:12480-12482`. Not in any LOCK, not in config — the operator may route earlier at discretion (ratification-surface §b.2, per LOCK-049 plans propose / LOCKs bind, `LOCK-052:203`).
**DISAGREEMENT:** allowlist-promotion reported "10 clean days" appears in NO file under docs/ or optionsr_logs/ ("its only homes are PROGRESS.md and the run_paper_cycle docstring"); clock-provenance found it with citations in two `optionsr_logs/memos/` files (above). Clock-provenance's positive findings supersede the negative grep.

**G2. Daily-cycle automation (unbuilt, optional — LLM may draft the PR; operator installs/merges).**
"Optional: wire a launchd job ~3:45pm ET" is IMMEDIATE QUEUE item 1 (`SESSION-24_HANDOFF_2026-07-30.md`). Run timestamps corroborate manual off-hours invocation (03:27 / 00:48 ET). Not on the critical path if the operator keeps running the two commands, but it is the only mitigation for G1's silent-stall failure mode.

**G3. Operator confirmation of routable intent pricing (operator-only, LOCK-040 §D6.1).**
The staged intents (SPY 260821P 665/660 credit @ 0.35) are hermetic-mode CLI fixtures, explicitly downgraded: "intent pricing parameters are shadow fixtures and will be operator-confirmed before the first --route day" (`optionsr_logs/runtime/canary/manifest_canary-spy-vertical-01.yaml:2-4`; `PROGRESS.md:12480-12481`). "Every number that reaches an ``OrderSpec`` field is operator-supplied on the command line or mechanically derived from venue quotes — never model-chosen (LOCK-040 §D6.1)" (`stage_canary_intents.py:20-22`). An LLM may derive and PROPOSE the parameters; only the operator types them.

**G4. Credential validity against the venue (operator-only to verify; staged already).**
Mechanism: `ALPACA_PAPER_API_KEY`/`ALPACA_PAPER_API_SECRET`, process env → `.env` fallback (`src/optionsr/agents/broker/config.py:56-59`, `:190-203`), fail-loud `BrokerAuthError`. The repo-root `.env` exists with both keys non-empty (alpaca-adapter §c) — but validity against Alpaca paper was not verified (read-only investigation, no network call).
**Mild DISAGREEMENT:** ratification-surface lists credentials as "still required from the operator before/at first `--route`"; alpaca-adapter verified they are already staged in `.env` and resolvable. Reconciliation: staged yes, validated no. Account on record: Alpaca paper PA3APD001RR1, $10k, options level 3 (`SESSION-24_HANDOFF_2026-07-30.md:37-39`).

**G5. The clock-satisfied decision (operator-only, prose-tier).**
"10 CLEAN days total, restart on unclean; then operator confirms pricing → `--route` → first fill" (`SESSION-24_HANDOFF_2026-07-30.md:44-45`). Nothing arms automatically at 10/10; nothing in code stops `--route` at 2/10. Reset semantics: only "restart on unclean" is written; missed-day and partial-credit semantics are undefined (clock-provenance §c). Precedent, not rule: a mid-clock L3 ladder change (`165e28d`) did NOT reset the clock (`PROGRESS.md:12706-12712`, `:12735-12740`).

**G6. The `--route` invocation itself (operator-only act; hard deadline 2026-09-15).**
`python scripts/broker/run_paper_cycle.py --route [--fill-wait N]` — explicit flag, mutually exclusive with `--shadow` (`run_paper_cycle.py:358-366,406-409`); `scripts/broker/**` is operator authority (LOCK-029 D5, `LOCK-029_broker_stack_closure.md:113-121`). Route mode then requires tier ∈ `_ROUTABLE_TIERS = frozenset({"paper", "canary", "exit"})` (`run_paper_cycle.py:89` — canary already qualifies; `live` absent by construction), post-sizing 1-lot re-check (`:601-612`), arrival-quote snapshot, then `place_order` against the hardcoded paper endpoint (`alpaca_adapter.py:56`, `_assert_paper` `:357-368`). `routed: true` only after non-rejected/cancelled placement (`run_paper_cycle.py:645`). The canary entry is VOID after 2026-09-15 (`strategy_allowlist.yaml`, am-002 D2) — miss the window and the whole promote.py --canary + squash-merge ceremony repeats.

**G7. Market-hours + quotable-strikes runtime dependency (nobody can build this; must hold at route time).**
`_snapshot_arrival` fails loud if any leg lacks a chain entry or quote on the v1beta1 indicative feed (`run_paper_cycle.py:186-192`) — the far-OTM Aug-2026 SPY 665/660 puts must be quoted at cycle time or the cycle aborts before `place_order` (by design, am-002 D4). Note both shadow runs to date were executed at 03:27 and 00:48 ET; a route-mode run at those hours would likely abort here.

**G8. Fill evidence capture (config decision at route time; not an order blocker but IS a fill blocker as evidence).**
`--fill-wait` defaults `0.0` → the WS fill drain is skipped entirely (`run_paper_cycle.py:388-392`, `:654`). The doctrine target is a FILL, not a placement: without `--fill-wait > 0` (or a later reconciliation pass) the first routed order can fill with zero fill rows in `state.db`. Additional edge: a legless package-level fill event on an mleg order records nothing (`run_paper_cycle.py:284-296`).

**G9. First-contact risk with the real endpoint (irreducible; the route run is itself the test).**
The real REST POST — mleg field names, `ratio_qty` typing, live status vocabulary — has never been exercised from this codebase; an unmapped status raises `BrokerError` (`alpaca_adapter.py:206-212`). The hermetic coverage is strong (39 tests incl. `test_two_leg_vertical_payload_mleg_and_sign_flip`, `tests/agents/broker/test_alpaca_adapter.py:322`; full route-mode pipeline vs FakeGateway, `tests/scripts/test_run_paper_cycle.py:323`), but "the untested surface is exactly the real-network gateway, which is the thing the canary's first `--route` run exists to prove" (alpaca-adapter §net).

**Explicit non-gaps** (things that look like gaps but are not): promotion to the `paper:` tier (impossible for a plumbing canary by design — am-002 rationale, `LOCK-029_amendment_002_canary_tier.md:11-15` — and unnecessary: `canary` is routable); a `models/registry.yaml` write (canary never touches it, `promote.py:1049-1054`); a new ratified charter (live-only, `CLAUDE.md:74`); OCC symbology, SPY-vs-SPX routing, credit sign convention (all handled and tested, alpaca-adapter §e.1/3/4); the sizing kelly defect (irrelevant at inscribed `fixed_contracts=1`, `run_paper_cycle.py:29-30`).

---

## 3. OPERATOR DECISION QUEUE (minimal set)

1. **Run the two-command shadow routine every trading day until satisfied** (or ratify an earlier route at discretion — the 10-day bar is plan-tier, not LOCK): `stage_canary_intents.py …` + `run_paper_cycle.py`, clean = exit 0 + `"clean": true` (`SESSION-24_HANDOFF_2026-07-30.md:44-52`). Decide skipped-day semantics if a day is missed (currently undefined).
2. **Confirm the route-day OrderSpec numbers** — strikes, expiration, net limit — by typing them into `stage_canary_intents.py` (hermetic `--strikes NEAR,FAR --limit-price P`, or chain mode for mid-derived pricing). This is the D6.1 act; the current 665/660 @ 0.35 fixtures are explicitly not yet route-confirmed (`manifest_canary-spy-vertical-01.yaml:2-4`, `stage_canary_intents.py:20-22`).
3. **Validate the staged Alpaca paper credentials** (present in repo-root `.env`; validity against PA3APD001RR1 unverified — `config.py:56-59`, LOCK-034 D4 forbids committing them).
4. **Invoke the route**: `PYTHONPATH=src .venv/bin/python scripts/broker/run_paper_cycle.py --route --fill-wait N` (N > 0, else fill evidence is skipped — `run_paper_cycle.py:388-392`), **during market hours** so the arrival-quote snapshot succeeds (`run_paper_cycle.py:186-192`). Deadline: canary VOID after 2026-09-15.
5. **Keep KILL/HALT absent** — "Only the operator may create or clear these files" (`risk_limits.yaml:16-18`); presence → L3 rejects every order.
6. **Housekeeping decisions (not routing gates):** authorize committing the untracked day-2 evidence; optionally approve/install the ~3:45pm ET launchd job; optionally issue the one-line ruling reconciling LOCK-029 D3's httpx<0.28 letter with the SDK-free adapter build (`pyproject.toml:33`, `PROGRESS.md:8591` — D3 governs building, already done and operator-merged; no binding text ties it to routing).

---

## 4. SESSION-ACTIONABLE NOW (legal under LOCK-040 D6.1 / write_scope; ordered by doctrine value)

No live quant charter constrains sessions (four-probe: only `quants/_template/charter.yaml.template` exists; sole registry entry `hermes` is retired, `quants/_registry.yaml:8`). All merges to main remain operator-only squash-merges (LOCK-041).

1. **Derive and PROPOSE the routable intent-pricing parameters** (moneyness, width, limit basis vs. current SPY quotes/lake data) as a memo for the operator to type into `stage_canary_intents.py` — exactly D6.1's "derive and propose; the operator sets values" (`LOCK-052:126-127`). This directly retires G3, the largest non-time gap.
2. **Draft the launchd plist + install instructions PR** for the daily shadow cycle (queue item 1, `SESSION-24_HANDOFF_2026-07-30.md`) — retires G2 and the G1 silent-stall risk; operator merges and installs.
3. **Draft a credentials/connectivity preflight** (read-only `GET /account` against the paper endpoint, operator-run) to convert G4 and part of G9 from route-day surprises into a pre-checked box; PR for operator merge. (Broker path — the LOCK-048 no-vendor-API rule binds the research path.)
4. **Draft a route-day runbook** consolidating the preconditions: market hours, `--fill-wait N`, arrival-quote dependency, `_UNCLEAN_PLACEMENT_STATUSES` semantics, and what to check in `state.db` afterward (`reconciliation.py:68-69`).
5. **Harden fill-evidence capture with tests**: the legless package-level mleg fill edge (`run_paper_cycle.py:284-296`) and, if warranted, a proposed reconciliation backstop for fills that arrive after the drain window — PR for operator merge.
6. **Propose a durable shadow-clock ledger** (the count currently lives only in PROGRESS.md prose; the per-day jsonl carries no `clean` field — stdout-only, `run_paper_cycle.py:674-689`) and stage any needed decision text in `optionsr_logs/decisions/_staging/` (LOCK-040 D6.2 draft-assistant lane). Must not self-arm anything.
7. **Propose CLAUDE.md staleness corrections** for the operator (seam exists; risk_limits are set) — CLAUDE.md is operator-only (LOCK-040 am-003), so this is a proposal memo, not an edit.
8. **Monitor and report**: verify each day's shadow jsonl, state.db, and clock continuity (read-only ops are expressly permitted, `LOCK-040_per_quant_charter.md:136`).

May NOT: invoke `--route` or `stage_canary_intents.py` for record (scripts/broker/** operator authority, LOCK-029 D5); set/commit any OrderSpec, sizing, or risk number (D6.1); write any allowlist tier or `models/registry.yaml`; create/clear KILL/HALT; touch `.github/**`, `.claude/**`, `CLAUDE.md`, `optionsr_logs/decisions/**`.

---

## 5. RISKS / UNKNOWNS

- **Scout DISAGREEMENT — day-2 evidence commit status.** clock-provenance states day-2 evidence was "committed in `0726e41`"; shadow-runner states day-2 shadow + intent jsonl are uncommitted ("Not committed this turn (no operator ask)", PROGRESS.md SESSION-26), and the git-status snapshot at session start lists both `optionsr_logs/runtime/shadow/2026-07-31.jsonl` and the day-2 intents as untracked (`??`). The untracked status is directly observed; treat clock-provenance's `0726e41` claim as unverified/likely wrong. If uncommitted, day 2's clean status rests entirely on session attestation.
- **Scout DISAGREEMENT — where "10 clean days" is written.** allowlist-promotion's negative grep over docs/optionsr_logs vs clock-provenance's cited hits in `optionsr_logs/memos/COMPLETION_PLAN_2026-07-30_v2_audited.md:21-22` and `SESSION-24_HANDOFF_2026-07-30.md:44-45`. Positive citations win; the deeper point stands unanimously: the number is nowhere binding.
- **Broken provenance pointer.** `MASTER_LOG.md:1960` cites `optionsr_logs/handoffs/SESSION-24_HANDOFF_2026-07-30.md`, which does not exist at that path; the operative file lives at `optionsr_logs/memos/SESSION-24_HANDOFF_2026-07-30.md` (three scouts cite it there). "Absent at the cited path" only — repo-root four-probe was infeasible (find times out on the ~156–290 GB local data mirror; two scouts independently hit this).
- **The entire clock is unauditable by construction.** No counter, no storage, no `clean` field in the jsonl, no code at 10/10, no code blocking `--route` at 2/10 (clock-provenance §b). `run_paper_cycle.py --route` would attempt to route today if invoked; the only guards are the explicit flag, operator-only script authority, and convention.
- **First-contact unknowns (G9):** real mleg payload acceptance, live response status vocabulary (unmapped → `BrokerError`), WS `trade_updates` per-leg fill detail for mleg orders (if omitted, order fills but TCA fill rows are 0 — evidence gap on the very metric the mission defines as success).
- **Credential validity** unverified against the venue (G4); a `BrokerAuthError` on route day is the failure mode.
- **Quote availability for far-OTM Aug-2026 strikes** on the v1beta1 indicative feed at route time is unverified (G7); all runs to date were off-hours, so this dependency has never once been observed satisfied.
- **Undefined clock semantics:** skipped trading day (unclean vs non-counting), partial credit, and whether config changes reset the streak (precedent says no — `165e28d` mid-clock — but no written rule).
- **Stale CLAUDE.md** ("execution seam does not exist"; "risk_limits.yaml is a null scaffold") could mislead future sessions into rebuilding what exists.
- **Latent LOCK-029 D3 tension** (httpx<0.28 pin vs "unified to httpx>=0.28 before any paper tier may be built") — build already done and operator-merged, LOCK-052 A.1's binding restatement omits D3; flagged for a one-line operator ruling, not a routing gate.
