# TOS System Decks — Consolidated Extraction Memo

**Date:** 2026-08-01
**Status:** **PROPOSAL** (LOCK-040 D6.1, `optionsr_logs/decisions/LOCK-040_per_quant_charter.md:113-125`):
every numeric constant in this memo is **derived from the operator's source decks and
presented for operator confirmation** — nothing here sets an OrderSpec field, a sizing
multiplier, a risk limit, a gate threshold, or a gate-scored feature. Encoding specs below
are proposals; the operator sets the values that enter any spec/prereg.
**Scope:** consolidation of seven deck extraction reports (six extracted this intake; RAF Pro
deferred — see §RAF), cross-referenced against the live repo state with `file:line`
citations verified this session.

---

## 1. Source provenance

| System | File | SHA-256 | Class date | Pages |
|---|---|---|---|---|
| layup | `/Users/charleslyding/Downloads/layupSAT.pdf` | `9d8c4d30…50031af` | 2015-08-15 | 112 |
| weekly_wires | `/Users/charleslyding/Downloads/JC Weekly Wires - March 2022 - Class Slides.pdf` | `4ba1fad2…474f59e` | 2022-03-05 | 191 |
| tenx | `/Users/charleslyding/Downloads/10x Trade Formula Slides.pdf` | `9b842896…a0580aa` | 2017-08-26 | 133 |
| raf_full | `/Users/charleslyding/Downloads/RAF Pro Aug 28 2021 Sat Class.pptx.pdf` | `f134eb69…2edcebe` | 2021-08-28 | NOT READ (36 MB; deferred) |
| squeeze_ultra | `/Users/charleslyding/Downloads/Sat Feb 28 2026 Squeeze Ultra-1.pdf` | `164a9d13…494f15fe` | 2026-02-28 | 96 |
| true_momentum | `/Users/charleslyding/Downloads/2026 Sam True Momentum System Pro Class-1.pdf` | `8a9a0400…abb24676` | 2026-05-16 | 152 |
| monster_momo | `/Users/charleslyding/Downloads/Monster MOMO June 7 Class Slides-2.pdf` | `ca6aa71a…b3011fc` | 2025-06-07 | 119 |

SHA-256 list, verbatim from the session provenance file
(`scratchpad/deck_shas.txt`, stamped at extraction time):

```
9d8c4d3018904dbfd6bbf174717adf87e43cf43c46952ae326b37ccf250031af  /Users/charleslyding/Downloads/layupSAT.pdf
4ba1fad25462e0feeb537bc0faa1e24d61b2a0a77ccef93a1ee678502474f59e  /Users/charleslyding/Downloads/JC Weekly Wires - March 2022 - Class Slides.pdf
9b84289626b07f040dfeb710979c2250c43166ec08c6be926d2c2d107a0580aa  /Users/charleslyding/Downloads/10x Trade Formula Slides.pdf
f134eb69603d9de96567a9c8c9048e659b9a108cb9d2e31559df98e32edc9ebe  /Users/charleslyding/Downloads/RAF Pro Aug 28 2021 Sat Class.pptx.pdf
164a9d13af1470d5fb48293cfd39f473416692ccd20b0931e11e92fb494f15fe  /Users/charleslyding/Downloads/Sat Feb 28 2026 Squeeze Ultra-1.pdf
8a9a040053ecedfb6df8a69abe8992974efad2e66f220ab77a39a27eabb24676  /Users/charleslyding/Downloads/2026 Sam True Momentum System Pro Class-1.pdf
ca6aa71a92996143347baf05c24d399651c463d21a57ddc171cbf79e0b3011fc  /Users/charleslyding/Downloads/Monster MOMO June 7 Class Slides-2.pdf
```

**Governing doctrine for everything below:** LOCK-034 D2
(`optionsr_logs/decisions/LOCK-034_charter_v2.md:68-78`) — the seven systems encode as
deterministic rule-based **composite `system_score` primaries**; the 225 TOS + 112 TSP
indicator sub-parts are **meta-labeler confirmation features only** — they never originate
triggers. Multi-timeframe confirmation is a causal higher-TF pass joined as-of trade date
(same file, line 76-78). "10x ships as a shared breakout-quality filter feature, not a
sleeve" (line 78; restated `optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md:94`). Universe for
any new spec is **by policy** (`universe_policy: liquid_chain`), never a deck scan roster
(`optionsr_logs/decisions/SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10.md:75-88`); deck scan
constants are recorded as commentary/documentation. Prereg form and one-grid-per-spec
threshold policy: `feature_registry/strategy_charter_v2/README.md:17-47`.

**Repo indicator baseline (verified):** clean-room TOS layer = **14 classes / 232
sub-parts** (`src/optionsr/indicators/tos/__init__.py:46-61`;
`docs/indicators/catalog.md:1`, count history at `catalog.md:36-41`). TSP layer = **8 OHLCV
classes** + 2 as-of data-display components (`src/optionsr/indicators/tsp/__init__.py:52-62`).
Plainly-named roster addition outside both batches: `PriceChannels` (21d/252d channel-%,
`src/optionsr/indicators/price_channels.py:1-32`, LOCK-034 D9 authorization per
`LOCK-034_charter_v2.md:160-170`). Note a **doc-count drift**: CLAUDE.md and LOCK-034 D9
say 13 TOS/225; `catalog.md:1` says 14/232 (current, after `both_fired` 2026-07-30 and
`MovAvgExponential` 2026-07-31); `docs/indicators/META_LABEL_FEATURE_CATALOG.md:27,45,89`
still says 13 families/212 + 8/110 (extraction dump of 2026-06-07 — stale). Reconciliation
of the meta-label catalog is outstanding work, flagged here, not performed.

