"""Tests for ``strategy_005_vrp_ic_index.l1_features``.

Determinism + contract tests. Each indicator's full behavior is
exercised in its own ``tests/indicators/test_<name>.py`` suite; here we
only check the panel-builder wiring (column set, index alignment,
warmup NaN, missing-ticker handling, stub for oscillator_state).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
    L1_FEATURE_COLUMNS,
    build_l1_features_panel,
)


def _synth_ohlcv(tickers, *, bars: int = 600, end: str = "2025-12-05") -> pd.DataFrame:
    dates = pd.bdate_range(end=end, periods=bars).normalize()
    pieces = []
    for seed, t in enumerate(tickers):
        r = np.random.default_rng(seed * 17 + 3)
        p = 100.0 + np.cumsum(r.normal(0.05, 1.0, len(dates)))
        df = pd.DataFrame(
            {
                "open": p,
                "high": p + np.abs(r.normal(0, 0.5, len(dates))),
                "low": p - np.abs(r.normal(0, 0.5, len(dates))),
                "close": p + r.normal(0, 0.3, len(dates)),
                "volume": r.integers(1_000_000, 5_000_000, len(dates)).astype("int64"),
            },
            index=dates,
        )
        df["ticker"] = t
        df = df.set_index("ticker", append=True)
        df.index.names = ["trade_date", "ticker"]
        pieces.append(df)
    return pd.concat(pieces).sort_index()


def test_returns_oscillator_state_plus_9_l1_columns() -> None:
    tickers = ("SPY", "QQQ")
    ohlcv = _synth_ohlcv(tickers)
    last_5 = ohlcv.index.get_level_values("trade_date").unique()[-5:]
    idx = pd.MultiIndex.from_product([last_5, tickers], names=["trade_date", "ticker"])

    out = build_l1_features_panel(idx, ohlcv=ohlcv)

    assert set(L1_FEATURE_COLUMNS).issubset(out.columns)
    assert "oscillator_state" in out.columns
    assert (out["oscillator_state"] == 0).all()
    assert list(out.index) == list(idx)


def test_post_warmup_features_have_variance() -> None:
    """At least some L1 features should be non-constant on a 600-bar window."""
    tickers = ("SPY", "QQQ", "IWM")
    ohlcv = _synth_ohlcv(tickers)
    last_20 = ohlcv.index.get_level_values("trade_date").unique()[-20:]
    idx = pd.MultiIndex.from_product([last_20, tickers], names=["trade_date", "ticker"])

    out = build_l1_features_panel(idx, ohlcv=ohlcv)
    nontrivial = [c for c in L1_FEATURE_COLUMNS if out[c].dropna().nunique() > 1]
    assert len(nontrivial) >= 4, (
        f"Expected ≥4 L1 features with variance; got {nontrivial}. "
        f"Per-column nunique: {dict((c, out[c].dropna().nunique()) for c in L1_FEATURE_COLUMNS)}"
    )


def test_warmup_rows_are_nan() -> None:
    """Rows inside the indicator warmup window should surface NaN, not 0."""
    tickers = ("SPY",)
    ohlcv = _synth_ohlcv(tickers, bars=300, end="2024-06-30")
    first_5 = ohlcv.index.get_level_values("trade_date").unique()[:5]
    idx = pd.MultiIndex.from_product([first_5, tickers], names=["trade_date", "ticker"])

    out = build_l1_features_panel(idx, ohlcv=ohlcv)
    # hi_lo_pro's 14/28-period stochastic guarantees NaN in the first bars
    # before its rolling windows are populated.
    assert (
        out["hi_lo_pro__stoch_full_14"].isna().any()
    ), "hi_lo_pro should have ≥1 NaN inside warmup"


def test_missing_ticker_in_ohlcv_yields_nan_block() -> None:
    """A ticker absent from OHLCV produces all-NaN cells, not a raise."""
    ohlcv = _synth_ohlcv(["SPY"])
    last_3 = ohlcv.index.get_level_values("trade_date").unique()[-3:]
    idx = pd.MultiIndex.from_product([last_3, ["SPY", "ZZZ"]], names=["trade_date", "ticker"])

    out = build_l1_features_panel(idx, ohlcv=ohlcv)
    zzz = out.xs("ZZZ", level="ticker")
    for c in L1_FEATURE_COLUMNS:
        assert zzz[c].isna().all(), f"{c} should be NaN for the missing ticker"
    # SPY rows still computed.
    spy = out.xs("SPY", level="ticker")
    assert spy[L1_FEATURE_COLUMNS[0]].notna().any()


def test_rejects_wrong_index_shape() -> None:
    ohlcv = _synth_ohlcv(["SPY"])
    bad_idx = pd.Index(["a", "b"])
    with pytest.raises(ValueError, match="MultiIndex"):
        build_l1_features_panel(bad_idx, ohlcv=ohlcv)  # type: ignore[arg-type]


def test_rejects_missing_ohlcv_columns() -> None:
    ohlcv = _synth_ohlcv(["SPY"]).drop(columns=["volume"])
    idx = pd.MultiIndex.from_product(
        [pd.to_datetime(["2025-12-01"]), ["SPY"]], names=["trade_date", "ticker"]
    )
    with pytest.raises(ValueError, match="OHLCV"):
        build_l1_features_panel(idx, ohlcv=ohlcv)


def test_rejects_wrong_ohlcv_index() -> None:
    ohlcv = _synth_ohlcv(["SPY"]).reset_index()
    idx = pd.MultiIndex.from_product(
        [pd.to_datetime(["2025-12-01"]), ["SPY"]], names=["trade_date", "ticker"]
    )
    with pytest.raises(ValueError, match="MultiIndex"):
        build_l1_features_panel(idx, ohlcv=ohlcv)


def test_deterministic_given_seeded_ohlcv() -> None:
    tickers = ("SPY",)
    ohlcv = _synth_ohlcv(tickers)
    last_5 = ohlcv.index.get_level_values("trade_date").unique()[-5:]
    idx = pd.MultiIndex.from_product([last_5, tickers], names=["trade_date", "ticker"])
    a = build_l1_features_panel(idx, ohlcv=ohlcv)
    b = build_l1_features_panel(idx, ohlcv=ohlcv)
    pd.testing.assert_frame_equal(a, b)
