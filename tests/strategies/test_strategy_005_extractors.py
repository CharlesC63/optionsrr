"""Strategy 005 extractor tests (skeleton — green impl lands in commit 3)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

PRIMARY_FEATURES = (
    "vrp_adj",
    "ts_vrp_ratio",
    "ivRank1y",
    "gex_net_sign",
    "oscillator_state",
)

META_LABEL_FEATURES = (
    "ema_fib_stack__bull_aligned",
    "b3_ensemble__ensemble_score",
    "squeeze_on",
    "hi_lo_pro__stoch_full_14",
    "momentum_continuation__score",
    "quant_pivots__pivot_state",
    "ready_aim_fire__signal",
    "reversal_signals__score",
    "ten_x_bars__signal",
    "dlt25Iv30d",
)

UNIVERSE = ("SPY", "QQQ", "IWM")


def _synth_orats_summaries(dates: pd.DatetimeIndex, universe: tuple[str, ...]) -> pd.DataFrame:
    """Synthetic ORATS summaries panel with the bible-canonical schema.

    Returns one row per (trade_date, ticker) with the columns the extractor
    needs to compute vrp_adj, ts_vrp_ratio, and pass dlt25Iv30d through.
    """
    rng = np.random.default_rng(42)
    rows = []
    for d in dates:
        for t in universe:
            rows.append(
                {
                    "trade_date": d,
                    "ticker": t,
                    # Cores-side (snake_case per bible): ATM IVs in decimal.
                    "atm_iv_30d": float(rng.uniform(0.15, 0.25)),
                    "atm_iv_60d": float(rng.uniform(0.16, 0.24)),
                    # Summaries-side: iv_30d_smv snake_case (persisted), hv_30d snake_case.
                    "iv_30d_smv": float(rng.uniform(0.18, 0.28)),
                    "hv_30d": float(rng.uniform(0.12, 0.20)),
                    # Raw summaries camelCase preserved per bible (Patch-7).
                    "dlt25Iv30d": float(rng.uniform(0.20, 0.30)),
                    "dlt75Iv30d": float(rng.uniform(0.18, 0.28)),
                }
            )
    return pd.DataFrame(rows).set_index(["trade_date", "ticker"]).sort_index()


def _synth_orats_ivrank(dates: pd.DatetimeIndex, universe: tuple[str, ...]) -> pd.DataFrame:
    """Synthetic ORATS IV-rank panel (raw camelCase ivRank1y preserved)."""
    rng = np.random.default_rng(7)
    rows = []
    for d in dates:
        for t in universe:
            rows.append(
                {
                    "trade_date": d,
                    "ticker": t,
                    "ivRank1y": float(rng.uniform(0.25, 0.85)),
                }
            )
    return pd.DataFrame(rows).set_index(["trade_date", "ticker"]).sort_index()


def _synth_gex_panel(dates: pd.DatetimeIndex, universe: tuple[str, ...]) -> pd.DataFrame:
    """Synthetic dealer-GEX panel with a pre-computed gex_net_sign column."""
    rng = np.random.default_rng(11)
    rows = []
    for d in dates:
        for t in universe:
            rows.append(
                {
                    "trade_date": d,
                    "ticker": t,
                    "gex_net_sign": int(rng.choice([-1, 0, 1])),
                }
            )
    return pd.DataFrame(rows).set_index(["trade_date", "ticker"]).sort_index()


def _synth_l1_features(dates: pd.DatetimeIndex, universe: tuple[str, ...]) -> pd.DataFrame:
    """Synthetic L1 indicator panel containing the 9 meta-label L1 columns
    plus the oscillator_state primary-model gate."""
    rng = np.random.default_rng(99)
    rows = []
    for d in dates:
        for t in universe:
            rows.append(
                {
                    "trade_date": d,
                    "ticker": t,
                    "oscillator_state": int(rng.choice([-1, 0, 1])),
                    "ema_fib_stack__bull_aligned": bool(rng.choice([True, False])),
                    "b3_ensemble__ensemble_score": float(rng.uniform(0.0, 20.0)),
                    "squeeze_on": bool(rng.choice([True, False])),
                    "hi_lo_pro__stoch_full_14": float(rng.uniform(0.0, 100.0)),
                    "momentum_continuation__score": int(rng.choice([-1, 0, 1])),
                    "quant_pivots__pivot_state": int(rng.choice([-2, -1, 0, 1, 2])),
                    "ready_aim_fire__signal": int(rng.choice([-1, 0, 1])),
                    "reversal_signals__score": int(rng.choice([-1, 0, 1])),
                    "ten_x_bars__signal": int(rng.choice([-1, 0, 1])),
                }
            )
    return pd.DataFrame(rows).set_index(["trade_date", "ticker"]).sort_index()


@pytest.fixture
def synth_panels():
    dates = pd.bdate_range("2025-01-02", periods=30)
    return {
        "dates": dates,
        "orats_summaries": _synth_orats_summaries(dates, UNIVERSE),
        "orats_ivrank": _synth_orats_ivrank(dates, UNIVERSE),
        "gex_panel": _synth_gex_panel(dates, UNIVERSE),
        "l1_features_panel": _synth_l1_features(dates, UNIVERSE),
    }


def test_extractor_shape_and_index(synth_panels):
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    panel = build_feature_panel(
        synth_panels["dates"],
        universe=UNIVERSE,
        orats_summaries=synth_panels["orats_summaries"],
        orats_ivrank=synth_panels["orats_ivrank"],
        gex_panel=synth_panels["gex_panel"],
        l1_features_panel=synth_panels["l1_features_panel"],
    )

    assert isinstance(panel.index, pd.MultiIndex)
    assert tuple(panel.index.names) == ("trade_date", "ticker")
    assert len(panel) == 30 * 3  # 90 rows
    assert set(PRIMARY_FEATURES).issubset(panel.columns)
    assert set(META_LABEL_FEATURES).issubset(panel.columns)
    # 5 primary + 10 meta = 15 expected columns.
    assert len(set(panel.columns)) >= 15


def test_extractor_no_nan_on_primary(synth_panels):
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    panel = build_feature_panel(
        synth_panels["dates"],
        universe=UNIVERSE,
        orats_summaries=synth_panels["orats_summaries"],
        orats_ivrank=synth_panels["orats_ivrank"],
        gex_panel=synth_panels["gex_panel"],
        l1_features_panel=synth_panels["l1_features_panel"],
    )
    for col in PRIMARY_FEATURES:
        assert panel[col].notna().all(), f"primary feature {col!r} has NaNs"


def test_extractor_vrp_adj_hand_computed(synth_panels):
    """vrp_adj = iv_30d_smv / hv_30d (LOCK-019 ratio form, masked at hv<=0)."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    panel = build_feature_panel(
        synth_panels["dates"],
        universe=UNIVERSE,
        orats_summaries=synth_panels["orats_summaries"],
        orats_ivrank=synth_panels["orats_ivrank"],
        gex_panel=synth_panels["gex_panel"],
        l1_features_panel=synth_panels["l1_features_panel"],
    )
    summaries = synth_panels["orats_summaries"]
    for key in [(summaries.index[0]), (summaries.index[-1])]:
        expected = summaries.loc[key, "iv_30d_smv"] / summaries.loc[key, "hv_30d"]
        assert panel.loc[key, "vrp_adj"] == pytest.approx(expected, rel=1e-9)