---

## 2. Per-system sections

### 2.1 layup (Layups & Slam Dunks, 2015-08-15)

**Trigger / timeframes (deck):** location gate = price in the ≥90th percentile of its
21-day/252-day channel for longs, ≤10th for shorts (s81); 95% of BOTH channels =
power confluence (s61); mid-channel squeezes fizzle (s54, 68-70). Arming is MOOT without
the intraday volume trigger: cumulative volume-by-time-of-day >100% of its 15-day average
at the same clock time (s62, 84, 93; AZO fired at Vol% 115, s93). Squeeze is a bonus, not
required (s91, 93). Hierarchy: daily 21d/252d channels locate, weekly/daily squeeze gives
potential, 78-min (105/21-bar channels) times, 512-tick can trigger the entry itself
(s64-67, 93, 99). Late continuation entries valid on the volume trigger (s63).

**Exit (deck):** GTC "LHF" sell placed at entry (s95, 97); 1/2 off same day, 1/4 next
day, 1/4 runs (s110); sell into prior resistance, not through highs ("ebb not flow",
s33-35, 99); hold remainder only while intraday Vol% stays above average — back to
average = flat (s112); stop ≈ 2% equity (40% option stop on the 5% allocation, s109);
explicit time limit, 1-3 days (s2, 34).

**Structure + DTE (deck):** deep-ITM long calls/puts ~delta 77, **20-40 DTE** despite the
1-3-day hold (s47, 96); never 1-3 DTE. Contrast structures (diagonal + short put vertical)
are the "normal" book, not the layup (s96, 98).

**Universe/scan (deck):** no numeric filters anywhere — a personal ~220-name watchlist +
indices + futures on RadarScreen columns {252d channel %, 21d channel %, squeeze status,
Vol%} sorted descending (s78-80, 91).

