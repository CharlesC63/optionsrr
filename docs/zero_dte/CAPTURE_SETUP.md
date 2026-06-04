# SPX 0DTE capture — scheduling setup

`scripts/zero_dte/capture_spx.py` captures **one snapshot per invocation**. The scheduler
fires it on a cadence; the script is idempotent (dedup on the snapshot key) so a missed or
overlapping run never corrupts the append-only store.

## Cadence (operator decision)

- **Intraday:** every 30 min during RTH (09:30–15:30 ET, Mon–Fri) — UW spot + SPXW 0DTE
  chain + GEX-by-strike + market-tide + **SPY dark-pool prints** (≥ 50k shares).
- **EOD:** once at ~16:05 ET with `--eod` — additionally pulls the **authoritative ORATS EOD
  strikes chain** (bid/ask/IV/greeks/OI/vol) and the day's **SPY 1m + 5m candles** from Massive
  (equities only — options stay ORATS-only). The dark-pool partition is captured every run
  (**EOD at minimum**); `--darkpool-min-size N` overrides the 50,000-share floor.

> **The clock is already running** — the first real snapshot landed 2026-06-04
> (`data/capture/zero_dte/capture_manifest.json` → `clock_start`). The scheduler keeps it
> running unattended; until it is healthy, run the two commands manually each session day:
> `… capture_spx.py` (intraday) and `… capture_spx.py --eod` (after the close).

---

## ⚠️ PREREQUISITE — Full Disk Access (read this; it is the whole ballgame)

**This repo lives under `~/Documents`, which macOS protects with TCC.** A background
scheduler (cron **or** launchd) cannot read/write files there unless its executable has been
granted **Full Disk Access**. This is exactly what failed on **day 1 (2026-06-04)**: the cron
job never wrote (and the launchd agent failed at job-setup with **`EX_CONFIG` / exit 78**
*before the Python even ran*, because it could not open its log file under `~/Documents`).

**Switching cron → launchd does NOT remove this requirement** — launchd needs FDA too. The
fix is a one-time GUI grant:

