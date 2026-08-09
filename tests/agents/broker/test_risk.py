"""Hermetic tests for the L3 Risk node (LOCK-029 amendment-1 §A3; D17).

No network, no SDK, no real filesystem outside ``tmp_path`` -- except the one
shipped-scaffold test, which READS ``config/runtime/risk_limits.yaml`` from the
repo to pin its fail-closed null semantics. A fake ledger reader is injected.
The load-bearing properties: (1) the shipped null scaffold approves NOTHING,
(2) a fully operator-configured file approves a valid order and passes the
``OrderSpec`` through byte-identical (D17 never-rewrite), (3) every missing
required cap fails closed with ``RiskError`` (not a rejection), (4) each
configured check has a rejecting path, (5) checks with no L5 v1 data source
(Greeks budget / portfolio VaR) fail closed if enabled.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml

from optionsr.agents.broker.risk import RiskDecision, RiskError, RiskNode, RiskRejected
from optionsr.contracts import OrderLeg, OrderSpec

_FROZEN = datetime(2026, 7, 8, 13, 30, 0, tzinfo=UTC)
_OCC = "AAPL  260117C00150000"
_EQUITY = "AAPL"
# A symbol no test order touches: neutral spec_json filler for working-order rows.
_NEUTRAL = "ZZZT  260117C00010000"
_REPO_ROOT = Path(__file__).resolve().parents[3]
_SHIPPED_LIMITS = _REPO_ROOT / "config" / "runtime" / "risk_limits.yaml"


@pytest.fixture(autouse=True)
def _isolated_activity_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Route EVERY durable-ledger write in this module to tmp_path.

    ``log_activity`` resolves ``OPTIONSRR_ACTIVITY_ROOT`` at write time (its
    documented worktree seam); without this guard, any test that omits an
    explicit ``activity_root`` would write fabricated approved/rejected events
    into the real ``optionsr_logs/activity/`` ledger.
    """
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "_activity_guard"))


def _clock() -> datetime:
    return _FROZEN


def _spec(
    symbol: str = _OCC,
    action: str = "BUY_TO_OPEN",
    quantity: int = 1,
    price: str = "-1.00",
) -> OrderSpec:
    return OrderSpec(
        legs=[OrderLeg(occ_symbol=symbol, action=action, quantity=quantity)],
        limit_price=Decimal(price),
    )


def _working_order(strategy_id: str, spec: OrderSpec | None = None) -> dict[str, Any]:
    """A ledger working-order row shaped like ReconciliationReader.open_orders().

    ``spec_json`` is mandatory on real rows; defaults to a 1-lot order on a
    symbol no test touches so pending-exposure folding stays inert unless a
    test opts in with an explicit spec.
    """
    spec = spec or _spec(symbol=_NEUTRAL)
    return {
        "strategy_id": strategy_id,
        "status": "live",
        "spec_json": spec.model_dump_json(),
    }


class FakeLedger:
    """Injected read-only ledger double (satisfies the LedgerReader protocol)."""

    def __init__(
        self,
        positions: dict[str, Decimal] | None = None,
        orders: list[dict[str, Any]] | None = None,
    ) -> None:
        self._positions = positions or {}
        self._orders = orders or []

    def positions(self, account_id: str) -> dict[str, Decimal]:
        return dict(self._positions)

    def open_orders(self, account_id: str, strategy_id: str | None = None) -> list[dict[str, Any]]:
        if strategy_id is None:
            return list(self._orders)
        return [o for o in self._orders if o.get("strategy_id") == strategy_id]


class RaisingLedger:
    """Every read detonates -- for the fail-closed ledger-error path."""

    def positions(self, account_id: str) -> dict[str, Decimal]:
        raise OSError("state.db unreadable")

    def open_orders(self, account_id: str, strategy_id: str | None = None) -> list[dict[str, Any]]:
        raise OSError("state.db unreadable")