**Frequency (deck):** no signal-rate numbers; explicitly low frequency ("90% cash half
the time," s108).

**REPO STATUS — unencoded (no sleeve).** No `sleeves/H1/layup*` exists
(`src/optionsr/sleeves/H1/` contains only `__init__.py` — verified `ls` 2026-08-01).
RESTRUCTURE_PLAN books Layups in H1, second encode wave
(`optionsr_logs/RESTRUCTURE_PLAN_2026-06-09.md:47, 93`). Component twins:
- Channel %: **`PriceChannels`** windows (21, 252), primary = `pct_21`
  (`src/optionsr/indicators/price_channels.py:15-32`; decision record cited at `:10-11`,
  closes import-audit Gap 4). Already consumed by the dashboard
  (`src/optionsr/dashboard/backend/agents/technical.py:29,102,134`).
- Squeeze bonus: `SqueezeUltra.squeeze_type`/`histogram`
  (`src/optionsr/indicators/tos/squeeze_ultra.py:120-145`).
- Intraday Vol% (**the arming trigger**): **MISSING** — `RvolByTime` is Group-3 QUEUED,
  not built (`docs/indicators/META_LABEL_FEATURE_CATALOG.md:58-68`; probes: `find`
  basename/dir + `grep -RHn` for `RvolByTime|VolAvgPct|intraday_vol|relative_volume`
  across `src/ tests/ scripts/ docs/` return only the 0DTE golden ThinkScript comment
  `tests/zero_dte/golden/marketstate_sample.ts:70-74`, which is not an indicator).
- TTM Channel Pct on 78-min (105/21 bars): missing with the rest of the intraday lane.
- Fib .786 gate / 127.2-161.8 targets: **no fib retracement/extension engine** (§4).

**LAKE FEASIBILITY:** *Encodable-now lane (degraded, daily):* PriceChannels percentile
gate + EOD full-day volume ratio proxy (e.g., volume vs SMA-50, already a
MomentumContinuation sub-part, `docs/indicators/catalog.md:64`) + optional squeeze bonus,
expressed as deep-ITM long call 20-40 DTE priced off EOD ORATS chains, exits at next-EOD
marks. Honest caveat: the deck's edge claim lives in *seeing the volume surge intraday
and de-risking same-day* — an EOD sim cannot test that; the daily variant is a different,
weaker hypothesis and should be preregistered as such. *Infeasible lane:* faithful
intraday arming (minute bars DO exist 2016-07-05+ —
`config/data_coverage.yaml:459-472` — so RvolByTime is buildable), but same-day
intraday **option** fills/scale-outs are not simulable on EOD ORATS chains. Signal-side
buildable, execution-side not.

---

### 2.2 weekly_wires (Quant Pivots & Weekly Wires, 2022-03-05)

**Trigger / timeframes (deck):** level engine = per-period open, mean-high (H1), mean-low
(L1), ±1 SD (H2/L2), 30-period averaging, independent up/down (s101-108). Rule table keyed
on {21-EMA regime × level touched}: above weekly 21 EMA → sell ATM PCS on initial tests of
weekly/monthly L1/L2, 15-30 DTE (s126-127); below → ATM CCS into H1/H2 (s135); condor in
downtrend = put leg at L2, call leg at H1 (s141). Hierarchy: monthly levels ↔ weekly
chart/EMA; weekly levels ↔ daily; daily-or-below levels NOT for credit spreads (s128, 134).

**Exit (deck):** GTC buy-back at 80% of max profit placed at entry (credit × 0.20); out by
Wednesday of expiration week / 3 DTE; never hold to expiration (s125, 151). Debit spreads:
70% of width; butterflies: target hit is enough; long options: half off at H1/L1 + 25%-of-
expiry time stop (s151, 66). Portfolio: trailing 5% NLV hard stop, daily recompute (s58-60).

**Structure + DTE (deck):** ATM credit spreads (sell Δ50 / buy Δ30), 15-30 DTE (s71, 124,
127, 132); iron condors (2-10 DTE examples, s138-139); butterflies ~30 DTE or quarter-end
(s143-149); 1256 index preference (s75).

**Universe/scan (deck):** **no scanner config, no filter values, no result counts** —
"levels particularly effective against broad indexes. SPY, SPX, ES" (s36); universe is
discretionary index-first.

**Frequency (deck):** level-hold odds are the deck's evidence base — e.g., SPX weekly
close<L2 7.3% (41 periods, s31); ES close<L2 6% (s35); SPX daily inside H2/L2 81.1%
(359 days, s98); 80/20 chop/trend base rate (s62).

**REPO STATUS — ENCODED (H2).** Etched charter
`feature_registry/strategy_charter_v2/H2/weekly_wires.yaml` (grid `[50,55,60,65,70]`
`:57`, `universe_policy: liquid_chain` `:42`, structures PCS-primary `:71`); live spec
`src/optionsr/sleeves/H2/weekly_wires/spec.yaml`; score components consume clean-room
`QuantPivots` WEEK+MONTH and the weekly-EMA primitive
(`src/optionsr/sleeves/H2/weekly_wires/features.py:56-57, 178-180`). QuantPivots twin is
chartered WEEK|MONTH|QUARTER (`docs/indicators/catalog.md:63`).
**DECK↔REPO DIVERGENCES (for operator):**
1. Deck sells the credit spread **ATM (Δ50/Δ30), 15-30 DTE** (s71, 127); the encoded
   seed-table overrides are **Δ30/Δ15, 7-14 DTE band, target 10**
   (`weekly_wires.yaml:62-67`). The etch's own comment attributes the 7-14 band to the
   "out by Wednesday" weekly tenor; the deck's explicit DTE pin is 15-30. Operator call:
   keep the etched values (amendment discipline applies) or queue a variant; this memo
   only flags the delta.
2. Deck's touch/close **hit-rate statistics banner** (the "join the machines" odds) has
   no twin: `QuantPivots` exposes levels + generating stats (`ave_up/down`, `up_sd/down_sd`
   — `docs/indicators/META_LABEL_FEATURE_CATALOG.md:37` row) but no touch/close rate
   columns (§4).
3. 80%-buyback + Wednesday exit are in the etched `exit_policy` text but explicitly NOT
   simulated (`weekly_wires.yaml:77-82` HONEST NOTE) — trader-agent layer (LOCK-034 D6,
   `LOCK-034_charter_v2.md:123`).

**LAKE FEASIBILITY:** *Encodable-now (already encoded):* weekly/monthly L1/L2 first-test
PCS on daily bars + EOD chains — the live campaign lane. Level persistence stats
(touch/close rates) are computable from daily bars for the score/meta-features. *Infeasible:*
2h/daily "day-trading levels" lanes, the mid-week 80% buyback and Wednesday-noon exits as
actual fills (EOD marks only — already disclosed in the etch), 2-DTE condor examples at
intraday entry prices.

---

### 2.3 tenx (10x Trade Formula, 2017-08-26)

**Trigger / timeframes (deck):** Setup #1 = 10X bar state machine (DMI14/ADX14>20 color
logic, s25, 36, 39): entries only at **transition points** (yellow→green buy, yellow→red
short, s79, 82); conviction = volume ≥50% above 20-bar average (s48); yellow = NO-GO for
direction (s25, 53); expected-move/DTE matching rule (s57-62). Setup #2 = DMI Explosion
convergence: DMI+ crosses DMI− within 2 bars, ADX>19.9 within 5 bars,
DMI_Oscillator(10) zero-cross, StochasticFast(90,10,8,3) extreme-as-continuation,
10/20-day channel convergence, TTM_Trend already aligned (s112-121, 125). Hierarchy:
weekly context → daily conditions/entry → 78-min management (s128-129); EOD scan cadence.

**Exit (deck):** first bar-color change = exit (s53-54, 72); initial stop = daily ATR(14)
(s80-81); EMA ladder 89 initial / 55 trailing (s99); squeeze profits at 4 and 8 bars
(s100); DMI-Explosion runner trails 10-period lows on 78-min (s129-130); 2-day time stop
(s133); no earnings holds (s67).

**Structure + DTE (deck):** momentum entries = stock or ~Δ70 ITM call (s55, 63);
DMI Explosion = Δ50-20, ≥2 weeks DTE "more is better" (s131), or short-premium
alternatives (s132); yellow-bar chop = sell spreads/condors (s25, 53).

