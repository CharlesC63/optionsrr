# TOS Indicator Import Audit + Restructure Proposal — 2026-06-09

**Inputs:** the 13-indicator `optionsr.indicators.tos` layer, the 8-indicator `tsp` layer,
`docs/indicators/catalog.md`, and the 7 operator-uploaded lesson decks:
Squeeze Ultra (2026-02-28), RAF Pro (2021-08-28), True Momentum System Pro (2026),
10x Trade Formula, Monster MOMO (June 7 class), layupSAT, JC Weekly Wires (March 2022).
**Method:** full test-suite run + parameter cross-check of each deck's stated rules against
the clean-room implementations. Read-only.

---

## Part 1 — Were the indicators imported correctly? Verdict: YES, with 4 named gaps

**Mechanical integrity: PASS.** All 13 `tos` + 8 `tsp` indicators construct and compute on
fresh data; the full indicator suite passes (`tests/indicators/tos/` + `tests/indicators/tsp/`:
**448 passed**), including the truncation-invariance suites that prove every sub-part is
look-ahead-free. The layer was rebuilt 2026-06-03 from the verbatim ThinkScript originals
(`docs/indicators/originals/ORIGINALS_thinkscript.md`) — the originals are the ground truth,
the lesson decks are usage manuals. Cross-checks of deck-stated rules vs implementation:

| Deck rule | Implementation | Verdict |
|---|---|---|
| RAF: oscillator overbought/oversold at **±1.2** (extreme-exhaustion checklist) | `ReadyAimFireParams.OverboughtOversold = 1.2`; FIRE requires `f3 <= -1.2` (catalog DAILY params) | **MATCH** |
| 10x: ADX **> 20** = strong trend; volume **50% above 20-bar average** | `TenXBars`: `DMIlength=14, ADXThreshold=20, volumeAvg=20, volumePct=50` | **MATCH (exact)** |
| Squeeze Ultra: orange dots fire before red, red before black (tightest→loosest compression) | `squeeze_ultra.py:87-89`: Keltner multipliers `nK_High=1.0` (tightest) / `nK_Mid=1.5` / `nK_Low=2.0`, TTM histogram `length=21, nBB=2.0` | **MATCH** |
| True Momentum: "Momo is 60% of total: TM 40%, HiLo 20%, MACD 5%" | `true_momentum_score.py:576`: `momo = (tm_part + hilo_part + macd_part) * 100/60` — parts max 40/20/5; trend = MA-grid (EMA10/20, SMA50/200) + ATR-trail | **MATCH** |
| True Momentum: "Daily TM references WEEKLY data; candle close is key" | Leak-free WEEK HTF + once-per-completed-ISO-week EMA cadence (`P.tm_weekly_cadence`), pinned by NVDA/INTC golden vectors | **MATCH (and stronger: causal)** |
| Weekly Wires: weekly L1/L2 Quant Pivot levels | `QuantPivots`: weekly pivots from daily bars, completed-prior-weeks stats, `H2L2_SD=1.0` | **MATCH for weekly** — see Gap 2 |

**The 4 gaps:**

1. **`EmaFibStack` is still an unconfirmed spec.** The StackedEMAs original was never
   uploaded; the implementation guesses 8/13/21/34/55/89. The RAF Pro deck (slide ~p.585 of
   extract) states John's stack as **8, 21, 34, 55, 89 — no 13** — while the Squeeze Ultra
   deck's entry zone is the **8/13/21** EMA zone. Both stacks are real; the operator should
   confirm which (or both) EmaFibStack should expose. Cheap fix: parameterize the ribbon.
