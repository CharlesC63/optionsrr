"""Unit tests for the Strategy 005 joint-band sensitivity sweep."""

from __future__ import annotations

import pandas as pd

from scripts.strategy_005.band_sensitivity_sweep import (
    I_LO_GRID,
    V_GRID,
    classify_band_verdict,
    compute_filter_contribution,
    compute_obat_marginal,
    compute_pairwise_heatmap,
)


def _panel(
    rows: list[tuple[float, float, float]],
) -> pd.DataFrame:
    """Build a (trade_date, ticker)-indexed panel from (vrp, iv, ts) rows."""
    base = pd.Timestamp("2024-01-02")
    idx = pd.MultiIndex.from_tuples(
        [(base + pd.Timedelta(days=i), "SPY") for i in range(len(rows))],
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


# A. OBAT marginal shape + monotonicity ---------------------------------------


def test_compute_obat_marginal_shape_for_v() -> None:
    panel = _panel([(1.10, 0.50, 1.00)] * 20)
    out = compute_obat_marginal(panel, "v", V_GRID)
    assert len(out) == len(V_GRID)
    assert set(out.columns) == {"value", "triggers", "delta_vs_card", "is_card"}
    # Exactly one row is_card (V=1.05 in V_GRID).
    assert int(out["is_card"].sum()) == 1


def test_obat_marginal_v_monotone_non_increasing() -> None:
    """Tighter V should never yield more triggers (sanity)."""
    panel = _panel([(v, 0.50, 1.00) for v in [0.90, 1.00, 1.05, 1.10, 1.20] * 4])
    out = compute_obat_marginal(panel, "v", V_GRID).sort_values("value")
    counts = out["triggers"].tolist()
    assert all(a >= b for a, b in zip(counts, counts[1:], strict=False)), counts


# B. Pairwise heatmap shape ---------------------------------------------------


def test_compute_pairwise_heatmap_shape() -> None:
    panel = _panel([(1.05, 0.40, 1.00)] * 10)
    grid = compute_pairwise_heatmap(panel, "v", V_GRID, "i_lo", I_LO_GRID)
    assert grid.shape == (len(V_GRID), len(I_LO_GRID))


# C. Filter contribution counts sum to total ----------------------------------


def test_filter_contribution_counts_sum_to_total() -> None:
    panel = _panel(
        [
            (1.10, 0.50, 1.00),  # passes all 3
            (1.00, 0.50, 1.00),  # fails vrp only
            (1.10, 0.10, 1.00),  # fails iv only
            (1.10, 0.50, 1.20),  # fails ts only
            (1.00, 0.10, 1.20),  # fails 3 of 3
        ]
    )
    c = compute_filter_contribution(panel)
    tier_sum = (
        c.pass_all_3
        + c.fail_vrp_only
        + c.fail_ivRank_only
        + c.fail_ts_vrp_only
        + c.fail_two_or_more
    )
    assert tier_sum == c.total_rows == 5
    assert c.pass_all_3 == 1
    assert c.fail_vrp_only == 1
    assert c.fail_ivRank_only == 1
    assert c.fail_ts_vrp_only == 1
    assert c.fail_two_or_more == 1


# D. Classifier B1-B5 dispatches ----------------------------------------------


def test_classify_b1_vrp_dominant() -> None:
    """When vrp_adj kills the most 2-of-3 rows, classifier returns B1."""
    # Build a panel where lots of rows are blocked ONLY by vrp_adj.
    rows = [(1.00, 0.50, 1.00)] * 50  # fail vrp only
    rows += [(1.10, 0.50, 1.00)] * 5  # pass all (small)
    rows += [(1.10, 0.10, 1.00)] * 5  # fail iv only
    rows += [(1.10, 0.50, 1.20)] * 5  # fail ts only
    v = classify_band_verdict(_panel(rows))
    assert v.hypothesis == "B1_vrp_dominant"


def test_classify_b2_ivRank_dominant() -> None:
    rows = [(1.10, 0.10, 1.00)] * 50  # fail iv only
    rows += [(1.10, 0.50, 1.00)] * 35  # pass all 3 (above DSR floor → avoids B5)
    rows += [(1.00, 0.50, 1.00)] * 5  # fail vrp only
    rows += [(1.10, 0.50, 1.20)] * 5  # fail ts only
    v = classify_band_verdict(_panel(rows))
    assert v.hypothesis == "B2_ivRank_dominant"


def test_classify_b3_ts_vrp_dominant() -> None:
    rows = [(1.10, 0.50, 1.20)] * 50  # fail ts only
    rows += [(1.10, 0.50, 1.00)] * 35  # pass all 3 (above DSR floor → avoids B5)
    rows += [(1.00, 0.50, 1.00)] * 5  # fail vrp only
    rows += [(1.10, 0.10, 1.00)] * 5  # fail iv only
    v = classify_band_verdict(_panel(rows))
    assert v.hypothesis == "B3_ts_vrp_dominant"


def test_classify_b5_no_safe_calibration() -> None:
    """Every row fails at least one band, even at max loosening."""
    # vrp_adj=0.50 fails every V_GRID value (min V_GRID = 1.00).
    rows = [(0.50, 0.50, 1.00)] * 200
    v = classify_band_verdict(_panel(rows))
    assert v.hypothesis == "B5_no_safe_calibration"
    assert v.candidate is None


def test_classify_b4_joint_binding_when_no_dominant_band() -> None:
    """When fail-only tiers split ~evenly and live triggers are below floor,
    classifier returns B4_joint_binding."""
    # Build a panel where each of the 3 fail-only tiers has 5 rows
    # (no single-band kill dominates by the 50% rule) and only 3 rows
    # pass all 3 (well below DSR_FLOOR).
    rows = [(1.10, 0.50, 1.00)] * 3  # pass all 3 (below DSR_FLOOR)
    rows += [(1.00, 0.50, 1.00)] * 5  # fail vrp only
    rows += [(1.10, 0.10, 1.00)] * 5  # fail iv only
    rows += [(1.10, 0.50, 1.20)] * 5  # fail ts only
    # Some max-loosening reachable rows so we don't fall through to B5.
    rows += [(1.05, 0.40, 1.00)] * 50  # pass under loosened candidate
    v = classify_band_verdict(_panel(rows))
    assert v.hypothesis == "B4_joint_binding"
