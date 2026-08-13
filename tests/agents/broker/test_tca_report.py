"""Feedback seed #11 (D5 rung 5): read-only TCA report over state.db.

First consumer of the fund's realized-fill evidence. The report measures
per-leg and NET slippage against the pre-submit arrival quotes, latencies,
and the config/costs.yaml assumptions — with the population labeled
``alpaca_paper_sim`` and the mleg caveat stated (per-leg prices on a
multi-leg fill are NET-ALLOCATIONS by the venue, not independent
executions: the first fill sold its short leg below that leg's own bid
while the net honored the limit exactly).

Fixture numbers ARE the first fill's real numbers (2026-08-13,
CAMP order a5e4a9e1): short 722P arrival 1.40/1.42 mid 1.41, filled 1.38;
long 717P arrival 1.24/1.25 mid 1.245, filled 1.23; net mid 0.165,
realized net 0.15, net slippage 0.015 ($1.50/spread).
"""

from __future__ import annotations

import json
import sqlite3
from decimal import Decimal
from pathlib import Path

from optionsr.agents.broker.tca_report import build_tca_report, render_markdown

_SPEC = {
    "legs": [
        {"occ_symbol": "SPY   260911P00722000", "action": "SELL_TO_OPEN", "quantity": 1},
        {"occ_symbol": "SPY   260911P00717000", "action": "BUY_TO_OPEN", "quantity": 1},
    ],
    "order_type": "LIMIT",
    "time_in_force": "DAY",
    "limit_price": "0.15",
}


