"""Feedback seed #11 (LOCK-052 D5 rung 5): read-only TCA over ``state.db``.

The first channel by which realized fills, slippage, and costs flow back
into the research record. READ-ONLY and network-free by construction: the
only input is the local reconciliation ledger (plus, optionally, the
``config/costs.yaml`` assumptions to compare against); the only outputs are
a report dict and its markdown rendering.

Population honesty (the project's cardinal rule):

* Every number describes ``alpaca_paper_sim`` SIMULATOR fills — plumbing
  and TCA-pipeline evidence, never market-microstructure calibration.
* Per-leg prices on a multi-leg fill are the venue's NET-ALLOCATIONS, not
  independent executions (first fill, 2026-08-13: the short leg printed
  below its own arrival bid while the NET honored the limit exactly).
  NET-level numbers are primary; per-leg rows are decomposition only.

Sign convention: positive slippage = cost (a sell that received less than
arrival mid, a buy that paid more); negative = price improvement.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

__all__ = ["build_tca_report", "render_markdown"]

_POPULATION_NOTE = (
    "Population: venue=alpaca_paper_sim (paper SIMULATOR fills) — plumbing "
    "and TCA-pipeline evidence only, not market microstructure. Per-leg "
    "prices on multi-leg fills are venue net-allocations; NET numbers are "
    "primary."
)


def _dec(x: Any) -> Decimal:
    return Decimal(str(x))


def _iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def _ms(later: str, earlier: str) -> float:
    return (_iso(later) - _iso(earlier)).total_seconds() * 1000.0


def build_tca_report(db_path: Path, *, costs: dict[str, Any] | None = None) -> dict[str, Any]:
    """One report dict over every FILLED order carrying fills + arrival rows."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)  # sole-writer §A6: read-only
    conn.row_factory = sqlite3.Row
    try:
        orders = conn.execute(
            "SELECT * FROM orders WHERE status = 'filled' ORDER BY submitted_at"
        ).fetchall()
        out_orders: list[dict[str, Any]] = []
        venues: set[str] = set()
        tiers: set[str] = set()
        for order in orders:
            oid = order["broker_order_id"]
            spec = json.loads(order["spec_json"])
            actions = {str(leg["occ_symbol"]): str(leg["action"]) for leg in spec.get("legs", [])}
            arrivals = {
                r["occ_symbol"]: r
                for r in conn.execute(
                    "SELECT * FROM arrival_quotes WHERE broker_order_id = ?", (oid,)
                ).fetchall()
            }
            fills = conn.execute(
                "SELECT * FROM fills WHERE broker_order_id = ? ORDER BY leg_index", (oid,)
            ).fetchall()
            if not fills or not arrivals:
                continue  # filled but evidence-incomplete; the renderer notes counts

            legs: list[dict[str, Any]] = []
            realized_net = Decimal("0")
            arrival_net_mid = Decimal("0")
            latest_fill = fills[0]["filled_at"]
            for f in fills:
                occ = f["occ_symbol"]
                arr = arrivals.get(occ)
                action = actions.get(occ, "")
                is_sell = action.startswith("SELL")
                price = _dec(f["price"])
                qty = _dec(f["quantity"])
                sign = Decimal(1) if is_sell else Decimal(-1)
                realized_net += sign * price * qty
                latest_fill = max(latest_fill, f["filled_at"])
                leg: dict[str, Any] = {
                    "occ_symbol": occ,
                    "action": action,
                    "quantity": str(qty),
                    "fill_price": str(price),
                }
                if arr is not None:
                    bid, ask, mid = _dec(arr["bid"]), _dec(arr["ask"]), _dec(arr["mid"])
                    width = ask - bid
                    arrival_net_mid += sign * mid * qty
                    slip = (mid - price) if is_sell else (price - mid)
                    leg.update(
                        arrival_bid=str(bid),
                        arrival_ask=str(ask),
                        arrival_mid=str(mid),
                        arrival_width=str(width),
                        slippage_vs_mid=str(slip),
                        slippage_frac_of_width=(str(slip / width) if width != 0 else None),
                        outside_arrival_market=bool(price < bid or price > ask),
                    )
                    venues.add(arr["venue"])
                    tiers.add(arr["tier"])
                legs.append(leg)

            direction = "credit" if realized_net > 0 else "debit"
            # credit: receiving less than net-mid is a cost; debit: paying more is.
            net_slip = (
                (arrival_net_mid - realized_net)
                if direction == "credit"
                else (realized_net - arrival_net_mid)
            )
            limit_price = spec.get("limit_price")
            snapshot_at = min(r["snapshot_at"] for r in arrivals.values())
            out_orders.append(
                {
                    "broker_order_id": oid,
                    "strategy_id": order["strategy_id"],
                    "legs": legs,
                    "net": {
                        "direction": direction,
                        "arrival_net_mid": str(arrival_net_mid),
                        "realized_net": str(realized_net),
                        "net_slippage": str(net_slip),
                        "net_slippage_usd": str((net_slip * 100).quantize(Decimal("0.01"))),
                        "limit_price": limit_price,
                        "filled_at_limit": (
                            limit_price is not None and _dec(limit_price) == abs(realized_net)
                        ),
                    },
                    "latency": {
                        "submit_to_fill_ms": _ms(latest_fill, order["submitted_at"]),
                        "snapshot_to_submit_ms": _ms(order["submitted_at"], snapshot_at),
                    },
                }
            )
        report: dict[str, Any] = {
            "n_orders": len(out_orders),
            "orders": out_orders,
            "venue": venues.pop() if len(venues) == 1 else sorted(venues),
            "tier": tiers.pop() if len(tiers) == 1 else sorted(tiers),
            "population_note": _POPULATION_NOTE,
        }
        if costs is not None:
            report["costs_assumptions"] = costs
        return report
    finally:
        conn.close()


