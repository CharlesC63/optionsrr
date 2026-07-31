"""Hermetic tests for the max-loss basis + the operator's risk ladder.

Covers the 2026-07-30 change set (risk_limits.yaml header, commit 8f18c12):

* ``max_loss.package_max_loss`` -- hand-computed per-structure pins, fail-loud
  paths for everything it cannot bound.
* ``kelly_capped`` on the MAX-LOSS basis -- including the credit-spread case
  where the old premium-notional basis produced a 62x larger count (the defect
  named in the header NOTE, pinned so it cannot regress).
* The L2 ladder ceiling (clamp-after-rule; canary ``fixed_contracts`` 1-lot
  untouched) and the L3 ``per_trade_max_loss`` backstop (reject, exempt
  risk-reducing, fail closed on every ambiguity).
* The staged ``total_heat`` / ``buying_power_allocation`` checks failing
  closed when enabled (no L5 v1 data source).
* ``ReconciliationReader.tier_fill_stats`` -- the read-only live-rung fills
  counter (tier-scoped so canary plumbing fills never escalate the live rung).
* The shipped ``config/runtime/risk_limits.yaml`` transcription pin: every
  machine-readable ladder value equals the operator's header prose.

Ladder numbers inside tmp_path fixtures are synthetic TEST values (cf.
test_risk.py); only the shipped-file pin asserts the operator's real ones.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml

from optionsr.agents.broker import (
    AccountSnapshot,
    AccountStateError,
    ReconciliationReader,
    SizingError,
    SizingNode,
)
from optionsr.agents.broker.max_loss import package_max_loss, parse_ladder, resolve_cap_pct
from optionsr.agents.broker.reconciliation_schema import CREATE_STATEMENTS
from optionsr.agents.broker.risk import RiskError, RiskNode, RiskRejected
from optionsr.agents.broker.symbology import occ_symbol
from optionsr.contracts import OrderLeg, OrderSpec

_FIXED_CLOCK = datetime(2026, 7, 30, 12, 0, 0, tzinfo=UTC)
_REPO_ROOT = Path(__file__).resolve().parents[3]
_SHIPPED_LIMITS = _REPO_ROOT / "config" / "runtime" / "risk_limits.yaml"

# OCC-21 symbols (root space-padded to 6 chars).
_PUT_550 = occ_symbol("SPY", date(2026, 8, 21), "P", 550)
_PUT_545 = occ_symbol("SPY", date(2026, 8, 21), "P", 545)
_PUT_549 = occ_symbol("SPY", date(2026, 8, 21), "P", 549)
_CALL_5000 = occ_symbol("SPXW", date(2026, 6, 18), "C", 5000)
_CALL_5100 = occ_symbol("SPXW", date(2026, 6, 18), "C", 5100)
_CALL_5000_JUL = occ_symbol("SPXW", date(2026, 7, 17), "C", 5000)
_PUT_4000 = occ_symbol("SPXW", date(2026, 6, 18), "P", 4000)


@pytest.fixture(autouse=True)
def _isolated_activity_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Route every durable-ledger write in this module to tmp_path."""
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "_activity_guard"))


def _order(legs: list[tuple[str, str, int]], price: str) -> OrderSpec:
    return OrderSpec(
        legs=[OrderLeg(occ_symbol=s, action=a, quantity=q) for s, a, q in legs],
        limit_price=Decimal(price),
    )


def _debit_vertical(price: str = "-0.05", qty: int = 1) -> OrderSpec:
    return _order(
        [(_PUT_550, "BUY_TO_OPEN", qty), (_PUT_545, "SELL_TO_OPEN", qty)],
        price,
    )


def _credit_vertical(price: str = "2.00", qty: int = 1) -> OrderSpec:
    return _order(
        [(_CALL_5000, "SELL_TO_OPEN", qty), (_CALL_5100, "BUY_TO_OPEN", qty)],
        price,
    )


# ---------------------------------------------------------------------------
# package_max_loss -- hand-computed structure pins
# ---------------------------------------------------------------------------


def test_debit_vertical_max_loss_is_the_debit_paid() -> None:
    # 550/545 put debit at -0.05: max loss = 0.05 x 100 = $5 per package.
    assert package_max_loss(_debit_vertical("-0.05")) == Decimal("5.00")


