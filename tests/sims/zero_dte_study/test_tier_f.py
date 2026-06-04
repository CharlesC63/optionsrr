"""Hermetic tests for the Tier-F FORWARD scoring harness.

All tests use synthetic DataFrames — no network, no live token, no real capture files.
Pre-registration anchor: ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md §13.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
import pytest

from optionsr.sims.zero_dte_study.tier_f import (
    _UNAVAILABLE_FLOW,
    _cluster_darkpool,
    _divergence_label,
    _find_gamma_flip,
    _slope,
    compute_charm_features,
    compute_darkpool_features,
    compute_flow_features,
    compute_gex_features,
    compute_signed_delta_notional,
    daily_forward_scorecard,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_flow_df(
    n_rows: int = 10,
    side_signs: list[float] | None = None,
    deltas: list[float] | None = None,
    sizes: list[float] | None = None,
    spots: list[float] | None = None,
    base_ts: str = "2026-06-04 10:00:00",
    freq_seconds: int = 60,
    is_0dte: list[bool] | None = None,
    right: list[str] | None = None,
) -> pd.DataFrame:
    """Produce a minimal synthetic per-minute flow frame."""
    ts = pd.date_range(base_ts, periods=n_rows, freq=f"{freq_seconds}s")
    data: dict[str, Any] = {
        "timestamp": ts,
        "side_sign": side_signs if side_signs is not None else [1.0] * n_rows,
        "delta": deltas if deltas is not None else [0.5] * n_rows,
        "size": sizes if sizes is not None else [10.0] * n_rows,
        "spot": spots if spots is not None else [5500.0] * n_rows,
    }
    if is_0dte is not None:
        data["is_0dte"] = is_0dte
    if right is not None:
        data["right"] = right
    return pd.DataFrame(data)


def _make_gex_df(
    strikes: list[float],
    call_gex: list[float],
    put_gex: list[float],
    expiry: str = "2026-06-04",
    snapshot_ts: str = "2026-06-04T12:00:00+00:00",
) -> pd.DataFrame:
    total_gex = [c + p for c, p in zip(call_gex, put_gex, strict=False)]
    return pd.DataFrame(
        {
            "snapshot_ts": snapshot_ts,
            "source": "uw.greek-exposure",
            "expiry": expiry,
            "strike": strikes,
            "call_gex": call_gex,
            "put_gex": put_gex,
            "total_gex": total_gex,
        }
    )


def _make_dp_df(
    prices: list[float],
    sizes: list[float],
    snapshot_ts: str = "2026-06-04T12:00:00+00:00",
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "snapshot_ts": snapshot_ts,
            "source": "uw.darkpool",
            "tracking_id": [str(i) for i in range(len(prices))],
            "executed_at": snapshot_ts,
            "price": prices,
            "size": sizes,
            "premium": [p * s for p, s in zip(prices, sizes, strict=False)],
            "sale_cond_codes": [None] * len(prices),
        }
    )


# ---------------------------------------------------------------------------
# compute_signed_delta_notional
# ---------------------------------------------------------------------------


class TestComputeSignedDeltaNotional:
    def test_basic_ask_side(self) -> None:
        df = _make_flow_df(n_rows=1, side_signs=[1.0], deltas=[0.5], sizes=[10.0], spots=[5500.0])
        result = compute_signed_delta_notional(df)
        # 1.0 * 0.5 * 10.0 * 100 * 5500.0 = 2_750_000
        assert math.isclose(result[0], 2_750_000.0)

    def test_bid_side_is_negative(self) -> None:
        df = _make_flow_df(n_rows=1, side_signs=[-1.0], deltas=[0.5], sizes=[10.0], spots=[5500.0])
        result = compute_signed_delta_notional(df)
        assert result[0] < 0

    def test_mid_side_is_zero(self) -> None:
        df = _make_flow_df(n_rows=1, side_signs=[0.0], deltas=[0.5], sizes=[10.0], spots=[5500.0])
        result = compute_signed_delta_notional(df)
        assert result[0] == 0.0

    def test_missing_column_raises(self) -> None:
        df = _make_flow_df(n_rows=2)
        df = df.drop(columns=["delta"])
        with pytest.raises(ValueError, match="missing required columns"):
            compute_signed_delta_notional(df)

    def test_multiple_rows(self) -> None:
        n = 5
        df = _make_flow_df(
            n_rows=n,
            side_signs=[1.0, -1.0, 0.0, 1.0, -1.0],
            deltas=[0.5] * n,
            sizes=[10.0] * n,
            spots=[5500.0] * n,
        )
        result = compute_signed_delta_notional(df)
        assert len(result) == n
        expected = [1.0, -1.0, 0.0, 1.0, -1.0]
        for val, exp_sign in zip(result, expected, strict=False):
            assert (val > 0) == (exp_sign > 0) or (val == 0.0 and exp_sign == 0.0)


# ---------------------------------------------------------------------------
# _slope and _divergence_label
# ---------------------------------------------------------------------------


class TestSlope:
    def test_ascending(self) -> None:
        s = pd.Series([1.0, 2.0, 3.0, 4.0])
        assert _slope(s) > 0

    def test_descending(self) -> None:
        s = pd.Series([4.0, 3.0, 2.0, 1.0])
        assert _slope(s) < 0

    def test_flat(self) -> None:
        s = pd.Series([2.0, 2.0, 2.0])
        assert _slope(s) == 0.0

    def test_single_element(self) -> None:
        s = pd.Series([5.0])
        assert _slope(s) == 0.0

    def test_empty(self) -> None:
        s = pd.Series([], dtype=float)
        assert _slope(s) == 0.0


class TestDivergenceLabel:
    def test_confirming_both_up(self) -> None:
        price = pd.Series([1.0, 2.0, 3.0])
        flow = pd.Series([10.0, 20.0, 30.0])
        assert _divergence_label(price, flow) == "CONFIRMING"

    def test_diverging_opposite(self) -> None:
        price = pd.Series([3.0, 2.0, 1.0])
        flow = pd.Series([10.0, 20.0, 30.0])
        assert _divergence_label(price, flow) == "DIVERGING"

    def test_flat_when_price_flat(self) -> None:
        price = pd.Series([5.0, 5.0, 5.0])
        flow = pd.Series([10.0, 20.0, 30.0])
        assert _divergence_label(price, flow) == "FLAT"

    def test_flat_when_flow_flat(self) -> None:
        price = pd.Series([1.0, 2.0, 3.0])
        flow = pd.Series([5.0, 5.0, 5.0])
        assert _divergence_label(price, flow) == "FLAT"


# ---------------------------------------------------------------------------
# compute_flow_features
# ---------------------------------------------------------------------------


class TestComputeFlowFeatures:
    def test_empty_returns_unavailable(self) -> None:
        df = pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot"])
        result = compute_flow_features(df)
        assert result.available is False
        assert result is _UNAVAILABLE_FLOW

    def test_basic_positive_flow(self) -> None:
        df = _make_flow_df(n_rows=35, side_signs=[1.0] * 35)
        result = compute_flow_features(df, windows=(5, 10, 30))
        assert result.available is True
        assert len(result.windows) == 3
        for line in result.windows:
            assert line.total is not None
            assert line.total > 0

    def test_window_sizes_present(self) -> None:
        df = _make_flow_df(n_rows=35)
        result = compute_flow_features(df, windows=(5, 10, 30))
        window_sizes = [w.window_minutes for w in result.windows]
        assert window_sizes == [5, 10, 30]

    def test_0dte_line_when_column_present(self) -> None:
        n = 10
        df = _make_flow_df(n_rows=n, is_0dte=[True] * 5 + [False] * 5)
        result = compute_flow_features(df, windows=(10,))
        assert len(result.windows) == 1
        line = result.windows[0]
        assert line.zero_dte is not None

    def test_0dte_line_absent_when_column_missing(self) -> None:
        df = _make_flow_df(n_rows=10)
        result = compute_flow_features(df, windows=(10,))
        assert result.windows[0].zero_dte is None

    def test_call_put_lines_when_right_present(self) -> None:
        n = 10
        df = _make_flow_df(n_rows=n, right=["C"] * 5 + ["P"] * 5)
        result = compute_flow_features(df, windows=(10,))
        line = result.windows[0]
        assert line.calls is not None
        assert line.puts is not None

    def test_call_put_lines_absent_without_right(self) -> None:
        df = _make_flow_df(n_rows=10)
        result = compute_flow_features(df, windows=(10,))
        line = result.windows[0]
        assert line.calls is None
        assert line.puts is None

    def test_divergence_confirming(self) -> None:
        n = 35
        # Both price and flow rising
        spots = [5500.0 + i * 0.5 for i in range(n)]
        df = _make_flow_df(n_rows=n, side_signs=[1.0] * n, spots=spots)
        price_series = pd.Series(
            spots,
            index=pd.date_range("2026-06-04 10:00:00", periods=n, freq="60s"),
        )
        result = compute_flow_features(df, price_series=price_series, windows=(5, 10, 30))
        assert result.divergence == "CONFIRMING"

    def test_divergence_diverging(self) -> None:
        n = 35
        # Price falling (price_series descends), but flow SDN is positive and
        # rising (ask-side, constant spot so SDN is flat then accumulated sums
        # are still positive).  To get a genuine positive flow slope alongside a
        # negative price slope we supply an independent descending price_series
        # with a constant-spot flow frame (SDN constant → slope ≈ 0, which would
        # be FLAT), so instead we use bid-side flow (side_sign=-1) with rising
        # price, passed as a descending price_series overriding the direction.
        # Simplest approach: build price_series explicitly falling and flow frame
        # with RISING sdn via increasing delta.
        ts = pd.date_range("2026-06-04 10:00:00", periods=n, freq="60s")
        # Flow: ask-side, delta growing (0.1 → 0.1+0.03*i), constant spot → SDN rises
        deltas = [0.1 + 0.03 * i for i in range(n)]
        df = _make_flow_df(n_rows=n, side_signs=[1.0] * n, deltas=deltas, spots=[5500.0] * n)
        # Price: falls from 5500 to 5483 over the same window
        falling_prices = [5500.0 - i * 0.5 for i in range(n)]
        price_series = pd.Series(falling_prices, index=ts)
        result = compute_flow_features(df, price_series=price_series, windows=(5, 10, 30))
        assert result.divergence == "DIVERGING"

    def test_divergence_flat_without_price_series(self) -> None:
        df = _make_flow_df(n_rows=10)
        result = compute_flow_features(df, price_series=None, windows=(5, 10, 30))
        assert result.divergence == "FLAT"

    def test_missing_required_column_raises(self) -> None:
        df = _make_flow_df(n_rows=5).drop(columns=["spot"])
        with pytest.raises(ValueError, match="missing columns"):
            compute_flow_features(df)

    def test_divergence_window_is_longest(self) -> None:
        df = _make_flow_df(n_rows=35)
        result = compute_flow_features(df, windows=(5, 10, 30))
        assert result.divergence_window_minutes == 30


# ---------------------------------------------------------------------------
# _find_gamma_flip
# ---------------------------------------------------------------------------


class TestFindGammaFlip:
    def test_no_flip_all_positive(self) -> None:
        s = pd.Series([10.0, 20.0, 15.0], index=[5500.0, 5505.0, 5510.0])
        result = _find_gamma_flip(s)
        assert result is None

    def test_flip_found(self) -> None:
        # Cumulative: 30, 10, -5 → flip between 5505 and 5510
        s = pd.Series([30.0, -20.0, -15.0], index=[5500.0, 5505.0, 5510.0])
        result = _find_gamma_flip(s)
        assert result == 5510.0

    def test_empty_series(self) -> None:
        s = pd.Series([], dtype=float)
        result = _find_gamma_flip(s)
        assert result is None

    def test_single_element(self) -> None:
        s = pd.Series([5.0], index=[5500.0])
        result = _find_gamma_flip(s)
        assert result is None


# ---------------------------------------------------------------------------
# compute_gex_features
# ---------------------------------------------------------------------------


class TestComputeGexFeatures:
    def test_empty_returns_unavailable(self) -> None:
        df = pd.DataFrame(
            columns=[
                "snapshot_ts",
                "source",
                "expiry",
                "strike",
                "call_gex",
                "put_gex",
                "total_gex",
            ]
        )
        result = compute_gex_features(df, spot=5500.0)
        assert result.available is False

    def test_dampening_regime_positive_gex(self) -> None:
        # All positive GEX → DAMPENING
        df = _make_gex_df(
            strikes=[5490.0, 5495.0, 5500.0, 5505.0, 5510.0],
            call_gex=[10.0, 15.0, 20.0, 15.0, 10.0],
            put_gex=[5.0, 5.0, 5.0, 5.0, 5.0],
        )
        result = compute_gex_features(df, spot=5500.0)
        assert result.available is True
        assert result.regime == "DAMPENING"
        assert result.net_front_gex_sign == 1

    def test_amplifying_regime_negative_gex(self) -> None:
        # All negative GEX → AMPLIFYING
        df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[-10.0, -20.0, -10.0],
            put_gex=[-5.0, -5.0, -5.0],
        )
        result = compute_gex_features(df, spot=5500.0)
        assert result.available is True
        assert result.regime == "AMPLIFYING"
        assert result.net_front_gex_sign == -1

    def test_transition_when_near_flip(self) -> None:
        # Net positive but spot is exactly at the flip → TRANSITION
        # cumsum: 5.0, -10.0 (flip at 5501.0)
        df = _make_gex_df(
            strikes=[5500.0, 5501.0],
            call_gex=[5.0, -30.0],
            put_gex=[0.0, 15.0],
        )
        spot = 5501.0  # spot exactly at the flip strike
        result = compute_gex_features(df, spot=spot)
        assert result.available is True
        # flip_strike is 5501.0, flip_distance is 0.0 → within 0.1% threshold
        assert result.regime == "TRANSITION"

    def test_flip_strike_computed(self) -> None:
        df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[20.0, -30.0, 5.0],
            put_gex=[0.0, 0.0, 0.0],
        )
        result = compute_gex_features(df, spot=5500.0)
        # cumsum: 20, -10 → flip at 5500.0
        assert result.flip_strike == 5500.0

    def test_flip_distance_sign(self) -> None:
        df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[50.0, -100.0, 5.0],
            put_gex=[0.0, 0.0, 0.0],
        )
        result = compute_gex_features(df, spot=5510.0)
        # flip_distance = spot - flip_strike
        assert result.flip_distance_pts is not None
        assert math.isfinite(result.flip_distance_pts)

    def test_percentile_with_sufficient_history(self) -> None:
        # Build a 30-day history frame
        today_df = _make_gex_df(
            strikes=[5500.0],
            call_gex=[50.0],
            put_gex=[0.0],
            snapshot_ts="2026-06-04T12:00:00+00:00",
        )
        history_rows = []
        for d in range(30):
            ts = f"2026-05-{d + 1:02d}T12:00:00+00:00"
            history_rows.append(
                {
                    "snapshot_ts": ts,
                    "source": "uw.greek-exposure",
                    "expiry": "2026-05-04",
                    "strike": 5500.0,
                    "call_gex": float(d * 5),
                    "put_gex": 0.0,
                    "total_gex": float(d * 5),
                }
            )
        history_df = pd.DataFrame(history_rows)
        result = compute_gex_features(today_df, spot=5500.0, history_gex_df=history_df)
        assert result.available is True
        assert result.percentile is not None
        assert 0.0 <= result.percentile <= 100.0
        assert result.history_days == 30

    def test_percentile_note_when_insufficient_history(self) -> None:
        today_df = _make_gex_df(
            strikes=[5500.0],
            call_gex=[50.0],
            put_gex=[0.0],
        )
        # Only 5 days of history
        history_rows = []
        for d in range(5):
            ts = f"2026-05-{d + 1:02d}T12:00:00+00:00"
            history_rows.append(
                {
                    "snapshot_ts": ts,
                    "source": "uw.greek-exposure",
                    "expiry": "2026-05-04",
                    "strike": 5500.0,
                    "call_gex": float(d * 5),
                    "put_gex": 0.0,
                    "total_gex": float(d * 5),
                }
            )
        history_df = pd.DataFrame(history_rows)
        result = compute_gex_features(today_df, spot=5500.0, history_gex_df=history_df)
        assert result.percentile is None
        assert "insufficient history" in result.percentile_note
        assert "5" in result.percentile_note

    def test_no_history_note(self) -> None:
        today_df = _make_gex_df(
            strikes=[5500.0],
            call_gex=[50.0],
            put_gex=[0.0],
        )
        result = compute_gex_features(today_df, spot=5500.0, history_gex_df=None)
        assert result.percentile is None
        assert "no history" in result.percentile_note

    def test_gamma_flip_cross_detected(self) -> None:
        df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[50.0, -100.0, 5.0],
            put_gex=[0.0, 0.0, 0.0],
        )
        # flip at 5500.0; prior spot was below flip, current spot above → cross
        result = compute_gex_features(df, spot=5505.0, prior_spot=5495.0, prior_flip_strike=5500.0)
        assert result.gamma_flip_cross is True

    def test_gamma_flip_no_cross(self) -> None:
        df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[50.0, -100.0, 5.0],
            put_gex=[0.0, 0.0, 0.0],
        )
        # Both prior and current above flip → no cross
        result = compute_gex_features(df, spot=5505.0, prior_spot=5502.0, prior_flip_strike=5500.0)
        assert result.gamma_flip_cross is False

    def test_missing_required_column_raises(self) -> None:
        df = _make_gex_df(strikes=[5500.0], call_gex=[10.0], put_gex=[5.0])
        df = df.drop(columns=["strike"])
        with pytest.raises(ValueError, match="missing columns"):
            compute_gex_features(df, spot=5500.0)

    def test_selects_nearest_expiry(self) -> None:
        # Two expiries: front (today) and back (next week)
        front = _make_gex_df(
            strikes=[5500.0],
            call_gex=[50.0],
            put_gex=[0.0],
            expiry="2026-06-04",
            snapshot_ts="2026-06-04T12:00:00+00:00",
        )
        back = _make_gex_df(
            strikes=[5500.0],
            call_gex=[-500.0],
            put_gex=[0.0],
            expiry="2026-06-11",
            snapshot_ts="2026-06-04T12:00:00+00:00",
        )
        combined = pd.concat([front, back], ignore_index=True)
        result = compute_gex_features(combined, spot=5500.0)
        # Should use front expiry → positive GEX → DAMPENING
        assert result.regime == "DAMPENING"
        assert result.net_front_gex == pytest.approx(50.0)


# ---------------------------------------------------------------------------
# compute_charm_features
# ---------------------------------------------------------------------------


class TestComputeCharmFeatures:
    def test_unavailable_when_none(self) -> None:
        result = compute_charm_features(None, current_et_hour=12, current_et_minute=0)
        assert result.available is False
        assert "charm" in result.note.lower()

    def test_unavailable_when_no_charm_column(self) -> None:
        df = pd.DataFrame({"strike": [5500.0, 5505.0], "gamma": [0.01, 0.02]})
        result = compute_charm_features(df, current_et_hour=12, current_et_minute=0)
        assert result.available is False

    def test_unavailable_from_capture_store_note(self) -> None:
        # Verify the note explains the capture-store limitation
        result = compute_charm_features(None, current_et_hour=12, current_et_minute=0)
        assert "capture" in result.note.lower() or "schema" in result.note.lower()

    def test_charm_computed_when_column_present(self) -> None:
        df = pd.DataFrame({"strike": [5500.0, 5505.0, 5510.0], "charm": [-0.01, -0.02, -0.015]})
        result = compute_charm_features(df, current_et_hour=14, current_et_minute=45)
        assert result.available is True
        assert result.net_charm == pytest.approx(-0.045)
        assert result.net_charm_sign == -1

    def test_charm_window_flags(self) -> None:
        # Before 14:30 → not in charm window
        r1 = compute_charm_features(None, current_et_hour=13, current_et_minute=0)
        assert r1.in_charm_window is False
        assert r1.in_power_window is False

        # At 14:30 → in charm window
        r2 = compute_charm_features(None, current_et_hour=14, current_et_minute=30)
        assert r2.in_charm_window is True
        assert r2.in_power_window is False

        # At 15:30 → both charm and power
        r3 = compute_charm_features(None, current_et_hour=15, current_et_minute=30)
        assert r3.in_charm_window is True
        assert r3.in_power_window is True

    def test_positive_charm_sign(self) -> None:
        df = pd.DataFrame({"strike": [5500.0], "charm": [0.05]})
        result = compute_charm_features(df, current_et_hour=15, current_et_minute=0)
        assert result.net_charm_sign == 1

    def test_empty_df_unavailable(self) -> None:
        df = pd.DataFrame(columns=["strike", "charm"])
        result = compute_charm_features(df, current_et_hour=12, current_et_minute=0)
        assert result.available is False


# ---------------------------------------------------------------------------
# _cluster_darkpool
# ---------------------------------------------------------------------------


class TestClusterDarkpool:
    def test_empty_df(self) -> None:
        df = _make_dp_df([], [])
        result = _cluster_darkpool(df)
        assert result == ()

    def test_single_print(self) -> None:
        df = _make_dp_df([540.0], [100_000.0])
        result = _cluster_darkpool(df)
        assert len(result) == 1
        assert result[0].n_prints == 1
        assert result[0].total_size == pytest.approx(100_000.0)

    def test_clustering_nearby_prints(self) -> None:
        # Two prints very close in price → should cluster to one level
        df = _make_dp_df([540.00, 540.01], [100_000.0, 200_000.0])
        result = _cluster_darkpool(df, n_levels=5)
        # They should merge into one bin
        assert len(result) >= 1
        top = result[0]
        assert top.total_size == pytest.approx(300_000.0, rel=0.01)

    def test_top_n_levels_returned(self) -> None:
        prices = [540.0, 541.0, 542.0, 543.0, 544.0, 545.0]
        sizes = [100_000.0, 200_000.0, 300_000.0, 50_000.0, 400_000.0, 250_000.0]
        df = _make_dp_df(prices, sizes)
        result = _cluster_darkpool(df, n_levels=3)
        assert len(result) <= 3

    def test_sorted_by_total_size_descending(self) -> None:
        prices = [540.0, 541.0, 542.0]
        sizes = [100_000.0, 500_000.0, 200_000.0]
        df = _make_dp_df(prices, sizes)
        result = _cluster_darkpool(df, n_levels=3)
        for i in range(len(result) - 1):
            assert result[i].total_size >= result[i + 1].total_size


# ---------------------------------------------------------------------------
# compute_darkpool_features
# ---------------------------------------------------------------------------


class TestComputeDarkpoolFeatures:
    def test_none_returns_unavailable(self) -> None:
        result = compute_darkpool_features(None, spot=5500.0)
        assert result.available is False

    def test_empty_returns_unavailable(self) -> None:
        df = _make_dp_df([], [])
        result = compute_darkpool_features(df, spot=5500.0)
        # Empty df → cluster returns () → still marks available (data was provided)
        # but levels is empty
        assert len(result.levels) == 0

    def test_max_pain_drift(self) -> None:
        df = _make_dp_df([540.0], [100_000.0])
        result = compute_darkpool_features(df, spot=5510.0, max_pain=5500.0)
        assert result.max_pain == 5500.0
        assert result.max_pain_drift_pts == pytest.approx(10.0)

    def test_max_pain_none_when_not_supplied(self) -> None:
        df = _make_dp_df([540.0], [100_000.0])
        result = compute_darkpool_features(df, spot=5510.0)
        assert result.max_pain is None
        assert result.max_pain_drift_pts is None

    def test_note_contains_spy_warning(self) -> None:
        df = _make_dp_df([540.0], [100_000.0])
        result = compute_darkpool_features(df, spot=5500.0)
        assert result.available is True
        assert "SPY" in result.note or "spy" in result.note.lower()

    def test_exploratory_tier_c_note(self) -> None:
        df = _make_dp_df([540.0], [100_000.0])
        result = compute_darkpool_features(df, spot=5500.0)
        assert "Tier-C" in result.note or "exploratory" in result.note.lower()


# ---------------------------------------------------------------------------
# daily_forward_scorecard — aggregator
# ---------------------------------------------------------------------------


class TestDailyForwardScorecard:
    def test_all_unavailable_when_no_data(self) -> None:
        scorecard = daily_forward_scorecard("2026-06-04")
        assert scorecard.date == "2026-06-04"
        assert scorecard.spot is None
        assert scorecard.flow.available is False
        assert scorecard.gex.available is False
        # charm: unavailable (no charm column)
        assert scorecard.charm.available is False
        assert scorecard.darkpool.available is False
        assert scorecard.regime_badge is None

    def test_availability_flags_dict(self) -> None:
        scorecard = daily_forward_scorecard("2026-06-04")
        assert "flow" in scorecard.availability
        assert "gex" in scorecard.availability
        assert "charm" in scorecard.availability
        assert "darkpool" in scorecard.availability

    def test_gex_available_with_data(self) -> None:
        gex_df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[10.0, 15.0, 10.0],
            put_gex=[5.0, 5.0, 5.0],
        )
        scorecard = daily_forward_scorecard("2026-06-04", gex_df=gex_df, spot=5500.0)
        assert scorecard.gex.available is True
        assert scorecard.regime_badge == "DAMPENING"
        assert scorecard.availability["gex"] is True

    def test_flow_available_with_data(self) -> None:
        flow_df = _make_flow_df(n_rows=35)
        scorecard = daily_forward_scorecard("2026-06-04", flow_df=flow_df, spot=5500.0)
        assert scorecard.flow.available is True
        assert scorecard.availability["flow"] is True

    def test_darkpool_available_with_data(self) -> None:
        dp_df = _make_dp_df([540.0, 541.0], [100_000.0, 200_000.0])
        scorecard = daily_forward_scorecard("2026-06-04", dp_df=dp_df, spot=5500.0)
        assert scorecard.darkpool.available is True
        assert len(scorecard.darkpool.levels) >= 1

    def test_charm_unavailable_from_gex_table(self) -> None:
        # Even with gex data present, charm should be unavailable (not in schema)
        gex_df = _make_gex_df(
            strikes=[5500.0],
            call_gex=[10.0],
            put_gex=[5.0],
        )
        scorecard = daily_forward_scorecard("2026-06-04", gex_df=gex_df, spot=5500.0)
        assert scorecard.charm.available is False

    def test_charm_available_when_charm_df_supplied(self) -> None:
        charm_df = pd.DataFrame({"strike": [5500.0, 5505.0], "charm": [-0.01, -0.02]})
        scorecard = daily_forward_scorecard(
            "2026-06-04",
            charm_df=charm_df,
            spot=5500.0,
            current_et_hour=15,
            current_et_minute=0,
        )
        assert scorecard.charm.available is True
        assert scorecard.charm.in_charm_window is True

    def test_scorecard_is_frozen_dataclass(self) -> None:
        scorecard = daily_forward_scorecard("2026-06-04")
        with pytest.raises((AttributeError, TypeError)):
            scorecard.date = "mutated"  # type: ignore[misc]

    def test_honesty_banner_present(self) -> None:
        scorecard = daily_forward_scorecard("2026-06-04")
        assert "FORWARD-ONLY" in scorecard.honesty_banner
        assert "advisory" in scorecard.honesty_banner.lower()

    def test_regime_badge_propagated(self) -> None:
        gex_df = _make_gex_df(
            strikes=[5500.0],
            call_gex=[-50.0],
            put_gex=[0.0],
        )
        scorecard = daily_forward_scorecard("2026-06-04", gex_df=gex_df, spot=5500.0)
        assert scorecard.regime_badge == "AMPLIFYING"

    def test_max_pain_passed_to_darkpool(self) -> None:
        dp_df = _make_dp_df([540.0], [100_000.0])
        scorecard = daily_forward_scorecard(
            "2026-06-04",
            dp_df=dp_df,
            spot=5510.0,
            max_pain=5500.0,
        )
        assert scorecard.darkpool.max_pain == 5500.0
        assert scorecard.darkpool.max_pain_drift_pts == pytest.approx(10.0)

    def test_full_scorecard_all_available(self) -> None:
        """Integration: all features supplied, all availability flags True except charm."""
        gex_df = _make_gex_df(
            strikes=[5490.0, 5500.0, 5510.0],
            call_gex=[15.0, 20.0, 15.0],
            put_gex=[5.0, 5.0, 5.0],
        )
        flow_df = _make_flow_df(
            n_rows=35,
            side_signs=[1.0] * 35,
            is_0dte=[True] * 20 + [False] * 15,
            right=["C"] * 18 + ["P"] * 17,
        )
        dp_df = _make_dp_df([540.0, 541.0, 542.0], [200_000.0, 300_000.0, 150_000.0])
        scorecard = daily_forward_scorecard(
            "2026-06-04",
            gex_df=gex_df,
            flow_df=flow_df,
            dp_df=dp_df,
            spot=5500.0,
            current_et_hour=14,
            current_et_minute=45,
        )
        assert scorecard.availability["gex"] is True
        assert scorecard.availability["flow"] is True
        assert scorecard.availability["darkpool"] is True
        assert scorecard.availability["charm"] is False  # not in capture schema
        assert scorecard.regime_badge == "DAMPENING"
        assert scorecard.flow.divergence is not None
        assert len(scorecard.flow.windows) == 3
        assert scorecard.charm.in_charm_window is True


# ---------------------------------------------------------------------------
# greek_flow_from_uw — mock client tests (no live token)
# ---------------------------------------------------------------------------


class TestGreekFlowFromUwAdapter:
    """Tests the UW adapter using mock clients — no live token required."""

    def test_mock_client_fetch_returns_dataframe(self) -> None:
        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw

        class MockClient:
            def fetch(self, endpoint: str) -> dict:
                return {
                    "data": [
                        {
                            "timestamp": "2026-06-04T10:01:00Z",
                            "ask_volume": 500.0,
                            "bid_volume": 100.0,
                            "avg_delta": 0.4,
                            "total_size": 200.0,
                            "spot": 5500.0,
                            "is_zero_dte": True,
                        }
                    ]
                }

        result = greek_flow_from_uw("SPX", client=MockClient())
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 1
        assert result["side_sign"].iloc[0] == 1.0  # ask > bid → +1
        assert result["is_0dte"].iloc[0] == True  # noqa: E712 — numpy.bool_ is not `True` identity

    def test_mock_empty_response_returns_empty_df(self) -> None:
        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw

        class MockClient:
            def fetch(self, endpoint: str) -> dict:
                return {"data": []}

        result = greek_flow_from_uw("SPX", client=MockClient())
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
        assert "timestamp" in result.columns

    def test_mock_bid_dominant_gives_negative_sign(self) -> None:
        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw

        class MockClient:
            def fetch(self, endpoint: str) -> dict:
                return {
                    "data": [
                        {
                            "timestamp": "2026-06-04T10:01:00Z",
                            "ask_volume": 50.0,
                            "bid_volume": 500.0,
                            "avg_delta": 0.4,
                            "total_size": 100.0,
                            "spot": 5500.0,
                        }
                    ]
                }

        result = greek_flow_from_uw("SPX", client=MockClient())
        assert result["side_sign"].iloc[0] == -1.0

    def test_mock_balanced_gives_zero_sign(self) -> None:
        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw

        class MockClient:
            def fetch(self, endpoint: str) -> dict:
                return {
                    "data": [
                        {
                            "timestamp": "2026-06-04T10:01:00Z",
                            "ask_volume": 200.0,
                            "bid_volume": 200.0,
                            "avg_delta": 0.3,
                            "total_size": 50.0,
                            "spot": 5500.0,
                        }
                    ]
                }

        result = greek_flow_from_uw("SPX", client=MockClient())
        assert result["side_sign"].iloc[0] == 0.0

    def test_mock_normalised_columns_present(self) -> None:
        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw

        class MockClient:
            def fetch(self, endpoint: str) -> dict:
                return {
                    "data": [
                        {
                            "timestamp": "2026-06-04T10:01:00Z",
                            "ask_volume": 100.0,
                            "bid_volume": 50.0,
                            "avg_delta": 0.5,
                            "total_size": 20.0,
                            "spot": 5500.0,
                        }
                    ]
                }

        result = greek_flow_from_uw("SPX", client=MockClient())
        for col in ["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"]:
            assert col in result.columns, f"Missing column: {col}"

    def test_invalid_client_raises_type_error(self) -> None:
        from optionsr.sims.zero_dte_study.tier_f import greek_flow_from_uw

        with pytest.raises(TypeError, match="client must have"):
            greek_flow_from_uw("SPX", client=object())