**Universe/scan (deck — fully specified):** TOS Stock Hacker, all optionable, **Last ≥
$20.00, Volume ≥ 100,000, Market Cap ≥ $600M**, custom study `DIPlus() crosses above
DIMinus() within 2 bars` AND `ADX() > 19.9 within 5 bars` AND StochasticFast extreme →
**56 results**; gap-up refinement → 8 (s123, 125, 127). EOD run (s128).

**Frequency (deck):** 56/8 scan hits on the demo day; squeeze "75%" and 300-1500% claims
are unaudited vendor assertions with no population stated.

**REPO STATUS — encoded as a FEATURE, not a sleeve (by doctrine).** LOCK-034 D2
(`LOCK-034_charter_v2.md:78`) and `RESTRUCTURE_PLAN_2026-06-09.md:94` fix 10x as a shared
breakout-quality filter feature. Twin: `TenXBars` with the deck's exact constants —
DMIlength=14, ADXThreshold=20, volumeAvg=20, volumePct=50
(`docs/indicators/catalog.md:65`; class at `src/optionsr/indicators/tos/__init__.py:36,52`)
— including `volume_pct`/`volume_strength` sub-parts (the ST_VolumeStrength twin,
`META_LABEL_FEATURE_CATALOG.md:33` row). Setup #2 components: DMI/ADX + `stochastic_full`
primitives exist (`catalog.md:47-57`); **`DMI_Oscillator(10)` and `TTM_Trend(6)` have no
twin** (probes in §4); 10/20-day channel convergence is expressible via `PriceChannels`
windows or TSP `Turtle` `chan20_hi`/`chan10_lo` (`META_LABEL_FEATURE_CATALOG.md:50`).

**LAKE FEASIBILITY:** the deck report is right that the DMI-Explosion scan is
**reproducible from daily bars alone** — encodable now as a feature column set (and, if
the operator ever re-charters it as a sleeve, as a daily-trigger campaign with ≥2-week
DTE structures on EOD chains). The 78-min management/trailing lane and tick-chart entries
are infeasible on EOD options data; minute bars (2016-07-05+) could support signal-side
research only. Making 10x a sleeve would require amending LOCK-034 D2 — operator-only.

---

### 2.4 squeeze_ultra (Squeeze Ultra, 2026-02-28)

**Trigger / timeframes (deck):** trade ONLY "ideal" squeezes ("the ONLY QUESTION",
s47-49); entry = pullback into the 8/13/21-EMA green zone with laddered GTC limits +
low-balls (s51-56); multi-TF labels (M/W/4D/3D/2D) give context; Early In/Out dots give
pre-fire warning (s61-63); average squeeze 8-10 bars (s14, 17).

**Exit (deck):** 1/3 at 1.5 ATR; 1/3 at 2.5 ATR or 1.618 extension, whichever first;
last 1/3 on the 2-bar momentum-histogram color flip (s60, 64-67); invalidation =
conditions-no-longer-true, scratch on re-entry into the green zone rather than fixed stops
(s51, 69-71).

**Structure + DTE (deck):** stock; slightly-ITM long call ≥30 DTE (ok to 60), example Δ70
(s52, 56); OTM call debit spread 30 DTE buy Δ40 / sell Δ20 (s52); ATM PCS 30 DTE (s52).

**Universe/scan (deck):** TOS "Squeeze 10% of 60 day highs" — **All Optionable ∩ Weeklys,
exclude none**, daily squeeze condition + within-10%-of-60-day-high → **39 results**
(s12); the three stock-filter slider values are obscured by an overlay in the deck (NOT
extractable — do not invent them).

**Frequency (deck):** 39 raw scan hits; ~1 ideal squeeze per 8-12 months per daily name
(TSLA 1 in 8 months s47-48; MSFT 1/year s50); SPX daily stats label: 37 squeezes, 27
fired long, ave post-squeeze run 7 bars / 2.02% (s68).

**REPO STATUS — ENCODED (H3), source-verified.** Etched charter
`feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml` (grid `[50,55,60,65,70]`
`:57` after the 2026-06-12 amendment; `universe_policy: liquid_chain` `:40`;
debit-vertical primary Δ40/Δ20 DTE 30 via seed-table overrides, `:58-70` comments);
score = squeeze-release 0.40 + EmaFibStack `zone_8_13_21` trend alignment 0.30 + ATR
zone (`src/optionsr/sleeves/H3/squeeze_ultra/features.py:13-14, 39-41, 132-133`).
**CONFLICT RESOLVED IN REPO'S FAVOR:** the deck report states ST_SqueezeUltra's "ideal"
internals are proprietary/undisclosed in the deck. True for the deck — but the repo holds
the operator-supplied **verbatim ThinkScript source**, and the clean-room twin implements
it: `idealSqueeze = isBullish and isslopingUp and squeezeType == 2`
(`src/optionsr/indicators/tos/squeeze_ultra.py:37` docstring, computed at `:210-211`);
LOCK-034 D9 records "operator-supplied Squeeze Ultra source (verbatim match)"
(`LOCK-034_charter_v2.md:163-165`). No re-derivation needed.
**Parameter note:** deck chart headers show classic `TTM_Squeeze` length 20; the Squeeze
Ultra script's internal histogram uses **length 21** (`squeeze_ultra.py:30`;
`catalog.md:61`). Both are correct for their respective studies — encodings must not
conflate 20 (classic) with 21 (Ultra internal).
**Gap vs deck:** ATR scale-out ladder + conditions-stop are etched as text but not
simulated (`squeeze_ultra.yaml:73-80` HONEST NOTE); the 2.5-ATR stretch band
(`ST_MTF_KeltnerHedge`, `HtfKeltner`) has no twin — SqueezeUltra Keltner mults are
1.0/1.5/2.0 (`catalog.md:61`), the 2.5 band is missing (§4). Early In/Out PRO (7,9): no
twin, no source (§4).

