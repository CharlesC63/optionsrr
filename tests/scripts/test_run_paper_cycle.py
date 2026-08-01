"""Hermetic tests for scripts/broker/run_paper_cycle.py (LOCK-029 am-002).

No network, no SDK: an ``AlpacaAdapter`` with an injected fake gateway is passed
into ``main()``. Load-bearing properties: (1) shadow mode (the default) routes
NOTHING — the fake gateway records zero ``submit_order`` calls — while writing
one decision-chain JSONL line per order; (2) tier attribution flows L1 -> L3
(the chain line and the risk/sizing activity events carry the canary strategy
id); (3) ``--route`` places exactly the sized order and records order, arrival
quotes, and streamed fills into ``state.db``; (4) risk_limits caps still bind
canary orders; (5) live-tier intents are never routed by this driver; (6) an
L1 canary rejection makes the cycle unclean (exit code 1).
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

from optionsr.agents.broker import AlpacaAdapter
from optionsr.agents.broker.tca import summarize_fill_quality
from optionsr.contracts import AccountEvent, OrderResult, OrderSpec, Quote

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "broker" / "run_paper_cycle.py"

_AS_OF = "2026-07-30T14:30:00+00:00"
_DAY = "2026-07-30"
_OCC_NEAR = "SPY   260821P00550000"
_OCC_FAR = "SPY   260821P00545000"
_ALP_NEAR = "SPY260821P00550000"
_ALP_FAR = "SPY260821P00545000"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_paper_cycle_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _isolated_activity_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Route every durable-ledger write in this module to tmp_path."""
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "_activity_guard"))


class FakeGateway:
    """Records calls; returns canned Alpaca-shaped payloads. No network."""

    def __init__(self) -> None:
        self.submit_calls: list[tuple[str, OrderSpec, bool]] = []
        self.chain_calls: list[tuple[str, str]] = []
        self.fill_events: list[AccountEvent] = []
        self.order_bodies: dict[str, dict[str, Any]] = {}
        self.get_order_calls: list[tuple[str, str]] = []

    async def get_account_numbers(self) -> list[str]:
        return ["PA123"]

    async def get_balances(self, account: str) -> dict[str, Any]:
        return {"equity": "100000.00", "cash": "100000.00", "buying_power": "200000.00"}

    async def get_positions(self, account: str) -> list[dict[str, Any]]:
        return []

    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]:
        self.chain_calls.append((symbol, expiration.isoformat()))
        return [
            {"symbol": _ALP_NEAR, "latestQuote": {"bp": "0.05", "ap": "0.07"}},
            {"symbol": _ALP_FAR, "latestQuote": {"bp": "0.02", "ap": "0.04"}},
        ]

    async def submit_order(self, account: str, order: OrderSpec, *, dry_run: bool) -> OrderResult:
        self.submit_calls.append((account, order, dry_run))
        return OrderResult(
            order_id=f"ORD-{len(self.submit_calls)}",
            status="received",
            submitted_at=datetime(2026, 7, 30, 14, 30, 1, tzinfo=UTC),
        )

    async def cancel_order(self, account: str, order_id: str) -> None:
        raise AssertionError("cancel_order must not be called by the cycle driver")

    async def get_order(self, account: str, order_id: str) -> dict[str, Any]:
        self.get_order_calls.append((account, order_id))
        return dict(self.order_bodies[order_id])

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        return
        yield  # pragma: no cover

    async def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
        for event in self.fill_events:
            yield event


def _fill_event(order_id: str) -> AccountEvent:
    return AccountEvent(
        account="PA123",
        event_type="fill",
        as_of=datetime(2026, 7, 30, 14, 32, 0, tzinfo=UTC),
        payload={
            "event": "fill",
            "timestamp": "2026-07-30T14:32:00Z",
            "order": {
                "id": order_id,
                "legs": [
                    {"symbol": _ALP_NEAR, "filled_avg_price": "0.065", "filled_qty": "1"},
                    {"symbol": _ALP_FAR, "filled_avg_price": "0.025", "filled_qty": "1"},
                ],
            },
        },
    )


