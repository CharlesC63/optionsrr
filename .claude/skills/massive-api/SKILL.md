---
name: massive-api
description: "Query Massive.com financial market data (formerly known as a Polygon-style market data provider) for stocks, options, forex, crypto, futures, and indices — OHLC bars, trades, quotes, snapshots, options chains, Greeks, technical indicators, fundamentals (income statement, balance sheet, cash flow, ratios), corporate actions (dividends, splits, IPOs), SEC filings (10-K, 8-K, risk factors), short interest/volume, dark pool activity, analyst ratings, earnings, news, economic data (inflation, labor, treasury yields), and real-time WebSocket streaming. Use whenever the user asks about Massive API, market data endpoints, options chains, stock bars, quotes/trades, technical indicators, ETF holdings, or wants to build dashboards, scanners, or trading systems against Massive's API."
metadata:
  author: charles
  version: '1.0'
---

# Massive.com API

## When to Use This Skill

Use when the user wants to:

- Build dashboards, scanners, or trading systems (e.g., market overview, dark pool scanner, options chain viewer) against Massive.com
- Pull OHLC bars, trades, quotes, or snapshots across stocks, options, forex, crypto, futures, or indices
- Retrieve options contracts, option chain snapshots, or contract-level trades/quotes
- Query fundamentals (income statements, balance sheets, cash flows, ratios, float, short interest/volume)
- Fetch corporate actions (dividends, splits, IPOs, ticker events) or SEC filings (10-K sections, 8-K text, risk factors)
- Access analyst data (ratings, price targets, bulls/bears, consensus, corporate guidance, earnings) via Benzinga partner endpoints
- Retrieve economic indicators (inflation, labor market, treasury yields)
- Stream real-time market data via WebSocket
- Use the Massive MCP server (`mcp_massive`) from Claude Code / Claude Desktop

## Authoritative Documentation (llms.txt)

**Always reference these URLs** when generating Massive API code — they are the canonical LLM-optimized docs and keep hallucinations to a minimum:

- REST API index: https://massive.com/docs/rest/llms.txt
- WebSocket index: https://massive.com/docs/websocket/llms.txt
- Full docs index: https://massive.com/docs/llms.txt

Each entry in the index links to a `.md` page with full endpoint spec (parameters, response schema, examples). Fetch the specific endpoint page before writing code against an endpoint you are unfamiliar with.

## Preferred Approach

