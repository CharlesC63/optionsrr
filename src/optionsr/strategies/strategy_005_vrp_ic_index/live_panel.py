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
from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
    build_panels_for_strategy_005,
    load_orats_panel,
)

__all__ = ["build_live_feature_panel"]

LOGGER = logging.getLogger("strategy_005.live_panel")

# Integer encoding of the L1 "NEUTRAL" oscillator state — matches the
# default `neutral_value=0` arg on apply_primary_rule.
_NEUTRAL_VALUE = 0


def _stub_gex_panel(index: pd.MultiIndex) -> pd.DataFrame:
    """Deterministic gex_net_sign stub (==+1 everywhere)."""
    return pd.DataFrame({"gex_net_sign": np.ones(len(index), dtype=np.int64)}, index=index)


def _stub_l1_features_panel(index: pd.MultiIndex) -> pd.DataFrame:
    """Deterministic L1-features stub (oscillator NEUTRAL, meta features 0)."""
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
) -> pd.DataFrame:
    """Build Strategy 005's feature panel from real ORATS + stub GEX / L1.

    Args:
        tickers: Pilot universe to pull (data loaded for these tickers;
            training universe is enforced separately by the gate runner).
        start: Inclusive first trade-date.
        end: Inclusive last trade-date.
        cache_dir: ORATS parquet cache root (default ``data/cache/orats``).

    Returns:
        Output of :func:`build_feature_panel` — a MultiIndexed
        ``(trade_date, ticker)`` DataFrame with the 5 primary + 10
        meta-label feature columns, NaN-dropped on the primary subset.

    Note: GEX + L1 columns are deterministic stubs; see module docstring.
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
    l1_features_panel = _stub_l1_features_panel(orats_summaries.index)

    return build_feature_panel(
        trade_dates=bdates,
        universe=tuple(tickers),
        orats_summaries=orats_summaries,
        orats_ivrank=orats_ivrank,
        gex_panel=gex_panel,
        l1_features_panel=l1_features_panel,
    )
