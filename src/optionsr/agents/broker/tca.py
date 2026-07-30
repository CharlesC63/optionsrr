"""Transaction-cost-analysis reader over the reconciliation ledger (am-002 D4).

REPORT-ONLY, by charter. Canary (and paper) fills are plumbing evidence:
per-leg fill prices joined to the arrival quotes snapshotted at submit time
(``arrival_quotes``, schema v2). LOCK-029 am-002 D4 quarantines that evidence —
it never enters gate or promotion statistics and **nothing in this module reads,
imports, or writes ``config/costs.yaml``** (an import-time AST self-check plus a
CI source-scan enforce it; canary rows carry ``venue=alpaca_paper_sim,
tier=canary``).

Write path: the *driver* snapshots quotes via the adapter's chain surface and
persists them through the sole ledger writer's ``record_arrival_quote``
(:mod:`optionsr.agents.broker.reconciliation`, §A6 — deliberately not named
here: the sole-writer source-scan treats any textual reference as a consumer).
This module opens the ledger ``mode=ro`` only, mirroring
:mod:`optionsr.agents.broker.reconciliation_reader`.

Deterministic (LOCK-040 D2 row 1): stdlib only, thin SQL, no clock, no network.
"""

from __future__ import annotations

import ast
import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from optionsr.agents.broker.reconciliation_schema import text_to_decimal

__all__ = ["FillQualityRow", "arrival_mid", "summarize_fill_quality"]

_TWO = Decimal(2)


def arrival_mid(bid: Decimal, ask: Decimal) -> Decimal:
    """Arrival benchmark for one leg: the exact bid/ask midpoint.

    ``Decimal`` end-to-end (no float artifact); a crossed or degenerate quote
    (``ask < bid``, or a negative side) is rejected loudly rather than silently
    producing a nonsense benchmark.
    """
    if bid < 0 or ask < 0 or ask < bid:
        raise ValueError(f"degenerate arrival quote: bid={bid} ask={ask}")
    return (bid + ask) / _TWO


@dataclass(frozen=True, slots=True)
class FillQualityRow:
    """One fill joined to its arrival quote: fill-vs-arrival-mid per leg.

    ``fill_vs_mid`` is ``fill_price - arrival_mid`` (positive = filled above
    the arrival midpoint). Interpretation (which side was favourable) belongs to
    the report's consumer; this row only states the observed figures.
    """

    broker_order_id: str
    strategy_id: str
    occ_symbol: str
    fill_seq: int
    leg_index: int
    fill_price: Decimal
    fill_quantity: Decimal
    filled_at: str
    arrival_bid: Decimal
    arrival_ask: Decimal
    arrival_mid: Decimal
    fill_vs_mid: Decimal
    snapshot_at: str
    venue: str
    tier: str


def summarize_fill_quality(
    db_path: Path,
    *,
    strategy_id: str | None = None,
    tier: str | None = None,
) -> list[FillQualityRow]:
    """Join fills to arrival quotes; return per-leg fill-vs-arrival-mid rows.

    Thin SQL over a ``mode=ro`` connection (this module can never write the
    ledger). Fills without an arrival snapshot are omitted — the report states
    only what was benchmarked, never a fabricated arrival. Optional filters
    narrow to one ``strategy_id`` and/or one ``tier`` (e.g. ``"canary"``).
    """
    sql = (
        "SELECT f.broker_order_id, o.strategy_id, f.occ_symbol, f.fill_seq, "
        "f.leg_index, f.price, f.quantity, f.filled_at, "
        "a.bid, a.ask, a.mid, a.snapshot_at, a.venue, a.tier "
        "FROM fills f "
        "JOIN arrival_quotes a "
        "ON a.broker_order_id = f.broker_order_id AND a.occ_symbol = f.occ_symbol "
        "JOIN orders o ON o.broker_order_id = f.broker_order_id"
    )
    where: list[str] = []
    params: list[Any] = []
    if strategy_id is not None:
        where.append("o.strategy_id = ?")
        params.append(strategy_id)
    if tier is not None:
        where.append("a.tier = ?")
        params.append(tier)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY f.filled_at, f.broker_order_id, f.fill_seq, f.leg_index;"

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    out: list[FillQualityRow] = []
    for row in rows:
        price = text_to_decimal(row["price"])
        mid = text_to_decimal(row["mid"])
        out.append(
            FillQualityRow(
                broker_order_id=row["broker_order_id"],
                strategy_id=row["strategy_id"],
                occ_symbol=row["occ_symbol"],
                fill_seq=int(row["fill_seq"]),
                leg_index=int(row["leg_index"]),
                fill_price=price,
                fill_quantity=text_to_decimal(row["quantity"]),
                filled_at=row["filled_at"],
                arrival_bid=text_to_decimal(row["bid"]),
                arrival_ask=text_to_decimal(row["ask"]),
                arrival_mid=mid,
                fill_vs_mid=price - mid,
                snapshot_at=row["snapshot_at"],
                venue=row["venue"],
                tier=row["tier"],
            )
        )
    return out


def _assert_costs_quarantine() -> None:
    """Import-time D4 guard: this module must never import a costs module.

    Walks this file's own import statements (AST — deterministic, hermetic) and
    detonates if any names a ``costs`` module. The write side needs no runtime
    guard: every ledger connection here is ``mode=ro`` and the module holds no
    file-write call at all; the companion CI test source-scans for both.
    """
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or "", *(alias.name for alias in node.names)]
        else:
            continue
        offenders = [name for name in names if "costs" in name.lower()]
        assert not offenders, (
            f"tca.py imports {offenders}: TCA is report-only and must never "
            "touch config/costs.yaml (LOCK-029 am-002 D4)"
        )


_assert_costs_quarantine()
