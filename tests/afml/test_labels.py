"""Tests for :mod:`optionsr.lib.afml.labels`."""

from __future__ import annotations

import pandas as pd
import pytest

from optionsr.lib.afml.labels import filtered_triple_barrier, triple_barrier_labels


def _events_from_close(close: list[float]) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=len(close), freq="D")
    return pd.DataFrame({"close": close}, index=idx)


class TestTripleBarrier:
    def test_upper_barrier_hit_yields_label_plus_one(self) -> None:
        # Monotonic upward path: every event should hit pt.
        close = [100.0 * (1.05**i) for i in range(40)]
        events = _events_from_close(close)
        # supply a constant vol so barriers are deterministic
        vol = pd.Series([0.01] * 40, index=events.index)
        out = triple_barrier_labels(events, pt=1.25, sl=1.0, vert=20, vol=vol)
        assert out.shape == (40, 4)
        # All non-terminal events should hit pt (label = +1, barrier = 'pt').
        early = out.iloc[:20]
        assert (early["label"] == 1).all()
        assert (early["barrier"] == "pt").all()

    def test_lower_barrier_hit_yields_label_minus_one(self) -> None:
        close = [100.0 * (0.95**i) for i in range(40)]
        events = _events_from_close(close)
        vol = pd.Series([0.01] * 40, index=events.index)
        out = triple_barrier_labels(events, pt=1.25, sl=1.0, vert=20, vol=vol)
        early = out.iloc[:20]
        assert (early["label"] == -1).all()
        assert (early["barrier"] == "sl").all()

    def test_vertical_barrier_on_flat_path(self) -> None:
        close = [100.0] * 40
        events = _events_from_close(close)
        vol = pd.Series([0.10] * 40, index=events.index)  # wide barriers
        out = triple_barrier_labels(events, pt=2.0, sl=2.0, vert=5, vol=vol)
        early = out.iloc[:30]
        assert (early["barrier"] == "vert").all()
        assert (early["label"] == 0).all()
        assert (early["ret"] == 0.0).all()

    def test_side_inverts_label(self) -> None:
        close = [100.0 * (1.05**i) for i in range(30)]
        events = _events_from_close(close)
        events["side"] = -1
        vol = pd.Series([0.01] * 30, index=events.index)
        out = triple_barrier_labels(events, pt=1.25, sl=1.0, vert=10, vol=vol)
        # Short side on an uptrend => stop-loss touched first.
        early = out.iloc[:15]
        assert (early["barrier"] == "sl").all()
        assert (early["label"] == -1).all()

    def test_invalid_params_raise(self) -> None:
        events = _events_from_close([100.0, 101.0])
        with pytest.raises(ValueError, match="non-negative"):
            triple_barrier_labels(events, pt=-1.0)
        with pytest.raises(ValueError, match="vert"):
            triple_barrier_labels(events, vert=0)

    def test_missing_close_raises(self) -> None:
        events = pd.DataFrame({"foo": [1.0]})
        with pytest.raises(ValueError, match="'close'"):
            triple_barrier_labels(events)

    def test_non_monotonic_index_raises(self) -> None:
        events = pd.DataFrame(
            {"close": [100.0, 101.0]},
            index=pd.DatetimeIndex(["2026-01-02", "2026-01-01"]),
        )
        with pytest.raises(ValueError, match="monotonic"):
            triple_barrier_labels(events)


class TestMetaLabel:
    def test_correct_primary_yields_one(self) -> None:
        idx = pd.date_range("2026-01-01", periods=4, freq="D")
        events = pd.DataFrame(
            {
                "label": [1, -1, 1, -1],
                "ret": [0.02, -0.02, 0.02, -0.02],
                "barrier": ["pt", "sl", "pt", "sl"],
                "t_exit": [1, 1, 1, 1],
            },
            index=idx,
        )
        signal = pd.Series([1, -1, -1, 1], index=idx)
        out = filtered_triple_barrier(events, signal)
        assert out["meta_label"].tolist() == [1, 1, 0, 0]
        assert out["signal"].tolist() == [1, -1, -1, 1]

    def test_zero_label_is_pass(self) -> None:
        idx = pd.date_range("2026-01-01", periods=2, freq="D")
        events = pd.DataFrame(
            {"label": [0, 1], "ret": [0.0, 0.01], "barrier": ["vert", "pt"], "t_exit": [-1, 1]},
            index=idx,
        )
        signal = pd.Series([1, 1], index=idx)
        out = filtered_triple_barrier(events, signal)
        assert out["meta_label"].tolist() == [0, 1]

    def test_misaligned_signal_raises(self) -> None:
        idx = pd.date_range("2026-01-01", periods=2, freq="D")
        events = pd.DataFrame(
            {"label": [1, -1], "ret": [0.0, 0.0], "barrier": ["pt", "sl"], "t_exit": [1, 1]},
            index=idx,
        )
        signal = pd.Series([1], index=idx[:1])
        with pytest.raises(ValueError, match="index must cover"):
            filtered_triple_barrier(events, signal)

    def test_invalid_signal_values_raise(self) -> None:
        idx = pd.date_range("2026-01-01", periods=2, freq="D")
        events = pd.DataFrame(
            {"label": [1, -1], "ret": [0.0, 0.0], "barrier": ["pt", "sl"], "t_exit": [1, 1]},
            index=idx,
        )
        signal = pd.Series([0, 2], index=idx)
        with pytest.raises(ValueError, match=r"\{-1, \+1\}"):
            filtered_triple_barrier(events, signal)
