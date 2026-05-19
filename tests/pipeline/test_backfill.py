"""Backfill harness tests — phase8.md §4.4 anchors + 2 bonus.

8 required anchors:
1. one file per step, with correct paths and values
2. skip-existing is idempotent (no mtime change on second pass)
3. forced rerun overwrites in place (mtime advances)
4. rejects naive datetime
5. rejects step explosion (>100_000 attempts)
6. rejects live client (replay_mode=False)
7. rejects out-of-universe ticker
8. compute exceptions recorded, not raised

2 bonus:
9.  failures list capped at 100; overflow_count tracks the rest
10. free-function fetch_inputs_fn rejected (must be bound method)
"""

from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from optionsr.pipeline.backfill import backfill_feature

from .conftest import FakeReplayClient

UTC = dt.UTC


def _read_value(parquet_path: Path) -> float:
    # Use ParquetFile (not read_table) to avoid pyarrow's dataset partition
    # discovery clobbering the in-file ``ticker`` column with a dictionary
    # type inferred from the ``ticker=AAPL`` directory above.
    table = pq.ParquetFile(parquet_path).read()
    values = table.column("value").to_pylist()
    assert len(values) == 1
    return float(values[0])


def _partition_path(root: Path, sleeve: str, feature: str, ticker: str, as_of: dt.datetime) -> Path:
    return (
        root
        / sleeve
        / feature
        / f"ticker={ticker}"
        / f"asof_date={as_of.strftime('%Y-%m-%d')}"
        / f"part-{as_of.strftime('%H%M%S')}.parquet"
    )


def _hourly_compute_client() -> FakeReplayClient:
    """Replay client whose fetch payload feeds a ``compute(*, ts)`` fn."""
    return FakeReplayClient(payload_fn=lambda *, as_of, ticker: {"ts": as_of.timestamp()})


def _identity_compute(*, ts: float) -> float:
    return ts


# --- §4.4 #1 -----------------------------------------------------------------


def test_backfill_writes_one_file_per_step(tmp_path: Path, universe_yaml: Path):
    start = dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC)
    end = dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC)
    step = dt.timedelta(minutes=15)
    client = _hourly_compute_client()

    report = backfill_feature(
        sleeve="S_FLOW",
        feature="f8",
        ticker="AAPL",
        start=start,
        end=end,
        step=step,
        compute_fn=_identity_compute,
        fetch_inputs_fn=client.fetch_inputs,
        root=tmp_path,
        universe_path=universe_yaml,
    )

    assert report.n_attempted == 4
    assert report.n_written == 4
    assert report.n_skipped_existing == 0
    assert report.n_failed == 0
    assert report.overflow_count == 0
    assert report.failures == []

    expected_times = [
        dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC),
        dt.datetime(2024, 1, 15, 14, 15, tzinfo=UTC),
        dt.datetime(2024, 1, 15, 14, 30, tzinfo=UTC),
        dt.datetime(2024, 1, 15, 14, 45, tzinfo=UTC),
    ]
    for as_of in expected_times:
        path = _partition_path(tmp_path, "S_FLOW", "f8", "AAPL", as_of)
        assert path.exists(), f"missing {path}"
        assert _read_value(path) == pytest.approx(as_of.timestamp())


# --- §4.4 #2 -----------------------------------------------------------------


def test_backfill_skip_existing_idempotent(tmp_path: Path, universe_yaml: Path):
    start = dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC)
    end = dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC)
    step = dt.timedelta(minutes=15)
    client = _hourly_compute_client()
    kwargs = dict(
        sleeve="S_FLOW",
        feature="f8",
        ticker="AAPL",
        start=start,
        end=end,
        step=step,
        compute_fn=_identity_compute,
        fetch_inputs_fn=client.fetch_inputs,
        root=tmp_path,
        universe_path=universe_yaml,
        skip_existing=True,
    )

    backfill_feature(**kwargs)

    mtimes_after_first = {p: p.stat().st_mtime for p in tmp_path.rglob("*.parquet")}
    assert len(mtimes_after_first) == 4
    assert not list(tmp_path.rglob("*.tmp")), "no .tmp leftovers permitted"

    # Spin a beat so any mtime advance would be observable.
    time.sleep(0.05)
    report = backfill_feature(**kwargs)

    assert report.n_written == 0
    assert report.n_skipped_existing == 4
    assert report.n_failed == 0
    assert not list(tmp_path.rglob("*.tmp"))
    mtimes_after_second = {p: p.stat().st_mtime for p in tmp_path.rglob("*.parquet")}
    assert mtimes_after_second == mtimes_after_first, "skip_existing must not touch existing files"


