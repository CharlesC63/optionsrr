# SESSION-30 — Expert Panel + Doctrine Sanity Verification (2026-08-21)

**Provenance:** operator directive (verbatim): "please spawn a team of experts
lets determine the next course of actions. please verify if all doctrines are
sane." Executed as workflow wf_0c2038a7 — 25 agents: 8 read-only doctrine
auditors covering the COMPLETE binding surface (all 24 LOCK-052 Appendix A.1
files, the keep-clauses of all 41 A.2 files, every post-re-basing decision
file, and the live tier incl. CLAUDE.md / WHAT_OPTIONSRR_IS / KILL / the five
live configs / a lock_manifest sha spot-check), 5 independent expert lenses,
1 dedupe picker, 10 adversarial verifiers, 1 judge (which itself re-verified
every load-bearing contested claim at the primary sources). Raw full-fidelity
output: `SESSION-30_EXPERT_DOCTRINE_wf_0c2038a7_raw.json` (this directory).
**Nothing in this memo is a ruling. Every decision below is the operator's.**

---

## 1. THE HEADLINE FINDING (both tracks converged; session re-verified at the primary sources): the executed-OOS-window defect

The add.18 sitting ruled the system-line OOS window to
**2024-07-01..2025-12-31** (1.5y ≥ the 1.4223y delta-1 power bar at
n_study=5) expressly so that "THE GATE NOW HAS A YES-PATH"
(PROGRESS.md:15297, :15305). The executed EDGE-13/15 managed preregs ran OOS
**2024-07-01..2025-06-30** (~0.997y — PREREG-CAMP-8c00c20719e543e5.md:23,
artifact-confirmed). At 0.997y < 1.4223y the delta-1 leg reads UNDERPOWERED
by construction and `advanced` (gate.py's conjunction) could NEVER be True —
**the kill-criterion's "any full-power managed PASS suspends" escape branch
had probability zero on the executed template.** The two banked FAILs STAND
(the Stage-B veto leg was powered; all five lenses and the judge concur), but
any further trial charged on the executed template is closure-biased by
construction — "a countdown, not a test" (statistician/red-team, judge-sided).

**Consequence:** window re-affirmation (or a recorded deviation ruling) is a
hard precondition to charging n=29, and the reason the executed runs used
2025-06-30 (the SESSION-28 handoff's RESEARCH_OOS_END=2025-12-31 prescription
notwithstanding) should be recorded either way.

---

## 2. DOCTRINE SANITY VERDICT

**Overall: the operative statistical core is sane; the edges have rot.**
144 findings across the full binding surface: 0 confirmed live blocking
incoherence in the operative core, 18 major, 79 minor, 47 info; 20
files/clusters audited fully CLEAN — including the trial-counter
monotonicity, cemetery, and coverage fail-closed machinery (the
DATA_SUFFICIENCY enforcement surfaces all exist and match). Two suspected
blocking contradictions were REFUTED by their own adversarial verifiers and
are recorded here for honesty:

- The LOCK-018-vs-LOCK-052 ship-threshold "change-channel trap" is NOT a
  contradiction: LOCK-040 am-004 Route (ii) (MANIFEST-REPIN self-citation +
  same-commit re-pin) makes the ordinary-PR channel and the manifest pin
  coexist by design.
- The LOCK-029-vs-LOCK-034 Alpaca "contradiction" is historical drafting
  awkwardness (LOCK-029's "No Alpaca code" was true at drafting and sits in
  a Context section), not a live conflict.

**Confirmed material defects (all adversarially verified), by theme:**

**(a) Stale mission surface.** CLAUDE.md (operator-only) still says "Zero
orders have ever been placed, paper or live" and "the execution seam ... has
never routed" — superseded by the 2026-08-13 fill (broker_order_id
a5e4a9e1-…, FIRST_FILL_EVIDENCE_2026-08-13.md). Only the operator can fix
this file. Also: WHAT_OPTIONSRR_IS §8a "cemetery = 18 rows" (21 today), and
CLAUDE.md's "never standalone triggers" is a paraphrase of LOCK-034 D2's
"they never originate them" (faithful, but not the LOCK's text).

**(b) Binding rules with NO enforcement surface** (rule stands, nothing
checks it):
1. `strategy_allowlist.yaml` sole-writer (promote.py, LOCK-029 am-001 A5 —
   the FILL PATH's admission control): no workflow/hook/CI references the
   file; its two sibling sole-writer artifacts each have a dedicated guard.
2. KILL presence: nothing watches it; "no code path touches this file" means
   nothing detects deletion — the exact 2026-08-06 failure mode (unexplained
   removal → two autonomous ticks → ~$31 + credit death) remains open.
3. Research data-ingress ("no Massive/ORATS API calls on the research path",
   LOCK-048 am-001 A1): zero enforcement; the 0DTE study line retains live
   vendor-API callers, currently held only by an entitlement 403.
4. LOCK-005 single-source costs: `scripts/compute_ship_metrics.py` takes an
   inline cost default and never reads config/costs.yaml, while wired into
   the ship-rule CI check.
5. LOCK-006 hard-fail quarantine tier: no implementation anywhere in
   promote.py (no agreement gate, no quarantine status).
6. LOCK-045 facade-sole-entry: contradicted by the live read path
   (campaign_runner reads via orats_lake, sanctioned by LOCK-048 am-001
   A3.5 — the two keep-clauses cannot both be true as written); plus the
   allowlist test has a regex hole (Session(...).client('s3') passes) and a
   dead allowlist entry (scripts/sync_lake_cache.py, four-probe absent).
7. LOCK-045 am-003 bucket-literal lint: does not exist; standing docstring
   violations in src/**.
8. LOCK-048 am-004: the hv alias/window family was extended post-first-write
   (v2→v3) without the amendment its own Conditions 2-3 require.
9. LOCK-001 dependency-change protocol: pure convention, nothing inspects
   dependency diffs.

**(c) Cross-doctrine contradictions needing one-line operator
reconciliations:**
1. KILL-lift conditions: LOCK-049 D2.2 (resume only on the full DF-6 gate;
   "removing KILL … before that gate clears is a LOCK breach") vs LOCK-052
   D1.2 + the restored KILL file ("OPERATOR ONLY, by deleting this file",
   no DF-6). House practice (the ruled transactional dispatch windows)
   follows the latter; both sit in A.1 "unchanged in force."
2. LOCK-035 am-001 A1(b) ("remain counted, permanently"; "spend wins") vs
   LOCK-052 D3 vacations of those exact campaigns — the sanctioned channel
   was followed but the supersession is uncited in either direction.
3. LOCK-029 D3 (httpx>=0.28 unification "before any second broker adapter,
   any paper tier") — overtaken: the Alpaca paper adapter was built and
   routed the fill under httpx>=0.27,<0.28; D3 was never re-scoped/retired
   (am-001 kept it "verbatim" while its own A11 ordered the adapter built).

**(d) Decayed anchors.** LOCK-051 D1 pins IND-10 as EXACTLY 337 sub-parts
(13 TOS/225 + 8 TSP/112) citing catalog sentences that no longer exist — the
catalog now reads "15 indicators, 246 sub-parts" (classes added
post-ratification, no amendment), leaving the governed family ambiguous;
this MUST be resolved inside any future LOCK-051 amendment. LOCK-001's Group
B (LangGraph runtime, "Six nodes:" listing seven) was never built — langgraph
is a dead dependency with zero imports. 16 dead references total across the
corpus (e.g. DATA_SUFFICIENCY's authority citation moved to archaeology/).

**(e) Ambiguities (13),** led by: LOCK-027 §1(a)'s drift-null wording
(already caused the abandoned B5 first build's wrong-population defect —
episode-documented); the retest queue now hosting capability-keyed
FAIL-DEFERRED entries (gaps:[] / datasets:[]) that DATA_SUFFICIENCY's text
never describes (the code arms them on capability_landed; the 2027-08-10
moratorium is what actually holds them).

Full finding-by-finding detail with citations: the raw JSON (per-chunk
`findings` arrays; the `verified` array carries the 10 picker-selected
material claims with their independent verification verdicts, including the
two refutations).

---

## 3. EXPERT PANEL — THE UNANIMOUS PILLARS (5/5)

1. **The (d)-core runs FIRST.** Task #9 exit round trip under a hard clock —
   the POSITION'S LEGS EXPIRE 2026-09-11 (EXIT_TIER_WALKTHROUGH:10), tighter
   than the 2026-09-15 allowlist void; PM: route by ~2026-08-28 with ≥2
   spare route days; do NOT rely on post-expiry exit-drain mechanics. The
   evidence-lineage join + the permanent `-s ours` never-squash PR BEFORE
   any new trial commit (trials n=23..28 have no off-machine witness). The
   268MB artifact gzip/LFS ruling. The watchdog EXPECTED_DORMANT_LABELS
   one-liner.
2. **Option (b) — the LOCK-051 indicator amendment — is rejected 5/0 this
   cycle** on power arithmetic (honest N vs ~1y OOS span; ~0.3 expected true
   anomalies across 337 sub-parts at Harvey-Liu base rates; 0-for-1,160
   intraday prior), missing plumbing (no `indicator:` dataset kind;
   sub-parts not lake-materialized), and the existence of a free sanctioned
   home for the same instinct: **the meta-labeler confirmation layer** —
   itself a pre-committed pivot leg.
3. **Option (a) as ruled ("dispatch all four") is rejected 5/0.** Near-term
   trial spend is AT MOST EDGE-14 (one operator YAML transcription + a $0
   overnight dispatch charging n=29). EDGE-17 deferred by 4/5 (its ruled
   2-10-day hold band collides with the econ screen's viable Q1×21-35 DTE
   pocket — any FAIL is confounded signal-vs-friction). The long_call
   `_MANAGED_STRUCTURES` build for EDGE-16/18 is deferred to a decision
   point — NOTE: without it, literal 5/0 is mechanically unreachable.

3+ lens agreements: early closure at 2/5 is legitimate ONLY as an explicitly
labeled operator ELECTION/abandonment, never recorded as kill-criterion
closure (the pre-commitment's own text: "remaining trials un-charged at
closure" — it is a closure trigger, not a spend mandate); B5 Stage 2
(ND-6..12) is high-value zero-trial work that should land before or
alongside further verdict reads.

## 4. THE JUDGE'S RECOMMENDED COURSE (sequenced; decision support only)

- **PHASE 0 (this week, three parallel lanes).** Lane A (operator,
  deadline-bound): watchdog one-liner; task #9 route day by ~2026-08-28.
  Lane B (operator, record integrity): the three evidence-join commands
  (re-verify refs first) + the permanent `-s ours` PR merged by ORDINARY
  merge (never squash) BEFORE any new trial commit; gzip/LFS ruling.
  Lane C (one batched ruling sitting): (i) re-affirm OOS end 2025-12-31 for
  all n=29+ managed preregs + record the executed-window deviation;
  (ii) extend the v0-half read basis to n=29+ (ND-1(ii) is scoped verbatim
  to EDGE-13/15 — governance's unique find) or elect B5-Stage-2-first;
  (iii) the raf_full exit-policy transcription (operator sets every number;
  the 21-EMA-target rule-kind mapping ruled explicitly); (iv) journal the
  disposition of the held addendum-1 "dispatch all four" ruling;
  (v) optionally ND-6..12.
- **PHASE 1:** dispatch EDGE-14 ALONE (n=29), $0 overnight, only after the
  join fix + window ruling + read-basis ruling + tonight's 22:00Z KILL-halt
  verification; transactional KILL-lift window not spanning 22:00Z. No
  EDGE-17, no long_call build in this phase.
- **PHASE 2 (session builds, parallel):** B5 Stage 2 FIRST (incl. the
  statistician's retrospective extension: score the EDGE-13/15 managed
  series against the randomized-entry same-structure null — the zero-trial
  discriminator between "trigger adds nothing" and "structure+friction
  baseline is negative"); the portfolio layer SECOND, queued not cancelled.
- **PHASE 3 (decision point at the EDGE-14 read, language pre-written NOW):**
  close the roster line by an explicitly labeled ABANDONMENT ruling (five
  governance points: criterion-superseded-by-election; addendum-1 withdrawn;
  counter stands at high-water; no cemetery rows for un-run edges;
  CLOSED-vs-PARKED with reopening conditions) and select the pivot leg — OR
  fund the long_call build to pursue literal 5/0. Panel default: decline
  EDGE-17 unless its C7 collision is explicitly ruled.
- **PHASE 4 (pivot prep, zero trials):** draft the EDGE-09 long-vol re-key
  PR (cores → iv_surface.iv_pctile_1y; operator re-anchors the threshold to
  the new percentile population) + a meta-labeler program sketch, so the
  Phase-3 choice is between prepared options, informed by the Stage-2
  decomposition.

## 5. MINORITY REPORT (surviving dissents, judge-endorsed as strongest)

- **Red-team #1:** the portfolio layer now is avoidance dressed as doctrine —
  rung 4 presumes a strategy that exists as edge; the canary is plumbing;
  building allocation machinery for an empty roster is the
  651-commits-zero-trades inversion. (Consensus demoted it behind B5 Stage 2
  but queued it; the dissent says don't start it at all yet.)
- **Red-team #2 (sharper):** without the Stage-2 null, even EDGE-14's verdict
  is not interpretable — the E2 echo (a generic SPY PCV losing
  $47.51-$70.05/trade on ORATS's own engines 2022-2025) makes "the
  structure+friction baseline is negative" a live explanation for every
  absolute-EV FAIL. If credited: Stage 2 lands before the EDGE-14 READ
  (dispatch may precede; the read waits).
- **Statistician (subsidiary):** if operator attention (not calendar) is the
  binding resource, skip EDGE-14 and close now by correctly-labeled election
  — P(pass) ≈ 1-2% per in-class trial makes even a near-free third read a
  luxury.
- **Shared caveat (all lenses + judge):** the five lenses read the same
  PROGRESS record and trust the same ORATS-mark monoculture. The task #9
  exit fill is the only vendor-independent datum available on any horizon —
  one more reason it outranks everything else this week.

## 6. THE OPERATOR'S CONSOLIDATED DECISION ASKS

1. **This week's acts:** task #9 route day (by ~2026-08-28); evidence join +
   permanent PR; gzip/LFS; watchdog one-liner.
2. **One batched ruling sitting:** the OOS-window re-affirmation (the
   precondition for ANY further trial); read-basis for n=29+; raf_full
   transcription numbers; disposition of the held "dispatch all four"
   ruling; optionally ND-6..12.
3. **EDGE-14:** dispatch alone at n=29 after the preconditions — yes/no.
4. **Pre-write the EDGE-14-read checkpoint:** close-by-election vs fund the
   long_call build (5/0 is unreachable without it).
5. **Doctrine hygiene bundle (§2):** which to fix now vs park — the
   CLAUDE.md fill correction is operator-only; the KILL-lift reconciliation
   and the allowlist/KILL/ingress enforcement holes are the highest-value
   fixes; most of the rest is ordinary-PR debt.
