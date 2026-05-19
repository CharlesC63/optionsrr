"""Stitch tests — phase8.md §6.4 anchors + 3 bonus (PR-J).

Five required anchors:
1. inner-join basics: 3 overlapping (ticker, as_of) → X.shape == (3, 2)
2. NaN drop: inject NaN; row drops post-join; both counters reflect it
3. empty join → ValueError("0 training rows")
4. single-class y → ValueError("single-class labels")
5. sample weights sum is finite + positive; w.min() >= 0

Three bonus (adapter-seam guards):
6. missing feature directory → ValueError before any pyarrow read
7. missing label_name directory → ValueError
8. naive `asof_start` → ValueError("tz-aware")

Tests use the production writers (write_per_ticker, write_labels_partition)
to populate the stores — never raw pq.write_table — so the on-disk shape
matches PR-H/PR-I output exactly.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from optionsr.io.labels_writer import write_labels_partition
from optionsr.io.per_ticker_writer import write_per_ticker
from optionsr.pipeline.models import TrainingMatrix
from optionsr.pipeline.stitch import build_training_matrix

UTC = dt.UTC
LABEL_NAME = "tb_h30m_tp1.5sigma_sl1.0sigma"


# --- Fixtures ----------------------------------------------------------------


@pytest.fixture
def features_root(tmp_path: Path) -> Path:
    return tmp_path / "features"


@pytest.fixture
def labels_root(tmp_path: Path) -> Path:
    return tmp_path / "labels"


@pytest.fixture
def stitch_kwargs(features_root: Path, labels_root: Path) -> dict[str, Any]:
    return {
        "sleeve": "S_FLOW",
        "features": ("f8", "f9"),
        "label_name": LABEL_NAME,
        "tickers": ("AAPL", "MSFT"),
        "asof_start": dt.datetime(2025, 1, 1, tzinfo=UTC),
        "asof_end": dt.datetime(2025, 1, 31, tzinfo=UTC),
        "features_root": features_root,
        "labels_root": labels_root,
    }


# --- Helpers -----------------------------------------------------------------


def _write_feature_row(
    *,
    root: Path,
    sleeve: str,
    feature: str,
    ticker: str,
    as_of: dt.datetime,
    value: float,
) -> None:
    write_per_ticker(
        sleeve=sleeve,
        feature=feature,
        ticker=ticker,
        as_of=as_of,
        value=value,
        root=root,
    )


def _write_labels(
    *,
    root: Path,
    label_name: str,
    ticker: str,
    rows_as_of: Iterable[dt.datetime],
    labels: Iterable[int] | None = None,
    meta_ret: float = 0.005,
) -> None:
    """Write a labels partition for one (ticker, asof_date) bucket."""
    as_of_list = list(rows_as_of)
    if not as_of_list:
        raise ValueError("rows_as_of must be non-empty")
    asof_date = as_of_list[0].astimezone(UTC).date()
    label_seq = list(labels) if labels is not None else [1] * len(as_of_list)
    horizon_s = 1800
    df = pd.DataFrame(
        {
            "ticker": [ticker.upper()] * len(as_of_list),
            "as_of": pd.to_datetime(as_of_list, utc=True),
            "t1": pd.to_datetime(
                [a + dt.timedelta(seconds=horizon_s) for a in as_of_list],
                utc=True,
            ),
            "label": label_seq,
            "pt_touch": [meta_ret if lab == 1 else float("nan") for lab in label_seq],
            "sl_touch": [meta_ret if lab == -1 else float("nan") for lab in label_seq],
            "meta_ret": [meta_ret] * len(as_of_list),
            "sigma_t": [0.01] * len(as_of_list),
            "h_seconds": [horizon_s] * len(as_of_list),
            "label_name": [label_name] * len(as_of_list),
        }
    )
    write_labels_partition(
        label_name=label_name,
        ticker=ticker,
        asof_date=asof_date,
        rows=df,
        root=root,
    )


# --- §6.4 #1 -----------------------------------------------------------------


def test_stitch_inner_join_basic(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]

    # AAPL: 3 (ticker, as_of) rows x 2 features
    aapl_times = [
        dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 31, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 32, tzinfo=UTC),
    ]
    msft_times = [
        dt.datetime(2025, 1, 16, 14, 30, tzinfo=UTC),
        dt.datetime(2025, 1, 16, 14, 31, tzinfo=UTC),
    ]
    # Features written for AAPL x {f8, f9} on all 3 times.
    for t in aapl_times:
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f8",
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f9",
            ticker="AAPL",
            as_of=t,
            value=1e-6,
        )
    # MSFT: feature side has 2 (ticker, as_of) rows, label side only matches 0 →
    # MSFT contributes nothing to the join.
    for t in msft_times:
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f8",
            ticker="MSFT",
            as_of=t,
            value=0.20,
        )
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f9",
            ticker="MSFT",
            as_of=t,
            value=2e-6,
        )

    # Labels: 3 AAPL rows that overlap (ticker, as_of) with the feature side,
    # plus 1 MSFT row with a DIFFERENT as_of (no overlap, no join).
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="AAPL",
        rows_as_of=aapl_times,
        labels=[1, -1, 0],
    )
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="MSFT",
        rows_as_of=[dt.datetime(2025, 1, 17, 14, 0, tzinfo=UTC)],
        labels=[1],
    )

    matrix = build_training_matrix(**stitch_kwargs)
    assert isinstance(matrix, TrainingMatrix)
    assert matrix.X.shape == (3, 2)
    assert list(matrix.X.columns) == ["f8", "f9"]
    assert matrix.y.dtype == "int8"
    assert sorted(matrix.y.unique().tolist()) == [-1, 0, 1]
    assert len(matrix.w) == 3
    assert matrix.report.n_inner_join_rows == 3
    assert matrix.report.n_after_nan_drop == 3
    # `events` is locked to the 5-column shape (PR-J §13.5).
    assert list(matrix.events.columns) == [
        "ticker",
        "as_of",
        "t1",
        "h_seconds",
        "sigma_t",
    ]


# --- §6.4 #2 -----------------------------------------------------------------


def test_stitch_drops_nan_rows(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]

    times = [
        dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 31, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 32, tzinfo=UTC),
    ]
    # f8 for all 3 rows; f9 missing the second row (writer was never called) →
    # post-join the second row's f9 is NaN → dropna(subset=["f8", "f9"]) drops it.
    f9_values = [1e-6, float("nan"), 3e-6]
    for t, v9 in zip(times, f9_values, strict=True):
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f8",
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f9",
            ticker="AAPL",
            as_of=t,
            value=v9,
        )
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="AAPL",
        rows_as_of=times,
        labels=[1, -1, 0],
    )

    matrix = build_training_matrix(**stitch_kwargs)
    assert matrix.report.n_inner_join_rows == 3
    assert matrix.report.n_after_nan_drop == 2
    assert matrix.X.shape == (2, 2)


# --- §6.4 #3 -----------------------------------------------------------------


def test_stitch_raises_on_empty_join(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]

    # Features in Jan 2025 (inside window).
    feat_times = [
        dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 31, tzinfo=UTC),
    ]
    for t in feat_times:
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f8",
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f9",
            ticker="AAPL",
            as_of=t,
            value=1e-6,
        )
    # Labels in Mar 2025 (also inside the test's window? No — the kwargs window
    # is Jan 1..Jan 31. So mar 2025 labels are filtered out by the dataset.)
    # But we need labels under the *_labels* directory at all for guard #3 to
    # pass — write one Jan row at a NON-overlapping as_of for label, AND zero
    # labels in the window OR labels with totally different (ticker, as_of).
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="MSFT",
        rows_as_of=[dt.datetime(2025, 1, 16, 14, 0, tzinfo=UTC)],
        labels=[1],
    )

    with pytest.raises(ValueError, match="0 training rows"):
        build_training_matrix(**stitch_kwargs)


# --- §6.4 #4 -----------------------------------------------------------------


def test_stitch_raises_on_single_class(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]

    times = [
        dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 31, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 32, tzinfo=UTC),
    ]
    for t in times:
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f8",
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f9",
            ticker="AAPL",
            as_of=t,
            value=1e-6,
        )
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="AAPL",
        rows_as_of=times,
        labels=[0, 0, 0],  # single class
    )

    with pytest.raises(ValueError, match="single-class labels"):
        build_training_matrix(**stitch_kwargs)


# --- §6.4 #5 -----------------------------------------------------------------


def test_stitch_sample_weights_sum_finite(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]

    times = [
        dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 31, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 32, tzinfo=UTC),
        dt.datetime(2025, 1, 15, 14, 33, tzinfo=UTC),
    ]
    for t in times:
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f8",
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature="f9",
            ticker="AAPL",
            as_of=t,
            value=1e-6,
        )
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="AAPL",
        rows_as_of=times,
        labels=[1, -1, 1, -1],
        meta_ret=0.012,
    )

    matrix = build_training_matrix(**stitch_kwargs)
    w_sum = float(matrix.w.sum())
    assert pd.notna(w_sum)
    assert w_sum > 0
    assert float(matrix.w.min()) >= 0
    # time_decay(c=0.5) is monotone non-decreasing along sorted index;
    # with positive raw weights, every entry is also positive.
    assert all(matrix.w > 0)


# --- Bonus #6 (adapter-seam guard) -------------------------------------------


def test_stitch_rejects_missing_feature_dir(stitch_kwargs: dict[str, Any]):
    # Write only f8; the requested kwargs ask for ("f8", "f9").
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]
    t = dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC)
    _write_feature_row(
        root=features_root,
        sleeve=sleeve,
        feature="f8",
        ticker="AAPL",
        as_of=t,
        value=0.10,
    )
    # Labels present so the label-dir guard doesn't fire first.
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="AAPL",
        rows_as_of=[t],
        labels=[1],
    )
    with pytest.raises(ValueError, match=r"feature directory not found: S_FLOW/f9"):
        build_training_matrix(**stitch_kwargs)


# --- Bonus #7 ----------------------------------------------------------------


def test_stitch_rejects_missing_label_dir(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    sleeve = stitch_kwargs["sleeve"]
    t = dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC)
    for feat in ("f8", "f9"):
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature=feat,
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
    # labels_root exists but has no `_labels/{label_name}` subdir.
    stitch_kwargs["labels_root"].mkdir(parents=True, exist_ok=True)
    with pytest.raises(ValueError, match=r"label_name directory not found"):
        build_training_matrix(**stitch_kwargs)


# --- Bonus #8 ----------------------------------------------------------------


def test_stitch_rejects_naive_datetime(stitch_kwargs: dict[str, Any]):
    features_root: Path = stitch_kwargs["features_root"]
    labels_root: Path = stitch_kwargs["labels_root"]
    sleeve = stitch_kwargs["sleeve"]
    t = dt.datetime(2025, 1, 15, 14, 30, tzinfo=UTC)
    for feat in ("f8", "f9"):
        _write_feature_row(
            root=features_root,
            sleeve=sleeve,
            feature=feat,
            ticker="AAPL",
            as_of=t,
            value=0.10,
        )
    _write_labels(
        root=labels_root,
        label_name=LABEL_NAME,
        ticker="AAPL",
        rows_as_of=[t],
        labels=[1],
    )

    stitch_kwargs["asof_start"] = dt.datetime(2025, 1, 1)  # naive
    with pytest.raises(ValueError, match="tz-aware"):
        build_training_matrix(**stitch_kwargs)