def test_credit_vertical_max_loss_is_width_minus_credit() -> None:
    # 5000/5100 call credit at +2.00: width 100 -> (100 - 2) x 100 = $9,800.
    assert package_max_loss(_credit_vertical("2.00")) == Decimal("9800.00")


def test_long_single_max_loss_is_the_debit() -> None:
    spec = _order([(_CALL_5000, "BUY_TO_OPEN", 1)], "-1.50")
    assert package_max_loss(spec) == Decimal("150.00")


def test_long_only_multi_leg_debit_is_bounded_by_the_debit() -> None:
    # Long strangle: every leg bought, net debit -3.00 -> $300 per package.
    spec = _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_PUT_4000, "BUY_TO_OPEN", 1)], "-3.00")
    assert package_max_loss(spec) == Decimal("300.00")


def test_short_single_cannot_be_bounded() -> None:
    spec = _order([(_CALL_5000, "SELL_TO_OPEN", 1)], "1.00")
    with pytest.raises(SizingError, match="cannot bound max loss"):
        package_max_loss(spec)


def test_equity_leg_cannot_be_bounded() -> None:
    spec = _order([("AAPL", "BUY_TO_OPEN", 1)], "-150.00")
    with pytest.raises(SizingError, match="all-option structures"):
        package_max_loss(spec)


def test_calendar_cannot_be_bounded() -> None:
    spec = _order(
        [(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5000_JUL, "SELL_TO_OPEN", 1)],
        "-1.00",
    )
    with pytest.raises(SizingError, match="cannot bound max loss"):
        package_max_loss(spec)


def test_unequal_leg_quantities_cannot_be_bounded() -> None:
    spec = _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5100, "SELL_TO_OPEN", 2)], "-1.00")
    with pytest.raises(SizingError, match="cannot bound max loss"):
        package_max_loss(spec)


def test_credit_at_or_above_width_is_degenerate() -> None:
    # 550/549 put credit +1.50 on a 1-wide vertical: credit >= width.
    spec = _order([(_PUT_550, "SELL_TO_OPEN", 1), (_PUT_549, "BUY_TO_OPEN", 1)], "1.50")
    with pytest.raises(SizingError, match="degenerate"):
        package_max_loss(spec)


def test_zero_net_limit_is_undefined() -> None:
    with pytest.raises(SizingError, match="zero net limit"):
        package_max_loss(_debit_vertical("0"))


def test_long_only_package_must_be_a_debit() -> None:
    spec = _order([(_CALL_5000, "BUY_TO_OPEN", 1)], "1.00")
    with pytest.raises(SizingError, match="net debit"):
        package_max_loss(spec)


# ---------------------------------------------------------------------------
# kelly_capped on the MAX-LOSS basis (the header-NOTE defect, pinned)
# ---------------------------------------------------------------------------


class FakeReader:
    def __init__(self, equity: str = "100000.00") -> None:
        self._snapshot = AccountSnapshot(
            equity=Decimal(equity),
            cash=Decimal(equity),
            positions={},
            as_of=_FIXED_CLOCK,
        )

    def snapshot(self) -> AccountSnapshot:
        return self._snapshot


class RaisingReader:
    def snapshot(self) -> AccountSnapshot:
        raise AccountStateError("no state.db and no fixture")


def _write_edge_stats(root: Path, strategy_id: str, *, mean: float, var: float) -> None:
    d = root / strategy_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "edge_stats.json").write_text(f'{{"mean": {mean}, "var": {var}}}', encoding="utf-8")


def _sizing_node(tmp_path: Path, **kwargs: Any) -> SizingNode:
    edge_root = tmp_path / "strategies"
    _write_edge_stats(edge_root, "strat1", mean=0.01, var=0.02)  # kelly 0.5 -> capped 0.25
    defaults: dict[str, Any] = {
        "account_state_reader": FakeReader(),
        "edge_stats_root": edge_root,
        "clock": lambda: _FIXED_CLOCK,
        "activity_root": tmp_path / "activity",
    }
    defaults.update(kwargs)
    return SizingNode(**defaults)


