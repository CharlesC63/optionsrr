# PR-Indicator-Fresh-Rebuild — Lead Prompt (clean-room indicator layer from the operator's originals)

**Branch:** `feat/indicator-fresh-rebuild`
**Supersedes** `PR-Indicator-Verification_Lead_prompt.md` (operator directive 2026-06-03: *"start completely fresh with these indicators"*). Do **not** verify/patch the OptionsR-carried ports — **rebuild the indicator layer clean-room** from the ground-truth ThinkScript originals.
**Goal:** A new canonical indicator layer implemented directly from `docs/indicators/originals/ORIGINALS_thinkscript.md` (verbatim operator upload, READ-ONLY), provably look-ahead-free, with every formula documented from the originals (killing the old port→catalog circularity). **Instrument-building only: NO thesis, backtest, or strategy work in this PR** — that comes after, freshly pre-registered.

---

## Scope

**Build (clean-room, from the originals):** Squeeze Ultra, Ready Aim Fire, Quant Pivots, Momentum Continuation, Momentum Reversal, 10x Bar, HOLB LOHB V2, Sam Cloud, True Momentum, Swing Levels (causal variant — below), True Momentum Score, HiLo Elite.
**Plus (operator-confirm):** `ema_fib_stack` — its TOS original ("StackedEMAs") was not uploaded; implement the canonical fib-EMA stack (EMA 8/13/21/34/55/89, alignment/slope/onset states) as an unambiguous spec and FLAG it for operator confirmation. If the operator supplies the StackedEMAs source mid-run, build from that instead.
**Excluded:** `B3Ensemble` — operator directive ("forget about b3"). Do not rebuild, map, or let anything new consume it; record the exclusion in the decision record.

**Clean-room rule:** write each implementation FROM the ThinkScript original — never by editing or copying the legacy port. Read legacy code only to learn the repo's `_base.Indicator` ABC / `IndicatorResult.metadata` contract (keep that — it's repo architecture, not OptionsR baggage) and to map the consumer surface for Task 5.
**Canonical parameters:** DAILY aggregation branches throughout (Squeeze Length=21; HiLoElite daily P1=99/P2=3/P3=3 EXP + the daily OB/OS table; TrueMomentum daily HTF=WEEK, L1=21, L2=21; RAF (28, 1.2); SwingLevels (100, 100); QuantPivots WEEK/30/1.0 SD).

## Tasks (in order)

1. **TOS primitives module** (e.g. `src/optionsr/indicators/_tos.py`) — the highest-risk surface, built once and reused: `StochasticFull` (FullK with EXPONENTIAL averaging + slowing, FullD), `TTM_Squeeze().Histogram` (John Carter formula), `TEMA`, Wilder `ATR`/`DMI`/`ADX`, `ATRTrailingStop` (modified trail, factor 3.1), Fisher-transform recursion, `rec`/`CompoundValue` state semantics, `crosses above/below`, `GetValue` offset. Each primitive gets a hand-computed unit test.
2. **Per-indicator clean-room build**, conforming to the Indicator ABC, exposing **every meaningful internal state as a named numeric sub-part** (this is the new feature surface — enumerate them all; e.g. RAF → k1v/k2v/k3v, SC count, READY/AIM states, Fisher f3, MajorBuy/Sell turns, savgstate, matr, ADX gate; HiLo Elite → SlowD, thrust, strong, slingshot, confirmed, extreme; True Momentum → TM, signal EMA, spread, trendDirection, divergence, trap, extreme; etc.).
   - **Swing Levels — causal by design.** The original uses forward references (`[-lookForward]`, a chart-repaint tool). The fresh build must be causal: a swing is confirmed only once `lookForward` bars have elapsed, and its value becomes known AT the confirmation bar. Document this deviation from the original prominently in code + catalog.
   - **True Momentum / True Momentum Score — leak-free HTF by construction.** `close(period=WEEK)` on daily bars must use the running partial week (or prior completed week) only — never the completed current week's close on days inside it. Test this explicitly.
   - True Momentum Score composes the fresh TM + HiLo thrust + MA grid + ATR-trail + MACD(55/75/55) parts per the original's scoring tables.
3. **No-look-ahead suite (BLOCKING, permanent):** one parametrized truncation-invariance test over EVERY sub-part of every new indicator — value at bar t computed on data[0..t] must equal value at t on the full series. This becomes a CI-tested property of the layer forever.
4. **Golden vectors:** (a) synthetic hand-computed series per indicator exercising each sub-part; (b) TOS screen-value cross-checks (daily, 2026-06-03, ~5Y warmup; feed-difference tolerance ~0.5–1%): NVDA TM 61.5808 / sig 58.5372, HiLoElite 74.523, SqueezeUltra 80.4635, SwingLevels 212.19/86.62; INTC TM 72.7191/72.4748, HLE 78.2783, SQ −0.419585, RAF Major −0.348167; TSLA RAF ≈0.5185; PLTR RAF ≈0.5958. Pull ad-hoc daily bars for these four tickers if feasible; otherwise request an operator screenshot of a 23-ETF ticker and use that.
5. **Legacy disposition:** the old ports cease to be canonical. Mechanics are your call (move to `indicators/_legacy/`, deprecation shims, or leave-in-place clearly marked) under these constraints: import-linter 6/6 stays green; dead-campaign consumers (`sleeves/A/*`, strategy_005 code) are either explicitly pinned to legacy or updated — nothing breaks; **nothing new may import legacy or B3Ensemble**; full pytest green.
6. **New ground-truth catalog + decision record:** rewrite `docs/indicators/catalog.md` FROM the originals (formulas, daily parameters, full sub-part enumeration, the Swing-Levels causal deviation, HTF alignment rules). Write `optionsr_logs/decisions/INDICATOR_FRESH_REBUILD_2026-06-XX.md` documenting the operator-directed reset (roster change is operator-authorized, not silent), the B3 exclusion, the ema_fib_stack canonical-spec status, and the new sub-part count. Touch no LOCK/charter/registry/`lock_manifest.txt`.

## Hard constraints
- Originals file is read-only ground truth. Daily branches canonical. **No thesis/backtest/strategy work; no tuning** — any "does it predict?" question is out of scope for this PR.
- Any real-data computation uses the split-ADJUSTED loader (`optionsr.data.adjusted.load_adjusted_ohlcv`) — never raw OHLCV for indicator inputs.
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only.
- If a formula in an original is ambiguous, resolve it from TOS built-in semantics and document the interpretation — do not silently guess.

## Done means
Branch pushed, PR vs `main`, 9/9 CI green, primitives + all clean-room indicators landed with golden-vector tests + the truncation-invariance suite passing, legacy disposed per Task 5, new catalog + decision record, `PROGRESS.md`/`MASTER_LOG.md` updated, awaiting operator merge. **The deliverable is a trustworthy, look-ahead-proof, ground-truth-documented indicator layer — the foundation for the operator's fresh thesis work.**

---
*Origin: operator directives 2026-06-03 — "start fresh with the 9 indicators" → originals uploaded → "forget about b3" → "start completely fresh with these indicators". Data foundation already fixed (PR #104: split adjustment + guards).*
