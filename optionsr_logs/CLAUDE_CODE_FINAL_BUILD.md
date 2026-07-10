# Claude Code — OptionsRR: Autonomous Research Loop + ORATS Universe Expansion

**Repo:** `/Users/charleslyding/Documents/Projects/optionsrr` (main HEAD `f498da4`, verified 2026-07-10 ~03:00 EDT)
**Runs on:** operator's Mac (M3 Max), locally, for now.
**Grant:** Full autonomy on IMPLEMENTATION. You own this end-to-end. Commit through your own seam (D55), open PRs, self-review, land them. Stop and ask at the hard gates in §7. **Autonomy is bounded by three hard rails that are NOT waivable:** (1) every DONE-LINE claim carries machine-generated proof, never prose assertion (§8); (2) a code-enforced LLM + S3 budget ceiling (§7 GATE 2); (3) exactly ONE research cycle then stop — never self-re-arm.

## MISSION

Get OptionsRR **generating and testing its own hypotheses autonomously** on a **wide options universe** — quants spawn, each invents a hypothesis with no operator seed, backtests it (including iron condors) across the full optionable roster, runs it through the four-metric gate + Board, writes a memo + A1 report. The operator wants to **watch quants researching**.

**OUT OF SCOPE this pass:** Alpaca + tastytrade wiring, the Runtime Orchestrator (L1→L6), paper execution, promote.py→roster. Ladder rungs already exist; leave them. Stop at: a gate-passed, Board-reviewed, A1-reported hypothesis ready for paper.

You are NOT auditing. Five audits ran. BUILD, FIX, RUN until the DONE LINE (§8).

---

## 0 — Read first (authoritative; trust over this prompt)
1. `docs/master_plan/MASTER_PLAN_v2.md` — §4 (populations), §5 (gate), §13.
2. `docs/master_plan/QuantArmyCharter_v1_1.md` — §2, §3, §4 (5-file charter), §5 (**N=3 ephemeral quants/cycle**), §6 (universe = predicate `liquid_priced`).
3. `optionsr_logs/decisions/LOCK-*.md` — constitution. NEVER edit (D40). Stage new LOCKs under `optionsr_logs/decisions/_staging/`.
4. `optionsr_logs/audit_2026_07_10_fugu/` — strong prior, stale line numbers; verify with `grep -Hn` (S1).

LOCK/Master Plan wins over this prompt. Log contradictions, proceed by doctrine.

---

## 0.5 — HARD RAILS (red-team-mandated; supersede the autonomy grant)
A four-expert red-team audited this prompt. These rails close the defects they found. They are BINDING and override any "keep moving" latitude in §5.
- **R1 — No self-certified done.** Every §8 DONE-LINE item MUST embed literal machine output (a `pytest` tail, `grep -Hn` hits, `git log --oneline`, `sha256sum`, or a real command transcript) in `COMPLETION_REPORT.md`. Prose assertion of completion is FORBIDDEN and counts as failing that item.
- **R2 — Grep re-anchor before every edit.** NEVER trust a line number in this prompt (they are known-stale; sibling audits disagree). Before editing any function, `grep -n "def <name>"` to locate it, read the REAL current body, and diff your replacement against it so you never clobber logic added since the audit.
- **R3 — Immutable, atomic transcode writes.** Parquet cannot be appended in place. Write immutable per-`(ticker, day)` files, OR fully buffer one ticker-month in memory then write ONCE. Publish atomically (write temp key → rename/copy). Track completeness at `(ticker, month, day)` granularity in a sidecar, NOT by file-existence. A crash mid-month must be detectable and repairable on resume.
- **R4 — Budget ceiling (code-enforced).** Before D-1, implement a hard cap on (a) Anthropic calls + tokens per cycle and (b) S3 request count + bytes per transcode run. Exceeding either HALTS and requires operator `proceed` (§7 GATE 2). No unbounded LLM fan-out.
- **R5 — Option-chain liquidity gate.** `liquid_priced` (underlying price/dollar-vol) is NOT sufficient to trade an iron condor. Before any IC backtest fill, require per-strike liquidity at the ACTUAL traded legs (nonzero OI + volume, bid>0, relative bid/ask spread under a stated cap). Names failing this are excluded from IC results, not filled at fantasy prices. This gate is the difference between real edge and an artifact.
- **R6 — One cycle, then stop.** D-1 arms EXACTLY ONE cycle. On completion, write the report and STOP. Do not self-re-arm even if the DONE LINE is green and latitude appears to permit it.
- **R7 — Secret redaction.** Route all worklog entries, PR bodies, memo artifacts, and captured exceptions/tracebacks through a redaction filter that strips anything matching the env-var names/values in `~/.optionsrr/.env`. A failed B-1 API call must not surface an auth header.