def _valid_config(tmp_path: Path, **overrides: Any) -> Path:
    """A fully operator-configured limits file with synthetic TEST values.

    The numbers here are test fixture data, not operational thresholds -- the
    shipped scaffold stays all-null (LOCK-040 §D6.1).
    """
    doc: dict[str, Any] = {
        "schema_version": 1,
        "kill_file": str(tmp_path / "KILL"),
        "halt_file": str(tmp_path / "HALT"),
        "checks": {
            "position_limits": {"enabled": True, "max_position_quantity": 10},
            "sleeve_cap": {
                "enabled": True,
                "max_open_orders_per_strategy": 5,
                "max_package_quantity": 10,
            },
            "greeks_budget": {"enabled": False},
            "portfolio_var": {"enabled": False},
            "regulatory_limits": {
                "enabled": True,
                "max_order_notional": 10000,
                "max_working_orders_account": 10,
            },
        },
    }
    for dotted, value in overrides.items():
        node = doc
        *parents, last = dotted.split(".")
        for part in parents:
            node = node[part]
        node[last] = value
    path = tmp_path / "risk_limits.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


def _node(
    limits: Path,
    ledger: Any = None,
    activity_root: Path | None = None,
) -> RiskNode:
    return RiskNode(
        ledger_reader=ledger if ledger is not None else FakeLedger(),
        account_id="acct-test",
        limits_path=limits,
        clock=_clock,
        activity_root=activity_root,
    )


# -- null-scaffold semantics (operator-required tests) -------------------------


def test_shipped_limits_are_operator_supplied_and_complete() -> None:
    """The shipped config is the operator's ratified profile, fully supplied.

    History: this file shipped as a NULL SCAFFOLD (every value null, L3
    refuses all orders) until the operator set the aggressive-laddered
    profile on 2026-07-30 (commit 8f18c12, LOCK-040 §D6.1 ceremony). This
    test now pins the post-ratification invariant: every operator-required
    value is present (no nulls anywhere the scaffold had them), the flag
    paths are absolute, and the two data-source-less checks stay disabled.
    A regression to a partially-null file would silently fail-close L3 —
    surface it here instead.
    """
    import yaml

    raw = yaml.safe_load(_SHIPPED_LIMITS.read_text(encoding="utf-8"))
    # H1 (addendum 55): the shipped flags are repo:-anchored — machine-portable,
    # resolved to absolute at config load. The old absolute-literal pin would
    # re-detach the kill switch on any non-laptop machine.
    assert str(raw["kill_file"]).startswith("repo:")
    assert str(raw["halt_file"]).startswith("repo:")
    checks = raw["checks"]
    assert checks["position_limits"]["max_position_quantity"] is not None
    assert checks["sleeve_cap"]["max_open_orders_per_strategy"] is not None
    assert checks["sleeve_cap"]["max_package_quantity"] is not None
    assert checks["regulatory_limits"]["max_order_notional"] is not None
    assert checks["regulatory_limits"]["max_working_orders_account"] is not None
    # No L5 v1 data source for either; enabling without one fails closed.
    assert checks["greeks_budget"]["enabled"] is False
    assert checks["portfolio_var"]["enabled"] is False


def test_operator_supplied_config_approves_a_valid_order(tmp_path: Path) -> None:
    node = _node(_valid_config(tmp_path))
    decision = node.review(_spec(), strategy_id="strat-x")
    assert isinstance(decision, RiskDecision)
    assert decision.as_of == _FROZEN
    assert decision.checks["kill_file"] == "pass"
    assert decision.checks["halt_file"] == "pass"
    assert decision.checks["position_limits"] == "pass"
    assert decision.checks["sleeve_cap"] == "pass"
    assert decision.checks["regulatory_limits"] == "pass"
    assert decision.checks["greeks_budget"] == "skipped-disabled"
    assert decision.checks["portfolio_var"] == "skipped-disabled"