def test_kelly_credit_spread_sizes_on_max_loss_not_premium_notional(tmp_path: Path) -> None:
    """THE defect pin: premium-notional sizing gave a 62x larger count.

    Budget = 0.25 x 100,000 = $25,000. A 5000/5100 call credit at +2.00 risks
    $9,800/package (width - credit) but collects only $200 premium notional:

    * max-loss basis (correct):     25,000 // 9,800 = 2 packages
    * premium-notional (the defect): 25,000 // 200  = 125 packages

    A regression to the premium basis flips the count from 2 to 125 and this
    test fails on the exact number.
    """
    node = _sizing_node(tmp_path)
    result = node.size(
        _credit_vertical("2.00"), strategy_id="strat1", rule="kelly_capped", params={}
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [2, 2]
    premium_notional_count = int(Decimal("25000") // (Decimal("2.00") * 100))
    assert premium_notional_count == 125  # what the defect would have sized
    assert result.sized_order.legs[0].quantity != premium_notional_count
    assert result.inputs["basis"] == "max_loss_per_package"
    assert result.inputs["package_max_loss"] == Decimal("9800.00")
    assert result.inputs["target_notional"] == Decimal("25000")


def test_kelly_debit_vertical_count_matches_old_basis(tmp_path: Path) -> None:
    # For a debit vertical, max loss == premium notional (the debit paid), so
    # the fixed historical count is preserved: 25,000 // 500 = 50.
    node = _sizing_node(tmp_path)
    result = node.size(
        _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5100, "SELL_TO_OPEN", 1)], "-5.00"),
        strategy_id="strat1",
        rule="kelly_capped",
        params={},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [50, 50]


def test_kelly_on_unboundable_structure_fails_loud(tmp_path: Path) -> None:
    node = _sizing_node(tmp_path)
    with pytest.raises(SizingError, match="all-option structures"):
        node.size(
            _order([("AAPL", "BUY_TO_OPEN", 1)], "-150.00"),
            strategy_id="strat1",
            rule="kelly_capped",
            params={"spot_price": "150"},
        )


def test_kelly_floors_to_one_package_with_warning(tmp_path: Path) -> None:
    # Budget 25,000 < one 300-wide... use tiny equity: 0.25 x 1000 = 250 < 9,800.
    node = _sizing_node(tmp_path, account_state_reader=FakeReader("1000.00"))
    result = node.size(
        _credit_vertical("2.00"), strategy_id="strat1", rule="kelly_capped", params={}
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [1, 1]
    assert any("floored" in w for w in result.warnings)


# ---------------------------------------------------------------------------
# L2 ladder ceiling (post-rule clamp; canary fixed_contracts untouched)
# ---------------------------------------------------------------------------


def _write_limits(
    tmp_path: Path,
    *,
    ladder: bool = True,
    per_trade_enabled: bool = True,
    heat_enabled: bool = False,
    bp_enabled: bool = False,
    ladder_overrides: dict[str, Any] | None = None,
) -> Path:
    """Operator-shaped limits file with synthetic TEST values (cf. test_risk)."""
    doc: dict[str, Any] = {
        "schema_version": 1,
        "kill_file": str(tmp_path / "KILL"),
        "halt_file": str(tmp_path / "HALT"),
        "checks": {
            "position_limits": {"enabled": True, "max_position_quantity": 1000},
            "sleeve_cap": {
                "enabled": True,
                "max_open_orders_per_strategy": 100,
                "max_package_quantity": 1000,
            },
            "greeks_budget": {"enabled": False},
            "portfolio_var": {"enabled": False},
            "regulatory_limits": {
                "enabled": True,
                "max_order_notional": 100000000,
                "max_working_orders_account": 100,
            },
            "per_trade_max_loss": {"enabled": per_trade_enabled},
            "total_heat": {"enabled": heat_enabled, "max_total_heat_pct_of_equity": 0.20},
            "buying_power_allocation": {
                "enabled": bp_enabled,
                "max_buying_power_allocation_pct": 0.60,
                "min_reserve_pct": 0.40,
            },
        },
    }
    if ladder:
        block: dict[str, Any] = {
            "paper_max_loss_pct_of_equity": 0.05,
            "live_base_max_loss_pct_of_equity": 0.03,
            "live_escalated_max_loss_pct_of_equity": 0.05,
            "live_escalation_min_fills": 50,
            "live_escalation_requires_positive_cumulative_net": True,
            "max_concurrent_positions": 6,
        }
        block.update(ladder_overrides or {})
        doc["per_trade_max_loss_ladder"] = {k: v for k, v in block.items() if v is not None}
    path = tmp_path / "risk_limits.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return path


def test_ladder_clamps_fixed_notional_package_count(tmp_path: Path) -> None:
    # Rule sizes 10,000 // 200 = 50 packages; paper cap 0.05 x 100,000 = 5,000;
    # per-package max loss 200 -> ceiling 25. Clamp 50 -> 25 with a warning.
    node = _sizing_node(tmp_path, limits_path=_write_limits(tmp_path), mode="paper")
    result = node.size(
        _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5100, "SELL_TO_OPEN", 1)], "-2.00"),
        strategy_id="s",
        rule="fixed_notional",
        params={"target_notional": "10000"},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [25, 25]
    assert any("ladder clamped" in w for w in result.warnings)
    assert result.inputs["ladder"]["package_ceiling"] == 25


