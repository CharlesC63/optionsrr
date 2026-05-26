"""Tests for the Strategy 005 live feature-panel adapter.

The adapter pulls from two external sources — ORATS for IV/skew and
Massive for daily OHLCV (the L1-indicator input). Both are
monkeypatched here so these tests exercise the wiring (extractor join,
real-vs-stub split, NaN propagation) without touching the network.
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.strategies.strategy_005_vrp_ic_index import live_panel
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
    PRIMARY_FEATURE_NAMES,
)
from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
    PILOT_UNIVERSE_23,
    TRAINING_UNIVERSE_3,
)


def _fake_raw_panel(tickers, dates) -> pd.DataFrame:
    """Construct a raw panel as the loader would return it."""
    idx = pd.MultiIndex.from_product(
        [pd.to_datetime(dates).normalize(), tuple(tickers)],
        names=["trade_date", "ticker"],
    )
    n = len(idx)
    rng = np.random.default_rng(7)
    return pd.DataFrame(
        {
            "atmIvM1": rng.uniform(0.12, 0.20, n),
            "atmIvM2": rng.uniform(0.12, 0.18, n),
            "iv30d_summ": rng.uniform(0.11, 0.17, n),
            "rVol30": rng.uniform(0.09, 0.15, n),
            "dlt25Iv30d": rng.uniform(0.08, 0.14, n),
            "ivPctile1y": rng.uniform(0.20, 0.70, n),
        },
        index=idx,
    )


def _fake_ohlcv(tickers, *, end: str = "2025-12-05", bars: int = 600) -> pd.DataFrame:
    """Synthetic OHLCV ending ``end`` with enough warmup for indicators."""
    dates = pd.bdate_range(end=end, periods=bars).normalize()
    pieces = []
    for seed, ticker in enumerate(tickers):
        r = np.random.default_rng(seed * 31 + 1)
        p = 100.0 + np.cumsum(r.normal(0.0, 1.0, len(dates)))
        df = pd.DataFrame(
            {
                "open": p,
                "high": p + np.abs(r.normal(0, 0.5, len(dates))),
                "low": p - np.abs(r.normal(0, 0.5, len(dates))),
                "close": p + r.normal(0, 0.3, len(dates)),
                "volume": r.integers(1_000_000, 5_000_000, len(dates)).astype("int64"),
                "vwap": p,
                "n_trades": 1000,
            },
            index=dates,
        )
        df["ticker"] = ticker
        df = df.set_index("ticker", append=True)
        df.index.names = ["trade_date", "ticker"]
        pieces.append(df)
    return pd.concat(pieces).sort_index()


def _patch_loaders(monkeypatch, dates) -> None:
    """Wire both ORATS + Massive monkeypatches at the live_panel import site."""

    def fake_orats(tickers, start, end, *, cache_dir=None):
        return _fake_raw_panel(tickers, dates)

    def fake_massive(tickers, *, start, end, **kwargs):
        return _fake_ohlcv(tickers)

    monkeypatch.setattr(live_panel, "load_orats_panel", fake_orats)
    monkeypatch.setattr(live_panel, "load_massive_panel", fake_massive)


def test_build_live_feature_panel_returns_15_columns(monkeypatch) -> None:
    dates = pd.bdate_range("2025-12-01", "2025-12-05")
    _patch_loaders(monkeypatch, dates)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    assert isinstance(panel.index, pd.MultiIndex)
    expected_cols = list(PRIMARY_FEATURE_NAMES) + list(META_LABEL_FEATURE_NAMES)
    assert list(panel.columns) == expected_cols


def test_build_live_feature_panel_stubs_still_stubbed(monkeypatch) -> None:
    """gex_net_sign + oscillator_state remain deterministic stubs."""
    dates = pd.bdate_range("2025-12-01", "2025-12-05")
    _patch_loaders(monkeypatch, dates)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    assert (panel["gex_net_sign"] == 1).all()
    assert (panel["oscillator_state"] == 0).all()


def test_build_live_feature_panel_l1_features_are_real(monkeypatch) -> None:
    """Post-wire: the 9 L1 meta features must have non-zero variance.

    Pre-wire (stub-zero) baseline had every L1 meta feature ≡ 0.0 across
    every (date, ticker). This test asserts at least one of the L1
    features has non-zero variance, proving the indicator path fires.
    """
    dates = pd.bdate_range("2025-12-01", "2025-12-05")
    _patch_loaders(monkeypatch, dates)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    l1_meta_cols = [c for c in META_LABEL_FEATURE_NAMES if c != "dlt25Iv30d"]
    nontrivial = [c for c in l1_meta_cols if panel[c].dropna().nunique() > 1]
    assert nontrivial, (
        f"All L1 meta columns appear stub-flat post-wire; expected ≥1 with "
        f"variance. Got per-column nunique: "
        f"{ {c: panel[c].dropna().nunique() for c in l1_meta_cols} }"
    )


def test_build_live_feature_panel_propagates_real_orats(monkeypatch) -> None:
    """Real ORATS columns (dlt25Iv30d, ivRank1y, ts_vrp_ratio) survive the join."""
    dates = pd.bdate_range("2025-12-01", "2025-12-05")
    _patch_loaders(monkeypatch, dates)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    assert panel["dlt25Iv30d"].notna().all()
    assert (panel["dlt25Iv30d"] > 0).all()
    assert panel["ivRank1y"].notna().all()
    assert panel["ts_vrp_ratio"].notna().all()


def test_build_live_feature_panel_empty_orats_raises(monkeypatch) -> None:
    monkeypatch.setattr(live_panel, "load_orats_panel", lambda *a, **kw: pd.DataFrame())
    monkeypatch.setattr(
        live_panel, "load_massive_panel", lambda *a, **kw: _fake_ohlcv(TRAINING_UNIVERSE_3)
    )
    with pytest.raises(RuntimeError, match="empty panel"):
        build_live_feature_panel(
            TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
        )


def test_pilot_universe_constants_are_locked() -> None:
    """Regression guard against silent UNIVERSE_LOCK drift."""
    assert len(PILOT_UNIVERSE_23) == 23
    assert TRAINING_UNIVERSE_3 == ("SPY", "QQQ", "IWM")
    assert all(t in PILOT_UNIVERSE_23 for t in TRAINING_UNIVERSE_3)


def test_stub_legacy_function_kept_for_backcompat() -> None:
    """The pre-wire stub remains importable under its *_legacy alias."""
    idx = pd.MultiIndex.from_product(
        [pd.to_datetime(["2025-12-01"]), ("SPY",)], names=["trade_date", "ticker"]
    )
    legacy = live_panel._stub_l1_features_panel_legacy(idx)
    assert (legacy["oscillator_state"] == 0).all()
    l1_meta_cols = [c for c in META_LABEL_FEATURE_NAMES if c != "dlt25Iv30d"]
    for c in l1_meta_cols:
        assert (legacy[c] == 0.0).all()
