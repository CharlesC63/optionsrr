"""Tests for the Strategy 005 sensitivity record writer + JSON round-trip."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from scripts.strategy_005.sensitivity_sweep import (
    THRESHOLDS,
    compute_sensitivity_matrix,
    render_decision_record,
    summarize_verdict,
    write_decision_record,
    write_json_dump,
)


def _fixture_panel() -> pd.DataFrame:
    rows: list[tuple[pd.Timestamp, str, float]] = []
    rows.extend([(pd.Timestamp(year=2022, month=6, day=1), "SPY", 1.15)] * 20)
    rows.extend([(pd.Timestamp(year=2025, month=6, day=1), "SPY", 1.00)] * 20)
    idx = pd.MultiIndex.from_tuples([(d, t) for d, t, _ in rows], names=["trade_date", "ticker"])
    return pd.DataFrame({"vrp_adj": [v for *_, v in rows]}, index=idx)


def test_decision_record_renders_required_sections() -> None:
    panel = _fixture_panel()
    matrix = compute_sensitivity_matrix(panel)
    verdict = summarize_verdict(matrix)
    text = render_decision_record(
        matrix,
        verdict,
        start=dt.date(2022, 1, 1),
        end=dt.date(2025, 12, 31),
        tickers=("SPY",),
        json_path=Path("/tmp/fake.json"),
    )
    assert "STRATEGY 005 — vrp_adj Threshold Sensitivity" in text
    assert "## Sensitivity matrix" in text
    assert "## Verdict" in text
    assert "## Implications (no action taken in this PR)" in text
    assert "**Hypothesis:**" in text
    # All five thresholds appear as columns.
    for thr in THRESHOLDS:
        assert f"{thr:.2f}" in text
    # The verdict word is present.
    assert verdict.hypothesis in text


def test_json_dump_round_trip(tmp_path: Path) -> None:
    panel = _fixture_panel()
    matrix = compute_sensitivity_matrix(panel)
    verdict = summarize_verdict(matrix)
    json_path = write_json_dump(
        matrix,
        verdict,
        start=dt.date(2022, 1, 1),
        end=dt.date(2025, 12, 31),
        tickers=("SPY",),
        out_dir=tmp_path,
    )
    assert json_path.is_file()
    payload = json.loads(json_path.read_text())
    assert payload["schema_version"] == 1
    assert payload["verdict"]["hypothesis"] == verdict.hypothesis
    assert payload["thresholds"] == list(THRESHOLDS)
    # matrix preserves the (ticker, year) cell count.
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    n_cells = len(body) + 1  # +1 for the TOTAL row
    assert len(payload["matrix"]) == n_cells


def test_write_decision_record_creates_file(tmp_path: Path) -> None:
    panel = _fixture_panel()
    matrix = compute_sensitivity_matrix(panel)
    verdict = summarize_verdict(matrix)
    json_path = tmp_path / "diagnostics" / "out.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text("{}")
    record_path = write_decision_record(
        matrix,
        verdict,
        start=dt.date(2022, 1, 1),
        end=dt.date(2025, 12, 31),
        tickers=("SPY",),
        json_path=json_path,
        out_dir=tmp_path,
    )
    assert record_path.is_file()
    today = dt.date.today().isoformat()
    assert record_path.name == f"STRATEGY_005_VRP_SENSITIVITY_{today}.md"
