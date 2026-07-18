"""Integration proof that EDGE-01's derived trigger resolves over the real lake.

Requires the local ORATS lake cache (``data/cache/orats_lake/historical/SPY`` with
both ``monies_forecast`` and ``summaries``); auto-skipped otherwise, so CI and any
checkout without the cache stay green. This is the in-repo counterpart to the
operator's ``smoke_one_cycle.py`` proof: it asserts that ``load_iv`` now attaches a
mostly-populated ``iv_fcst_ratio`` and that the campaign runner's trigger build no
longer reports the column as missing (the ``blocked_on_data`` cause is gone).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_lake

_SPY = Path("data/cache/orats_lake/historical/SPY")
_START, _END = date(2024, 1, 1), date(2024, 6, 30)


def _has_cache(dataset: str) -> bool:
    d = _SPY / dataset
    return d.is_dir() and any(d.rglob("*.parquet"))


def _require_cache() -> None:
    if not (_has_cache("monies_forecast") and _has_cache("summaries")):
        pytest.skip(
            "SPY monies_forecast/summaries lake cache absent — run from a checkout with the cache"
        )


def test_iv_fcst_ratio_populated_over_the_lake() -> None:
    _require_cache()
    from optionsr.data.orats_lake import load_iv

    df = load_iv("SPY", "monies_forecast", start=_START, end=_END)
    if df.empty:
        pytest.skip("no SPY monies_forecast rows in the audit window")

    assert "iv_fcst_ratio" in df.columns
    assert "iv_fcst_ratio_pctile_1y" in df.columns
    per_day = df.drop_duplicates("trade_date")
    frac = float(per_day["iv_fcst_ratio"].notna().mean())
    assert frac >= 0.80, f"iv_fcst_ratio only {frac:.0%} non-NaN over {_START}..{_END}"


def test_campaign_runner_trigger_build_finds_the_column() -> None:
    _require_cache()
    from optionsr.agents.research.campaign_runner import EdgeCampaignRunner
    from optionsr.agents.research.edge_backlog import EDGE_SPECS

    runner = EdgeCampaignRunner(
        discovery_window=(date(2024, 1, 1), date(2024, 4, 30)),
        oos_window=(date(2024, 5, 1), date(2024, 6, 30)),
    )
    spec = EDGE_SPECS["EDGE-01-ivfcst-revert-short"]
    _triggers, missing_col, _coverage_attrs, _attrition = runner._build_triggers(
        spec, start=_START, end=_END
    )
    assert (
        missing_col is False
    ), "EDGE-01 trigger column still missing — derived column did not attach"
