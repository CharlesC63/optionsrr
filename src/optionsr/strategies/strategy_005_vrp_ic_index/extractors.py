"""Strategy 005 feature-panel extractor.

Materializes the (5 primary + 10 meta) feature panel the card declares in
``feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml``. This is
PR-1 of the build campaign — no model training, no CPCV, no LOCK-018 gate
evaluation here (those land in PR-2).

Schema rules (Patch-7 / LOCK-ORATS-AUDIT bible):

* Raw ORATS summaries/ivrank columns keep camelCase:
  ``dlt25Iv30d``, ``dlt75Iv30d``, ``ivRank1y``.
* Derived/computed columns are snake_case:
  ``vrp_adj``, ``ts_vrp_ratio``, ``iv_30d_smv``, ``hv_30d``,
  ``atm_iv_30d``, ``atm_iv_60d``.

The TS-VRP family (``vrp_adj``, ``ts_vrp_ratio``) is computed via
:class:`optionsr.indicators.ts_vrp.TSVRPIndicator` — the locked LOCK-019
contract — so the formula is not inlined here. The indicator publishes
``ts_vrp_ratio`` directly; the bare ``vrp_adj`` ratio reuses the same
divide-by-zero masking via the indicator's ``_compute_ts_vrp_ratio`` static
helper (the formula shape ``num / where(denom > 0, denom, NaN)`` is the
indicator's contract — we do not re-derive it).
"""

from __future__ import annotations

import pandas as pd

from optionsr.indicators.ts_vrp import TSVRPIndicator

PRIMARY_FEATURE_NAMES: tuple[str, ...] = (
    "vrp_adj",
    "ts_vrp_ratio",
    "ivRank1y",
    "gex_net_sign",
    "oscillator_state",
)

