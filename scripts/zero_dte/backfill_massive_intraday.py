"""Massive minute-bar backfill (PR-0DTE-Data-Expansion Task 2) — resumable.

Pulls deep intraday history from Massive into the month-partitioned store
``data/cache/intraday_massive/<TICKER>/<RES>/yyyy=YYYY/mm=MM.parquet`` (gitignored)
that :func:`optionsr.data.intraday.load_intraday` reads with ``source="auto"``.

Resumable: a month whose partition file already exists is skipped, so re-running
resumes where it left off. Each series ends with a fail-loud integrity report
(RTH sessions vs the NYSE calendar, duplicate / missing-session counts).

Equities + the I:SPX index only (both unrestricted Massive asset classes). Options
remain ORATS-only per the operator vendor rule — this script never touches them.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/backfill_massive_intraday.py \
        [--months 24] [--series SPY:1m:1:minute SPY:5m:5:minute I:SPX:1m:1:minute I:SPX:5m:5:minute]
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt

from optionsr.data.intraday import integrity_report, load_massive_store, massive_store_dir
from optionsr.data.massive import MassiveClient

DEFAULT_SERIES = (
    ("SPY", "1m", 1, "minute"),
    ("SPY", "5m", 5, "minute"),
    ("I:SPX", "1m", 1, "minute"),
    ("I:SPX", "5m", 5, "minute"),
)


def _months_back(months: int, today: dt.date) -> list[tuple[int, int]]:
    """List of (year, month) from ``months`` ago through the current month."""
    out: list[tuple[int, int]] = []
    y, m = today.year, today.month
    for _ in range(months + 1):
        out.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return sorted(out)


def _month_bounds(year: int, month: int, today: dt.date) -> tuple[str, str]:
    start = dt.date(year, month, 1)
    last = dt.date(year, month, calendar.monthrange(year, month)[1])
    end = min(last, today)
    return start.isoformat(), end.isoformat()


def backfill_series(
    cli: MassiveClient,
    ticker: str,
    res: str,
    mult: int,
    span: str,
    months: int,
    *,
    today: dt.date,
    force: bool = False,
) -> dict:
    """Backfill one (ticker, resolution) series month-by-month. Returns a summary."""
    store = massive_store_dir(ticker, res)
    written = skipped = empty = bars = 0
    for year, month in _months_back(months, today):
        part = store / f"yyyy={year}" / f"mm={month:02d}.parquet"
        if part.is_file() and not force:
            skipped += 1
            continue
        start, end = _month_bounds(year, month, today)
        frame = cli.aggregates_frame(ticker, mult, span, start, end)
        if frame.empty:
            empty += 1
            continue
        part.parent.mkdir(parents=True, exist_ok=True)
        tmp = part.with_suffix(".parquet.tmp")
        frame.to_parquet(tmp, index=False)
        tmp.replace(part)
        written += 1
        bars += len(frame)
    rep = load_massive_store(ticker, res)
    report = integrity_report(rep, ticker, res) if rep is not None else None
    return {
        "ticker": ticker,
        "resolution": res,
        "months_written": written,
        "months_skipped": skipped,
        "months_empty": empty,
        "bars_added": bars,
        "integrity": report.summary() if report else "EMPTY",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=24, help="lookback in months (default 24)")
    ap.add_argument(
        "--series",
        nargs="*",
        default=None,
        help="TICKER:RES:MULT:SPAN tuples (default SPY/I:SPX 1m+5m)",
    )
    ap.add_argument("--force", action="store_true", help="re-pull months already on disk")
    args = ap.parse_args()

    if args.series:
        series = []
        for s in args.series:
            t, res, mult, span = s.split(":")
            series.append((t, res, int(mult), span))
    else:
        series = list(DEFAULT_SERIES)

    today = dt.date.today()
    with MassiveClient() as cli:  # fails loud if MASSIVE_API_KEY absent
        for ticker, res, mult, span in series:
            summary = backfill_series(
                cli, ticker, res, mult, span, args.months, today=today, force=args.force
            )
            print(
                f"[{ticker} {res}] +{summary['months_written']}mo "
                f"({summary['bars_added']} bars), {summary['months_skipped']} skipped, "
                f"{summary['months_empty']} empty | {summary['integrity']}"
            )


if __name__ == "__main__":
    main()