@pytest.mark.parametrize(
    "dotted",
    [
        "kill_file",
        "halt_file",
        "checks.position_limits.max_position_quantity",
        "checks.sleeve_cap.max_open_orders_per_strategy",
        "checks.sleeve_cap.max_package_quantity",
        "checks.regulatory_limits.max_order_notional",
        "checks.regulatory_limits.max_working_orders_account",
    ],
)
def test_each_missing_required_value_fails_closed_with_risk_error(
    tmp_path: Path, dotted: str
) -> None:
    node = _node(_valid_config(tmp_path, **{dotted: None}))
    with pytest.raises(RiskError) as excinfo:
        node.review(_spec(), strategy_id="strat-x")
    assert not isinstance(excinfo.value, RiskRejected)
    assert "not configured" in str(excinfo.value)


@pytest.mark.parametrize("check", ["greeks_budget", "portfolio_var"])
def test_no_data_source_checks_fail_closed_if_enabled(tmp_path: Path, check: str) -> None:
    node = _node(_valid_config(tmp_path, **{f"checks.{check}.enabled": True}))
    with pytest.raises(RiskError) as excinfo:
        node.review(_spec(), strategy_id="strat-x")
    assert not isinstance(excinfo.value, RiskRejected)
    assert "no data source" in str(excinfo.value)


# -- one rejecting path per configured check -----------------------------------


def test_kill_file_present_rejects(tmp_path: Path) -> None:
    limits = _valid_config(tmp_path)
    (tmp_path / "KILL").touch()
    with pytest.raises(RiskRejected) as excinfo:
        _node(limits).review(_spec(), strategy_id="strat-x")
    assert excinfo.value.check == "kill_file"
    assert (tmp_path / "KILL").exists()  # L3 never clears it


def test_halt_file_present_rejects(tmp_path: Path) -> None:
    limits = _valid_config(tmp_path)
    (tmp_path / "HALT").touch()
    with pytest.raises(RiskRejected) as excinfo:
        _node(limits).review(_spec(), strategy_id="strat-x")
    assert excinfo.value.check == "halt_file"


def test_position_limit_breach_rejects(tmp_path: Path) -> None:
    ledger = FakeLedger(positions={_OCC: Decimal(9)})
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), ledger).review(_spec(quantity=2), strategy_id="strat-x")
    assert excinfo.value.check == "position_limits"
    assert excinfo.value.observed == "11"


def test_short_side_position_breach_rejects_on_absolute_value(tmp_path: Path) -> None:
    ledger = FakeLedger(positions={_OCC: Decimal(-9)})
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), ledger).review(
            _spec(action="SELL_TO_OPEN", quantity=2), strategy_id="strat-x"
        )
    assert excinfo.value.check == "position_limits"


def test_sleeve_working_order_cap_rejects(tmp_path: Path) -> None:
    orders = [_working_order("strat-x") for _ in range(5)]
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), FakeLedger(orders=orders)).review(
            _spec(), strategy_id="strat-x"
        )
    assert excinfo.value.check == "sleeve_cap"
    assert excinfo.value.observed == "6"


def test_sleeve_cap_counts_only_this_strategys_orders(tmp_path: Path) -> None:
    orders = [_working_order("other") for _ in range(5)]
    decision = _node(_valid_config(tmp_path), FakeLedger(orders=orders)).review(
        _spec(), strategy_id="strat-x"
    )
    assert decision.checks["sleeve_cap"] == "pass"


def test_package_quantity_cap_rejects(tmp_path: Path) -> None:
    # Position cap widened so the package cap (still 10) is the check that trips.
    limits = _valid_config(tmp_path, **{"checks.position_limits.max_position_quantity": 100})
    with pytest.raises(RiskRejected) as excinfo:
        _node(limits).review(_spec(quantity=11), strategy_id="strat-x")
    assert excinfo.value.check == "sleeve_cap"


def test_order_notional_cap_rejects(tmp_path: Path) -> None:
    # 2.00 x 60 packages x 100 multiplier = 12,000 > 10,000 cap. Earlier caps
    # widened so the notional cap is the check that trips.
    limits = _valid_config(
        tmp_path,
        **{
            "checks.position_limits.max_position_quantity": 100,
            "checks.sleeve_cap.max_package_quantity": 100,
        },
    )
    with pytest.raises(RiskRejected) as excinfo:
        _node(limits).review(_spec(quantity=60, price="-2.00"), strategy_id="strat-x")
    assert excinfo.value.check == "regulatory_limits"