def test_ladder_leaves_canary_fixed_contracts_untouched(tmp_path: Path) -> None:
    # The daily canary: fixed_contracts 1-lot, far-OTM debit vertical, ladder
    # wired exactly as run_paper_cycle wires it -> byte-identical quantities,
    # zero warnings.
    node = _sizing_node(tmp_path, limits_path=_write_limits(tmp_path), mode="paper")
    result = node.size(
        _debit_vertical("-0.05"),
        strategy_id="canary_v1",
        rule="fixed_contracts",
        params={"contracts": 1},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [1, 1]
    assert result.warnings == []


def test_one_package_over_the_cap_fails_closed(tmp_path: Path) -> None:
    # Equity 1,000 -> paper cap $50 < one package's $200 max loss.
    node = _sizing_node(
        tmp_path,
        account_state_reader=FakeReader("1000.00"),
        limits_path=_write_limits(tmp_path),
        mode="paper",
    )
    with pytest.raises(SizingError, match="exceeds the per-trade ladder cap"):
        node.size(
            _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5100, "SELL_TO_OPEN", 1)], "-2.00"),
            strategy_id="s",
            rule="fixed_contracts",
            params={"contracts": 1},
        )


def test_staged_ladder_without_mode_fails_closed(tmp_path: Path) -> None:
    node = _sizing_node(tmp_path, limits_path=_write_limits(tmp_path), mode=None)
    with pytest.raises(SizingError, match="no paper/live mode"):
        node.size(
            _debit_vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 1}
        )


def test_absent_ladder_block_means_no_ceiling(tmp_path: Path) -> None:
    # A pre-ladder limits file: rules behave exactly as before the block shipped.
    node = _sizing_node(tmp_path, limits_path=_write_limits(tmp_path, ladder=False), mode="paper")
    result = node.size(
        _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5100, "SELL_TO_OPEN", 1)], "-2.00"),
        strategy_id="s",
        rule="fixed_notional",
        params={"target_notional": "10000"},
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [50, 50]
    assert result.inputs["ladder"] == {"status": "absent-not-staged"}


def test_malformed_ladder_block_fails_closed(tmp_path: Path) -> None:
    limits = _write_limits(tmp_path, ladder_overrides={"live_base_max_loss_pct_of_equity": None})
    node = _sizing_node(tmp_path, limits_path=limits, mode="paper")
    with pytest.raises(SizingError, match="live_base_max_loss_pct_of_equity"):
        node.size(
            _debit_vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 1}
        )


def test_live_mode_without_fills_counter_fails_closed(tmp_path: Path) -> None:
    node = _sizing_node(tmp_path, limits_path=_write_limits(tmp_path), mode="live")
    with pytest.raises(SizingError, match="fills counter"):
        node.size(
            _debit_vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 1}
        )


@pytest.mark.parametrize(
    ("fills", "net", "expected_packages"),
    [
        (0, "0", 15),  # zero live fills -> base 3% rung: 3,000 // 200 = 15
        (49, "100.00", 15),  # one fill short -> still base
        (50, "-1.00", 15),  # 50 fills but negative net -> still base
        (50, "100.00", 25),  # earned: 5% rung -> 5,000 // 200 = 25
    ],
)
def test_live_rung_escalates_only_on_counter_evidence(
    tmp_path: Path, fills: int, net: str, expected_packages: int
) -> None:
    node = _sizing_node(
        tmp_path,
        limits_path=_write_limits(tmp_path),
        mode="live",
        live_fill_stats=lambda: (fills, Decimal(net)),
    )
    result = node.size(
        _order([(_CALL_5000, "BUY_TO_OPEN", 1), (_CALL_5100, "SELL_TO_OPEN", 1)], "-2.00"),
        strategy_id="s",
        rule="fixed_notional",
        params={"target_notional": "10000"},
    )
    assert result.sized_order.legs[0].quantity == expected_packages