def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# TCA report — realized fills vs arrival quotes", ""]
    lines += [f"> {report['population_note']}", ""]
    if report["n_orders"] == 0:
        lines += ["No filled orders in the ledger.", ""]
        return "\n".join(lines)
    for order in report["orders"]:
        net = order["net"]
        lines += [
            f"## {order['strategy_id']} — `{order['broker_order_id']}`",
            "",
            f"**NET ({net['direction']}, primary):** arrival net-mid "
            f"{net['arrival_net_mid']} → realized {net['realized_net']} "
            f"(limit {net['limit_price']}, filled at limit: {net['filled_at_limit']}). "
            f"Net slippage {net['net_slippage']} = ${net['net_slippage_usd']}/spread.",
            "",
            "| leg | action | fill | arrival bid/mid/ask | slip vs mid | xwidth | outside market |",
            "|---|---|---|---|---|---|---|",
        ]
        for leg in order["legs"]:
            lines.append(
                f"| {leg['occ_symbol'].strip()} | {leg['action']} | {leg['fill_price']} "
                f"| {leg.get('arrival_bid')}/{leg.get('arrival_mid')}/{leg.get('arrival_ask')} "
                f"| {leg.get('slippage_vs_mid')} | {leg.get('slippage_frac_of_width')} "
                f"| {'**OUTSIDE**' if leg.get('outside_arrival_market') else 'no'} |"
            )
        lat = order["latency"]
        lines += [
            "",
            f"Latency: submit→fill {lat['submit_to_fill_ms']:.3f} ms; "
            f"arrival snapshot preceded submit by {lat['snapshot_to_submit_ms']:.3f} ms.",
            "",
            "Per-leg prices above are the venue's **net-allocation** across the "
            "multi-leg package (legs can print outside their own arrival market "
            "while the net honors the limit) — read the NET line as the "
            "execution-quality fact; leg rows are decomposition.",
            "",
        ]
    if "costs_assumptions" in report:
        lines += [
            "## config/costs.yaml assumptions (for comparison, not judged here)",
            "",
            "```yaml",
            json.dumps(report["costs_assumptions"], indent=2, default=str),
            "```",
            "",
        ]
    return "\n".join(lines)
