"""Unit tests for the PR-VolSell-Walk-Forward-Expanded-Universe diagnostic 3.9.

Covers:
- Expanded universe trigger count ≥ 2× 3-ticker count (sanity gate from handoff)
- Per-fold event counts sum to pooled OOS count exactly
- bootstrap_sharpe_ci is reproducible across runs with the same seed
- Stratified shuffle yields ~equal per-bucket trade counts AND preserves
  ticker proportions across all 23 tickers
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
    PILOT_UNIVERSE_23,
    TRAINING_UNIVERSE_3,
)
from optionsr.strategies.strategy_005_vrp_ic_index.walk_forward import (
    DEFAULT_FOLD_BOUNDARIES,
    bootstrap_sharpe_ci,
    stratified_shuffle_assignment,
    walk_forward_validate,
)


def _build_synthetic_chain(*, expiry: pd.Timestamp, spot: float = 100.0) -> pd.DataFrame:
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


def _chain_loader(_ticker, trade_date):
    return _build_synthetic_chain(expiry=pd.Timestamp(trade_date) + pd.Timedelta(days=30))


def _underlying_loader(_ticker, _date):
    return 100.0


def _triggers(tickers: tuple[str, ...]) -> pd.DataFrame:
    """One in-sample-only event before f1, plus one per fold per ticker."""
    rows = []
    for tkr in tickers:
        for d in (
            dt.date(2022, 10, 15),
            dt.date(2023, 7, 15),
            dt.date(2024, 7, 15),
            dt.date(2025, 7, 15),
        ):
            rows.append({"ticker": tkr, "trade_date": d})
    return pd.DataFrame(rows)


def test_expanded_trigger_count_at_least_2x_training_3() -> None:
    """Sanity: 23-ETF count ≥ 2× 3-ETF count on identical fold layout."""
    triggers_3 = _triggers(TRAINING_UNIVERSE_3)
    triggers_23 = _triggers(PILOT_UNIVERSE_23)
    assert len(triggers_23) >= 2 * len(triggers_3)
    assert len(PILOT_UNIVERSE_23) == 23


def test_per_fold_counts_sum_to_pooled_oos() -> None:
    """f1 + f2 + f3 event counts equal pooled_oos event count exactly."""
    per_fold, _shuffle, events = walk_forward_validate(
        _triggers(PILOT_UNIVERSE_23),
        orats_chain_loader=_chain_loader,
        underlying_loader=_underlying_loader,
        wing_delta=0.08,
        target_dte=30,
        management_style="close_at_30pct",
        fold_boundaries=DEFAULT_FOLD_BOUNDARIES,
    )
    fold_sum = int(per_fold[per_fold["fold_id"].isin(["f1", "f2", "f3"])]["n_events"].sum())
    pooled = int(per_fold[per_fold["fold_id"] == "pooled_oos"].iloc[0]["n_events"])
    assert fold_sum == pooled

    # And the per-event long frame has the same f1+f2+f3 row count.
    assert int(events[events["fold_id"].isin(["f1", "f2", "f3"])].shape[0]) == pooled


def test_bootstrap_sharpe_ci_reproducible_with_seed() -> None:
    """Same seed + same input ⇒ identical (point, lo, hi)."""
    rng = np.random.default_rng(42)
    pnl = pd.Series(rng.normal(loc=50.0, scale=400.0, size=300))
    a = bootstrap_sharpe_ci(pnl, span_years=1.0, n_iters=500, seed=20260526)
    b = bootstrap_sharpe_ci(pnl, span_years=1.0, n_iters=500, seed=20260526)
    assert a == b
    # Point estimate is inside the CI envelope.
    assert a[1] <= a[0] <= a[2]
    # Different seed → different bounds (near-certain w/ n=500).
    c = bootstrap_sharpe_ci(pnl, span_years=1.0, n_iters=500, seed=20260527)
    assert (a[1], a[2]) != (c[1], c[2])


def test_stratified_shuffle_equal_buckets_and_ticker_proportions() -> None:
    """Per-bucket trade count within ±5% of equal split AND ticker proportions
    preserved across 23 tickers within ±5%."""
    # 23-ETF, ~50 trades each → n=1150. Each bucket should be ~383.
    rng = np.random.default_rng(0)
    rows = []
    for tkr in PILOT_UNIVERSE_23:
        n_t = int(rng.integers(40, 60))
        for d in pd.date_range("2024-01-01", periods=n_t, freq="3D"):
            rows.append({"ticker": tkr, "trade_date": d})
    events = pd.DataFrame(rows)
    buckets = stratified_shuffle_assignment(events, k=3, seed=20260526)
    events = events.copy()
    events["bucket"] = buckets

    # Bucket sizes within ±5% of equal.
    per_bucket = events.groupby("bucket").size()
    target = len(events) / 3
    for sz in per_bucket:
        assert (
            abs(int(sz) - target) / target <= 0.05
        ), f"bucket size {sz} drifts from target {target:.1f} by > 5%"

    # Ticker proportions per bucket within ±5% absolute of global.
    global_props = events["ticker"].value_counts(normalize=True)
    for b in (1, 2, 3):
        sub = events[events["bucket"] == b]
        props = sub["ticker"].value_counts(normalize=True)
        for tkr, p in global_props.items():
            assert abs(float(props.get(tkr, 0.0)) - float(p)) <= 0.05, (
                f"bucket {b} ticker {tkr}: bucket_prop={props.get(tkr, 0.0):.3f} "
                f"vs global={p:.3f}"
            )
