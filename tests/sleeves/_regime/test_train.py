"""Integration test for ``optionsr.sleeves._regime.train`` orchestrator.

We mock out the feature-matrix builder and the artifact-upload / promote
shell-outs so the test runs entirely offline.  The assertion surface is:

* PASS path → upload + promote both fire.
* FAIL path → upload + promote do NOT fire, exit code is 1, train report
  is written with the failing-gate names.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
import yaml

from optionsr.sleeves._regime import features as features_mod
from optionsr.sleeves._regime import train


def test_spec_training_window_start_is_2012() -> None:
    """PR-P.1 retune: training_window.start MUST be 2012-01-01.

    Documented in spec.yaml: 2010-2011 zero-imputation territory forces
    the HMM and the LightGBM twin to model the imputation manifold
    rather than the real-data manifold.  Shifting start to 2012-01-01
    eliminates the worst of this.  In-scope under LOCK-006
    (training_window is configuration, not a pinned hyperparameter).
    """
    spec = yaml.safe_load(train.SPEC_PATH.read_text())
    assert spec["training_window"]["start"] == "2012-01-01", (
        f"spec.yaml training_window.start = {spec['training_window']['start']!r}, "
        "expected '2012-01-01' (PR-P.1 retune)."
    )
    assert spec["training_window"]["end"] == "2026-05-01", (
        f"spec.yaml training_window.end = {spec['training_window']['end']!r}, "
        "expected '2026-05-01'."
    )


def _synthetic_matrix(n: int = 600) -> pd.DataFrame:
    """Build a deterministic 7-column synthetic matrix.

    The matrix is large enough to clear the >= 200 dropna floor and to
    let CPCV produce at least a handful of non-skipped folds.  Schema
    mirrors LOCK-006 7-vector (strategy (b), PR-P.1): x1..x5 +
    x6_gex_available + x7_iv_available.
    """
    rng = np.random.default_rng(0)
    dates = pd.date_range("2020-01-02", periods=n, freq="B")
    df = pd.DataFrame(
        {
            "x1_spy_logret_lag1": rng.normal(0.0, 0.01, n),
            "x2_spy_atm30iv": rng.uniform(0.1, 0.3, n),
            "x3_spy_vix_slope": rng.uniform(-0.5, 0.5, n),
            "x4_spy_gex_total": rng.normal(0, 1e9, n),
            "x5_spy_gex_cp_ratio": rng.uniform(0, 10, n),
            # Flags are constants in steady-state but a constant column
            # makes the HMM's Gaussian covariance degenerate; inject a few
            # 0s into each so std > 0 and Cholesky factorisation succeeds.
            "x6_gex_available": rng.choice([0.0, 1.0], size=n, p=[0.05, 0.95]),
            "x7_iv_available": rng.choice([0.0, 1.0], size=n, p=[0.05, 0.95]),
        },
        index=dates,
    )
    df.index.name = "trade_date"
    return df


@pytest.fixture
def chdir_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_fail_path_does_not_register(chdir_tmp: Path) -> None:
    """If gates fail, no S3 upload, no promote shell-out, exit code 1."""
    fake_matrix = _synthetic_matrix()
    fake_fm = features_mod.FeatureMatrix(df=fake_matrix, spec_version="v0.1.0", coverage={})

    upload_mock = MagicMock()
    promote_mock = MagicMock()

    with (
        patch("optionsr.sleeves._regime.train.features.build_feature_matrix", return_value=fake_fm),
        patch("optionsr.sleeves._regime.train._upload_artifacts", upload_mock),
        patch("optionsr.sleeves._regime.train._register_via_promote", promote_mock),
    ):
        rc = train.main(["--aws-profile", "noop"])

    # Random-feature synthetic matrix → HMM Δlog-lik ≈ 0 → gate fail.
    assert rc == 1
    upload_mock.assert_not_called()
    promote_mock.assert_not_called()

    report_path = chdir_tmp / train.TRAIN_REPORT_PATH
    assert report_path.exists()
    txt = report_path.read_text()
    assert "FAIL" in txt
    assert "LOCK-006" in txt or "gate" in txt.lower()


def test_pass_path_registers(chdir_tmp: Path) -> None:
    """PASS + explicit --promote triggers upload + promote exactly once."""
    fake_matrix = _synthetic_matrix()
    fake_fm = features_mod.FeatureMatrix(df=fake_matrix, spec_version="v0.1.0", coverage={})

    upload_mock = MagicMock(return_value={"hmm.pkl": "deadbeef"})
    promote_mock = MagicMock()

    # Build a TrainResult that satisfies all three gates.  Patch
    # ``run_cpcv`` to bypass the CPCV loop entirely (deterministic + fast).
    fake_fold_table = pd.DataFrame(
        [
            {
                "fold_id": 0,
                "n_train": 400,
                "n_test": 200,
                "hmm_per_bar_improvement_nats": 0.25,
                "lgb_auc": 0.72,
                "lgb_best_threshold": 0.5,
                "hmm_lgb_agreement": 0.81,
            }
        ]
    )
    pass_result = train.TrainResult(
        n_rows=len(fake_matrix),
        n_features=fake_matrix.shape[1],
        n_folds=1,
        coverage={},
        hmm_per_bar_improvement_mean=0.25,
        hmm_per_bar_improvement_min=0.20,
        lgb_auc_mean=0.72,
        lgb_auc_min=0.65,
        agreement_mean=0.81,
        agreement_min=0.74,
        fold_table=fake_fold_table,
    )
    assert pass_result.overall_pass

    def _fake_final_models(_matrix: pd.DataFrame) -> tuple[bytes, bytes, bytes]:
        return b"hmm-bytes", b"lgb-bytes", b"scaler-bytes"

    with (
        patch("optionsr.sleeves._regime.train.features.build_feature_matrix", return_value=fake_fm),
        patch("optionsr.sleeves._regime.train.run_cpcv", return_value=pass_result),
        patch("optionsr.sleeves._regime.train._train_final_models", _fake_final_models),
        patch("optionsr.sleeves._regime.train._upload_artifacts", upload_mock),
        patch("optionsr.sleeves._regime.train._register_via_promote", promote_mock),
    ):
        rc = train.main(["--aws-profile", "noop", "--promote"])

    assert rc == 0
    upload_mock.assert_called_once()
    promote_mock.assert_called_once()


def test_pass_path_default_does_not_promote(chdir_tmp: Path) -> None:
    """Default run (no --promote): gates PASS but NO upload, NO promote.

    LOCK-030 am-001 gates ALL promotion behind the operator.  The regime
    trainer is LOCK-006-exempt infrastructure (PHASE0_RULINGS_2026-07-16.md
    Ruling 5), but that exemption is from the four-metric ship rule, not from
    the operator gate on registry writes — so a bare run is train + report
    only.  Spy the upload + promote seams and assert neither fires.
    """
    fake_matrix = _synthetic_matrix()
    fake_fm = features_mod.FeatureMatrix(df=fake_matrix, spec_version="v0.1.0", coverage={})
    upload_mock = MagicMock(return_value={"hmm.pkl": "deadbeef"})
    promote_mock = MagicMock()
    fake_fold_table = pd.DataFrame()
    pass_result = train.TrainResult(
        n_rows=len(fake_matrix),
        n_features=fake_matrix.shape[1],
        n_folds=0,
        coverage={},
        hmm_per_bar_improvement_mean=0.5,
        hmm_per_bar_improvement_min=0.5,
        lgb_auc_mean=0.7,
        lgb_auc_min=0.7,
        agreement_mean=0.8,
        agreement_min=0.8,
        fold_table=fake_fold_table,
    )
    assert pass_result.overall_pass

    with (
        patch("optionsr.sleeves._regime.train.features.build_feature_matrix", return_value=fake_fm),
        patch("optionsr.sleeves._regime.train.run_cpcv", return_value=pass_result),
        patch(
            "optionsr.sleeves._regime.train._train_final_models",
            return_value=(b"a", b"b", b"c"),
        ),
        patch("optionsr.sleeves._regime.train._upload_artifacts", upload_mock),
        patch("optionsr.sleeves._regime.train._register_via_promote", promote_mock),
    ):
        rc = train.main(["--aws-profile", "noop"])

    assert rc == 0
    upload_mock.assert_not_called()
    promote_mock.assert_not_called()
    # PASS report is still written on the default (report-only) path.
    report_path = chdir_tmp / train.TRAIN_REPORT_PATH
    assert report_path.exists()
    assert "PASS" in report_path.read_text()


def test_pass_path_skip_promote(chdir_tmp: Path) -> None:
    """``--promote --skip-promote`` uploads artifacts but does not invoke promote.py."""
    fake_matrix = _synthetic_matrix()
    fake_fm = features_mod.FeatureMatrix(df=fake_matrix, spec_version="v0.1.0", coverage={})
    upload_mock = MagicMock(return_value={"hmm.pkl": "abc"})
    promote_mock = MagicMock()
    fake_fold_table = pd.DataFrame()
    pass_result = train.TrainResult(
        n_rows=len(fake_matrix),
        n_features=fake_matrix.shape[1],
        n_folds=0,
        coverage={},
        hmm_per_bar_improvement_mean=0.5,
        hmm_per_bar_improvement_min=0.5,
        lgb_auc_mean=0.7,
        lgb_auc_min=0.7,
        agreement_mean=0.8,
        agreement_min=0.8,
        fold_table=fake_fold_table,
    )

    with (
        patch("optionsr.sleeves._regime.train.features.build_feature_matrix", return_value=fake_fm),
        patch("optionsr.sleeves._regime.train.run_cpcv", return_value=pass_result),
        patch(
            "optionsr.sleeves._regime.train._train_final_models",
            return_value=(b"a", b"b", b"c"),
        ),
        patch("optionsr.sleeves._regime.train._upload_artifacts", upload_mock),
        patch("optionsr.sleeves._regime.train._register_via_promote", promote_mock),
    ):
        rc = train.main(["--aws-profile", "noop", "--promote", "--skip-promote"])

    assert rc == 0
    upload_mock.assert_called_once()
    promote_mock.assert_not_called()


def test_upstream_data_unavailable_fail(chdir_tmp: Path) -> None:
    """Tiny matrix (<200 rows after dropna) → upstream-block FAIL report."""
    fake_matrix = _synthetic_matrix(n=50)
    fake_fm = features_mod.FeatureMatrix(
        df=fake_matrix,
        spec_version="v0.1.0",
        coverage={"x2_spy_atm30iv": 0.0, "x3_spy_vix_slope": 0.0},
    )
    with patch(
        "optionsr.sleeves._regime.train.features.build_feature_matrix", return_value=fake_fm
    ):
        rc = train.main(["--aws-profile", "noop"])
    assert rc == 1
    report_path = chdir_tmp / train.TRAIN_REPORT_PATH
    txt = report_path.read_text()
    assert "upstream data unavailable" in txt