def test_extractor_ts_vrp_ratio_hand_computed(synth_panels):
    """ts_vrp_ratio = atm_iv_30d / atm_iv_60d (LOCK-019)."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    panel = build_feature_panel(
        synth_panels["dates"],
        universe=UNIVERSE,
        orats_summaries=synth_panels["orats_summaries"],
        orats_ivrank=synth_panels["orats_ivrank"],
        gex_panel=synth_panels["gex_panel"],
        l1_features_panel=synth_panels["l1_features_panel"],
    )
    summaries = synth_panels["orats_summaries"]
    for key in [(summaries.index[5]), (summaries.index[20])]:
        expected = summaries.loc[key, "atm_iv_30d"] / summaries.loc[key, "atm_iv_60d"]
        assert panel.loc[key, "ts_vrp_ratio"] == pytest.approx(expected, rel=1e-9)


def test_extractor_preserves_bible_camelcase(synth_panels):
    """Raw ORATS summaries/ivrank columns keep camelCase (Patch-7 / bible)."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    panel = build_feature_panel(
        synth_panels["dates"],
        universe=UNIVERSE,
        orats_summaries=synth_panels["orats_summaries"],
        orats_ivrank=synth_panels["orats_ivrank"],
        gex_panel=synth_panels["gex_panel"],
        l1_features_panel=synth_panels["l1_features_panel"],
    )
    assert "ivRank1y" in panel.columns
    assert "dlt25Iv30d" in panel.columns
    # Snake-cased mistransforms must not have leaked in.
    assert "iv_rank_1y" not in panel.columns
    assert "dlt_25_iv_30d" not in panel.columns


