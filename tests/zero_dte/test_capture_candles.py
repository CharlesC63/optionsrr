"""Tests for the SPX-0DTE capture daemon's intraday-candles partition.

Covers the ``candles`` partition (SPY 1m + 5m from Massive) added to
``scripts/zero_dte/capture_spx.py``: the Massive bar field mapping and the
load-bearing **bar-identity dedup** (ticker, resolution, bar_ts) so EOD re-runs
collapse to one row per bar. The Massive client is monkeypatched (no key/network).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

_CAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "capture_spx.py"


def _load_capture_module():
    spec = importlib.util.spec_from_file_location("capture_spx_candles_test", _CAP_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def cap(tmp_path, monkeypatch):
    mod = _load_capture_module()
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(mod, "MANIFEST", tmp_path / "capture_manifest.json")
    return mod


class _FakeMassive:
    """Stand-in for MassiveClient: returns canned bars per (mult, span)."""

    def __init__(self, bars_by_res):
        self._bars = bars_by_res

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def aggregates(self, ticker, mult, span, start, end, **kw):
        return self._bars.get((mult, span), [])


def _bar(t_ms: int, c: float) -> dict:
    return {"t": t_ms, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": 1000.0, "vw": c, "n": 7}


class TestCaptureCandlesPull:
    def test_maps_massive_bars_for_both_resolutions(self, cap, monkeypatch):
        bars = {
            (1, "minute"): [_bar(1_780_000_000_000, 750.0)],
            (5, "minute"): [_bar(1_780_000_000_000, 750.5)],
        }
        monkeypatch.setattr(
            "optionsr.data.massive.MassiveClient", lambda *a, **k: _FakeMassive(bars)
        )
        df = cap._capture_candles("2026-06-04T20:05:00+00:00", "2026-06-04")
        assert list(df.columns) == list(cap.SCHEMAS["candles"])
        assert set(df["resolution"]) == {"1m", "5m"}
        assert set(df["ticker"]) == {"SPY"}
        assert (df["source"] == "massive.aggs").all()
        # bar_ts is the bar's own UTC start, ISO-formatted.
        assert df.iloc[0]["bar_ts"].startswith("2026-")


class TestCandlesDedup:
    def _row(self, cap, res: str, bar_ts: str, close: float, snap: str) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "snapshot_ts": snap,
                    "source": "massive.aggs",
                    "ticker": "SPY",
                    "resolution": res,
                    "bar_ts": bar_ts,
                    "open": close,
                    "high": close + 1,
                    "low": close - 1,
                    "close": close,
                    "volume": 1000.0,
                    "vwap": close,
                    "n_trades": 7.0,
                }
            ],
            columns=list(cap.SCHEMAS["candles"]),
        )

    def test_write_is_idempotent(self, cap):
        df = self._row(cap, "1m", "2026-06-04T13:30:00+00:00", 750.0, "s1")
        a1, t1 = cap._write_table("candles", df.copy(), "2026-06-04")
        a2, t2 = cap._write_table("candles", df.copy(), "2026-06-04")
        assert (a1, t1) == (1, 1)
        assert (a2, t2) == (0, 1)

    def test_same_bar_across_runs_collapses_keep_last(self, cap):
        bar_ts = "2026-06-04T13:30:00+00:00"
        cap._write_table("candles", self._row(cap, "1m", bar_ts, 750.0, "run1"), "2026-06-04")
        added, total = cap._write_table(
            "candles", self._row(cap, "1m", bar_ts, 750.0, "run2"), "2026-06-04"
        )
        assert (added, total) == (0, 1)
        out = pd.read_parquet(cap.ROOT / "candles" / "date=2026-06-04.parquet")
        assert len(out) == 1
        assert out.iloc[0]["snapshot_ts"] == "run2"  # keep="last"

    def test_distinct_bars_and_resolutions_accumulate(self, cap):
        rows = pd.concat(
            [
                self._row(cap, "1m", "2026-06-04T13:30:00+00:00", 750.0, "s"),
                self._row(cap, "1m", "2026-06-04T13:31:00+00:00", 750.2, "s"),
                self._row(cap, "5m", "2026-06-04T13:30:00+00:00", 750.1, "s"),  # same ts, diff res
            ],
            ignore_index=True,
        )
        added, total = cap._write_table("candles", rows, "2026-06-04")
        assert (added, total) == (3, 3)  # bar identity includes resolution

    def test_schema_drift_raises(self, cap):
        bad = pd.DataFrame([{"snapshot_ts": "x", "close": 1.0}])
        with pytest.raises(ValueError, match="schema drift"):
            cap._write_table("candles", bad, "2026-06-04")
