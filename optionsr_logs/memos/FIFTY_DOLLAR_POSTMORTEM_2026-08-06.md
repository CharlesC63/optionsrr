# THE FIFTY DOLLAR POSTMORTEM — 2026-08-06

**Status:** operator-facing post-mortem. Synthesis of the money-trail and fence-architecture
investigations plus `RETEST_DISPATCH_PACKET_2026-08-06.md` (§3 of which is taken as settled and
not re-derived). All repo work read-only; every claim carries a citation; four-probe run for
every absence claim. Counterfactuals were verified by executing the repo's own validator /
occupation / coverage code against on-disk state, not by reasoning about it.

**The event:** three quant-army cycles between 17:40Z and 18:49Z on 2026-08-06 —
137 LLM calls across 9 quants, 74 `memo_submit` attempts, **0 admissions**, **$45.2547**
(`optionsr_logs/research/llm_spend_ledger.jsonl`, 137 calendar_month=2026-08 rows, all
role=hypothesis_agent on claude-fable-5; matches `CREDIT_HALT_NOTICE.md` known_usd to the cent).
Cycle 174022: 48 calls / $15.699. Cycle 180858: 47 / $15.793. Cycle 183752: 42 / $13.762,
killed mid-army by vendor credit exhaustion at 18:49:13Z. The internal $200/month rail was
never breached; the vendor account simply ran dry.

---

## 1. THE ONE-PARAGRAPH ANSWER

$45.25 was burned in 69 minutes because five independent mechanisms compounded, each
individually defensible and none ever ratified as a whole: (1) the installed launchd job runs
every 600 seconds (`~/Library/LaunchAgents/com.optionsrr.research-cycle.plist:45-46`,
hot-patched away from the ratified daily 18:00 template) and the dry guard fails open by
design — a HALTED army writes a token-less ledger row (`scripts/research/run_loop_cycle.py:1680-1699`),
so a zero-yield army never rebases the coverage fingerprint and the next tick re-runs the
identical ~$15.7 evaluation until success or credit death; (2) quants learn the submission
schema only by rejection — 41.4% of all spend ($18.71) was pure format trial-and-error, with
all nine quants separately paying ~$0.34 each to learn the same one-sentence band-format rule;
(3) the moratorium fence is invisible ex ante — no tool exposes the (dataset, column, op)
occupation map the validator applies at submit time (`quant_tools.py:553-560`), so 31.0%
($14.04) went to fence collisions, and 56.8% of all submits (42 of 74, $18.73) received a
rejection payload byte-identical to one already delivered earlier that same day, because
quants share no memory across cycles or across siblings; (4) the expressible hypothesis space
was near-empty by construction — 24 alias-canonical trigger keys (12 admitted generated edges
+ 12 curated-backlog triggers) permanently fence every first-order economic column, the entire
below-threshold half-plane is grammatically inexpressible (`_GRID_OPS = {'>', '>='}`,
`generated_hypothesis.py:102`), and the only substantial open surface (8 covered, eligible,
unoccupied iv_surface-v2 / underlying_features keys) was invisible behind a July-13 inventory
cache no production path ever rebuilds — leaving ~7 visible free cells, all second-order, that
74 attempts never once touched; and (5) the fence deadlock is real and now empirically proven —
the 18 edges that own the fence (12 generated + 6 runnable curated) can never be campaigned by
any in-loop path, because the retest queue is a skip set with no dispatcher, `memo_submit`
rejects admitted ids as collisions and their triggers as moratorium overlaps, and the curated
proposer is unreachable under `QUANT_ARMY=1` — so the loop was paying ~$15.7 per cycle to
search a space it had already permanently closed to itself. Zero admissions was not bad luck;
it was the deterministic output of this configuration, and it would have recurred identically
at any refuel size.

---

## 2. THE MONEY MAP

### 2.1 Where each dollar went ($45.2547 = 100%, 137 turns)