2. **`QuantPivots` is weekly-only.** The Weekly Wires system explicitly trades **monthly and
   quarterly** L1/L2 levels too ("monthly levels → use weekly chart + weekly 21 EMA;
   quarterly → monthly chart"). The aggregation period needs to be a parameter
   (WEEK | MONTH | QUARTER) to cover the deck's actual system. Small PR.
3. **Monster MOMO has no imported instrument.** No MOMO ThinkScript exists in the originals
   upload. The deck's MOMO bars (volume-driven momentum: price above a rising 8 EMA + volume
   confirmation, persistence on 30m/60m vs noise on 2-15m) are *cousins* of
   `MomentumContinuation` / `TenXBars` but not the same study. Either upload the MOMO source
   for a clean-room port, or spec a plainly-named equivalent from the deck's stated rules.
4. **layupSAT's channel toolkit is not imported.** The layup system runs on **21-day and
   252-day price channels + channel-%** (where price sits in the channel). `HolbLohb` carries
   a 21-bar channel; nothing carries the 252-day channel or channel-%. Trivial to add as a
   plainly-named indicator (it is just rolling extremes + a percent-rank).

**Doc drift (cosmetic):** catalog says 224 sub-parts; live count is **225**
(`TrueMomentumScore` exposes 38, catalog says 37). One-line catalog fix.

**Addendum (2026-06-09, operator-supplied ground truth):** the operator pasted the live
Squeeze Ultra ThinkScript from their TOS install. It is **verbatim identical** to
`docs/indicators/originals/ORIGINALS_thinkscript.md` §1 (lines 27–110), and the port
matches it in the two places a port would most plausibly go wrong: the **mixed band basis**
(Bollinger upper = EXPONENTIAL MA + 2σ, Keltner bands = Simple MA + EMA(TrueRange)×mult —
`squeeze_ultra.py:160-167`) and the **ideal-squeeze rule** (bullish 8/13/21 EMA stack +
sloping EMAs + `squeeze_type == 2`, the MID/red squeeze — `squeeze_ultra.py:201-210`),
plus the intraday `Length=13` branch. Squeeze Ultra import: CONFIRMED against source.

---

## Part 2 — The real finding: we imported the instruments, not the systems

Every deck teaches a **system**, and in every system one indicator is never sufficient —
exactly the operator's point. The decomposition into 225 sub-part features feeding one
meta-labeler ("broken into pieces and taped into one giant model") discards the deck-level
composition rules. What the decks actually specify, extracted:

| System | Trigger (composition) | Entry mechanics | Structure | Exit | Natural hold |
|---|---|---|---|---|---|
| **Squeeze Ultra** | Multi-TF squeeze context; dot hierarchy (orange→red→black) | Pullback into 8/13/21 EMA zone, GTC limit ladder incl. flush low-balls | ITM calls 30–60 DTE; OTM call debit Δ40/Δ20 30 DTE; ATM put credit 30 DTE | 1/3 at 1.5 ATR, 1/3 at 2.5 ATR or 1.618 fib; "conditions still true?" stop | 1–4 weeks |
| **RAF Pro exhaustion** | Ready + Aim + oscillator ≤ −1.2 (or ≥ +1.2) + arrow, **NO squeeze present** | Reversal at exhaustion zone | OTM debit spread Δ30/Δ10, 10–30 DTE, ≥3:1 RR | Half at mean-reversion to 21 EMA; rest to ±1–2 ATR | 2 days–2 weeks |
| **True Momentum System** | TotalScore ≥ 95 → trigger at .33 ATR zone near 10 EMA; 75–94 → .45 ATR near 20 EMA; one-TF-down confirmation; candle-close discipline | ATR-zone limit entries | options (incl. 0DTE/weekly per deck) | score degradation / trailing | days–weeks |
| **10x** | Green/red bars (DMI+ADX>20+volume); yellow bars = breakouts fail, S/R holds | breakout-quality filter, usually combined | — (filter role) | — | filter |
| **Monster MOMO** | MOMO bars (volume + rising 8 EMA); 30m/60m persistence beats 2–15m noise; daily MOMO rare = regime flag | continuation entries during MOMO | directional options | MOMO loss (grey bars) | hours–days |
| **Layups** | 21d/252d channel position + squeeze timing | mean-reversion "layup" inside mathematically bounded range | short-dated directional | channel mid/opposite band | 2–4 days |
| **Weekly Wires** | Price above **weekly 21 EMA** + first test of weekly/monthly L1/L2 Quant Pivot level | sell into the level test | put credit spreads (call credit mirror below 21 EMA) | GTC at 80% max profit; out by Wednesday of expiry week; never hold to expiration | ~1 week |

