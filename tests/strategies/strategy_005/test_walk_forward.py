"""Unit tests for ``walk_forward.walk_forward_validate``.

Synthetic chain + scripted underlying mirror the management-knob fixture.
Covers the five Done-criteria checks for PR-VolSell-Walk-Forward-Validation:
- Fold-boundary partition cover (no overlap, full window)
- In-sample reference replays sweep_management_knob's close_at_30pct row
- Pooled OOS event count equals sum of per-fold event counts
- Shuffle-control assignment reproducible with a fixed seed
- Stratified shuffle preserves ticker proportions within tolerance
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.base_edge_sweep import (
    sweep_management_knob,
)
from optionsr.strategies.strategy_005_vrp_ic_index.walk_forward import (
    DEFAULT_FOLD_BOUNDARIES,
    FOLD_SUMMARY_COLUMNS,
    WALK_FORWARD_EVENT_COLUMNS,
    stratified_shuffle_assignment,
    walk_forward_validate,
)


def _build_synthetic_chain(*, expiry: pd.Timestamp, spot: float = 100.0) -> pd.DataFrame:
    """30-DTE chain — mirrors the management-knob test fixture."""
    from scipy.stats import norm

    strikes = np.arange(80.0, 121.0, 1.0)
    sigma_eff = 7.5
    deltas = 1.0 - norm.cdf((strikes - spot) / sigma_eff)
    sigma_price = 5.0
    time_value = 3.0 * np.exp(-(((strikes - spot) / sigma_price) ** 2))
    put_intrinsic = np.maximum(0.0, strikes - spot)
    call_intrinsic = np.maximum(0.0, spot - strikes)
    put_mid = put_intrinsic + time_value
    call_mid = call_intrinsic + time_value
    spread = 0.05
    return pd.DataFrame(
        {
            "strike": strikes,
            "delta": deltas,
            "callBidPrice": np.maximum(0.05, call_mid - spread),
            "callAskPrice": call_mid + spread,
            "putBidPrice": np.maximum(0.05, put_mid - spread),
            "putAskPrice": put_mid + spread,
            "expirDate": expiry,
            "dte": 30,
        }
    )


def _scripted_triggers() -> pd.DataFrame:
    """One trigger per fold + an in-sample-only event before fold 1.

    Dates land inside each OOS window: 2022-10-15 (in-sample only, before f1),
    2023-07-15 (f1), 2024-07-15 (f2), 2025-07-15 (f3).
    """
    return pd.DataFrame(
        {
            "ticker": ["SPY", "QQQ", "IWM", "SPY"],
            "trade_date": [
                dt.date(2022, 10, 15),
                dt.date(2023, 7, 15),
                dt.date(2024, 7, 15),
                dt.date(2025, 7, 15),
            ],
        }
    )


def _chain_loader(_ticker, trade_date):
    expiry = pd.Timestamp(trade_date) + pd.Timedelta(days=30)
    return _build_synthetic_chain(expiry=expiry)


def _underlying_loader(_ticker, _date):
    return 100.0


def test_fold_boundaries_partition_cover() -> None:
    """OOS windows are contiguous, non-overlapping, and cover 2023-06-01 → 2026-05-26."""
    fb = DEFAULT_FOLD_BOUNDARIES
    assert fb[0][1] == "2023-06-01"
    assert fb[-1][2] == "2026-05-26"
    for prev, curr in zip(fb, fb[1:], strict=False):
        prev_end = pd.Timestamp(prev[2])
        curr_start = pd.Timestamp(curr[1])
        # contiguous (curr_start = prev_end + 1 day) and non-overlapping
        assert curr_start == prev_end + pd.Timedelta(days=1)


def test_in_sample_reference_matches_management_knob() -> None:
    """The in_sample_ref row must replay sweep_management_knob's close_at_30pct
    row on the same triggers — pure regression check on the engine reuse."""
    triggers = _scripted_triggers()
    per_fold, _shuffle, _events = walk_forward_validate(
        triggers,
        orats_chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        wing_delta=0.08,
        target_dte=30,
        management_style="close_at_30pct",
        fold_boundaries=DEFAULT_FOLD_BOUNDARIES,
    )
    isr = per_fold[per_fold["fold_id"] == "in_sample_ref"].iloc[0]

    mk_summary, _ = sweep_management_knob(
        triggers,
        orats_chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        wing_delta=0.08,
        target_dte=30,
        exit_thresholds_pct=(30,),
        include_hold_to_expiry_baseline=False,
    )
    mk_row = mk_summary.iloc[0]
    for col in ("n_events", "win_rate", "mean_pnl", "total_pnl"):
        assert (
            abs(float(isr[col]) - float(mk_row[col])) < 1e-6
        ), f"{col}: walk_forward in_sample_ref={isr[col]} vs management_knob={mk_row[col]}"


def test_pooled_oos_event_count_equals_sum_of_folds() -> None:
    """pooled_oos row's n_events equals f1 + f2 + f3 (no double counting)."""
    triggers = _scripted_triggers()
    per_fold, _shuffle, events = walk_forward_validate(
        triggers,
        orats_chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        wing_delta=0.08,
        target_dte=30,
        management_style="close_at_30pct",
        fold_boundaries=DEFAULT_FOLD_BOUNDARIES,
    )
    fold_n = int(per_fold[per_fold["fold_id"].isin(["f1", "f2", "f3"])]["n_events"].sum())
    pooled_n = int(per_fold[per_fold["fold_id"] == "pooled_oos"].iloc[0]["n_events"])
    assert fold_n == pooled_n

    # also: per-event long frame's fold rows sum to the pooled count
    long_fold_rows = events[events["fold_id"].isin(["f1", "f2", "f3"])]
    assert len(long_fold_rows) == pooled_n

    assert list(events.columns) == list(WALK_FORWARD_EVENT_COLUMNS)
    assert list(per_fold.columns) == list(FOLD_SUMMARY_COLUMNS)