**LAKE FEASIBILITY:** already running as a daily EOD campaign lane (pilot
CAMP-fe4072a48b4842b5 referenced in the etch, `squeeze_ultra.yaml:58-63`). Intraday
auto-timeframe behavior of the vendor tool and the GTC ladder fills are not simulable on
EOD chains — disclosed. Nothing new required.

---

### 2.5 true_momentum (TrueMomentum Evolution / TMS Pro, 2026-05-16)

**Trigger / timeframes (deck):** regime first (TM fast/slow, 70/50/30 lines, s39-49);
HiLo Elite thrust when TM is neutral (s68-82); every entry needs **L.M.T.** — Level
(SwingLevels/MAs/optional overlays), Momentum shift, Trigger (close through level, HiLo
thrust with trend, close above high-of-low-bar, MA cross on lower TF) (s105-108). Score
bubbles: Trend Buy at total_score>95 in a 0.33·ATR(14) zone near the 10EMA; 75-94 in a
0.45·ATR zone near the 20EMA; reversal transitions per the printed code (s85, 94-97).
Anchor TF sets bias, one TF down times (W→D swing; 15m→5m day) (s102-103). TM repaints
intra-bar — candle close is key (s98-99).

**Exit (deck):** setup-invalidation primary ("only one reason to exit", s116); ATR
trailing stop modified/10/3.1/exponential (s51, 88); targets = prior swings, fib
extensions, MAs (s115); extremes → tighten stops (s47-48, 79).

**Structure + DTE (deck):** full alignment → Δ70 calls/puts at **45 or 21 DTE** (the only
explicit DTE pins, s121, 123), debit spreads Δ50-70/Δ30-20; messy/neutral → credit
spreads ("bread & butter"), ITM flies, condors (s122); day-trade lane = 0DTE/weeklys
(s118). Sizing 2-5% NLV (s124).

**Universe/scan (deck):** **no numeric filter values or result counts printed** — scanner
deferred to the vendor's shared ToS files (s127, 129); doctrine = liquidity-first,
Index>Sector>Stock top-down (s125, 136-137).

**Frequency (deck):** Momo* "somewhat rare"; Extreme "rare"; redlining "very rare"
(s46-48); HiLo Extreme rare (s79).

**REPO STATUS — components fully built, sleeve unencoded.** No `sleeves/H3/true_momentum`
(H3 holds only `squeeze_ultra` — verified `ls`). Booked H3, second wave
(`RESTRUCTURE_PLAN_2026-06-09.md:49, 93`). Twins, all in ALL_INDICATORS
(`src/optionsr/indicators/tos/__init__.py:46-61`): `TrueMomentum` (31 sub-parts incl.
trap/divergence taxonomy), `TrueMomentumScore` (38 sub-parts incl. the seven `*_part`
votes and `total_score`), `HiLoElite` (16 incl. `thrust`, `slingshot`, `confirmed`),
`SwingLevels` (causal-deviation twin — pivots confirm only after `lookForward` elapses,
`docs/indicators/catalog.md:81-88`), squeeze via `SqueezeUltra`, ATR trail via
`_primitives.atr_trailing_stop` factor 3.1 (`catalog.md:56`), MAs via
`SamCloud`/`MovAvgExponential`/TSP `MaLines`. Leak-free weekly HTF cadence is already
solved and golden-pinned (`catalog.md:89-101`). Deck caveats already institutionalized:
trap/divergence labels INERT (deck s52, 54), repaint-until-close handled by the
completed-period discipline.

**LAKE FEASIBILITY:** *Encodable now:* daily/weekly swing lane — TM regime + score-zone
entry as the composite primary, Δ70 45/21-DTE longs or credit spreads per vol regime, on
EOD chains. The score's entry zones (0.33/0.45 ATR bands) are computable at EOD closes.
*Infeasible:* the 0DTE/day-trade lane and sub-15m "expert mode"; VWAP/SpotGamma/internals
overlays (no lake source; optional in deck).

---

### 2.6 monster_momo (Monster MOMO, 2025-06-07)

**Trigger / timeframes (deck):** swing lane = DAILY `ST_MomentumContinuation` ("rare —
pay attention") then drop to 30M and enter on GBTS (grey bars to support: pullback to
8-21 EMA / 50-61.8% fib pocket while the higher TF stays MOMO) (s20, 23, 27, 83-85);
30M is THE key intraday TF; favorite = squeeze that turns into MOMO (s91); EMA8 rising =
entry filter.

**Exit (deck):** trail the 21 EMA; the REVERSAL arrow is the exit (waiting for an
opposing continuation gives up the move) (s18-19, 67, 70, 80); intraday: 8EMA flattens +
price below 8EMA + reversal arrow. MomentumReversal is SETTLED as both exit signal AND
standalone reversal-entry trigger with its own SellScan (s70, 101), requiring prior
monster momentum (s68).