---

## 1 — Standing doctrine (BINDING)
- **Commits:** `git -c commit.gpgSign=false commit -m "..."` (`-c` BEFORE subcommand). NO `Co-Authored-By: Claude`. NO `🤖 Generated with Claude Code`.
- **Python:** `~/.local/bin/uv run --no-sync python` (+ `-m pytest`). Never bare `python`. `PYTHONPATH=src`.
- **uv cache:** if you hit `com.apple.provenance`/`Operation not permitted` on `~/.cache/uv`, use `UV_CACHE_DIR=$HOME/.cache/uv-fresh`. (anthropic 0.116.0 already installed — verified.)
- **Bash:** macOS bash 3.2 — NO `declare -A`.
- **Citations:** every claim cites `grep -Hn` file:line (S1). Negative claims → four-probe (K46): `src/`,`scripts/`,`tests/`,`configs+docs/`.
- **Operator-only writes (D40):** never write `optionsr_logs/decisions/**` or root `LOCK-*.md`. Stage drafts.
- **Commit seam (D55):** you are sole commit seam. Operator hand-commits LOCK ratifications only.
- **Retirement:** NEVER `rm`. `git mv → optionsr_logs/archive/<name>_retired_2026-07-10/`. Refactor importers BEFORE moving.
- **ACK case-strict:** `proceed`/`Proceed`/`PROCEED`.
- **Secrets:** `ANTHROPIC_API_KEY` in `~/.optionsrr/.env` (verified). AWS creds: `AWS_PROFILE` + `MASSIVE_S3_ACCESS_KEY`/`MASSIVE_S3_SECRET_KEY` in `~/.optionsrr/.env`. Read from there. NEVER echo/hardcode/commit any secret.
- **Bucket etched in stone:** `optionsrr-703-research-569016464204` — the ONLY bucket (all others deleted). `src/optionsr/lib/buckets.py:11-13`.

---

## 2 — VERIFIED ground truth (checked live 03:00 EDT — audit line numbers are STALE; these are correct)

### 2A — Iron condor sim: ALREADY un-retired, needs 2 edits
The operator already ran `git mv optionsr_logs/archaeology/strategy_005/src_strategy_005_vrp_ic_index/iron_condor_sim.py → src/optionsr/sleeves/A/iron_condor_sim.py`. It's a real 16Δ-wing/30Δ-short engine priced off ORATS `hist-eod-strikes`, settled at expiry against the raw underlying close. Pure numpy/pandas, ZERO internal deps. **Two edits remain in `src/optionsr/agents/research/campaign_runner.py` (1081 lines):**

**Edit 1 — `_default_ic_sim` (~:965-970):** repoint import to the live location:
```python
    def _default_ic_sim(self) -> Callable[..., Any]:  # pragma: no cover - heavy import
        from optionsr.sleeves.A.iron_condor_sim import simulate_iron_condor_pnl
        return simulate_iron_condor_pnl
```

