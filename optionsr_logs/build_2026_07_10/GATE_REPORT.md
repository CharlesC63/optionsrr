# GATE REPORT — 2026-07-10 autonomous-loop build (§7 hard stops)

Written ~05:00 EDT by the build session (D55 seam). D-1 (arming ONE zero-seed
cycle) is the only remaining rung; it waits on the two gates below. Everything
else proceeded under the autonomy grant.

## What is DONE (each with machine proof in the worklog / PR bodies)

| Unit | Landed as | Proof anchor |
|---|---|---|
| G-1 triage | 9b15c78 (main) | git log; secret-scan output in session log |
| B-2 sims un-rotted | PR #198 | 411 passed; 7-sim smoke test in CI |
| B-2b bars seam | PR #199 | 245 passed; live empty-lake drive |
| B-1 live LLM call | — | `b1_live_call_transcript.txt` (msg_011Cct1UKpVNXmj5LjPHBdpa, claude-fable-5) |
| G-2 staged LOCK-048 + hermes→hybrid | PR #201 | `_staging/LOCK-048_DRAFT_...md` |
| §3 UW firewall | PR #202 | lint-imports 8 kept |
| O-0 schema contract | — | `O0_SCHEMA_CONTRACT.md` (SPY parity: bid/ask/OI/vol exact) |
| O-1 transcoder + R3/R4 | PR #200 (+#203/#204/#205 live fixes) | 16 hermetic tests |
| O-1.5 IC end-to-end | — | `o15_ic_smoke_transcript.txt` (4 AAPL condors priced on the transcoded lake) |
| O-4 predicate universe | PR #210 | 50 passed; manifest-backed chain membership |
| O-5 R5 gate + realism spec | PR #212 | 7 gate tests; spec in sim docstring |
| B-3 five-file charters | PR #206 | charter path resolves live; 0 zero_dte refs |
| B-6 memo chain wired | PR #208 | pre-gate + terminal memo calls proven |
| B-7 Board labels → am-002 | PR #207 | grep three-Opus = historical refs only |
| B-8 A1 generator | PR #209 | LOCK-029 am-1:180 path; 12 tests |
| B-4/B-5 Quant Army + six-tool harness | PR #211 | 372 passed; 5th-tool refusal test; budgets code-enforced |

**Running now (honest status, resumable, sidecar-tracked):**
- O-2 strikes transcode 2022-01→2026-07: months complete so far are recorded in
  `orats/_manifests/strikes_transcode/*.json`; ~7 min/month pace → ~6h total.
  Live log: `optionsr_logs/build_2026_07_10/o2_transcode.log`.
- O-1b bars by-ticker backfill 2022→today (R4-budgeted driver): running;
  first partitions visible at `massive-stocks/by-ticker/`. Log:
  `o1b_bars_backfill.log`.

---

## GATE 1 — LOCK-048 ratification (operator hand-commit, D40/D55)

**Staged draft:** `optionsr_logs/decisions/_staging/LOCK-048_DRAFT_quant_army_activation_and_strikes_universe.md`
- D1: ephemeral N=3 quant model (Quant Runner) supersedes the persistent-registry
  experiment; hermes `authority_class` corrected to `hybrid` (already applied to
  `quants/_registry.yaml` per your standing ruling; the LOCK inscribes it).
- D2: predicate-derived optionable strikes universe (transcoded SMV lake +
  `liquid_priced`) replaces the 22-ETF CHAIN_UNIVERSE membership gate.

**Needed:** review the draft, hand-commit the ratified LOCK into
`optionsr_logs/decisions/` + `lock_manifest.txt`, then `proceed GATE 1`.

**Side item for your list (not blocking):** `quants/hermes/charter.yaml` still
does not exist (registry entry has no backing charter file; `scripts/new_quant.sh
hermes` is the operator tool that creates it).

## GATE 2 — budget ceilings (code-enforced; estimates below)

**Code enforcement in place (R4):** `S3Budget` (requests+bytes, HALTs) wired into
the strikes transcoder and the bars driver; `LlmBudget` (calls+tokens/cycle) +
`ToolBudget` (tool calls/quant) wired into the Quant Runner. Overruns raise and
halt — nothing degrades silently.

**(a) S3 — working window (running now, no proceed required per directive §7):**
- O-2 measured: 2 GETs + ~67MB down per day zip; ~11.4k PUTs per full-market
  month (≈5,700 tickers × 2 objects). Projection for 55 months: ≈630k requests,
  ≈76GB down + ≈80GB up. Ceiling set: 900k requests / 400GB.
- O-1b bars: ≈1,140 vendor GETs (~35GB) + ≈55k PUTs; ceiling 300k / 200GB.

**(b) Anthropic per army cycle (posted BEFORE D-1 as required):**
- Quant research arcs: 3 quants × ~6–12 tool-loop turns ≈ 20–36 calls,
  ~12k input + ~1.5k output tokens per call → ~300–450k tokens.