def test_extractor_raises_when_gex_panel_missing(synth_panels):
    """gex_net_sign source not on main yet — PR-2 wiring."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    with pytest.raises(NotImplementedError, match=r"(?i)gex"):
        build_feature_panel(
            synth_panels["dates"],
            universe=UNIVERSE,
            orats_summaries=synth_panels["orats_summaries"],
            orats_ivrank=synth_panels["orats_ivrank"],
            gex_panel=None,
            l1_features_panel=synth_panels["l1_features_panel"],
        )


def test_extractor_raises_when_l1_panel_missing(synth_panels):
    """oscillator_state source not on main yet — PR-2 wiring."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    with pytest.raises(NotImplementedError, match=r"(?i)oscillator|l1"):
        build_feature_panel(
            synth_panels["dates"],
            universe=UNIVERSE,
            orats_summaries=synth_panels["orats_summaries"],
            orats_ivrank=synth_panels["orats_ivrank"],
            gex_panel=synth_panels["gex_panel"],
            l1_features_panel=None,
        )


@pytest.mark.xfail(
    reason="PR-2: wire gex_net_sign from S_GEX sleeve persistence path on main",
    strict=False,
)
def test_xfail_gex_net_sign_autoload_from_s_gex_persistence():
    """Once S_GEX persistence path lands, calling build_feature_panel
    WITHOUT a gex_panel arg should auto-load from disk."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    dates = pd.bdate_range("2025-01-02", periods=5)
    build_feature_panel(
        dates,
        universe=UNIVERSE,
        orats_summaries=_synth_orats_summaries(dates, UNIVERSE),
        orats_ivrank=_synth_orats_ivrank(dates, UNIVERSE),
        gex_panel=None,
        l1_features_panel=_synth_l1_features(dates, UNIVERSE),
    )


@pytest.mark.xfail(
    reason="PR-2: wire oscillator_state from L1 indicator state source",
    strict=False,
)
def test_xfail_oscillator_state_autoload_from_l1_indicator():
    """Once the L1 oscillator_state source is identified and persisted,
    auto-loading without an explicit l1_features_panel should work."""
    from optionsr.strategies.strategy_005_vrp_ic_index import build_feature_panel

    dates = pd.bdate_range("2025-01-02", periods=5)
    build_feature_panel(
        dates,
        universe=UNIVERSE,
        orats_summaries=_synth_orats_summaries(dates, UNIVERSE),
        orats_ivrank=_synth_orats_ivrank(dates, UNIVERSE),
        gex_panel=_synth_gex_panel(dates, UNIVERSE),
        l1_features_panel=None,
    )