**Edit 2 — `_default_underlying_loader` (~:944-963):** drop the dead S005 loader; use the live raw-bars lake (the survivorship-honest RAW path its own docstring demands — `massive_bars_lake.py:17-18` says "use for an option sim pricing against raw chains"):
```python
    def _default_underlying_loader(
        self,
    ) -> Callable[[str, dt.date], float | None]:  # pragma: no cover
        from optionsr.data.massive_bars_lake import load_raw_bars
        def _loader(ticker: str, on_date: dt.date) -> float | None:
            try:
                panel = load_raw_bars([ticker], start=on_date, end=on_date)
            except Exception:
                return None
            if panel is None or len(panel) == 0 or "close" not in panel.columns:
                return None
            return float(panel["close"].iloc[-1])
        return _loader
```
`load_raw_bars` signature: `load_raw_bars(tickers, *, start: date, end: date, ...) -> (trade_date,ticker) MultiIndex panel with a "close" col`. Add a NON-`pragma:no-cover` smoke test dispatching each of the 7 sims once so this can never silently rot again. **Do NOT touch `sleeves/A/`'s other 6 sims — all live and correct.**

> **R2 APPLIES:** the `~:965-970` / `~:944-963` numbers are STALE. Locate both functions by `grep -n "def _default_ic_sim\|def _default_underlying_loader" src/optionsr/agents/research/campaign_runner.py`, read the real current bodies, and confirm the replacement preserves any logic added since. These blocks are the intended END STATE, not a verified quote of the current source.
>
> **IC realism (red-team, must be specified + logged before O-5 verification passes):** the sim currently has NEVER executed end-to-end (every dispatch raised `ModuleNotFoundError`) — treat its pricing/settlement as UNVALIDATED, not "2 small edits." You MUST state and log, in the sim or its config: (1) **fill model** — entry/exit credit at crossed spread (short bid / long ask) vs. mid; mid overstates a premium-seller's edge, so default to crossed unless doctrine says otherwise. (2) **DTE + expiry-selection rule** and the **exit/management rule** (IC is undefined without a DTE target). (3) **settlement realism** — single-underlying-close settlement ignores American early assignment for equity names and differs from cash-settled index style; document the assumption and its bias. (4) **price-source basis** — entry uses ORATS `stkPx`/`spot_px`, settlement uses Massive raw close; reconcile or log the basis/timestamp mismatch. (5) **R5 option-chain liquidity gate** at the 16Δ/30Δ legs. Absent these, IC results are artifacts.

### 2B — ORATS universe: the 22-ETF cap is a TRANSCODE bottleneck, not a data limit
**Verified bucket reality:** `s3://optionsrr-703-research-569016464204/orats/smv_strikes/{YYYY}/ORATS_SMV_Strikes_YYYYMMDD.zip` — **daily full-market EOD strikes files, 2007→2026 (~4,800 files, ~66 MB zipped / ~220 MB CSV each, ~1 TB uncompressed).** One file = the WHOLE optionable market for that day. Probed 2024-01-02: **5,790 distinct tickers**. CSV header (exact):
```
ticker,cOpra,pOpra,stkPx,expirDate,yte,strike,cVolu,cOi,pVolu,pOi,cBidPx,cValue,cAskPx,pBidPx,pValue,pAskPx,cBidIv,cMidIv,cAskIv,smoothSmvVol,pBidIv,pMidIv,pAskIv,iRate,divRate,residualRateData,delta,gamma,theta,vega,rho,phi,driftlessTheta,extVol,extCTheo,extPTheo,spot_px,trade_date
```
This has everything the iron condor sim needs: bid/ask on both legs (`cBidPx/cAskPx/pBidPx/pAskPx`), `delta` (call-delta; put δ = call δ − 1), `strike`, `expirDate`, `stkPx`/`spot_px`, `smoothSmvVol`.

**The reader already exists and expects a per-ticker/per-month parquet lake** — `src/optionsr/data/orats_lake.py`. Its partition contract (`:9`):
```
{ticker}/{dataset}/yyyy=YYYY/mm=MM/{ticker}_{dataset}_{YYYY-MM}.parquet
```
built by `MonthPartition.s3_key(prefix_base)`/`.local_path()`, read per-month via `iter_months`, rooted at `LAKE_OUT` (`s3://…/historical/`), dataset `strikes`. **The gate that blocks single names:** `orats_lake.py:387-389` raises `NonChainTickerError` unless `ticker in CHAIN_UNIVERSE` (the 22 ETFs at `:105-113`). The doctrine comment `:97-98` ("single names carry dailies only") is **FALSIFIED** by the raw data — every one of the 5,790 names has full chains; they were simply never transcoded into `strikes` partitions.

