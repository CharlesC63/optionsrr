"""Build the Sleeve-A (Strategy 006) v2 trend-onset event panel for all 23 ETFs.

Cache-only (massive OHLCV); no network. Persists the event panel (onsets +
triple-barrier exits) to ``optionsr_logs/sleeve_A_trend_metalabel/events_panel.parquet``
and prints the unique entry∪exit date count (sizes the chain pre-warm).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from optionsr.data.adjusted import load_adjusted_ohlcv
from optionsr.sleeves.A.events import attach_triple_barrier_exits, compute_bull_onset_events
from optionsr.strategies.strategy_005_vrp_ic_index.universe import PILOT_UNIVERSE_23

ART = Path("optionsr_logs/sleeve_A_trend_metalabel")
START = dt.date(2021, 1, 1)
END = dt.date(2026, 5, 20)


def _fail_s3():
    raise RuntimeError("S3 access attempted — build_events is cache-only")


def main() -> None:
    ART.mkdir(parents=True, exist_ok=True)
    tickers = list(PILOT_UNIVERSE_23)
    # Split-ADJUSTED OHLCV: onsets (EMA-fib stack) and triple-barrier exits are
    # price-path reads — a raw split shock fabricates EMA-stack breaks and
    # fake stop-loss touches, so events are built on the adjusted series.
    # (PR-Data-Split-Adjustment.)
    panel = load_adjusted_ohlcv(
        tickers,
        start=START,
        end=END,
        cache_dir=Path("data/cache/massive"),
        client_factory=_fail_s3,
    )
    onsets = compute_bull_onset_events(panel, tickers)
    events = attach_triple_barrier_exits(onsets, panel)
    events.to_parquet(ART / "events_panel.parquet", index=False)

    entry = pd.to_datetime(events["trade_date"]).dt.normalize()
    exit_ = pd.to_datetime(events["exit_date"]).dt.normalize()
    # exit chains only needed when exit strictly before option could expire;
    # we conservatively pre-warm every (ticker, date) in entry ∪ exit.
    pairs = pd.concat(
        [
            events[["ticker"]].assign(date=entry),
            events[["ticker"]].assign(date=exit_),
        ]
    ).drop_duplicates()
    pairs.to_parquet(ART / "prewarm_pairs.parquet", index=False)

    print(f"events: {len(events)} across {events['ticker'].nunique()} tickers")
    print("per ticker:\n", events.groupby("ticker").size().to_string())
    print(f"\nbarrier mix:\n{events['tb_barrier'].value_counts().to_string()}")
    print(f"\nunique (ticker,date) chain pulls to pre-warm: {len(pairs)}")
    print(f"  entry dates: {entry.nunique()} | exit dates: {exit_.nunique()}")
    hold = (exit_ - entry).dt.days
    print(f"hold calendar days: min/median/max = {hold.min()}/{hold.median()}/{hold.max()}")
    print(f"saved -> {ART/'events_panel.parquet'}")


if __name__ == "__main__":
    main()