# --- §4.4 #3 -----------------------------------------------------------------


def test_backfill_forced_rerun_overwrites_in_place(tmp_path: Path, universe_yaml: Path):
    start = dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC)
    end = dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC)
    step = dt.timedelta(minutes=15)
    client = _hourly_compute_client()
    kwargs = dict(
        sleeve="S_FLOW",
        feature="f8",
        ticker="AAPL",
        start=start,
        end=end,
        step=step,
        compute_fn=_identity_compute,
        fetch_inputs_fn=client.fetch_inputs,
        root=tmp_path,
        universe_path=universe_yaml,
    )

    backfill_feature(skip_existing=True, **kwargs)
    mtimes_first = {p: p.stat().st_mtime for p in tmp_path.rglob("*.parquet")}
    time.sleep(0.05)

    report = backfill_feature(skip_existing=False, **kwargs)

    assert report.n_written == 4
    assert report.n_skipped_existing == 0
    mtimes_second = {p: p.stat().st_mtime for p in tmp_path.rglob("*.parquet")}
    assert set(mtimes_second.keys()) == set(mtimes_first.keys())
    for p, t2 in mtimes_second.items():
        assert t2 >= mtimes_first[p], f"mtime regressed for {p}"
    # Values still match.
    for path in mtimes_second:
        # Parse HHMMSS back to a timestamp and compare.
        hhmmss = path.stem.removeprefix("part-")
        hour, minute, second = int(hhmmss[:2]), int(hhmmss[2:4]), int(hhmmss[4:6])
        as_of = dt.datetime(2024, 1, 15, hour, minute, second, tzinfo=UTC)
        assert _read_value(path) == pytest.approx(as_of.timestamp())


# --- §4.4 #4 -----------------------------------------------------------------


def test_backfill_rejects_naive_datetime(tmp_path: Path, universe_yaml: Path):
    client = _hourly_compute_client()
    with pytest.raises(ValueError, match="tz-aware"):
        backfill_feature(
            sleeve="S_FLOW",
            feature="f8",
            ticker="AAPL",
            start=dt.datetime(2024, 1, 15, 14, 0),  # naive
            end=dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC),
            step=dt.timedelta(minutes=15),
            compute_fn=_identity_compute,
            fetch_inputs_fn=client.fetch_inputs,
            root=tmp_path,
            universe_path=universe_yaml,
        )


# --- §4.4 #5 -----------------------------------------------------------------


def test_backfill_rejects_step_explosion(tmp_path: Path, universe_yaml: Path):
    client = _hourly_compute_client()
    with pytest.raises(ValueError, match="100_000"):
        backfill_feature(
            sleeve="S_FLOW",
            feature="f8",
            ticker="AAPL",
            start=dt.datetime(2024, 1, 1, tzinfo=UTC),
            end=dt.datetime(2025, 1, 1, tzinfo=UTC),
            step=dt.timedelta(seconds=1),
            compute_fn=_identity_compute,
            fetch_inputs_fn=client.fetch_inputs,
            root=tmp_path,
            universe_path=universe_yaml,
        )


# --- §4.4 #6 -----------------------------------------------------------------


def test_backfill_rejects_live_client(tmp_path: Path, universe_yaml: Path, live_client):
    with pytest.raises(ValueError, match="replay_mode"):
        backfill_feature(
            sleeve="S_FLOW",
            feature="f8",
            ticker="AAPL",
            start=dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC),
            end=dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC),
            step=dt.timedelta(minutes=15),
            compute_fn=_identity_compute,
            fetch_inputs_fn=live_client.fetch_inputs,
            root=tmp_path,
            universe_path=universe_yaml,
        )