**Structure + DTE (deck):** single-name swing = short-DTE long calls + ~1-week OTM debit
spreads (TSLA); reversal debit spreads ~8 DTE held into next week (COIN $5.25); swing DTE
band ~2-10 trading days; index day-trade lane = 0DTE SPX PCS/CCS + butterflies
(s61, 63-64, 73, 105, 108, 112).

**Universe/scan (deck):** `ST_MomentumContinuation()` Daily, intersect Weeklys; **min
price $20, min daily volume 1M, min mcap $1B, all-optionable → ~72 hits** (41
weeklys-intersect; reversal SellScan ~20; weekly-TF ~97; monthly-TF ~6 = biggest trades)
(s28, 37, 42, 44, 99, 101). Volume filter OFF for indices (s10); biggest movers usually
<10M shares (s34-35).

**Frequency (deck):** daily MC "rare"; scan-day counts above are the only rates given.

**REPO STATUS — components built (freshest in the layer), sleeve unencoded.** No
`sleeves/H1/monster_momo` (H1 empty of systems — verified `ls`); booked H1, after
Phase 2.3 (`RESTRUCTURE_PLAN_2026-06-09.md:48, 82-83, 93`). Twins:
`MomentumContinuation` (incl. the `both_fired` disambiguation series added 2026-07-30,
`src/optionsr/indicators/tos/momentum_continuation.py:84, 227`), `MomentumReversal`,
squeeze via `SqueezeUltra`, and `MovAvgExponential` whose **default length=8 is the
operator-confirmed Monster-MOMO deck constant** with the `above_rising` entry-filter
sub-part (`src/optionsr/indicators/tos/mov_avg_exponential.py:25-27, 55, 94`; roster
addition note `src/optionsr/indicators/tos/__init__.py:44-45`). Missing: the 50-61.8%
**fib pocket** for GBTS (no fib engine, §4); the 30M GBTS mechanics themselves.

**LAKE FEASIBILITY:** *Encodable now:* the swing lane on daily bars — daily MC trigger ×
EMA8 `above_rising` filter × squeeze-context feature, 2-10-day holds in short-DTE debit
verticals (~8 DTE) priced off EOD chains. Entry approximation: EOD close of trigger day
(the 30M GBTS pullback becomes a next-day-limit/at-close convention the operator picks).
*Infeasible:* the 30M GBTS timing as actually taught, and the 0DTE SPX index lane (no
intraday chains; 0DTE line is separately paused).

---

### 2.7 raf_full (RAF Pro) — **DECK EXTRACTION PENDING — operator reminder logged 2026-08-01**

**Source:** `/Users/charleslyding/Downloads/RAF Pro Aug 28 2021 Sat Class.pptx.pdf`,
sha256 `f134eb69603d9de96567a9c8c9048e659b9a108cb9d2e31559df98e32edc9ebe`, 36 MB — the
largest deck. NOT extracted this session: operator deferred after two credit-exhaustion
failures mid-read (each retry restarts from page 1). Reminder recorded at
`PROGRESS.md:13013` (SESSION-26 addendum 6). **The deck audit re-runs when the operator
green-lights it** (the workflow resume re-uses all cached extractions and appends the
section here). No LLM re-attempted the read for this memo, per directive.

**REPO STATUS (what exists today, unaudited against its source deck):** raf_full is
**ENCODED (H2)** from the 2026-06-09 import audit's deck rules: etched charter
`feature_registry/strategy_charter_v2/H2/raf_full.yaml` — grid `[50,55,60,65,70]` (`:58`),
`universe_policy: liquid_chain` (`:48`), primary OTM call debit Δ30/Δ10 DTE 10-20 band
target 15 via seed-table overrides (`:59-68` comments), exit text = half off at the 21 EMA
reversion target, remainder toward +1 to +2 ATR (`:72-77`, not simulated per HONEST NOTE).
Trigger doctrine per the etch header: extreme-exhaustion BUY = Green Ready + Green Aim +
oscillator ≤ −1.2 + buy arrow with NO squeeze present; textbook setup scores 95,
reachability CI-pinned (`raf_full.yaml:1-25`). Score components consume `ReadyAimFire`
(ProLength=28, OB/OS=1.2 — `docs/indicators/catalog.md:62`) and `SqueezeUltra.squeeze_type
== 0` as the no-squeeze leg (`src/optionsr/sleeves/H2/raf_full/features.py:9, 25, 45-46,
145-146`). RAF-fast (H1 short-hold variant) is chartered as a separate future PR
(`raf_full.yaml:20-21`).

**LAKE FEASIBILITY:** the encoded daily lane runs on EOD data today. Whether the deck
contains additional lanes (intraday, sell-side mirror parameters, scan constants) is
unknown until extraction; this memo makes no claims from the unread deck.

---

## 3. Cross-system map

**Shared components (one build, many consumers):**
- **Squeeze family** — appears in all seven decks, in three roles: core trigger
  (squeeze_ultra), bonus/companion (layup s91, tenx s82-92, weekly_wires, true_momentum
  s21, monster_momo s91), and **negative gate** (raf_full: "no squeeze present",
  `raf_full.yaml:22-25`). Single twin serves all: `SqueezeUltra.squeeze_type/histogram/
  is_ideal` (`src/optionsr/indicators/tos/squeeze_ultra.py`).
