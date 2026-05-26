"""Live feature-panel assembly for Strategy 005's --live LOCK-018 gate.

Glues the new ORATS loader to the existing PR-1 ``build_feature_panel``
without changing the latter's signature. The remaining two
``build_feature_panel`` inputs the loader does NOT provide —
``gex_panel`` (UW-backed, not on main) and ``l1_features_panel``
(indicator-sleeve-backed, not yet wired into the cross-strategy
loader) — are supplied as **deterministic stubs**:

* ``gex_net_sign`` is set to ``+1`` on every (trade_date, ticker) row.
  This is the value the Strategy 005 primary rule requires for an
  entry; under the stub the gex gate is effectively a no-op so the
  primary rule's firing rate is set by the real ORATS bands.
* ``oscillator_state`` is set to the NEUTRAL integer encoding (``0``)
  on every row so the L1 oscillator gate is also a no-op.
* The 9 L1 meta-label features (``ema_fib_stack__bull_aligned`` … etc)
  are set to ``0.0`` on every row — the meta-labeler will see noise
  in these dimensions, which is the honest characterisation of the
  current data plumbing.

These stubs are NOT a substitute for the real signals; they exist so
the ``--live`` LOCK-018 gate can produce a real ORATS-backed verdict
on disk without waiting for UW infra (017 / 018 / 022 blockers from
PR-Charter-3) or the L1 sleeve auto-load. The decision record this
runner writes explicitly enumerates the stubs so a future reader does
not mistake the verdict for an alpha verdict on the full stack.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
    build_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.l1_features import (
    build_l1_features_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
    load_massive_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
    build_panels_for_strategy_005,
    load_orats_panel,
)

__all__ = ["build_live_feature_panel"]

# Warmup buffer (calendar days) for L1 indicators. The longest lookback
# is EmaFibStack's 89-period EMA + B3Ensemble's 252-bar IV-rank window.
# 400 calendar days ≈ 280 business days, comfortably covering both.
_L1_WARMUP_CALENDAR_DAYS = 400

LOGGER = logging.getLogger("strategy_005.live_panel")

# Integer encoding of the L1 "NEUTRAL" oscillator state — matches the
# default `neutral_value=0` arg on apply_primary_rule.
_NEUTRAL_VALUE = 0


def _stub_gex_panel(index: pd.MultiIndex) -> pd.DataFrame:
    """Deterministic gex_net_sign stub (==+1 everywhere)."""
    return pd.DataFrame({"gex_net_sign": np.ones(len(index), dtype=np.int64)}, index=index)


def _stub_l1_features_panel_legacy(index: pd.MultiIndex) -> pd.DataFrame:
    """DEPRECATED: legacy L1-features stub (oscillator NEUTRAL, meta features 0).

    Kept for test compatibility with the pre-L1-wire baseline; do NOT
    call from production code paths. The live panel now uses
    :func:`optionsr.strategies.strategy_005_vrp_ic_index.l1_features.build_l1_features_panel`
    fed by :func:`load_massive_panel`. See PR-VolSell-L1-Indicators-Wire.
    """
    cols = ["oscillator_state"] + [c for c in META_LABEL_FEATURE_NAMES if c != "dlt25Iv30d"]
    data: dict[str, np.ndarray] = {c: np.zeros(len(index), dtype=np.float64) for c in cols}
    # oscillator_state is integer per the primary rule contract.
    data["oscillator_state"] = np.full(len(index), _NEUTRAL_VALUE, dtype=np.int64)
    return pd.DataFrame(data, index=index)


def _ensure_orats_index_complete(
    panel: pd.DataFrame,
    *,
    trade_dates: pd.DatetimeIndex,
    tickers: Sequence[str],
) -> pd.DataFrame:
    """Reindex the ORATS panel onto the full (date × ticker) cartesian.

    The loader skips (ticker, date) cells that ORATS does not publish;
    the extractor's ``how="inner"`` join then quietly drops them.
    Reindexing explicitly so missing cells surface as NaN — the
    extractor's primary-feature NaN-drop will discard them at a
    well-defined seam, not at the join.
    """
    if panel.empty:
        return panel
    full_idx = pd.MultiIndex.from_product(
        [trade_dates, tuple(tickers)], names=["trade_date", "ticker"]
    )
    return panel.reindex(full_idx)


def build_live_feature_panel(
    tickers: Sequence[str],
    start: dt.date,
    end: dt.date,
    *,
    cache_dir: Path | None = Path("data/cache/orats"),
    massive_cache_dir: Path | None = Path("data/cache/massive"),
    lag_features: bool = False,
) -> pd.DataFrame:
    """Build Strategy 005's feature panel from real ORATS + Massive OHLCV + stub GEX.

    Args:
        tickers: Pilot universe to pull (data loaded for these tickers;
            training universe is enforced separately by the gate runner).
        start: Inclusive first trade-date.
        end: Inclusive last trade-date.
        cache_dir: ORATS parquet cache root (default ``data/cache/orats``).
        massive_cache_dir: Massive parquet cache root for daily OHLCV
            (default ``data/cache/massive``). Fed to the L1 indicator
            builder with a warmup-padded date window.

    Returns:
        Output of :func:`build_feature_panel` — a MultiIndexed
        ``(trade_date, ticker)`` DataFrame with the 5 primary + 10
        meta-label feature columns, NaN-dropped on the primary subset.

    Note: ``gex_net_sign`` + ``oscillator_state`` remain deterministic
    stubs (UW-backed / primary-rule gate, out of scope here). The 9 L1
    meta features are now wired to the indicators sleeve via
    :func:`build_l1_features_panel`.
    """
    LOGGER.info(
        "loading ORATS for %d tickers across %s → %s",
        len(tickers),
        start,
        end,
    )
    raw = load_orats_panel(tickers, start=start, end=end, cache_dir=cache_dir)
    if raw.empty:
        raise RuntimeError("ORATS loader returned empty panel; check credentials / date range")

    bdates = pd.bdate_range(start=start, end=end).normalize()
    raw = _ensure_orats_index_complete(raw, trade_dates=bdates, tickers=tickers)

    orats_summaries, orats_ivrank = build_panels_for_strategy_005(raw)
    gex_panel = _stub_gex_panel(orats_summaries.index)

    ohlcv_start = start - dt.timedelta(days=_L1_WARMUP_CALENDAR_DAYS)
    LOGGER.info(
        "loading Massive OHLCV for %d tickers across %s → %s " "(warmup-padded, %d-day buffer)",
        len(tickers),
        ohlcv_start,
        end,
        _L1_WARMUP_CALENDAR_DAYS,
    )
    ohlcv = load_massive_panel(
        tickers,
        start=ohlcv_start,
        end=end,
        asset_class="equities",
        cache_dir=massive_cache_dir,
    )
    if lag_features:
        LOGGER.info("l1 features: lag_features=True (diagnostic 1 of 4)")
    l1_features_panel = build_l1_features_panel(
        orats_summaries.index, ohlcv=ohlcv, lag_features=lag_features
    )

    return build_feature_panel(
        trade_dates=bdates,
        universe=tuple(tickers),
        orats_summaries=orats_summaries,
        orats_ivrank=orats_ivrank,
        gex_panel=gex_panel,
        l1_features_panel=l1_features_panel,
    )
