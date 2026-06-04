# SPX 0DTE capture — scheduling setup

`scripts/zero_dte/capture_spx.py` captures **one snapshot per invocation**. The
scheduler fires it on a cadence; the script is idempotent (dedup on the snapshot
key) so a missed/overlapping run never corrupts the append-only store.

## Cadence (operator decision)

- **Intraday:** every 30 min during RTH (09:30–16:00 ET) — UW spot + SPXW 0DTE
  chain + GEX-by-strike + market-tide + **SPY dark-pool prints** (≥ 50k shares).
- **EOD:** once at ~16:05 ET with `--eod` — additionally pulls the **authoritative
  ORATS EOD strikes chain** (bid/ask/IV/greeks/OI/vol) and the day's **SPY 1m + 5m
  candles** from Massive (the candles partition; equities only — options stay
  ORATS-only). The dark-pool partition is captured every run (**EOD at minimum**);
  `--darkpool-min-size N` overrides the 50,000-share floor.

> **The clock is already running** — the first real snapshot landed
> 2026-06-04 (see `data/capture/zero_dte/capture_manifest.json` → `clock_start`).
> Installing the scheduler keeps it running unattended; until then, run the two
> commands manually each session day.

## Option A — cron (simplest for the RTH cadence)

Edit your machine's timezone awareness: cron uses the **local** clock. The lines
below assume the host is on **America/New_York**; otherwise translate the hours.

```cron
# m   h        dom mon dow  command
# intraday every 30 min, 09:30-15:30 ET, Mon-Fri
30,0  10-15    *   *   1-5  cd /Users/charleslyding/Documents/Projects/optionsrr && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py >> data/capture/zero_dte/capture.log 2>&1
30    9        *   *   1-5  cd /Users/charleslyding/Documents/Projects/optionsrr && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py >> data/capture/zero_dte/capture.log 2>&1
# EOD with the authoritative ORATS chain, 16:05 ET, Mon-Fri
5     16       *   *   1-5  cd /Users/charleslyding/Documents/Projects/optionsrr && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py --eod >> data/capture/zero_dte/capture.log 2>&1
```

Install: `crontab -e`, paste, save. Verify: `crontab -l`. Holidays are handled
by the capture's own session-gap log (a no-data day simply records nothing).

## Option B — launchd (macOS, survives reboot)

A template plist is committed at
`scripts/zero_dte/com.optionsrr.zerodte.capture.plist`. It runs the **EOD**
capture at 16:05 ET daily (launchd `StartCalendarInterval` is awkward for the
30-min intraday grid, so use cron for intraday or add multiple
`StartCalendarInterval` dict entries). Install:

```bash
cp scripts/zero_dte/com.optionsrr.zerodte.capture.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.plist
launchctl list | grep optionsrr   # verify loaded
```

## What lands on disk

Append-only, gitignored, partitioned by capture date:

```
data/capture/zero_dte/
  spot/date=YYYY-MM-DD.parquet     # snapshot_ts, source, spot, tape_time
  chain/date=YYYY-MM-DD.parquet    # snapshot_ts, source, expiry, strike, right, bid/ask/mid, iv, greeks, oi, volume
  gex/date=YYYY-MM-DD.parquet      # snapshot_ts, source, expiry, strike, call_gex, put_gex, total_gex
  tide/date=YYYY-MM-DD.parquet     # snapshot_ts, source, net_call_premium, net_put_premium, net_volume
  darkpool/date=YYYY-MM-DD.parquet # snapshot_ts, source, tracking_id, executed_at, price, size, premium, sale_cond_codes
  candles/date=YYYY-MM-DD.parquet  # snapshot_ts, source, ticker, resolution, bar_ts, open, high, low, close, volume, vwap, n_trades  (EOD; SPY 1m+5m from Massive)
  capture_manifest.json            # every run: ts, mode, spot, expiry, per-table row counts, status; clock_start
```

For deep historical minute bars (not the daily capture), use
`scripts/zero_dte/backfill_massive_intraday.py` → `data/cache/intraday_massive/`,
read via `optionsr.data.intraday.load_intraday(ticker, res, source="auto")`.

Integrity guards (fail-loud, in the script): explicit per-table schema
(drift raises), idempotent dedup (no duplicate snapshots), and the manifest
records every run for session-gap auditing vs the trading calendar. The
**dark-pool** partition dedups on the **print identity** (`tracking_id`,
`executed_at`, `price`, `size`) instead of the snapshot key, so overlapping
intraday pulls collapse to one row per print; a missing UW token or an
unavailable `darkpool/SPY` endpoint **fails the run loudly** (it is never
silently skipped).

## Health check

```bash
PYTHONPATH=src .venv/bin/python -c "import json; m=json.load(open('data/capture/zero_dte/capture_manifest.json')); print('clock_start', m['clock_start'], '| runs', len(m['runs']), '| last', m['last_run'])"
```
