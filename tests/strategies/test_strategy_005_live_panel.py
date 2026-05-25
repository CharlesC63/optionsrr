"""Tests for the Strategy 005 live feature-panel adapter.

The adapter's only real side-effect is calling
``optionsr.strategies.strategy_005_vrp_ic_index.orats_loader.load_orats_panel``;
we monkeypatch that to return a synthetic raw panel so these tests
exercise the wiring (stubs for gex / l1 + extractor join) without
hitting the network.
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


def test_build_live_feature_panel_returns_15_columns(monkeypatch) -> None:
    dates = pd.bdate_range("2025-12-01", "2025-12-05")

    def fake_loader(tickers, start, end, *, cache_dir=None):
        return _fake_raw_panel(tickers, dates)

    monkeypatch.setattr(live_panel, "load_orats_panel", fake_loader)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    assert isinstance(panel.index, pd.MultiIndex)
    expected_cols = list(PRIMARY_FEATURE_NAMES) + list(META_LABEL_FEATURE_NAMES)
    assert list(panel.columns) == expected_cols


def test_build_live_feature_panel_gex_stub_is_plus_one(monkeypatch) -> None:
    dates = pd.bdate_range("2025-12-01", "2025-12-05")

    def fake_loader(tickers, start, end, *, cache_dir=None):
        return _fake_raw_panel(tickers, dates)

    monkeypatch.setattr(live_panel, "load_orats_panel", fake_loader)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    # Stub contract: every gex_net_sign cell is +1.
    assert (panel["gex_net_sign"] == 1).all()
    # Stub contract: every oscillator_state cell is the NEUTRAL value (0).
    assert (panel["oscillator_state"] == 0).all()
    # Stub contract: meta-label L1 features are all zero (dlt25Iv30d is real).
    for col in META_LABEL_FEATURE_NAMES:
        if col == "dlt25Iv30d":
            continue
        assert (panel[col] == 0.0).all(), f"{col} should be stub-zero"


def test_build_live_feature_panel_propagates_real_orats(monkeypatch) -> None:
    """Real ORATS columns (dlt25Iv30d, ivRank1y, ts_vrp_ratio) survive the join."""
    dates = pd.bdate_range("2025-12-01", "2025-12-05")

    def fake_loader(tickers, start, end, *, cache_dir=None):
        return _fake_raw_panel(tickers, dates)

    monkeypatch.setattr(live_panel, "load_orats_panel", fake_loader)

    panel = build_live_feature_panel(
        TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
    )
    # dlt25Iv30d is sourced from ORATS cores -> non-trivial values.
    assert panel["dlt25Iv30d"].notna().all()
    assert (panel["dlt25Iv30d"] > 0).all()
    # ivRank1y is sourced from cores.
    assert panel["ivRank1y"].notna().all()
    # ts_vrp_ratio is computed from real atmIvM1/atmIvM2.
    assert panel["ts_vrp_ratio"].notna().all()


def test_build_live_feature_panel_empty_orats_raises(monkeypatch) -> None:
    monkeypatch.setattr(live_panel, "load_orats_panel", lambda *a, **kw: pd.DataFrame())
    with pytest.raises(RuntimeError, match="empty panel"):
        build_live_feature_panel(
            TRAINING_UNIVERSE_3, start=dt.date(2025, 12, 1), end=dt.date(2025, 12, 5)
        )


def test_pilot_universe_constants_are_locked() -> None:
    """Regression guard against silent UNIVERSE_LOCK drift."""
    assert len(PILOT_UNIVERSE_23) == 23
    assert TRAINING_UNIVERSE_3 == ("SPY", "QQQ", "IWM")
    # Training universe is a subset of pilot universe.
    assert all(t in PILOT_UNIVERSE_23 for t in TRAINING_UNIVERSE_3)