def _write_allowlist(path: Path, *, canary: bool = True, live: list[str] | None = None) -> None:
    doc: dict[str, Any] = {"schema_version": 1, "paper": [], "live": live or []}
    if canary:
        doc["canary"] = [
            {
                "strategy_id": "canary_v1",
                "purpose": "one honest paper fill to exercise L1-L5 plumbing",
                "max_package_quantity": 1,
                "underlyings": ["SPY"],
                "structures": ["vertical", "single"],
                "expires": "2026-12-31",
            }
        ]
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


def _write_limits(tmp: Path, **overrides: Any) -> Path:
    """Fully operator-configured limits with synthetic TEST values (cf. test_risk)."""
    doc: dict[str, Any] = {
        "schema_version": 1,
        "kill_file": str(tmp / "KILL"),
        "halt_file": str(tmp / "HALT"),
        "checks": {
            "position_limits": {"enabled": True, "max_position_quantity": 4},
            "sleeve_cap": {
                "enabled": True,
                "max_open_orders_per_strategy": 3,
                "max_package_quantity": 2,
            },
            "greeks_budget": {"enabled": False},
            "portfolio_var": {"enabled": False},
            "regulatory_limits": {
                "enabled": True,
                "max_order_notional": 800,
                "max_working_orders_account": 8,
            },
        },
    }
    for dotted, value in overrides.items():
        node = doc
        *parents, last = dotted.split(".")
        for part in parents:
            node = node[part]
        node[last] = value
    path = tmp / "risk_limits.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


def _stage_vertical(strategies_root: Path, strategy_id: str, *, qty: int = 1) -> OrderSpec:
    from optionsr.contracts import OrderLeg

    spec = OrderSpec(
        legs=[
            OrderLeg(occ_symbol=_OCC_NEAR, action="BUY_TO_OPEN", quantity=qty),
            OrderLeg(occ_symbol=_OCC_FAR, action="SELL_TO_OPEN", quantity=qty),
        ],
        limit_price=Decimal("-0.05"),
    )
    intents = strategies_root / strategy_id / "intents"
    intents.mkdir(parents=True, exist_ok=True)
    (intents / f"{_DAY}.jsonl").write_text(spec.model_dump_json() + "\n", encoding="utf-8")
    return spec


def _env(tmp_path: Path, **limit_overrides: Any) -> dict[str, Path]:
    root = tmp_path / "cycle"
    root.mkdir(parents=True)
    paths = {
        "allowlist": root / "strategy_allowlist.yaml",
        "limits": _write_limits(root, **limit_overrides),
        "fixture": root / "account_state_fixture.yaml",
        "exit_queue": root / "exit_queue",
        "strategies": root / "strategies",
        "shadow": root / "shadow",
        "db": root / "state.db",
    }
    _write_allowlist(paths["allowlist"])
    paths["fixture"].write_text(
        'equity: "100000.00"\ncash: "100000.00"\nas_of: "2026-07-30T00:00:00+00:00"\n'
        "positions: {}\n",
        encoding="utf-8",
    )
    paths["exit_queue"].mkdir()
    paths["strategies"].mkdir()
    return paths


def _argv(paths: dict[str, Path], *extra: str) -> list[str]:
    return [
        "--allowlist",
        str(paths["allowlist"]),
        "--limits",
        str(paths["limits"]),
        "--account-fixture",
        str(paths["fixture"]),
        "--exit-queue",
        str(paths["exit_queue"]),
        "--strategies-root",
        str(paths["strategies"]),
        "--shadow-dir",
        str(paths["shadow"]),
        "--db-path",
        str(paths["db"]),
        "--as-of",
        _AS_OF,
        *extra,
    ]


def _adapter(gateway: FakeGateway, tmp_path: Path) -> AlpacaAdapter:
    return AlpacaAdapter("paper", gateway=gateway, activity_root=tmp_path)


def _shadow_lines(paths: dict[str, Path]) -> list[dict[str, Any]]:
    shadow_file = paths["shadow"] / f"{_DAY}.jsonl"
    if not shadow_file.is_file():
        return []
    return [json.loads(line) for line in shadow_file.read_text().splitlines() if line.strip()]


# --- shadow mode ------------------------------------------------------------


