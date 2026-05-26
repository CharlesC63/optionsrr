"""Tests for the band-sensitivity record writer + JSON round-trip."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from scripts.strategy_005.band_sensitivity_sweep import (
    I_LO_GRID,
    T_LO_GRID,
    V_GRID,
    classify_band_verdict,
    compute_obat_marginal,
    compute_pairwise_heatmap,
    render_decision_record,
    write_json_dump,
)


def _fixture_panel() -> pd.DataFrame:
    rows = [(1.00, 0.50, 1.00)] * 30  # fail vrp only
    rows += [(1.10, 0.50, 1.00)] * 10  # pass all 3
    rows += [(1.10, 0.10, 1.00)] * 5
    rows += [(1.10, 0.50, 1.20)] * 5
    idx = pd.MultiIndex.from_tuples(
        [
            (pd.Timestamp(year=2024, month=1, day=2) + pd.Timedelta(days=i), "SPY")
            for i in range(len(rows))
        ],
        names=["trade_date", "ticker"],
    )
    return pd.DataFrame(
        {
            "vrp_adj": [r[0] for r in rows],
            "ivRank1y": [r[1] for r in rows],
            "ts_vrp_ratio": [r[2] for r in rows],
        },
        index=idx,
    )


def _build_artifacts(panel):
    obat = {
        knob: compute_obat_marginal(panel, knob, grid)
        for knob, grid in {
            "v": V_GRID,
            "i_lo": I_LO_GRID,
            "i_hi": (0.70, 0.80, 0.90),
            "t_lo": T_LO_GRID,
            "t_hi": (1.05, 1.10, 1.15),
        }.items()
    }
    pairwise = {
        "v_x_i_lo": compute_pairwise_heatmap(panel, "v", V_GRID, "i_lo", I_LO_GRID),
        "v_x_t_lo": compute_pairwise_heatmap(panel, "v", V_GRID, "t_lo", T_LO_GRID),
        "i_lo_x_t_lo": compute_pairwise_heatmap(panel, "i_lo", I_LO_GRID, "t_lo", T_LO_GRID),
    }
    verdict = classify_band_verdict(panel)
    return obat, pairwise, verdict


def test_decision_record_renders_required_sections() -> None:
    panel = _fixture_panel()
    obat, pairwise, verdict = _build_artifacts(panel)
    text = render_decision_record(
        obat=obat,
        pairwise=pairwise,
        verdict=verdict,
        start=dt.date(2022, 1, 1),
        end=dt.date(2025, 12, 31),
        tickers=("SPY",),
        json_path=Path("/tmp/fake.json"),
    )
    assert "STRATEGY 005 — Joint-Band Sensitivity" in text
    assert "## Filter contribution attribution" in text
    assert "## A. OBAT marginal sweeps" in text
    assert "## B. Pairwise heatmaps" in text
    assert "## Verdict" in text
    assert "## Implications" in text
    assert verdict.hypothesis in text
    # Every band knob has a marginal table.
    for label in ("vrp_adj (V)", "ivRank1y_lo (I_lo)", "ts_vrp_ratio_hi (T_hi)"):
        assert label in text


def test_json_dump_round_trip(tmp_path: Path) -> None:
    panel = _fixture_panel()
    obat, pairwise, verdict = _build_artifacts(panel)
    json_path = write_json_dump(
        obat=obat,
        pairwise=pairwise,
        verdict=verdict,
        start=dt.date(2022, 1, 1),
        end=dt.date(2025, 12, 31),
        tickers=("SPY",),
        out_dir=tmp_path,
    )
    assert json_path.is_file()
    payload = json.loads(json_path.read_text())
    assert payload["schema_version"] == 1
    assert payload["verdict"]["hypothesis"] == verdict.hypothesis
    assert "grids" in payload and "card_values" in payload
    assert payload["dsr_floor"] == 30
    assert "v" in payload["obat"] and "v_x_i_lo" in payload["pairwise"]