def _fixture_db(tmp_path: Path) -> Path:
    db = tmp_path / "state.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE accounts (account_id TEXT PRIMARY KEY);
        CREATE TABLE orders (
            broker_order_id TEXT PRIMARY KEY, account_id TEXT, strategy_id TEXT,
            status TEXT, submitted_at TEXT, last_updated_at TEXT,
            spec_json TEXT, message TEXT);
        CREATE TABLE fills (
            broker_order_id TEXT, fill_seq INTEGER, leg_index INTEGER,
            occ_symbol TEXT, quantity TEXT, price TEXT, filled_at TEXT);
        CREATE TABLE arrival_quotes (
            broker_order_id TEXT, occ_symbol TEXT, bid TEXT, ask TEXT,
            mid TEXT, snapshot_at TEXT, venue TEXT, tier TEXT);
        """
    )
    conn.execute("INSERT INTO accounts VALUES ('PA-TEST')")
    conn.execute(
        "INSERT INTO orders VALUES (?,?,?,?,?,?,?,NULL)",
        (
            "ord-1",
            "PA-TEST",
            "canary-spy-vertical-01",
            "filled",
            "2026-08-13T16:51:56.175302+00:00",
            "2026-08-13T16:58:22+00:00",
            json.dumps(_SPEC),
        ),
    )
    legs = [
        ("SPY   260911P00722000", "1.4", "1.42", "1.41", "1.38", 0),
        ("SPY   260911P00717000", "1.24", "1.25", "1.245", "1.23", 1),
    ]
    for occ, bid, ask, mid, fill, idx in legs:
        conn.execute(
            "INSERT INTO arrival_quotes VALUES (?,?,?,?,?,?,?,?)",
            (
                "ord-1",
                occ,
                bid,
                ask,
                mid,
                "2026-08-13T16:51:55.543417+00:00",
                "alpaca_paper_sim",
                "canary",
            ),
        )
        conn.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?)",
            ("ord-1", 1, idx, occ, "1", fill, "2026-08-13T16:51:56.199156+00:00"),
        )
    conn.commit()
    conn.close()
    return db


def test_per_leg_slippage_signed_by_side(tmp_path: Path) -> None:
    report = build_tca_report(_fixture_db(tmp_path))
    assert report["n_orders"] == 1
    order = report["orders"][0]
    legs = {leg["occ_symbol"].strip(): leg for leg in order["legs"]}
    short = legs["SPY   260911P00722000".strip()]
    long_ = legs["SPY   260911P00717000".strip()]
    # SELL filled 1.38 vs mid 1.41: received 0.03 LESS -> cost +0.03
    assert Decimal(short["slippage_vs_mid"]) == Decimal("0.03")
    # BUY filled 1.23 vs mid 1.245: paid 0.015 LESS -> improvement -0.015
    assert Decimal(long_["slippage_vs_mid"]) == Decimal("-0.015")
    # width fractions: short width 0.02 -> 1.5x width; long width 0.01 -> -1.5x
    assert Decimal(short["slippage_frac_of_width"]) == Decimal("1.5")
    assert Decimal(long_["slippage_frac_of_width"]) == Decimal("-1.5")
    # the anomaly flag: short leg filled OUTSIDE its own arrival bid/ask
    assert short["outside_arrival_market"] is True
    assert long_["outside_arrival_market"] is True  # 1.23 < bid 1.24


def test_net_level_is_primary_and_penny_exact(tmp_path: Path) -> None:
    report = build_tca_report(_fixture_db(tmp_path))
    net = report["orders"][0]["net"]
    assert Decimal(net["arrival_net_mid"]) == Decimal("0.165")
    assert Decimal(net["realized_net"]) == Decimal("0.15")
    # credit received 0.015 under net-mid -> cost +0.015 ($1.50 per spread)
    assert Decimal(net["net_slippage"]) == Decimal("0.015")
    assert Decimal(net["net_slippage_usd_total"]) == Decimal("1.50")
    assert net["direction"] == "credit"
    assert net["limit_price"] == "0.15"
    assert net["filled_at_limit"] is True


def test_latency_and_population_labels(tmp_path: Path) -> None:
    report = build_tca_report(_fixture_db(tmp_path))
    order = report["orders"][0]
    # submit 16:51:56.175302 -> fill .199156 = 23.854 ms
    assert abs(order["latency"]["submit_to_fill_ms"] - 23.854) < 0.01
    assert order["latency"]["snapshot_to_submit_ms"] > 0  # arrival BEFORE submit
    assert report["venue"] == "alpaca_paper_sim"
    assert report["tier"] == "canary"
    # the population disclaimer must ride the report dict itself
    assert "alpaca_paper_sim" in report["population_note"]
    assert (
        "not market" in report["population_note"].lower()
        or "simulat" in report["population_note"].lower()
    )


def test_mleg_allocation_caveat_in_markdown(tmp_path: Path) -> None:
    report = build_tca_report(_fixture_db(tmp_path))
    md = render_markdown(report)
    assert "net-allocation" in md.lower() or "net allocation" in md.lower()
    assert "alpaca_paper_sim" in md
    assert "0.165" in md and "0.15" in md  # net story present
    assert "outside" in md.lower()  # the outside-arrival-market flag surfaces


def test_unfilled_orders_excluded_and_empty_db_honest(tmp_path: Path) -> None:
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE orders SET status='received'")
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    assert report["n_orders"] == 0
    md = render_markdown(report)
    assert "no filled orders" in md.lower()


# --- review-fix cycle (dual FIX 2026-08-13): the four blocking classes -------


def _insert_order(conn, oid: str, spec: dict, status: str = "filled") -> None:
    conn.execute(
        "INSERT INTO orders VALUES (?,?,?,?,?,?,?,NULL)",
        (oid, "PA-TEST", "canary-spy-vertical-01", status,
         "2026-08-13T16:51:56.175302+00:00", "2026-08-13T16:58:22+00:00", json.dumps(spec)),
    )


def test_debit_overpay_is_positive_cost(tmp_path: Path) -> None:
    """The inverted-branch bug: paying MORE debit must report a POSITIVE cost."""
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    spec = {
        "legs": [
            {"occ_symbol": "SPY   260911C00780000", "action": "BUY_TO_OPEN", "quantity": 1},
            {"occ_symbol": "SPY   260911C00785000", "action": "SELL_TO_OPEN", "quantity": 1},
        ],
        "limit_price": "0.53",
    }
    _insert_order(conn, "ord-debit", spec)
    rows = [
        ("SPY   260911C00780000", "0.98", "1.02", "1.00", "1.03", 0),  # buy: paid over mid
        ("SPY   260911C00785000", "0.49", "0.51", "0.50", "0.50", 1),  # sell at mid
    ]
    for occ, bid, ask, mid, fill, idx in rows:
        conn.execute("INSERT INTO arrival_quotes VALUES (?,?,?,?,?,?,?,?)",
                     ("ord-debit", occ, bid, ask, mid, "2026-08-13T16:51:55.543417+00:00",
                      "alpaca_paper_sim", "canary"))
        conn.execute("INSERT INTO fills VALUES (?,?,?,?,?,?,?)",
                     ("ord-debit", 1, idx, occ, "1", fill, "2026-08-13T16:51:56.199156+00:00"))
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    order = next(o for o in report["orders"] if o["broker_order_id"] == "ord-debit")
    assert order["net"]["direction"] == "debit"
    # realized -0.53 vs arrival net mid -0.50 -> cost +0.03, NOT improvement
    assert Decimal(order["net"]["net_slippage"]) == Decimal("0.03")


def test_partial_fill_cumulative_rows_not_double_counted(tmp_path: Path) -> None:
    """fills rows are CUMULATIVE per event: only the max-fill_seq row counts."""
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    # add an EARLIER partial event (fill_seq 0, half quantity) per leg
    for occ, price, idx in [
        ("SPY   260911P00722000", "1.39", 0),
        ("SPY   260911P00717000", "1.24", 1),
    ]:
        conn.execute("INSERT INTO fills VALUES (?,?,?,?,?,?,?)",
                     ("ord-1", 0, idx, occ, "1", price, "2026-08-13T16:51:56.000000+00:00"))
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    order = report["orders"][0]
    assert len(order["legs"]) == 2  # not four rows
    # realized net still the FINAL cumulative state: 1.38 - 1.23 = 0.15
    assert Decimal(order["net"]["realized_net"]) == Decimal("0.15")
    assert order["net"]["filled_at_limit"] is True


def test_package_sentinel_reported_not_missigned(tmp_path: Path) -> None:
    """__package__ (leg_index -1) is package-net evidence, never a phantom buy."""
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM fills")  # leave only the sentinel
    conn.execute("INSERT INTO fills VALUES (?,?,?,?,?,?,?)",
                 ("ord-1", 1, -1, "__package__", "1", "0.15",
                  "2026-08-13T16:51:56.199156+00:00"))
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    order = report["orders"][0]
    assert order["evidence"] == "package_net_only"
    assert order["package"]["net_price"] == "0.15"
    assert order["net"]["filled_at_limit"] is True
    md = render_markdown(report)
    assert "PACKAGE-NET EVIDENCE ONLY" in md
    assert "slippage NOT computed" in md


def test_partial_arrival_coverage_never_fabricates_net_slippage(tmp_path: Path) -> None:
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM arrival_quotes WHERE occ_symbol LIKE '%717%'")
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    order = report["orders"][0]
    assert order["arrival_coverage"].startswith("partial")
    assert order["net"]["net_slippage"] is None
    assert order["net"]["arrival_net_mid"] is None
    md = render_markdown(report)
    assert "ARRIVAL COVERAGE PARTIAL" in md
    assert "not computed" in md.lower()


def test_multi_lot_per_spread_normalization(tmp_path: Path) -> None:
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE fills SET quantity='2'")
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    net = report["orders"][0]["net"]
    assert net["n_spreads"] == "2"
    assert Decimal(net["realized_net"]) == Decimal("0.30")  # total
    assert Decimal(net["realized_net_per_spread"]) == Decimal("0.15")
    assert net["filled_at_limit"] is True  # per-spread vs limit, not total
    md = render_markdown(report)
    assert "TOTAL across 2 spread(s)" in md


def test_report_counts_render(tmp_path: Path) -> None:
    report = build_tca_report(_fixture_db(tmp_path))
    md = render_markdown(report)
    assert "Orders reported: **1**" in md
    assert "skipped for missing fill/arrival evidence: 0" in md


# --- verifier-round fixes (NEW-1/2/3) ----------------------------------------


def test_zero_arrival_order_renders_without_crash(tmp_path: Path) -> None:
    """NEW-1: an order with fills but NO arrival rows must render, not crash."""
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM arrival_quotes")
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    md = render_markdown(report)  # must not raise
    assert "ARRIVAL COVERAGE PARTIAL" in md
    assert "n/a" in md  # snapshot latency unavailable, rendered honestly


def test_stale_perleg_superseded_by_later_sentinel(tmp_path: Path) -> None:
    """NEW-2: a LATER legless package event supersedes stale per-leg state."""
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO fills VALUES (?,?,?,?,?,?,?)",
        ("ord-1", 5, -1, "__package__", "2", "0.15", "2026-08-13T16:53:00+00:00"),
    )
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    order = report["orders"][0]
    assert order["evidence"] == "package_net_only"
    assert "STALE" in order["package"]["note"]


def test_earlier_sentinel_ignored_with_note(tmp_path: Path) -> None:
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO fills VALUES (?,?,?,?,?,?,?)",
        ("ord-1", 0, -1, "__package__", "1", "0.15", "2026-08-13T16:51:00+00:00"),
    )
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    order = report["orders"][0]
    assert order["evidence"] == "per_leg"
    assert Decimal(order["net"]["realized_net"]) == Decimal("0.15")
    assert "superseded" in (order["sentinel_note"] or "")


def test_ratio_spread_indeterminate_flags_totals_only(tmp_path: Path) -> None:
    """NEW-3: a 2x3 ratio package must not fake a per-spread normalization."""
    db = _fixture_db(tmp_path)
    conn = sqlite3.connect(db)
    spec = {
        "legs": [
            {"occ_symbol": "SPY   260911P00722000", "action": "SELL_TO_OPEN", "quantity": 2},
            {"occ_symbol": "SPY   260911P00717000", "action": "BUY_TO_OPEN", "quantity": 3},
        ],
        "limit_price": "0.15",
    }
    conn.execute("UPDATE orders SET spec_json=?", (json.dumps(spec),))
    # fills: 2 and 3 -> ratio 1 for both legs (ONE package) -> determinate n=1
    conn.execute("UPDATE fills SET quantity='2' WHERE occ_symbol LIKE '%722%'")
    conn.execute("UPDATE fills SET quantity='3' WHERE occ_symbol LIKE '%717%'")
    conn.commit()
    conn.close()
    report = build_tca_report(db)
    net = report["orders"][0]["net"]
    assert net["ratio_determinate"] is True
    assert net["n_spreads"] == "1"  # one 2x3 package, NOT min(qty)=2
