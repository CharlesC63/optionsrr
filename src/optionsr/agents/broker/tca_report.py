"""Feedback seed #11 (LOCK-052 D5 rung 5): read-only TCA over ``state.db``.

The standing channel by which realized fills, slippage, and costs flow back
into the research record. READ-ONLY (sqlite ``mode=ro``) and network-free by
construction.

Population honesty (the project's cardinal rule):

* The population note is DERIVED from the observed venue/tier rows, never
  asserted. Simulator wording renders only when every row is
  ``alpaca_paper_sim``.
* Per-leg prices on a multi-leg fill are the venue's NET-ALLOCATIONS, not
  independent executions (first fill, 2026-08-13: the short leg printed
  below its own arrival bid while the NET honored the limit exactly).
  NET-level numbers are primary; per-leg rows are decomposition only.
* Fail-honest, never fail-silent: an order whose fills lack full arrival
  coverage carries ``arrival_coverage`` = partial and NO net-slippage
  number; a package-sentinel fill (``__package__``, the recorder's
  legless-event fallback) is reported as package-net evidence with NO
  slippage computed; both cases and every skip are counted in the report
  and rendered.

Fill-table semantics (matches ``run_paper_cycle._record_fill_rows``): per-leg
rows carry Alpaca's CUMULATIVE ``filled_avg_price``/``filled_qty`` per stream
event, keyed (order, fill_seq, leg_index) — so per leg the max-``fill_seq``
row is the final cumulative state and earlier rows must NOT be summed.

Sign convention: positive slippage = cost. With the signed cash-flow
convention (SELL +, BUY -), ``arrival_net_mid - realized_net`` is the cost
for credit AND debit alike (receiving less credit, or paying more debit,
both lower ``realized_net`` relative to mid).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

__all__ = ["build_tca_report", "render_markdown"]

_PACKAGE_LEG_INDEX = -1  # run_paper_cycle._PACKAGE_LEG_INDEX
_PACKAGE_FILL_SYMBOL = "__package__"

_SIM_NOTE = (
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


def _population_note(venues: set[str], tiers: set[str]) -> str:
    if venues == {"alpaca_paper_sim"}:
        return _SIM_NOTE
    if not venues:
        return "Population: no arrival-quote rows observed; venue unknown."
    return (
        f"Population: venues={sorted(venues)}, tiers={sorted(tiers)} — label "
        "every downstream use with the per-venue population. Per-leg prices "
        "on multi-leg fills are venue net-allocations; NET numbers are primary."
    )


def build_tca_report(db_path: Path, *, costs: dict[str, Any] | None = None) -> dict[str, Any]:
    """One report dict over every FILLED order; fail-honest on gaps."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)  # sole-writer §A6: read-only
    conn.row_factory = sqlite3.Row
    try:
        orders = conn.execute(
            "SELECT * FROM orders WHERE status = 'filled' ORDER BY submitted_at"
        ).fetchall()
        out_orders: list[dict[str, Any]] = []
        skipped_no_evidence = 0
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
            for arr in arrivals.values():
                venues.add(arr["venue"])
                tiers.add(arr["tier"])
            fill_rows = conn.execute(
                "SELECT * FROM fills WHERE broker_order_id = ? ORDER BY leg_index, fill_seq",
                (oid,),
            ).fetchall()
            if not fill_rows:
                skipped_no_evidence += 1
                continue

            # Cumulative semantics: final state per leg = the max-fill_seq row.
            final_by_leg: dict[int, sqlite3.Row] = {}
            for row in fill_rows:
                idx = int(row["leg_index"])
                prev = final_by_leg.get(idx)
                if prev is None or int(row["fill_seq"]) > int(prev["fill_seq"]):
                    final_by_leg[idx] = row

            package_row = final_by_leg.pop(_PACKAGE_LEG_INDEX, None)
            sentinel_note: str | None = None
            if package_row is not None and final_by_leg:
                max_leg_seq = max(int(r["fill_seq"]) for r in final_by_leg.values())
                if int(package_row["fill_seq"]) > max_leg_seq:
                    # Legless TERMINAL event: per-leg cumulative state is stale.
                    final_by_leg = {}
                    sentinel_note = (
                        "per-leg fill detail is STALE (superseded by a later "
                        "legless package event); reporting package-net evidence"
                    )
                else:
                    sentinel_note = (
                        "an earlier package-sentinel fill event was superseded "
                        "by later per-leg detail and is not counted"
                    )
            if not final_by_leg and package_row is not None:
                # Legless-event fallback: the package NET price is the best
                # (and only) evidence. Report it verbatim; compute nothing.
                limit_price = spec.get("limit_price")
                out_orders.append(
                    {
                        "broker_order_id": oid,
                        "strategy_id": order["strategy_id"],
                        "evidence": "package_net_only",
                        "package": {
                            "net_price": str(_dec(package_row["price"])),
                            "quantity": str(_dec(package_row["quantity"])),
                            "note": sentinel_note
                            or (
                                "per-leg fill detail absent (recorder package "
                                "sentinel); slippage NOT computed"
                            ),
                        },
                        "net": {
                            "limit_price": limit_price,
                            "filled_at_limit": (
                                limit_price is not None
                                and _dec(limit_price) == abs(_dec(package_row["price"]))
                            ),
                        },
                        "legs": [],
                        "latency": {
                            "submit_to_fill_ms": _ms(
                                package_row["filled_at"], order["submitted_at"]
                            ),
                        },
                    }
                )
                continue

            legs: list[dict[str, Any]] = []
            realized_net = Decimal("0")
            arrival_net_mid = Decimal("0")
            missing_arrivals = 0
            latest_fill_dt: datetime | None = None
            leg_quantities: list[Decimal] = []
            for idx in sorted(final_by_leg):
                f = final_by_leg[idx]
                occ = f["occ_symbol"]
                arr = arrivals.get(occ)
                action = actions.get(occ, "")
                is_sell = action.startswith("SELL")
                price = _dec(f["price"])
                qty = _dec(f["quantity"])
                leg_quantities.append(qty)
                sign = Decimal(1) if is_sell else Decimal(-1)
                realized_net += sign * price * qty
                fill_dt = _iso(f["filled_at"])
                latest_fill_dt = fill_dt if latest_fill_dt is None else max(latest_fill_dt, fill_dt)
                leg: dict[str, Any] = {
                    "occ_symbol": occ,
                    "action": action,
                    "quantity": str(qty),
                    "fill_price": str(price),
                }
                if arr is None:
                    missing_arrivals += 1
                else:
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
                        slippage_frac_of_width=(str(slip / width) if width > 0 else None),
                        crossed_arrival_market=bool(width < 0),
                        outside_arrival_market=bool(price < min(bid, ask) or price > max(bid, ask)),
                    )
                legs.append(leg)

            if realized_net > 0:
                direction = "credit"
            elif realized_net < 0:
                direction = "debit"
            else:
                direction = "flat"
            complete = missing_arrivals == 0
            # ONE formula, both directions: cost = arrival_net_mid - realized_net.
            net_slip = (arrival_net_mid - realized_net) if complete else None
            # Package count from SPEC ratios (filled_qty / spec leg qty must be
            # one constant); indeterminate ratios fall back to totals-only.
            spec_qty = {str(leg["occ_symbol"]): _dec(leg.get("quantity", 1)) for leg in spec.get("legs", [])}
            ratios = {
                (_dec(f["quantity"]) / spec_qty[f["occ_symbol"]])
                for f in final_by_leg.values()
                if f["occ_symbol"] in spec_qty and spec_qty[f["occ_symbol"]] != 0
            }
            ratio_determinate = len(ratios) == 1
            n_spreads = ratios.pop() if ratio_determinate else Decimal(1)
            per_spread_net = abs(realized_net) / n_spreads if n_spreads else abs(realized_net)
            limit_price = spec.get("limit_price")
            snapshot_at = min((r["snapshot_at"] for r in arrivals.values()), default=None)
            out_orders.append(
                {
                    "broker_order_id": oid,
                    "strategy_id": order["strategy_id"],
                    "evidence": "per_leg",
                    "arrival_coverage": (
                        "complete" if complete else f"partial ({missing_arrivals} leg(s) missing)"
                    ),
                    "sentinel_note": sentinel_note,
                    "legs": legs,
                    "net": {
                        "direction": direction,
                        "n_spreads": str(n_spreads),
                        "arrival_net_mid": str(arrival_net_mid) if complete else None,
                        "realized_net": str(realized_net),
                        "realized_net_per_spread": str(per_spread_net),
                        "net_slippage": str(net_slip) if net_slip is not None else None,
                        "net_slippage_usd_total": (
                            str((net_slip * 100).quantize(Decimal("0.01")))
                            if net_slip is not None
                            else None
                        ),
                        "limit_price": limit_price,
                        "filled_at_limit": (
                            limit_price is not None and _dec(limit_price) == per_spread_net
                            if ratio_determinate
                            else None
                        ),
                        "ratio_determinate": ratio_determinate,
                    },
                    "latency": {
                        "submit_to_fill_ms": (
                            _ms(latest_fill_dt.isoformat(), order["submitted_at"])
                            if latest_fill_dt is not None
                            else None
                        ),
                        "snapshot_to_submit_ms": (
                            _ms(order["submitted_at"], snapshot_at)
                            if snapshot_at is not None
                            else None
                        ),
                    },
                }
            )
        note = _population_note(set(venues), set(tiers))
        report: dict[str, Any] = {
            "n_orders": len(out_orders),
            "n_skipped_no_evidence": skipped_no_evidence,
            "orders": out_orders,
            "venue": next(iter(venues)) if len(venues) == 1 else sorted(venues),
            "tier": next(iter(tiers)) if len(tiers) == 1 else sorted(tiers),
            "population_note": note,
        }
        return report
    finally:
        conn.close()