### 2C — Research loop dead reasons (verified)
1. campaign_runner sim imports (2A) — fixes above.
2. `scripts/research/run_loop_cycle.py:57,493` `_CHARTER_PATH` → retired `docs/zero_dte/EDGE_RESEARCH_CHARTER.md`.
3. No Quant Runner (`quant_runner.py` absent) — generative path is legacy single-agent placeholder.
4. `board.py:1,41` `BOARD_MODEL="claude-opus-4-8"` "three-Opus" — LOCK-040 am-002 = **Fable 5** primary, Opus 4.8 fallback.
5. Memo chain modules exist (`agents/research/memo/{composer,critique,empirics,literature,charts}.py`) but NOT wired into `run_cycle`.
6. `quants/_registry.yaml` still `hermes: authority_class: llm_advisory` — operator ruled **hybrid**.

### 2D — Corrections to the old audit retirement list
NO sleeves were retired (all present: A, A2, A_195, B1, B3, D, H0–H3, I39, I78, M, MR, QB, S_FLOW_meta, _0DTE, _common, _regime). Do NOT retire sleeves — it breaks the live sims. Ladder rungs L3 `agents/broker/risk.py` (477L), L6 `agents/broker/monitor.py`, L1/L2/L4/L5 are BUILT and OUT OF SCOPE.

---

## 3 — Minimal cleanup (research-loop-only)
- **Working-tree triage FIRST:** `PROGRESS.md` modified + 8 untracked files under `optionsr_logs/memos/` + the fugu audit dir + the iron condor `git mv` (already staged). Triage before other PRs.
- **UW-from-research firewall:** `grep -Hn` that nothing on the research path (`campaign_runner`, `run_loop_cycle`, memo chain, gate, quant runner, `query_lake`, `orats_lake`) imports UW (`data/uw.py`, `data/intraday.py`, `signals/S_*`, `pipeline/labels.py`, `indicators/tsp/{flow_panel,dark_pool_levels}`). If clean, add an import-linter rule failing CI on research→UW. If not, refactor the offending research caller off UW.
- Defer all other retirements (swarm/, zero_dte/, disk reclaim, IBKR sweep) — they don't block a cycle.

---

## 4 — BUILD

One PR per unit, tested, self-reviewed (D55), landed through your seam. Order: Phase 0 → B-fixes (unblock backtests) → ORATS transcode (parallel) → Quant Runner → RUN.

### Phase 0 — Governance
- **G-1:** Working-tree triage (§3).
- **G-2 (staged LOCK):** draft next-free `LOCK-0XX` under `_staging/` ratifying (a) **ephemeral N-quant model + hermes authority_class=hybrid** (supersede persistent-registry experiment; update `quants/_registry.yaml` hermes→hybrid in the same PR body); (b) **the ORATS strikes-universe expansion** — replace the 22-ETF `CHAIN_UNIVERSE` with a predicate-derived optionable universe backed by the transcoded `strikes` lake, superseding the `orats_lake.py:97-98` "dailies-only single names" assumption. Surface for operator ratification (§7 GATE 1).

