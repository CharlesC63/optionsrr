"""Strategy 005 feature-panel extractor (scaffold; impl in commit 3)."""

from __future__ import annotations

import pandas as pd


def build_feature_panel(
    trade_dates: pd.DatetimeIndex,
    universe: tuple[str, ...] = ("SPY", "QQQ", "IWM"),
    *,
    orats_summaries: pd.DataFrame | None = None,
    orats_ivrank: pd.DataFrame | None = None,
    gex_panel: pd.DataFrame | None = None,
    l1_features_panel: pd.DataFrame | None = None,
) -> pd.DataFrame:
    raise NotImplementedError("build_feature_panel scaffolded; impl in commit 3")