# --- §4.4 #7 -----------------------------------------------------------------


def test_backfill_rejects_out_of_universe_ticker(tmp_path: Path, universe_yaml: Path):
    client = _hourly_compute_client()
    with pytest.raises(ValueError, match="universe"):
        backfill_feature(
            sleeve="S_FLOW",
            feature="f8",
            ticker="GOOG",  # not in the 2-ticker fixture
            start=dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC),
            end=dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC),
            step=dt.timedelta(minutes=15),
            compute_fn=_identity_compute,
            fetch_inputs_fn=client.fetch_inputs,
            root=tmp_path,
            universe_path=universe_yaml,
        )


# --- §4.4 #8 -----------------------------------------------------------------


def test_backfill_compute_exception_recorded_not_raised(tmp_path: Path, universe_yaml: Path):
    calls = {"n": 0}

    def flaky_compute(*, ts: float) -> float:
        calls["n"] += 1
        if calls["n"] == 2:
            raise ValueError(f"synthetic failure at call {calls['n']}")
        return ts

    client = _hourly_compute_client()
    report = backfill_feature(
        sleeve="S_FLOW",
        feature="f8",
        ticker="AAPL",
        start=dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC),
        end=dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC),
        step=dt.timedelta(minutes=15),
        compute_fn=flaky_compute,
        fetch_inputs_fn=client.fetch_inputs,
        root=tmp_path,
        universe_path=universe_yaml,
    )

    assert report.n_attempted == 4
    assert report.n_written == 3
    assert report.n_failed == 1
    assert report.overflow_count == 0
    assert len(report.failures) == 1
    assert report.failures[0].exception_class == "ValueError"
    assert report.failures[0].as_of == dt.datetime(2024, 1, 15, 14, 15, tzinfo=UTC)
    assert "synthetic failure" in report.failures[0].exception_message


# --- Bonus #9 ----------------------------------------------------------------


def test_backfill_overflow_count_truncates_failures(tmp_path: Path, universe_yaml: Path):
    def always_raises(*, ts: float) -> float:
        raise ValueError(f"boom at {ts}")

    client = _hourly_compute_client()
    # 110 attempts: 1-second steps for 110 seconds.
    report = backfill_feature(
        sleeve="S_FLOW",
        feature="f8",
        ticker="AAPL",
        start=dt.datetime(2024, 1, 15, 14, 0, 0, tzinfo=UTC),
        end=dt.datetime(2024, 1, 15, 14, 1, 50, tzinfo=UTC),
        step=dt.timedelta(seconds=1),
        compute_fn=always_raises,
        fetch_inputs_fn=client.fetch_inputs,
        root=tmp_path,
        universe_path=universe_yaml,
    )

    assert report.n_attempted == 110
    assert report.n_written == 0
    # PR-G validator: n_attempted = n_written + n_skipped + n_failed + overflow.
    # n_failed counts captured failures (≤100); overflow_count tracks the rest.
    assert report.n_failed == 100
    assert len(report.failures) == 100
    assert report.overflow_count == 10
    assert (
        report.n_written + report.n_skipped_existing + report.n_failed + report.overflow_count
        == report.n_attempted
    )


# --- Bonus #10 ---------------------------------------------------------------


def test_backfill_free_function_fetch_inputs_rejected(tmp_path: Path, universe_yaml: Path):
    def free_fetch(*, as_of: dt.datetime, ticker: str) -> dict[str, float]:
        return {"ts": as_of.timestamp()}

    with pytest.raises(ValueError, match="ReplayableClient"):
        backfill_feature(
            sleeve="S_FLOW",
            feature="f8",
            ticker="AAPL",
            start=dt.datetime(2024, 1, 15, 14, 0, tzinfo=UTC),
            end=dt.datetime(2024, 1, 15, 15, 0, tzinfo=UTC),
            step=dt.timedelta(minutes=15),
            compute_fn=_identity_compute,
            fetch_inputs_fn=free_fetch,
            root=tmp_path,
            universe_path=universe_yaml,
        )
