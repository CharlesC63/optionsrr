"""Iron-condor → TrainingMatrix wire (diagnostic 3 of 4).

Given a feature panel, the primary-rule trigger Series, and the
per-event PnL frame from :func:`simulate_iron_condor_pnl`, returns a
:class:`TrainingMatrix` with **tercile** labels in ``{-1, 0, +1}``
suitable for the locked ``SFlowMetaModel`` (XGBoost
``multi:softprob`` + ``num_class=3`` per PR-M §13.2). Skipped events
are dropped from both X and y; no flat-path injection.

Why terciles, not binary?
-------------------------

The S_FLOW meta-labeler config is locked at 3-class (PR-M.md §13.2);
binary labels would break ``SFlowMetaModel`` initialization. Terciles
preserve the 3-class shape while encoding three meaningful outcomes —
worst-loss / mid / best-win — without the flat-path injection
artifact that drove PR #89's DSR/Sharpe to non-credible values.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from optionsr.pipeline.models import StitchReport, TrainingMatrix
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
)

__all__ = ["build_training_matrix_from_iron_condor"]

LOGGER = logging.getLogger("strategy_005.iron_condor_label")


def _tercile_labels(pnl: pd.Series) -> pd.Series:
    """Map continuous net_pnl → {-1, 0, +1} terciles.

    Robust to ties via ``qcut(..., duplicates='drop')`` then post-map.
    """
    if pnl.empty:
        return pd.Series([], dtype=np.int64)
    # Three roughly-equal bins by rank; map bin 0 → -1, 1 → 0, 2 → +1.
    try:
        bins = pd.qcut(pnl.rank(method="first"), q=3, labels=[-1, 0, 1])
        return bins.astype(np.int64)
    except ValueError:  # too few unique events; fall back to sign-based
        LOGGER.warning("tercile qcut failed; falling back to sign labels")
        return np.sign(pnl).astype(np.int64).replace(0, 1)


def build_training_matrix_from_iron_condor(
    panel: pd.DataFrame,
    trigger: pd.Series,
    pnl_df: pd.DataFrame,
    *,
    meta_features=META_LABEL_FEATURE_NAMES,
) -> TrainingMatrix:
    """Construct a TrainingMatrix from iron-condor per-event PnL.

    Args:
        panel: ``(trade_date, ticker)``-MultiIndexed feature panel.
        trigger: bool Series aligned to ``panel.index``; True = primary
            rule fires.
        pnl_df: Output of
            :func:`simulate_iron_condor_pnl`'s ``pnl_df`` — one row per
            priced event with at minimum ``ticker``, ``trade_date``,
            ``net_pnl``, ``expiry`` columns.
        meta_features: Feature columns to use as X. Defaults to the
            card's 10 meta_label_features (matches the straddle-proxy
            path's contract).

    Returns:
        TrainingMatrix with:
            * ``X`` — priced rows × meta_features (NaN-dropped).
            * ``y`` — tercile labels in ``{-1, 0, +1}``.
            * ``w`` — sample weights = ``|net_pnl|`` normalised to mean
              1.0 (AFML §4.4 magnitude-of-return weighting; iron-condor
              events are mutually exclusive so the uniqueness multiplier
              is trivially 1).
            * ``events`` — ticker, as_of, t1 (expiry), meta_ret
              (net_pnl), barrier ("iron_condor").
            * ``report`` — StitchReport with n_features_pre_join,
              n_labels_pre_join, n_inner_join_rows, n_after_nan_drop.
    """
    feature_cols = list(meta_features)
    if not feature_cols:
        raise ValueError("meta_features is empty; nothing to train on")

    n_features_pre = int(panel[feature_cols].notna().all(axis=1).sum())

    triggered_idx = panel.index[trigger.astype(bool)]
    triggered = panel.loc[triggered_idx, feature_cols]
    n_labels_pre = len(triggered)

    # Inner-join the priced PnL to triggered events.
    if pnl_df.empty:
        raise ValueError("iron-condor pnl_df is empty; no events to train on")

    pnl_idx = pd.MultiIndex.from_arrays(
        [
            pd.to_datetime(pnl_df["trade_date"]).values,
            pnl_df["ticker"].astype(str).str.upper().values,
        ],
        names=["trade_date", "ticker"],
    )
    pnl_aligned = pd.Series(pnl_df["net_pnl"].astype(float).values, index=pnl_idx, name="net_pnl")
    expiry_aligned = pd.Series(
        pd.to_datetime(pnl_df["expiry"]).values, index=pnl_idx, name="expiry"
    )

    joined = triggered.join(pnl_aligned, how="inner").join(expiry_aligned, how="inner")
    joined = joined.dropna(subset=feature_cols, how="any")
    n_inner = len(joined)
    if n_inner == 0:
        raise ValueError(
            "after joining iron-condor PnL with triggered + NaN-drop, " "zero events remain"
        )

    y = _tercile_labels(joined["net_pnl"]).rename("y")

    # Sample weights = |net_pnl| normalised so mean ~ 1.
    raw_w = joined["net_pnl"].abs()
    w = (raw_w / max(raw_w.mean(), 1e-9)).astype(np.float64).rename("weight")

    x = joined[feature_cols].copy().reset_index(drop=True)
    y_reset = y.reset_index(drop=True).astype(np.int64)
    w_reset = w.reset_index(drop=True)

    levels = joined.index
    trade_dates = pd.to_datetime(levels.get_level_values("trade_date"))
    tickers = levels.get_level_values("ticker").astype(str).str.upper()
    as_of_utc = (
        trade_dates.tz_localize("UTC") if trade_dates.tz is None else trade_dates.tz_convert("UTC")
    )
    t1_utc = pd.to_datetime(joined["expiry"]).dt.tz_localize("UTC")
    events = pd.DataFrame(
        {
            "ticker": tickers.to_numpy(),
            "as_of": as_of_utc,
            "t1": t1_utc.to_numpy(),
            "meta_ret": joined["net_pnl"].astype(float).to_numpy(),
            "barrier": np.full(len(joined), "iron_condor"),
        }
    ).reset_index(drop=True)

    report = StitchReport(
        n_features_pre_join=n_features_pre,
        n_labels_pre_join=n_labels_pre,
        n_inner_join_rows=n_inner,
        n_after_nan_drop=n_inner,
    )

    LOGGER.info(
        "iron-condor TrainingMatrix: X=%s y_unique=%s w_mean=%.4f "
        "(n_triggered=%d, n_priced=%d, n_used=%d)",
        x.shape,
        sorted(y_reset.unique().tolist()),
        float(w_reset.mean()),
        n_labels_pre,
        len(pnl_df),
        n_inner,
    )
    return TrainingMatrix(X=x, y=y_reset, w=w_reset, events=events, report=report)
