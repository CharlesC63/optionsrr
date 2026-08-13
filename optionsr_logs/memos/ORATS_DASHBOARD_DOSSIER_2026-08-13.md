# ORATS DASHBOARD EXPLORATION DOSSIER (captured live 2026-08-13, logged-in session, "Delayed" tier)

Captured by the main session driving the operator's browser. Verbatim page
texts summarized; quotes are exact.

## 1. Browse Backtests (/backtesting/all-backtests)
"Showing the top 100 of 1.65m backtests for SPY / Iron Condor ranked by Best
return on risk." Pre-computed backtest grid browsable per symbol/strategy,
filterable by DTE, strike deltas, spread/stock %, entry triggers, exit
triggers. ENTRY TRIGGER vocabulary observed: Stock Price Above/Below 50d/200d
SMA, IV Percentile 1y Low/Moderate, VIX Low/High, Slope Percentile 1y
Low/High, 14d RSI Overbought. EXIT TRIGGERS: -25/-50/-75% Stop Loss,
+25/+50/+75% Profit Target (and none = hold). PERFORMANCE COLUMNS (full
vocabulary): Annual Return % (Overall / Last year / Last 5 years / DURING
BEAR MARKETS / DURING BULL MARKETS), Annual Margin Return %, Sharpe, Sortino,
Annual Volatility %, Max Drawdown %, Drawdown Days, Best/Worst Monthly and
Annual Return %, Best/Worst Trade P&L $ and %, P&L/Trade avg, P&L%/Trade
avg, P&L/Day avg, Strategy Win Rate %, Days In Trade Avg, Total Trades,
Total P&L, Credit-or-Debit per trade avg, Margin per trade avg/most/least,
Best/Worst Trade % Margin, Margin to Stock %, Reward:Risk Avg, % of Time in
Market. Example row: SPY IC 8 DTE, deltas .10/.35/.35/.10, entry "Above 50d
SMA + IVP 1y Low", exit "-50% SL / +50% PT": Ann 2.04%, Sharpe 0.68, MaxDD
-2.72%, 1020 trades, win 61.4%, avg 8 days in trade.