def test_shuffle_assignment_reproducible_with_seed() -> None:
    """Same seed twice → identical bucket membership."""
    events = pd.DataFrame(
        {
            "ticker": ["SPY"] * 30 + ["QQQ"] * 30 + ["IWM"] * 30,
            "trade_date": pd.date_range("2024-01-01", periods=90, freq="D"),
        }
    )
    a = stratified_shuffle_assignment(events, k=3, seed=42)
    b = stratified_shuffle_assignment(events, k=3, seed=42)
    np.testing.assert_array_equal(a, b)
    # different seed → at least one differing position (sanity, near-certain w/ n=90)
    c = stratified_shuffle_assignment(events, k=3, seed=43)
    assert not np.array_equal(a, c)


def test_stratified_shuffle_preserves_ticker_proportions() -> None:
    """Per-bucket ticker proportions stay within ±5% of global mix."""
    # 60/30/10 mix, n=200 → smallest cell has ~6-7 events per bucket; ±5% absolute is ~10pp tolerance
    events = pd.DataFrame(
        {
            "ticker": (["SPY"] * 120) + (["QQQ"] * 60) + (["IWM"] * 20),
            "trade_date": pd.date_range("2024-01-01", periods=200, freq="D"),
        }
    )
    buckets = stratified_shuffle_assignment(events, k=3, seed=20260526)
    events = events.copy()
    events["bucket"] = buckets
    global_props = events["ticker"].value_counts(normalize=True)
    for b in (1, 2, 3):
        sub = events[events["bucket"] == b]
        props = sub["ticker"].value_counts(normalize=True)
        for tkr, p in global_props.items():
            assert abs(float(props.get(tkr, 0.0)) - float(p)) < 0.05, (
                f"bucket {b} ticker {tkr}: bucket_prop={props.get(tkr, 0.0):.3f} vs "
                f"global={p:.3f}"
            )