def test_shadow_default_routes_nothing_and_writes_decision_chain(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    _stage_vertical(paths["strategies"], "canary_v1")
    gateway = FakeGateway()
    mod = _load()

    rc = mod.main(_argv(paths), adapter=_adapter(gateway, tmp_path))

    assert rc == 0  # a fully clean cycle
    assert gateway.submit_calls == []  # NOTHING routes in shadow mode
    assert gateway.chain_calls == []  # not even a read reaches the gateway
    lines = _shadow_lines(paths)
    assert len(lines) == 1
    line = lines[0]
    assert line["mode"] == "shadow"
    assert line["routed"] is False
    assert line["l1"] == "pass"
    assert line["l2"]["verdict"] == "sized"
    assert line["l2"]["quantities"] == [1, 1]
    assert line["l3"]["verdict"] == "approved"
    # The db was auto-initialised for the L3 ledger read.
    assert paths["db"].is_file()


def test_tier_attribution_flows_l1_to_l3(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    _stage_vertical(paths["strategies"], "canary_v1")
    mod = _load()

    rc = mod.main(_argv(paths), adapter=None)  # shadow needs no adapter at all

    assert rc == 0
    line = _shadow_lines(paths)[0]
    assert line["strategy_id"] == "canary_v1"
    assert line["tier"] == "canary"
    # L2 and L3 both logged under the canary strategy id: the attribution
    # emitted by L1 reached them (the audited v1 flattening defect is closed).
    from optionsr.lib.activity_log import read_activity

    today = datetime.now(UTC).strftime("%Y-%m-%d")
    events = read_activity("broker", today)
    sized = [r for r in events if r["event"] == "broker.sizing.applied"]
    approved = [r for r in events if r["event"] == "broker.risk.approved"]
    assert sized and all(r["strategy_id"] == "canary_v1" for r in sized)
    assert approved and all(r["strategy_id"] == "canary_v1" for r in approved)


def test_shadow_is_deterministic_for_identical_inputs(tmp_path: Path) -> None:
    mod = _load()
    outputs: list[str] = []
    for run in ("a", "b"):
        paths = _env(tmp_path / run)
        _stage_vertical(paths["strategies"], "canary_v1")
        rc = mod.main(_argv(paths))
        assert rc == 0
        outputs.append((paths["shadow"] / f"{_DAY}.jsonl").read_text(encoding="utf-8"))
    assert outputs[0] == outputs[1]


def test_canary_bound_violation_makes_cycle_unclean(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    _stage_vertical(paths["strategies"], "canary_v1", qty=2)  # breaches D2 1-lot
    gateway = FakeGateway()
    mod = _load()

    rc = mod.main(_argv(paths), adapter=_adapter(gateway, tmp_path))

    assert rc == 1
    assert gateway.submit_calls == []
    lines = _shadow_lines(paths)
    assert len(lines) == 1
    assert lines[0]["l1"]["verdict"] == "rejected"
    assert "package quantity 2 exceeds" in lines[0]["l1"]["reason"]


# --- route mode -------------------------------------------------------------


def test_route_places_exactly_the_sized_order_and_records_everything(
    tmp_path: Path,
) -> None:
    paths = _env(tmp_path)
    staged = _stage_vertical(paths["strategies"], "canary_v1")
    gateway = FakeGateway()
    gateway.fill_events = [_fill_event("ORD-1")]
    mod = _load()

    rc = mod.main(
        _argv(paths, "--route", "--account", "PA123", "--fill-wait", "2"),
        adapter=_adapter(gateway, tmp_path),
    )

    assert rc == 0
    # Exactly one order placed, and it is the SIZED order (1-lot per leg).
    assert len(gateway.submit_calls) == 1
    account, placed_spec, _dry = gateway.submit_calls[0]
    assert account == "PA123"
    assert [leg.quantity for leg in placed_spec.legs] == [1, 1]
    assert [leg.occ_symbol for leg in placed_spec.legs] == [_OCC_NEAR, _OCC_FAR]
    assert placed_spec.limit_price == staged.limit_price

    conn = sqlite3.connect(str(paths["db"]))
    conn.row_factory = sqlite3.Row
    orders = conn.execute("SELECT * FROM orders;").fetchall()
    assert len(orders) == 1
    assert orders[0]["strategy_id"] == "canary_v1"
    assert orders[0]["broker_order_id"] == "ORD-1"
    quotes = conn.execute("SELECT * FROM arrival_quotes ORDER BY occ_symbol DESC;").fetchall()
    assert [(q["occ_symbol"], q["venue"], q["tier"]) for q in quotes] == [
        (_OCC_NEAR, "alpaca_paper_sim", "canary"),
        (_OCC_FAR, "alpaca_paper_sim", "canary"),
    ]
    fills = conn.execute("SELECT * FROM fills;").fetchall()
    assert len(fills) == 2
    balances = conn.execute("SELECT * FROM balances;").fetchall()
    assert len(balances) == 1  # the pre-cycle reconciliation snapshot

    # The TCA join is immediately reportable: fill-vs-arrival-mid per leg.
    rows = summarize_fill_quality(paths["db"], tier="canary")
    assert {(r.occ_symbol, r.fill_vs_mid) for r in rows} == {
        (_OCC_NEAR, Decimal("0.005")),
        (_OCC_FAR, Decimal("-0.005")),
    }
    # No shadow line in route mode (the chain goes to stdout instead).
    assert _shadow_lines(paths) == []


def test_route_requires_canary_or_paper_tier(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    _write_allowlist(paths["allowlist"], canary=False, live=["s_live"])
    _stage_vertical(paths["strategies"], "s_live")
    gateway = FakeGateway()
    mod = _load()

    rc = mod.main(
        _argv(paths, "--route", "--account", "PA123"),
        adapter=_adapter(gateway, tmp_path),
    )

    assert rc == 1  # not a clean cycle
    assert gateway.submit_calls == []  # the live intent was NEVER placed


def test_risk_limits_caps_still_bind_canary_orders(tmp_path: Path) -> None:
    # A 1-lot canary order at |-0.05| x 1 x 100 = $5 notional; cap it at $4.
    paths = _env(tmp_path, **{"checks.regulatory_limits.max_order_notional": 4})
    _stage_vertical(paths["strategies"], "canary_v1")
    gateway = FakeGateway()
    mod = _load()

    rc = mod.main(
        _argv(paths, "--route", "--account", "PA123"),
        adapter=_adapter(gateway, tmp_path),
    )

    assert rc == 1
    assert gateway.submit_calls == []  # L3 rejection blocks routing


def test_route_kill_file_blocks_canary_orders(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    (paths["limits"].parent / "KILL").write_text("", encoding="utf-8")
    _stage_vertical(paths["strategies"], "canary_v1")
    gateway = FakeGateway()
    mod = _load()

    rc = mod.main(
        _argv(paths, "--route", "--account", "PA123"),
        adapter=_adapter(gateway, tmp_path),
    )

    assert rc == 1
    assert gateway.submit_calls == []


def test_route_and_shadow_flags_are_mutually_exclusive(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    mod = _load()
    rc = mod.main(_argv(paths, "--route", "--shadow"))
    assert rc == 2


# --- fill-evidence capture hardening (gap map G8) ---------------------------


def _package_fill_event(order_id: str) -> AccountEvent:
    """A legless package-level fill event, as the WS stream may emit for mleg."""
    return AccountEvent(
        account="PA123",
        event_type="fill",
        as_of=datetime(2026, 7, 30, 14, 32, 0, tzinfo=UTC),
        payload={
            "event": "fill",
            "timestamp": "2026-07-30T14:32:00Z",
            "order": {"id": order_id},
            "price": "0.04",
            "qty": "1",
        },
    )


def test_legless_package_fill_event_records_a_package_row(tmp_path: Path) -> None:
    """A package-level fill on an mleg order must not vanish from state.db."""
    paths = _env(tmp_path)
    _stage_vertical(paths["strategies"], "canary_v1")
    gateway = FakeGateway()
    gateway.fill_events = [_package_fill_event("ORD-1")]
    mod = _load()

    rc = mod.main(
        _argv(paths, "--route", "--account", "PA123", "--fill-wait", "2"),
        adapter=_adapter(gateway, tmp_path),
    )

    assert rc == 0
    conn = sqlite3.connect(str(paths["db"]))
    conn.row_factory = sqlite3.Row
    fills = conn.execute("SELECT * FROM fills;").fetchall()
    conn.close()
    assert len(fills) == 1
    row = fills[0]
    assert row["broker_order_id"] == "ORD-1"
    assert row["leg_index"] == -1  # package sentinel: attributable to no leg
    assert row["occ_symbol"] == "__package__"
    assert row["price"] == "0.04"
    assert row["quantity"] == "1"
    # The package price is NEVER fabricated onto a real leg: the per-leg TCA
    # report (join on occ_symbol) stays empty rather than lying (am-002 D4).
    assert summarize_fill_quality(paths["db"], tier="canary") == []


def test_reconcile_backfills_fills_that_arrive_after_the_drain_window(
    tmp_path: Path,
) -> None:
    """A fill landing after --fill-wait is recovered by the standalone pass."""
    paths = _env(tmp_path)
    _stage_vertical(paths["strategies"], "canary_v1")
    gateway = FakeGateway()  # no fill events: the WS drain sees nothing
    mod = _load()

    rc = mod.main(  # default --fill-wait 0.0: the drain is skipped entirely
        _argv(paths, "--route", "--account", "PA123"),
        adapter=_adapter(gateway, tmp_path),
    )
    assert rc == 0
    conn = sqlite3.connect(str(paths["db"]))
    assert conn.execute("SELECT COUNT(*) FROM fills;").fetchone()[0] == 0
    conn.close()

    # The order fills at the venue AFTER the cycle ended.
    gateway.order_bodies["ORD-1"] = {
        "id": "ORD-1",
        "status": "filled",
        "filled_at": "2026-07-30T14:35:00Z",
        "filled_avg_price": "0.04",
        "filled_qty": "1",
        "legs": [
            {"symbol": _ALP_NEAR, "filled_avg_price": "0.065", "filled_qty": "1"},
            {"symbol": _ALP_FAR, "filled_avg_price": "0.025", "filled_qty": "1"},
        ],
    }
    rc = mod.main(
        _argv(paths, "--reconcile", "--account", "PA123"),
        adapter=_adapter(gateway, tmp_path),
    )

    assert rc == 0
    assert gateway.get_order_calls == [("PA123", "ORD-1")]
    assert len(gateway.submit_calls) == 1  # the pass places NOTHING new
    conn = sqlite3.connect(str(paths["db"]))
    conn.row_factory = sqlite3.Row
    fills = conn.execute("SELECT * FROM fills ORDER BY occ_symbol DESC;").fetchall()
    assert [(f["occ_symbol"], f["price"], f["quantity"]) for f in fills] == [
        (_OCC_NEAR, "0.065", "1"),
        (_OCC_FAR, "0.025", "1"),
    ]
    order = conn.execute("SELECT * FROM orders;").fetchone()
    assert order["status"] == "filled"
    conn.close()
    # The TCA join is now complete: the route pass snapshotted the arrivals,
    # the reconcile pass supplied the fills.
    rows = summarize_fill_quality(paths["db"], tier="canary")
    assert {(r.occ_symbol, r.fill_vs_mid) for r in rows} == {
        (_OCC_NEAR, Decimal("0.005")),
        (_OCC_FAR, Decimal("-0.005")),
    }

    # Idempotent: a second pass finds no fill-less orders and queries nothing.
    rc = mod.main(
        _argv(paths, "--reconcile", "--account", "PA123"),
        adapter=_adapter(gateway, tmp_path),
    )
    assert rc == 0
    assert gateway.get_order_calls == [("PA123", "ORD-1")]  # unchanged
    conn = sqlite3.connect(str(paths["db"]))
    assert conn.execute("SELECT COUNT(*) FROM fills;").fetchone()[0] == 2
    conn.close()


def test_reconcile_flag_excludes_route_and_shadow(tmp_path: Path) -> None:
    paths = _env(tmp_path)
    mod = _load()
    assert mod.main(_argv(paths, "--reconcile", "--route")) == 2
    assert mod.main(_argv(paths, "--reconcile", "--shadow")) == 2