def test_equity_orders_use_multiplier_one_for_notional(tmp_path: Path) -> None:
    # 25.00 x 100 shares x 1 = 2,500 <= 10,000: approved. Share-scale caps so
    # the equity order clears the quantity checks and exercises the multiplier.
    limits = _valid_config(
        tmp_path,
        **{
            "checks.position_limits.max_position_quantity": 1000,
            "checks.sleeve_cap.max_package_quantity": 1000,
        },
    )
    decision = _node(limits).review(
        _spec(symbol=_EQUITY, quantity=100, price="-25.00"), strategy_id="strat-x"
    )
    assert decision.checks["regulatory_limits"] == "pass"


def test_account_working_order_cap_rejects(tmp_path: Path) -> None:
    orders = [_working_order(f"s{i}") for i in range(10)]
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), FakeLedger(orders=orders)).review(_spec(), strategy_id="s99")
    assert excinfo.value.check == "regulatory_limits"


# -- risk-reducing orders are never trapped (review finding, exit-deadlock fix) --


def test_risk_reducing_order_on_over_cap_position_is_approved(tmp_path: Path) -> None:
    # Over-cap long (12 vs cap 10): a partial close 12 -> 11 stays over cap but
    # does not WORSEN it, so it must pass -- blocking the risk-reducing
    # direction would trap the position (the kill arm's exits route through L3).
    ledger = FakeLedger(positions={_OCC: Decimal(12)})
    decision = _node(_valid_config(tmp_path), ledger).review(
        _spec(action="SELL_TO_CLOSE", quantity=1), strategy_id="strat-x"
    )
    assert decision.checks["position_limits"] == "pass"


def test_risk_reducing_short_cover_on_over_cap_position_is_approved(tmp_path: Path) -> None:
    ledger = FakeLedger(positions={_OCC: Decimal(-12)})
    decision = _node(_valid_config(tmp_path), ledger).review(
        _spec(action="BUY_TO_CLOSE", quantity=1), strategy_id="strat-x"
    )
    assert decision.checks["position_limits"] == "pass"


def test_over_cap_exit_is_not_deadlocked_by_the_package_cap(tmp_path: Path) -> None:
    # The reviewed deadlock: position 150, position cap 100, package cap 20.
    # A 20-lot partial close must now clear position_limits (130 < 150) AND the
    # package cap (20 <= 20) -- the position is exitable in 20-lot slices.
    ledger = FakeLedger(positions={_OCC: Decimal(150)})
    limits = _valid_config(
        tmp_path,
        **{
            "checks.position_limits.max_position_quantity": 100,
            "checks.sleeve_cap.max_package_quantity": 20,
            "checks.regulatory_limits.max_order_notional": 100000,
        },
    )
    decision = _node(limits, ledger).review(
        _spec(action="SELL_TO_CLOSE", quantity=20), strategy_id="strat-x"
    )
    assert decision.checks["position_limits"] == "pass"
    assert decision.checks["sleeve_cap"] == "pass"


def test_increasing_an_over_cap_position_still_rejects(tmp_path: Path) -> None:
    ledger = FakeLedger(positions={_OCC: Decimal(12)})
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), ledger).review(
            _spec(action="BUY_TO_OPEN", quantity=1), strategy_id="strat-x"
        )
    assert excinfo.value.check == "position_limits"


# -- working-order exposure folds into position limits (review finding, fail-open fix) --


def test_pending_working_buys_fold_into_the_position_cap(tmp_path: Path) -> None:
    # First 6-lot approved and now working; a second 6-lot against the same
    # (still empty) positions table must see 6 pending + 6 new = 12 > 10.
    working = [_working_order("strat-x", _spec(quantity=6))]
    ledger = FakeLedger(positions={}, orders=working)
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), ledger).review(_spec(quantity=6), strategy_id="strat-x")
    assert excinfo.value.check == "position_limits"
    assert excinfo.value.observed == "12"