def test_risk_reducing_orders_are_exempt_from_the_ceiling(tmp_path: Path) -> None:
    # All *_TO_CLOSE: the ceiling must never trap the exit direction.
    node = _sizing_node(tmp_path, limits_path=_write_limits(tmp_path), mode="paper")
    closing = _order([(_CALL_5000, "SELL_TO_CLOSE", 1), (_CALL_5100, "BUY_TO_CLOSE", 1)], "1.00")
    result = node.size(
        closing, strategy_id="s", rule="fixed_notional", params={"target_notional": "10000"}
    )
    assert [leg.quantity for leg in result.sized_order.legs] == [100, 100]
    assert result.inputs["ladder"] == {"status": "exempt-risk-reducing"}


def test_missing_equity_fails_closed_not_silent(tmp_path: Path) -> None:
    node = _sizing_node(
        tmp_path,
        account_state_reader=RaisingReader(),
        limits_path=_write_limits(tmp_path),
        mode="paper",
    )
    with pytest.raises(AccountStateError):
        node.size(
            _debit_vertical(), strategy_id="s", rule="fixed_contracts", params={"contracts": 1}
        )


# ---------------------------------------------------------------------------
# L3 per_trade_max_loss backstop + staged heat/BP checks
# ---------------------------------------------------------------------------


class FakeLedger:
    def positions(self, account_id: str) -> dict[str, Decimal]:
        return {}

    def open_orders(self, account_id: str, strategy_id: str | None = None) -> list[dict[str, Any]]:
        return []


def _risk_node(limits: Path, **kwargs: Any) -> RiskNode:
    defaults: dict[str, Any] = {
        "ledger_reader": FakeLedger(),
        "account_id": "acct-test",
        "limits_path": limits,
        "mode": "paper",
        "account_state_reader": FakeReader("10000.00"),
        "clock": lambda: _FIXED_CLOCK,
    }
    defaults.update(kwargs)
    return RiskNode(**defaults)


def test_backstop_rejects_order_over_the_cap(tmp_path: Path) -> None:
    # Paper cap 0.05 x 10,000 = $500; one credit-vertical package risks $9,800.
    node = _risk_node(_write_limits(tmp_path))
    with pytest.raises(RiskRejected) as excinfo:
        node.review(_credit_vertical("2.00"), strategy_id="s")
    assert excinfo.value.check == "per_trade_max_loss"
    assert Decimal(excinfo.value.observed) == Decimal("9800.00")
    assert Decimal(excinfo.value.limit) == Decimal("500.00")


def test_backstop_multiplies_by_package_count(tmp_path: Path) -> None:
    # $5/package debit vertical: 100 packages = $500 = cap -> pass (not >);
    # 101 packages = $505 > $500 -> reject.
    node = _risk_node(_write_limits(tmp_path))
    decision = node.review(_debit_vertical("-0.05", qty=100), strategy_id="s")
    assert decision.checks["per_trade_max_loss"] == "pass"
    with pytest.raises(RiskRejected) as excinfo:
        node.review(_debit_vertical("-0.05", qty=101), strategy_id="s")
    assert excinfo.value.check == "per_trade_max_loss"


def test_backstop_exempts_risk_reducing_orders(tmp_path: Path) -> None:
    # An all-*_TO_CLOSE order is exempt even when UNBOUNDABLE (a short-single
    # buy-back's mirror): the kill arm's exits must never be trapped.
    node = _risk_node(_write_limits(tmp_path))
    closing = _order([(_CALL_5000, "SELL_TO_CLOSE", 1)], "1.00")
    decision = node.review(closing, strategy_id="s")
    assert decision.checks["per_trade_max_loss"] == "pass"
    assert decision.inputs["per_trade_max_loss"] == "exempt-risk-reducing"


def test_backstop_enabled_without_ladder_block_fails_closed(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path, ladder=False))
    with pytest.raises(RiskError, match="stages no"):
        node.review(_debit_vertical(), strategy_id="s")


def test_backstop_without_mode_fails_closed(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path), mode=None)
    with pytest.raises(RiskError, match="no paper/live mode"):
        node.review(_debit_vertical(), strategy_id="s")


