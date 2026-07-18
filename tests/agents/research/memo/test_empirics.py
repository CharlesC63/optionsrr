"""Hermetic tests for the empirical analytics layer (PR-REPORT-UPGRADE-036).

No I/O, no network: a synthetic CampaignResult with a known distribution drives
the per-ticker split, drawdown, seeded bootstrap bracket, and cost monotonicity.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

from optionsr.agents.research.memo.empirics import EmpiricalSummary, compute_empirics
from optionsr.agents.research.types import CampaignResult

_TICKERS = ("AAA", "BBB", "CCC")
_N = 50
_FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_campaign.json"


def _event_tickers() -> list[str]:
    return [_TICKERS[i % 3] for i in range(_N)]


def _campaign() -> CampaignResult:
    # Deterministic, mildly skewed PnL with a clear mid-series drawdown (a
    # sustained losing stretch) so the drawdown math has something to find.
    fixture = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    base: list[float] = fixture["net_pnls"]
    assert len(base) == _N
    start = datetime.fromisoformat(fixture["start_date"]).replace(tzinfo=UTC)
    times = [start + timedelta(days=i) for i in range(_N)]
    return CampaignResult(
        hypothesis_id="H-emp",
        sleeve_id="EDGE-99-synthetic",
        correlation_id="CAMP-emp",
        artifact_uri="file:///tmp/emp.json",
        n_study=1,
        net_pnls=base,
        edges=[1.0] * _N,
        event_times=times,
        oos_net_stopfill=fixture["oos_net_stopfill"],
        oos_event_times=[times[0]] * len(fixture["oos_net_stopfill"]),
        binom_p=0.1,
    )


def test_per_ticker_counts_sum_to_events() -> None:
    summ = compute_empirics(_campaign(), None, event_tickers=_event_tickers())
    assert set(summ.per_ticker) == set(_TICKERS)
    counts = {t: summ.per_ticker[t]["n"] for t in _TICKERS}
    assert sum(counts.values()) == float(_N)
    assert counts["AAA"] == 17.0 and counts["BBB"] == 17.0 and counts["CCC"] == 16.0


def test_per_ticker_falls_back_to_single_bucket_without_labels() -> None:
    summ = compute_empirics(_campaign(), None)
    assert list(summ.per_ticker) == ["EDGE-99-synthetic"]
    assert summ.per_ticker["EDGE-99-synthetic"]["n"] == float(_N)


def test_drawdown_is_positive_with_a_losing_stretch() -> None:
    summ = compute_empirics(_campaign(), None)
    assert summ.drawdown["max_dd"] > 0.0
    # duration is day-based because event_times align with the series.
    assert summ.drawdown["max_dd_duration_days"] > 0.0


def test_bootstrap_ci_brackets_the_point_estimate() -> None:
    summ = compute_empirics(_campaign(), None)
    lo, point, hi = summ.sharpe_bootstrap_ci
    assert lo <= point <= hi


def test_bootstrap_is_deterministic_under_fixed_seed() -> None:
    a = compute_empirics(_campaign(), None, seed=7).sharpe_bootstrap_ci
    b = compute_empirics(_campaign(), None, seed=7).sharpe_bootstrap_ci
    assert a == b


def test_cost_sensitivity_is_monotone_non_increasing() -> None:
    summ = compute_empirics(_campaign(), None, cost_grid=(0.5, 1.0, 1.5, 2.0))
    by_mult = [summ.cost_sensitivity[m] for m in (0.5, 1.0, 1.5, 2.0)]
    assert all(earlier >= later for earlier, later in pairwise(by_mult))
    # the 1.0x point reproduces the raw mean (no incremental cost at baseline).
    assert abs(summ.cost_sensitivity[1.0] - summ.pnl_distribution["mean"]) < 1e-9


def test_pnl_distribution_has_all_moments() -> None:
    summ = compute_empirics(_campaign(), None)
    for key in ("mean", "median", "std", "skew", "kurt", "min", "max", "p5", "p95"):
        assert key in summ.pnl_distribution


def test_is_oos_coherence_fields_present() -> None:
    summ = compute_empirics(_campaign(), None)
    for key in ("is_sharpe", "oos_sharpe", "ratio", "sign_agreement"):
        assert key in summ.is_oos_coherence


def test_empty_campaign_is_safe() -> None:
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
    summ = compute_empirics(empty, None)
    assert isinstance(summ, EmpiricalSummary)
    assert summ.per_ticker == {}
    assert summ.drawdown["max_dd"] == 0.0
    assert summ.nearest_cemetery is None


def test_nearest_cemetery_none_without_path() -> None:
    assert compute_empirics(_campaign(), None).nearest_cemetery is None


def test_zero_variance_skew_kurt_are_zero_not_nan() -> None:
    import math

    flat = CampaignResult(
        hypothesis_id="H-flat",
        sleeve_id="EDGE-flat",
        correlation_id="CAMP-flat",
        artifact_uri="x",
        n_study=1,
        net_pnls=[1.0] * 10,  # zero variance, n >= 4
        edges=[1.0] * 10,
        event_times=[datetime(2025, 1, 1, tzinfo=UTC)] * 10,
        oos_net_stopfill=[1.0],
        oos_event_times=[datetime(2025, 1, 1, tzinfo=UTC)],
        binom_p=0.5,
    )
    dist = compute_empirics(flat, None).pnl_distribution
    assert dist["skew"] == 0.0 and not math.isnan(dist["skew"])
    assert dist["kurt"] == 0.0 and not math.isnan(dist["kurt"])


def _write_cemetery(path: Path, signal_id: str) -> None:
    import pandas as pd

    pd.DataFrame(
        [
            {
                "signal_id": signal_id,
                "sleeve_id": signal_id,
                "retirement_reason": "gate FAIL (research_loop)",
                "final_sharpe_252d": -0.5,
            }
        ]
    ).to_parquet(path, index=False)


def test_nearest_cemetery_requires_meaningful_overlap(tmp_path: Path) -> None:
    # Sharing only the literal "EDGE" prefix and a numeric token must NOT match:
    # an unrelated dead hypothesis is not a comparable analog.
    unrelated = tmp_path / "unrelated.parquet"
    _write_cemetery(unrelated, "EDGE-99-momo-breakout-long")
    assert compute_empirics(_campaign(), unrelated).nearest_cemetery is None

    # Two meaningful shared tokens DO match (campaign sleeve: EDGE-99-synthetic).
    related = tmp_path / "related.parquet"
    _write_cemetery(related, "EDGE-01-synthetic-emp")
    near = compute_empirics(
        _campaign_with_hypothesis_id("H-emp-synthetic"), related
    ).nearest_cemetery
    assert near is not None and near["signal_id"] == "EDGE-01-synthetic-emp"


def test_lo_sharpe_populated_for_sufficient_series() -> None:
    # N=50 events (>= q+1=13) -> Lo (2002) eta(q=12) adjustment is computed and
    # reported (report-only; never a gate input).
    import math

    lo = compute_empirics(_campaign(), None).lo_sharpe
    assert lo is not None
    assert lo.q == 12
    assert math.isfinite(lo.correction_factor)
    assert len(lo.autocorrelations) == lo.q - 1


def test_lo_sharpe_none_for_series_shorter_than_horizon() -> None:
    short = CampaignResult(
        hypothesis_id="H-short",
        sleeve_id="EDGE-short",
        correlation_id="CAMP-short",
        artifact_uri="x",
        n_study=1,
        net_pnls=[1.0, -2.0, 0.5, 3.0, -1.0],  # 5 events < q+1=13
        edges=[1.0] * 5,
        event_times=[datetime(2025, 1, 1, tzinfo=UTC)] * 5,
        oos_net_stopfill=[1.0],
        oos_event_times=[datetime(2025, 1, 1, tzinfo=UTC)],
        binom_p=0.5,
    )
    assert compute_empirics(short, None).lo_sharpe is None


def _campaign_with_hypothesis_id(hypothesis_id: str) -> CampaignResult:
    base = _campaign()
    from dataclasses import replace

    return replace(base, hypothesis_id=hypothesis_id)