1. **Prefer the Python SDK** (`massive-api-client` — confirm exact package name from the docs page for the endpoint you're calling) over hand-rolled HTTP requests.
2. **Authentication:** Use an env var `MASSIVE_API_KEY`. Never hardcode keys.
3. **Rate limits and pagination:** Respect `next_url` pagination hints. For historical bulk pulls, page through all results and persist to disk/DB.
4. **Timezones:** Stocks/Options/Indices are Eastern Time; Futures are Central Time; Crypto is UTC. Be explicit when formatting timestamps.

## REST API Surface (high-level)

Grouped by asset class. Full endpoint list is in https://massive.com/docs/rest/llms.txt.

### Stocks
Aggregates (custom bars, daily market/ticker summary, previous day), trades & quotes (last trade, last quote, historical), snapshots (full market, single ticker, top movers, unified), technical indicators (SMA, EMA, MACD, RSI), tickers (all, related, overview, types), corporate actions (dividends, splits, IPOs, ticker events), fundamentals (income statements, balance sheets, cash flow, ratios, float, short interest, short volume), SEC filings (10-K sections, 8-K text, EDGAR index, risk factors/categories), news, market operations (exchanges, market status, holidays, condition codes).

### Options
Aggregates (custom bars, daily ticker summary, previous day), contracts (all contracts, contract overview), snapshots (**option chain snapshot**, single contract snapshot, unified), trades & quotes (last trade, historical quotes/trades), technical indicators (SMA, EMA, MACD, RSI), market operations.

### Forex / Crypto / Futures / Indices
Aggregates, trades/quotes, snapshots (incl. top movers, unified), technical indicators, market operations. Futures also has products, contracts, and schedules.

### Partners
- **Benzinga:** analyst details/insights/ratings, bulls/bears say, consensus ratings, corporate guidance, earnings, firm details, real-time news.
- **ETF Global:** analytics, constituents (holdings), fund flows, profiles/exposure, taxonomies.
- **TMX / Wall Street Horizon:** corporate events calendar (earnings, dividends, conferences, splits).

### Economy
Inflation, inflation expectations, labor market, treasury yields.

## WebSocket Surface

Streams available for: Stocks, Options, Forex, Crypto, Futures, Indices.

Per asset class: Aggregates per-second, Aggregates per-minute, Quotes, Trades (where applicable), Fair Market Value (stocks, options, forex, crypto), Net Order Imbalance and LULD (stocks only), Index Value (indices).

Full endpoint list: https://massive.com/docs/websocket/llms.txt.

## MCP Server: `mcp_massive`

For Claude Code / Claude Desktop integration, Massive provides an MCP server at https://github.com/massive-com/mcp_massive that exposes the entire Massive API through 3 composable tools instead of one-per-endpoint:

| Tool | Purpose |
|---|---|
| `search_endpoints` | Search endpoints + built-in functions by natural language. `detail` = `more` / `verbose`. Use `scope="functions"` to list built-ins. |
| `call_api` | Call any REST endpoint. `store_as` writes the response to an in-memory SQLite table; `apply` runs post-processing functions on the result. |
| `query_data` | Run SQL against the stored SQLite DB (CTEs, window functions, `SHOW TABLES`, `DESCRIBE <table>`, `DROP TABLE <table>`). `apply` works here too. |

### Built-in Functions (for use with `apply`)
- **Greeks (Black-Scholes):** `bs_price`, `bs_delta`, `bs_gamma`, `bs_theta`, `bs_vega`, `bs_rho`
- **Returns:** `simple_return`, `log_return`, `cumulative_return`, `sharpe_ratio`, `sortino_ratio`
- **Technical:** `sma`, `ema`

### Installation (Claude Code)
```bash
# Install MCP server once
uv tool install "mcp_massive @ git+https://github.com/massive-com/mcp_massive@v0.9.1"

# Register with Claude Code
claude mcp add massive -e MASSIVE_API_KEY=your_api_key_here -- mcp_massive

# Upgrade later
uv tool upgrade mcp_massive
```

Requires Python 3.12+ and Astral UV v0.4.0+. Do NOT use `uvx --from ...` or `uv run --with ...` — those cold-start over the 30 s Claude MCP timeout.

## Prompt Template

When the user asks to build something against Massive, include a sentence like this in the instructions to the coding subagent / Claude Code:

> "Use Massive's API with the Python SDK. Follow the instructions given by their docs explained here: https://massive.com/docs/rest/llms.txt (add https://massive.com/docs/websocket/llms.txt for real-time)."

## Examples

- **Market overview dashboard:** hit `Full Market Snapshot` (stocks) + `Top Market Movers` + `Indices Snapshot` + Benzinga `Real-time News`.
- **Dark pool / short activity scanner:** `Short Volume` (daily, off-exchange ATS) + `Short Interest` (bi-monthly FINRA) + `Full Market Snapshot` for price context.
- **Options flow / IV scanner:** `Option Chain Snapshot` for a ticker + `Option Contract Snapshot` for specific contracts + `bs_delta` / `bs_gamma` via MCP `apply`.
- **Earnings calendar bot:** Benzinga `Earnings` + TMX `Corporate Events` + `News`.
- **Real-time tape reader:** WebSocket `Stocks Trades` + `Stocks Quotes` + `LULD` / `Net Order Imbalance`.
- **Weather/prediction adjacent:** Massive does not cover Kalshi or weather data directly — pair Massive for underlying equity/ETF context with your existing Kalshi/NOAA pipelines.

## Notes & Caveats

- Some endpoints are marked **Deprecated** in the docs (e.g., `reference-dividends`, `reference-splits`, old `financials`). Use the non-deprecated replacements.
- Condition codes, exchange codes, and market status endpoints exist per asset class — always pull them from the same asset class you're trading.
- Fundamentals come from XBRL-parsed SEC filings; expect quarterly + annual + trailing-twelve-month periods.
- The MCP server "is experimental and could be subject to breaking changes" per the upstream README — pin the version tag (e.g., `@v0.9.1`).
