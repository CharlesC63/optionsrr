"""PR-N — Phase-8 ship-metrics CLI tests.

Replaces the PR-M stub-contract tests in test_compute_ship_metrics_stub.py.

Test surface per PR-N.md §5 (7 tests):
  1. test_default_mode_hard_writes_report
  2. test_explicit_mode_soft_writes_soft_marker
  3. test_strict_exits_1_on_failed_ship_rule
  4. test_strict_exits_0_on_passed_ship_rule
  5. test_out_json_matches_ship_metrics_report_schema
  6. test_unknown_args_tolerated
  7. test_missing_sleeve_arg_errors

Tests 1, 2, 5, 6: end-to-end via subprocess + synthetic chain
(synthetic_data_roots fixture).
Tests 3, 4: in-process via monkeypatch on compute_ship_metrics
(deterministic pass/fail control — the synthetic chain's noisy alpha
makes pinning ship_rule.passed flaky; the CLI's --strict exit-code
branch is the unit under test).
Test 7: argparse smoke test, no chain.

§5 #2 path correction: ``cost_bps`` lives under ``ship_rule``, not
``metrics``, per the ShipMetricsReport schema.  PR-N.md §17 ("the code
wins") — this test follows the runtime schema.

Aggregator-level guards (length match, single-class AUC, n_trials,
cost_bps, mode-invalid) live in tests/pipeline/test_ship_metrics.py per
phase8.md §8.4 — not duplicated here.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from optionsr.pipeline.models import (
    ShipMetricsReport,
    ShipRuleDecision,
    ShipRuleMetrics,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CLI = _REPO_ROOT / "scripts" / "compute_ship_metrics.py"


def _load_cli_module():
    """Import scripts/compute_ship_metrics.py as a module for monkeypatching."""
    spec = importlib.util.spec_from_file_location("compute_ship_metrics_cli", _CLI)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _run_cli(
    *extra_args: str,
    features_root: Path,
    labels_root: Path,
    out_path: Path,
) -> subprocess.CompletedProcess[str]:
    """Subprocess-invoke the CLI against the synthetic-data roots."""
    return subprocess.run(
        [
            sys.executable,
            str(_CLI),
            "--sleeve",
            "S_FLOW_meta",
            "--features-root",
            str(features_root),
            "--labels-root",
            str(labels_root),
            "--tickers",
            "AAPL,MSFT",
            "--out",
            str(out_path),
            *extra_args,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def _build_report(*, sleeve: str, passed: bool, mode: str = "soft") -> ShipMetricsReport:
    """Build a deterministic ShipMetricsReport with controlled pass/fail."""
    dsr_threshold = 0.5 if mode == "soft" else 0.95
    cost_bps = 0.0 if mode == "soft" else 5.0
    return ShipMetricsReport(
        sleeve=sleeve,
        git_sha="0" * 40,
        as_of=dt.datetime.now(dt.UTC),
        n_train_events=100,
        n_test_events=50,
        cpcv_n_groups=6,
        cpcv_n_test_groups=2,
        embargo_pct=0.01,
        n_trials=1,
        metrics=ShipRuleMetrics(auc=0.6, path_ic=0.05, dsr=0.8, sharpe_post_cost=1.5),
        ship_rule=ShipRuleDecision(
            mode=mode,  # type: ignore[arg-type]
            auc_threshold=0.55,
            path_ic_threshold=0.04,
            dsr_threshold=dsr_threshold,
            sharpe_threshold=1.0,
            cost_bps=cost_bps,
            passed=passed,
            blocking_failures=[] if passed else ["AUC<0.55"],
        ),
    )


# --- §5 #1 -------------------------------------------------------------------


def test_default_mode_hard_writes_report(synthetic_data_roots: tuple[Path, Path], tmp_path: Path):
    features_root, labels_root = synthetic_data_roots
    out_path = tmp_path / "ship.json"
    result = _run_cli(features_root=features_root, labels_root=labels_root, out_path=out_path)
    assert result.returncode == 0, f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    assert out_path.exists()
    payload = json.loads(out_path.read_text())
    assert payload["sleeve"] == "S_FLOW_meta"
    assert payload["ship_rule"]["mode"] == "hard"


# --- §5 #2 -------------------------------------------------------------------


def test_explicit_mode_soft_writes_soft_marker(
    synthetic_data_roots: tuple[Path, Path], tmp_path: Path
):
    features_root, labels_root = synthetic_data_roots
    out_path = tmp_path / "ship.json"
    result = _run_cli(
        "--mode",
        "soft",
        features_root=features_root,
        labels_root=labels_root,
        out_path=out_path,
    )
    assert result.returncode == 0, f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    payload = json.loads(out_path.read_text())
    assert payload["ship_rule"]["mode"] == "soft"
    assert payload["ship_rule"]["dsr_threshold"] == 0.5
    # §17 lock: cost_bps lives under ship_rule, not metrics.
    assert payload["ship_rule"]["cost_bps"] == 0.0


# --- §5 #3 -------------------------------------------------------------------


def test_strict_exits_1_on_failed_ship_rule(
    synthetic_data_roots: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """--strict + ship_rule.passed=False → exit 1, JSON still written."""
    features_root, labels_root = synthetic_data_roots
    out_path = tmp_path / "ship.json"
    cli = _load_cli_module()
    monkeypatch.setattr(
        cli,
        "compute_ship_metrics",
        lambda **kwargs: _build_report(sleeve=kwargs["sleeve"], passed=False, mode=kwargs["mode"]),
    )
    rc = cli.main(
        [
            "--sleeve",
            "S_FLOW_meta",
            "--features-root",
            str(features_root),
            "--labels-root",
            str(labels_root),
            "--tickers",
            "AAPL,MSFT",
            "--out",
            str(out_path),
            "--strict",
            "--mode",
            "soft",
        ]
    )
    assert rc == 1
    assert out_path.exists()
    payload = json.loads(out_path.read_text())
    assert payload["ship_rule"]["passed"] is False


# --- §5 #4 -------------------------------------------------------------------


def test_strict_exits_0_on_passed_ship_rule(
    synthetic_data_roots: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """--strict + ship_rule.passed=True → exit 0."""
    features_root, labels_root = synthetic_data_roots
    out_path = tmp_path / "ship.json"
    cli = _load_cli_module()
    monkeypatch.setattr(
        cli,
        "compute_ship_metrics",
        lambda **kwargs: _build_report(sleeve=kwargs["sleeve"], passed=True, mode=kwargs["mode"]),
    )
    rc = cli.main(
        [
            "--sleeve",
            "S_FLOW_meta",
            "--features-root",
            str(features_root),
            "--labels-root",
            str(labels_root),
            "--tickers",
            "AAPL,MSFT",
            "--out",
            str(out_path),
            "--strict",
            "--mode",
            "soft",
        ]
    )
    assert rc == 0
    assert out_path.exists()
    payload = json.loads(out_path.read_text())
    assert payload["ship_rule"]["passed"] is True


# --- §5 #5 -------------------------------------------------------------------


def test_out_json_matches_ship_metrics_report_schema(
    synthetic_data_roots: tuple[Path, Path], tmp_path: Path
):
    """Out JSON top-level keys == ShipMetricsReport.model_fields keys."""
    features_root, labels_root = synthetic_data_roots
    out_path = tmp_path / "ship.json"
    result = _run_cli(features_root=features_root, labels_root=labels_root, out_path=out_path)
    assert result.returncode == 0, f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    payload = json.loads(out_path.read_text())
    expected = set(ShipMetricsReport.model_fields.keys())
    actual = set(payload.keys())
    assert actual == expected, f"missing={expected - actual}, extra={actual - expected}"


# --- §5 #6 -------------------------------------------------------------------


def test_unknown_args_tolerated(synthetic_data_roots: tuple[Path, Path], tmp_path: Path):
    """§13.9 lock: unknown args silently dropped, not an error."""
    features_root, labels_root = synthetic_data_roots
    out_path = tmp_path / "ship.json"
    result = _run_cli(
        "--future-flag-not-yet-supported",
        "value",
        features_root=features_root,
        labels_root=labels_root,
        out_path=out_path,
    )
    assert result.returncode == 0, f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
    assert out_path.exists()


# --- §5 #7 -------------------------------------------------------------------


def test_missing_sleeve_arg_errors(tmp_path: Path):
    """argparse missing-required convention: exit 2, no JSON written."""
    out_path = tmp_path / "ship.json"
    result = subprocess.run(
        [sys.executable, str(_CLI), "--out", str(out_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert not out_path.exists()
