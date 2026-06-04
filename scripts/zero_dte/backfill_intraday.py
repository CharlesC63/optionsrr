"""Backfill SPY intraday candles for the 0DTE underlying proxy (Task 2).

SPX index intraday is unavailable programmatically (UW refuses index OHLC; ORATS
EOD-only), so we cache **SPY** intraday and expose it as the FLAGGED SPX proxy via
``optionsr.data.intraday.load_spx_proxy_intraday``. UW caps each OHLC call at
~2500 bars, so the available lookback per resolution is bounded (≈2 weeks at 5m,
≈2 months at 15m, ≈4 months at 30m) — we pull what exists and report it.

Usage: PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_intraday.py
"""

from __future__ import annotations

from optionsr.data.intraday import (
    RESOLUTIONS,
    fetch_uw_ohlc,
    integrity_report,
    write_intraday,
)

TICKER = "SPY"


def main() -> None:
    print(f"=== intraday backfill: {TICKER} (UW) ===")
    for res in RESOLUTIONS:
        try:
            df = fetch_uw_ohlc(TICKER, res, timeframe="1Y")
        except Exception as exc:
            print(f"  {res}: FETCH FAILED — {exc}")
            continue
        path = write_intraday(df, TICKER, res)
        rep = integrity_report(df, TICKER, res)
        print(f"  {res}: wrote {path}")
        print(f"       {rep.summary()}")
    print("done. SPX proxy reads these via load_spx_proxy_intraday().")


if __name__ == "__main__":
    main()