### Phase B — Research loop repair
> **Enforcement (R4/R7 + red-team on the tool sandbox):** the four-tool contract must be TECHNICALLY enforced, not just described — wrap quant I/O in an allowlist harness and add a test proving a 5th tool call or raw network call is refused. `memo.submit` must HARD-REJECT a memo whose hypothesis collides with an unacknowledged `cemetery.search` / `retest_queue.check` hit (dedup is a gate, not a suggestion). Budget ceiling (R4) is wired here.
- **B-1:** Verify `anthropic` imports + a live 1-token call from the loop's client using `~/.optionsrr/.env`.
- **B-2:** Apply the two campaign_runner edits (2A) + the 7-sim smoke test. Confirm all 7 structures dispatch without `ModuleNotFoundError`.
- **B-3:** Build Charter §4 five-file charter system: `docs/charters/EDGE_CHARTER_SHARED.md` + `EDGE_CHARTER_H1_2_4day.md` + `H2_weekly.md` + `H3_position.md`; rename existing 0DTE charter → `EDGE_CHARTER_H0_0DTE.md`. Repoint `run_loop_cycle.py:57,493`.
- **B-4:** Build the **Quant Runner** (`src/optionsr/agents/research/quant_runner.py`): spawns N=3 fresh ephemeral quants/cycle (Charter §5.1), round-robin active books (H1/H2/H3; H0 data-blocked), concurrency cap (§5.2), loads shared+book charter + cemetery + retest snapshot + the four tool handles into each quant, runs parallel (no cross-talk), routes each memo to `memo.submit`. Ephemeral identity = spawn stamp (timestamp + charter/tool versions + scratchpad URI, §3.4); authority_class=hybrid. REPLACES the legacy single-Hypothesis-Agent M3 path.
- **B-5:** Confirm the four tool contracts (Charter §3.1) are a quant's ONLY I/O: `query_lake`, `compute`, `cite`, `cemetery.search`, `retest_queue.check`, `memo.submit`. `query_lake` = sole read facade over the canonical bucket (Massive bars + the new ORATS strikes lake).
- **B-6:** Wire the memo chain (`composer→empirics→critique→charts→final`) INTO the quant arc before the gate.
- **B-7:** Board Fable 5 correction (`board.py:1,41` + any `run_loop_cycle.py` refs): primary Fable 5, fallback Opus 4.8 (LOCK-040 am-002).
- **B-8:** Real A1 generator at `src/optionsr/agents/reporting/a1_pre_paper.py` (LOCK-029 am-1 §A9 path — NOT `broker/reporting.py`). Include memo id, artifact hashes, gate result, Board vote, ready-for-paper marker. Wire the cycle's report call to it. (A2/B1/B2 later.)

### Phase O — ORATS strikes transcode (parallel with B; Option A, staged)
- **O-0 (schema contract FIRST — do before O-1 code):** pin a literal CSV→parquet mapping table: each of the 2B header columns → its target parquet column + dtype. Parse `expirDate` and `trade_date` with an EXPLICIT `%m/%d/%Y` format (they are M/D/YYYY strings — a silent-failure risk). Decide call/put delta handling (single `delta` = call delta; derive put δ = call δ − 1) and record it. Confirm the resulting `strikes` schema's key dtypes are join-compatible with the existing `cores`/`dailies` datasets. `strikes` IV is already DECIMAL per `orats_lake.py:26-27,37` — do NOT divide. Add a schema-drift guard (fail loudly if a yearly file's header deviates). Verify the whole map against `orats_lake.load_chain` before writing any O-1 code.
- **O-1:** Build the transcode job under `src/optionsr/ingest/orats/` (package exists) + a driver `scripts/ingest/transcode_orats_strikes.py`. For each daily zip in `orats/smv_strikes/{YYYY}/`: stream-download, unzip, read CSV, **group by ticker**, and write `strikes` parquet at EXACTLY the reader's path `{ticker}/strikes/yyyy=YYYY/mm=MM/{ticker}_strikes_{YYYY-MM}.parquet` under `LAKE_OUT` (`s3://…/historical/`). Keep `trade_date`, `ticker` identity cols — `_validate_integrity` requires them.
  > **R3 APPLIES — write mechanics (the naive plan corrupts the lake):** parquet has NO in-place append; a GET-modify-PUT per day duplicates rows on re-run and truncates on interruption. Use ONE of: (a) immutable per-`(ticker, day)` files under the month prefix, later compacted; or (b) a monthly pass that buffers each ticker's full month in memory and writes the month partition ONCE. Publish atomically (write to a temp key, then rename/copy to the final key) so `query_lake` never sees a half-written file. Track completeness in a sidecar at `(ticker, month, day)` granularity — file-existence is NOT a valid resume signal (a crash mid-month leaves a silently short month that file-exists skip would never repair). A 220 MB CSV is ~1–2 GB as a pandas frame; if you chunk the read, you MUST accumulate-then-flush per ticker (chunk boundaries split ticker groups) — do not write per-chunk. Prefer a local staging dir then `aws s3 sync` over millions of tiny direct PUTs (see R4 request-count ceiling).
