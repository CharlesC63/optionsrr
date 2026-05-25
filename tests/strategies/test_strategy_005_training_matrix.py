"""Unit tests for the Strategy 005 TrainingMatrix builder."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from optionsr.pipeline.models import TrainingMatrix
from optionsr.strategies.strategy_005_vrp_ic_index import (
    build_training_matrix,
    synthesize_straddle_paths,
)
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
    PRIMARY_FEATURE_NAMES,
)


def _make_panel(n_dates: int = 40, seed: int = 0) -> pd.DataFrame:
    dates = pd.date_range("2024-01-02", periods=n_dates, freq="B")
    idx = pd.MultiIndex.from_product([dates, ("SPY", "QQQ", "IWM")], names=["trade_date", "ticker"])
    cols = list(PRIMARY_FEATURE_NAMES) + list(META_LABEL_FEATURE_NAMES)
    arr = np.random.default_rng(seed).normal(size=(len(idx), len(cols)))
    return pd.DataFrame(arr, index=idx, columns=cols)


def test_build_training_matrix_returns_expected_shape() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5, seed=7)

    matrix = build_training_matrix(panel, trigger, paths, k_ahead=5)
    assert isinstance(matrix, TrainingMatrix)
    assert matrix.X.shape[0] == len(panel)
    assert matrix.X.shape[1] == len(META_LABEL_FEATURE_NAMES)
    assert list(matrix.X.columns) == list(META_LABEL_FEATURE_NAMES)


def test_labels_in_minus_one_zero_plus_one() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5, seed=11)
    matrix = build_training_matrix(panel, trigger, paths, k_ahead=5, pt_sl=(2.5, 2.5))
    assert set(matrix.y.unique().tolist()).issubset({-1, 0, 1})


def test_events_table_tz_aware_utc_and_columns() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5)
    matrix = build_training_matrix(panel, trigger, paths, k_ahead=5)

    assert list(matrix.events.columns) == ["ticker", "as_of", "t1", "meta_ret", "barrier"]
    assert matrix.events["as_of"].dt.tz is not None
    assert matrix.events["t1"].dt.tz is not None
    # tz-aware UTC: any-row offset is zero.
    sample = matrix.events["as_of"].iloc[0]
    assert sample.utcoffset() == dt.timedelta(0)
    # t1 is k_ahead trading days after as_of (here approximated as k_ahead
    # calendar days per the builder's calendar-day convention).
    delta = (matrix.events["t1"] - matrix.events["as_of"]).iloc[0]
    assert delta == pd.Timedelta(days=5)


def test_weights_sum_positive_and_aligned() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5)
    matrix = build_training_matrix(panel, trigger, paths, k_ahead=5)
    assert len(matrix.w) == len(matrix.X)
    # Sum is non-negative; non-degenerate paths have at least one |ret|>0.
    assert float(matrix.w.sum()) >= 0.0
    # Some weight is non-zero in a non-trivial synthetic.
    assert int((matrix.w > 0).sum()) > 0


def test_zero_trigger_raises() -> None:
    panel = _make_panel()
    trigger = pd.Series(False, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5)
    with pytest.raises(ValueError, match="zero rows"):
        build_training_matrix(panel, trigger, paths, k_ahead=5)


def test_missing_straddle_path_raises() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5).iloc[10:]  # drop some rows
    with pytest.raises(ValueError, match="missing forward path"):
        build_training_matrix(panel, trigger, paths, k_ahead=5)


def test_invalid_k_ahead_raises() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5)
    with pytest.raises(ValueError, match=r"k_ahead"):
        build_training_matrix(panel, trigger, paths, k_ahead=0)


def test_invalid_pt_sl_raises() -> None:
    panel = _make_panel()
    trigger = pd.Series(True, index=panel.index, name="trigger")
    paths = synthesize_straddle_paths(panel.index, k_ahead=5)
    with pytest.raises(ValueError, match=r"pt and sl"):
        build_training_matrix(panel, trigger, paths, k_ahead=5, pt_sl=(0.0, 1.0))