1. **System Settings → Privacy & Security → Full Disk Access** → **`+`**.
2. Press **⌘⇧G**, paste the **real venv interpreter** path, **Open**, toggle **ON**:
   ```
   ~/.local/share/uv/python/cpython-3.12.12-macos-aarch64-none/bin/python3.12
   ```
   (Resolve yours with `realpath "$(.venv/bin/python)"`. The launchd plists exec the venv
   Python **directly** — no `/bin/zsh` wrapper — so this one binary is the TCC "responsible
   process" and the only thing that needs FDA.)

Logs are written to **`~/Library/Logs/optionsrr/capture.log`** (NOT `~/Documents`), so the
log file itself is never a TCC blocker; FDA is needed only because the capture **data** lands
under `~/Documents/.../data/capture/`.

Alternatives, if you prefer not to grant FDA: move the checkout (or at least the capture data
dir) **out of `~/Documents`** — then no FDA is needed.

---

## Primary scheduler — launchd (laptop-proof)

**Why launchd, not cron:** macOS cron **skips** jobs whose scheduled time was missed while the
laptop slept (the day-1 failure mode — a closed-lid laptop missed the entire RTH cadence).
launchd **fires missed `StartCalendarInterval` events on the next wake**, so the cadence
self-heals. *Caveat:* if several half-hours are missed in one sleep, launchd **coalesces** them
into a **single** catch-up fire on wake (one snapshot, not each missed slot) — intraday
point-in-time GEX/flow for fully-slept hours is still lost, but the store stays current.

Two committed agents (a single intraday plist for the 30-min RTH cadence + a **separate-label**
EOD plist, because the EOD run needs the `--eod` switch):

```bash
# 0. one-time: grant Full Disk Access to the venv python (see the section above)

# 1. install both agents
cp scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist ~/Library/LaunchAgents/
cp scripts/zero_dte/com.optionsrr.zerodte.capture.eod.plist      ~/Library/LaunchAgents/

# 2. load them
launchctl load ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.intraday.plist
launchctl load ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.eod.plist

# 3. verify loaded
launchctl list | grep optionsrr

# 4. FORCE one test fire and confirm a scheduler-initiated manifest write
launchctl start com.optionsrr.zerodte.capture.intraday
launchctl print gui/$(id -u)/com.optionsrr.zerodte.capture.intraday | grep "last exit"   # expect 0
PYTHONPATH=src .venv/bin/python -c "import json;m=json.load(open('data/capture/zero_dte/capture_manifest.json'));print('runs',len(m['runs']),'last',m['last_run'])"
```

**Healthy =** `last exit code = 0` **and** the manifest `runs` count incremented from a
`launchctl start` (a scheduler-initiated write). If you see **`last exit code = 78`**, FDA is
not in effect for that interpreter (grant it / confirm the path), or the data dir is still
TCC-protected.

> The plists hard-code absolute paths for this checkout
> (`/Users/charleslyding/Documents/Projects/optionsrr`). **Edit them if your checkout differs**
> before installing. They exec the venv python directly with `PYTHONPATH=src` via
> `EnvironmentVariables`, `WorkingDirectory` set to the repo, and `StandardOut/ErrorPath` →
> `~/Library/Logs/optionsrr/capture.log`. Tokens resolve from `~/.optionsrr/.env` (an absolute
> path), so no shell environment is needed.

### Reinstalling after editing a plist

```bash
launchctl unload ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.intraday.plist
cp scripts/zero_dte/com.optionsrr.zerodte.capture.intraday.plist ~/Library/LaunchAgents/
launchctl load   ~/Library/LaunchAgents/com.optionsrr.zerodte.capture.intraday.plist
```

## cron — RETIRED (2026-06-04)

The old cron approach is **removed** (migrated to launchd above; a pointer comment is left in
the crontab). It is kept here only as the historical record of the day-1 failure:

```cron
# RETIRED — macOS cron SKIPS jobs missed during sleep, and /usr/sbin/cron also needs Full Disk
# Access to write under ~/Documents. Both are why 2026-06-04's RTH cadence was lost. Use launchd.
# 30,0 10-15 * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py            >> ...
# 30   9     * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py            >> ...
# 5    16    * * 1-5  cd <repo> && PYTHONPATH=src .venv/bin/python scripts/zero_dte/capture_spx.py --eod      >> ...
```

`scripts/zero_dte/verify_capture_fired.py [BASELINE]` is a stdlib-only self-test that reads the
manifest and prints a one-line SUCCESS/FAIL verdict (it was the cron self-test; it works the
same against launchd-written runs).

## What lands on disk

Append-only, gitignored, partitioned by capture date:

```
data/capture/zero_dte/
  spot/date=YYYY-MM-DD.parquet     # snapshot_ts, source, spot, tape_time
  chain/date=YYYY-MM-DD.parquet    # snapshot_ts, source, expiry, strike, right, bid/ask/mid, iv, greeks, oi, volume
  gex/date=YYYY-MM-DD.parquet      # snapshot_ts, source, expiry, strike, call_gex, put_gex, total_gex
  tide/date=YYYY-MM-DD.parquet     # snapshot_ts, source, net_call_premium, net_put_premium, net_volume
  darkpool/date=YYYY-MM-DD.parquet # snapshot_ts, source, tracking_id, executed_at, price, size, premium, sale_cond_codes
  candles/date=YYYY-MM-DD.parquet  # snapshot_ts, source, ticker, resolution, bar_ts, OHLCV, vwap, n_trades  (EOD; SPY 1m+5m from Massive)
  capture_manifest.json            # every run: ts, mode, spot, expiry, per-table row counts, status; clock_start
```

The GEX + chain partitions feed `scripts/zero_dte/generate_tos_levels.py`, which derives the
gamma flip / call & put walls / max pain (and the KDE S/R from I:SPX 5m) for the thinkorswim
levels study — see `docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`.

For deep historical minute bars (not the daily capture), use
`scripts/zero_dte/backfill_massive_intraday.py` → `data/cache/intraday_massive/`, read via
`optionsr.data.intraday.load_intraday(ticker, res, source="auto")`.

## Integrity guards

Fail-loud, in the script: explicit per-table schema (drift raises), idempotent dedup (no
duplicate snapshots), and the manifest records every run for session-gap auditing vs the
trading calendar. The **dark-pool** partition dedups on the **print identity** (`tracking_id`,
`executed_at`, `price`, `size`) instead of the snapshot key, so overlapping intraday pulls
collapse to one row per print; a missing UW token or an unavailable `darkpool/SPY` endpoint
**fails the run loudly** (never silently skipped).

## Health check

```bash
PYTHONPATH=src .venv/bin/python -c "import json; m=json.load(open('data/capture/zero_dte/capture_manifest.json')); print('clock_start', m['clock_start'], '| runs', len(m['runs']), '| last', m['last_run'])"
tail -f ~/Library/Logs/optionsrr/capture.log    # live launchd output
```