- **EMA stacks** — 8/13/21 green zone (ultra), 8/21/34/55/89 ladder (tenx s91/99), 21 EMA
  regime/target (wires s18/126; raf reversion target; momo trail), 10/20 EMA (TM s26).
  Twins: `EmaFibStack` presets (`zone_8_13_21`, `fib_full`; candidate `raf_8_21_34_55_89`
  inactive — `LOCK-034_charter_v2.md:168`), `MovAvgExponential`, `SamCloud`, TSP `MaLines`.
- **Multi-TF doctrine** — every deck ("one timeframe down"); already chartered as the
  causal higher-TF pass joined as-of trade date (`LOCK-034_charter_v2.md:76-78`).
- **Fib pockets/extensions** — five decks (layup .786/1.272/1.618; tenx 61.8/78.6/1.272/
  1.618; ultra 1.272/1.618; TM .618-weighted; momo 50-61.8 pocket). **No twin** — top of §4.
- **Channel location** — layup core gate (21/252), tenx 10/20 convergence. Twins:
  `PriceChannels`, TSP `Turtle`/`ChandeAdaptiveDonchian`.
- **Volume confirmation** — three distinct objects, not one: (a) bar-volume ratio vs
  20-bar avg (tenx conviction — twin in `TenXBars.volume_pct`), (b) volume vs SMA-50
  (MC `volume_surge` — twin), (c) **time-of-day cumulative RVOL** (layup Vol% — no twin).
- **ATR targets/trails** — ultra 1.5/2.5, TM 10/3.1 trail, tenx ATR14 stop; twins in
  `_primitives.atr`/`atr_trailing_stop`.

**Composition/overlap:** weekly_wires levels are an optional Level input to TM's L.M.T.
(deck s27, 106 — QuantPivots overlay); tenx is by doctrine a confirmation feature ON the
other systems' triggers (`LOCK-034_charter_v2.md:78`); MC/MR (momo) and squeeze compose
("squeeze that turns into MOMO", momo s91). Under LOCK-034 D2 these compositions are
legitimate only as **meta-label features on a system primary**, never as merged triggers.

**Family boundaries for trial accounting:** each system = its own campaign family (its own
prereg spec, its own `n_study = 5` threshold grid, its own book slot), per the etching +
threshold policy (`feature_registry/strategy_charter_v2/README.md:17-47`) and the standing
practice of the three etched charters (grid cells counted per family,
`squeeze_ultra.yaml:55-57`). Book map (proposal, matching RESTRUCTURE
`RESTRUCTURE_PLAN_2026-06-09.md:47-49`): H1 = layup, monster_momo (+future raf_fast);
H2 = weekly_wires, raf_full (etched); H3 = squeeze_ultra (etched), true_momentum.
Deck-vs-deck overlaps (shared squeeze/EMA components) do NOT merge families — shared
components are shared code, not shared trials.

---

## 4. Missing-component list (no clean-room twin)

Absence verified by combined probes this session — `find` (basename + parent-dir, no
expected exact path exists for any of these) and `grep -RHn` symbol sweeps across
`src/ tests/ scripts/ docs/` for each name and its snake/camel variants; all empty except
where noted. Ranked by number of consuming systems:

| # | Component (deck name → proposed twin) | Systems needing it | Notes |
|---|---|---|---|
| 1 | **Fib retracement/extension engine** (anchored to SwingLevels/Donchian pivots; ratios .382/.50/.618/.786/1.272/1.618) | layup, tenx, squeeze_ultra, true_momentum, monster_momo (5) | No twin; `EmaFibStack`'s "fib" is EMA lengths, not price fibs; TSP `HarmonicPatterns` computes XABCD ratios (adjacent, not a retracement toolkit). Deterministic, daily-bar buildable. |
| 2 | **RvolByTime** (cumulative volume vs 15-day same-clock average — layup `$Intraday VolAvg(15,100)`) | layup (arming trigger), monster_momo intraday lanes, 0DTE marketstate (3) | Group-3 QUEUED, not built (`META_LABEL_FEATURE_CATALOG.md:58-68`; only non-indicator references at `tests/zero_dte/golden/marketstate_sample.ts:70-74`). Needs Massive minute bars (floor 2016-07-05, `config/data_coverage.yaml:459-472`). |
| 3 | **QuantPivots touch/close hit-rate statistics** (the Weekly Wires odds banner) | weekly_wires (+TM as overlay) (2) | Levels twin exists; the rolling touch>H1/close<L2 rate columns do not (sub-part list `META_LABEL_FEATURE_CATALOG.md:37`). Pure daily-bar derivation on existing outputs. |
| 4 | **HtfKeltner / 2.5-ATR Keltner band** (ultra stretch target; `ST_MTF_KeltnerHedge`) | squeeze_ultra exits, layup targets via extension confluence (2) | Group-3 QUEUED; SqueezeUltra ships mults 1.0/1.5/2.0 only (`catalog.md:61`). Trivial parameter extension. |
| 5 | **DMI_Oscillator(10)** (zero-cross histogram) | tenx Setup #2 (1) | DMI primitives exist (`catalog.md:53`); small derived series. |
| 6 | **TTM_Trend (6 comp bars)** | tenx Setup #2 (1) | No twin, no source script on file — plainly-named spec from deck behavior, or defer. |
| 7 | **StochasticFast(90,10,8,3) named config** | tenx Setup #2 (1) | `stochastic_full` primitive exists (`catalog.md:51-52`) — a params preset, arguably not a build. |
| 8 | **ST_EarlyInOutPRO (7,9)** | squeeze_ultra exit refinement (1) | Proprietary; no source in deck or repo. Cannot clean-room without an operator source upload — park. |
| 9 | **TTM Wave** | layup (shown once) (1) | Lowest value; park. |
| 10 | **Intraday channel variants** (78-min 105/21-bar channel %) | layup intraday lane (1) | Blocked with the intraday lane generally. |

