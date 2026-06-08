"""Tests for the loop's cemetery integration (LOCK-030).

Enforces the two review fixes: (1) appending a FAIL cell preserves the existing
14-column schema / int dtype (no NaN upcast); (2) the 252-day moratorium expires
(dead_signal_ids skips only signals still under moratorium).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from optionsr.agents.research.cemetery import dead_signal_ids, write_failed_cells
from optionsr.agents.research.types import CampaignCell

_COLS = [
    "trace_id",
    "schema_version",
    "emitted_at",
    "signal_id",
    "sleeve_id",
    "retirement_date",
    "retirement_reason",
    "moratorium_until_date",
    "triggering_detector",
    "s3_certificate_path",
    "final_sharpe_252d",
    "total_live_trades",
    "total_pnl",
    "final_kelly_tier",
]
_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)


def _fixture(path: Path, *, moratorium: str, signal_id: str = "old-sig") -> Path:
    """A representative 14-column cemetery parquet with int64 total_live_trades."""
    df = pd.DataFrame(
        [
            {
                "trace_id": "t0",
                "schema_version": "1",
                "emitted_at": "2025-01-01T00:00:00+00:00",
                "signal_id": signal_id,
                "sleeve_id": "X",
                "retirement_date": "2025-01-01",
                "retirement_reason": "prior",
                "moratorium_until_date": moratorium,
                "triggering_detector": "manual",
                "s3_certificate_path": "s3://x",
                "final_sharpe_252d": None,
                "total_live_trades": 5,
                "total_pnl": None,
                "final_kelly_tier": None,
            }
        ]
    )[_COLS]
    df["total_live_trades"] = df["total_live_trades"].astype("int64")
    df.to_parquet(path, index=False)
    return path


def _fail(signal_id: str = "new-sig") -> CampaignCell:
    return CampaignCell(
        cell_id="c1", signal_id=signal_id, sleeve_id="A", verdict="FAIL", p_value=0.4
    )


def test_append_preserves_schema_and_int_dtype(tmp_path: Path) -> None:
    p = _fixture(tmp_path / "cemetery.parquet", moratorium="2025-06-01")
    n = write_failed_cells(p, [_fail()], now=_NOW)
    assert n == 1
    after = pd.read_parquet(p)
    # the locked int64 column is NOT upcast to float64
    assert str(after["total_live_trades"].dtype).startswith("int")
    # no columns added/dropped; the new signal is buried
    assert list(after.columns) == _COLS
    assert "new-sig" in set(after["signal_id"])
    assert len(after) == 2


def test_only_fail_cells_are_buried(tmp_path: Path) -> None:
    p = _fixture(tmp_path / "cemetery.parquet", moratorium="2025-06-01")
    cells = [
        CampaignCell("c1", "s1", "A", "ADVANCE", 0.01),
        CampaignCell("c2", "s2", "A", "UNDERPOWERED", 0.2),
    ]
    assert write_failed_cells(p, cells, now=_NOW) == 0  # nothing buried
    assert len(pd.read_parquet(p)) == 1


def test_moratorium_expiry(tmp_path: Path) -> None:
    as_of = date(2026, 6, 8)
    # past moratorium -> expired -> NOT dead (eligible again)
    past = _fixture(tmp_path / "past.parquet", moratorium="2025-06-01")
    assert dead_signal_ids(past, as_of=as_of) == []
    # future moratorium -> still dead
    fut = _fixture(tmp_path / "fut.parquet", moratorium="2027-01-01")
    assert dead_signal_ids(fut, as_of=as_of) == ["old-sig"]
    # blank moratorium -> treated as still-dead (fail safe)
    blank = _fixture(tmp_path / "blank.parquet", moratorium="")
    assert dead_signal_ids(blank, as_of=as_of) == ["old-sig"]


def test_missing_file_is_empty(tmp_path: Path) -> None:
    assert dead_signal_ids(tmp_path / "nope.parquet") == []
