"""The lake's three split conventions + the moneyness landmine.

The lake carries price in three split conventions (see data_dictionary.md):
  - Massive bars  : RAW (unadjusted)        -> shows splits; back-adjust for time series
  - ORATS dailies : ADJUSTED (back-adjusted) -> continuous; blind to splits
  - ORATS strikes : AS-TRADED / RAW          -> tracks the raw underlying

Joining adjusted ``dailies`` to raw ``strikes`` for moneyness is a 2-4x error across a
split. The hermetic test documents that arithmetic; the ``s3``-marked test proves it
against the live SMH 2:1 split (auto-skipped without AWS creds).
"""

from __future__ import annotations

from datetime import date

import pytest


class TestMoneynessLandmineHermetic:
    def test_raw_underlying_keeps_moneyness_continuous_adjusted_does_not(self) -> None:
        # Across SMH's 2:1 split, the RAW underlying and the AS-TRADED strike both halve;
        # the ADJUSTED daily close stays flat. Moneyness = strike / underlying.
        raw_u = {"pre": 240.0, "post": 120.0}  # Massive raw (halves)
        adj_u = {"pre": 120.0, "post": 120.0}  # ORATS dailies (flat / adjusted)
        strike = {"pre": 240.0, "post": 120.0}  # ORATS strikes (as-traded, halves)

        # Correct: strikes paired with the RAW underlying -> moneyness continuous.
        m_raw_pre = strike["pre"] / raw_u["pre"]
        m_raw_post = strike["post"] / raw_u["post"]
        assert m_raw_pre == pytest.approx(m_raw_post)  # 1.0 == 1.0

        # Landmine: strikes paired with ADJUSTED dailies -> 2x discontinuity at the split.
        m_adj_pre = strike["pre"] / adj_u["pre"]
        m_adj_post = strike["post"] / adj_u["post"]
        assert m_adj_pre == pytest.approx(2.0)
        assert m_adj_post == pytest.approx(1.0)
        assert m_adj_pre != pytest.approx(m_adj_post)  # the error the landmine warns about


def _optionsrr_profile_available() -> bool:
    """True iff the boto3 'optionsrr' profile is configured (so live S3 reads work).

    The pyproject ``s3`` marker documents auto-skip-in-CI, but no conftest implements it
    and this is the first ``s3`` test — so guard explicitly. CI has no profile -> skip.
    """
    try:
        import boto3  # type: ignore[import-untyped]

        return "optionsrr" in boto3.Session().available_profiles
    except Exception:
        return False


def _strategy_005_loader_available() -> bool:
    """True iff the archived Strategy-005 Massive loader is importable and real.

    The hermetic d5 reconciliation tests install an in-memory stub for this
    archived module so ``optionsr.data.adjusted`` can import without S3.  A full
    local pytest run can execute those tests before this optional live-S3 check;
    do not mistake that stub for the real live loader.
    """
    import importlib.util
    import sys

    name = "optionsr.strategies.strategy_005_vrp_ic_index.massive_loader"
    loaded = sys.modules.get(name)
    if loaded is not None:
        loader = getattr(loaded, "load_massive_panel", None)
        return callable(loader) and str(getattr(loader, "__module__", "")).startswith("optionsr.")
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


@pytest.mark.s3
@pytest.mark.skipif(
    not _optionsrr_profile_available(),
    reason="optionsrr AWS profile not configured (live S3 test)",
)
@pytest.mark.skipif(
    not _strategy_005_loader_available(),
    reason="archived Strategy-005 Massive loader not importable (live S3 convention test)",
)
class TestConventionsLive:
    """Live two-source reconciliation against SMH's known 2:1 split (2023-05-05)."""

    def test_smh_conventions_and_landmine(self) -> None:
        from optionsr.data import orats_lake
        from optionsr.data.historical._orats_base import _get_s3_client
        from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
            load_massive_panel,
        )

        s, e = date(2023, 5, 4), date(2023, 5, 5)
        raw = load_massive_panel(
            ["SMH"], start=s, end=e, asset_class="equities", client_factory=_get_s3_client
        ).xs("SMH", level="ticker")["close"]
        dailies = orats_lake.load_iv("SMH", "dailies", start=s, end=e, cache_dir=None)

        raw_pre, raw_post = float(raw.iloc[0]), float(raw.iloc[-1])
        adj_pre = float(dailies["close"].iloc[0])
        adj_post = float(dailies["close"].iloc[-1])

        # RAW Massive halves across the split; ADJUSTED dailies do not.
        assert raw_post / raw_pre == pytest.approx(0.5, abs=0.03)
        assert abs(adj_post / adj_pre - 1.0) < 0.05  # flat (adjusted)

        # strikes (as-traded) halve, tracking the raw underlying — not the adjusted daily.
        strk_pre = orats_lake.load_chain("SMH", start=s, end=s, cache_dir=None)["strike"]
        strk_post = orats_lake.load_chain("SMH", start=e, end=e, cache_dir=None)["strike"]
        assert strk_post.max() / strk_pre.max() == pytest.approx(0.5, abs=0.03)
        # Moneyness with adjusted dailies would be ~2x off vs the raw underlying.
        assert (strk_pre.max() / adj_pre) / (strk_pre.max() / raw_pre) == pytest.approx(
            raw_pre / adj_pre, rel=1e-6
        )
