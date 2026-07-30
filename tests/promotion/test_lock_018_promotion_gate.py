"""LOCK-018 confluence-grade promotion gate tests."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.promotion import (
    PromotionInputs,
    check_promotion_eligibility,
    load_ship_rule,
)


def _passing_returns(
    seed: int = 42, n: int = 504, mean: float = 0.02, std: float = 0.01
) -> pd.Series:
    """Generate a return series whose DSR clears the 0.95 strict gate."""
    rng = np.random.default_rng(seed)
    arr = rng.normal(loc=mean, scale=std, size=n)
    return pd.Series(arr)


def _failing_dsr_returns(seed: int = 7, n: int = 504) -> pd.Series:
    """Generate a return series whose DSR is <= 0.95 (noise around zero)."""
    rng = np.random.default_rng(seed)
    arr = rng.normal(loc=0.0, scale=0.01, size=n)
    return pd.Series(arr)


def _write_yaml(path: Path, payload: dict) -> Path:
    path.write_text(yaml.safe_dump(payload, sort_keys=False))
    return path


def _good_payload() -> dict:
    return {
        "schema_version": 1,
        "version": "1.0.0",
        "thresholds": {
            "auc_min": 0.55,
            "path_ic_min": 0.04,
            "dsr_min": 0.95,
            "post_cost_sharpe_min": 1.0,
            "history_min_days": 252,
        },
        "cpcv": {"splits": 6, "embargo_pct": 0.01, "min_trades": 30},
        "grade_caps": {
            "single-layer": "current_paper",
            "double-stack": "current_paper",
            "triple-stack": "current_live",
            "quadruple-stack": "current_live",
            "macro-overlay": "current_live",
        },
        "path_ic_exempt_grades": ["macro-overlay"],
    }


@pytest.fixture()
def ship_rule(tmp_path: Path):
    return load_ship_rule(_write_yaml(tmp_path / "ship_rule.yaml", _good_payload()))


def _passing_inputs(grade: str = "triple-stack", **overrides) -> PromotionInputs:
    # history_days=756 (3y) clears the LOCK-025 minBTL guard at the default
    # trial_count=10 (minBTL(10, SR*=1.0) ≈ 625 trading days).
    defaults = dict(
        auc=0.65,
        path_ic=0.08,
        returns=_passing_returns(n=756),
        post_cost_sharpe=1.5,
        trial_count=10,
        confluence_grade=grade,
        history_days=756,
    )
    defaults.update(overrides)
    return PromotionInputs(**defaults)


def test_all_pass_triple_stack_eligible_for_live(ship_rule) -> None:
    result = check_promotion_eligibility(_passing_inputs(), "current_live", ship_rule)
    assert result.eligible is True
    assert result.failures == ()
    assert result.grade_cap == "current_live"


def test_auc_fail_blocks_live(ship_rule) -> None:
    result = check_promotion_eligibility(_passing_inputs(auc=0.50), "current_live", ship_rule)
    assert result.eligible is False
    assert any("AUC" in f for f in result.failures)

    paper = check_promotion_eligibility(_passing_inputs(auc=0.50), "current_paper", ship_rule)
    assert any("AUC" in f for f in paper.failures)


def test_dsr_fail_blocks_live(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(returns=_failing_dsr_returns(), trial_count=200),
        "current_live",
        ship_rule,
    )
    assert result.eligible is False
    assert any("DSR" in f for f in result.failures)


def test_path_ic_fail_blocks_live(ship_rule) -> None:
    result = check_promotion_eligibility(_passing_inputs(path_ic=0.01), "current_live", ship_rule)
    assert result.eligible is False
    assert any("path-IC" in f for f in result.failures)


def test_post_cost_sharpe_fail_blocks_live(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(post_cost_sharpe=0.5), "current_live", ship_rule
    )
    assert result.eligible is False
    assert any("post-cost Sharpe" in f for f in result.failures)


def test_history_under_252_blocks_promotion(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(history_days=100), "current_paper", ship_rule
    )
    assert result.eligible is False
    assert any("history" in f for f in result.failures)


def test_single_layer_capped_at_paper(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(grade="single-layer"), "current_live", ship_rule
    )
    assert result.eligible is False
    assert result.grade_cap == "current_paper"
    assert any("caps at current_paper" in f for f in result.failures)

    paper_ok = check_promotion_eligibility(
        _passing_inputs(grade="single-layer"), "current_paper", ship_rule
    )
    assert paper_ok.eligible is True


def test_double_stack_capped_at_paper(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(grade="double-stack"), "current_live", ship_rule
    )
    assert result.eligible is False
    assert result.grade_cap == "current_paper"
    assert any("caps at current_paper" in f for f in result.failures)


def test_triple_stack_live_eligible_when_all_pass(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(grade="triple-stack"), "current_live", ship_rule
    )
    assert result.eligible is True
    assert result.target_status == "current_live"


def test_macro_overlay_skips_path_ic(ship_rule) -> None:
    # path_ic well below threshold, but grade is exempt.
    result = check_promotion_eligibility(
        _passing_inputs(grade="macro-overlay", path_ic=0.0),
        "current_live",
        ship_rule,
    )
    assert result.eligible is True
    assert all("path-IC" not in f for f in result.failures)

    # AUC still required for macro-overlay.
    auc_fail = check_promotion_eligibility(
        _passing_inputs(grade="macro-overlay", path_ic=0.0, auc=0.40),
        "current_live",
        ship_rule,
    )
    assert auc_fail.eligible is False
    assert any("AUC" in f for f in auc_fail.failures)


def test_load_ship_rule_rejects_missing_required_field(tmp_path: Path) -> None:
    bad = _good_payload()
    del bad["thresholds"]["dsr_min"]
    path = _write_yaml(tmp_path / "ship_rule.yaml", bad)
    with pytest.raises(ValueError, match="dsr_min"):
        load_ship_rule(path)


def test_load_ship_rule_rejects_unknown_status_value(tmp_path: Path) -> None:
    bad = _good_payload()
    bad["grade_caps"]["triple-stack"] = "current_yolo"
    path = _write_yaml(tmp_path / "ship_rule.yaml", bad)
    with pytest.raises(ValueError, match="current_yolo"):
        load_ship_rule(path)


def test_failures_lists_every_failing_metric(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(
            auc=0.40,
            path_ic=0.01,
            post_cost_sharpe=0.5,
            returns=_failing_dsr_returns(),
            trial_count=200,
        ),
        "current_live",
        ship_rule,
    )
    assert result.eligible is False
    joined = " | ".join(result.failures)
    assert "AUC" in joined
    assert "path-IC" in joined
    assert "DSR" in joined
    assert "post-cost Sharpe" in joined


def test_dsr_metric_matches_deflated_sharpe_directly(ship_rule) -> None:
    returns = _passing_returns(seed=123)
    trial_count = 17
    result = check_promotion_eligibility(
        _passing_inputs(returns=returns, trial_count=trial_count),
        "current_live",
        ship_rule,
    )
    expected = float(deflated_sharpe(returns, trial_count))
    assert result.metrics["dsr"] == pytest.approx(expected)


# --- LOCK-025 gate-hardening: minBTL guard + Harvey-Liu haircut ----------------


def test_minbtl_guard_blocks_when_history_too_short_for_trials(ship_rule) -> None:
    """40 trials need ~1208 trading days @ SR*=1.0; 800 days fails minBTL alone."""
    result = check_promotion_eligibility(
        _passing_inputs(trial_count=40, history_days=800),
        "current_live",
        ship_rule,
    )
    assert result.eligible is False
    assert any("minBTL" in f for f in result.failures)
    # minBTL is the SOLE blocker here — the four metrics + 252-floor all pass.
    assert not any("AUC" in f for f in result.failures)
    assert not any("DSR" in f for f in result.failures)
    assert not any("post-cost Sharpe" in f for f in result.failures)
    assert result.metrics["minbtl_required_days"] > 800


def test_minbtl_guard_is_noop_for_single_trial(ship_rule) -> None:
    """trial_count == 1 ⇒ no selection bias ⇒ minBTL 0 ⇒ never blocks."""
    result = check_promotion_eligibility(
        _passing_inputs(trial_count=1, history_days=300),
        "current_live",
        ship_rule,
    )
    assert result.eligible is True
    assert all("minBTL" not in f for f in result.failures)
    assert result.metrics["minbtl_required_days"] == 0.0


def test_haircut_reported_but_never_blocks(ship_rule) -> None:
    """Harvey-Liu haircut is REPORT-ONLY: present in metrics, never a failure."""
    result = check_promotion_eligibility(_passing_inputs(), "current_live", ship_rule)
    assert "haircut_sharpe" in result.metrics
    assert "haircut_ratio" in result.metrics
    assert 0.0 <= result.metrics["haircut_ratio"] <= 1.0
    assert all("haircut" not in f.lower() for f in result.failures)


# --- Phase-0 hygiene: non-finite metric values fail CLOSED ----------------------
# A bare ``NaN < threshold`` comparison is False, so NaN previously PASSED every
# float leg. Mirrors the lib/afml/gates.py idiom (positive assertion conjoined
# with isfinite); the path-IC exemption stays N/A-by-design.


def test_nan_auc_fails_closed(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(auc=float("nan")), "current_live", ship_rule
    )
    assert result.eligible is False
    assert any("AUC" in f and "non-finite" in f for f in result.failures)


def test_inf_auc_fails_closed(ship_rule) -> None:
    """Fail-closed is about finiteness, not sign: +inf AUC is not a pass."""
    result = check_promotion_eligibility(
        _passing_inputs(auc=float("inf")), "current_live", ship_rule
    )
    assert result.eligible is False
    assert any("AUC" in f and "non-finite" in f for f in result.failures)


def test_nan_path_ic_fails_closed_for_non_exempt_grade(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(path_ic=float("nan")), "current_live", ship_rule
    )
    assert result.eligible is False
    assert any("path-IC" in f and "non-finite" in f for f in result.failures)


def test_nan_path_ic_stays_exempt_for_macro_overlay(ship_rule) -> None:
    """Exempt-grade path-IC is N/A-by-design (gates.py doctrine), even when NaN."""
    result = check_promotion_eligibility(
        _passing_inputs(grade="macro-overlay", path_ic=float("nan")),
        "current_live",
        ship_rule,
    )
    assert result.eligible is True
    assert all("path-IC" not in f for f in result.failures)
    # metrics still records the raw value.
    assert math.isnan(result.metrics["path_ic"])


def test_nan_post_cost_sharpe_fails_closed(ship_rule) -> None:
    result = check_promotion_eligibility(
        _passing_inputs(post_cost_sharpe=float("nan")), "current_live", ship_rule
    )
    assert result.eligible is False
    assert any("post-cost Sharpe" in f and "non-finite" in f for f in result.failures)


def test_nan_dsr_fails_closed(ship_rule) -> None:
    """Zero-variance returns → deflated_sharpe returns NaN (documented degeneracy);
    the gate must route that to a failure, never a silent pass."""
    constant = pd.Series([0.01] * 756)
    assert math.isnan(deflated_sharpe(constant, 10))  # reachable, no monkeypatch
    result = check_promotion_eligibility(
        _passing_inputs(returns=constant), "current_live", ship_rule
    )
    assert result.eligible is False
    assert any("DSR" in f and "non-finite" in f for f in result.failures)
    # metrics still records the raw NaN.
    assert math.isnan(result.metrics["dsr"])
