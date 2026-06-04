"""Tests for the SPX-0DTE capture daemon's dark-pool partition.

Covers the new ``darkpool`` partition added to ``scripts/zero_dte/capture_spx.py``:
the min-share-size filter + field mapping, and — the load-bearing property —
**idempotent print-identity dedup** so overlapping intraday pulls collapse to one
row per print, plus the fail-loud contract when the endpoint shape is wrong.

The capture script lives under ``scripts/`` (not an installed package), so it is
loaded directly from its file path; ``_uw`` and ``ROOT`` are monkeypatched so no
token or network is needed.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

_CAP_PATH = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte" / "capture_spx.py"


def _load_capture_module():
    spec = importlib.util.spec_from_file_location("capture_spx_under_test", _CAP_PATH)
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


def _payload(rows: list[dict]) -> dict:
    return {"data": rows}


def _print(tid: str, size: int, price: float, *, cond: str = "regular") -> dict:
    return {
        "tracking_id": tid,
        "size": size,
        "price": str(price),
        "executed_at": "2026-06-04T18:30:00Z",
        "premium": price * size,
        "sale_cond_codes": cond,
    }


class TestCaptureDarkpoolPull:
    def test_filters_min_size_and_maps_fields(self, cap, monkeypatch):
        rows = [
            _print("a", 60_000, 754.10),
            _print("b", 40_000, 755.20),  # below floor -> dropped
            _print("c", 50_000, 753.90),  # exactly at floor -> kept
            {"tracking_id": "d", "price": "1", "executed_at": "x"},  # no size -> dropped
        ]
        monkeypatch.setattr(cap, "_uw", lambda *a, **k: _payload(rows))
        df = cap._capture_darkpool("2026-06-04T18:30:00+00:00", cap.DARKPOOL_MIN_SIZE)

        assert list(df.columns) == list(cap.SCHEMAS["darkpool"])
        assert set(df["tracking_id"]) == {"a", "c"}
        kept = df.set_index("tracking_id")
        assert kept.loc["a", "size"] == 60_000.0
        assert kept.loc["a", "price"] == 754.10
        assert kept.loc["a", "source"] == "uw.darkpool"
        assert kept.loc["c", "sale_cond_codes"] == "regular"

    def test_missing_data_key_raises_fail_loud(self, cap, monkeypatch):
        monkeypatch.setattr(cap, "_uw", lambda *a, **k: {"error": "forbidden"})
        with pytest.raises(ValueError, match="missing 'data' key"):
            cap._capture_darkpool("2026-06-04T18:30:00+00:00", cap.DARKPOOL_MIN_SIZE)

    def test_empty_data_writes_zero_rows_no_raise(self, cap, monkeypatch):
        monkeypatch.setattr(cap, "_uw", lambda *a, **k: _payload([]))
        df = cap._capture_darkpool("2026-06-04T18:30:00+00:00", cap.DARKPOOL_MIN_SIZE)
        assert df.empty
        assert list(df.columns) == list(cap.SCHEMAS["darkpool"])


class TestDarkpoolDedup:
    def test_write_is_idempotent(self, cap):
        rows = pd.DataFrame(
            [
                {
                    "snapshot_ts": "2026-06-04T18:00:00+00:00",
                    "source": "uw.darkpool",
                    "tracking_id": "t1",
                    "executed_at": "2026-06-04T17:59:00Z",
                    "price": 754.0,
                    "size": 80_000.0,
                    "premium": 6.0e7,
                    "sale_cond_codes": "regular",
                }
            ],
            columns=list(cap.SCHEMAS["darkpool"]),
        )
        added1, total1 = cap._write_table("darkpool", rows.copy(), "2026-06-04")
        added2, total2 = cap._write_table("darkpool", rows.copy(), "2026-06-04")
        assert (added1, total1) == (1, 1)
        assert (added2, total2) == (0, 1)  # same print -> no duplicate

    def test_same_print_across_two_snapshots_collapses(self, cap):
        base = {
            "source": "uw.darkpool",
            "tracking_id": "tX",
            "executed_at": "2026-06-04T17:59:00Z",
            "price": 754.0,
            "size": 80_000.0,
            "premium": 6.0e7,
            "sale_cond_codes": "regular",
        }
        snap1 = pd.DataFrame(
            [{"snapshot_ts": "2026-06-04T18:00:00+00:00", **base}],
            columns=list(cap.SCHEMAS["darkpool"]),
        )
        snap2 = pd.DataFrame(
            [{"snapshot_ts": "2026-06-04T18:30:00+00:00", **base}],
            columns=list(cap.SCHEMAS["darkpool"]),
        )
        cap._write_table("darkpool", snap1, "2026-06-04")
        added, total = cap._write_table("darkpool", snap2, "2026-06-04")
        assert (added, total) == (0, 1)  # print identity dedup ignores snapshot_ts
        out = pd.read_parquet(cap.ROOT / "darkpool" / "date=2026-06-04.parquet")
        assert len(out) == 1
        # keep="last" -> the later snapshot's capture timestamp is retained.
        assert out.iloc[0]["snapshot_ts"] == "2026-06-04T18:30:00+00:00"

    def test_distinct_prints_accumulate(self, cap):
        def row(tid: str, price: float) -> dict:
            return {
                "snapshot_ts": "2026-06-04T18:00:00+00:00",
                "source": "uw.darkpool",
                "tracking_id": tid,
                "executed_at": "2026-06-04T17:59:00Z",
                "price": price,
                "size": 80_000.0,
                "premium": 6.0e7,
                "sale_cond_codes": "regular",
            }

        df = pd.DataFrame(
            [row("p1", 754.0), row("p2", 755.0)], columns=list(cap.SCHEMAS["darkpool"])
        )
        added, total = cap._write_table("darkpool", df, "2026-06-04")
        assert (added, total) == (2, 2)

    def test_schema_drift_raises(self, cap):
        bad = pd.DataFrame([{"snapshot_ts": "x", "size": 1}])
        with pytest.raises(ValueError, match="schema drift"):
            cap._write_table("darkpool", bad, "2026-06-04")