| Category | $ | % | What it was |
|---|---|---|---|
| Schema trial-and-error | $18.71 | 41.4% | 45 submit-turns whose ONLY failure was format. Band-format ×9 (every quant's FIRST submit failed on "expected_events_per_year must be a [low, high] band" — $3.05 paid nine times for one sentence). Missing `trigger_threshold_grid` ×20 (~$8–9 for one field name). bad_op ×13, family ×9, bad_universe ×8, bad_grid_shape ×7, bad_edge_id ×6 (the H1-/H2-/H3- prefix mistake recurred in cycles 1 AND 3), unknown_column ×6. |
| Moratorium fence collisions | $14.04 | 31.0% | 29 submit-turns hitting `moratorium_overlap`. Census by canonical key: skew_30d ×8, term_slope_30_90 ×6, hv_5d ×5, iv_fcst_ratio_pctile_1y ×3, atm_iv_30d ×2, hv_10d, cores.skew_30d, dailies.volume, system:weekly_wires, system:squeeze_ultra ×1 each. 8 also carried coverage_gap, 6 unreachable_grid. `edge_id_collision` occurred ZERO times — the registry never grew, so the only collision surface was the fence. |
| Exploration / inventory | $8.05 | 17.8% | 53 turns: 30 query_lake (relearning per-quant which field spellings return data — derived fields are silently dropped), 2 wasted on erroring compute calls, 12 cemetery/retest consults (every quant DID its diligence), 9 `cite` calls that all returned an empty literature corpus. ~$4.92 of this was cycles 2–3 re-buying cycle 1's inventory knowledge. |
| Tool-less drafting | $4.45 | 9.8% | 10 turns emitting no tool call — mostly out=3000 truncated mechanism drafts, plus halt messages. |

**The cross-cutting number the operator should hold on to:** 42 of 74 submits (56.8%)
received a `result_sha256` byte-identical to a rejection already issued earlier that day.
Those turns cost **$18.73 — 41.4% of everything spent was spent receiving a rejection the
system had already delivered.**

Halt census: cycle 1 = 16/16/16 (all max_turns); cycle 2 = 16/16/15 — the 15 being the army's
single honest output, a `no_mechanism` concession (book H3, cycle 2,
`quant-20260806T180858-07fbad-h3-2`; the dispatch packet's attribution of this to h1 is
corrected here — the ledger and tool log place it at H3); cycle 3 = 16/11/15, the last two cut
by credit death (C3-H2's final ledger row at 18:49:12.949Z, CREDIT_HALT stamped 18:49:13Z).
The `_MAX_TURNS=16` cap (`quant_runner.py:73`) was NOT the binding problem — more turns would
have produced more fenced proposals, not admissions (packet §3, settled).

### 2.2 The duplicate-work exhibit

Quants are memoryless across cycles AND share nothing with siblings within a cycle. Measured:

- **`GEN-h2-skewrich-pcs-01`** — same edge_id, same trigger, resubmitted by C2-H2 24 minutes
  after C1-H2 had it rejected. $0.412 re-paid for a fence already bought.
- **`GEN-h2-rvspike-condor-01`** — C2-H2 repeated C1-H2's exact stub mistake (missing grid),
  then received the moratorium payload **byte-identical** (`result_sha256 bdd948d3…`) across
  cycles. $0.943 re-paid.
- **The dip-buy family** — proposed in all three cycles (C1-H2, C2-H2, C3-H2) into the same
  wall each time: `dailies.ret_5d` is not a runnable inventory column; the trigger the book
  charter implies simply does not exist. $2.21 across three cycles for one lesson.
- **The below-threshold family** — five quants (~$3.3) independently discovered that 'lte',
  '<=', 'le' all die `bad_op`; term-inversion and flat-skew are inexpressible by construction.
- **Fence re-purchases** — the skew_30d fence was bought 8 times by 6 different quants (~$3.7),
  term_slope 6 times by 6 quants (~$3.0), hv_5d 5 times by 5 quants (~$2.6).

The packet's ~$29.6 duplicate figure is cycles 2+3 wholesale ($15.79 + $13.76); the stricter
per-payload measure ($18.73 byte-identical repeats + ~$4.9 repeated exploration) is consistent
with it.

### 2.3 The counterfactual — could ANY acceptable proposal have been made?

**Yes, narrowly — and that qualification is the real finding.** Executing the repo's own
occupation, inventory, and coverage code against 2026-08-06 state: 24 occupied canonical keys;
43 runnable inventory columns; in the only expressible direction ('>'/'>='), exactly **7 cells
were both unoccupied and coverage-clean**: `iv_surface.atm_iv_60d`, `atm_iv_90d`,
`atm_support_30d`, `n_expiries_used_30d`, and `monies_implied.{iv, moneyness, tenor_days}`.
A proposal like "GEN-vrp-atm60-condor-01, family=vol_pricing, `iv_surface.atm_iv_60d >=` grid
(0.28, 0.29, 0.30, 0.31), wired structure, chain-universe tickers, banded events, 350+-char
mechanism" would have passed every deterministic check. The headline "nothing was acceptable"
is therefore NOT literally true.

But three facts turn that into an indictment of the surface, not the quants:

1. **Every first-order economic column was unreachable.** iv_pctile_1y, skew_30d,
   term_slope_30_90, atm_iv_30d, all six hv_*, iv_fcst_ratio(+pctile), volume, and all three
   system scores were fenced or fenced+coverage-gapped (6 of 10 visible datasets carry OPEN
   gaps in `config/data_coverage.yaml`). The 7 free cells are two longer-tenor ATM near-twins
   of the occupied 30d key plus five quality/coordinate columns (a 1–4 support count, a 1–2
   expiry count, grid coordinates) that pass only because unregistered columns default to
   alpha_candidate (`column_roles.py:141` — itself a fail-open worth noting) and the
   mechanism check is length/echo-only.
2. **The free cells were invisible ex ante.** `cemetery_search` returns signal_ids and
   `retest_queue_check` returns edge_ids — neither exposes the (dataset, column, op) map the
   validator computes fresh at submit time (`quant_tools.py:553-560`). Finding a free cell
   empirically costs one rejected submit per fenced cell at $0.35–0.62; with ~6 turns lost to
   schema learning out of 16, no quant could complete the sweep. The nine quants collectively
   probed 11 distinct canonical keys — all 11 occupied — and never landed on a free one. The
   free set is precisely the set of columns a competent quant would try LAST.
3. **The half-plane where free economic territory actually lay is inexpressible.**
   (term_slope_30_90, lt) and (skew_30d, lt) are UNOCCUPIED in the computed set — the
   term-inversion and flat-skew theses that 5 of 9 quants tried to submit were novel,
   unfenced, and grammatically impossible (`generated_hypothesis.py:100-102, 800-808`).
   (In-code caveat: skew_30d-lt is economically rr25_30d-gt, `column_roles.py:37-41` — a real
   twin hazard, but a design decision no quant could see or argue with.)

**Verdict:** the army was not too dumb and not too turn-limited; it was blindfolded (schema by
rejection), amnesiac (56.8% repeat payloads), and steered into a space whose
expressible-and-unfenced remainder was ~7 second-order cells nobody would rationally try first.

---

## 3. THE ARCHITECTURE FINDING

### 3.1 The headline: the loop has permanently fenced itself out of its own surface

**Proven, four-probe complete:** no in-loop path can ever campaign an admitted edge again.

- Re-proposal is mechanically impossible: same id → `edge_id_collision`
  (`generated_hypothesis.py:749-753`); fresh id on the same trigger → `moratorium_overlap`
  (`generated_hypothesis.py:865-876`), because `occupied_column_keys` iterates the append-only
  registry IN FULL — "every admitted generated edge … LIVE or buried — occupies its trigger
  permanently" (`generated_hypothesis.py:591-615`, verified in file) — and unions in the
  entire 15-header curated backlog (`quant_tools.py:553-556`; `edge_backlog.py:721-742`).
- The retest queue is a skip set, never a dispatch queue: `loop.py:700-711` builds
  `dead ∪ pending_retest` solely to EXCLUDE; the only campaign consumer is the freshly
  proposed hypothesis (`loop.py:712` → `:780`).
- The army path campaigns only fresh memo admissions (`run_loop_cycle.py:1622-1627`), and
  `memo_submit` requires a `GEN-` id (`GEN_ID_RE`, `generated_hypothesis.py:95`) — quants
  cannot submit curated EDGE-NN ids at all.
- The curated proposer (`hypothesis.py:51-66, 308-321`) lives only on the single-agent path;
  the production plist sets `QUANT_ARMY=1`
  (`com.optionsrr.research-cycle.plist.template:48`), routing `main()` exclusively to
  `_run_army()` (`run_loop_cycle.py:1885-1890`).
- Four-probe for an admitted-backlog dispatcher: all four probes empty in live code — the only
  `PrebuiltHypothesisAgent` instantiations are the army's fresh-memo path
  (`run_loop_cycle.py:1625`), the single-edge operator driver
  (`scripts/research/run_retest_campaign.py:211`), and one test.

**Empirical proof arrived the same day.** The operator-run `run_retest_campaign.py` (landed
after the packet; commits 1a2820a/93a7af7/f9c53c0) dispatched GEN-ivstress-pcs-01 at $0 LLM
(19:25:51Z → gate FAIL 19:40:38Z, CAMP-ef3488dad3a54804, effective n_study=4;
`optionsr_logs/activity/research/2026-08-06.jsonl:138-142`). The edge was re-buried FINAL
(retirement 2026-08-06 > the lift's `burials_on_or_before: 2026-07-17`) — **and its trigger
key (iv_surface, iv_pctile_1y, gt) remains occupied.** Nothing that runs, buries, promotes,
or lifts an edge ever clears an occupation; the registry has no removal API
(`append_generated_registry` is append-only under flock, `generated_hypothesis.py:986-1026`).

**Net position:** the system's entire reachable surface is fenced by 18 edges (12 generated +
6 runnable curated — EDGE-14/15/02/04/09/10 measured outside the skip set today) that no
in-loop path can ever run. Three armies were paid to search a space whose open region was
(i) tiny among the visible columns, (ii) invisible where it was substantial (8 covered,
eligible, unoccupied iv_surface-v2/underlying_features keys absent from the Jul-13
`column_stats.json` cache, which production never rebuilds — `rebuild_cache` defaults False
and is never passed True; `run_loop_cycle.py:953-961`), and (iii) unreachable where it was
already admitted.

### 3.2 Doctrine vs defect — the honest split

**The permanent fence is ratified design, not an accident.** Three layers of documented
intent: (a) `GENERATIVE_HYPOTHESIS_2026-06-12.md:94-96` ratifies the direction-level column
moratorium so a fresh GEN- id cannot evade a buried edge's fence; (b) the whole-registry
iteration is a deliberate design-review closure — without it a fresh id could reuse a LIVE
sibling's trigger and "the generated family would test the same trigger twice — defeating the
multiplicity deflation" (`generated_hypothesis.py:593-599`, verified in file); (c) LOCK-052
D3.4 verbatim: "The trigger keys of vacated edges remain OCCUPIED … Re-runs happen through the
retest queue under the SAME edge_id when the gaps close"
(`optionsr_logs/decisions/LOCK-052_charter_v3_rebasing.md:105-108`, verified in file). The
anti-multiplicity logic is coherent: an admitted edge IS a claimed trial family, permanently
counted in the LOCK-035 `cumulative_configurations` floor. The fence per key is sound.

**The deadlock is emergent** — the conjunction of four independently-reasonable pieces that
nobody ratified as a whole:

1. Permanent per-key occupation (ratified, above).
2. `_GRID_OPS` = gt-only — a conservative engine convention that silently halves the key
   space and makes cheap-vol / flat-skew / inverted-term inexpressible.
3. D3.4's re-run channel has **no executor** — doctrine with no implementation. The retest
   queue never dispatches; the one dispatch that ever happened required a hand-built,
   single-edge, operator-run driver.
4. The surface-replenishment channel (new columns → inventory) is stalled on a cache nothing
   rebuilds — the dv3 columns have been covered and eligible since the gap closed, and
   invisible the entire time.

The line between "fence protects the record" and "fence deadlocks the loop" is exactly this:
**admission is the loop's only door; every key admission can see is behind the fence; and
every mechanism that was supposed to add doors — retest re-runs, new columns, curated draws —
is respectively unimplemented, cache-stalled, or unrouted in production.**

### 3.3 A second divergence the operator should see

The ratified cadence is DAILY: the template
(`scripts/research/com.optionsrr.research-cycle.plist.template:55-70`) fires at 18:00 local
via StartCalendarInterval with RunAtLoad=false, under the operator ruling "proceed GATE 4
daily". The INSTALLED plist was hot-patched to `StartInterval 600` + `RunAtLoad true`
(`~/Library/LaunchAgents/com.optionsrr.research-cycle.plist:45-48`; the daily original is
preserved as `com.optionsrr.research-cycle.plist.daily-bak-20260718T065412Z`, i.e., the swap
happened 2026-07-18). Under the ratified daily cadence, 2026-08-06 would have burned ONE
cycle (~$15.7), not three. The 600-second tick is what converted a deterministic zero-yield
configuration into a credit-death event in 69 minutes.

---

## 4. THE FIX PACKAGE (ordered by leverage; every number OPERATOR-SETS per LOCK-040 §D6.1)

The four dollar categories map one-to-one onto the fixes: schema-in-prompt kills category (b)
and half of (d); the occupation map kills (c); cross-cycle memory kills the 56.8% duplicate
tax; the dispatcher/op-ruling/cache-rebuild reopen the surface so category (a) spend can ever
convert to admissions.

**FIX 1 — (c) Schema-in-prompt + fence-visibility tools.** State the full `memo_submit`
schema (band format, `trigger_threshold_grid`, `universe` as tickers, `GEN-` id regex, the
four-family enum, gt-only ops) verbatim in the quant system prompt, and add a proposal-time
tool (or extend `cemetery_search`/`retest_queue_check`) that returns the alias-canonical
(dataset, column, op) occupation map plus coverage status — the exact set
`quant_tools.py:553-560` computes at submit time, printed BEFORE proposals instead of after.
*Ceremony:* ordinary PR (prompt text + one read-only tool; no numbers). *Unblocks:* ~72% of
measured waste ($18.71 schema + $14.04 fence) becomes productive turns; quants can find the
free cells in turn 1 instead of never. **Highest leverage per line of code in the package.**

**FIX 2 — (f-i) An admitted-backlog dispatcher.** `run_retest_campaign.py` proves the
pattern: PrebuiltHypothesisAgent + `build_loop_config(enabled=True)` + verbatim prereg params
+ window env pins + `ANTHROPIC_API_KEY` unset = a full governed cycle at $0 LLM. Generalize
it: an operator-run driver taking an edge_id, resolving params from the committed prereg (GEN
edges) or `EDGE_SPECS` (curated EDGE-NN — currently 6 runnable and unreachable), with the
same worktree guard, activity disclosure, and window-env discipline. *Scope:* operator-run
only, main checkout, one edge per invocation, refuses if an API key is set — it makes
LOCK-052 D3.4 executable without touching the fence. *Ceremony:* ordinary PR for the script;
each dispatch is an operator act with activity-log disclosure (today's run is the precedent).
*Unblocks:* the 18 fenced-and-unreachable edges become runnable at $0; the retest channel
stops being a dead letter. The companion governance choice — the `memo_submit` occupied-set
exemption for re-armed retests (packet §4a) — remains an operator decision; operator-dispatch-
only is defensible, but choose it, don't default it.

**FIX 3 — (a) Cadence revert to daily.** The designed path exists and is already written:
re-render the template via `arm_research_loop.sh` (operator-only, requires the literal ack
"proceed GATE 4 daily") or restore the preserved
`.daily-bak-20260718T065412Z` plist. *Ceremony:* operator-only launchd action; no repo
change. *Unblocks:* caps worst-case burn at ~$15.7/day (~$110/week) instead of ~$45/hour;
converts every other fix from urgent to orderly.

**FIX 4 — (b) Dry-guard mechanism A and/or B (packet §2, numbers OPERATOR-SETS).**
(A) Stalled-attempt memory: stamp the coverage fingerprint on HALTED rows under a distinct
`coverage_attempt=` token; park with a new SKIPPED_STALLED disposition after N consecutive
halted attempts at the same fingerprint (with N=2, today's third funded cycle would have
parked). (B) Cool-down: park when now − last ARMY-row ts < T. *Ceremony:* ordinary PR to
`dry_guard.py` + the army ledger writer, constants in config, measured before/after.
*Unblocks:* safe refuel — without it, the moment credits exist and CREDIT_HALT is deleted,
the next tick re-runs the same fingerprint-advance to credit death, because the halting cause
is deterministic.

**FIX 5 — Inventory cache rebuild (surfaced by this investigation; cheapest fix in the
package).** `column_stats.json` (mtime Jul 13) predates the dv3 gap closure by 24 days;
production never passes `rebuild_cache=True`. A one-time operator rebuild (or a staleness
check against `config/data_coverage.yaml` stamps, ordinary PR) exposes 8 covered, eligible,
UNOCCUPIED alpha keys (rr25_30d, iv_rv_gap_30d, vol_of_vol_30d, implied_event_move,
d_oi_net_1d, idio_vol_21d, ret_21d, dollar_vol_pctile_21d) to the next army. *Unblocks:* the
first genuinely open first-order surface any army has ever faced. Also close the
`column_roles.py:141` fail-open (unregistered columns default to alpha_candidate) while
here — register the five quality/coordinate columns as diagnostics so the "free" cells that
shouldn't be triggers stop being admissible by accident.

**FIX 6 — (d) Below-threshold op ruling.** Whether '<'/'<=' become expressible roughly
doubles the key space (every occupied gt key except three has a free lt twin; term-inversion
and flat-skew — tried by 5 of 9 quants — are novel and unfenced in lt). It is a
research-surface decision with a real twin hazard on record (skew_30d-lt ≡ rr25_30d-gt,
`column_roles.py:37-41`), not a bug fix. *Ceremony:* operator ruling + ordinary PR
(validator + engine grid direction). *Unblocks:* the half-plane where most free economic
territory actually lies.

**FIX 7 — (e) Cross-cycle rejection memory.** Persist (edge_id, canonical trigger key,
rejection reason) across cycles and inject the digest into quant prompts; reject-before-LLM
any byte-identical resubmission. *Ceremony:* ordinary PR; append-only log, no numbers.
*Unblocks:* the $18.73 duplicate-payload tax. Lower priority only because Fixes 1–2 remove
most of what was being duplicated.

**FIX 8 — (f-ii) Occupation-release rule (operator vacatur).** The ONLY mechanism that
removes a key is a hand edit of `generated_edges.json` / `EDGE_BACKLOG.md` under a ratified
LOCK naming data evidence (LOCK-052 D3/D3.5 discipline; the trial COUNT stays — only the
fence opens). Never yet done; needs no code, only a documented procedure so it is a governed
act rather than an improvisation when the first legitimate case arises (e.g., an edge whose
final FAIL verdict on completed data has been adjudicated — GEN-ivstress-pcs-01 is now the
first live candidate for that discussion). *Ceremony:* ratified LOCK, operator-only.

**FIX 9 — (g) Refuel sizing at measured burn.** Unit economics are fixed by the turn/token
budgets, not by yield: ~$15.7–15.8 per 3-quant cycle (94% of the 1.5M token ceiling), so
**$50 ≈ 3 army cycles at current defaults** under every fix combination — the fixes change
what a cycle BUYS, not what it costs. Sizing table (numbers OPERATOR-SETS; these are the
measured consequences, not recommendations):

| Configuration | $50 buys | Expected yield |
|---|---|---|
| Today (no fixes, 600s tick) | 3 cycles in ~70 min, then credit death | 0 admissions, deterministically |
| + Fix 3+4 only (cadence + guard) | 3 cycles over 3 days, then parks | still 0 — surface unchanged |
| + Fix 1 (schema + fence map) | 3 informed cycles | quants find the ~7 free cells; 1–2 marginal (atm_iv_60d/90d-class) admissions plausible, then honest no_mechanism halts |
| + Fix 5 (cache rebuild) | 3 informed cycles on 8 open first-order keys | first real shot at admissions worth having |
| + Fix 6 (lt ops) | same, doubled surface | term-inversion / flat-skew / cheap-vol expressible for the first time |
| Fix 2 (dispatcher) | **$0 — needs no refuel at all** | the 18 fenced edges runnable to verdict, one per operator dispatch |

Sequencing per the packet's decision menu, updated for what already happened: (a)-the-dispatch
is DONE (2026-08-06 19:25Z, gate FAIL, burial FINAL); Fixes 3+4+1+5 belong BEFORE the marker
is deleted or any credit is purchased; Fixes 6+8 are standing operator decisions with no
deadline; Fix 2 needs no credits and can proceed under CREDIT_HALT exactly as today's
precedent did.

---

## 5. WHAT THE NEXT $50 SHOULD BUY

**Baseline (no fixes):** an exact replay — 3 cycles, ~70 minutes, ~9 quants re-learning the
band format nine times, ~74 submits into the same 11 occupied keys, 0 admissions, credit
death. This is not a risk estimate; it is the deterministic output of an unchanged
configuration, twice precedented.

**Under the package (Fixes 1+3+4+5 minimum):** 3 daily cycles over 3 days in which every
quant knows the schema at turn 1 (~6 extra productive turns each), sees the occupation map
and coverage status before proposing, and faces 8 genuinely open, covered, first-order alpha
keys (plus the doubled lt-surface if Fix 6 is ruled in). The realistic expected outcome is
**1–3 admitted, preregistered, deterministically-campaigned hypotheses** — each admission
triggering a full governed campaign at no additional LLM cost — plus honest, cheap
SKIPPED_STALLED / no_mechanism terminations when the surface is exhausted, instead of paid
amnesia. In parallel and at $0, the Fix-2 dispatcher works through the 18 fenced edges the
loop already owns but has never been able to run, converting pending claims into adjudicated
verdicts (today's GEN-ivstress run being verdict one of eighteen). That is the difference
between $50 of byte-identical rejections and $50 of the first admissions this loop has
produced since the fence closed — and per LOCK-052 D5, every one of those admissions is only
worth having insofar as it moves toward the one honest paper fill.

---

*Sources: `optionsr_logs/research/llm_spend_ledger.jsonl`;
`optionsr_logs/research/quant_scratchpads/quant-20260806T{174022,180858,183752}-*/tool_log.jsonl`;
`src/optionsr/agents/research/{generated_hypothesis,quant_tools,column_roles,column_aliases,edge_backlog,hypothesis,loop,cemetery,quant_runner}.py`;
`scripts/research/{run_loop_cycle.py,run_retest_campaign.py,dry_guard.py,com.optionsrr.research-cycle.plist.template}`;
`~/Library/LaunchAgents/com.optionsrr.research-cycle.plist`; `config/data_coverage.yaml`;
`config/generated_multiplicity.yaml`; `optionsr_logs/research/{generated_edges.json,column_stats.json,EDGE_BACKLOG.md,CYCLES_LEDGER.md}`;
`optionsr_logs/activity/research/2026-08-06.jsonl`;
`optionsr_logs/decisions/{LOCK-052_charter_v3_rebasing.md,GENERATIVE_HYPOTHESIS_2026-06-12.md}`;
`optionsr_logs/memos/RETEST_DISPATCH_PACKET_2026-08-06.md`. Counterfactual and occupation-map
claims verified by executing the repo's own validator/coverage code read-only.*