## 2. Saved Backtests (/backtesting/advanced)
Curated strategies each carry: indicator conditioning from the ORATS
proprietary vocabulary WITH SMA smoothing windows (examples: "slopeInf with
20d SMA", "clsHvXern5d_orHvXern5d with 20d SMA", "orFcst20d_orHvXern20d
with 20d SMA", "volOfIvol with 10d SMA", "ivEtfRatioAvg1m_ivEtfRatio",
"ffexErn90_30 with 10d SMA" (forward-forward vol ex-earnings 90/30),
"fbfexErn180_90", "ivPctileSpy", "ivSpyRatio", "orIvFcst20d", "slopeFcst",
"pxAtmIv", "exErnIV6m" composites), columns: **Avg %/day, P-VALUE, Sharpe**
(e.g., TLT ShortPutSpread p=0.26; XLP ShortCallSpread p=0.00; XLV IC
p=0.39). Also: AUTOTRADE toggle per strategy, "Scan"/"Run scan" buttons
(scan live options matching the backtest's rules), View optimizer / View
backtest links.

## 3. Custom Backtester (/backtesting/custom) — TWO ENGINES
**Intraday engine**: "Oct 2020 to present, 1-min data". Entry TIME of day
("Best entry times: 0934 or 0940, then on 5-minute marks"), AM/PM expiry
filter, DTE and strike selection per leg (delta target/min/max or pts OTM,
ratios), Exit Profit/Loss % (min=stop/max=target), **Trade % Slippage**
(configurable; example prompt "60% slippage"), **Commission $/contract**,
Max Hold Days, **Wide Bid Ask Filter (Max Width % of Strike, Max Width % of
Mid)**, "**Upload signal CSV**" with downloadable template (= run THEIR
pricing engine on YOUR entry signals). AI natural-language backtest
generation ("Describe an intraday backtest to generate with AI" — examples
include "exit at 50% profit or 200% loss", "$1.00 commission", "60%
slippage", "AM-settled only").
**End-of-Day engine**: "2007 to present, daily data". Full grammar: symbols
(+CSV), strategy templates (spreads, condors, butterflies, calendars,
straddles, covered calls...), DTE target/min/max per leg, strike by absolute
delta or stock-OTM%, entry days cadence, expiration type (ALL/WEEKLY/
MONTHLY), stock position (hedge legs), return type notional/average,
commissions (option $ / stock $), Signal Roll, Exit At Signal, Adjustment
Max Count, SPREAD CONSTRAINTS (spread yield %, spread price, spread delta,
strike diff % — each target/min/max), MARKET & PRICING FILTERS (**Market
Width Ratio** min/max, **CP Diff / Stock Price Ratio** — put-call parity
sanity filter), PER-LEG CONSTRAINTS (implied bid/ask vol min/max, option
bid/ask min/max), Re-Entry rules per leg, **Entry Date Triggers**, **Entry
Indicator Triggers** (their indicator library), **Per-Leg Adjustment
Settings** (rolling), EXIT PARAMETERS: Exit Profit/Loss % (min/max), **Exit
Hold Days**, **Exit DTE Days** (e.g. exit at 21 DTE), Exit Spread
Constraints (spread delta / strike diff % / spread price), **Leg on Strike
Trigger** (exit when spot touches a leg strike), Exit Date Triggers, **Exit
Indicator Triggers** (conditions-stops), LEG RELATIONSHIPS (DTE diff, delta
total, strike width abs/%), **HEDGE PARAMETERS (Hedge Days, Hedge Delta
Tolerance — delta-hedging simulation)**. AI example prompts include "avoid
earnings", "exit at 25% profit or 21 DTE", "enter weekly".

## 4. Optimizer (/backtesting/optimizer)
"Enhances your trading strategies by adding ORATS proprietary indicators and
technical analysis... improve entry timing, exit signals... The Optimizer
helps you find statistically significant improvements to your trading
strategies." Panels: strategy equity line, stock candles, strategy-with-
signals overlay, "Improve backtest stats", "Apply slippage", Avg %/day
before/after. I.e., a post-hoc indicator-overlay SEARCH over their library.

## 5. Backtest detail view (SPY IronCondor 45 DTE 10/30 delta, curated)
Tabs: Graph / Performance Metrics / Monthly Returns / **Trade Log
(downloadable)**. Controls: starting capital, compounded toggle, % of
capital per trade. "Returns are calculated using margin and are adjusted
for commissions and dividends." Header stats: Ann 1.43%, Sharpe 0.34, MaxDD
-11.48%. Buttons: Find similar backtests, Optimize, Edit, Scan for options.
**METHODOLOGY QUOTE (Trade Log preamble, verbatim):** "The backtester runs
every day 14 minutes before the close to ensure the highest quality of
bid/ask quotes. Note that a $0.01 commission is used to open and close each
trade. Also note that multiple trades may be active at the same time - this
is to reduce path dependency and ensure the statistical validity of the
returns of the entire strategy." Trade log: per-leg rows (entry date, entry
stock price, entry option price, DTE, delta, exit date, exit stock price,
exit option price, per-leg profit) — daily overlapping entries visible
(Jan 2, 5, 6, 7, 8 all open simultaneously).

## 6. Other dashboard surfaces (nav observed, not deep-read)
Trade Ideas, Ticker Analysis, Option Scanner, Stock Scanner, Positions /
All Positions / Risk Profile (portfolio views), Happenings, Macro Calendar,
Largest Trades, **API Console** (the ORATS API we already mirror from),
Ticker Lineage (symbol identity history — NB: relevant to our IBIT
ghost-bars finding), Community, Downloads, **Agent** (AI assistant),
Autotrade integration. Account tier: "Delayed".