def test_backstop_without_account_state_reader_fails_closed(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path), account_state_reader=None)
    with pytest.raises(RiskError, match="no account-state reader"):
        node.review(_debit_vertical(), strategy_id="s")


def test_backstop_equity_read_failure_fails_closed(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path), account_state_reader=RaisingReader())
    with pytest.raises(RiskError, match="equity read failed"):
        node.review(_debit_vertical(), strategy_id="s")


def test_backstop_unboundable_open_structure_fails_closed(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path))
    naked_short = _order([(_CALL_5000, "SELL_TO_OPEN", 1)], "1.00")
    with pytest.raises(RiskError, match="cannot bound"):
        node.review(naked_short, strategy_id="s")


def test_backstop_live_mode_without_counter_fails_closed(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path), mode="live")
    with pytest.raises(RiskError, match="fills counter"):
        node.review(_debit_vertical(), strategy_id="s")


def test_backstop_live_rungs_follow_the_counter(tmp_path: Path) -> None:
    # 80 x $5 = $400: over the base 3% cap ($300), under the earned 5% ($500).
    limits = _write_limits(tmp_path)
    base = _risk_node(limits, mode="live", live_fill_stats=lambda: (0, Decimal("0")))
    with pytest.raises(RiskRejected) as excinfo:
        base.review(_debit_vertical("-0.05", qty=80), strategy_id="s")
    assert excinfo.value.check == "per_trade_max_loss"
    earned = _risk_node(limits, mode="live", live_fill_stats=lambda: (50, Decimal("1.00")))
    decision = earned.review(_debit_vertical("-0.05", qty=80), strategy_id="s")
    assert decision.checks["per_trade_max_loss"] == "pass"


@pytest.mark.parametrize("check", ["total_heat", "buying_power_allocation"])
def test_staged_checks_fail_closed_if_enabled(tmp_path: Path, check: str) -> None:
    kwargs = {"heat_enabled": check == "total_heat", "bp_enabled": check != "total_heat"}
    node = _risk_node(_write_limits(tmp_path, **kwargs))
    with pytest.raises(RiskError) as excinfo:
        node.review(_debit_vertical(), strategy_id="s")
    assert not isinstance(excinfo.value, RiskRejected)
    assert "no data source" in str(excinfo.value)


def test_disabled_backstop_is_skipped_and_recorded(tmp_path: Path) -> None:
    node = _risk_node(_write_limits(tmp_path, per_trade_enabled=False))
    decision = node.review(_credit_vertical("2.00"), strategy_id="s")
    assert decision.checks["per_trade_max_loss"] == "skipped-disabled"


def test_pre_ladder_limits_files_still_review_unchanged(tmp_path: Path) -> None:
    # A limits file with NO optional checks and NO ladder block (every yaml
    # that predates this change set) must approve exactly as before, with the
    # absence recorded rather than silently dropped.
    doc = yaml.safe_load(_write_limits(tmp_path).read_text(encoding="utf-8"))
    for name in ("per_trade_max_loss", "total_heat", "buying_power_allocation"):
        del doc["checks"][name]
    del doc["per_trade_max_loss_ladder"]
    path = tmp_path / "pre_ladder.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    node = _risk_node(path, mode=None, account_state_reader=None)
    decision = node.review(_credit_vertical("2.00"), strategy_id="s")
    assert decision.checks["per_trade_max_loss"] == "absent-not-staged"
    assert decision.checks["total_heat"] == "absent-not-staged"
    assert decision.checks["buying_power_allocation"] == "absent-not-staged"


# ---------------------------------------------------------------------------
# tier_fill_stats -- the read-only live-rung fills counter
# ---------------------------------------------------------------------------

_AS_OF_ISO = "2026-07-30T14:30:00+00:00"