- Memo chain: 3 × 1 Sonnet literature call (~8k tokens each).
- Board: up to 3 adjudications × 3 reviewers = 9 calls (~9k tokens each).
- **Worst-case ≈ 50–60 calls / ~600–800k tokens per cycle.** Code ceilings:
  120 calls / 1.5M tokens (env-tunable: QUANT_ARMY_MAX_LLM_CALLS/_TOKENS).
  At current API pricing this is single-digit dollars per cycle.

**(c) O-3 deep backfill (REQUIRES `proceed GATE 2`):**
- ORATS 2007→2021: ~3,760 day zips (~110GB down; files are 9–58MB in old
  years), ≈180 months × ~4,000–5,500 tickers × 2 PUTs ≈ 1.4–1.8M PUTs
  (≈$7–9 request cost), ~100–200GB new storage (INTELLIGENT_TIERING),
  runtime ~20–30h as a resumable background job with the R3 forbid-window
  guard (cannot touch 2022+).
- Bars 2016-06-20→2021: ≈1,390 vendor GETs (~40GB) + ≈60k PUTs.

**Repair items surfaced (operator awareness):**
1. ~80 TRUNCATED SMV day zips in the 2022–2026 vendor mirror (2026-07-05/06
   sync casualties; worst: 20220806=210B). Recorded per-month in sidecars as
   `days_failed`; a re-mirror from ORATS heals them automatically on the next
   transcode resume. List: scan output in the session log / sidecars.
2. LOCK-045 am-002's compromised Massive flatfiles key rotation is still
   open (pre-existing debt, noted while reading doctrine).

## What happens on your ACKs

- `proceed GATE 1` (after hand-committing LOCK-048) + `proceed GATE 2` →
  I arm EXACTLY ONE zero-seed army cycle (D-1): `QUANT_ARMY=1` +
  `RESEARCH_LOOP_ENABLED=1`, one `run_loop_cycle` tick — 3 ephemeral quants
  research with the six tools over the transcoded universe, memo→campaign→
  four-metric gate→Fable-5 Board→A1 — then capture FIRST_CYCLE_EVIDENCE.md +
  COMPLETION_REPORT.md with embedded transcripts and STOP (R6, no re-arm).
- If O-2 has not finished when you ACK, I run the cycle on the honestly-labeled
  completed sub-window (per directive O-2) with the survivorship caveat in the
  evidence file.
- O-3 launches only under its own explicit proceed, as a nohup background job.

---

## GATE 2 RE-CONFIRMATION (2026-07-10 ~12:00 EDT) — first arming budget-halted

Your `proceed GATE 1` + `proceed GATE 2` were executed:
- **O-3 deep strikes backfill**: chained to launch automatically when O-2
  completes (serialized to avoid the universe-manifest write race).
