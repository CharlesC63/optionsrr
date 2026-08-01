"""Read-only reader over ``state.db`` (LOCK-029 amendment-1 §A6).

Every consumer that is *not* the reconciliation writer reaches the ledger through
this module: L1 intent, L3 risk, L6 monitor, Reporting, and the advancement-gate
evidence bundle. The connection is opened ``mode=ro`` so the OS/sqlite refuse any
write -- a defence-in-depth complement to the source-scan CI guard that asserts no
other ``src`` module opens the db read-write.

``immutable``: pass ``immutable=True`` for a frozen-snapshot read (Reporting on a
copied db, or read-only media) -- sqlite then ignores the WAL and never needs the
``-shm`` file. Leave it ``False`` (the default) for L1/L3, which reopen each cycle
and must observe the writer's latest committed state.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

from optionsr.agents.broker.reconciliation_schema import TCA_TIERS, iso_utc, text_to_decimal

__all__ = ["AccountState", "ReconciliationReader"]

# Same file the writer owns, resolved from this module's directory (state.db sits
# beside it). Kept independent of reconciliation.py so the reader never imports
# the writer module (a source-scan guard forbids non-writer modules from
# importing the sole-writer class).
_CANONICAL_PATH: Final[Path] = Path(__file__).resolve().parent / "state.db"

# Working (non-terminal) order statuses -- what "open orders" means to L1/L3.
_OPEN_STATUSES: Final[tuple[str, ...]] = ("received", "live")

# Statuses that by definition carry zero executions at the venue: ``dry_run``
# never reached it and ``rejected`` was refused by it. Everything else --
# including ``cancelled``, which may have partially filled before the cancel --
# can carry fills the driver's bounded WS drain missed.
_NEVER_FILLED_STATUSES: Final[tuple[str, ...]] = ("dry_run", "rejected")


@dataclass(frozen=True, slots=True)
class AccountState:
    """Latest balance for an account joined with its current open positions.

    L5-local return shape; L2's ``AccountSnapshot`` wraps it once that PR lands
    (Wave alpha forbids L5 importing from L2).
    """

    account_id: str
    as_of: datetime
    equity: Decimal
    cash: Decimal
    buying_power: Decimal
    positions: dict[str, Decimal]


class ReconciliationReader:
    """Read-only API over ``state.db``. Cannot write (``mode=ro``)."""

    def __init__(self, db_path: Path = _CANONICAL_PATH, *, immutable: bool = False) -> None:
        self._db_path = db_path
        self._immutable = immutable

    def _uri(self) -> str:
        # mode=ro: sqlite rejects every write. immutable=1: also ignore the WAL
        # and treat the file as frozen (read-only media / snapshot reads).
        query = "mode=ro&immutable=1" if self._immutable else "mode=ro"
        return f"file:{self._db_path}?{query}"

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._uri(), uri=True)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # -- public read surface --------------------------------------------------

    def positions(self, account_id: str) -> dict[str, Decimal]:
        """Return ``{symbol: signed_quantity}`` for the account's open positions.

        Flat positions (quantity == 0) are omitted -- "open" means a live book
        entry, not a closed one.
        """
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, quantity FROM positions WHERE account_id = ?;",
                (account_id,),
            ).fetchall()
        out: dict[str, Decimal] = {}
        for row in rows:
            qty = text_to_decimal(row["quantity"])
            if qty != 0:
                out[row["symbol"]] = qty
        return out

    def snapshot(self, account_id: str) -> AccountState:
        """Latest ``balances`` row for the account joined with current positions.

        Raises :class:`KeyError` if the account has no balance snapshot -- a loud
        failure rather than a silent zero-balance fiction.
        """
        with self._connect() as conn:
            bal = conn.execute(
                """
                SELECT as_of, equity, cash, buying_power
                FROM balances
                WHERE account_id = ?
                ORDER BY as_of DESC
                LIMIT 1;
                """,
                (account_id,),
            ).fetchone()
        if bal is None:
            raise KeyError(f"no balance snapshot recorded for account {account_id!r}")
        return AccountState(
            account_id=account_id,
            as_of=datetime.fromisoformat(bal["as_of"]),
            equity=text_to_decimal(bal["equity"]),
            cash=text_to_decimal(bal["cash"]),
            buying_power=text_to_decimal(bal["buying_power"]),
            positions=self.positions(account_id),
        )

    def open_orders(self, account_id: str, strategy_id: str | None = None) -> list[dict[str, Any]]:
        """Working (non-terminal) orders for an account, optionally one strategy.

        Each row is returned as a plain dict (``spec_json`` left as the stored
        JSON string for the caller to parse on demand).
        """
        placeholders = ",".join("?" for _ in _OPEN_STATUSES)
        params: list[Any] = [account_id, *_OPEN_STATUSES]
        sql = (
            "SELECT broker_order_id, account_id, strategy_id, status, "
            "submitted_at, last_updated_at, spec_json, message "
            f"FROM orders WHERE account_id = ? AND status IN ({placeholders})"
        )
        if strategy_id is not None:
            sql += " AND strategy_id = ?"
            params.append(strategy_id)
        sql += " ORDER BY submitted_at;"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def orders_missing_fills(self, account_id: str) -> list[dict[str, Any]]:
        """Orders that reached the venue but have zero recorded fill rows.

        The candidate set for the paper-cycle driver's standalone reconcile
        pass (fill-evidence backstop): a fill that lands after the bounded
        ``--fill-wait`` WS drain leaves its order here until the pass re-queries
        the venue and backfills the rows. Excludes only the statuses that by
        definition never executed (:data:`_NEVER_FILLED_STATUSES`); rows are
        returned like :meth:`open_orders` (``spec_json`` left as the stored
        JSON string).
        """
        placeholders = ",".join("?" for _ in _NEVER_FILLED_STATUSES)
        sql = (
            "SELECT broker_order_id, account_id, strategy_id, status, "
            "submitted_at, last_updated_at, spec_json, message "
            f"FROM orders WHERE account_id = ? AND status NOT IN ({placeholders}) "
            "AND broker_order_id NOT IN (SELECT DISTINCT broker_order_id FROM fills) "
            "ORDER BY submitted_at, broker_order_id;"
        )
        with self._connect() as conn:
            rows = conn.execute(sql, [account_id, *_NEVER_FILLED_STATUSES]).fetchall()
        return [dict(row) for row in rows]

    def tier_fill_stats(self, tier: str) -> tuple[int, Decimal]:
        """Read-only ``(fill_count, cumulative_net)`` for one execution tier.

        The fills counter behind the risk ladder's live rung ("live 3%
        max-loss per trade escalating to 5% after 50 fills with positive
        cumulative net" -- the operator's risk_limits.yaml header). ``fills``
        rows carry no tier; the v2 schema tags tier on ``arrival_quotes``
        (LOCK-029 am-002 D4), so a fill inherits the tier of its order's
        arrival-quote rows -- canary plumbing rows (``tier='canary'``) can
        therefore never inflate the live counter. ``cumulative_net`` is the
        same cash-flow proxy :meth:`paper_evidence` uses
        (``sum(-price * quantity)``, exact ``Decimal``). Zero matching rows
        return ``(0, Decimal("0"))``, which keeps the live rung at its base.
        Like every method on this reader the connection is ``mode=ro`` -- the
        counter can NEVER write.
        """
        if tier not in TCA_TIERS:
            raise ValueError(f"unknown tier {tier!r}; expected one of {TCA_TIERS}")
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT quantity, price
                FROM fills
                WHERE broker_order_id IN (
                    SELECT DISTINCT broker_order_id FROM arrival_quotes WHERE tier = ?
                );
                """,
                (tier,),
            ).fetchall()
        net = Decimal("0")
        for row in rows:
            net += -(text_to_decimal(row["price"]) * text_to_decimal(row["quantity"]))
        return len(rows), net

    def paper_evidence(self, strategy_id: str, since: datetime) -> dict[str, Any]:
        """Evidence bundle consumed by the advancement gate (LOCK-036).

        Thin SQL only -- ``{order_count, fill_count, gross_pnl, first_order_at,
        last_order_at}`` over orders submitted at/after ``since``. ``gross_pnl`` is
        a cash-flow proxy (``sum(-price * quantity)`` over fills, exact ``Decimal``
        from the ``TEXT`` columns); the real gate arithmetic lives in promote.py,
        not here.
        """
        since_iso = iso_utc(since)
        with self._connect() as conn:
            orders = conn.execute(
                """
                SELECT broker_order_id, submitted_at
                FROM orders
                WHERE strategy_id = ? AND submitted_at >= ?;
                """,
                (strategy_id, since_iso),
            ).fetchall()
            order_ids = [row["broker_order_id"] for row in orders]
            fill_rows: list[sqlite3.Row] = []
            if order_ids:
                placeholders = ",".join("?" for _ in order_ids)
                fill_rows = conn.execute(
                    f"SELECT quantity, price FROM fills "
                    f"WHERE broker_order_id IN ({placeholders});",
                    order_ids,
                ).fetchall()
        gross_pnl = Decimal("0")
        for row in fill_rows:
            gross_pnl += -(text_to_decimal(row["price"]) * text_to_decimal(row["quantity"]))
        submitted = sorted(row["submitted_at"] for row in orders)
        return {
            "order_count": len(orders),
            "fill_count": len(fill_rows),
            "gross_pnl": gross_pnl,
            "first_order_at": submitted[0] if submitted else None,
            "last_order_at": submitted[-1] if submitted else None,
        }
