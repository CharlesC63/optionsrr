# ORIGINALS — TrendSpider indicator set (operator upload, 2026-06-04) — READ-ONLY GROUND TRUTH

> Operator upload for the **discretionary SPX 0DTE track**: 14 TrendSpider screenshots
> (settings panels + charts with param strings and computed values), **3 verbatim
> indicator scripts**, and 11 store links. The screenshots arrived in-chat (not as
> files), so **this transcription — every param string, settings panel, and on-screen
> value — IS the staged ground truth.** Param strings below are copied from the chart
> legend (TrendSpider prints the full input vector there). Screen values are from
> 2026-06-03 close (charts read "Market closed", captured ~00:03–00:30 ET 2026-06-04;
> data: ICE via TrendSpider). SPY 5-min last bar O 754.60 H 754.85 L 753.90 C 754.19;
> $SPX 5-min C 7556.82; NVDA 15-min C 214.85; TSLA 15-min C 423.76.

## Inventory + replicability classification

| # | Indicator | Vendor | We have | Class |
|---|---|---|---|---|
| 1 | Flowbot — Unusual Options | (script) | **FULL SOURCE** | **A — rebuild exact** |
| 2 | Market Absorption & Efficiency Classifier (MAEC) | (script) | **FULL SOURCE** | **A — rebuild exact** |
| 3 | Turtle Trading Strategy (Long-Only) | (script) | **FULL SOURCE** + NVDA 15m goldens | **A — rebuild exact** (reference strategy) |
| 4 | KDE Support & Resistance | Kodexius | full params + 4 level goldens ($SPX 5m) | **B — rebuild from spec** (public algorithm: KDE over pivots) |
| 5 | Gann Swing | Kodexius | params (2-Bar, Continuation) + values | **B — rebuild from spec** (classic Gann swing) |
| 6 | Harmonic Patterns | Kodexius | full params + a complete BEAR-3-DRIVES golden | **B — rebuild from spec** (published XABCD ratios) |
| 7 | MobyTick Dark Pool Levels PRO | Dave Barnhart | full params + the entire top-30 table | **B — rebuild NATIVELY from UW dark-pool prints** (it is a data display) |
| 8 | Chande Breakout Buddy Adaptive Donchian | Tushar Chande | params (10,30,10,20,1,1) + values | **B — rebuild from spec** (published Chande adaptive-Donchian concept; interpretation documented) |
| 9 | TSLA Macro Swing & Ride + Exits | BlueMoonTrades | params (EMA 10/21/50/200, ATR buf 1.8) + line values | **B-flagged** — lines exact; LONG/EXIT trigger logic proprietary → canonical rules, flagged |
| 10 | Daily Pivot Breakout | (store link) | link only, no params | **B-flagged** — canonical daily pivots; params unconfirmed |
| 11 | NVDA 15 mins - LONG | BlueMoonTrades | params (PT 6.5%, HS 1.4%, SMA20, EMA9/21, σ 1.2/1.8, mom 1.008) | **C-lite** — logic proprietary; **per-ticker tuned strategy = curve-fit risk, flagged** |
| 12 | ExtremeEdge Pro v2.2.2 | TrendPulse | full settings + dashboard | **C — BLACK BOX** |
| 13 | AdaptiveTrend | TrendPulse | toggles + signal-label chart | **C — BLACK BOX** (see honesty note) |
| 14 | PullbackPro | TrendPulse | params + lower-panel values | **C — BLACK BOX** |
| 15 | ZoneCast-Base | TrendPulse | params + SMA set 32/64/128/200 | **C — BLACK BOX** (MA bands spec-able; zone/entry logic not) |
| 16 | GRM — Geometric Resonance Matrix | DAFE | full params + dashboard | **C — BLACK BOX** (own panel: WR 24.0%, NetPnL −1.09%) |
| 17 | SGE-A2C — Structural Geometry Engine | DAFE | full params + dashboard | **C — BLACK BOX** (own panel: IS WR 52.4% "trained, not predictive"; OOS WR 33.3%) |
| 18 | TOF — Temporal Options Flow | DAFE | full params + dashboard | **C — BLACK BOX** (walls marked [SYN] = synthesized; chain data empty at capture) |
| 19 | (seen in lists, not configured: Institutional Supply & Demand Zones, Minervini Trend Template, ARCH Anchored Channel Pro, Auto Fib, etc.) | — | names only | not submitted — out of scope |

**Class policy (operator-ratified rigor rules):** A/B get clean-room rebuilds with
truncation-invariance + golden-vector gates. **C black boxes are EXCLUDED from all
backtests and feature sets** (no formula → not testable, not portable to TOS); their
*concepts* (strike walls, flow pressure, dark-pool levels, exhaustion) are rebuilt
transparently from raw UW/ORATS data under plain names — never claimed as clones.

---

## Per-indicator ground truth

### 4. KDE Support & Resistance (Kodexius) — $SPX, 5-min
Param string: `KDE Support & Resistance (8, 8, 220, 120, 4, 0.32, 0.65, 20, Gaussian, Auto (Silverman), 1, 0.45, 8, 14, 420, 0.22, yes, small)`
Panel: Pivot Left 8 · Pivot Right 8 · Pivot Sample Size 220 · KDE Grid Bins 120 · Levels Per Side 4 · Peak Filter (0–1) 0.32 · Min Separation (ATR) 0.65 · Min Pivots Per KDE 20 · Kernel Gaussian · Bandwidth Auto (Silverman) · Silverman Multiplier 1 · ATR Bandwidth Multiplier 0.45 · Min Bandwidth (Ticks) 8 · ATR Length 14 · Zone Lookback Bars 420 · Zone Half Width (ATR) 0.22 · Show Labels ✓ small.
**Goldens (2026-06-03 close):** R 7595.03 (KDE 96.3%) · S 7567.22 (KDE 100.0%) · R 7530.87 (KDE 78.5%) · S 7501.75 (KDE 84.9%).
Store: https://trendspider.com/trading-tools-store/indicators/69bf90-kde-support-resistance/

### 5. Gann Swing (Kodexius) — $SPX, 5-min
Params: Swing Type **2-Bar** · Outside Bar Logic **Continuation**.
**Goldens:** swing line value 7553.650 (capture A) / 7573.385 (capture B, earlier crosshair).
Store: https://trendspider.com/trading-tools-store/indicators/6966a4-gann-swing

### 6. Harmonic Patterns (Kodexius) — $SPX, 5-min
Param string: `Harmonic Patterns (5, 1, 0.05, yes, yes, yes, yes, yes, yes, yes, yes, no, yes, yes, yes, Standard, yes, yes, Scale Out: No SL After TP1, Latest Only, Auto, 2, no, yes, yes, yes, Best Only, 2, yes, 10)`
Panel: Pivot Left 5 · Pivot Right 1 · Tolerance 0.05 · enabled: Gartley, Bat, Crab, Butterfly, Deep Crab, Shark, Cypher, 5-0, Three Drives, Alt Bat, Nen Star (ABCD **off**) · Three Drives Mode Standard · Show Targets/Stop ✓ · TP/SL Engine "Scale Out: No SL After TP1" · Tracking Latest Only · R:R Auto, Target Multiple 2 · Overlap Best Only · Max Visible 2 · Dashboard ✓ 10 rows.
**Golden (complete pattern):** **BEAR/DOWN 3 DRIVES** — Entry 7597.27 · SL 7599.64 · AD/XA 1.754 · R:R 4.42x · T1 7586.80 · T2 7580.33 · T3 7575.94 · T4 7569.86.
Store: https://trendspider.com/trading-tools-store/indicators/6a1c2b-harmonic-patterns/