def test_pending_working_sells_bound_short_exposure(tmp_path: Path) -> None:
    working = [_working_order("strat-x", _spec(action="SELL_TO_OPEN", quantity=6))]
    ledger = FakeLedger(positions={}, orders=working)
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), ledger).review(
            _spec(action="SELL_TO_OPEN", quantity=6), strategy_id="strat-x"
        )
    assert excinfo.value.check == "position_limits"


def test_pending_exposure_is_directional_not_netted(tmp_path: Path) -> None:
    # A working SELL does not license a bigger BUY: worst case assumes the sell
    # may NOT fill, so buys are bounded against current + pending buys alone.
    working = [_working_order("strat-x", _spec(action="SELL_TO_OPEN", quantity=6))]
    ledger = FakeLedger(positions={_OCC: Decimal(8)}, orders=working)
    with pytest.raises(RiskRejected) as excinfo:
        _node(_valid_config(tmp_path), ledger).review(_spec(quantity=3), strategy_id="strat-x")
    assert excinfo.value.check == "position_limits"
    assert excinfo.value.observed == "11"  # 8 current + 3 new; the sell is ignored


def test_working_order_missing_spec_json_is_a_risk_error(tmp_path: Path) -> None:
    ledger = FakeLedger(orders=[{"strategy_id": "x", "status": "live"}])
    with pytest.raises(RiskError, match="missing spec_json"):
        _node(_valid_config(tmp_path), ledger).review(_spec(), strategy_id="s")


def test_working_order_malformed_spec_json_is_a_risk_error(tmp_path: Path) -> None:
    row = {"strategy_id": "x", "status": "live", "spec_json": "not json at all"}
    ledger = FakeLedger(orders=[row])
    with pytest.raises(RiskError, match="failed to parse"):
        _node(_valid_config(tmp_path), ledger).review(_spec(), strategy_id="s")


# -- kill/halt path resolution (review findings: ~, relative, unstat-able) ------


def test_tilde_kill_path_expands_to_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "KILL").touch()
    limits = _valid_config(tmp_path, kill_file="~/KILL")
    with pytest.raises(RiskRejected) as excinfo:
        _node(limits).review(_spec(), strategy_id="s")
    assert excinfo.value.check == "kill_file"


def test_relative_kill_path_is_a_risk_error(tmp_path: Path) -> None:
    limits = _valid_config(tmp_path, kill_file="relative/KILL")
    with pytest.raises(RiskError, match="absolute path"):
        _node(limits).review(_spec(), strategy_id="s")


def test_unstatable_kill_path_fails_closed(tmp_path: Path) -> None:
    # ENOTDIR: the configured path's parent is a regular file -- the flag can
    # never be evaluated, which must never silently read as "off".
    blocker = tmp_path / "blocker"
    blocker.touch()
    limits = _valid_config(tmp_path, kill_file=str(blocker / "KILL"))
    with pytest.raises(RiskError, match="cannot evaluate"):
        _node(limits).review(_spec(), strategy_id="s")


# -- config defects fail closed -------------------------------------------------


def test_missing_limits_file_is_a_risk_error(tmp_path: Path) -> None:
    with pytest.raises(RiskError, match="not found"):
        _node(tmp_path / "absent.yaml").review(_spec(), strategy_id="s")


def test_non_mapping_yaml_is_a_risk_error(tmp_path: Path) -> None:
    path = tmp_path / "risk_limits.yaml"
    path.write_text("- just\n- a\n- list\n", encoding="utf-8")
    with pytest.raises(RiskError, match="not a mapping"):
        _node(path).review(_spec(), strategy_id="s")


def test_schema_version_mismatch_is_a_risk_error(tmp_path: Path) -> None:
    with pytest.raises(RiskError, match="schema_version"):
        _node(_valid_config(tmp_path, schema_version=2)).review(_spec(), strategy_id="s")


