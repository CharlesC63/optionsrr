"""Label generator tests — phase8.md §5.4 anchors + adapter-seam tests (PR-I).

Six §5.4 anchors:
1. synthetic flat-then-up → label=+1, pt_touch ≈ log(1+jump), t1 = touch bar
2. synthetic flat-then-down → label=-1, sl_touch ≈ log(1-jump)
3. flat throughout → label=0, pt_touch / sl_touch NaN, meta_ret ≈ 0
4. last events dropped when as_of + horizon > close.index.max()
5. unsorted events rejected with "sorted"
6. partition path matches `{labels_root}/_labels/{label_name}/ticker=.../asof_date=.../part-000000.parquet`

Two adapter-seam tests:
7. wrapper resolves lib's int ``t_exit`` to the right close-index timestamp
8. wrapper does not pass `min_ret` to the lib (no kwarg; behaviour pinned)

Synthetic 1-minute UTC close series are used throughout — no live data,
no UW snapshots.  Sigma is supplied via ``vol`` (a constant 0.01 Series)
so test fixtures don't depend on sigma_window choices.
"""

from __future__ import annotations

import datetime as dt
import inspect
import math
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from optionsr.pipeline.labels import LabelsReport, generate_labels

UTC = dt.UTC
LABEL_NAME = "tb_h30m_tp1.5sigma_sl1.0sigma"


def _make_close(jump_at_idx: int | None, jump_pct: float, n: int = 60) -> pd.Series:
    """``n``-bar 1-minute UTC close; jump (if any) applied from ``jump_at_idx``."""
    idx = pd.date_range("2026-01-01T14:30:00Z", periods=n, freq="1min", tz=UTC)
    close = pd.Series(100.0, index=idx)
    if jump_at_idx is not None:
        close.iloc[jump_at_idx:] *= 1.0 + jump_pct
    return close


def _const_vol(close: pd.Series, sigma: float = 0.01) -> pd.Series:
    return pd.Series(sigma, index=close.index)


# --- §5.4 #1 -----------------------------------------------------------------


def test_triple_barrier_synthetic_up(tmp_path: Path):
    close = _make_close(jump_at_idx=10, jump_pct=0.03, n=60)
    # Event at idx 0; barriers are ±1 * sigma (sigma=0.01) = ±1% log-return;
    # jump is +3% simple ≈ +2.96% log → pt barrier hit.
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})

    report = generate_labels(
        ticker="AAPL",
        events=events,
        horizon=dt.timedelta(minutes=30),
        pt_sigma=1.0,
        sl_sigma=1.0,
        sigma_window=20,
        label_name=LABEL_NAME,
        labels_root=tmp_path,
        vol=_const_vol(close),
    )
    assert isinstance(report, LabelsReport)
    assert report.n_pt >= 1

    written = next((tmp_path / "_labels" / LABEL_NAME).rglob("part-*.parquet"))
    df = pq.ParquetFile(written).read().to_pandas()

    # Event at the first bar.
    first = df.loc[df["as_of"] == close.index[0]].iloc[0]
    assert first["label"] == 1
    # pt_touch is a log return; jump is +3% simple → log(1.03) ≈ 0.02956.
    assert first["pt_touch"] == pytest.approx(math.log(1.03), rel=1e-3)
    assert math.isnan(first["sl_touch"])
    # t1 lands at the touch bar (idx 10) since the jump fires there.
    assert first["t1"] == close.index[10]


# --- §5.4 #2 -----------------------------------------------------------------


def test_triple_barrier_synthetic_down(tmp_path: Path):
    close = _make_close(jump_at_idx=10, jump_pct=-0.03, n=60)
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    generate_labels(
        ticker="AAPL",
        events=events,
        horizon=dt.timedelta(minutes=30),
        pt_sigma=1.0,
        sl_sigma=1.0,
        sigma_window=20,
        label_name=LABEL_NAME,
        labels_root=tmp_path,
        vol=_const_vol(close),
    )
    written = next((tmp_path / "_labels" / LABEL_NAME).rglob("part-*.parquet"))
    df = pq.ParquetFile(written).read().to_pandas()
    first = df.loc[df["as_of"] == close.index[0]].iloc[0]
    assert first["label"] == -1
    # sl_touch is a log return; jump is -3% simple → log(0.97) ≈ -0.03046.
    assert first["sl_touch"] == pytest.approx(math.log(0.97), rel=1e-3)
    assert math.isnan(first["pt_touch"])


# --- §5.4 #3 -----------------------------------------------------------------


def test_triple_barrier_vertical_only(tmp_path: Path):
    close = _make_close(jump_at_idx=None, jump_pct=0.0, n=60)
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    generate_labels(
        ticker="AAPL",
        events=events,
        horizon=dt.timedelta(minutes=30),
        pt_sigma=1.0,
        sl_sigma=1.0,
        sigma_window=20,
        label_name=LABEL_NAME,
        labels_root=tmp_path,
        vol=_const_vol(close),
    )
    written = next((tmp_path / "_labels" / LABEL_NAME).rglob("part-*.parquet"))
    df = pq.ParquetFile(written).read().to_pandas()
    first = df.loc[df["as_of"] == close.index[0]].iloc[0]
    assert first["label"] == 0
    assert math.isnan(first["pt_touch"])
    assert math.isnan(first["sl_touch"])
    assert first["meta_ret"] == pytest.approx(0.0, abs=1e-12)


