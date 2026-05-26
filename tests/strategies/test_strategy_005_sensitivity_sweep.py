"""Unit tests for the Strategy 005 vrp_adj sensitivity sweep."""

from __future__ import annotations

import datetime as dt

import pandas as pd

from scripts.strategy_005 import sensitivity_sweep as sweep
from scripts.strategy_005.sensitivity_sweep import (
    THRESHOLDS,
    compute_sensitivity_matrix,
    summarize_verdict,
)


def _panel(rows: list[tuple[str, int, float]]) -> pd.DataFrame:
    """Build a (trade_date, ticker)-indexed panel from (ticker, year, vrp_adj) rows."""
    triples = [(pd.Timestamp(year=y, month=6, day=1), t, v) for (t, y, v) in rows]
    idx = pd.MultiIndex.from_tuples([(d, t) for d, t, _ in triples], names=["trade_date", "ticker"])
    return pd.DataFrame({"vrp_adj": [v for *_, v in triples]}, index=idx)


def test_compute_sensitivity_matrix_shape_3_tickers_4_years() -> None:
    rows: list[tuple[str, int, float]] = []
    for ticker in ("SPY", "QQQ", "IWM"):
        for year in (2022, 2023, 2024, 2025):
            for v in (0.95, 1.06, 1.11, 1.14):
                rows.append((ticker, year, v))
    matrix = compute_sensitivity_matrix(_panel(rows))
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    # 3 tickers × 4 years = 12 cells + 1 TOTAL row = 13.
    assert len(body) == 12
    assert ("__TOTAL__", 0) in matrix.index
    # All threshold columns are present.
    for thr in THRESHOLDS:
        assert f"thr_{thr:.2f}" in matrix.columns


def test_counts_monotonically_non_increasing_across_thresholds() -> None:
    rows = [(t, y, v) for t in ("SPY",) for y in (2022,) for v in (1.00, 1.06, 1.11, 1.14, 1.20)]
    matrix = compute_sensitivity_matrix(_panel(rows))
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    for _, row in body.iterrows():
        counts = [int(row[f"thr_{t:.2f}"]) for t in THRESHOLDS]
        assert all(a >= b for a, b in zip(counts, counts[1:], strict=False)), (
            f"trigger counts must be monotonically non-increasing as the threshold "
            f"rises (got {counts})"
        )


def test_summarize_verdict_h1_regime() -> None:
    """2022 fires often at 1.10; 2025 (latest year) is dry."""
    rows: list[tuple[str, int, float]] = []
    # SPY 2022: 50 rows with vrp_adj >= 1.10
    rows.extend([("SPY", 2022, 1.15)] * 50)
    # SPY 2025: 50 rows with vrp_adj < 1.10
    rows.extend([("SPY", 2025, 1.00)] * 50)
    matrix = compute_sensitivity_matrix(_panel(rows))
    v = summarize_verdict(matrix)
    assert v.hypothesis == "H1_regime"
    assert v.strongest_year[0] == 2022
    assert v.strongest_year[1] >= 10


def test_summarize_verdict_h2_calibration() -> None:
    """All years have 0 triggers @ 1.10, but >=20 @ 1.05."""
    rows = [("SPY", y, 1.06) for y in (2022, 2023, 2024, 2025) for _ in range(25)]
    matrix = compute_sensitivity_matrix(_panel(rows))
    v = summarize_verdict(matrix)
    assert v.hypothesis == "H2_calibration"
    assert v.total_triggers_by_threshold[1.10] == 0
    assert v.total_triggers_by_threshold[1.05] >= 80


def test_summarize_verdict_h3_universe() -> None:
    """No threshold produces meaningful firings anywhere."""
    rows = [("SPY", y, 0.98) for y in (2022, 2023, 2024, 2025) for _ in range(50)]
    matrix = compute_sensitivity_matrix(_panel(rows))
    v = summarize_verdict(matrix)
    assert v.hypothesis == "H3_universe"


def test_script_main_exits_zero_on_synthetic(tmp_path, monkeypatch) -> None:
    """End-to-end smoke: monkeypatch the panel loader; main returns 0."""
    rows = (
        [("SPY", 2022, 1.15)] * 30
        + [("SPY", 2025, 1.00)] * 30
        + [("QQQ", 2022, 1.12)] * 30
        + [("QQQ", 2025, 1.05)] * 30
    )
    panel = _panel(rows)

    def fake_loader(*, tickers, start, end, cache_dir=None):
        return panel

    monkeypatch.setattr(sweep, "build_live_feature_panel", fake_loader)

    rc = sweep.main(
        [
            "--start",
            "2022-01-01",
            "--end",
            "2025-12-31",
            "--tickers",
            "SPY",
            "QQQ",
            "--decisions-dir",
            str(tmp_path / "decisions"),
            "--diagnostics-dir",
            str(tmp_path / "diagnostics"),
        ]
    )
    assert rc == 0
    today = dt.date.today().isoformat()
    assert (tmp_path / "diagnostics" / f"strategy_005_vrp_sensitivity_{today}.json").is_file()
    assert (tmp_path / "decisions" / f"STRATEGY_005_VRP_SENSITIVITY_{today}.md").is_file()
