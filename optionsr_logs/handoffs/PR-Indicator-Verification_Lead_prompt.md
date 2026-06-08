# [SUPERSEDED 2026-06-03] — operator directive: "start completely fresh with these indicators."
# Use `PR-Indicator-Fresh-Rebuild_Lead_prompt.md` instead. Do NOT execute this file.

# PR-Indicator-Verification — Lead Prompt (ground-truth reconciliation of the 9 indicators)

**Branch:** `feat/indicator-verification`
**Run AFTER `PR-Data-Split-Adjustment` merges** (empirical comparisons must use the adjusted loader; synthetic golden-vector tests are independent).
**Goal:** The 9 Python indicators (73 sub-parts) were ported from OptionsR and never verified against their originals; the catalog docs were written FROM the ports (circular). The operator has now uploaded the **original ThinkScript sources** — `docs/indicators/originals/ORIGINALS_thinkscript.md` (12 scripts, verbatim, READ-ONLY) — plus thinkorswim screenshots with live computed values. Reconcile **original ↔ catalog ↔ Python port** for every indicator, fix or rebuild what diverges, and hard-test the whole layer for look-ahead. This is instrument verification, not research: no new thesis, no relitigating closed families, no advancement claims.

---

## Ground truth available

1. **Originals file:** 12 scripts — Squeeze Ultra, Ready Aim Fire, Quant Pivots, Momentum Continuation, Momentum Reversal, 10x Bar, HOLB LOHB V2, Sam Cloud, True Momentum, Swing Levels, True Momentum Score, HiLo Elite. Treat the script blocks as immutable ground truth.
2. **Chart-configured inputs (from operator screenshots, daily charts):** `Ready_Aim_Fire_Pro (28, 1.2)`, `SwingLevels (100, 100)`, SqueezeUltra/HiLoElite/TrueMomentum at defaults. **DAILY aggregation branches are canonical** for this repo (Squeeze Length=21; HiLoElite daily block: P1=99, P2=3, P3=3, EXPONENTIAL, the daily OB/OS table; TrueMomentum daily: higherTimeFrame=WEEK, L1=21, L2=21).
3. **TOS golden vectors (screen readouts, daily, 2026-06-03 close, ~5Y history):**
   | Ticker | TrueMomentum / its EMA | HiLoElite SlowD | SqueezeUltra hist | RAF Major (f3) | SwingLevels H/L |
   |---|---|---|---|---|---|
   | NVDA | 61.5808 / 58.5372 | 74.523 | 80.4635 | — | 212.19 / 86.62 |
   | INTC | 72.7191 / 72.4748 | 78.2783 | −0.419585 | −0.348167 | 27.55 / 17.67 |
   | TSLA | — | — | — | ≈0.5185 | — |
   | PLTR | — | — | — | ≈0.5958 | — |
   These were computed on Schwab's feed; our cache is Massive — use a feed-difference tolerance (suggest rel ≤ 0.5–1% or small abs for oscillators) and match the ~5Y warmup window so recursive series (Fisher f3, EMAs, P1=99 stochastic) have comparable state. NVDA/INTC/TSLA/PLTR daily bars may need a small ad-hoc pull or any available source for JUST this comparison — they are not in the 23-ETF universe; if infeasible, run the golden-vector check on the 23 ETFs against a TOS screenshot the operator can provide on request, and rely otherwise on synthetic hand-computed vectors.

## Tasks (in order)

0. **Mapping table.** Authoritatively map the 12 originals ↔ the repo's indicators / 73 sub-parts (read `src/optionsr/indicators/` + `docs/indicators/catalog.md`). Flag both directions: repo indicators with NO original (KNOWN: `ema_fib_stack`'s original is the **"StackedEMAs"** TOS study — source NOT yet provided, operator asked; DISP is ORATS-based, no TOS original expected) and originals with no port (likely merged — e.g., Momentum Continuation/Reversal/HOLB/10x may live inside one module).
   **`B3Ensemble` is EXCLUDED by operator directive (2026-06-03: "we should forget about b3").** Do NOT map, verify, or rebuild it. Mark it `EXCLUDED-BY-OPERATOR` in the verdict table, quarantine it from every future feature set (no new consumer may import/use it), and record the exclusion in the decision record so it is not a silent roster change. Its code/tests stay in place for now (removal, if desired, is a separate cleanup PR). Do not count it toward verification coverage.
