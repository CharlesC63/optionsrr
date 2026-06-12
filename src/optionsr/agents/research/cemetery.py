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


def dead_signal_ids(
    cemetery_path: Path,
    *,
    as_of: date | None = None,
    lifts_path: Path | None = None,
    coverage_registry_path: Path | None = None,
    retest_queue_path: Path | None = None,
) -> list[str]:
    """Signal ids currently UNDER moratorium (skip these).

    A buried signal is skipped only while ``as_of < moratorium_until_date``; once
    the 252-trading-day moratorium expires the signal is eligible again. An empty
    / missing moratorium date is treated as still-under-moratorium (the existing
    writers leave it blank), failing safe (over-conservative: never resurrects a
    bad signal early).

    **Sanctioned lifts (PR-DATA-TRUST-048).** When ``lifts_path`` is supplied, a
    signal is EXCLUDED from the dead set iff ALL of:

    1. an operator-merged entry for it exists in ``data/cemetery_lifts.yaml``
       (this module only READS that file — the loop has no write path to it);
    2. the entry's ``retest_condition`` evaluates covered against the CURRENT
       coverage registry (``data_coverage.window_covered`` — harvest PRs close
       the gaps);
    3. the signal has a retest-queue entry (``retest_queue_path``) — a lifted
       edge re-arms THROUGH the queue, never straight to runnable; and
    4. the burial's ``retirement_date`` is on/before the lift's
       ``burials_on_or_before`` bound — a lift sanctions specific past
       blind-data burials, never a future burial on completed data.

    With ``lifts_path=None`` (the default) behaviour is byte-identical to
    pre-048: moratoria expire by date only.
    """
    if not cemetery_path.is_file():
        return []
    import pandas as pd

    df = pd.read_parquet(cemetery_path)
    if df.empty or "signal_id" not in df.columns:
        return []
    today = as_of or datetime.now(UTC).date()
    dead: set[str] = set()
    retired: dict[str, date | None] = {}
    undatable: set[str] = set()
    has_moratorium = "moratorium_until_date" in df.columns
    for _, row in df.iterrows():
        sig = row.get("signal_id")
        if sig is None or (isinstance(sig, float) and pd.isna(sig)):
            continue
        key = str(sig)
        rdate = _parse_date(row.get("retirement_date"))
        if rdate is None:
            # A burial whose date cannot be established can never be shown to
            # predate a lift's date bound -> the signal is unliftable (fail
            # safe), even if another row carries an in-bound date.
            undatable.add(key)
        elif key not in retired or (retired[key] or date.min) < rdate:
            retired[key] = rdate  # latest burial governs the lift date-bound
        if not has_moratorium:
            dead.add(key)
            continue
        raw = row.get("moratorium_until_date")
        parsed = _parse_date(raw)
        if parsed is None or today < parsed:  # blank/unparseable -> still dead
            dead.add(key)
    if lifts_path is not None and dead:
        lifted = _lifted_ids(
            lifts_path,
            candidate_retirements={k: (None if k in undatable else retired.get(k)) for k in dead},
            coverage_registry_path=coverage_registry_path,
            retest_queue_path=retest_queue_path,
        )
        dead -= lifted
    return sorted(dead)


def _lifted_ids(
    lifts_path: Path,
    *,
    candidate_retirements: dict[str, date | None],
    coverage_registry_path: Path | None,
    retest_queue_path: Path | None,
) -> set[str]:
    """Ids whose operator-merged lift entry is fully in effect (read-only check)."""
    if not Path(lifts_path).is_file():
        return set()
    import yaml

    from optionsr.agents.research.data_coverage import window_covered
    from optionsr.agents.research.retest_queue import load_retest_entries

    try:
        raw = yaml.safe_load(Path(lifts_path).read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return set()  # malformed lifts file -> no lift takes effect (fail safe)
    if not isinstance(raw, dict):
        return set()
    queued_ids = (
        {e.get("edge_id") for e in load_retest_entries(retest_queue_path)}
        if retest_queue_path is not None
        else set()
    )
    entries = raw.get("lifts") or []
    if not isinstance(entries, list):
        return set()
    lifted: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        sig = entry.get("signal_id")
        if not isinstance(sig, str) or sig not in candidate_retirements:
            continue
        if sig not in queued_ids:
            continue  # never straight to runnable: the lift requires a queue entry
        bound = _parse_date(entry.get("burials_on_or_before"))
        rdate = candidate_retirements.get(sig)
        if bound is None or rdate is None or rdate > bound:
            continue  # date-bound missing/unmet -> the burial stands
        cond = entry.get("retest_condition")
        if not isinstance(cond, dict):
            continue
        datasets = cond.get("datasets")
        universe = cond.get("universe")
        window = cond.get("window")
        try:
            assert isinstance(datasets, list) and datasets
            assert isinstance(universe, list) and universe
            assert isinstance(window, list) and len(window) == 2
            w = (
                date.fromisoformat(str(window[0])),
                date.fromisoformat(str(window[1])),
            )
        except (AssertionError, ValueError):
            continue  # unparseable condition -> the burial stands (fail safe)
        if window_covered(
            [str(d) for d in datasets],
            [str(t) for t in universe],
            w,
            registry_path=coverage_registry_path,
        ):
            lifted.add(sig)
    return lifted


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
