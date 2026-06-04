# Flow / dealer-positioning services — research + dashboard-guidance spec (2026-06-04)

**Scope:** SpotGamma TRACE + HIRO, Unusual Whales modes, Menthor Q, Volland, Tier1Alpha,
OptionsDepth, GammaEdge/SPXGammaEdge, Tradytics, FlowAlgo, Cheddar Flow,
TradingVolatility.net — mechanics, documented trading guidance, academic evidence, and
**which signals are honestly reconstructible from our stack** (UW token + ORATS EOD +
Massive bars + capture store). Drives: (a) the SpotGamma-style dashboard v2 with a
**trading-guidance layer**, (b) feature candidates for the pre-registered 0DTE signal
study. Research input only — no thesis claims; nothing here advances anything.

**Method:** 5 parallel research streams over primary vendor docs + academic literature
(2026-06-04), plus **live probes of the operator's own UW access** (`get_option_trades`,
`get_interval_flow`; earlier: GEX by strike/expiry, market tide, max pain, dark pool,
candles). Vendor stats below are vendor backtests — quoted, not endorsed.

---

## 1. The one mental model

Every one of these products answers three questions about option dealers (who must hedge
mechanically): **(1) Regime** — are dealers net long gamma (their hedging *dampens* moves
→ range/mean-revert) or net short gamma (their hedging *amplifies* moves → trend)?
**(2) Levels** — at which strikes is hedging pressure concentrated (walls/magnets/pins)?
**(3) Flow** — which way is the option tape pushing dealers to hedge *right now*?
Everything else is presentation.

## 2. What each vendor actually computes