Stale-queue note: Group 3 also lists **LayupChannels** as not built
(`META_LABEL_FEATURE_CATALOG.md:64-65`) — functionally superseded for the daily lane by
`PriceChannels` (built 2026-06-10). The meta-label catalog needs that reconciliation edit.

---

## 5. Proposed encoding order (PROPOSAL — operator confirmation required before any spec/prereg is written)

Constraints honored: the research loop is HARD-PAUSED (KILL on; lifts only on the
operator's A1 conditions) — everything below is **build/prereg work that queues campaigns,
runs nothing**; LOCK-052 D5 priorities 1-3 (economics screen → condor cost fix → one paper
fill) outrank all of it; the economics screen has already bounded the viable universe —
the **tight-width Q1 × 21-35 DTE pocket** (~7% friction share; ~450-3,000 names by
structure) is the natural campaign universe candidate
(`optionsr_logs/memos/ECON_SCREEN_DIGEST_2026-07-31.md:48-53, 74-81`). Ranking function =
prior strength × lake feasibility × component readiness:

1. **true_momentum (H3 sleeve).** All primary components built and golden-pinned (TM /
   Score / HiLoElite / SwingLevels / ATR trail); the deck gives a numerically complete
   composite (score bands, entry zones, structure matrix at 45/21 DTE); daily lane clean
   on EOD chains. Highest component-readiness of the unencoded four; RESTRUCTURE second
   wave already names it (`RESTRUCTURE_PLAN_2026-06-09.md:93`). **Unblocks:** a fourth
   etched family and a Δ70-long / credit-spread campaign on the width-Q1 pocket when the
   KILL lifts — and it is the roster's only *position-book long-premium* hypothesis,
   complementing the two credit families.
2. **monster_momo (H1 sleeve, degraded-daily swing lane).** MC/MR/EMA8 twins fresh
   (2026-07-30/31); trigger scarcity ("rare") suits the trial budget; short-DTE debit
   verticals price off EOD chains. Prereq from §4: none strictly — the fib-pocket entry
   refinement can ship later as a meta-feature; v1 entry convention (close-of-trigger-day
   vs next-day) is an operator call. **Unblocks:** the first H1 (2-4 day) family — a DTE
   band (~8) the economics screen showed is friction-viable only in the tight pocket, so
   it is also the sharpest test of the Q1-universe policy.
3. **Fib engine + QuantPivots hit-rate stats (component builds, no new family).** The two
   highest-leverage §4 items: fib serves five systems' exits/entries as meta-features;
   hit-rate stats complete the wires evidence loop. **Unblocks:** exit-side realism for
   every family and GBTS refinement for momo — without consuming trials.
4. **layup (H1 sleeve, daily degraded variant) — conditional.** Propose only if the
   operator accepts the honest downgrade: EOD volume proxy replaces the deck's intraday
   arming trigger, making it a *different hypothesis* than the deck's. Otherwise hold for
   RvolByTime (buildable on Massive minute bars 2016-07-05+) as signal-side research
   first. **Unblocks:** the channel-percentile family; also the first consumer of
   `PriceChannels` in a scored primary.
5. **tenx (feature set, not a sleeve — per standing doctrine).** Encode the DMI-Explosion
   condition columns (needs §4 items 5-7, all small) as shared breakout-quality
   meta-features (`LOCK-034_charter_v2.md:78`). Re-chartering 10x as a sleeve would need
   a LOCK amendment — not proposed. **Unblocks:** confirmation features for every family's
   meta-labeler.
6. **raf_full deck audit — on operator green-light only** (§2.7). Re-run the deferred
   extraction, then reconcile the existing H2 encoding against its source deck (deltas, if
   any, handled by amendment-by-decision-record). Until then raf_full stays live and
   flagged unaudited.
7. **Already-encoded reconciliation items:** weekly_wires Δ/DTE divergence (§2.2 item 1)
   — surface to the operator for keep/variant decision; squeeze_ultra needs nothing from
   this intake (deck confirms the encoding; the 20-vs-21 length note is documentation).

Not proposed: any 0DTE/intraday execution lane (no intraday chains in the lake; 0DTE line
separately paused), any universe defined by deck scan filters (superseded by
`universe_policy` doctrine), any threshold/delta/DTE value as a decision (all operator-set
under D6.1).

---

*Every repo claim above was verified this session via `ls`/`grep -Hn`/`find` against the
working tree at commit 8c3fbbb (branch main). Deck claims carry their slide citations from
the seven extraction reports; the RAF Pro deck was not read.*
