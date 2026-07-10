# Claude Code — OptionsRR: RESEARCH SIDE COMPLETE (successor directive to CLAUDE_CODE_FINAL_BUILD.md)

**Status: APPROVED — operator, 2026-07-10 (in-session; execution begins in a
fresh session).** This is the BINDING directive for the next build session(s).
v1 drafted 2026-07-10 ~14:20 EDT; **v2 folds in a 4-expert adversarial
red-team** (24 findings — 2 BLOCKER, 10 HIGH; full list with file:line
evidence in `optionsr_logs/build_2026_07_10/plan_redteam_findings.json`);
v2.1 clarifies the bars raw-vs-derived layers after operator review.
**Repo:** `/Users/charleslyding/Documents/Projects/optionsrr` · runs locally on the operator's Mac.

## MISSION

Finish the research side, end to end, exactly as the operator stated:

> Quants run as a standing loop, generate their own hypotheses autonomously,
> test and verify with AFML backtests over the full universe. When the Board
> approves, a complete memo surfaces for the OPERATOR to approve or not. On
> operator approval the strategy is sent to paper trading (and only after
> passing paper, to live — behind LOCK-029, out of scope here).

**Data doctrine (BINDING, operator-ruled 2026-07-10):** ALL research data
comes from `s3://optionsrr-703-research-569016464204` (or its local mirrors).
**No API calls and no vendor-S3 calls to Massive, ORATS, or UW during the
research phase.** Vendor APIs exist only in the future paper/live phase.

**Universe (BINDING, operator-ruled):** the research universe is the
**8,008 chain-bearing tickers of the strikes lake** (predicate-derived per
LOCK-048 D2: ≥1 transcoded strikes partition per the coverage manifest; grows
automatically as the deep transcode and mirror top-ups land). `liquid_priced`
(Charter §6.1) remains the per-cycle tradability filter INSIDE that universe.
The 24,387-ticker bars lake is the equity-bars substrate (settlement closes,
dollar-volume, primaries), NOT the universe. **All 22/23-ETF-era framing is
dead** — no roster, fallback, doc, or memo may quote it as a universe.

**Data quality (BINDING, operator-ruled):** the bucket's data must be
**audited to institutional grade for AFML** before the standing loop runs at
cadence — Phase P1.5; the audit PASS is a GATE 4 prerequisite.

