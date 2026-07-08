# PR-MASSIVE-BARS-LAKE — the bars-only data layer (curated S3 lake + read-time-adjusted reader)

**Branch:** `pr/massive-bars-lake` off `main`. PR vs `main`. **Do not self-merge.**
**Guild:** Devs / Infra. **Pure data infrastructure** — no gate/loop/registry/methodology change, so it
needs no LOCK (the bars-only research *mode* and the directional *structure* get the LOCK later; this
just builds the data they'll read).
**Why:** Step 1 of the bars-only research substrate
(`optionsr_logs/BARS_ONLY_RESEARCH_SUBSTRATE_2026-06-17.md`) — turn Massive's daily flat-files into a
curated, survivorship-clean, per-ticker bar lake the loop can backtest against while ORATS/UW are paused.

## Ground truth (from the 2026-06-17 recon — build to these exact facts)
- **Source:** bucket `flatfiles` @ `files.massive.com`, prefix
  `us_stocks_sip/day_aggs_v1/YYYY/MM/YYYY-MM-DD.csv.gz` — one gzipped CSV **per trading day** (by date,
  not by ticker). Creds: `MASSIVE_S3_*` in `~/.optionsrr/.env`.
- **Row columns:** `ticker, volume, open, close, high, low, window_start, transactions`. **Raw /
  unadjusted** (no adjusted field). `window_start` = ns UTC epoch of the session open (one shared value
  per file). **`volume` is FRACTIONAL** in the recent era (e.g. `3021599.511468`).
- **Usable window:** **2016-06-20 → present** only — pre-2016 keys exist (LIST) but GET returns **HTTP
  403** (account-tier entitlement wall, not data pruning). ~2,514 trading days, **~0.48 GB gzipped**.
- **Survivorship: CLEAN** — point-in-time snapshots; delisted names appear for their listed life then
  vanish (TWTR/SIVB/FRC/ATVI verified). Keep ALL tickers. **Caveat:** `us_stocks_sip` is the listed
  consolidated tape — post-bankruptcy OTC `.Q` tails are excluded by design (fine for a listed-equity lake).
- **Corporate actions:** REST only — `GET api.massive.com/v3/reference/splits`
  (`execution_date, ticker, split_from, split_to, id`) and `…/dividends`
  (`cash_amount, ex_dividend_date, pay_date, record_date, ticker, …`). Key: `MASSIVE_API_KEY`.

## Scope

### 1. Curated bar lake (new S3 bucket)
Create a new bucket (suggest `optionsrr-massive-bars-<account-id>`, mirroring the ORATS bucket
convention — **operator confirms the exact name/region**). Ingest the daily flat-files over the entitled
window and **transpose by-date → per-ticker** Parquet, partitioned for fast single-symbol time-series
reads (mirror the ORATS lake layout, e.g. `bars/{TICKER}/year=YYYY/...parquet`). Store **raw OHLCV
exactly as delivered** — no adjustment baked in. Ingest **all** tickers (delisted included — that's the
survivorship win). Add a **daily-incremental** top-up path for new sessions.

### 2. Corporate-actions reference
Pull splits + dividends from the REST endpoints into a reference table in the lake (e.g.
`corpactions/splits.parquet`, `corpactions/dividends.parquet`), with its own incremental top-up.

### 3. Read-time-adjusted reader (the canonical loader)
A reader (mirror `src/optionsr/data/orats_lake.py`) that loads raw bars for a ticker/date-range and
**applies splits + dividends at read time** to yield adjusted OHLCV and adjusted returns. Raw stays
immutable and re-derivable; adjustment lives only in the reader. This is the loader the feature library
and campaign runner will consume.

### 4. Data-quality guards (the recon's traps — encode them)
- Parse `volume` as **float**, never int.
- Derive the bar **date from the `YYYY-MM-DD` key**; treat `window_start` as a session-open marker only.
- Handle the entitlement wall: cleanly **skip + log** any pre-`2016-06-20` 403 rather than crash; the
  lake's floor is `2016-06-20`.

### 5. Tests (hermetic where possible; tiny real-S3 smoke allowed)
- Ingest round-trips a known day (row count, schema, float volume).
- The reader **adjusts a known split correctly** — pick a real one (e.g. NVDA 10:1 2024-06-10 or AAPL
  4:1 2020-08-31) and assert the adjusted series is continuous across the split date (no fake jump).
- A delisted ticker (TWTR) is present across its listed window and absent after delisting.
- Config carries the bucket, paths, and the `2016-06-20` floor.

## Governance & operator gating
Devs-Infra lane; PR + CI green + operator merge; no self-merge. **The real AWS-write actions are
operator-gated:** the PR delivers the bucket-creation + ingest + corp-actions + reader **code** and runs
a **bounded smoke** (create the bucket and ingest one month, or a handful of tickers full-history, to
prove end-to-end). The **full ~2,514-day backfill is an explicit, documented operator command** (it's a
bulk write you trigger), not run inside the PR.

## Out of scope (separate handoffs)
The point-in-time **universe filter** (needs an optionable-names source — Massive options reference or
current list); the **feature library** (indicator sub-parts on the adjusted bars); the **directional
structure** + the bars-only loop arming (those need the LOCK). Nothing here touches `gates.py`,
`lib/afml`, the registry, or the loop.