- **Bars deep backfill (2016→2021)**: running now.
- **Proposal universe widened first** (PR #214): 1,246 liquid_priced single
  names resolved from the transcoded lake (cached; `liquid_universe.json`).
- **D-1 armed once** (R6): 3 ephemeral quants spawned zero-seed, researched for
  real (11+9+9 query_lake calls, cemetery/retest consultations, 3/4/7
  memo_submit attempts — e.g. "post-jump drift call debit verticals",
  "inelastic hedging-demand premium condors") — and then **the R4 ceiling
  halted all three at 1.64M counted tokens / 51 calls with zero admissions.**
  The cap worked exactly as designed; no runaway, honest halts recorded.

**Overrun vs estimate: >100% → this re-pause (per §7's >50% rule).**

Root causes, all fixed and merged (PR #215):
1. No prompt caching — the charter-bearing system prompt + tool schemas were
   re-billed every turn. Now `cache_control: ephemeral` on both; cache reads
   charged into the ceiling at their ~10% billed weight.
2. Oversized tool results (60-row samples, 200-entry inventory) — trimmed.
3. memo_submit rejection reasons were not persisted — the tool log now carries
   a redacted result preview, so the next cycle's rejects are auditable.
4. Turns 24→16 + an explicit budget-discipline instruction.

**Revised projection: ~350–700k counted tokens / ~40–70 calls per cycle,
under the UNCHANGED 120-call / 1.5M-token code ceiling.** Estimated spend:
single-digit dollars.

**Ask:** reply `proceed GATE 2` once more to authorize ONE re-arm of the
zero-seed cycle on the fixed stack. Everything else continues autonomously.

---

## GATE 3 — single-name cores/summaries transcode (STAGED 2026-07-10 ~13:05 EDT)

The completed cycle's one admitted hypothesis blocked on `cores.atm_iv_30d`
absent for single names. Full plan: `GATE3_CORES_SUMMARIES_PLAN.md` (this
directory). Staged amendment:
`decisions/_staging/LOCK-048_amendment_001_DRAFT_cores_summaries_universe.md`.

**Recon headline (machine-verified):** the S3 lake has NO cores/summaries
partitions for ANY ticker — the legacy 23-ETF REST-built partitions died with
the old bucket (`NoSuchBucket`) and were never migrated; only strikes was
rebuilt (O-2). Recovery ground truth survives locally (23-ETF raw REST cache
2021-12→2026-05-22 + SPY lake-shaped partitions pinning the 7-column
projection; mapping verified: lake atm_iv_30d 11.72 == raw iv30d 11.72).

**REVISED per operator rulings (2026-07-10 ~13:20 EDT):** research loops use
`s3://optionsrr-703-research-569016464204` only; NO Massive/ORATS/UW API
calls outside the future paper/live phase (no ORATS/UW live API
subscriptions exist today — the ORATS 403 is expected state, not a repair
item). Sole ingress = operator-mirrored ORATS bulk daily files under
`orats/` (smv_strikes pattern). Inscribed as amendment Decision A5.

**Budget (mirror-file transcode, O-2 pattern):**
- C-1 working window 2022-01→current (cores+summaries, full market incl. the
  23 ETFs — the ETF restore is subsumed): ~2.3k mirror GETs (~10–45 GB down;
  day-file size pinned at C-0), ~1.28M S3 PUTs (≈$6.4), 5–15 GB storage, few
  hours, resumable. Proposed ceilings: 2M S3 requests / 100 GB.
- C-2 deep window 2007→2021: chained, forbid-window guarded (O-3 pattern);
  ~7.5k GETs, ~4M PUTs (≈$20) — runs when its files are mirrored.
- C-3/C-4: inventory cache rebuild + data_coverage.yaml + dry eligibility
  probe for CAMP-54e484f5a8b54505 (NO cycle re-arm — R6 firewall).

**Operator items:**
1. **Mirror the ORATS daily cores/summaries bulk files** into `orats/` on
   the research bucket (same pipeline as smv_strikes). One sample day
   unblocks C-0's schema-contract pinning; 2022→current unblocks C-1.
2. Review + hand-commit the staged amendment (lock_manifest.txt append) —
   it inscribes the ingress doctrine (A5) plus the writer carve-out.
3. Reply **`proceed GATE 3`** to execute C-0→C-4 under the ceilings above.

Until then: nothing executes; the loop stays disarmed.

---

## GATE 4 — standing research loop, promotion HELD (STAGED 2026-07-10 ~13:35 EDT)

Operator ruling: *"I want the research loop working while not submitting to
paper trading for now."*

**Code shipped (PR #216):** promotion to `current_paper` is now HELD by
default — the loop researches, gates, Boards, and writes A1 reports, but
`scripts/promote.py` is never loaded or called unless the operator sets
`RESEARCH_PAPER_PROMOTION=1`. Would-be promotions are durably recorded at
`optionsr_logs/research/held_promotions/<key>.json` for review/replay.
`current_live` was already unreachable (fail-closed allowlist).

**Standing-loop mechanics (already exist, ship-disabled):**
`touch optionsr_logs/research/ENABLED` arms the scheduler entry;
`optionsr_logs/research/KILL` halts immediately; per-cycle ceilings stand
(120 calls / 1.5M weighted tokens; measured cycle today: 42 calls / 786k).
Windows are env-tunable; defaults sit inside the now-complete 2022→2026
strikes coverage.

**Cost at cadence:** ~$4–8/cycle LLM → daily ≈ $150–250/mo.

**Ask:** reply `proceed GATE 4` with a cadence (e.g. "daily") to arm the
standing loop under the held-promotion posture. Until then the loop stays
disarmed.

## O-3 finding (FYI, no proceed needed): SMV vintage header 2007→2011+

O-3 launched automatically at 13:12 after O-2 completed (55/55 months).
Every day so far (2007-01-03 → 2011-01-25+, 1,024 days) FAILS the O-0 header
pin: vintage files carry 37 columns vs the pinned 39. The transcoder is
behaving exactly as designed — refuse-to-coerce, record in
sidecar.days_failed, continue — and failed days heal on resume once a fix
lands. Proposed fix unit **O-3b**: a versioned vintage-header pin
(SMV_HEADER_V1, 37 cols → same lake schema, absent fields null) as a small
PR + O-0 contract addendum; then bounce the O-3 python (its supervisor
restarts it) and the sidecars retry all failed days. Note: each vintage day
still costs its download before failing (~$0.09/GB egress) — pausing O-3
until O-3b lands saves roughly $10 max; operator's call, either is safe.

---

## GATE 3 v3 REVISION (2026-07-10 ~13:50 EDT) — strikes-derived IV surface

Operator: summaries daily is live-API-only in our entitlement; no mirror will
exist; make do with what we have. (The operator notes they drafted an
amendment on this that did not reflect on disk — nothing landed in
decisions/, _staging/, or git; the staged draft now inscribes the ruling
verbatim as A1.3.)

**New shape:** derive `iv_surface` (atm_iv_30d/60d/90d, skew_30d,
term_slope_30_90, iv_pctile_1y — decimals) from the strikes lake we already
completed today, running against the LOCAL 55 GB mirror: zero S3 GETs, zero
vendor traffic, ~640k publish PUTs (≈$3.2). Validated against the frozen
23-ETF vendor caches with published agreement stats. cores/summaries stay
frozen; provenance-honest new dataset name. Full detail:
GATE3_CORES_SUMMARIES_PLAN.md §v3.

**Ask:** hand-commit the v3 staged amendment, then `proceed GATE 3`.
Nothing external is needed — no mirror, no token, no vendor anything.