def _make_db_with_fills(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript("".join(CREATE_STATEMENTS))
        conn.execute(
            "INSERT INTO accounts (account_id, venue, created_at, last_seen_at) VALUES (?,?,?,?)",
            ("acct-1", "tastytrade_cert", _AS_OF_ISO, _AS_OF_ISO),
        )
        for order_id, tier, venue in (
            ("ORD-LIVE", "live", "tastytrade_cert"),
            ("ORD-CANARY", "canary", "alpaca_paper_sim"),
        ):
            conn.execute(
                "INSERT INTO orders (broker_order_id, account_id, strategy_id, status, "
                "submitted_at, last_updated_at, spec_json, message) VALUES (?,?,?,?,?,?,?,?)",
                (order_id, "acct-1", "s", "filled", _AS_OF_ISO, _AS_OF_ISO, "{}", None),
            )
            conn.execute(
                "INSERT INTO arrival_quotes (broker_order_id, occ_symbol, bid, ask, mid, "
                "snapshot_at, venue, tier) VALUES (?,?,?,?,?,?,?,?)",
                (order_id, _CALL_5000, "1.00", "1.10", "1.05", _AS_OF_ISO, venue, tier),
            )
        # Two live fills (net cash flow -(2.00 + 0.50) = -2.50) and one canary
        # fill that must NEVER reach the live counter.
        for order_id, seq, qty, price in (
            ("ORD-LIVE", 1, "1", "2.00"),
            ("ORD-LIVE", 2, "1", "0.50"),
            ("ORD-CANARY", 1, "1", "9.99"),
        ):
            conn.execute(
                "INSERT INTO fills (broker_order_id, fill_seq, leg_index, occ_symbol, "
                "quantity, price, filled_at) VALUES (?,?,?,?,?,?,?)",
                (order_id, seq, 0, _CALL_5000, qty, price, _AS_OF_ISO),
            )
        conn.commit()
    finally:
        conn.close()


def test_tier_fill_stats_counts_only_the_requested_tier(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    _make_db_with_fills(db)
    reader = ReconciliationReader(db)
    count, net = reader.tier_fill_stats("live")
    assert count == 2
    assert net == Decimal("-2.50")
    canary_count, _canary_net = reader.tier_fill_stats("canary")
    assert canary_count == 1  # the plumbing fill stays quarantined in its tier


def test_tier_fill_stats_empty_db_keeps_the_base_rung(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    conn = sqlite3.connect(db)
    conn.executescript("".join(CREATE_STATEMENTS))
    conn.close()
    assert ReconciliationReader(db).tier_fill_stats("live") == (0, Decimal("0"))


def test_tier_fill_stats_rejects_unknown_tier(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    conn = sqlite3.connect(db)
    conn.executescript("".join(CREATE_STATEMENTS))
    conn.close()
    with pytest.raises(ValueError, match="unknown tier"):
        ReconciliationReader(db).tier_fill_stats("prod")


# ---------------------------------------------------------------------------
# Shipped-file transcription pin (operator header prose -> machine keys)
# ---------------------------------------------------------------------------


def test_shipped_ladder_transcribes_the_operator_header_exactly() -> None:
    """Every machine-readable value equals the operator's header prose.

    Header (commit 8f18c12, lines 3-14): live 3% max-loss per trade escalating
    to 5% after 50 fills with positive cumulative net; 4-6 concurrent
    positions; total heat <= 20%; buying-power allocation <= 60%, reserve >=
    40%; paper runs the full 5% profile from day one. This pin makes any
    silent drift between prose and keys a test failure.
    """
    raw = yaml.safe_load(_SHIPPED_LIMITS.read_text(encoding="utf-8"))
    ladder = parse_ladder(raw)
    assert ladder is not None
    assert ladder.paper_pct == Decimal("0.05")
    assert ladder.live_base_pct == Decimal("0.03")
    assert ladder.live_escalated_pct == Decimal("0.05")
    assert ladder.live_escalation_min_fills == 50
    assert ladder.live_escalation_requires_positive_cumulative_net is True
    assert ladder.max_concurrent_positions == 6
    checks = raw["checks"]
    assert checks["per_trade_max_loss"]["enabled"] is True
    assert checks["total_heat"]["enabled"] is False
    assert Decimal(str(checks["total_heat"]["max_total_heat_pct_of_equity"])) == Decimal("0.20")
    assert checks["buying_power_allocation"]["enabled"] is False
    assert Decimal(
        str(checks["buying_power_allocation"]["max_buying_power_allocation_pct"])
    ) == Decimal("0.60")
    assert Decimal(str(checks["buying_power_allocation"]["min_reserve_pct"])) == Decimal("0.40")
    # With zero live fills the live rung must resolve to its 3% base.
    assert resolve_cap_pct(
        ladder, "live", live_fill_count=0, live_cumulative_net=Decimal("0")
    ) == Decimal("0.03")
    # Paper runs the full 5% profile from day one, fills irrelevant.
    assert resolve_cap_pct(ladder, "paper") == Decimal("0.05")