def test_unknown_check_name_is_a_risk_error(tmp_path: Path) -> None:
    limits = _valid_config(tmp_path)
    doc = yaml.safe_load(limits.read_text(encoding="utf-8"))
    doc["checks"]["position_limitz"] = {"enabled": True}  # typo'd check
    limits.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(RiskError, match="unknown check"):
        _node(limits).review(_spec(), strategy_id="s")


def test_missing_check_block_is_a_risk_error(tmp_path: Path) -> None:
    limits = _valid_config(tmp_path)
    doc = yaml.safe_load(limits.read_text(encoding="utf-8"))
    del doc["checks"]["sleeve_cap"]
    limits.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(RiskError, match="sleeve_cap"):
        _node(limits).review(_spec(), strategy_id="s")


def test_non_boolean_enabled_is_a_risk_error(tmp_path: Path) -> None:
    node = _node(_valid_config(tmp_path, **{"checks.position_limits.enabled": "yes please"}))
    with pytest.raises(RiskError, match="enabled must be a boolean"):
        node.review(_spec(), strategy_id="s")


def test_non_positive_cap_is_a_risk_error(tmp_path: Path) -> None:
    node = _node(_valid_config(tmp_path, **{"checks.position_limits.max_position_quantity": 0}))
    with pytest.raises(RiskError, match="positive integer"):
        node.review(_spec(), strategy_id="s")


def test_ledger_read_failure_is_a_risk_error_not_a_pass(tmp_path: Path) -> None:
    with pytest.raises(RiskError, match="ledger read failed"):
        _node(_valid_config(tmp_path), RaisingLedger()).review(_spec(), strategy_id="s")


# -- D17 invariants ---------------------------------------------------------------


def test_never_rewrite_approved_order_is_byte_identical(tmp_path: Path) -> None:
    sized = _spec(quantity=3, price="-1.25")
    decision = _node(_valid_config(tmp_path)).review(sized, strategy_id="strat-x")
    assert decision.approved_order is sized  # the very same frozen object
    assert decision.approved_order.model_dump_json() == sized.model_dump_json()


def test_deterministic_decision_for_identical_inputs(tmp_path: Path) -> None:
    limits = _valid_config(tmp_path)
    ledger = FakeLedger(positions={_OCC: Decimal(2)})
    one = _node(limits, ledger).review(_spec(), strategy_id="strat-x")
    two = _node(limits, ledger).review(_spec(), strategy_id="strat-x")
    assert one.model_dump_json() == two.model_dump_json()


# -- durable activity log ----------------------------------------------------------


