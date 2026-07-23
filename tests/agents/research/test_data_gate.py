"""Hermetic tests for the DF-1 honest S3-materialisation data-gate (§12A).

The probe is exercised with tiny fake loaders — no real S3. These pin the
dataset-level (not column-level) semantic, short-circuiting, the bounded
ticker sample, and the fail-CLOSED-on-error / -on-absence behaviour that closes
the SESSION-16 false negative.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd

from optionsr.agents.research import data_gate

_WINDOW = (dt.date(2023, 5, 1), dt.date(2023, 6, 30))


def _nonempty() -> pd.DataFrame:
    return pd.DataFrame({"trade_date": ["2023-06-01"], "v": [1.0]})


def _empty() -> pd.DataFrame:
    return pd.DataFrame(columns=["trade_date", "v"])


def test_is_gated_dataset_covers_lake_datasets_only() -> None:
    assert data_gate.is_gated_dataset("hvs")
    assert data_gate.is_gated_dataset("dailies")
    assert data_gate.is_gated_dataset("cores")
    assert data_gate.is_gated_dataset("iv_surface")
    # Not S3 lake datasets — gated elsewhere (system-score registry / GEX predicate):
    assert not data_gate.is_gated_dataset("system:squeeze_v1")
    assert not data_gate.is_gated_dataset("uw_gex")
    assert not data_gate.is_gated_dataset("")


def test_gated_datasets_matches_reader_vocabulary() -> None:
    # Single source of truth: the gate governs exactly the reader's datasets.
    from optionsr.data.orats_lake import DATASETS

    assert data_gate.gated_datasets() == frozenset(DATASETS)


def test_probe_present_dataset_short_circuits_true() -> None:
    calls: list[str] = []

    def loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        calls.append(ticker)
        return _nonempty() if ticker == "SPY" else _empty()

    materialized, reason = data_gate.probe_materialized(
        "iv_surface", ("SPY", "AAPL", "MSFT"), loader=loader, window=_WINDOW
    )
    assert materialized is True
    assert "materialized in S3" in reason
    assert calls == ["SPY"]  # stopped at the first non-empty partition


def test_probe_absent_dataset_is_blocked() -> None:
    def loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        return _empty()

    materialized, reason = data_gate.probe_materialized(
        "hvs", ("SPY", "AAPL", "MSFT"), loader=loader, window=_WINDOW
    )
    assert materialized is False
    assert "absent from the lake" in reason


def test_probe_missing_column_is_still_materialized() -> None:
    # A non-empty frame lacking the trigger column is MATERIALISED at the dataset
    # level; the missing column is the runner's separate honest-block concern.
    def loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        return pd.DataFrame({"trade_date": ["2023-06-01"], "some_other_column": [1.0]})

    materialized, _reason = data_gate.probe_materialized(
        "cores", ("SPY",), loader=loader, window=_WINDOW
    )
    assert materialized is True


def test_probe_fails_closed_on_error() -> None:
    def loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        raise RuntimeError("s3 unreachable")

    materialized, reason = data_gate.probe_materialized(
        "hvs", ("SPY", "AAPL"), loader=loader, window=_WINDOW
    )
    assert materialized is False
    assert "raised" in reason
    assert "RuntimeError" in reason


def test_probe_none_frame_is_not_materialized() -> None:
    def loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> None:
        return None

    materialized, _reason = data_gate.probe_materialized(
        "hvs", ("SPY", "AAPL"), loader=loader, window=_WINDOW
    )
    assert materialized is False


def test_probe_caps_ticker_sample() -> None:
    calls: list[str] = []

    def loader(ticker: str, dataset: str, *, start: dt.date, end: dt.date) -> pd.DataFrame:
        calls.append(ticker)
        return _empty()

    universe = tuple(f"T{i}" for i in range(100))
    materialized, _reason = data_gate.probe_materialized(
        "hvs", universe, loader=loader, window=_WINDOW, ticker_cap=5
    )
    assert materialized is False
    assert len(calls) == 5  # a huge universe never becomes a full sweep


def test_probe_empty_universe_is_not_materialized() -> None:
    materialized, reason = data_gate.probe_materialized(
        "hvs", (), loader=lambda *_a, **_k: None, window=_WINDOW
    )
    assert materialized is False
    assert "empty universe" in reason
