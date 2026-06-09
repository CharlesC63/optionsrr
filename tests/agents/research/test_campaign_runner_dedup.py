"""Regression: the trigger frame is one row per (ticker, trade_date) (LOCK-031).

Locks the dedup invariant that fixes the ``CAMP-14b3bce9484748dc`` leakage: the
lake's per-(ticker,trade_date) datasets (``monies_forecast`` ~725 (expiry,
delta-bucket) rows/day) emit many threshold-crossing rows on the same date, but a
trade-day is ONE iron-condor entry — the structural unit the simulator prices.
Without dedup the runner priced ~725 condors/day and then self-joined them in
``_series`` into a near-cartesian blow-up (n_events → 7.4M, net Sharpe → 101,
OOS Sharpe → 1287, DSR pegged at 1.0000). These tests pin both the pure dedup
transform and the end-to-end runner behaviour.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import (
    EdgeCampaignRunner,
    _one_trigger_per_trade_date,
)
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)


def _synthetic_triggers(n_rows: int = 1000, n_unique: int = 50) -> pd.DataFrame:
    """``n_rows`` trigger rows spanning exactly ``n_unique`` (ticker, trade_date)
    pairs, with a strictly increasing ``_edge`` per row so the per-group maximum is
    unambiguous and predictable."""
    base = dt.date(2023, 1, 2)
    rows = []
    for i in range(n_rows):
        pair = i % n_unique  # round-robin → each pair gets n_rows/n_unique rows
        rows.append(
            {
                "ticker": "SPY" if pair % 2 == 0 else "QQQ",
                "trade_date": base + dt.timedelta(days=pair),
                "_edge": float(i),  # strictly increasing ⇒ later rows win
            }
        )
    return pd.DataFrame(rows)


def test_dedup_collapses_to_one_row_per_pair() -> None:
    df = _synthetic_triggers(n_rows=1000, n_unique=50)
    assert len(df) == 1000
    out = _one_trigger_per_trade_date(df)
    # Exactly one row per (ticker, trade_date) pair.
    assert len(out) == 50
    assert not out.duplicated(subset=["ticker", "trade_date"]).any()


def test_dedup_keeps_max_edge_per_group() -> None:
    df = _synthetic_triggers(n_rows=1000, n_unique=50)
    out = _one_trigger_per_trade_date(df)
    # The kept _edge for each pair is the group maximum (keep="first" after a
    # descending stable sort selects the strongest-edge row).
    expected = (
        df.groupby(["ticker", "trade_date"])["_edge"].max().reset_index().sort_values("_edge")
    )
    got = out.sort_values("_edge").reset_index(drop=True)
    expected = expected.sort_values("_edge").reset_index(drop=True)
    assert got["_edge"].tolist() == expected["_edge"].tolist()
    # Spot-check: pair 0 (SPY, 2023-01-02) had rows _edge ∈ {0,50,100,...,950};
    # the survivor must be 950, not 0.
    kept = out[(out["ticker"] == "SPY") & (out["trade_date"] == dt.date(2023, 1, 2))]
    assert len(kept) == 1
    assert float(kept["_edge"].iloc[0]) == 950.0


def test_dedup_key_includes_ticker_not_just_date() -> None:
    # The dedup key is (ticker, trade_date), NOT trade_date alone: distinct
    # tickers trading the SAME calendar day are SEPARATE condor entries and must
    # both survive. (Kills a mutant that dropped 'ticker' from the subset.)
    same_day = dt.date(2023, 1, 2)
    df = pd.DataFrame(
        [
            {"ticker": "SPY", "trade_date": same_day, "_edge": 0.1},
            {"ticker": "SPY", "trade_date": same_day, "_edge": 0.9},  # SPY winner
            {"ticker": "QQQ", "trade_date": same_day, "_edge": 0.2},
            {"ticker": "QQQ", "trade_date": same_day, "_edge": 0.7},  # QQQ winner
        ]
    )
    out = _one_trigger_per_trade_date(df)
    # Two distinct events survive (one per ticker), not one.
    assert len(out) == 2
    assert set(out["ticker"]) == {"SPY", "QQQ"}
    by_ticker = out.set_index("ticker")["_edge"].to_dict()
    assert by_ticker["SPY"] == 0.9
    assert by_ticker["QQQ"] == 0.7


def test_dedup_empty_and_none_are_passthrough() -> None:
    empty = pd.DataFrame(columns=["ticker", "trade_date", "_edge"])
    assert len(_one_trigger_per_trade_date(empty)) == 0
    assert _one_trigger_per_trade_date(None) is None


def _many_rows_per_day_loader(rows_per_day: int = 700):
    """Fake lake loader emulating monies_forecast: many rows per trade-date that
    ALL cross the iv_pctile_1y threshold (one entry-day, many delta-bucket rows)."""

    def _loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        if ticker != "SPY":
            return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
        days = ["2023-02-01", "2023-03-01", "2023-08-01"]  # 2 discovery, 1 OOS
        recs = []
        for d in days:
            for k in range(rows_per_day):
                recs.append({"trade_date": d, "iv_pctile_1y": 96.0 + k * 1e-4})
        return pd.DataFrame(recs)

    return _loader


def test_runner_emits_one_event_per_trade_date_end_to_end(tmp_path: Path) -> None:
    # The leakage repro, end-to-end: 700 rows/day in, ONE event/day out. Without
    # the dedup this produced 700 priced condors/day and a 700x700 self-join.
    captured: dict[str, int] = {}

    def _counting_ic_sim(
        triggers: pd.DataFrame, **_kwargs: object
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        # The simulator must receive ONE (ticker, trade_date) per entry-day.
        captured["sim_rows"] = max(captured.get("sim_rows", 0), len(triggers))
        pnl = triggers[["ticker", "trade_date"]].copy()
        pnl["net_pnl"] = [1.0] * len(pnl)
        skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
        return pnl, skips

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_many_rows_per_day_loader(rows_per_day=700),
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_counting_ic_sim,
        dv_sim=_counting_ic_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(
        Hypothesis(
            hypothesis_id="H1",
            sleeve_id="EDGE-02-ivpctile-extreme-short",
            edge_id="EDGE-02-ivpctile-extreme-short",
            mechanism="a real mechanism statement for the test",
            as_of=_NOW,
        ),
        regime_conditioning=False,
    )
    assert result.status == "ok"
    # 2 discovery entry-days, 1 OOS entry-day — NOT 1400 / 700.
    assert len(result.net_pnls) == 2
    assert len(result.event_times) == 2
    assert len(result.oos_net_stopfill) == 1
    # The simulator never saw more rows than there are entry-days in a window.
    assert captured["sim_rows"] <= 2