**Recommendation (operator delegated this decision):** keep BOTH layers, with distinct roles —
this is exactly the AFML §5.7 split the manual already mandates:

- **Primary side models = the deck systems, encoded as deterministic composite triggers.**
  AFML requires the primary model to be rule-based; each row above IS a rule-based primary
  model with entry/exit/structure attached. They become first-class, pre-registered,
  gate-tested strategy candidates — the system stays whole, never "taped into one model."
- **The 225 sub-parts remain the meta-labeler feature surface** (plus the options-data
  features, Part 4). The meta-labeler's job is only to size/filter the system's triggers —
  pieces as *confirmation*, never as the trigger itself.
- Multi-timeframe composition (the decks' "one timeframe down" rule) is implementable today:
  the intraday branches already pass truncation-invariance on 5m/15m frames, and the campaign
  engine prices daily structures. MTF conditioning = a second indicator pass on the higher
  TF, joined as-of the trade date (causal).

---

## Part 3 — Sleeve taxonomy rework: holding-period books (PROPOSAL, needs a LOCK)

The current 12 sleeves are keyed by chart timeframe (195-min, 39-min, 78-min...) — a
discretionary-charting artifact, per the operator. Proposed re-cut by **expected holding
period**, which is what actually determines structure choice, DTE, exit policy, and the
annualization basis the gate uses:

| Book | Hold | Structures (typical) | Systems mapped in | Old sleeves absorbed |
|---|---|---|---|---|
| **H0 — 0DTE** | intraday | SPX 0DTE directional + premium collection | 0DTE-Dir, 0DTE-PC; MOMO-intraday (future); TM "expert mode" | 0DTE, I39, I78 |
| **H1 — 2–4 day** | 1–4 days | short-dated verticals, long options 7–21 DTE | Layups; Monster MOMO; RAF exhaustion (fast variant); pure mean-reversion | MR, QB, B3 |
| **H2 — weekly** | ~1–2 weeks | weekly credit spreads, 10–20 DTE debit spreads | Weekly Wires L1/L2; RAF exhaustion (full); B1 dip-buy | B1, A-195 |
| **H3 — position** | 2–8 weeks | 30–45(–60) DTE condors, debit verticals, ITM calls | Squeeze Ultra; True Momentum system; VRP condors; trend continuation | A, A2, D, M |

Notes:
- This is a **charter amendment** (manual §1 / LOCK-023: the 12-sleeve roster is RULE).
  It needs an operator-authorized LOCK-033 with an explicit old→new mapping so the cemetery,
  feature registry, and trial manifest stay coherent. All sleeves are RESEARCH-RESTART with
  N small, so the migration cost is near zero **right now** — it only gets more expensive.
- The 12-count can be preserved (books × systems) or relaxed; the invariant worth keeping is
  *no silent additions* — a fixed roster per book, changeable only by LOCK.
- H0 stays data-blocked until intraday options data lands; the book exists so the 0DTE
  capture store and gamma dashboard have a home.

---

## Part 4 — Signals: options data ONTO stock-technical systems

The operator's read is correct: all 6 signal sleeves are options-data signals
(S-IV = ORATS; S-FLOW/S-GEX/S-NETP/S-DP/S-SM = Unusual Whales), while the deck systems are
**stock-technical** systems that happen to trade options. The OptionsRR thesis (manual §3.4)
was always to re-run the technical side models with the options-signal layer added to the
meta-labeler — the deck systems make that concrete:

1. **Meta-label conditioning:** feed S-IV (IV rank/percentile, term slope, skew) and S-GEX
   into each system's meta-labeler. Hypothesis: exhaustion reversals (RAF) work better at
   high IV percentile; squeeze breakouts work better in positive-GEX pinned tape, etc.
2. **Structure selection policy:** the decks already switch structure by conditions
   (Squeeze Ultra: debit spread vs ATM put credit). Make structure choice IV-conditioned:
   rich IV (high `iv_fcst_ratio`, high IV rank) → credit structures; cheap IV → debit/long.
   This is a per-event decision the campaign runner can grid and the gate can adjudicate.
3. **Unusual Whales deep-research item:** UW has **no historical API** — so (a) run the
   deep-research pass on which UW endpoints (flow alerts, GEX walls, dark pools, net premium)
   plausibly improve which book, and (b) **start forward-capturing now** (the 0DTE capture
   store pattern) so a year from now we have a backtestable UW history. Subscription is
   paused; capture design can be ready before it resumes.

---

## Part 5 — Pipeline asks (operator's list, sequenced)

1. **Hygiene first (from FABLE5 audit Top-10):** PR-PERSIST-034 (off-machine mirror of
   reports/cemetery/activity — the #1 operational risk), PR-AUDIT-DURABILITY,
   PR-CEMETERY-CAL, PR-LAKE-COVERAGE (summaries end 2025-04-30!), PR-CYCLE-TOMBSTONE.
   The autonomous pipeline is not trustworthy unattended until these land.
2. **LOCK-033 — sleeve taxonomy** (Part 3) + indicator gap-closure PRs (Part 1: QuantPivots
   periods, channel-% indicator, MOMO spec or source upload, EmaFibStack confirmation).
3. **Alpaca paper trading.** LOCK-028 made tastytrade the broker; cert sandbox is
   order-plumbing only (resets every 24h, fake fills — explicitly NOT a paper-protocol
   record). Proposal: **tastytrade stays the live-execution charter; Alpaca becomes the
   paper venue**, implemented as a second `BrokerAdapter` (`alpaca_adapter.py`) behind the
   same `@stable_contract`, paper keys only, no live Alpaca path. Needs a short LOCK
   (amends LOCK-028 scope). Verify multi-leg options support on Alpaca paper for condors.
4. **System-sleeve encoding** (Part 2): one PR per deck system — spec.yaml + primary model +
   prereg → campaign → gate, through the existing loop. The loop machinery needs zero change.
5. **Trader agents** (post-autonomy): runtime agents that manage live paper positions the
   way the decks manage trades — GTC entry ladders in the buy zone, scale-outs at 1.5/2.5
   ATR, 80%-max-profit credit buybacks, Wednesday-of-expiry-week exits. These are the decks'
   *management* rules, which backtests approximate but a paper runtime can execute exactly.
6. **Discretionary dashboard + scanner branch:** extend the SPX 0DTE gamma dashboard into
   (a) a scanner running the tos systems (squeeze status, TM TotalScore, MOMO state, RAF
   Ready/Aim, channel-%, pivot proximity) across the 22-ETF chain universe + a watchlist,
   and (b) a trade panel showing the matching deck checklist for any hit. All inputs already
   exist in-repo; UW panels light up when the subscription resumes.
7. **Alpha mining system:** systematize candidate generation feeding the existing
   prereg→campaign→gate loop — grids over (indicator system × threshold × structure ×
   book), BH-FDR across the grid (already in `gates.py`), cemetery-aware. The operator's
   **Options Ultra Scanner** and **ADS mining system** repos are the references — both
   appear private to this session; need the repos cloned into the workspace (or made
   readable) before the design doc.

---

*Author: audit_agent (Fable 5) · operator-directed session 2026-06-09 · read-only except this file*