**Verified starting state (2026-07-10, machine-proofed in
`optionsr_logs/build_2026_07_10/`):** FINAL_BUILD DONE LINE 6/6. Quant Army
(N=3 ephemeral, six tools, budgets, redaction) live; four-metric AFML gate
binding (`lib/afml/gates.py`, LOCK-027); Fable-5 Board; A1 generator; strikes
lake 2022-01→2026-06 complete (8,008 tickers); bars: the RAW vendor mirror on
the bucket is complete and gap-free 2016-07-05→2026-07-02 (verified vs the
NYSE calendar), while the DERIVED by-ticker table (24,387 tickers) has an
unfinished conversion for 2020 (stopped mid-pass at ticker FE per the
operator's no-vendor-S3 order) and 2021 (pass not started) — P1.1 finishes
both from the bucket's own mirror, nothing re-downloaded; promotion HELD by
default (PR #216, pending merge); one zero-seed cycle ran end-to-end, disposed
honestly BLOCKED-ON-DATA. Bucket surveyed (`BUCKET_STUDY.md`): mirrors
gap-free in range with provenance manifests; strikes mirror edge 2026-06-24.

## HARD RAILS (BINDING; red-team-hardened)

- **R1 — No self-certified done.** Every DONE-LINE item embeds literal machine
  output in the phase evidence file. Prose assertion = fail.
- **R2 — Grep re-anchor before every edit.**
- **R3 — Immutable atomic lake writes**, sidecar-only resume, byte-stability
  for VENDOR-sourced partitions. **Derived datasets (iv_surface) are
  versioned-derived data**: re-derivation is allowed ONLY as an explicit
  manifest version bump (never a silent overwrite) — see P1.3.
- **R4 — Code-enforced budgets.** Per-cycle LLM ceiling (120 calls / 1.5M
  weighted tokens) + per-job S3 ceilings + a **durable monthly LLM ledger**
  (persisted per-turn, not per-cycle-end, so crashed/halted cycles still
  count — the dominant historical failure mode). Overrun HALTs; >50% overrun
  vs estimate re-pauses for operator re-confirmation.
- **R5 — Per-leg option liquidity gate** on every options fill.
- **R6′ — Promotion is operator-only, code-enforced (not env-config).** The
  ONLY path to `current_paper` is the operator's squash-merge of a promotion
  PR verified by the P2.1 content-based guard. The PR #216 env re-enable
  (`RESEARCH_PAPER_PROMOTION=1` → in-process direct promote) is REMOVED when
  the bridge lands — after P2.1 there is no code path from the loop to a
  registry write under any env setting.
- **R7 — Secret redaction** on all artifacts.
- **R8 — No vendor endpoints on the research path.** No module or config
  reachable from the research loop may reference api.orats.io,
  files.massive.com, api.massive.com, or any UW host. Grep/import-linter
  proof in the DONE LINE.
- **R9 (NEW) — Event-time hygiene for EOD-derived signals.** Any spec whose
  trigger derives from an EOD-published dataset (iv_surface, and lake-EOD
  columns generally) enters at **t+1** (next trading day's chain/bars), never
  t+0 same-close fills. The t+0→t+1 rule lives in the campaign runner as
  code, and the entry-basis is stated in every A1.
- **R10 (NEW) — Embargo between discovery and OOS.** The window derivation
  enforces `OOS_start − discovery_end ≥ max label horizon` (max
  `target_dte_high` + management hold any generated spec can carry), and
  `coverage_end − OOS_end ≥ the same horizon`, as code-checked inequalities —
  not conventions.
- **R11 (NEW) — One cycle at a time.** A cycle lockfile (flock) makes
  concurrent ticks impossible (launchd-only scheduling — cron is forbidden);
  manual runs respect the same lock. KILL is honored INSIDE the quant-army
  turn loop (checked per LLM turn), not just at pipeline checkpoints.

## GATES (operator hard stops; ACK format: `proceed GATE N`)

- **GATE 3 — iv_surface + amendments ratification.** Hand-commit BOTH staged
  drafts: (a) `LOCK-048_amendment_001` (ingress doctrine + universe +
  iv_surface authorization) and (b) **`LOCK-030_amendment_001`** (the
  supersession of LOCK-030 D2 autonomous paper self-promotion by the operator
  squash-merge flow — staged in P2.1; it amends its own parent lock, keeping
  the supersession trail intact). Then `proceed GATE 3`.
- **GATE 4 — standing loop arming.** `proceed GATE 4 <cadence>` (recommend
  `daily`). **Prerequisites, in order: P1.5 audit PASS + P3.3 monthly rail
  MERGED + P2.1 bridge MERGED + branch protection ENABLED.** Per-cycle
  ceiling stands; monthly ceiling default $300-equivalent, durable ledger.
- **GATE 5 — first real promotion.** The gate IS your squash-merge of the
  first auto-generated promotion PR **through the GitHub web UI** — the
  web-flow GPG signature on the squash commit is the machine-verifiable
  operator-action artifact (`git log --show-signature`). Its merge is the
  "research side DONE" certificate.

**Operator standing dependencies (explicit, not buried):**
1. **Mirror top-up cadence:** the strikes mirror ends 2026-06-24 and only
   advances when YOU re-mirror from your ORATS bulk share (R8 forbids the
   loop doing it). Recommended: weekly or monthly top-up. The loop detects
   coverage staleness and, when no new OOS data has arrived since the last
   cycle, SKIPS the tick (no-new-data guard) rather than re-mining a frozen
   window and inflating trial multiplicity.
2. **Re-mirror the 80 truncated 2022–2026 strike-day zips** (list in
   `BUCKET_STUDY.md` §3; three are sub-1KB). Until then the working window
   has 80 documented holes that propagate into iv_surface — inventoried by
   the P1.5 audit, healed automatically on transcode resume after re-mirror.
3. PR #216 merge (P0.2), amendment hand-commits (GATE 3), branch-protection
   enablement click-through (P2.1 provides the exact settings).

---

## PHASE P0 — Foundations (same-day)

- **P0.1** Commit the operator directives durably: `CLAUDE_CODE_FINAL_BUILD.md`
  (currently untracked — why past amendments never "reflected"), this file,
  `BUCKET_STUDY.md`, and `plan_redteam_findings.json`.
- **P0.2** Operator merges **PR #216** (promotion hold; checks green).
  Interim state until P2.1: hold is env-based — acceptable ONLY because P2.1
  removes the env path entirely (R6′).
- **P0.3** Operator hand-commits the LOCK-048 amendment (with GATE 3).
- **P0.4 — ETF-remnant retirement (PR):** `orats_lake.py` manifest-failure
  fallback to the 22-ETF floor → fail-LOUD; sweep BOTH fail-soft sites (the
  reader's and `universe.py`'s) + docs/comments quoting the ETF roster as
  current truth. Grep proof in evidence.

## PHASE P1 — Data completeness + institutional audit (bucket-only; ~2 days, mostly background)

- **P1.1 — Bars repoint + resume (PR + job):** source =
  `…/massive/us_stocks_sip/` on OUR bucket (gap-free 2016-07-05→2026-07-02).
  Resume 2020 from ticker FENC, run all 2021, stamp `year=2020/2021/2026.done`.
  Evidence: marker listing + per-year ticker counts.
- **P1.2 — O-3b vintage header (PR + controlled bounce):** pin `SMV_HEADER_V1`
  (37-col, from a real 2007-era file) mapped to the lake schema (absent fields
  null) as an O-0 contract addendum. **Bounce protocol (red-team):** (1) merge
  the PR; (2) `git -C optionsrr-runner checkout $(git rev-parse origin/main)`
  — the O-3 supervisor runs from the RUNNER checkout, which the PR does not
  touch; (3) kill the O-3 python (supervisor restarts on new code; sidecars
  retry all recorded failures). **Single-writer rule:** any truncated-day
  repair run is serialized AFTER O-3 completes (both merge
  `strikes_universe.parquet`); never run two transcoders concurrently.
- **P1.3 — GATE 3 iv_surface (job + small PR), red-team-hardened spec:**
  derive `atm_iv_30d/60d/90d, skew_30d, term_slope_30_90, iv_pctile_1y`
  (decimals) per (ticker, trade_date) from the LOCAL strikes mirror (55 GB,
  zero S3 GETs); publish `historical/{ticker}/iv_surface/…` MonthPartitions +
  coverage manifest `orats/_manifests/iv_surface_universe.parquet`.
  - **Warm-up rule (BLOCKER fix):** `iv_pctile_1y` is NaN until ≥252 trailing
    observations exist for that ticker (also covers new listings). The NaN
    coverage boundary is recorded in `config/data_coverage.yaml` so retest
    lifts can never re-arm onto degenerate percentiles.
  - **Versioned re-derivation (BLOCKER fix):** iv_surface partitions carry a
    derivation-version in their manifest. When the deep window (post-O-3b)
    lands, warm-up-affected months are re-derived as **v2 with a manifest
    version bump** — an explicit, logged event, not a silent overwrite (R3′).
  - **Validation with acceptance criteria (not publish-only):** vs the frozen
    23-ETF vendor caches on overlap: per-column median abs diff and
    correlation thresholds set in C-0 BEFORE the run (fail = stop, not
    caveat). PLUS single-name internal-consistency diagnostics over the wide
    universe (no-arbitrage spot checks, term-structure monotonicity outlier
    rate, interpolation-support counts near ATM) — because ETF agreement
    alone says little about sparse single-name chains.
  - **Consumption basis:** iv_surface-triggered specs enter t+1 (R9).
- **P1.4 — Coverage registry + alias registry (PR):** record
  bars/strikes/iv_surface coverage in `config/data_coverage.yaml`; document
  the liquid_universe as-of policy (as-of discovery end; its residual
  liquidity-momentum bias is a standing A1 known-debt flag). **Alias registry
  (red-team):** `cores.atm_iv_30d ≡ iv_surface.atm_iv_30d` (and the 60/90d
  twins) recorded where cemetery/dedup key on (dataset, column, op), so
  moratoria and dedup survive the vocabulary rename — no cemetery-blind twins.
- **P1.5 — INSTITUTIONAL-GRADE AFML DATA AUDIT (PR + run; GATE 4 prerequisite).**
  Extend `scripts/audit_research_lake.py` into a full audit harness over the
  whole substrate. Output: `optionsr_logs/audits/DATA_AUDIT_703_<date>/` —
  PASS/FAIL per dimension with pre-declared thresholds, an exceptions parquet
  (every violating row/day addressable), and a written data contract.
  Failures become repair items; the audit re-runs after P1.1/P1.2/P1.3; PASS
  gates GATE 4. Dimensions:
  1. **Completeness** — per-dataset row/day coverage vs the NYSE calendar
     (bars: 24,387 × year files; strikes: 8,008 × months reconciled against
     mirror day counts); manifest-vs-actual reconciliation (universe manifest,
     sidecars, `massive-stocks.sha256`); the 80 truncated days inventoried
     with blast radius.
  2. **Integrity/keys** — PK uniqueness per partition (the SPXW-collision
     class); schema/dtype conformance vs pinned contracts; identity cols.
  3. **Point-in-time honesty** — strikes partitions contain exactly that
     day's vendor names (no backfilled tickers); universe-manifest as-of
     correctness; RAW-vs-ADJUSTED separation enforced; corporate actions
     spot-verified against `corpactions/`.
  4. **Value validity** — bid ≤ ask; no negative prices/OI; IV bounds with
     zero-bid-IV rows characterized; greek ranges; `stkPx` vs `spot_px`
     consistency; day-over-day distribution-shift outlier scan.
  5. **Cross-source reconciliation** — ORATS `stkPx` vs Massive raw close per
     (ticker, day): full difference distribution published; settlement basis
     documented (closes the O-5 #4 debt). iv_surface validation appendix.
  6. **AFML fitness** — timestamp/timezone consistency (event-time ordering
     for triple-barrier + CPCV embargo); gap inventory that could silently
     shorten vertical barriers; `liquid_priced` inputs computable
     universe-wide; trial-manifest + cemetery integrity (dedup keys unique,
     moratoria readable, alias registry honored).

## PHASE P2 — Loop completion: stations ⑤/⑥ (~2 days)

- **P2.1 — Operator-approval bridge (PR; the missing station ⑤), full spec:**
  - On a gate-passed, Board-approved survivor: generate branch
    `promo/<strategy_key>` containing ONLY allowlisted paths — the A1, the
    quant memo, the held-promotion record, and `promotion_manifest.yaml`
    (key, artifact URIs + sha256, four metrics, lock_ref, board-votes digest).
    PR body inlines the A1. **A promo-branch CI check enforces the path
    allowlist** (quant_write_scope today skips non-`quant/*` branches — the
    promotion PR must not be able to smuggle changes to promote.py, gates.py,
    or workflows past a squash-merge).
  - **Approval = operator squash-merge via the GitHub web UI** (web-flow
    signature = the operator-identity artifact).
  - **Merged-manifest guard (BLOCKER fix — content-based, not ancestry):**
    `promote.py --from-merged-manifest <key>` fetches origin, reads the
    manifest via `git show origin/main:<manifest-path>`, verifies its sha256
    equals the local manifest being promoted, and requires HEAD == origin/main
    before writing the registry. Ancestry checks are neither necessary nor
    sound under squash-merge. promote.py's `current_paper` slot additionally
    REQUIRES this merged-manifest proof whenever `initiated_by=research_loop`.
  - **Registry-commit flow under branch protection:** the operator runs the
    promote one-liner locally; the registry commit rides its own PR (checks:
    registry_guard) which the operator merges — no protection bypass exists.
  - **Branch protection (deliverable):** enable on `main` — require PRs,
    required status checks (incl. registry_guard), CODEOWNERS review on
    `/models/registry.yaml`. The loop's credential is scoped to non-main refs
    (contents:write on branches + PR create only).
  - **Reject path (red-team):** a promotion PR closed-without-merge is
    detected on the next cycle; the strategy routes to the retest queue with
    the operator's closing comment attached. Both paths get tests.
  - **Env backdoor removal (R6′):** delete the `RESEARCH_PAPER_PROMOTION`
    pass-through; the held-record writer becomes the loop's ONLY terminal.
  - **Governance:** stage `LOCK-030_amendment_001` (D2 supersession — the
    correct parent lock) for the GATE 3 hand-commit.
- **P2.2 — A1 → the full §3.7 "complete memo" (PR):** add universe/book
  identity, the pre-registered plan verbatim, four metrics per window WITH
  Wilson bounds, per-trade summary stats, and known-debt flags (survivorship
  caveat, t+0/t+1 entry basis, liquid-universe as-of bias, data holes) — so
  the promotion PR is the complete decision document the operator asked for.
- **P2.3 — Inventory hardening (PR):** fix the `query_lake` inventory
  serialization bug (quants currently receive `repr(Inventory)[:150]`);
  generalize the SPY-only column sampler to representative-ticker-per-dataset;
  rebuild `column_stats.json`.
- **P2.4 — Watch surface (tiny):** `scripts/research/watch_cycle.sh` tailing
  the cycle transcript + newest scratchpad tool_logs.
- **P2.5 — Window/embargo hardening (PR; R9+R10):** window auto-derivation
  from the coverage manifest with code-checked inequalities (embargo ≥ max
  label horizon between discovery end and OOS start; tail buffer ≥ the same
  past OOS end); t+1 entry shift for EOD-derived triggers; fail-LOUD if the
  coverage manifest is unreadable (never fall back to stale windows).

## PHASE P3 — Standing operation (GATE 4)

- **P3.0 — Ordering rule (red-team):** P3.3 and P3.5 MERGE BEFORE P3.1 arms.
- **P3.1 — Arm at cadence:** launchd plist ONLY (cron forbidden — no
  serialization), wrapped in `caffeinate -i` (no mid-cycle Mac sleep);
  cycle flock (R11); windows via P2.5 derivation; `ENABLED` flag + `KILL`
  file (now honored per-turn inside the quant army); promotion held (R6′);
  **no-new-data guard**: if coverage hasn't advanced since the last cycle's
  as-of, the tick logs SKIPPED and exits (no frozen-window re-mining).
- **P3.2 — Cycle ledger:** every tick appends one row (cid, admits, halts,
  budget, disposition — including SKIPPED/CRASHED ticks) to
  `optionsr_logs/research/CYCLES_LEDGER.md`; artifacts auto-mirror post-cycle.
- **P3.3 — Monthly budget rail (PR; before arming):** durable spend ledger
  (`optionsr_logs/research/llm_spend_ledger.jsonl`) appended per LLM turn
  (crashed cycles count); monthly ceiling check at cycle preflight; breach →
  refuse to arm + operator notice; month boundary = calendar month, ledger
  never resets (rolling sums).
- **P3.4 — Retest re-entry:** with P1.4's coverage + alias registries, parked
  FAIL-PROVISIONAL and blocked-on-data hypotheses re-enter when their
  coverage lands — multiplicity accounted through the LOCK-035 family counts.
- **P3.5 — Crash recovery (PR; before arming):** cycle preflight cleans
  orphan state from a dead prior tick (stale lock with dead pid, staged-but-
  uncommitted prereg entries, orphan `promo/*` branches without PRs), logging
  each cleanup to the ledger.

## PHASE P4 — Exit criterion (GATE 5)

- **P4.1** The loop produces a survivor → bridge opens the promotion PR with
  the complete memo → operator squash-merges (web UI) → operator runs the
  promote one-liner → registry PR merges → `current_paper` updated. OR the
  operator closes the PR with a reason → retest queue with the note.
- **P4.2** Paper EXECUTION (Alpaca runtime L1→L6) and paper→live (LOCK-029)
  are the NEXT directive — out of scope.

---

## DONE LINE (R1: each item needs embedded machine proof in `RESEARCH_COMPLETE_EVIDENCE.md`)

1. **Data:** the 8,008-ticker chain-bearing universe served complete —
   strikes 2007→current (or honestly-caveated subrange with O-3b status);
   bars substrate 24,387 tickers, year markers 2016→2026 ALL present;
   **iv_surface: a partition exists for every (ticker, month) that has a
   strikes partition per the coverage manifest** (the denominator), plus the
   validation table passing its pre-declared thresholds.
2. **AFML data audit PASS:** `optionsr_logs/audits/DATA_AUDIT_703_<date>/`
   with all six dimensions PASS (or operator-accepted waivers), the
   exceptions parquet, and the settlement-basis reconciliation.
3. **R8 proof:** grep/import-linter output showing no research-path
   module/config references any vendor endpoint.
4. **ETF-era retirement:** grep proof no code/doc quotes the 22/23-ETF roster
   as a live universe; both fail-soft sites fail loud.
5. **Standing loop:** ≥3 consecutive unattended ticks at cadence (incl. at
   least one SKIPPED-no-new-data if the mirror is stale), ledger rows
   present, ZERO registry diffs, spend ledger reconciling to the Anthropic
   console within 10%.
6. **Station ⑤ live:** a promotion PR auto-generated with the complete memo
   packet; **GATE 5 = the operator's squash-merge, proven by the web-flow
   signature on the squash commit (`git log --show-signature`)**, followed by
   the merged registry PR. Research side is DONE at that merge — "awaiting
   review" does not count.
7. **Governance:** both amendments ratified (LOCK-048 am-001 + LOCK-030
   am-001); branch protection enabled (API output embedded); rails R1–R11
   enforcement points cited file:line.

## Standing doctrine (unchanged from FINAL_BUILD §1)

Commits `git -c commit.gpgSign=false`, no AI trailers; PYTHONPATH=src + uv;
citations via `grep -Hn`; four-probe negatives; operator-only writes on
`decisions/**`; D55 commit seam; retirement via `git mv` to archive; secrets
from `~/.optionsrr/.env`, never echoed; the ONLY bucket is
`optionsrr-703-research-569016464204`.

## Cost summary (projected)

| Item | One-time | Recurring |
|---|---|---|
| P1.1 bars resume | ~$0 (same-region) | — |
| P1.2 deep strikes | GATE-2-covered (~$10 class) | — |
| P1.3 iv_surface | ~$3–5 PUTs (working) + ~$10–15 (deep re-derive v2) | — |
| P1.5 audit | local compute; trivial S3 LISTs | re-runs free |
| P3 standing loop | — | ~$5/cycle; $300/mo ceiling (durable ledger) |

**Sequence: P0 → P1 (background-parallel) → P2 → GATE 4 → P3 → GATE 5.
Report at each gate with evidence. The research side is DONE when GATE 5's
squash-merge lands.**
