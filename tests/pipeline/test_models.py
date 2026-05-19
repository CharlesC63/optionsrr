"""Phase-8 pipeline report models (PR-G).

Covers:
1. tz-aware UTC enforcement on datetime fields
2. ``BackfillReport`` counts-balance model validator
3. ``ShipMetricsReport`` JSON round-trip (the §3.4 contract)
4. ``BackfillReport.failures`` length cap (max 100)
5. ``TrainingMatrix`` accepts pandas objects
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pandas as pd
import pytest
from pydantic import ValidationError

from optionsr.pipeline.models import (
    BackfillFailure,
    BackfillReport,
    FoldResult,
    ShipMetricsReport,
    ShipRuleDecision,
    ShipRuleMetrics,
    StitchReport,
    TrainingMatrix,
    WalkForwardReport,
)


def _valid_backfill_kwargs(**overrides):
    base = dict(
        sleeve="S_FLOW",
        feature="f8",
        ticker="AAPL",
        start=datetime(2024, 1, 4, 14, 30, tzinfo=UTC),
        end=datetime(2024, 1, 4, 15, 30, tzinfo=UTC),
        step_seconds=900,
        n_attempted=4,
        n_written=3,
        n_skipped_existing=0,
        n_failed=1,
        failures=[
            BackfillFailure(
                as_of=datetime(2024, 1, 4, 14, 45, tzinfo=UTC),
                exception_class="KeyError",
                exception_message="missing spot at 14:45",
            )
        ],
        overflow_count=0,
        elapsed_seconds=2.5,
    )
    base.update(overrides)
    return base


# --- §4.2 BackfillReport ---------------------------------------------


def test_backfill_report_accepts_valid_utc():
    report = BackfillReport(**_valid_backfill_kwargs())
    assert report.sleeve == "S_FLOW"
    assert report.start.tzinfo is UTC
    assert len(report.failures) == 1


def test_backfill_report_rejects_naive_start():
    naive = datetime(2024, 1, 4, 14, 30)
    with pytest.raises(ValidationError, match="tz-aware UTC"):
        BackfillReport(**_valid_backfill_kwargs(start=naive))


def test_backfill_report_rejects_non_utc_offset():
    eastern = timezone(timedelta(hours=-5))
    with pytest.raises(ValidationError, match="tz-aware UTC"):
        BackfillReport(**_valid_backfill_kwargs(start=datetime(2024, 1, 4, 9, 30, tzinfo=eastern)))


def test_backfill_failure_rejects_naive_as_of():
    with pytest.raises(ValidationError, match="tz-aware UTC"):
        BackfillFailure(
            as_of=datetime(2024, 1, 4, 14, 45),
            exception_class="KeyError",
            exception_message="boom",
        )


def test_backfill_report_validator_balances_counts():
    # n_attempted=10 but the breakdown sums to 9 → must raise.
    with pytest.raises(ValidationError, match="n_attempted must equal"):
        BackfillReport(
            **_valid_backfill_kwargs(
                n_attempted=10,
                n_written=3,
                n_skipped_existing=4,
                n_failed=2,
                overflow_count=0,
                failures=[],
            )
        )


def test_backfill_report_counts_balance_with_overflow():
    # Overflow counts toward n_attempted even though it's not in failures.
    report = BackfillReport(
        **_valid_backfill_kwargs(
            n_attempted=105,
            n_written=0,
            n_skipped_existing=0,
            n_failed=5,
            overflow_count=100,
            failures=[
                BackfillFailure(
                    as_of=datetime(2024, 1, 4, 14, 45, tzinfo=UTC),
                    exception_class="KeyError",
                    exception_message="boom",
                )
            ]
            * 5,
        )
    )
    assert report.overflow_count == 100
    assert report.n_failed == 5


def test_backfill_report_failures_capped_at_100():
    failures = [
        BackfillFailure(
            as_of=datetime(2024, 1, 4, 14, 45, tzinfo=UTC),
            exception_class="KeyError",
            exception_message=f"row {i}",
        )
        for i in range(101)
    ]
    with pytest.raises(ValidationError, match="at most 100"):
        BackfillReport(
            **_valid_backfill_kwargs(
                n_attempted=101,
                n_written=0,
                n_skipped_existing=0,
                n_failed=101,
                overflow_count=0,
                failures=failures,
            )
        )


# --- §6.2 StitchReport -----------------------------------------------


def test_stitch_report_fields_match_phase8_section_6_2():
    report = StitchReport(
        n_features_pre_join=100,
        n_labels_pre_join=80,
        n_inner_join_rows=70,
        n_after_nan_drop=65,
    )
    assert report.n_after_nan_drop == 65


# --- §3.3 / §6.1 TrainingMatrix --------------------------------------


def test_training_matrix_accepts_pandas_objects():
    # `X` follows AFML / scikit-learn convention (design matrix); silence ruff N806.
    X = pd.DataFrame({"f8": [0.1, 0.2, 0.3], "f9": [1e-6, 2e-6, 3e-6]})  # noqa: N806
    y = pd.Series([0, 1, -1])
    w = pd.Series([1.0, 1.0, 1.0])
    events = pd.DataFrame(
        {"t1": pd.to_datetime(["2024-01-04", "2024-01-05", "2024-01-06"], utc=True)}
    )
    report = StitchReport(
        n_features_pre_join=3,
        n_labels_pre_join=3,
        n_inner_join_rows=3,
        n_after_nan_drop=3,
    )
    matrix = TrainingMatrix(X=X, y=y, w=w, events=events, report=report)
    assert matrix.X.shape == (3, 2)
    assert matrix.y.tolist() == [0, 1, -1]
    assert matrix.report.n_inner_join_rows == 3


# --- §7.3 WalkForwardReport ------------------------------------------


def test_walk_forward_report_rejects_test_groups_ge_groups():
    with pytest.raises(ValidationError, match="must be <"):
        WalkForwardReport(
            n_groups=6,
            n_test_groups=6,
            embargo_pct=0.01,
            fold_results=[FoldResult(fold_idx=0, n_train=10, n_test=2, auc=0.6)],
            paths=[[0]],
            oos_predictions=pd.Series([0.5, 0.5]),
            fold_sharpes=[1.0],
            n_trials=1,
        )


# --- §3.4 / §8.2 ShipMetricsReport -----------------------------------


def _valid_ship_report() -> ShipMetricsReport:
    return ShipMetricsReport(
        sleeve="S_FLOW_meta",
        git_sha="1b9821c0000000000000000000000000000000",
        as_of=datetime(2026, 5, 18, 23, 59, 16, tzinfo=UTC),
        n_train_events=12345,
        n_test_events=4321,
        cpcv_n_groups=6,
        cpcv_n_test_groups=2,
        embargo_pct=0.01,
        n_trials=1,
        metrics=ShipRuleMetrics(
            auc=0.582,
            path_ic=0.051,
            dsr=0.974,
            sharpe_post_cost=1.18,
        ),
        ship_rule=ShipRuleDecision(
            mode="hard",
            auc_threshold=0.55,
            path_ic_threshold=0.04,
            dsr_threshold=0.95,
            sharpe_threshold=1.0,
            cost_bps=5.0,
            passed=True,
            blocking_failures=[],
        ),
    )


def test_ship_metrics_report_json_round_trip():
    original = _valid_ship_report()
    blob = original.model_dump_json()
    restored = ShipMetricsReport.model_validate_json(blob)
    assert restored == original
    # Confirm the JSON shape matches phase8.md §3.4 keys.
    payload = restored.model_dump(mode="json")
    assert set(payload.keys()) == {
        "sleeve",
        "git_sha",
        "as_of",
        "n_train_events",
        "n_test_events",
        "cpcv_n_groups",
        "cpcv_n_test_groups",
        "embargo_pct",
        "n_trials",
        "metrics",
        "ship_rule",
    }
    assert set(payload["metrics"].keys()) == {"auc", "path_ic", "dsr", "sharpe_post_cost"}
    assert set(payload["ship_rule"].keys()) == {
        "mode",
        "auc_threshold",
        "path_ic_threshold",
        "dsr_threshold",
        "sharpe_threshold",
        "cost_bps",
        "passed",
        "blocking_failures",
    }


def test_ship_metrics_report_rejects_naive_as_of():
    with pytest.raises(ValidationError, match="tz-aware UTC"):
        ShipMetricsReport(
            sleeve="S_FLOW_meta",
            git_sha="abc123",
            as_of=datetime(2026, 5, 18, 23, 59, 16),
            n_train_events=1,
            n_test_events=1,
            cpcv_n_groups=6,
            cpcv_n_test_groups=2,
            embargo_pct=0.01,
            n_trials=1,
            metrics=ShipRuleMetrics(auc=0.6, path_ic=0.05, dsr=0.97, sharpe_post_cost=1.2),
            ship_rule=ShipRuleDecision(
                mode="hard",
                auc_threshold=0.55,
                path_ic_threshold=0.04,
                dsr_threshold=0.95,
                sharpe_threshold=1.0,
                cost_bps=5.0,
                passed=True,
            ),
        )


def test_ship_rule_decision_rejects_unknown_mode():
    with pytest.raises(ValidationError):
        ShipRuleDecision(
            mode="medium",  # type: ignore[arg-type]
            auc_threshold=0.55,
            path_ic_threshold=0.04,
            dsr_threshold=0.95,
            sharpe_threshold=1.0,
            cost_bps=5.0,
            passed=True,
        )
