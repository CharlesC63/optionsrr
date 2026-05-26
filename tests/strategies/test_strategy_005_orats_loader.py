"""Unit tests for Strategy 005's ORATS panel loader.

Subprocess is monkeypatched so these tests do not hit the network.
A single integration test marked ``@pytest.mark.live`` exercises the
real ``orats`` CLI; it is skipped by default and runs only when
``ORATS_TOKEN`` is in the env.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from optionsr.strategies.strategy_005_vrp_ic_index import orats_loader
from optionsr.strategies.strategy_005_vrp_ic_index.orats_loader import (
    build_panels_for_strategy_005,
    load_orats_panel,
)

# --- Fixtures ---------------------------------------------------------------


def _cores_row(ticker: str, asof: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "tradeDate": asof,
        "atmIvM1": 25.36,
        "atmIvM2": 24.10,
        "dlt25Iv30d": 11.48,
        "ivPctile1y": 32.0,
        "orFcst20d": 14.73,
        "wksNextErn": 0,
    }


def _summ_row(ticker: str, asof: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "tradeDate": asof,
        "iv30d": 0.129294,
        "rVol30": 0.131193,
    }


def _completed(returncode: int, stdout: str, stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


@pytest.fixture
def mock_orats(monkeypatch):
    """Monkeypatch subprocess.run with a per-(endpoint, ticker, date) lookup."""
    calls: list[tuple[str, str, str]] = []

    def fake_run(cmd, *, env=None, capture_output=True, text=True, timeout=30, check=False):
        # cmd = ["orats", "data", endpoint, "--ticker", T, "--trade-date", D, "--format", "json"]
        endpoint = cmd[2]
        ticker = cmd[4]
        asof = cmd[6]
        calls.append((endpoint, ticker, asof))
        if endpoint == "hist-eod-cores":
            rows = [_cores_row(ticker, asof)]
        elif endpoint == "hist-eod-summaries":
            rows = [_summ_row(ticker, asof)]
        else:  # pragma: no cover -- defensive
            return _completed(1, "", f"unknown endpoint {endpoint}")
        # CLI prefixes JSON with a "Note: ..." banner line on real output.
        stdout = "Note: synthetic test banner\n" + json.dumps(rows)
        return _completed(0, stdout)

    monkeypatch.setattr(orats_loader.subprocess, "run", fake_run)
    return calls


# --- Tests -----------------------------------------------------------------


def test_load_one_ticker_one_day(mock_orats, tmp_path: Path) -> None:
    panel = load_orats_panel(
        ["SPY"], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path
    )
    assert isinstance(panel.index, pd.MultiIndex)
    assert panel.index.names == ["trade_date", "ticker"]
    assert len(panel) == 1
    # Cores fields are decimal-normalised (divided by 100).
    assert panel["atmIvM1"].iloc[0] == pytest.approx(0.2536)
    assert panel["ivPctile1y"].iloc[0] == pytest.approx(0.32)
    # Summaries fields pass through.
    # When a column overlaps between cores + summ (iv30d would in real data
    # but our cores stub doesn't include it), no suffix is applied.
    assert "rVol30" in panel.columns or "rVol30_summ" in panel.columns
    # Two calls were made: cores + summaries.
    assert len(mock_orats) == 2


def test_load_multi_ticker_multi_day(mock_orats, tmp_path: Path) -> None:
    panel = load_orats_panel(
        ["SPY", "QQQ", "IWM"],
        dt.date(2025, 12, 15),
        dt.date(2025, 12, 17),
        cache_dir=tmp_path,
    )
    # 3 tickers × 3 weekdays = 9 events; 2 endpoints each = 18 subprocess calls.
    assert len(panel) == 9
    assert sorted(panel.index.get_level_values("ticker").unique().tolist()) == [
        "IWM",
        "QQQ",
        "SPY",
    ]
    assert len(mock_orats) == 18


def test_cache_hit_short_circuits_subprocess(mock_orats, tmp_path: Path) -> None:
    load_orats_panel(["SPY"], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path)
    n_after_first = len(mock_orats)
    load_orats_panel(["SPY"], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path)
    assert len(mock_orats) == n_after_first, "cache hit should suppress subprocess calls"


def test_subprocess_failure_skipped_with_warning(monkeypatch, tmp_path: Path, caplog) -> None:
    def fake_run(cmd, **kwargs):
        return _completed(1, "", "Error: No data. Market holiday.")

    monkeypatch.setattr(orats_loader.subprocess, "run", fake_run)
    panel = load_orats_panel(
        ["SPY"], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path
    )
    assert panel.empty


def test_invalid_date_range_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="start.*must be"):
        load_orats_panel(["SPY"], dt.date(2025, 12, 17), dt.date(2025, 12, 10), cache_dir=tmp_path)


def test_empty_tickers_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="tickers is empty"):
        load_orats_panel([], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path)


def test_build_panels_for_strategy_005_shape(mock_orats, tmp_path: Path) -> None:
    raw = load_orats_panel(
        ["SPY", "QQQ"], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path
    )
    summaries, ivrank = build_panels_for_strategy_005(raw)
    assert list(summaries.columns) == [
        "atm_iv_30d",
        "atm_iv_60d",
        "iv_30d_smv",
        "hv_30d",
        "dlt25Iv30d",
    ]
    assert list(ivrank.columns) == ["ivRank1y"]
    assert len(summaries) == 2
    # Values are normalised decimals.
    assert summaries["atm_iv_30d"].iloc[0] == pytest.approx(0.2536)
    assert summaries["iv_30d_smv"].iloc[0] == pytest.approx(0.129294)
    assert ivrank["ivRank1y"].iloc[0] == pytest.approx(0.32)


def test_build_panels_empty_input() -> None:
    summ, iv = build_panels_for_strategy_005(pd.DataFrame())
    assert summ.empty and iv.empty


# --- Integration test (live ORATS) -----------------------------------------


@pytest.mark.live
@pytest.mark.skipif(not os.environ.get("ORATS_TOKEN"), reason="needs ORATS_TOKEN env")
def test_real_orats_one_ticker_one_day(tmp_path: Path) -> None:
    panel = load_orats_panel(
        ["SPY"], dt.date(2025, 12, 15), dt.date(2025, 12, 15), cache_dir=tmp_path
    )
    assert not panel.empty
    assert (
        "2025-12-15" in str(panel.index.get_level_values("trade_date")[0])
    ) or panel.index.get_level_values("trade_date")[0] == pd.Timestamp("2025-12-15")
    summ, iv = build_panels_for_strategy_005(panel)
    assert summ["atm_iv_30d"].notna().all()
    assert iv["ivRank1y"].notna().all()
