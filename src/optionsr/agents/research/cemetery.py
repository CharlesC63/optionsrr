"""Cemetery integration for the loop (LOCK-030 / LOCK-027 §2).

Check before proposing (skip cells still under moratorium) and write FAIL cells
after the gate. Only ``verdict == "FAIL"`` cells are buried -- UNDERPOWERED /
surviving cells are never written (LOCK-027 §2). Mirrors the hand-rolled pandas
pattern used by the existing study writers, but writes ALL columns of the
existing parquet (reindexing to its columns) so the locked schema / dtypes are
preserved rather than upcast.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from optionsr.agents.research.types import CampaignCell

__all__ = ["dead_signal_ids", "write_failed_cells"]

_MORATORIUM_TRADING_DAYS = 252

# All 14 v1 cemetery columns (cemetery_entry.v1.json). The 4 optional outcome
# columns are set to schema-safe values for a research-loop FAIL (it never traded
# live): total_live_trades=0 keeps the int column int-typed (no NaN upcast).
_OPTIONAL_DEFAULTS: dict[str, object] = {
    "final_sharpe_252d": None,
    "total_live_trades": 0,
    "total_pnl": None,
    "final_kelly_tier": None,
}


def dead_signal_ids(cemetery_path: Path, *, as_of: date | None = None) -> list[str]:
    """Signal ids currently UNDER moratorium (skip these).

    A buried signal is skipped only while ``as_of < moratorium_until_date``; once
    the 252-trading-day moratorium expires the signal is eligible again. An empty
    / missing moratorium date is treated as still-under-moratorium (the existing
    writers leave it blank), failing safe (over-conservative: never resurrects a
    bad signal early).
    """
    if not cemetery_path.is_file():
        return []
    import pandas as pd

    df = pd.read_parquet(cemetery_path)
    if df.empty or "signal_id" not in df.columns:
        return []
    today = as_of or datetime.now(UTC).date()
    dead: set[str] = set()
    has_moratorium = "moratorium_until_date" in df.columns
    for _, row in df.iterrows():
        sig = row.get("signal_id")
        if sig is None or (isinstance(sig, float) and pd.isna(sig)):
            continue
        if not has_moratorium:
            dead.add(str(sig))
            continue
        raw = row.get("moratorium_until_date")
        parsed = _parse_date(raw)
        if parsed is None or today < parsed:  # blank/unparseable -> still dead
            dead.add(str(sig))
    return sorted(dead)


def write_failed_cells(
    cemetery_path: Path,
    cells: list[CampaignCell],
    *,
    triggering_detector: str = "research_loop",
    now: datetime | None = None,
) -> int:
    """Append one cemetery row per FAIL cell, preserving the existing schema.

    Returns the number of rows written.
    """
    failed = [c for c in cells if c.verdict == "FAIL"]
    if not failed:
        return 0
    import pandas as pd

    stamp = now or datetime.now(UTC)
    retirement = stamp.date()
    moratorium = _add_trading_days(retirement, _MORATORIUM_TRADING_DAYS)
    rows = [
        {
            "trace_id": str(uuid.uuid4()),
            "schema_version": "1",
            "emitted_at": stamp.isoformat(),
            "signal_id": cell.signal_id,
            "sleeve_id": cell.sleeve_id,
            "retirement_date": retirement.isoformat(),
            "retirement_reason": _reason(cell),
            "moratorium_until_date": moratorium.isoformat(),
            "triggering_detector": triggering_detector,
            "s3_certificate_path": f"s3://optionsr-cemetery/{cell.signal_id}/death_certificate.json",
            **_OPTIONAL_DEFAULTS,
        }
        for cell in failed
    ]
    new = pd.DataFrame(rows)
    if cemetery_path.is_file():
        existing = pd.read_parquet(cemetery_path)
        # Align new rows to the existing column set/order so concat does not add
        # NaN-only columns or upcast the existing dtypes.
        new = new.reindex(columns=existing.columns)
        out = pd.concat([existing, new], ignore_index=True)
        # Restore any integer columns that an all-present append should keep int.
        for col in existing.columns:
            if str(existing[col].dtype).startswith("int") and not out[col].isna().any():
                out[col] = out[col].astype(existing[col].dtype)
    else:
        out = new
    cemetery_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(cemetery_path, index=False)
    return len(rows)


def _reason(cell: CampaignCell) -> str:
    metrics = ", ".join(f"{k}={v:.4f}" for k, v in sorted(cell.metrics.items()))
    return f"gate FAIL (research_loop): {metrics}" if metrics else "gate FAIL (research_loop)"


def _parse_date(raw: object) -> date | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _add_trading_days(start: date, n: int) -> date:
    """Add ``n`` weekday trading days (holiday-naive; matches study writers)."""
    d = start
    added = 0
    while added < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            added += 1
    return d
