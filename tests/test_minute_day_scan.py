"""PR-DATA-SCAN-001 — synthetic-fixture test for scan_minute_day_gaps.

Three synthetic ticker-dates per the Lead prompt §2.5:
  FAKE_DELIST 2024-05-15 -> delisted_final_day
  FAKE_HALT   2024-06-20 -> halt_partial_day
  FAKE_IPO    2024-07-01 -> pre_ipo_leak
A background ticker (BASE) trades every day so every date has both files.
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "scan_minute_day_gaps.py"

START = date(2024, 5, 6)
END = date(2024, 7, 12)

FAKE_DELIST_DAY = date(2024, 5, 15)
FAKE_HALT_DAY = date(2024, 6, 20)
FAKE_IPO_DAY = date(2024, 7, 1)


def _trading_days() -> list[date]:
    out = []
    d = START
    while d <= END:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def _write_csv_gz(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    with gzip.open(path, "wt") as fh:
        frame.to_csv(fh, index=False)


def _minute_rows(ticker: str, d: date, n: int) -> list[dict]:
    base_ns = int(pd.Timestamp(d.isoformat() + "T13:30:00Z").value)
    return [
        {
            "ticker": ticker,
            "volume": 100,
            "open": 1.0,
            "close": 1.0,
            "high": 1.0,
            "low": 1.0,
            "window_start": base_ns + i * 60_000_000_000,
            "transactions": 3,
        }
        for i in range(n)
    ]


def _day_row(ticker: str, d: date) -> dict:
    return {
        "ticker": ticker,
        "volume": 1000,
        "open": 1.0,
        "close": 1.0,
        "high": 1.0,
        "low": 1.0,
        "window_start": int(pd.Timestamp(d.isoformat() + "T04:00:00Z").value),
        "transactions": 9,
    }


@pytest.fixture(scope="module")
def fixture_roots(tmp_path_factory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("scan_fixture")
    minute_root = root / "minute_aggs_v1"
    day_root = root / "day_aggs_v1"
    days = _trading_days()
    for d in days:
        day_rows = [_day_row("BASE", d)]
        minute_rows = _minute_rows("BASE", d, 10)

        # FAKE_DELIST: day rows before its final day only; minute bars on final day.
        if d < FAKE_DELIST_DAY:
            day_rows.append(_day_row("FAKE_DELIST", d))
            minute_rows += _minute_rows("FAKE_DELIST", d, 10)
        elif d == FAKE_DELIST_DAY:
            minute_rows += _minute_rows("FAKE_DELIST", d, 200)

        # FAKE_HALT: day rows every day EXCEPT halt day; minute bars incl. halt day.
        if d != FAKE_HALT_DAY:
            day_rows.append(_day_row("FAKE_HALT", d))
            minute_rows += _minute_rows("FAKE_HALT", d, 10)
        else:
            minute_rows += _minute_rows("FAKE_HALT", d, 50)

        # FAKE_IPO: nothing before IPO day; minute-only on IPO day; both after.
        if d == FAKE_IPO_DAY:
            minute_rows += _minute_rows("FAKE_IPO", d, 150)
        elif d > FAKE_IPO_DAY:
            day_rows.append(_day_row("FAKE_IPO", d))
            minute_rows += _minute_rows("FAKE_IPO", d, 10)

        sub = f"{d.year}/{d.month:02d}/{d.isoformat()}.csv.gz"
        _write_csv_gz(day_root / sub, day_rows)
        _write_csv_gz(minute_root / sub, minute_rows)
    return minute_root, day_root


@pytest.fixture(scope="module")
def scan_outputs(fixture_roots, tmp_path_factory) -> dict[str, Path]:
    minute_root, day_root = fixture_roots
    out = tmp_path_factory.mktemp("scan_out")
    paths = {
        "manifest": out / "gap_manifest.parquet",
        "summary": out / "gap_summary.md",
        "provenance": out / "provenance.json",
    }
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--minute-prefix",
            str(minute_root),
            "--day-prefix",
            str(day_root),
            "--start-date",
            START.isoformat(),
            "--end-date",
            END.isoformat(),
            "--output-manifest",
            str(paths["manifest"]),
            "--output-summary",
            str(paths["summary"]),
            "--output-provenance",
            str(paths["provenance"]),
            "--workers",
            "4",
        ],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(REPO / "src"), "PATH": "/usr/bin:/bin"},
        check=False,
    )
    assert proc.returncode == 0, f"scan failed:\n{proc.stderr}"
    return paths


def test_all_three_detected_and_classified(scan_outputs):
    m = pd.read_parquet(scan_outputs["manifest"])
    got = {(r.ticker, r.date, str(r.gap_class)) for r in m.itertuples()}
    assert ("FAKE_DELIST", pd.Timestamp(FAKE_DELIST_DAY).date(), "delisted_final_day") in {
        (t, d if isinstance(d, date) else pd.Timestamp(d).date(), c) for t, d, c in got
    } or ("FAKE_DELIST", FAKE_DELIST_DAY, "delisted_final_day") in got
    classes = {r.ticker: str(r.gap_class) for r in m.itertuples()}
    assert classes["FAKE_DELIST"] == "delisted_final_day"
    assert classes["FAKE_HALT"] == "halt_partial_day"
    assert classes["FAKE_IPO"] == "pre_ipo_leak"


def test_no_false_positives(scan_outputs):
    m = pd.read_parquet(scan_outputs["manifest"])
    assert set(m["ticker"]) == {"FAKE_DELIST", "FAKE_HALT", "FAKE_IPO"}
    assert len(m) == 3


def test_manifest_schema(scan_outputs):
    m = pd.read_parquet(scan_outputs["manifest"])
    assert list(m.columns) == [
        "ticker",
        "date",
        "minute_bar_count",
        "day_bar_present",
        "gap_class",
        "prior_window_present",
        "forward_window_present",
        "first_minute_ts",
        "last_minute_ts",
    ]
    assert (~m["day_bar_present"]).all()
    assert m["minute_bar_count"].dtype == "uint32"
    counts = dict(zip(m["ticker"], m["minute_bar_count"], strict=False))
    assert counts == {"FAKE_DELIST": 200, "FAKE_HALT": 50, "FAKE_IPO": 150}


def test_provenance_json_valid(scan_outputs):
    prov = json.loads(scan_outputs["provenance"].read_text())
    assert prov["total_gaps"] == 3
    assert prov["gap_class_counts"]["delisted_final_day"] == 1
    assert prov["gap_class_counts"]["halt_partial_day"] == 1
    assert prov["gap_class_counts"]["pre_ipo_leak"] == 1
    assert prov["gap_class_counts"]["isolated"] == 0
    assert len(prov["manifest_sha256"]) == 64
    assert len(prov["summary_sha256"]) == 64