def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# TCA report — realized fills vs arrival quotes", ""]
    lines += [f"> {report['population_note']}", ""]
    lines += [
        f"Orders reported: **{report['n_orders']}** "
        f"(skipped for missing fill/arrival evidence: {report['n_skipped_no_evidence']}).",
        "",
    ]
    if report["n_orders"] == 0:
        lines += ["No filled orders in the ledger.", ""]
        return "\n".join(lines)
    for order in report["orders"]:
        lines += [f"## {order['strategy_id']} — `{order['broker_order_id']}`", ""]
        if order["evidence"] == "package_net_only":
            pkg = order["package"]
            lines += [
                f"**PACKAGE-NET EVIDENCE ONLY:** net price {pkg['net_price']} x "
                f"{pkg['quantity']} package(s); {pkg['note']}. Filled at limit "
                f"{order['net']['limit_price']}: {order['net']['filled_at_limit']}.",
                "",
            ]
            continue
        net = order["net"]
        cov = order["arrival_coverage"]
        if order.get("sentinel_note"):
            lines += [f"_Note: {order['sentinel_note']}._", ""]
        if net.get("ratio_determinate") is False:
            lines += [
                "**RATIO INDETERMINATE** — per-spread normalization undefined; "
                "all numbers below are TOTALS and filled-at-limit is not judged.",
                "",
            ]
        if cov != "complete":
            lines += [
                f"**ARRIVAL COVERAGE {cov.upper()}** — net slippage NOT computed "
                "(mismatched leg populations would fabricate a number).",
                "",
            ]
        slip_line = (
            f"Net slippage {net['net_slippage']} = ${net['net_slippage_usd_total']} "
            f"TOTAL across {net['n_spreads']} spread(s)."
            if net["net_slippage"] is not None
            else "Net slippage: not computed (partial arrival coverage)."
        )
        lines += [
            f"**NET ({net['direction']}, primary):** arrival net-mid "
            f"{net['arrival_net_mid']} → realized {net['realized_net']} total; "
            f"per-spread {net['realized_net_per_spread']} vs limit "
            f"{net['limit_price']} (filled at limit: {net['filled_at_limit']}). "
            f"{slip_line}",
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

        def _fmt_ms(v: Any) -> str:
            return f"{v:.3f} ms" if isinstance(v, int | float) else "n/a"

        lines += [
            "",
            f"Latency: submit→fill {_fmt_ms(lat.get('submit_to_fill_ms'))}; "
            f"arrival snapshot preceded submit by {_fmt_ms(lat.get('snapshot_to_submit_ms'))}.",
            "",
            "Per-leg prices above are the venue's **net-allocation** across the "
            "multi-leg package (legs can print outside their own arrival market "
            "while the net honors the limit) — read the NET line as the "
            "execution-quality fact; leg rows are decomposition. An OUTSIDE "
            "flag is an allocation artifact, not venue misconduct.",
            "",
        ]
    if "costs_assumptions" in report:
        lines += [
            "## config/costs.yaml assumptions (subset: fees, slippage — for "
            "comparison only; no calibration judgment is made here)",
            "",
            "```json",
            json.dumps(report["costs_assumptions"], indent=2, default=str),
            "```",
            "",
        ]
    return "\n".join(lines)