# --- §5.4 #4 -----------------------------------------------------------------


def test_label_drops_events_past_horizon_edge(tmp_path: Path):
    close = _make_close(jump_at_idx=None, jump_pct=0.0, n=60)
    # Build events at every bar; horizon=30min means the last 30 bars get
    # dropped (their as_of + 30min exceeds the final bar timestamp).
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    report = generate_labels(
        ticker="AAPL",
        events=events,
        horizon=dt.timedelta(minutes=30),
        pt_sigma=1.0,
        sl_sigma=1.0,
        sigma_window=20,
        label_name=LABEL_NAME,
        labels_root=tmp_path,
        vol=_const_vol(close),
    )
    assert report.n_events_in == 60
    # Bars 0..29 keep (their +30min lands at bar 30..59); bars 30..59 drop.
    assert report.n_events_after_horizon_drop == 30
    assert report.n_labels_written == 30

    written = next((tmp_path / "_labels" / LABEL_NAME).rglob("part-*.parquet"))
    df = pq.ParquetFile(written).read().to_pandas()
    assert len(df) == 30


# --- §5.4 #5 -----------------------------------------------------------------


def test_label_rejects_unsorted_events(tmp_path: Path):
    close = _make_close(jump_at_idx=None, jump_pct=0.0, n=10)
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    events = events.iloc[::-1].reset_index(drop=True)  # reverse-sorted
    with pytest.raises(ValueError, match="sorted"):
        generate_labels(
            ticker="AAPL",
            events=events,
            horizon=dt.timedelta(minutes=5),
            pt_sigma=1.0,
            sl_sigma=1.0,
            sigma_window=2,
            label_name=LABEL_NAME,
            labels_root=tmp_path,
            vol=_const_vol(close),
        )


# --- §5.4 #6 -----------------------------------------------------------------


def test_label_partition_layout(tmp_path: Path):
    close = _make_close(jump_at_idx=10, jump_pct=0.03, n=60)
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    generate_labels(
        ticker="aapl",  # lowercase — writer should upper-case
        events=events,
        horizon=dt.timedelta(minutes=30),
        pt_sigma=1.0,
        sl_sigma=1.0,
        sigma_window=20,
        label_name=LABEL_NAME,
        labels_root=tmp_path,
        vol=_const_vol(close),
    )
    expected = (
        tmp_path
        / "_labels"
        / LABEL_NAME
        / "ticker=AAPL"
        / "asof_date=2026-01-01"
        / "part-000000.parquet"
    )
    assert expected.exists(), (
        f"missing {expected.relative_to(tmp_path)}; "
        f"got tree: {sorted(p.relative_to(tmp_path) for p in tmp_path.rglob('*'))}"
    )


# --- Adapter-seam #7 ---------------------------------------------------------


def test_wrapper_converts_t_exit_to_t1_timestamp(tmp_path: Path):
    # Build a close where the pt barrier (1% above) is touched exactly at
    # bar offset 10 — so the lib's t_exit=10, and the wrapper must resolve
    # t1 = close.index[event_position + 10].
    close = _make_close(jump_at_idx=10, jump_pct=0.05, n=60)
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    generate_labels(
        ticker="AAPL",
        events=events,
        horizon=dt.timedelta(minutes=30),
        pt_sigma=1.0,
        sl_sigma=1.0,
        sigma_window=20,
        label_name=LABEL_NAME,
        labels_root=tmp_path,
        vol=_const_vol(close),
    )
    written = next((tmp_path / "_labels" / LABEL_NAME).rglob("part-*.parquet"))
    df = pq.ParquetFile(written).read().to_pandas()
    first = df.loc[df["as_of"] == close.index[0]].iloc[0]
    # Event at bar 0; t_exit==10 → t1 == close.index[10].
    assert first["t1"] == close.index[10]


# --- Adapter-seam #8 ---------------------------------------------------------


def test_generate_labels_does_not_accept_min_ret_kwarg():
    """phase8.md §5.1's sketch mentions ``min_ret=0.0``; the AFML lib does
    not expose it.  Pin that ``generate_labels`` doesn't forward such a
    kwarg either — passing it MUST raise ``TypeError`` from Python.
    """
    sig = inspect.signature(generate_labels)
    assert "min_ret" not in sig.parameters, (
        "generate_labels must not introduce a min_ret kwarg "
        "(phase8.md §5.1 sketch drifted from lib API)"
    )

    close = _make_close(jump_at_idx=None, jump_pct=0.0, n=10)
    events = pd.DataFrame({"as_of": close.index, "close": close.to_numpy()})
    with pytest.raises(TypeError, match="unexpected keyword argument 'min_ret'"):
        generate_labels(  # type: ignore[call-arg]
            ticker="AAPL",
            events=events,
            horizon=dt.timedelta(minutes=2),
            pt_sigma=1.0,
            sl_sigma=1.0,
            sigma_window=2,
            label_name=LABEL_NAME,
            labels_root=Path("/tmp/unused"),
            vol=_const_vol(close),
            min_ret=0.0,
        )
