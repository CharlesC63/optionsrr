# PR-Autonomous-Research-Loop — fully autonomous research → prereg → campaign → four-metric gate → unanimous 3-Opus Board sign-off → self-promote-to-paper → self-launch next (live capital human-gated)

**Branch:** `feat/autonomous-research-loop`
**Lane:** Devs-Runtime (`src/optionsr/agents/research/`) orchestrating the Quants research
modules and spawning the Group C Board reviewers; `models/registry.yaml` writes via
`promote.py` ONLY (Devs-Infra interface — the loop never hand-writes the registry). PR vs
`main`; **operator merges the build PR** (the loop self-promotes at runtime, but the PR that
*builds* the loop is operator-merged, same as #116–#120). Off current `main`, isolated worktree.
**Run order:** PR-3 (EOD backtester green-light, **#121 — MERGED**) and **#120 (regime
serve-decoder fix — MERGED, `ae22499`)** are both in `main`, so the loop's gate prerequisite is
satisfied. Actual paper *execution* (forward quote capture / paper orders) depends on PR-2
(tastytrade broker), which is building in parallel (different lane) — see Task 4.
**Authority (operator-confirmed 2026-06-08 — FULL AUTONOMY, paper only):** the loop
autonomously researches, preregs, runs campaigns, evaluates the four-metric gate, **spawns all
three Opus Board agents (Auditor + Tester + Risk), requires their unanimous PASS**,
**self-promotes a sleeve to `current_paper`**, and **self-launches the next campaign — with no
per-cycle human action.** Advancing to `current_live` (real capital) is **PROHIBITED to the
loop** — it stays human-gated behind `LiveTradingNotEnabled` + a future live-risk LOCK + human
signatures + operator merge. There is NO live-order path anywhere in this PR.

**RESOLVED (operator-confirmed 2026-06-08) — full autonomy with unanimous 3-Opus sign-off,
paper only.** The §16 conflict is reconciled, not bypassed: manual §16 ("the single most
important commitment") requires *three Opus signatures (Auditor + Tester + Risk)* for paper
entry, and §6.3 already defines those three as Opus reviewers. The autonomy LOCK (Task 0)
**amends §16 for the paper tier ONLY** so those three Opus signatures may be produced
**autonomously by the loop's Board agents** (machine sign-off) instead of a human-initiated,
operator-merged promotion PR. Unchanged: the three-Opus-signature requirement itself (all three
must PASS — unanimity, per §6.3), the deterministic four-metric gate as the binding pass/fail,
and the immutable signed record. Amended: who triggers the sign-off (the loop, autonomously)
and the absence of a per-cycle human merge — for paper only. `current_live` is explicitly
carved OUT of the amendment: it still requires human Opus signatures + operator merge + a future
live-risk LOCK. Two human gates remain non-delegable: **(1)** the operator arms the scheduler —
the loop never self-arms (Task 4); **(2)** `current_paper` → `current_live` stays fully
human-gated. With no per-cycle human checkpoint, the **standing controls in Task 4 (kill switch,
per-period promotion cap, halt-on-anomaly) are the operative safety boundary** — hard
requirements, tested, present before the scheduler is ever armed.

---

## Task 0 — autonomy LOCK (commit FIRST) + §16 amendment + preconditions
- Author the autonomy decision record as **LOCK-030** — **028 is the broker amendment (PR-2)
  and 029 is RESERVED for the future live-risk charter (roadmap Phase 4), so the autonomy loop
  is LOCK-030.** Verify the lock manifest at build time and **do NOT take 028 or 029** (if PR-2
  has not merged yet, 028 may still read free — skip it anyway; the broker owns it). Tagline
  verbatim: **"LOCK-023 charter amendment per decision record"** (the standing charter-amendment
  tagline used by LOCK-024..027).
- **§16 amendment (paper tier ONLY), recorded explicitly:** the three required Opus signatures
  (Auditor + Tester + Risk, per §16 / §6.3) for entry to `current_paper` MAY be produced by the
  loop's autonomous Board agents; **all three must PASS (unanimity)**; the signed record is an
  append-only, hash-logged **auto-promotion record**
  (`optionsr_logs/auto_promotions/AUTO-PROMO-<correlation_id>.md`) carrying the three agent
  verdicts + their independent report URIs + the four-metric gate result + the campaign
  `correlation_id`. This amendment **does NOT extend to `current_live`**, which keeps human
  signatures + operator merge + the future live-risk LOCK (029). It also supersedes roadmap
  governance-spine item 1 ("operator approves every campaign prereg") **for the paper tier
  only** — same paper-only scope. Formal human `LOCK-NN.md` files remain the governance
  instrument and the only path to live.
- Record the bounded authority: loop **self-launches campaigns and self-promotes to
  `current_paper` ONLY** (no per-cycle human action); `current_live` requires a human + a future
  live-risk LOCK; the loop never touches the live-order path; all registry writes go through
  `promote.py`; every loop action is durably logged per `OBSERVABILITY_POLICY`. Manifest re-pin
  if hashed.
- Preconditions the loop refuses to start without: PR-3 green-light gate present; cemetery
  present; **regime conditioning OFF unless the regime verdict is GREEN** (re-earned post-#120)
  — otherwise the loop runs regime-agnostic.
- **Agent auth (SATISFIED 2026-06-08):** the LLM agents (Hypothesis + the three Board reviewers)
  call Claude headless on a scheduler, where Max OAuth does not apply, so they authenticate via
  `ANTHROPIC_API_KEY` resolved from `~/.optionsrr/.env` ONLY — same hygiene as `MASSIVE_API_KEY`
  / `UW_API_KEY` (env/dotfile, never hardcoded, fail-loud if absent). **Never committed**; add
  the `sk-ant-` pattern to `scripts/secret_scan.py` so CI catches it. The operator populated and
  **rotated** the key (validated 2026-06-08; the exposed value is dead — Cowork never held it).
  The deterministic pipeline (backtester, four-metric gate, Tester recompute) makes no LLM calls
  and needs no key.

## Task 1 — the loop orchestrator (`agents/research/loop.py`)
One cycle, in order: (1) **Hypothesis Agent (Opus)** picks the next hypothesis from the
`EDGE_RESEARCH_CHARTER` 12-edge backlog — **mechanism statement required; no mechanism → skip**
(§0 Invariant 3: the Hypothesis agent has zero trading authority — it proposes, the gate
disposes); (2) cemetery check (skip dead cells, `data/cemetery.parquet`); (3) **write + commit
the prereg FIRST** (the git-order discipline — committed automatically; under full autonomy this
is the audit trail, not an approval checkpoint); (4) run the campaign on the existing
sims/strategy engines; (5) evaluate the FULL gate via `lib/afml/gates.py` ONLY — four-metric
(AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0), minBTL/UNDERPOWERED, **mandatory
disjoint-OOS confirmation window** (#113 lesson), BH-FDR across the campaign's cells — **no
hand-rolled literals** (LOCK-027 §7 tripwire); (6) trial manifest +1 (`log_trial.py`); (7)
cemetery-write the failures; (8) on a gate-clearing survivor → **unanimous 3-Opus Board sign-off
(Task 2)** → self-promote to paper (Task 3). One campaign at a time; **after each cycle the loop
self-launches the next with no operator action** — bounded only by the kill switch, the
per-period promotion cap, and halt-on-anomaly (Task 4).

## Task 2 — unanimous 3-Opus Board sign-off (deterministic code is the binding check) before ANY promotion
On a four-metric-clearing survivor, the loop spawns **all three Group C Opus reviewers in
independent read-only worktrees** (per §6.3), each reviewing without a shared scratchpad so
unanimity is meaningful:
- **Auditor** — AFML methodology compliance line-by-line (prereg-first, bars, triple-barrier
  labels, sample weights, purged-CPCV+embargo, the LOCK-027 gate path).
- **Tester** — independently **recomputes the four ship-rule metrics from raw parquet on a clean
  clone**, NOT reusing the training code path (the 2026-06-07 audit pattern; a campaign is not
  recordable until replication matches within tolerance).
- **Risk Reviewer** — risk caps, slippage assumptions, correlation to existing `current_paper`
  sleeves.

**All three must return PASS (unanimity, per §6.3).** Any CONCERNS/FAIL → no promotion; log the
dissent, route to cemetery or a `needs_human_review` queue, continue (or halt per anomaly
policy). **The binding pass/fail is the deterministic recompute + the four-metric gate — never an
LLM's judgment: the Board agents may BLOCK (veto), but can NEVER turn a deterministic FAIL into a
pass.** The three signed verdicts + report URIs are written into the auto-promotion record
(Task 0).

## Task 3 — self-promote to paper (promote.py only)
On (four-metric PASS) AND (Tester recompute matches within tolerance) AND (unanimous 3-Opus
PASS), the loop invokes `promote.py` to move the sleeve RESEARCH-RESTART → `current_paper`,
recording `promoted_by` = the auto-promotion record id and the campaign `correlation_id`.
**Hard stops:** `promote.py` asserts the target tier is ≤ `current_paper` for loop-initiated
promotions; a loop-initiated `current_live` is rejected with a named exception unless a human-set
live-risk grant exists (future LOCK). The auto-promotion record is the §16-satisfying artifact
for the paper tier (Task 0).

## Task 4 — scheduler (shipped DISABLED) + kill switch — the safety boundary
A recurring scheduler entry (launchd) that runs one loop cycle. **Ships disabled / dry-run** —
arming it is a separate operator action (**the loop never self-arms**); PR-3 is green (#121),
so arming is gated on PR-2 (tastytrade broker — forward/paper quote capture + paper-order
execution) landing. **Under full autonomy
these standing controls ARE the safety boundary (there is no per-cycle human gate), so they are
hard requirements with hermetic tests, not nice-to-haves:** a global enable flag; a kill file the
loop checks at the top of every cycle (present → halt immediately, mid-cycle); a per-period
promotion cap (loop halts when the cap is hit, awaiting operator review); halt-on-anomaly
(metric/data/registry drift, Board-agent error, or repeated dissent → freeze + alert). The
chain's "live proof campaign" and live paper *execution* are **DEFERRED** to a post-PR-2
follow-up (they need the broker/DXLink quote source).

## Task 5 — observability + tests + docs + PR
- **Observability:** every side-effectful action → `lib/activity_log` + `structured_log` event
  per `OBSERVABILITY_POLICY` (hypothesis drafted, prereg committed, campaign launched, gate
  result, each Board verdict, auto-promotion record written, cemetery write, promotion), each
  carrying the campaign `correlation_id`; secret redaction mandatory.
- **Hermetic CI tests (no network):** loop promotes-to-paper on a synthetic *passing* gate
  **with all three Board verdicts PASS**, and does NOT when any Board agent returns
  CONCERNS/FAIL; **an LLM verdict can never override a deterministic four-metric FAIL**;
  `promote.py` rejects a loop-initiated `current_live`; the auto-promotion record carries three
  signatures; the kill switch halts mid-cycle; the promotion cap halts the loop; the loop stays
  regime-agnostic until the verdict is GREEN; prereg-is-committed-first.
- **Docs:** `docs/architecture/autonomous_loop.md` (the cycle, the gates, the unanimous-3-Opus
  sign-off, the §16 paper-only amendment, the paper-only authority, how to arm/disarm, the kill
  switch). PROGRESS / MASTER_LOG.
- 9/9 CI green; PR vs `main`; awaiting operator merge of the build PR.

## Hard constraints
No live-order path (`LiveTradingNotEnabled` untouchable); loop self-promotes to `current_paper`
ONLY, live fully human-gated (human signatures + operator merge + future live-risk LOCK);
**unanimous 3-Opus Board sign-off required for every paper promotion (§16 as amended, paper
only)**; **the LLM Board agents are veto-only — they never override the deterministic four-metric
gate**; `models/registry.yaml` via `promote.py` only (never hand-written); four-metric / DSR /
prereg-first / cemetery / disjoint-OOS as **hard blocks** via `lib/afml/gates.py` (no literals —
§7 tripwire); mechanism-statement rule per `EDGE_RESEARCH_CHARTER`; ORATS + `ORATS_BASE_URL`
untouched; `config/costs.yaml` untouched; no Claude trailers; "advancement gate" terminology;
deterministic + hermetic CI; regime-agnostic until AMBER→GREEN is re-earned.

## Done means
Autonomy LOCK committed first (**LOCK-030** — 028 broker, 029 reserved live-risk; verified; §16
paper-only amendment recorded);
loop + Hypothesis agent + unanimous 3-Opus Board sign-off + deterministic four-metric gate +
self-promote-to-paper + auto-promotion record + `promote.py` live-rejection + disabled scheduler
+ kill switch / promotion cap / halt-on-anomaly landed and tested; live paper execution + proof
campaign deferred to post-PR-2; 9/9 CI green; PR open vs `main`, operator merges the build PR.
Arming the scheduler is a separate, explicit operator action.

---
*Origin: operator 2026-06-08 — "complete the autonomy chain" + autonomy-boundary confirmation
"self-promote-to-paper, live capital human-gated" + full-autonomy election ("make this full
autonomous … from research to validate and paper trade … as long as Opus signs it off … only
paper trading"). The §16 three-Opus-signature requirement is satisfied by the loop's autonomous
Board agents (paper only); live stays human-gated. PR-4 of `AUTONOMOUS_FOUNDATION_ROADMAP.md`,
authored fresh (NOT the stale chain file's LOCK-030 self-merge version).*