META_LABEL_FEATURE_NAMES: tuple[str, ...] = (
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


def _require_multiindex(df: pd.DataFrame, name: str) -> None:
    if not isinstance(df.index, pd.MultiIndex) or tuple(df.index.names) != (
        "trade_date",
        "ticker",
    ):
        raise ValueError(
            f"{name} must be indexed by MultiIndex (trade_date, ticker); "
            f"got names={df.index.names!r}"
        )


def _compute_ts_vrp_features(orats_summaries: pd.DataFrame) -> pd.DataFrame:
    """Compute ``vrp_adj`` and ``ts_vrp_ratio`` per ticker via TSVRPIndicator.

    The card pins:
        vrp_adj      = iv_30d_smv / hv_30d        (LOCK-019 ratio form)
        ts_vrp_ratio = atm_iv_30d / atm_iv_60d    (LOCK-019)

    Both reuse the LOCK-019 indicator's ``_compute_ts_vrp_ratio`` static
    helper (numerator / where(denom > 0, denom, NaN)) — we never inline the
    formula in this module.
    """
    required = {"atm_iv_30d", "atm_iv_60d", "iv_30d_smv", "hv_30d"}
    missing = required - set(orats_summaries.columns)
    if missing:
        raise KeyError(f"orats_summaries missing columns for TS-VRP: {sorted(missing)}")

    pieces: list[pd.DataFrame] = []
    for ticker, sub in orats_summaries.groupby(level="ticker"):
        sub_dt = sub.reset_index(level="ticker", drop=True).sort_index()
        ts_vrp_ratio = TSVRPIndicator._compute_ts_vrp_ratio(
            sub_dt["atm_iv_30d"], sub_dt["atm_iv_60d"]
        )
        vrp_adj = TSVRPIndicator._compute_ts_vrp_ratio(
            sub_dt["iv_30d_smv"], sub_dt["hv_30d"]
        ).rename("vrp_adj")
        piece = pd.concat([vrp_adj, ts_vrp_ratio.rename("ts_vrp_ratio")], axis=1)
        piece["ticker"] = ticker
        piece = piece.set_index("ticker", append=True)
        piece.index.names = ["trade_date", "ticker"]
        pieces.append(piece)
    return pd.concat(pieces).sort_index()


def build_feature_panel(
    trade_dates: pd.DatetimeIndex,
    universe: tuple[str, ...] = ("SPY", "QQQ", "IWM"),
    *,
    orats_summaries: pd.DataFrame | None = None,
    orats_ivrank: pd.DataFrame | None = None,
    gex_panel: pd.DataFrame | None = None,
    l1_features_panel: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Build the Strategy 005 feature panel.

    Returns a DataFrame with MultiIndex ``(trade_date, ticker)`` and 15
    columns: the 5 primary-model features and 10 meta-label features named
    in :data:`PRIMARY_FEATURE_NAMES` / :data:`META_LABEL_FEATURE_NAMES`.

    Inputs default to ``None`` for testability. In production, callers
    supply pre-computed panels loaded from the ORATS sleeves, the S_GEX
    sleeve, and the L1 indicator outputs. When a required source is missing
    we raise :class:`NotImplementedError` — those wires land in PR-2.
    """
    if orats_summaries is None or orats_ivrank is None:
        raise ValueError(
            "build_feature_panel requires orats_summaries and orats_ivrank "
            "(ORATS sleeve auto-load is PR-2 wiring)."
        )
    if gex_panel is None:
        raise NotImplementedError(
            "build_feature_panel: gex_net_sign source is not yet wired "
            "from the S_GEX sleeve persistence path. Pass an explicit "
            "gex_panel for now; auto-load lands in PR-2 (TODO PR-005-build-2)."
        )
    if l1_features_panel is None:
        raise NotImplementedError(
            "build_feature_panel: oscillator_state / L1 meta-label sources "
            "are not yet wired from the indicator persistence path. Pass an "
            "explicit l1_features_panel for now; auto-load lands in PR-2 "
            "(TODO PR-005-build-2)."
        )

    _require_multiindex(orats_summaries, "orats_summaries")
    _require_multiindex(orats_ivrank, "orats_ivrank")
    _require_multiindex(gex_panel, "gex_panel")
    _require_multiindex(l1_features_panel, "l1_features_panel")

    # 1. TS-VRP family via LOCK-019 indicator (not inlined).
    tsvrp = _compute_ts_vrp_features(orats_summaries)

    # 2. ivRank1y passthrough (camelCase preserved per Patch-7).
    if "ivRank1y" not in orats_ivrank.columns:
        raise KeyError("orats_ivrank missing required column 'ivRank1y'")
    iv_rank = orats_ivrank[["ivRank1y"]]

    # 3. gex_net_sign passthrough.
    if "gex_net_sign" not in gex_panel.columns:
        raise KeyError("gex_panel missing required column 'gex_net_sign'")
    gex = gex_panel[["gex_net_sign"]]

    # 4. L1 columns: oscillator_state (primary) + 9 meta-label L1 features.
    l1_required = {"oscillator_state"} | {c for c in META_LABEL_FEATURE_NAMES if c != "dlt25Iv30d"}
    l1_missing = l1_required - set(l1_features_panel.columns)
    if l1_missing:
        raise KeyError(f"l1_features_panel missing required columns: {sorted(l1_missing)}")
    l1 = l1_features_panel[list(l1_required)]

    # 5. dlt25Iv30d passthrough from ORATS summaries (camelCase preserved).
    if "dlt25Iv30d" not in orats_summaries.columns:
        raise KeyError("orats_summaries missing required column 'dlt25Iv30d'")
    dlt = orats_summaries[["dlt25Iv30d"]]

    panel = tsvrp.join([iv_rank, gex, l1, dlt], how="inner")

    # Restrict to the requested (trade_dates × universe) cartesian.
    requested_dates = pd.DatetimeIndex(trade_dates)
    panel = panel[
        panel.index.get_level_values("trade_date").isin(requested_dates)
        & panel.index.get_level_values("ticker").isin(universe)
    ]

    # Reorder columns: 5 primary first, then 10 meta-label.
    ordered = list(PRIMARY_FEATURE_NAMES) + list(META_LABEL_FEATURE_NAMES)
    panel = panel.loc[:, ordered]

    # LOCK-018 evaluability — the 5 primary features must not contain NaN.
    panel = panel.dropna(subset=list(PRIMARY_FEATURE_NAMES), how="any").sort_index()

    return panel
