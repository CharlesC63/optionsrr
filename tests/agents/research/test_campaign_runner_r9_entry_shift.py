"""R9 event-time hygiene: EOD-derived triggers ENTER at t+1, not t+0.

A trigger observed at the day-t close is only actionable next session, so the
sim must be handed a t+1 ENTRY date — while the signal date (t) keeps driving
window membership, dedup, edges, and event_times. These tests pin BOTH halves:

  * the simulator receives the next-trading-day entry (t+1), and
  * result.event_times stay on the signal day (t).

The shift is deterministic weekday arithmetic (holiday-naive, the cemetery /
data_coverage convention): a Friday signal enters the following Monday.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.campaign_runner import (
    EdgeCampaignRunner,
    _entry_shift_days,
    _next_weekday,
)
from optionsr.agents.research.types import Hypothesis

_DISC = (dt.date(2023, 1, 1), dt.date(2023, 6, 30))
_OOS = (dt.date(2023, 7, 1), dt.date(2023, 12, 31))
_NOW = datetime(2023, 1, 1, tzinfo=UTC)


def _hyp(edge_id: str) -> Hypothesis:
    return Hypothesis(
        hypothesis_id="H1",
        sleeve_id=edge_id,
        edge_id=edge_id,
        mechanism="a real mechanism statement for the test",
        as_of=_NOW,
    )


def _iv_loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
    # A Thursday discovery signal (2023-02-02) and a Friday OOS signal
    # (2023-08-04) so the t+1 shift is unambiguous (Thu->Fri, Fri->Mon).
    if ticker != "SPY":
        return pd.DataFrame(columns=["trade_date", "iv_pctile_1y"])
    return pd.DataFrame({"trade_date": ["2023-02-02", "2023-08-04"], "iv_pctile_1y": [96.0, 97.0]})


def test_next_weekday_skips_the_weekend() -> None:
    # Friday -> Monday (t+1 trading day, holiday-naive).
    assert _next_weekday(dt.date(2023, 8, 4)) == dt.date(2023, 8, 7)
    # Thursday -> Friday.
    assert _next_weekday(dt.date(2023, 2, 2)) == dt.date(2023, 2, 3)


def test_eod_datasets_shift_but_exemptions_do_not() -> None:
    # Every trigger dataset in the repo today is EOD-published -> t+1.
    assert _entry_shift_days("cores") == 1
    assert _entry_shift_days("iv_surface") == 1
    assert _entry_shift_days("system:squeeze_ultra") == 1


def test_sim_receives_t_plus_1_entry_while_event_times_stay_at_t(tmp_path: Path) -> None:
    seen_entry_dates: list[dt.date] = []

    def _capturing_sim(triggers: pd.DataFrame, **_kwargs: object):
        for d in triggers["trade_date"]:
            seen_entry_dates.append(pd.Timestamp(d).date())
        pnl = triggers[["ticker", "trade_date"]].copy()
        pnl["net_pnl"] = [1.0] * len(pnl)
        skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
        return pnl, skips

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_capturing_sim,
        dv_sim=_capturing_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
    )
    result = runner.run(_hyp("EDGE-02-ivpctile-extreme-short"), regime_conditioning=False)

    assert result.status == "ok"
    # The SIM saw the t+1 ENTRY dates (Thu->Fri discovery, Fri->Mon OOS).
    assert dt.date(2023, 2, 3) in seen_entry_dates  # 2023-02-02 (Thu) + 1
    assert dt.date(2023, 8, 7) in seen_entry_dates  # 2023-08-04 (Fri) -> Mon
    # The t+0 signal dates were NOT handed to the sim.
    assert dt.date(2023, 2, 2) not in seen_entry_dates
    assert dt.date(2023, 8, 4) not in seen_entry_dates

    # event_times stay on the SIGNAL day (t): the observation is at t, the trade
    # is entered at t+1. Windows/series still key on the signal date.
    assert [t.date() for t in result.event_times] == [dt.date(2023, 2, 2)]
    assert [t.date() for t in result.oos_event_times] == [dt.date(2023, 8, 4)]
    # And the priced series rejoined cleanly (one event per window).
    assert len(result.net_pnls) == 1
    assert len(result.oos_net_stopfill) == 1


def test_same_close_declared_spec_hands_sim_the_signal_date(tmp_path: Path) -> None:
    """P0 fix (d) — a spec DECLARING the ruled same-close fill enters at t+0.

    The monster_momo ruling (PROGRESS SESSION-26 addendum 29 round 2,
    2026-08-06): entry = CLOSE-OF-TRIGGER-DAY, honored EXPLICITLY by the
    campaign sim — no silent t+1 remap. The declaration channel is
    ``EdgeSpec.entry_timing == "same_close"`` with its ruling citation; the
    default stays the R9-conservative t+1 (pinned by the tests above).
    """
    seen_entry_dates: list[dt.date] = []

    def _capturing_sim(triggers: pd.DataFrame, **_kwargs: object):
        for d in triggers["trade_date"]:
            seen_entry_dates.append(pd.Timestamp(d).date())
        pnl = triggers[["ticker", "trade_date"]].copy()
        pnl["net_pnl"] = [1.0] * len(pnl)
        skips = pd.DataFrame(columns=["ticker", "trade_date", "reason", "detail"])
        return pnl, skips

    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        ic_sim=_capturing_sim,
        dv_sim=_capturing_sim,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
    )
    hyp = Hypothesis(
        hypothesis_id="H-same-close",
        sleeve_id="EDGE-SIM-same-close",
        edge_id="EDGE-SIM-same-close",
        mechanism="a real mechanism statement for the same-close declaration test",
        as_of=_NOW,
        params={
            "family": "vol_pricing",
            "readiness": "runnable",
            "dataset": "cores",
            "trigger_column": "iv_pctile_1y",
            "trigger_op": ">",
            "trigger_threshold": 90.0,
            "structure": "iron_condor",
            "universe": ("SPY",),
            "entry_timing": "same_close",
            "entry_timing_ruling": (
                "PROGRESS SESSION-26 addendum 29 round 2 (2026-08-06): entry = "
                "CLOSE-OF-TRIGGER-DAY, no silent t+1 remap"
            ),
        },
    )
    result = runner.run(hyp, regime_conditioning=False)

    assert result.status == "ok"
    # The SIM saw the SIGNAL dates themselves (t+0 same-close fill).
    assert dt.date(2023, 2, 2) in seen_entry_dates
    assert dt.date(2023, 8, 4) in seen_entry_dates
    # No shifted t+1 dates were handed to the sim.
    assert dt.date(2023, 2, 3) not in seen_entry_dates
    assert dt.date(2023, 8, 7) not in seen_entry_dates
    # event_times key on the signal day either way.
    assert [t.date() for t in result.event_times] == [dt.date(2023, 2, 2)]
    assert [t.date() for t in result.oos_event_times] == [dt.date(2023, 8, 4)]


def test_restore_signal_dates_is_noop_when_unshifted() -> None:
    pnl = pd.DataFrame({"ticker": ["SPY"], "trade_date": [dt.date(2023, 2, 3)], "net_pnl": [1.0]})
    out = EdgeCampaignRunner._restore_signal_dates(pnl, 0, {})
    assert list(out["trade_date"]) == [dt.date(2023, 2, 3)]


def test_restore_signal_dates_drops_entries_with_no_recorded_signal(tmp_path: Path) -> None:
    # Two priced rows: one whose entry maps back to a recorded signal, one with
    # NO recorded signal. The unmapped row must be DROPPED — the downstream
    # merge (_series) is a LEFT join on the priced frame, so keeping it would
    # manufacture a phantom edge-0.0 event stamped with the entry date.
    pnl = pd.DataFrame(
        {
            "ticker": ["SPY", "SPY"],
            "trade_date": [dt.date(2023, 2, 3), dt.date(2023, 2, 10)],
            "net_pnl": [1.0, -1.0],
        }
    )
    signal_by_entry = {("SPY", dt.date(2023, 2, 3)): dt.date(2023, 2, 2)}
    restored = EdgeCampaignRunner._restore_signal_dates(pnl, 1, signal_by_entry)

    # The legitimate row is restored to its signal date and otherwise untouched.
    assert list(restored["trade_date"]) == [dt.date(2023, 2, 2)]
    assert list(restored["net_pnl"]) == [1.0]
    # The unmapped row contributes NO event: neither its entry date nor an
    # entry-dated leftover survives.
    assert len(restored) == 1
    assert dt.date(2023, 2, 10) not in list(restored["trade_date"])

    # And through the signal-keyed merge: exactly one event, carrying the real
    # edge — no phantom zero-edge event inflates the event count.
    runner = EdgeCampaignRunner(
        discovery_window=_DISC,
        oos_window=_OOS,
        iv_loader=_iv_loader,
        chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
        binom_test=lambda _k, _n, _p: 0.04,
        artifact_dir=tmp_path / "art",
    )
    triggers = pd.DataFrame(
        {"ticker": ["SPY"], "trade_date": [dt.date(2023, 2, 2)], "_edge": [42.0]}
    )
    # B3 widened _series again: per-event tickers + exit reasons ride the
    # series (persistence-only; the assertions above are unchanged).
    net_pnls, edges, event_times, exit_times, tickers, exit_reasons = runner._series(
        triggers, restored
    )
    assert net_pnls == [1.0]
    assert edges == [42.0]
    assert [t.date() for t in event_times] == [dt.date(2023, 2, 2)]
    # P-1 widened _series to carry per-event exits; no sim exit_date here.
    assert exit_times == [None]
    assert tickers == ["SPY"]
    assert exit_reasons == [None]