- **O-1.5 (early smoke slice — unblocks IC verification without waiting for O-2):** the MOMENT O-1 can produce output, transcode a SINGLE ticker for a SINGLE month (e.g. SPY 2024-01) and run O-5's IC verification against it. This proves the read path + sim end-to-end in minutes, so the first cycle is never blocked on the multi-hour full transcode. Report this slice as its own checkpoint.
- **O-2 (staged, run after O-1.5 passes):** transcode **2022-01 → 2026-current** (recent liquid window) so quants can backtest thousands of live names. This is the working universe for cycle #1. **This is the long-pole job (~1,000+ daily files, hours). It is the critical path to the DONE LINE — NOT a background "parallel" afterthought.** If it is not finished by end of session: background it, report HONEST partial status (which months are complete per the R3 sidecar), and either run the first cycle on the completed sub-window or stop and report — NEVER fake completion and NEVER silently stall.
- **O-3 (background):** transcode **2007 → 2021** as a resumable backfill (launchd or a nohup background job on the Mac). Do NOT block the loop on it. **Runtime guard (R3):** the backfill process MUST refuse to write any partition whose date falls in O-2's range, so a misconfigured restart can never collide with the working window a live cycle is reading.
- **O-4:** Widen the universe. Replace the hardcoded 22-ETF `CHAIN_UNIVERSE` (`orats_lake.py:105-113`) with a **predicate-derived optionable set**: a ticker is chain-bearing iff it has ≥1 transcoded `strikes` partition AND passes `liquid_priced` (Charter §6.1: close≥$10 + 20d mean dollar-vol≥$10M). Implement as a manifest the ingest writes (e.g. `orats/_manifests/strikes_universe.parquet` listing tickers × month-coverage) that `orats_lake` reads to decide chain membership, so `NonChainTickerError` fires only for genuinely-absent chains. Keep the error for tickers with no strikes partition. Update the `:97-98` docstring to the new truth.
- **O-5:** Reconcile the iron condor sim's chain-loader call to read from `orats_lake.load_chain` (the transcoded lake), not any archived S005 `chain_loader`. Verify the sim's strike-selection (16Δ/30Δ) + entry-credit math run against a transcoded partition for a real ticker/date.

### Phase D — RUN IT
- **D-1:** After the O-2 working window (or O-1.5 slice, honestly labeled) is complete + B-1…B-8 green: arm EXACTLY ONE zero-seed M3 cycle on the Mac (R6 — no self-re-arm). Quant Runner spawns N=3 quants → each generates a hypothesis with NO operator seed → memo chain → campaign backtest across the wide optionable universe (equity sims on Massive bars + iron condors on the transcoded strikes lake) → four-metric gate → Fable 5 Board → A1 written. Zero operator typing beyond arming.
- **D-2:** Capture memos, gate verdicts, Board votes, A1(s). Show quants researching.
- **D-3:** Write `optionsr_logs/build_2026_07_10/FIRST_CYCLE_EVIDENCE.md` (paths + hashes + SHAs).

---

## 5 — Already-ruled (do not re-ask)
- Quant model = ephemeral N=3/cycle; hermes authority_class=hybrid.
- ORATS: **Option A staged** — transcode to per-ticker/per-month `strikes` parquet lake; 2022→2026 first, 2007→2021 background. Universe = predicate-derived optionable set (not a hardcoded list, not a raw 24k). ~5,790 optionable names exist; `liquid_priced` filters to the tradeable subset.
- Iron condor un-retired (git mv done); apply the 2 campaign_runner edits.
- Broker wiring, orchestrator, paper execution = OUT OF SCOPE.
- Runs locally on the Mac.
- Minimal cleanup only (§3).