def _read_events(activity_root: Path) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for path in sorted(activity_root.rglob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            lines.append(json.loads(line))
    return lines


def test_approval_logs_counts_only(tmp_path: Path) -> None:
    activity = tmp_path / "activity"
    node = _node(_valid_config(tmp_path), activity_root=activity)
    node.review(_spec(quantity=2, price="-3.00"), strategy_id="strat-x")
    events = [e for e in _read_events(activity) if e["event"] == "broker.risk.approved"]
    assert len(events) == 1
    assert events[0]["leg_count"] == 1
    assert events[0]["package_count"] == 2
    # Counts only: no dollar figure in the durable ledger.
    assert "notional" not in json.dumps(events[0]).lower()


def test_rejection_logs_check_and_reason(tmp_path: Path) -> None:
    activity = tmp_path / "activity"
    limits = _valid_config(tmp_path)
    (tmp_path / "KILL").touch()
    with pytest.raises(RiskRejected):
        _node(limits, activity_root=activity).review(_spec(), strategy_id="strat-x")
    events = [e for e in _read_events(activity) if e["event"] == "broker.risk.rejected"]
    assert len(events) == 1
    assert events[0]["check"] == "kill_file"


# --- H1 (migration runbook, addendum 55): repo:-prefixed flag paths ----------


def test_repo_prefixed_kill_path_resolves_against_repo_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``repo:<relative>`` resolves against the CODE's repo root at CONFIG-LOAD
    time, so one committed risk_limits.yaml yields the correct machine-local
    absolute path on every machine (the H1 kill-switch-detachment fix). The
    checker's absolute-only doctrine is untouched — it receives an absolute
    path and its tri-state semantics are unchanged."""
    from optionsr.agents.broker import risk as risk_module

    monkeypatch.setattr(risk_module, "_REPO_ROOT", tmp_path)
    (tmp_path / "optionsr_logs" / "runtime").mkdir(parents=True)
    (tmp_path / "optionsr_logs" / "runtime" / "KILL").touch()
    limits = _valid_config(tmp_path, kill_file="repo:optionsr_logs/runtime/KILL")
    with pytest.raises(RiskRejected) as excinfo:
        _node(limits).review(_spec(), strategy_id="s")
    assert excinfo.value.check == "kill_file"


def test_repo_prefixed_kill_path_absent_approves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from optionsr.agents.broker import risk as risk_module

    monkeypatch.setattr(risk_module, "_REPO_ROOT", tmp_path)
    (tmp_path / "optionsr_logs" / "runtime").mkdir(parents=True)
    limits = _valid_config(tmp_path, kill_file="repo:optionsr_logs/runtime/KILL")
    decision = _node(limits).review(_spec(), strategy_id="s")
    assert decision.checks["kill_file"] == "pass"


def test_bare_relative_kill_path_still_refused_after_repo_prefix_lands(
    tmp_path: Path,
) -> None:
    # The repo: prefix is EXPLICIT; a bare relative path keeps failing closed
    # (the original doctrine — pinned above in
    # test_relative_kill_path_is_a_risk_error — must survive this feature).
    limits = _valid_config(tmp_path, kill_file="relative/KILL")
    with pytest.raises(RiskError, match="absolute path"):
        _node(limits).review(_spec(), strategy_id="s")


def test_shipped_risk_limits_yaml_flag_paths_are_machine_portable() -> None:
    """The committed config must carry repo:-anchored flag paths — an absolute
    /Users/<name>/ literal detaches the kill switch on every other machine
    (H1; the mini's broker would read 'switch off' forever)."""
    import yaml as _yaml

    repo_root = Path(__file__).resolve().parents[3]
    raw = _yaml.safe_load(
        (repo_root / "config" / "runtime" / "risk_limits.yaml").read_text(encoding="utf-8")
    )
    assert str(raw["kill_file"]).startswith("repo:"), raw["kill_file"]
    assert str(raw["halt_file"]).startswith("repo:"), raw["halt_file"]


@pytest.mark.parametrize(
    "bad",
    [
        "repo:/optionsr_logs/runtime/KILL",  # leading slash: pathlib DISCARDS the root
        "repo: optionsr_logs/runtime/KILL",  # leading space survives the join
        "repo:~/optionsr_logs/KILL",  # ~ is literal after a join, never expanded
        "repo:optionsr_logs/runtime/KILL ",  # trailing whitespace
        "repo:",  # empty remainder stats the repo DIR
        "repo:../../../etc/KILL",  # escapes the repo root
    ],
)
def test_malformed_repo_remainder_fails_closed(
    bad: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review blocking finding (2026-08-09, executed repro): every malformed
    ``repo:`` remainder must be a RiskError at config load — never a resolved
    path that can read 'flag absent -> approve'. The leading-slash case is the
    killer: pathlib's absolute-operand-wins join silently discards the repo
    root and the switch detaches to a SIP-sealed path that can never exist."""
    from optionsr.agents.broker import risk as risk_module

    monkeypatch.setattr(risk_module, "_REPO_ROOT", tmp_path)
    (tmp_path / "optionsr_logs" / "runtime").mkdir(parents=True)
    (tmp_path / "optionsr_logs" / "runtime" / "KILL").touch()  # operator flag IS present
    limits = _valid_config(tmp_path, kill_file=bad)
    with pytest.raises(RiskError, match="repo:"):
        _node(limits).review(_spec(), strategy_id="s")