1. **TOS built-in semantics.** The riskiest porting surface. Document + implement-faithfully: `StochasticFull` (FullK with EXPONENTIAL slowing, FullD), `TTM_Squeeze().Histogram` (John Carter: Inertia/linear-regression of close minus midline of Donchian-mid and EMA), `TEMA`, Wilder `ATR`/`DMI`/`ADX`, `ATRTrailingStop` (modified trail, factor 3.1), Fisher recursion (`f3`), `rec`/`CompoundValue` state semantics, `GetValue` offset, `crosses above/below`. Each gets a synthetic hand-computed unit test.
2. **Per-indicator reconciliation.** For each mapped pair: extract exact formulas from the original (daily branch), diff against the port line-by-line, derive synthetic golden vectors (short hand-computable series exercising each sub-part), plus the TOS screen-value cross-checks above. Verdict per indicator: **MATCHES / FIXED (diff listed) / REBUILT / LOOK-AHEAD-QUARANTINED / NO-GROUND-TRUTH (catalog-only, flagged) / EXCLUDED-BY-OPERATOR (B3Ensemble)**.
3. **Mechanical look-ahead suite (the critical deliverable).** A single parametrized test that runs EVERY one of the 73 sub-parts through **truncation-invariance**: value at bar t computed on data[0..t] must equal value at t computed on the full series. This catches centered windows, full-sample normalizations (e.g., z-scores using full-sample mean/std), and forward indexing. Two KNOWN hazards to adjudicate explicitly:
   - **Swing Levels** uses forward references (`[-lookForward]`) BY DESIGN — a faithful port is a 100-bar look-ahead. If the port replicates it, QUARANTINE it from every feature set and provide a causal variant (prior *confirmed* swing = shifted by lookForward bars), documenting the change.
   - **True Momentum family + any HTF usage**: `close(period=WEEK)` on daily bars must use only the running partial week or the PRIOR completed week — using the completed current week's close on days inside that week is look-ahead. Verify the port's HTF alignment explicitly.
4. **FIRE asymmetry diagnosis.** Reconcile the repo's `ready_aim_fire` state==±3 semantics against the original's alert condition (`MajorBuy` Fisher turn-up with `SC>1` AND `Major ≤ −1.2`): explain the observed 36 FIRE_LONG vs 439 FIRE_SHORT (2021–2026, 23 ETFs) — port bug vs faithful-but-asymmetric original. Document the verdict.
5. **Fix/rebuild + record.** Apply fixes with tests; update `docs/indicators/catalog.md` to the verified reality (note: catalog is docs, not LOCK-pinned — verify before editing anything pinned in `lock_manifest.txt`; re-pin only if a pinned file must change, with the proper process). Write `optionsr_logs/decisions/INDICATOR_VERIFICATION_2026-06-XX.md` + `docs/indicators/VERIFICATION_REPORT.md` with the per-indicator verdict table, all divergences found, look-ahead findings, and the FIRE verdict. If look-ahead is found in features used by Strategy-006's H1 (e.g., B3 z-scores), state the implication for the recorded AUC 0.656 honestly — do not re-run campaigns in this PR; flag for the operator.

## Hard constraints
- Originals file is read-only ground truth. Daily branches canonical. No tuning, no thesis work, no new event studies.
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only.
- `tests/indicators/` must end green (fixing carried-over tests that encoded wrong behavior is expected — document each).
- If a fix changes any indicator's output materially, do NOT silently regenerate downstream artifacts; list affected downstream results in the decision record for the operator.

## Done means
Branch pushed, PR vs `main`, 9/9 CI green, mapping table + built-in semantics tests + per-indicator verdicts + truncation-invariance suite passing (or quarantines documented) + FIRE verdict + decision record + REPORT, `PROGRESS.md`/`MASTER_LOG.md` updated, awaiting operator merge. **The verdict table — which of the 9 are trustworthy — is the deliverable**, and it is the foundation for the operator's fresh thesis work.

---
*Origin: operator directive 2026-06-03 ("start fresh with the 9 indicators... make sure data is not corrupt or broken") + Cowork data scan (splits found, separate PR) + operator upload of original ThinkScript sources and TOS screenshots.*