### 7. MobyTick Dark Pool Levels PRO — SPY
Param string: `MobyTick Dark Pool Levels PRO (30 Days, Today, 20260116, 20260116, 30, 50000, yes, Shares (Largest), Standard (Rank, Price, Date, Shares), yes, Left, Price + Size)`
Panel: range 30 Days→Today · Number of Prints 30 · Min Share Size 50,000 · sort Shares (Largest) · labels Price + Size, Left.
**Golden — full top-30 table (2026-06-03; #1 partially obscured ≈ $751.33 5/22 ≈7.5M):**
#2 748.11 5/15 5.54M · #3 750.30 5/28 5.32M · #4 738.42 5/19 5.14M · #5 754.64 5/29 4.63M · #6 745.62 5/26 4.27M · #7 742.30 5/14 4.16M · #8 759.33 6/3 4.15M · #9 731.48 5/8 4.03M · #10 750.17 5/27 3.98M · #11 739.11 5/12 3.78M · #12 737.97 5/13 3.78M · #13 723.62 5/6 3.15M · #14 720.70 5/4 2.78M · #15 734.17 5/7 2.17M · #16 738.91 5/18 2.14M · #17 756.34 6/1 2.14M · #18 735.50 5/7 2.04M · #19 733.51 5/20 1.76M · #20 741.98 5/15 1.56M · #21 717.80 5/5 1.51M · #22 737.70 5/11 1.39M · #23 741.96 5/15 1.30M · #24 741.95 5/15 1.10M · #25 755.15 6/3 1.10M · #26 741.50 5/21 1.01M · #27 723.43 5/5 1.00M · #28 733.14 5/6 1.00M · #29 740.12 5/15 1.00M · #30 740.13 5/15 1.00M.
**Rebuild natively from UW dark-pool prints; this table is the cross-vendor validation target.**
Store: https://trendspider.com/trading-tools-store/indicators/69541b-mobytick-dark-pool-levels-pro/

### 8. Chande Breakout Buddy Adaptive Donchian (Tushar Chande) — NVDA, 15-min
Params: min_Channel 10 · max_Channel 30 · min_Offset 10 · max_Offset 20 · Paint Long 1 · Paint Short 1. Plots: HH_20, CHAD Up 3, LL_20, CHAD Dn 4 (+fills).
**Goldens:** `(10, 30, 10, 20, 1, 1)` → 223.640 214.580 223.640 223.640 214.580 214.580.
Store: https://trendspider.com/trading-tools-store/indicators/69c15c-daily-pivot-breakout-strategy-indicator/ (pivot link); Chande indicator via store search.

### 9. TSLA Macro Swing & Ride + Exits (BlueMoonTrades) — 15-min
Params: Fast EMA 10 · Mid EMA 21 · Exit EMA 50 · Macro EMA 200 · ATR Stop Buffer 1.8. Paints LONG/EXIT labels + 50 EMA (yellow) + 200 EMA (magenta).
**Goldens:** TSLA 15m `(10, 21, 50, 200, 1.8)` → 423.736, 427.009 · NVDA 15m → 218.330, 218.712. (Line values exact-checkable as EMAs; LONG/EXIT trigger logic proprietary → canonical interpretation flagged.)
Store: https://trendspider.com/trading-tools-store/indicators/69c080-tsla-macro-swing-ride-exits/

### 11. NVDA 15 mins - LONG (BlueMoonTrades) — 15-min
Params: Profit Target % 6.5 · Hard Stop % 1.4 · SMA Length 20 · EMA 9 · EMA 21 · Shield Sigma 1.2 · Deep Entry Sigma 1.8 · Momentum Threshold 1.008.
Values: `(6.5, 1.4, 20, 9, 21, 1.2, 1.8, 1.008)` → 215.238 214.927 215.861 215.570 216.407.
**Honesty flag:** a single-ticker-named strategy with tuned PT/SL percentages is the canonical form of per-ticker curve-fitting; MA/band components are rebuildable, the "system" claim is not trusted without our own OOS test.

### 12. ExtremeEdge Pro v2.2.2 (TrendPulse) — SPY, 5-min — BLACK BOX
Param string: `ExtremeEdge Pro (Custom, yes, no, yes, yes, 0.2, yes, Normal, yes, 100, yes, yes, 5, yes, yes, yes, yes, yes, Normal)`
Panel: Trading Profile Custom · Show Dashboard ✓ · Bands ✗ · FHM Crossovers ✓ · Outlier Signals ✓ · Shade Opacity 0.2 · Noise Filter ✓ Normal · Exhaustion Score ✓ thr 100 + labels ✓ · Duration Tracking ✓ len 5 · FHM Slope ✓ · Volume Adjusted ✓ · Regime Detection ✓ · Divergence ✓ · Chop Zone ✓ Normal.
Dashboard @capture: FHM Distance −0.15% · Regime **M-REV** · Duration 2 bars · Slope −0.02% · Volume 949% · RSI 35 · Exhaustion 102 · Extreme Freq 30%. Chart value 755.317.
Store: https://trendspider.com/trading-tools-store/indicators/6923a8-extremeedge-pro-by-trendpulse

### 13. AdaptiveTrend (TrendPulse) — SPY, 5-min — BLACK BOX
Param string: `AdaptiveTrend (Normal, Normal, no, yes, yes, yes, yes, yes, yes, yes, yes, yes, yes, yes, yes, yes, yes)`
Signal families (all enabled): Stealth Buy/Sell · Primary Buy/Sell · Continuation Buy/Sell · Reversal Buy/Sell · Happy/Angry Faces · Swing Buy/Sell · Momentum Buy/Sell · 3R Buy/Sell · C-Buy/C-Sell · M-Buy/M-Sell · S-Buy/S-Sell.
**Honesty note:** the capture shows dozens of overlapping label types firing continuously — with this many signal families, some signal is always "right" in hindsight; as configured it is **unfalsifiable** and unusable as a tested input.
Store: https://trendspider.com/trading-tools-store/indicators/68e599-trendpulse-adaptivetrend-v2-3

### 14. PullbackPro (TrendPulse) — SPY, 5-min lower — BLACK BOX
Param string: `PullbackPro (Normal, 64, 90, 140, yes, yes, yes, yes, yes, 3)`
Panel: Mode Normal · Lookback 64 · Pullback Min % 90 · Max % 140 · tiers Minute/Minor/Intermediate/Primary/Major ✓ · EWO line width 3.
Values @capture: 7.055 −42.275 −8.363 n/a −59.569 n/a n/a −49.711 n/a 10.951 −21.475 −33.159 0.000 2.444 n/a.
Store: https://trendspider.com/trading-tools-store/indicators/68f928-trendpulse-pullbackpro/

### 15. ZoneCast-Base (TrendPulse) — SPY, 5-min — BLACK BOX
Param string: `ZCB (All Signals, yes, yes, yes, yes, no, yes, yes, 3, 5, yes)` → 759.510 759.090
Panel: Trading Mode All Signals · BUY/SELL ✓ · Zone Shading ✓ · MA Bands ✓ (Lines ✗) · Dashboard ✓ · Entry/Stop Lines ✓ · Ent/Ext Bars 3 · Cooldown 5 · Pattern Triggers ✓ · SMAs **32/64/128/200**. Zone labels L1/L2/L3 × A1/A2. Dashboard: BELOW 200 · Trend BEARISH · TTZ FORECAST zones · "Entry: Waiting…".
Store: https://trendspider.com/trading-tools-store/indicators/692fe0-zonecastbase-by-trendpulse

### 16. GRM — Geometric Resonance Matrix [DAFE] — SPY, 5-min — BLACK BOX
Param string: `GRM (34, 14, 8, 150, yes, yes, yes, 0.55, 0.45, 0.7, 0.75, 21, 55, 1, 200, 8, 0.998, 10, yes, 2, 1.5, yes, yes, yes, yes, yes, top_right)` → 755.178 755.745 754.610 (capture B: 758.134 758.982 757.285)
Panel: Flow EMA 34 · ATR 14 · Slope Window 8 · Norm Window 150 · Gann/Fib angles ✓ · Phi Rotation ✓ · W:Angle 0.55 · W:Grid 0.45 · Res High Thr 0.7 · Adaptive σ 0.75 · Mom EMA 21/55 · Grid Phi Step 1×ATR · Anchor Lookback 200 · Cooldown 8 · RL Decay 0.998 · RL Eval 10 · TP 2×ATR / SL 1.5×ATR.
Dashboard: Score 74% (thr 76%) · Gann 100% Fib 99% Phi 93% · Slope 21.4° · Grid Res 73% · Anchor 753.57 · State Ranging · RL agents (Ranging 43% N=19 …) · **BACKTEST (its own panel): Trades ~25, Win Rate 24.0%, Net PnL −1.09%, ACTIVE.**
Store: https://trendspider.com/trading-tools-store/indicators/6a074d-grm-geometric-resonance-matrix-dafe

### 17. SGE-A2C — Structural Geometry Engine A2C Agent [DAFE] — $SPX, 5-min — BLACK BOX
Param string: `SGE-A2C (30s, 0.55, 1.5, 0.8, yes, yes, yes, 15, 8, 0.02, 0.9, 0.05, 0.5, 1, 70, 100, 0.82, 1.5, 0.5, 4, 0.82, 0.8, 0.4, yes, 0.3, 2, yes, 1.3, 0.985, 0.3, 1.25, no, no, -1, 1.5, 2, 10, 0.003, yes, yes, yes, yes, no)` → 7547.624 7567.688 (capture B: 7606.771 7615.628)
Panel highlights: Synthetic TF 30s · RL on-chart A2C agent (epochs 15, hidden 8, lr 0.02, γ0.9, entropy 0.05) · Training Split **70% in-sample** · Perf SL 1.5×ATR / TP 2×ATR / max hold 10 bars.
Dashboard: State FLAT · Net Bkt BEAR −0.77 · A2C Gate OPEN conf 73–75% · Regime Compression · **IS PERF (its own label: "trained, not predictive"): 21 trades, WR 52.4%, NetR 2.54 · OOS PERF (honest): 12 trades, WR 33.3%, NetR 0.78 · ETE 0.065R · DDR 3.15.**
Store: https://trendspider.com/trading-tools-store/indicators/6a17a0-structural-geometry-engine-a2c-agent-dafe

### 18. TOF — Temporal Options Flow [DAFE] — SPY, 5-min — BLACK BOX
Param string: `TOF ✦ (4, 3, 150, 30, 120, 10, 3, 21, 21, 3, 0.85, 1.3, 1.25, 1.1, 1, 1.15, 8, 3, 0.12, 0.58, yes, 4, 1.75, 0.8, 0.92, 1.1, 0.45, 0.12, 3, yes, yes, yes, yes, yes, no, yes, yes)` → 754.190 754.709 755.919 755.685
Panel: Expirations 4 · Top OI Strikes/Side 3 · Influence Bars 150 · Wall Projection 30 · weights Gravity 1.3 / Wall 1.25 / Skew 1.1 / Term 1 / Momentum 1.15 · Enter Net Thr 8 · Hold Net Thr 3 · Dominance 0.12 · Opposing Pressure 0.58 · Damage layer params · displays (OI Manifold, Strike Walls, Gravity Staircase, State/Damage Markers, Quant Dashboard, Narrative).
Dashboard @capture: **BEARISH FLOW** · "Options schedule found but chain data empty (market may be closed)" · strike walls **[SYN]=synthetic**: $755 C:32.9M/P:36.3M · $759 C:31.6M/P:49.0M · $760 C:37.9M/P:17.8M · $754 C:4.7M/P:26.1M · Bull/Bear Conf 0.3/10.6 (Net −10.3, Dom −0.94) · Flow Pressure Bull 3.2 / Bear 96.8 · Damage INTACT.
**Note:** when real chain data is absent it synthesizes walls — our rebuild of the *concept* uses REAL OI/GEX-by-strike from UW/ORATS instead.
Store: https://trendspider.com/trading-tools-store/indicators/6a0773-temporal-options-flow-dafe

### Other links (provided)
- MAEC store page: https://trendspider.com/trading-tools-store/indicators/6960ab-market-absorption-efficiency-classifier/
- Strategies store (Turtle is the sample): https://trendspider.com/trading-tools-store/strategies/
- Daily Pivot Breakout: https://trendspider.com/trading-tools-store/indicators/69c15c-daily-pivot-breakout-strategy-indicator/

### Group-A chart goldens
- **Turtle (Long-Only)** NVDA 15m `(yes, yes, yes, yes, 2)` → plots [chan20Hi, chan10Lo, chan55Hi, chan20Lo, atrStop] = 217.550 214.510 232.280 214.510 217.725; markers S1/S2/S1X/S2X/ATR/+2+3+4 visible.

---

## Verbatim script 1 — Flowbot — Unusual Options (7–14 DTE)

```javascript
describe_indicator('Flowbot — Unusual Options (7–14 DTE)', 'lower', {
  shortName: 'Flowbot'
});

// -------- Inputs --------
const pagesToLoad   = input.number('Pages to Load', 3, { min: 1, max: 10 });
const minSize       = input.number('Min Contract Size', 10, { min: 1, max: 5000 });
const minDTE        = input.number('Min DTE', 7, { min: 0, max: 60 });
const maxDTE        = input.number('Max DTE', 14, { min: 1, max: 180 });
const include0DTE   = input.boolean('Include 0DTE', false);
const rankBy        = input.select('Rank By', 'Premium', ['Premium','Volume']); // "Volume" = contracts
const includeOTM    = input.boolean('Include OTM', true);
const includeITM    = input.boolean('Include ITM', true);

// -------- Theme --------
const cHeader   = '#1e272e';
const cPanelBG  = 'rgba(25,25,35,0.92)';
const cBorder   = '#565656';
const cText     = '#ffffff';
const cGreen    = '#00B300';
const cRed      = '#B30000';
const cGrey     = '#808080';
const cGoldBG   = '#ffd700';
const cGoldTxt  = '#111111';
const cGoldBdr  = '#b8860b';
const cRowBG    = '#2f3640';

// -------- Helpers (no reserved words, no Date/new) --------
function fmtInt(n) {
  if (!isFinite(n)) return '0';
  if (Math.abs(n) >= 1e9)  return (n/1e9).toFixed(2) + 'B';
  if (Math.abs(n) >= 1e6)  return (n/1e6).toFixed(2) + 'M';
  if (Math.abs(n) >= 1e3)  return (n/1e3).toFixed(2) + 'K';
  return String(Math.round(n));
}
function fmtMoney(n) {
  if (!isFinite(n)) return '$0';
  if (Math.abs(n) >= 1e9)  return '$' + (n/1e9).toFixed(2) + 'B';
  if (Math.abs(n) >= 1e6)  return '$' + (n/1e6).toFixed(2) + 'M';
  if (Math.abs(n) >= 1e3)  return '$' + (n/1e3).toFixed(2) + 'K';
  return '$' + Math.round(n);
}
function safeNum(v, dflt) { return (typeof v === 'number' && isFinite(v)) ? v : dflt; }
function pcRatio(calls, puts) {
  const c = safeNum(calls, 0); const p = safeNum(puts, 0);
  if (c === 0 && p > 0) return 999.00;
  if (c === 0 && p === 0) return 1.00;
  return p / (c === 0 ? 1 : c);
}
function dteBucket(d) {
  const x = Math.max(0, Math.round(d));
  if (x === 0) return '0d';
  if (x <= 7)  return '1w';
  if (x <= 14) return '7–14d';
  if (x <= 30) return '1m';
  return x + 'd';
}
function itmOtmStatus(strike, spot) {
  // Status column summarizes where calls vs puts are ITM/OTM at this strike
  if (!isFinite(strike) || !isFinite(spot)) return '';
  const callITM = strike <= spot;
  const putITM  = strike >= spot;
  const callTag = callITM ? 'ITM Call' : 'OTM Call';
  const putTag  = putITM  ? 'ITM Put'  : 'OTM Put';
  return callTag + ' / ' + putTag;
}

// -------- Data Load with pagination --------
async function loadUnusual(maxPages) {
  let out = [];
  let lastTS = null;
  for (let i = 0; i < maxPages; i++) {
    const payload = (i === 0)
      ? await request.unusual_options(current.ticker)
      : await request.unusual_options(current.ticker, {
          filters: [{ field: 'timestamp', filter: 'less', value: lastTS }]
        });
    if (!payload || payload.error || payload.length === 0) break;
    out = out.concat(payload);
    lastTS = payload[payload.length - 1].timestamp;
  }
  return out;
}

// -------- Fetch --------
const spot     = close[close.length - 1];
const nowTs    = time[time.length - 1];
const raw      = await loadUnusual(pagesToLoad);
const fetchedN = Array.isArray(raw) ? raw.length : 0;

// -------- Filter & normalize --------
const keep = [];
for (let i = 0; i < fetchedN; i++) {
  const o = raw[i];
  if (!o) continue;

  const size  = safeNum(o.size, 0);
  if (size < minSize) continue;

  // DTE handling: prefer provided daysToExp, otherwise compute from expDate (ms)
  const dte   = (typeof o.daysToExp === 'number') ? o.daysToExp
              : (typeof o.expDate === 'number') ? Math.round((o.expDate - nowTs) / 86400000) : null;
  if (dte === null) continue;
  if (dte === 0 && !include0DTE) continue;
  if (dte < minDTE || dte > maxDTE) continue;

  const strike = safeNum(o.strike, NaN);
  if (!isFinite(strike)) continue;

  const typ    = (o.type === 'PUT' || o.type === 'CALL') ? o.type : null;
  if (!typ) continue;

  // OTM/ITM filter
  const isOTM  = (typ === 'CALL' && strike >  spot) || (typ === 'PUT' && strike < spot);
  const isITM  = !isOTM;
  if (isOTM && !includeOTM) continue;
  if (isITM && !includeITM) continue;

  const prem   = safeNum(o.costBasis, 0) * size;  // rough premium proxy
  keep.push({
    type: typ,
    size: size,
    strike: strike,
    dte: dte,
    bucket: dteBucket(dte),
    premium: prem,
    timestamp: safeNum(o.timestamp, nowTs)
  });
}

const afterFilters = keep.length;
if (afterFilters === 0) {
  paint_overlay('Flowbot', { position: 'bottom_left', width: '86%' }, {
    background: cPanelBG, border: '1px solid ' + cBorder, borderRadius: '6px',
    rows: [{ cells: [{ text: 'No unusual options within filters', color: cText, padding: '8px', fontWeight: 'bold' }] },
           { cells: [{ text: 'Fetched: ' + fetchedN + ' • After filters: 0 • DTE ' + minDTE + '–' + maxDTE +
                            (include0DTE ? ' (0DTE on)' : ' (0DTE off)') + ' • MinSize ≥ ' + minSize +
                            ' • #TSBuild25', color: cText, fontSize: '11px', padding: '6px' }] }]
  });
  return { fetched: fetchedN, kept: 0, note: 'No data after filters' };
}

// -------- Aggregations --------
let totCallsVol = 0, totPutsVol = 0, totCallsPrem = 0, totPutsPrem = 0;

const byExpiry = {};  // bucket -> { vol,calls,puts,prem }
const byStrike = {};  // strike -> { vol,calls,puts,prem, dteMap:{} }

for (let i = 0; i < keep.length; i++) {
  const r = keep[i];
  // Totals
  if (r.type === 'CALL') { totCallsVol += r.size; totCallsPrem += r.premium; }
  else                   { totPutsVol  += r.size; totPutsPrem  += r.premium; }

  // Expiry bucket
  if (!byExpiry[r.bucket]) byExpiry[r.bucket] = { vol:0, calls:0, puts:0, prem:0 };
  const e = byExpiry[r.bucket];
  e.vol += r.size; e.prem += r.premium;
  if (r.type === 'CALL') e.calls += r.size; else e.puts += r.size;

  // Strike
  const k = String(r.strike);
  if (!byStrike[k]) byStrike[k] = { vol:0, calls:0, puts:0, prem:0, dteMap:{} };
  const s = byStrike[k];
  s.vol += r.size; s.prem += r.premium;
  if (r.type === 'CALL') s.calls += r.size; else s.puts += r.size;
  const b = r.bucket;
  if (!s.dteMap[b]) s.dteMap[b] = { vol:0, calls:0, puts:0, prem:0 };
  s.dteMap[b].vol  += r.size;  s.dteMap[b].prem += r.premium;
  if (r.type === 'CALL') s.dteMap[b].calls += r.size; else s.dteMap[b].puts += r.size;
}

// -------- Sentiment --------
const pcVol  = pcRatio(totCallsVol,  totPutsVol);
const pcPrem = pcRatio(totCallsPrem, totPutsPrem);
let sentiment = 'Neutral';
if (pcVol > 1.2 && pcPrem > 1.2) sentiment = 'Bearish';
else if (pcVol < 0.8 && pcPrem < 0.8) sentiment = 'Bullish';

// -------- Top Expiries --------
const expKeys = Object.keys(byExpiry);
expKeys.sort((a,b) => {
  if (rankBy === 'Premium') return byExpiry[b].prem - byExpiry[a].prem;
  return byExpiry[b].vol - byExpiry[a].vol;
});
const topExp = expKeys.slice(0, 5).map(bk => ({
  bucket: bk,
  vol: byExpiry[bk].vol,
  calls: byExpiry[bk].calls,
  puts: byExpiry[bk].puts,
  pc: pcRatio(byExpiry[bk].calls, byExpiry[bk].puts),
  prem: byExpiry[bk].prem
}));

// -------- Top Strikes --------
const strikeKeys = Object.keys(byStrike).map(x => parseFloat(x)).filter(x => isFinite(x));
strikeKeys.sort((a,b) => {
  const A = byStrike[String(a)], B = byStrike[String(b)];
  if (rankBy === 'Premium') return B.prem - A.prem;
  return B.vol - A.vol;
});
const topStrikesList = strikeKeys.slice(0, 10).map(st => {
  const rec = byStrike[String(st)];
  // dominant expiry bucket for this strike by premium
  let domBk = null, domPrem = -1;
  const dKeys = Object.keys(rec.dteMap);
  for (let i = 0; i < dKeys.length; i++) {
    const k = dKeys[i];
    const pv = rec.dteMap[k].prem;
    if (pv > domPrem) { domPrem = pv; domBk = k; }
  }
  return {
    strike: st,
    status: itmOtmStatus(st, spot),
    vol: rec.vol,
    calls: rec.calls,
    puts: rec.puts,
    pc: pcRatio(rec.calls, rec.puts),
    dom: domBk || '',
    prem: rec.prem
  };
});

// -------- Table builders --------
function headerCell(t) { return { text: t, backgroundColor: cHeader, color: cText, fontWeight: 'bold', padding: '6px' }; }
function cellTxt(t, bg) { return { text: t, color: cText, backgroundColor: bg ? bg : '', padding: '4px' }; }
function pcCell(v) {
  const val = (isFinite(v) ? v : 1).toFixed(2);
  let bg = cGrey;
  if (v > 1.2) bg = cRed;
  else if (v < 0.8) bg = cGreen;
  return { text: val, color: cText, backgroundColor: bg, padding: '4px' };
}

// nearest strike highlight
let nearestStrike = null;
if (topStrikesList.length > 0 && isFinite(spot)) {
  let bestDiff = Infinity;
  for (let i = 0; i < topStrikesList.length; i++) {
    const st = topStrikesList[i].strike;
    const d  = Math.abs(st - spot);
    if (d < bestDiff) { bestDiff = d; nearestStrike = st; }
  }
}

// -------- Panel Rows --------
const summaryRow = {
  cells: [
    { text: 'Sentiment', backgroundColor: cHeader, color: cText, fontWeight: 'bold', padding: '6px' },
    { text: sentiment, backgroundColor: (sentiment === 'Bullish' ? cGreen : sentiment === 'Bearish' ? cRed : cGrey), color: cText, fontWeight: 'bold', padding: '6px' },
    { text: 'P/C (Vol) ' + pcVol.toFixed(2), backgroundColor: (pcVol > 1.2 ? cRed : pcVol < 0.8 ? cGreen : cGrey), color: cText, padding: '6px' },
    { text: 'P/C (Prem) ' + pcPrem.toFixed(2), backgroundColor: (pcPrem > 1.2 ? cRed : pcPrem < 0.8 ? cGreen : cGrey), color: cText, padding: '6px' },
    { text: 'Calls ' + fmtInt(totCallsVol), color: cText, backgroundColor: cGreen, padding: '6px', fontWeight: 'bold' },
    { text: 'Puts ' + fmtInt(totPutsVol),  color: cText, backgroundColor: cRed,   padding: '6px', fontWeight: 'bold' },
    { text: 'Rank: ' + rankBy, color: cText, padding: '6px' }
  ]
};

// Top Expiries table
const expRows = [
  { cells: [ headerCell('DTE'), headerCell('Vol'), headerCell('Calls'), headerCell('Puts'), headerCell('P/C'), headerCell('Premium') ] },
  ...topExp.map(r => ({
    cells: [
      cellTxt(r.bucket),
      cellTxt(fmtInt(r.vol)),
      { text: fmtInt(r.calls), color: cText, backgroundColor: 'rgba(0,179,0,0.5)', padding: '4px' },
      { text: fmtInt(r.puts),  color: cText, backgroundColor: 'rgba(179,0,0,0.5)', padding: '4px' },
      pcCell(r.pc),
      cellTxt(fmtMoney(r.prem))
    ]
  }))
];

// Top Strikes table
const strikeRows = [
  { cells: [ headerCell('Strike'), headerCell('Status'), headerCell('Vol'), headerCell('Calls'), headerCell('Puts'), headerCell('P/C'), headerCell('Dom Exp (DTE)'), headerCell('Premium') ] },
  ...topStrikesList.map(r => ({
    cells: [
      {
        text: String(r.strike),
        backgroundColor: (nearestStrike !== null && r.strike === nearestStrike) ? cGoldBG : cRowBG,
        color: (nearestStrike !== null && r.strike === nearestStrike) ? cGoldTxt : cText,
        border: (nearestStrike !== null && r.strike === nearestStrike) ? ('1px solid ' + cGoldBdr) : '',
        padding: '4px', fontWeight: (nearestStrike !== null && r.strike === nearestStrike) ? 'bold' : 'normal'
      },
      cellTxt(r.status),
      cellTxt(fmtInt(r.vol)),
      { text: fmtInt(r.calls), color: cText, backgroundColor: 'rgba(0,179,0,0.5)', padding: '4px' },
      { text: fmtInt(r.puts),  color: cText, backgroundColor: 'rgba(179,0,0,0.5)', padding: '4px' },
      pcCell(r.pc),
      cellTxt(r.dom || ''),
      cellTxt(fmtMoney(r.prem))
    ]
  }))
];

// Footer
const footer = {
  cells: [{
    text: 'Fetched: ' + fetchedN +
          ' • After filters: ' + afterFilters +
          ' • DTE ' + minDTE + '–' + maxDTE + (include0DTE ? ' (0DTE on)' : ' (0DTE off)') +
          ' • MinSize ≥ ' + minSize +
          ' • Rank: ' + rankBy +
          ' • #TSBuild25',
    color: cText, fontSize: '11px', padding: '6px', colSpan: 8
  }]
};

// -------- Paint single unified panel --------
paint_overlay('Flowbot — Options Flow', { position: 'bottom_left', width: '86%' }, {
  background: cPanelBG,
  border: '1px solid ' + cBorder,
  borderRadius: '6px',
  rows: [
    summaryRow,
    { cells: [{ text: 'Top Expiries (by ' + (rankBy === 'Premium' ? 'Premium' : 'Volume') + ')', backgroundColor: cHeader, color: cText, fontWeight: 'bold', padding: '6px', colSpan: 7 }] },
    ...expRows,
    { cells: [{ text: 'Top Strikes (by ' + (rankBy === 'Premium' ? 'Premium' : 'Volume') + ')', backgroundColor: cHeader, color: cText, fontWeight: 'bold', padding: '6px', colSpan: 8 }] },
    ...strikeRows,
    footer
  ]
});

// -------- Return values for strategies --------
return {
  fetched: fetchedN,
  kept: afterFilters,
  sentiment: sentiment,
  pc_vol: pcVol,
  pc_premium: pcPrem,
  calls: totCallsVol,
  puts: totPutsVol
};
```

## Verbatim script 2 — Market Absorption & Efficiency Classifier (MAEC)

```javascript
describe_indicator('Market Absorption & Efficiency Classifier', 'overlay', {
  shortName: 'MAEC'
});

// ============================================
// INPUTS
// ============================================
const absorptionWindow = input.number('Absorption Window', 20, {min: 10, max: 50});
const efficiencyPeriod = input.number('Efficiency Period', 14, {min: 5, max: 30});
const volumeMultiple = input.number('High Volume Multiple', 1.5, {min: 1.2, max: 3.0, step: 0.1});
const exhaustionVolumeMultiple = input.number('Exhaustion Volume Multiple', 2.5, {min: 2.0, max: 4.0, step: 0.1});
const showAbsorptionLevels = input.boolean('Show Absorption Levels', true);
const paintCandles = input.boolean('Paint Candles', true);
const showDivergences = input.boolean('Show Volume Divergences', true);
const purpleSequenceMin = input.number('Purple Sequence Minimum', 2, {min: 2, max: 5});

// ============================================
// PROFESSIONAL COLOR PALETTE
// ============================================
const COLORS = {
  DEMAND_ABSORPTION: '#00FF88',      // Green - Institutional accumulation
  SUPPLY_ABSORPTION: '#0B3D91',      // Navy - Institutional distribution
  EFFICIENT_UP: '#00A8E1',           // Light blue - Smooth uptrend
  EFFICIENT_DOWN: '#BF00FF',         // Purple - Reversal warning zone
  CONSOLIDATION: '#FF6B35',          // Orange - High volume balance
  EXHAUSTION: '#FF003F',             // Red - Extreme exhaustion (rare)
  NEUTRAL: '#A0A0A0'                 // Gray - No edge
};

// ============================================
// CORE CALCULATIONS
// ============================================

// Calculate Volume-Weighted Average Price for period
function calculateVWAP(startIdx, endIdx) {
  let sumPV = 0, sumV = 0;
  for (let i = startIdx; i <= endIdx && i < close.length; i++) {
    const typicalPrice = (high[i] + low[i] + close[i]) / 3;
    const vol = volume[i] || 0;
    sumPV += typicalPrice * vol;
    sumV += vol;
  }
  return sumV > 0 ? sumPV / sumV : close[endIdx];
}

// Calculate price movement efficiency
function calculateEfficiency(idx, period) {
  if (idx < period) return 0;
  
  // Net price movement
  const netMove = Math.abs(close[idx] - close[idx - period]);
  
  // Sum of absolute movements
  let totalMove = 0;
  for (let i = 1; i <= period; i++) {
    totalMove += Math.abs(close[idx - i + 1] - close[idx - i]);
  }
  
  return totalMove > 0 ? netMove / totalMove : 0;
}

// Calculate average volume
function calculateAverageVolume(idx, window) {
  if (idx < window) return volume[idx] || 0;
  let avgVolume = 0;
  for (let i = 1; i <= window; i++) {
    avgVolume += volume[idx - i] || 0;
  }
  return avgVolume / window;
}

// Calculate average range
function calculateAverageRange(idx, period) {
  if (idx < period) return high[idx] - low[idx];
  let avgRange = 0;
  for (let i = 1; i <= period; i++) {
    avgRange += high[idx - i] - low[idx - i];
  }
  return avgRange / period;
}

// Detect volume absorption patterns
function detectAbsorption(idx, window) {
  if (idx < window) return { type: 'none', strength: 0 };
  
  const avgVolume = calculateAverageVolume(idx, window);
  const currentVol = volume[idx] || 0;
  const isHighVolume = currentVol > avgVolume * volumeMultiple;
  
  // Price metrics
  const range = high[idx] - low[idx];
  const body = Math.abs(close[idx] - open[idx]);
  const upperWick = high[idx] - Math.max(close[idx], open[idx]);
  const lowerWick = Math.min(close[idx], open[idx]) - low[idx];
  
  const avgRange = calculateAverageRange(idx, Math.min(14, idx));
  
  // Absorption patterns
  if (isHighVolume) {
    // High volume with small range = absorption
    if (range < avgRange * 0.7) {
      // Determine direction by close position in range
      const closePosition = range > 0 ? (close[idx] - low[idx]) / range : 0.5;
      
      if (closePosition > 0.7) {
        return { type: 'bullish_absorption', strength: currentVol / avgVolume };
      } else if (closePosition < 0.3) {
        return { type: 'bearish_absorption', strength: currentVol / avgVolume };
      } else {
        return { type: 'churning', strength: currentVol / avgVolume };
      }
    }
    
    // High volume with rejection wicks
    if (lowerWick > body * 2 && lowerWick > upperWick * 2) {
      return { type: 'bullish_absorption', strength: currentVol / avgVolume };
    } else if (upperWick > body * 2 && upperWick > lowerWick * 2) {
      return { type: 'bearish_absorption', strength: currentVol / avgVolume };
    }
  }
  
  return { type: 'none', strength: 0 };
}

// Volume price analysis for divergences
function volumePriceAnalysis(idx, period) {
  if (idx < period) return { divergence: false, type: 'none' };
  
  // Check for divergence
  const recentPriceMove = close[idx] - close[idx - Math.floor(period/2)];
  const recentVolTrend = volume[idx] - volume[idx - Math.floor(period/2)];
  
  // Bullish divergence: price down, volume up
  if (recentPriceMove < 0 && recentVolTrend > 0) {
    return { divergence: true, type: 'bullish' };
  }
  
  // Bearish divergence: price up, volume down  
  if (recentPriceMove > 0 && recentVolTrend < 0) {
    return { divergence: true, type: 'bearish' };
  }
  
  return { divergence: false, type: 'none' };
}

// ============================================
// ENHANCED STATE DETERMINATION
// ============================================

function determineMarketState(idx, absorption, efficiency, vpAnalysis, avgVolume, avgRange) {
  const currentVol = volume[idx] || 0;
  const currentRange = high[idx] - low[idx];
  const bodySize = Math.abs(close[idx] - open[idx]);
  const priceDirection = close[idx] > open[idx] ? 1 : -1;
  
  // First priority: Absorption patterns (highest reliability)
  if (absorption.type === 'bullish_absorption') {
    return 'DEMAND_ABSORPTION';
  } else if (absorption.type === 'bearish_absorption') {
    return 'SUPPLY_ABSORPTION';
  } else if (absorption.type === 'churning') {
    return 'CONSOLIDATION';
  }
  
  // Second priority: Efficiency patterns
  if (efficiency > 0.7) {
    return priceDirection > 0 ? 'EFFICIENT_UP' : 'EFFICIENT_DOWN';
  }
  
  // Third priority: HIGHLY SELECTIVE exhaustion detection
  // Only mark exhaustion with multiple confirmations
  if (efficiency < 0.2 && // Very low efficiency
      currentVol > avgVolume * exhaustionVolumeMultiple && // Extreme volume
      bodySize < avgRange * 0.3 && // Tiny body relative to average
      currentRange > avgRange * 1.5 && // Large range (wicks)
      vpAnalysis.divergence) { // Must have volume divergence
    return 'EXHAUSTION';
  }
  
  return 'NEUTRAL';
}

// ============================================
// MAIN ANALYSIS LOOP WITH PURPLE SEQUENCE
// ============================================

const marketState = [];
const absorptionLevels = series_of(null);
const efficiencyRatio = series_of(0);
const volumeDivergence = series_of(false);
const purpleSequence = series_of(0);
const absorptionZones = [];

let purpleCount = 0;
let maxPurpleStreak = 0;

for (let i = 0; i < time.length; i++) {
  // Calculate metrics
  const efficiency = calculateEfficiency(i, efficiencyPeriod);
  efficiencyRatio[i] = efficiency;
  
  const absorption = detectAbsorption(i, absorptionWindow);
  const vpAnalysis = volumePriceAnalysis(i, efficiencyPeriod);
  const avgVolume = calculateAverageVolume(i, absorptionWindow);
  const avgRange = calculateAverageRange(i, 14);
  
  // Determine market state
  const state = determineMarketState(i, absorption, efficiency, vpAnalysis, avgVolume, avgRange);
  marketState[i] = state;
  
  // Track purple candle sequences (EFFICIENT_DOWN)
  if (state === 'EFFICIENT_DOWN') {
    purpleCount++;
    purpleSequence[i] = purpleCount;
    maxPurpleStreak = Math.max(maxPurpleStreak, purpleCount);
  } else {
    // Reset counter but check if we just ended a significant streak
    if (purpleCount >= purpleSequenceMin) {
      // Mark the bar after purple sequence ends as potential reversal
      purpleSequence[i] = -purpleCount; // Negative to indicate sequence just ended
    }
    purpleCount = 0;
  }
  
  // Mark volume divergences
  if (vpAnalysis.divergence && showDivergences) {
    volumeDivergence[i] = true;
  }
  
  // Track absorption zones for support/resistance levels
  if (absorption.type !== 'none' && absorption.strength > 2 && showAbsorptionLevels) {
    if (absorption.type === 'bullish_absorption') {
      absorptionZones.push({
        index: i,
        price: low[i],
        type: 'support',
        strength: absorption.strength
      });
    } else if (absorption.type === 'bearish_absorption') {
      absorptionZones.push({
        index: i,
        price: high[i],
        type: 'resistance',
        strength: absorption.strength
      });
    }
  }
}

// ============================================
// ABSORPTION LEVEL MANAGEMENT
// ============================================

// Keep only the 5 most recent strong absorption zones
absorptionZones.sort((a, b) => b.index - a.index);
const recentZones = absorptionZones.slice(0, 5);

// Create series for absorption levels
const supportLevel1 = series_of(null);
const supportLevel2 = series_of(null);
const resistanceLevel1 = series_of(null);
const resistanceLevel2 = series_of(null);

const supports = recentZones.filter(z => z.type === 'support');
const resistances = recentZones.filter(z => z.type === 'resistance');

// Draw horizontal lines from absorption points
if (supports.length > 0) {
  for (let i = supports[0].index; i < time.length; i++) {
    supportLevel1[i] = supports[0].price;
  }
}
if (supports.length > 1) {
  for (let i = supports[1].index; i < time.length; i++) {
    supportLevel2[i] = supports[1].price;
  }
}
if (resistances.length > 0) {
  for (let i = resistances[0].index; i < time.length; i++) {
    resistanceLevel1[i] = resistances[0].price;
  }
}
if (resistances.length > 1) {
  for (let i = resistances[1].index; i < time.length; i++) {
    resistanceLevel2[i] = resistances[1].price;
  }
}

// ============================================
// CANDLE PAINTING
// ============================================

if (paintCandles) {
  const candleColors = [];
  
  for (let i = 0; i < time.length; i++) {
    switch(marketState[i]) {
      case 'DEMAND_ABSORPTION':
        candleColors[i] = COLORS.DEMAND_ABSORPTION;
        break;
      case 'SUPPLY_ABSORPTION':
        candleColors[i] = COLORS.SUPPLY_ABSORPTION;
        break;
      case 'EFFICIENT_UP':
        candleColors[i] = COLORS.EFFICIENT_UP;
        break;
      case 'EFFICIENT_DOWN':
        candleColors[i] = COLORS.EFFICIENT_DOWN;
        break;
      case 'CONSOLIDATION':
        candleColors[i] = COLORS.CONSOLIDATION;
        break;
      case 'EXHAUSTION':
        candleColors[i] = COLORS.EXHAUSTION;
        break;
      default:
        candleColors[i] = null;
    }
  }
  
  color_candles(candleColors);
}

// ============================================
// PAINT ABSORPTION LEVELS
// ============================================

if (showAbsorptionLevels) {
  paint(supportLevel1, {
    name: 'Primary Support',
    color: COLORS.DEMAND_ABSORPTION,
    style: 'line',
    width: 2,
    opacity: 0.6
  });
  
  paint(supportLevel2, {
    name: 'Secondary Support',
    color: COLORS.DEMAND_ABSORPTION,
    style: 'dotted',
    width: 1,
    opacity: 0.4
  });
  
  paint(resistanceLevel1, {
    name: 'Primary Resistance',
    color: COLORS.SUPPLY_ABSORPTION,
    style: 'line',
    width: 2,
    opacity: 0.6
  });
  
  paint(resistanceLevel2, {
    name: 'Secondary Resistance',
    color: COLORS.SUPPLY_ABSORPTION,
    style: 'dotted',
    width: 1,
    opacity: 0.4
  });
}

// ============================================
// ENHANCED SIGNAL DETECTION
// ============================================

// State signals
const demandAbsorption = series_of(false);
const supplyAbsorption = series_of(false);
const efficientUp = series_of(false);
const efficientDown = series_of(false);
const consolidation = series_of(false);
const exhaustion = series_of(false);

// Enhanced purple sequence signals
const purpleWarning = series_of(false);
const purpleReversal = series_of(false);
const purpleExtreme = series_of(false);

// Transition signals
const efficiencyBreakout = series_of(false);
const absorptionBreakdown = series_of(false);

for (let i = 1; i < time.length; i++) {
  const currentState = marketState[i];
  const prevState = marketState[i-1];
  
  // State signals (persistent)
  demandAbsorption[i] = (currentState === 'DEMAND_ABSORPTION');
  supplyAbsorption[i] = (currentState === 'SUPPLY_ABSORPTION');
  efficientUp[i] = (currentState === 'EFFICIENT_UP');
  efficientDown[i] = (currentState === 'EFFICIENT_DOWN');
  consolidation[i] = (currentState === 'CONSOLIDATION');
  exhaustion[i] = (currentState === 'EXHAUSTION');
  
  // Enhanced purple sequence signals
  if (purpleSequence[i] === purpleSequenceMin) {
    purpleWarning[i] = true; // Minimum sequence reached
  }
  
  if (purpleSequence[i] >= purpleSequenceMin + 1) {
    purpleReversal[i] = true; // Strong reversal signal
  }
  
  if (purpleSequence[i] >= 4) {
    purpleExtreme[i] = true; // Extreme oversold/reversal
  }
  
  // Check if purple sequence just ended (potential reversal point)
  if (purpleSequence[i] < 0 && Math.abs(purpleSequence[i]) >= purpleSequenceMin) {
    purpleReversal[i] = true; // Mark reversal at sequence end
  }
  
  // Efficiency breakout (transition signal)
  if ((currentState === 'EFFICIENT_UP' || currentState === 'EFFICIENT_DOWN') &&
      efficiencyRatio[i] > 0.8 && efficiencyRatio[i-1] < 0.5) {
    efficiencyBreakout[i] = true;
  }
  
  // Absorption breakdown (transition signal)
  if (currentState === 'EXHAUSTION' && 
      (prevState === 'DEMAND_ABSORPTION' || prevState === 'SUPPLY_ABSORPTION')) {
    absorptionBreakdown[i] = true;
  }
}

// ============================================
// REGISTER SIGNALS WITH PROFESSIONAL DESCRIPTIONS
// ============================================

// State signals
register_signal(demandAbsorption, '🟢 GREEN CANDLE - Demand Absorption');
register_signal(supplyAbsorption, '🔵 NAVY CANDLE - Supply Absorption');
register_signal(efficientUp, '🔷 LIGHT BLUE CANDLE - Efficient Uptrend');
register_signal(efficientDown, '🟣 PURPLE CANDLE - Efficient Decline');
register_signal(consolidation, '🟠 ORANGE CANDLE - High Volume Consolidation');
register_signal(exhaustion, '🔴 RED CANDLE - Extreme Exhaustion');


// Transition signals
register_signal(efficiencyBreakout, '⚡ Efficiency Surge - Directional Acceleration');
register_signal(absorptionBreakdown, '💥 Absorption Failure - Support/Resistance Break');
register_signal(volumeDivergence, '📊 Volume/Price Divergence - Trend Inconsistency');
```

## Verbatim script 3 — Turtle Trading Strategy (Long-Only)

```javascript
describe_indicator('Turtle Trading Strategy (Long-Only)', 'price', { mainColorInheritFrom: 'system_2_exit___20_day_low_' });
// ------------------------------- Inputs -------------------------------------------
const showSystem1   = input.boolean('Show System 1', true);
const showSystem2   = input.boolean('Show System 2', true);
const showAtrStop   = input.boolean('Show ATR Stop', true);
const showPyramids  = input.boolean('Show Pyramids', true);
const atrMult       = input.number('ATR Stop Multiplier', 2, { min: 0.1, max: 10 });
// Colours
const sys1EntryColor = input.color('System 1 Entry Color', '#00FFFF');
const sys2EntryColor = input.color('System 2 Entry Color', '#0066CC');
const sys1ExitColor  = input.color('System 1 Exit Color',  '#FF6B6B');
const sys2ExitColor  = input.color('System 2 Exit Color',  '#9370DB');
const atrStopColor   = input.color('ATR Stop Color',        '#FF00FF');
// ------------------------------- Fixed Turtle Params ------------------------------
const entryLen1   = 20;   // 20‑day high
const entryLen2   = 55;   // 55‑day high
const exitLen1    = 10;   // 10‑day low
const exitLen2    = 20;   // 20‑day low
const atrLen      = 20;   // ATR length
const pyramidStep = 0.5;  // in N units
const maxUnits    = 4;    // 1 + 3 adds
assert(close.length >= entryLen2, `Need at least ${entryLen2} bars for System 2 calculations`);
// ------------------------------- State --------------------------------------------
let state = {
  inTrade: false,
  system: 0,            // 1 or 2
  entry: 0,
  stop: 0,
  units: 0,
  nextAdd: 0,
  lastTradeWinner: false
};
// ------------------------------- Series Calculations ------------------------------
const chan20Hi = highest(high, entryLen1);
const chan55Hi = highest(high, entryLen2);
const chan10Lo = lowest(low,  exitLen1);
const chan20Lo = lowest(low,  exitLen2);
const atrN     = atr(atrLen);
const stopLine       = series_of(null);
const candleColors   = series_of(null);
const entryMarkers   = series_of(null);
const exitMarkers    = series_of(null);
// Scanner / strategy signals
const longBreakoutSignal  = series_of(false);
const pyramidAddSignal    = series_of(false);
const stopHitSignal       = series_of(false);
const channelExitSignal   = series_of(false);
const system1EntrySignal  = series_of(false);
const system2EntrySignal  = series_of(false);
const system1ExitSignal   = series_of(false);
const system2ExitSignal   = series_of(false);
const atrStopExitSignal   = series_of(false);
// ------------------------------- Main Loop ----------------------------------------
for (let i = Math.max(entryLen2, atrLen); i < close.length; i++) {
  const currentHigh  = high[i];
  const currentLow   = low[i];
  const currentClose = close[i];
  const currentAtr   = atrN[i];
  const prevChan20Hi = chan20Hi[i - 1];
  const prevChan55Hi = chan55Hi[i - 1];
  const prevChan10Lo = chan10Lo[i - 1];
  const prevChan20Lo = chan20Lo[i - 1];
  let exitTriggered     = false;
  let pyramidTriggered  = false;
  let entryTriggered    = false;
  let stopTriggered     = false;
  // ---------------- Exit Logic ------------------------------------
  if (state.inTrade) {
    // 1) ATR stop
    if (currentLow <= state.stop) {
      exitTriggered = true;
      stopTriggered = true;
      exitMarkers[i] = 'ATR';
      candleColors[i] = atrStopColor;
      stopHitSignal[i] = true;
      atrStopExitSignal[i] = true;
      state.lastTradeWinner = (currentClose > state.entry);
    }
    // 2) Channel exits
    else if (state.system === 1 && currentLow <= prevChan10Lo) {
      exitTriggered = true;
      exitMarkers[i] = 'S1X';
      candleColors[i] = sys1ExitColor;
      channelExitSignal[i] = true;
      system1ExitSignal[i] = true;
      state.lastTradeWinner = (currentClose > state.entry);
    }
    else if (state.system === 2 && currentLow <= prevChan20Lo) {
      exitTriggered = true;
      exitMarkers[i] = 'S2X';
      candleColors[i] = sys2ExitColor;
      channelExitSignal[i] = true;
      system2ExitSignal[i] = true;
      state.lastTradeWinner = (currentClose > state.entry);
    }
    // 3) Pyramid adds
    else if (showPyramids && state.units < maxUnits && currentHigh >= state.nextAdd) {
      pyramidTriggered = true;
      state.units += 1;
      // ---- Determine fill price for this add ----
      const fillPrice = (i + 1 < open.length) ? open[i + 1] : state.nextAdd;  // fallback if last bar
      // Re‑anchor stop 2 N below this fill
      state.stop = fillPrice - (atrMult * currentAtr);
      // Set up next add marker
      state.nextAdd = fillPrice + (pyramidStep * currentAtr);
      entryMarkers[i] = `+${state.units}`;
      candleColors[i] = (state.system === 1) ? sys1EntryColor : sys2EntryColor;
      pyramidAddSignal[i] = true;
    }
    // Maintain stop line if trade still live
    if (!exitTriggered) {
      stopLine[i] = state.stop;
    }
    // Reset state after exit
    if (exitTriggered) {
      state.inTrade = false;
      state.system  = 0;
      state.entry   = 0;
      state.stop    = 0;
      state.units   = 0;
      state.nextAdd = 0;
    }
  }
  // ---------------- Entry Logic -----------------------------------
  if (!state.inTrade && !exitTriggered) {
    // System 2 — 55‑day breakout (always allowed)
    if (currentHigh > prevChan55Hi) {
      const fillPrice = (i + 1 < open.length) ? open[i + 1] : currentHigh;
      entryTriggered  = true;
      state.inTrade   = true;
      state.system    = 2;
      state.entry     = fillPrice;
      state.stop      = fillPrice - (atrMult * currentAtr);
      state.units     = 1;
      state.nextAdd   = fillPrice + (pyramidStep * currentAtr);
      entryMarkers[i] = 'S2';
      candleColors[i] = sys2EntryColor;
      longBreakoutSignal[i] = true;
      system2EntrySignal[i] = true;
    }
    // System 1 — 20‑day breakout (skip after winner)
    else if (currentHigh > prevChan20Hi) {
      if (!state.lastTradeWinner) {
        const fillPrice = (i + 1 < open.length) ? open[i + 1] : currentHigh;
        entryTriggered  = true;
        state.inTrade   = true;
        state.system    = 1;
        state.entry     = fillPrice;
        state.stop      = fillPrice - (atrMult * currentAtr);
        state.units     = 1;
        state.nextAdd   = fillPrice + (pyramidStep * currentAtr);
        entryMarkers[i] = 'S1';
        candleColors[i] = sys1EntryColor;
        longBreakoutSignal[i] = true;
        system1EntrySignal[i] = true;
      } else {
        // Skip once after a winning trade
        state.lastTradeWinner = false;
      }
    }
    if (entryTriggered) {
      stopLine[i] = state.stop;
    }
  }
}
// ------------------------------- Plots --------------------------------------------
paint(showSystem1 ? chan20Hi : series_of(null), { name: 'System 1 Entry (20‑day high)', color: sys1EntryColor, style: 'ladder' });
paint(showSystem1 ? chan10Lo : series_of(null), { name: 'System 1 Exit  (10‑day low)',  color: sys1ExitColor,  style: 'ladder' });
paint(showSystem2 ? chan55Hi : series_of(null), { name: 'System 2 Entry (55‑day high)', color: sys2EntryColor, style: 'ladder' });
paint(showSystem2 ? chan20Lo : series_of(null), { name: 'System 2 Exit  (20‑day low)',  color: sys2ExitColor,  style: 'ladder' });
paint(showAtrStop ? stopLine : series_of(null), { name: 'ATR Stop Line', color: atrStopColor, style: 'ladder' });
color_candles(candleColors);
paint(entryMarkers, { style: 'labels_below', color: 'white', backgroundColor: 'transparent', name: 'Entry Markers' });
paint(exitMarkers,  { style: 'labels_above', color: 'white', backgroundColor: 'transparent', name: 'Exit Markers'  });
// ------------------------------- Signals ------------------------------------------
register_signal(pyramidAddSignal,   'Turtle Pyramid Add');
register_signal(system1EntrySignal, 'System 1 Entry');
register_signal(system2EntrySignal, 'System 2 Entry');
register_signal(system1ExitSignal,  'System 1 Exit');
register_signal(system2ExitSignal,  'System 2 Exit');
register_signal(atrStopExitSignal,  'ATR Stop Exit');
```