| Vendor / product | Core signal | Methodology claim | 0DTE-specific |
|---|---|---|---|
| **SpotGamma TRACE** | Intraday SPX strike-plot (GEX/OI) + time×strike heatmap with 3 lenses (gamma / delta-pressure / charm); Stability Gauge | Per-print real-time feed + proprietary **DDOI** dealer-inventory model. Index assumption: dealers **short puts, LONG calls**. "DDOI… we can only estimate it with modeling" | 0DTE toggle on strike plot; charm lens for EOD pin ("price moves toward zones where ± charm meet at EOD") |
| **SpotGamma key levels** | Call Wall (max call gamma strike), Put Wall (max put gamma), Key Gamma Strike (max combined, near spot), Zero Gamma (net-GEX zero cross), Vol Trigger (proprietary, below Zero Gamma), Combos (SPX+SPY aggregated, rank 1–5) | GEX = Γ×OI×100×Spot² per strike. Vendor backtest 2019–24: intraday high ≤ Call Wall **83%** of sessions (close below 88%); low ≥ Put Wall **89%** (close above 93%); 5-day realized vol 13% above Vol Trigger vs 18% below | Levels recomputed daily; TRACE shows intraday drift |
| **SpotGamma HIRO** | Rolling sum of **signed delta notional** per option trade (sign = aggressor side from vendor metadata; mid = neutral); SPY+ES+SPX+XSP aggregate; rolling windows 1m–1d (30m default, **1–5m recommended for 0DTE**); Next-Expiry (0DTE) line; put/call lines; retail line; proprietary down-weighting of pre-hedged upstairs blocks | "Model-free" aggressor flags from per-trade OPRA feed | 0DTE-flow-vs-price divergence ⇒ "revert to VWAP"; walls + HIRO flattening ⇒ top/bottom; **hard exit by 15:30 ET** for 0DTE |
| **UW (probed + docs)** | Market/sector/ETF Tide (net ask-side − bid-side premium, 1m); Net Prem Ticks (per-ticker, incl. `net_delta`); **greek-flow** (`/stock/{t}/greek-flow[,/{expiry}]`: per-minute dir delta/vega flow = HIRO-equivalent, pre-aggregated); **spot-exposures** (1-min GEX/VEX/CEX, OI- *and* volume- *and* directionalized-volume-based); GEX by strike/expiry (+charm/vanna); zero-dte net flow; flow alerts (sweep/floor/rules); per-trade tape w/ side tags; OI change; max pain; dark pool | GEX assumption **dealers short calls, long puts** (opposite of SpotGamma's index DDOI — documented disagreement worth remembering); side = bid/ask proximity, mid excluded | `/zero-dte` dashboard; `expiration=zero_dte` filter; per-expiry greek flow & spot-GEX; ticker GEX page shows a **"Volatility Regime: Dampening/Amplifying" badge + closest-levels-by-proximity + 0DTE GEX share + gamma decay ladder** (the guidance pattern to copy) |
| **Volland** | GEX/VEX/CEX from real-time OPRA per-trade reconstruction; **charm per HOUR** (changed from daily for 0DTE); claims 90%+ accuracy vs Cboe data (99% 0DTE) | Per-trade aggressor inference, not OI-sign; no direct dealer books (nobody has them) | Hourly charm = scheduled, clock-driven hedge drift into close |
| **SPXGammaEdge** | Net GEX tables + **OI-based vs volume-weighted GEX divergence** ("structural vs active positioning"); straddle-center tracking (vol-sellers' big ATM straddles = institutional expected range) | OI-sign, limitations stated openly; most transparent of the group | Entirely SPX/0DTE-focused |
| **OptionsDepth** | DepthView heatmap/3D of MM gamma/charm/vanna; Net vs **Flow mode** (change between two timestamps); customer-vs-MM split; **forward charm projection** | Claims "exchange-tagged" participant data | 1-min SPX updates (top tier); charm projection by remaining hours |
| **Menthor Q** | GEX levels pushed to chart platforms; 1D expected move; **Blind Spots** (levels from correlated assets: ES/VIX→SPX) | OI-sign | Dedicated 0DTE levels product |
| **Tier1Alpha** | Gamma Volatility Throttle: dealer gamma → realized vol → **vol-control-fund** equity flows (second institutional flow channel) | OI-sign + VCF AUM model | Aggregate only |
| **FlowAlgo / Cheddar / Tradytics** | Sweep/block tape reading, AI flow scores | Execution-pattern inference; no positioning model | Near-OTM short-DTE highlighting |
| **TradingVolatility.net** | GEX charts; skew-adjusted MM exposure (May 2025); per-quadrant charm/vanna tables; SPX 0DTE page; API → TOS/TradingView levels | Skew-adjusted OI-sign | Dedicated 0DTE chart |

## 3. Evidence grades (academic stream — what deserves study slots)

- **Tier A (peer-reviewed mechanism): signed options order flow / delta-hedging pressure.**
  Pan & Poteshman 2006 (RFS); Hu 2014 (JFE); Baltussen et al. 2021 (JFE) intraday momentum
  via hedging demand, Sharpe 0.87–1.73 across 60 futures markets. Caveat: documented at
  daily/last-30-min horizons; the minutes-horizon HIRO/tide use is **plausible-but-unproven**
  (no peer-reviewed intraday SPX test). → **Primary signal family** in the study.
- **Tier B (consistent evidence, regime not direction): dealer gamma sign/magnitude.**
  Barbon & Buraschi gamma fragility; Amaya/Garcia-Ares/Pearson/Vasquez 2025 (Cboe
  trade-level, true OMM flags): OMM 0DTE gamma usually **positive** → dampens vol (max
  daily vol impact 3.3pp ann., max 30-min 6.4pp); Beckmeyer et al. 2023: retail is net
  short 0DTE gamma → dealers long. Adams et al. 2024: 0DTE introduction *reduced* vol
  60–90bp. → **Conditioning/regime variable**, not a directional entry by itself.
- **Tier B− (working paper, 0DTE-relevant): charm flows near expiry** (Flynn 2024/25;
  Ni-Pearson-Poteshman 2005 expiration pinning is peer-reviewed). → Charm window features.
- **Tier C (no published validation): gamma-flip level as directional signal; max pain.**
  → Exploratory only, pre-registered as such.
- **Structural critiques to carry:** OI-sign ambiguity (SpotGamma and UW assume *opposite*
  dealer call inventories on indices!); dispersion books make net dealer gamma partly
  unknowable (Abdelmessih); dealers don't hedge naive BS delta (~10–20% delta error);
  volume/flow-based (taker-flow) GEX > OI-based GEX where side flags exist (Glassnode;
  Amaya). **Consequence: prefer UW's directionalized-volume spot-GEX variant alongside
  OI GEX, and treat all levels as estimates with an honesty banner.**

## 4. Reconstructibility from OUR stack (probed 2026-06-04)

**Live-probed with the operator's UW access (works today):**
per-trade prints with `delta`, `size`, `premium`, `nbbo_bid/ask`, side `tags`
(`ask_side`/`bid_side`, mid excluded) and bid/ask/mid/no-side volume splits
(`get_option_trades`); per-minute per-contract buckets with side-split volumes, greeks,
sweep/floor/multileg/cross decomposition, IV start/end (`get_interval_flow`); GEX by
strike/expiry incl. charm+vanna; market tide; max pain; dark pool prints; SPY candles;
0DTE chain. (Filter quirk noted: `ticker_symbol=SPXW` returned non-SPX rows — use
underlying `SPX` + expiry-date filters and verify per-call.)

**Vendor-documented REST, to wire in the dashboard/daemon (same token):**
`/stock/SPX/greek-flow` and `/greek-flow/{expiry}` (per-minute directionalized delta/vega
flow — **a pre-aggregated HIRO-equivalent, total and 0DTE-only**); `/stock/SPX/
spot-exposures[...]` (1-min GEX/VEX/CEX; OI / volume / **directionalized-volume** variants
— the OI-vs-flow divergence signal); `net-prem-ticks` (incl. `net_delta`);
`net-flow/expiry?expiration=zero_dte`; `flow-per-strike-intraday`; `oi-change`.
WebSocket channels (`gex_strike:SPX`, `option_trades:SPX`, `market_tide`) exist for a
post-MVP real-time upgrade. Massive adds deep SPY/I:SPX minute bars + (amended rule)
SPXW contract bars for backtests.

**HIRO-equivalent build (honest approximation):** per minute, Σ over prints/buckets of
`side_sign × delta × size × 100 × spot` (mid/no-side = 0), rolling 5/10/30-min windows,
lines: total, 0DTE-only, calls, puts. Differences vs real HIRO, to document on-panel:
~1-min granularity (not tick), no proprietary pre-hedged-block down-weighting, SPX-complex
only (no SPY/ES legs initially). Tide + net-prem-ticks corroborate. **Cannot rebuild:**
SpotGamma DDOI / Vol Trigger / Stability Gauge (proprietary), true dealer books (nobody
has them — Volland included), tick-level aggressor tape without the Advanced/WS feed.

## 5. Dashboard v2 — the guidance layer (spec)

Keep v1 panels (GEX by strike/expiry, walls, flip, tide, dark pool, max pain). Add:

1. **Regime engine** → badge `DAMPENING / AMPLIFYING / TRANSITION` (copy UW's pattern):
   sign + 30-day percentile of front-expiry net GEX; distance of spot to flip;
   **OI-GEX vs directionalized-volume-GEX divergence** (SPXGammaEdge idea via UW
   spot-exposures variants) → `TRANSITION` when they disagree. Show the disagreement
   honestly (SpotGamma vs UW dealer-sign conventions differ; we display both variants).
2. **Levels engine** → ranked magnet/wall list with confluence scores: call/put walls
   (all-expiry AND 0DTE-only), key gamma strike (max |combined| near spot), flip, max
   pain, SPY dark-pool clusters (SPX-equiv), prior-session H/L, KDE S/R from the tsp
   layer. Confluence = count of independent sources within ±0.05%.
3. **Flow engine (HIRO-equivalent)** → rolling signed delta-notional lines (5/10/30m;
   total + 0DTE + put/call split) from greek-flow (RT fallback: interval-flow/tide);
   **divergence detector**: price slope vs flow slope over the window → CONFIRMING /
   DIVERGING / FLAT; **flow-at-level state**: at a ranked level, is flow pressing into
   it or fading?
4. **Charm clock** → per-strike 0DTE charm (UW CEX by strike), hourly-decay framing
   (Volland), highlighted 14:30–15:30 pin window; projected EOD drift sign from net charm
   (OptionsDepth forward-projection idea).
5. **Playbook card (the "guiding for trading" part)** — deterministic mapping, advisory
   text + suggested hold tier + invalidation level; every card cites which signals fired:
   - `DAMPENING` + at wall/magnet + flow FLAT/DIVERGING → *fade toward Key Gamma Strike;
     5–10m hold; invalidate beyond wall ±0.05%* (SG: walls hold 83–89% per vendor stats).
   - `DAMPENING` + mid-range + flow CONFIRMING → *drift-follow to nearest magnet; 10–30m*.
   - `AMPLIFYING` + through flip/wall + flow CONFIRMING → *momentum scalp in flow
     direction; 10–30m; NO fading; trail, exit on flow flip*.
   - `AMPLIFYING` + flow DIVERGING → *stand aside (0DTE-flow-vs-price divergence ⇒
     VWAP-revert risk, SG); or revert-to-VWAP probe 5–10m, half size*.
   - `TRANSITION` (OI vs flow GEX disagree / spot at flip) → *no new positions until
     agreement; alert on resolution*.
   - **14:30–15:30**: charm-pin overlay active → pin-drift trades toward charm-meet zone.
   - **≥15:30 ET: POWER-HOUR MODE** (operator amendment 2026-06-04: "sometimes the best
     0DTE trades are done after 3:30" — overrides SpotGamma's blanket exit-only guidance).
     Gamma is at its maximum, so moves are violent both ways: trade WITH the flow state
     only when CONFIRMING (never fade AMPLIFYING moves late); pin-gravity fades toward the
     charm-meet/max-pain zone only when flow is FLAT; half size; hard time stop ≤10 min;
     limit orders only (spreads widen). The signal study pre-registers 15:30–16:00 as its
     own time-of-day window so this operator observation is adjudicated with data.
   - Risk strip (always on): spread-crossing cost estimate at current quotes; time-stop
     by hold tier {5,10,15,30,60m}; daily stop.
6. **Honesty banner** (permanent): "Dealer positioning is ESTIMATED from public data
   (OI-sign + side-tag assumptions; SpotGamma and UW assume opposite index call books).
   Vendor hit-rates are vendor backtests. These prompts are advisory and UNVALIDATED for
   our edge until the pre-registered 0DTE study passes; until then this dashboard is a
   decision aid, not a signal service."

## 6. Signal-study consequences (for the pre-registration)

Register as **primary family**: signed delta-notional flow (5/10/30m windows; total/0DTE/
put-call split; divergence vs price) — Tier A mechanism. **Conditioning variables**: net
front GEX sign/percentile, OI-vs-flow GEX divergence, distance-to-wall/flip/key-strike.
**Charm window family**: net 0DTE charm sign × time-of-day (14:30+). **Exploratory (label
as such)**: gamma-flip cross as directional trigger, max-pain drift, straddle-center
anchor, dark-pool level interactions. All under the existing rigor: bounded grids,
n_trials honesty, DSR at true trial count, spread-crossing costs, tiered validation.

## 7. Key sources (primary)

SpotGamma support center (TRACE manual PDF Jul-2024; HIRO, Aggressors, Rolling Window,
Key-Levels statistics, DDOI, Call/Put Wall, Vol Trigger, Zero Gamma, Combos articles);
UW API docs (`market_tide`, `greek_flow`, `spot_exposures*`, `net_prem_ticks`,
`net-flow/expiry`, `flow_alerts`, `oi_change`, websocket channels); Volland user guide
Jun-2024; SPXGammaEdge "Dealer positioning explained"; OptionsDepth feature pages;
Menthor Q guides; Tier1Alpha/Hedgeye; TradingVolatility charm/vanna pages.
Academic: Baltussen-Da-Lammers-Martens JFE 2021; Pan-Poteshman RFS 2006; Hu JFE 2014;
Ni-Pearson-Poteshman JFE 2005; Barbon-Buraschi SSRN 3725454; Amaya et al. (Cboe) 2025;
Adams-Fontaine-Ornthanalai SSRN 4881008; Beckmeyer-Branger-Gayda SSRN 4404704;
Dim-Eraker-Vilkov SSRN 4692190; Flynn SSRN 5054370; SqueezeMetrics GEX whitepaper 2017;
Moontower dealer-hedging critiques; Glassnode taker-flow GEX.

*Operator request 2026-06-04: "I want the dashboard to be guiding for trading as well —
research SpotGamma TRACE, HIRO and modes in Unusual Whales and any other flow service."*