Ambiguities not ruled here: smallest reversible doctrine-aligned choice, log it, keep moving. Don't stall except at §7.

---

## 6 — How you work
- Append-only worklog `optionsr_logs/build_2026_07_10/WORKLOG.md`: every PR, fix, decision, LOCK draft, transcode-progress checkpoint, with file:line evidence + SHAs.
- One PR per unit; adversarial self-review; run relevant tests + import-linter on each.
- Land Phase 0 → B-2 (unblocks backtests) → start O-1/O-2 in parallel with the rest of B → B-4 Quant Runner → D.
- The transcode is long-running: checkpoint progress, make it resumable, never hold >1 day's CSV in memory. Report O-2 completion (the gate to D).
- Verify before you claim done. Every "done" carries evidence.

---

## 7 — Hard stops (operator action) — everything else you decide
**GATE 1 — LOCK ratification (D40/D55):** the staged LOCK (N-quant + hermes=hybrid + ORATS universe expansion). Operator hand-commits.
**GATE 2 — budget ceiling (code-enforced, red-team-mandated):** covers BOTH (a) the ORATS backfill S3 cost — estimated egress + storage + **request count** (naive day-major writes = tens of millions of PUTs; report the count, not just bytes) — AND (b) **Anthropic LLM spend** for the autonomous loop: post the projected calls + tokens per cycle (N=3 quants × memo chain × Board) before D-1. O-3 (2007→2021, ~1 TB) requires an explicit `proceed`. O-2 (working window) may run without the S3 gate but is STILL subject to the code-enforced request/byte ceiling. Any actual overrun beyond an estimate by >50% re-pauses for re-confirmation.

**ACK format:** each `proceed` must name the gate it answers (e.g. `proceed GATE 2`).

At each gate: what's done, evidence, exactly what's needed, what you'll do next. Nothing here touches live money; no live-order path in scope.

---

## 8 — DONE LINE (R1: each item requires EMBEDDED MACHINE PROOF in COMPLETION_REPORT.md — prose assertion = fail)
> For every item below, paste the literal command + its real output (test tail, `grep -Hn` lines, `git log --oneline`, `sha256sum`). An item with no reproducible transcript is NOT done. The operator will spot-check at least one live.
1. `anthropic` imports + live call from the loop.
2. All 7 campaign_runner sims dispatch without `ModuleNotFoundError`; smoke test guards them; **iron condors backtest against the transcoded strikes lake for a real single-name ticker.**
3. Charter path resolves to the live 5-file system; `run_loop_cycle` no longer references `docs/zero_dte`.
4. ORATS 2022→2026 transcoded to per-ticker `strikes` partitions; `CHAIN_UNIVERSE` replaced by the predicate-derived optionable universe (hundreds→thousands of names, `liquid_priced`-filtered); `NonChainTickerError` fires only for genuinely-absent chains.
5. Quant Runner spawns N=3 ephemeral quants/cycle; memo chain runs; Fable 5 Board reviews.
6. **ONE zero-seed autonomous cycle completes on the Mac** across the wide universe → backtest → gate → Board → A1 — captured in `FIRST_CYCLE_EVIDENCE.md`. Operator can watch quants researching.

When all six hold — each with embedded machine proof (R1) — write `optionsr_logs/build_2026_07_10/COMPLETION_REPORT.md` and STOP (R6, no self-re-arm).

> **Note carried from the red-team (operator-accepted risk, not a blocker):** (1) single-model Board reviewing single-model quants shares blind spots — documented, accepted for this pass. (2) Transcoding 2022→2026 first reintroduces universe survivorship bias (only currently-optionable names); the O-3 deep backfill is what restores delisted names — state this caveat in FIRST_CYCLE_EVIDENCE.md so early results aren't over-trusted.

**Begin: §0 read → G-1 → B-2 → (O-1/O-2 ‖ rest of B) → B-4 → D-1. Report at each gate and at completion. Full autonomy otherwise. Get the quants researching a wide options universe.**
