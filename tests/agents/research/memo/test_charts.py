"""Hermetic tests for the chart writer (PR-REPORT-UPGRADE-036).

Renders to a tmp_path and asserts five non-trivial PNGs land on the headless
(Agg) backend. No content assertion -- only existence, size, and backend.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

# matplotlib is already a load-time import of optionsr.agents (the regime model
# pulls it transitively), so importing it at top is safe.
import matplotlib

from optionsr.agents.research.memo.charts import CHART_NAMES, write_charts
from optionsr.agents.research.memo.empirics import compute_empirics
from optionsr.agents.research.types import CampaignResult

_N = 30


def _campaign() -> CampaignResult:
    times = [datetime(2025, 1, 1, tzinfo=UTC) + timedelta(days=i) for i in range(_N)]
    return CampaignResult(
        hypothesis_id="H-chart",
        sleeve_id="EDGE-99-charts",
        correlation_id="CAMP-charts",
        artifact_uri="file:///tmp/c.json",
        n_study=1,
        net_pnls=[(-1.0) ** i * (i % 5) + 0.5 for i in range(_N)],
        edges=[1.0] * _N,
        event_times=times,
        oos_net_stopfill=[1.0, -2.0, 3.0, -1.0, 2.0],
        oos_event_times=[times[0]] * 5,
        binom_p=0.1,
    )


def test_write_charts_emits_five_pngs(tmp_path: Path) -> None:
    campaign = _campaign()
    empirics = compute_empirics(campaign, None)
    paths = write_charts(tmp_path, campaign, empirics, correlation_id="CAMP-charts")

    assert set(paths) == set(CHART_NAMES)
    assert len(paths) == 5
    for name, path in paths.items():
        assert path.exists(), f"{name} not written"
        assert path.stat().st_size > 1024, f"{name} suspiciously small ({path.stat().st_size}B)"
        assert path.suffix == ".png"


def test_charts_use_agg_backend(tmp_path: Path) -> None:
    campaign = _campaign()
    empirics = compute_empirics(campaign, None)
    write_charts(tmp_path, campaign, empirics, correlation_id="CAMP-agg")
    # write_charts binds Agg before any figure is created.
    assert matplotlib.get_backend().lower() == "agg"


def test_write_charts_survives_empty_campaign(tmp_path: Path) -> None:
    empty = CampaignResult(
        hypothesis_id="H0",
        sleeve_id="EDGE-0",
        correlation_id="CAMP-0",
        artifact_uri="x",
        n_study=0,
        net_pnls=[],
        edges=[],
        event_times=[],
        oos_net_stopfill=[],
        oos_event_times=[],
        binom_p=1.0,
    )
    empirics = compute_empirics(empty, None)
    paths = write_charts(tmp_path, empty, empirics, correlation_id="CAMP-0")
    assert len(paths) == 5
    for path in paths.values():
        assert path.exists() and path.stat().st_size > 1024
