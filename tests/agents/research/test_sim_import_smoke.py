"""Smoke test: every ``_SIM_DISPATCH`` default factory must resolve its sim import.

Regression guard for the 2026-07 rot (fugu audit blocker #4): every default sim
factory lazily imported the retired ``optionsr.strategies.strategy_005_vrp_ic_index``
package, so each production dispatch raised ``ModuleNotFoundError`` and the runner
silently degraded every structure to ``blocked_on_engine``. The factories carry
``pragma: no cover`` (heavy imports), which is exactly how the rot stayed invisible
— so this test calls each factory FOR REAL. It must never be gated or marked slow.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd

from optionsr.agents.research.campaign_runner import _SIM_DISPATCH, EdgeCampaignRunner
from optionsr.sleeves.A.iron_condor_sim import (
    PNL_COLUMNS,
    SKIP_COLUMNS,
    simulate_iron_condor_pnl,
)

_DISCOVERY = (dt.date(2024, 1, 2), dt.date(2024, 6, 28))
_OOS = (dt.date(2024, 7, 1), dt.date(2024, 12, 31))


def _runner() -> EdgeCampaignRunner:
    return EdgeCampaignRunner(discovery_window=_DISCOVERY, oos_window=_OOS)


def test_every_sim_dispatch_default_factory_imports() -> None:
    """Each of the 7 wired structures' default factories returns a callable.

    Calling the factory executes the lazy production import — the exact line
    that rotted. A ModuleNotFoundError here means a sim was retired/moved
    without repointing the dispatch seam.
    """
    runner = _runner()
    resolved: dict[str, object] = {}
    for structure, (_override_attr, default_attr) in sorted(_SIM_DISPATCH.items()):
        factory = getattr(runner, default_attr)
        sim = factory()  # lazy import happens HERE
        assert callable(sim), f"{structure}: {default_attr}() returned non-callable {sim!r}"
        resolved[structure] = sim
    assert len(resolved) == 7, f"expected 7 wired structures, got {sorted(resolved)}"


def test_default_loader_factories_import() -> None:
    """The chain/underlying/cost seams' lazy imports must also resolve."""
    runner = _runner()
    assert callable(runner._default_chain_loader())
    assert callable(runner._default_underlying_loader())
    assert callable(runner._default_iv_loader())
    assert runner._default_cost_model() is not None


def test_iron_condor_sim_empty_dispatch_contract() -> None:
    """The un-retired IC sim honours its empty-input contract end-to-end."""
    pnl, skips = simulate_iron_condor_pnl(
        pd.DataFrame(columns=["ticker", "trade_date"]),
        orats_chain_loader=lambda _t, _d: None,
        underlying_loader=lambda _t, _d: None,
    )
    assert list(pnl.columns) == list(PNL_COLUMNS)
    assert list(skips.columns) == list(SKIP_COLUMNS)
    assert pnl.empty and skips.empty
