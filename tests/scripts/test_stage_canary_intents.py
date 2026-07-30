"""Hermetic tests for scripts/broker/stage_canary_intents.py (LOCK-029 am-002).

No network: explicit ``--strikes`` mode needs no adapter at all; chain mode
injects an ``AlpacaAdapter`` with a fake gateway. Load-bearing properties:
(1) the staged file is exactly what ``FileStrategyLoader`` parses, (2) the
staged order is a canary-shaped 1-lot 2-leg defined-risk vertical that clears
the am-002 D2 bounds at L1, (3) chain mode picks strikes by moneyness from the
chain read and prices the spread at the quote midpoints.
"""

from __future__ import annotations

import importlib.util
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from optionsr.agents.broker import AlpacaAdapter, FileStrategyLoader, IntentNode
from optionsr.contracts import AccountEvent, OrderResult, OrderSpec, Quote

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "broker" / "stage_canary_intents.py"

_DAY = "2026-07-30"
_AS_OF = datetime(2026, 7, 30, 13, 30, 0, tzinfo=UTC)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("stage_canary_intents_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _isolated_activity_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "_activity_guard"))


def _argv(tmp_path: Path, *extra: str) -> list[str]:
    return [
        "--strategy-id",
        "canary_v1",
        "--root",
        str(tmp_path / "strategies"),
        "--day",
        _DAY,
        "--expiration",
        "2026-08-21",
        *extra,
    ]


def _staged(tmp_path: Path) -> list[OrderSpec]:
    loader = FileStrategyLoader(strategies_root=tmp_path / "strategies")
    return loader.load_intents("canary_v1", _AS_OF, "canary")


# --- explicit (hermetic) mode ----------------------------------------------


def test_explicit_mode_emits_loader_parseable_debit_vertical(tmp_path: Path) -> None:
    mod = _load()
    rc = mod.main(_argv(tmp_path, "--strikes", "545,550", "--limit-price", "-0.05"))
    assert rc == 0

    specs = _staged(tmp_path)
    assert len(specs) == 1
    spec = specs[0]
    # Debit put vertical: BUY the near (higher) strike, SELL the far, 1 lot each.
    assert [leg.occ_symbol for leg in spec.legs] == [
        "SPY   260821P00550000",
        "SPY   260821P00545000",
    ]
    assert [leg.action for leg in spec.legs] == ["BUY_TO_OPEN", "SELL_TO_OPEN"]
    assert [leg.quantity for leg in spec.legs] == [1, 1]
    assert spec.limit_price == Decimal("-0.05")
    assert spec.order_type == "LIMIT"
    assert spec.time_in_force == "DAY"


def test_credit_direction_inverts_actions_and_sign(tmp_path: Path) -> None:
    mod = _load()
    rc = mod.main(
        _argv(tmp_path, "--strikes", "550,545", "--limit-price", "0.05", "--direction", "credit")
    )
    assert rc == 0
    spec = _staged(tmp_path)[0]
    assert [leg.action for leg in spec.legs] == ["SELL_TO_OPEN", "BUY_TO_OPEN"]
    assert spec.limit_price == Decimal("0.05")


def test_staged_intent_clears_the_l1_canary_bounds(tmp_path: Path) -> None:
    """stage tool -> FileStrategyLoader -> L1 canary tier: accepted end-to-end."""
    mod = _load()
    assert mod.main(_argv(tmp_path, "--strikes", "545,550", "--limit-price", "-0.05")) == 0

    allowlist = tmp_path / "strategy_allowlist.yaml"
    allowlist.write_text(
        "schema_version: 1\n"
        "paper: []\n"
        "live: []\n"
        "canary:\n"
        "  - strategy_id: canary_v1\n"
        "    purpose: one honest paper fill to exercise L1-L5 plumbing\n"
        "    max_package_quantity: 1\n"
        "    underlyings: [SPY]\n"
        "    structures: [vertical]\n"
        '    expires: "2026-12-31"\n',
        encoding="utf-8",
    )
    queue = tmp_path / "exit_queue"
    queue.mkdir()
    node = IntentNode(
        exit_queue_dir=queue,
        allowlist_path=allowlist,
        strategy_loader=FileStrategyLoader(strategies_root=tmp_path / "strategies"),
        clock=lambda: _AS_OF,
        activity_root=tmp_path,
    )
    batch = node.emit()
    assert batch.canary_rejections == []
    assert [(i.strategy_id, i.tier) for i in batch.new_intents] == [("canary_v1", "canary")]


def test_overwrite_by_default_append_on_flag(tmp_path: Path) -> None:
    mod = _load()
    args = _argv(tmp_path, "--strikes", "545,550", "--limit-price", "-0.05")
    assert mod.main(args) == 0
    assert mod.main(args) == 0  # rerun overwrites: still exactly one intent
    assert len(_staged(tmp_path)) == 1
    assert mod.main([*args, "--append"]) == 0
    assert len(_staged(tmp_path)) == 2


def test_mode_conflicts_and_bad_prices_fail_loud(tmp_path: Path) -> None:
    mod = _load()
    # Neither mode given.
    assert mod.main(_argv(tmp_path)) == 2
    # Both modes given.
    assert (
        mod.main(
            _argv(
                tmp_path,
                "--strikes",
                "545,550",
                "--limit-price",
                "-0.05",
                "--otm-pct",
                "0.07",
            )
        )
        == 2
    )
    # A debit vertical with a credit-signed price.
    assert mod.main(_argv(tmp_path, "--strikes", "545,550", "--limit-price", "0.05")) == 1
    # Equal strikes are not a vertical.
    assert mod.main(_argv(tmp_path, "--strikes", "550,550", "--limit-price", "-0.05")) == 1


# --- chain mode -------------------------------------------------------------


class ChainGateway:
    """Fake gateway serving one SPY put chain with quotes. No network."""

    def __init__(self) -> None:
        self.chain_calls: list[tuple[str, str]] = []

    async def get_account_numbers(self) -> list[str]:
        return ["PA123"]

    async def get_balances(self, account: str) -> dict[str, Any]:
        return {}

    async def get_positions(self, account: str) -> list[dict[str, Any]]:
        return []

    async def get_option_chain(self, symbol: str, expiration: date) -> list[dict[str, Any]]:
        self.chain_calls.append((symbol, expiration.isoformat()))
        quotes = {
            560: ("0.05", "0.07"),
            555: ("0.02", "0.04"),
            550: ("0.01", "0.03"),
            545: ("0.01", "0.02"),
        }
        return [
            {
                "symbol": f"SPY260821P00{strike}000",
                "latestQuote": {"bp": bp, "ap": ap},
            }
            for strike, (bp, ap) in quotes.items()
        ]

    async def submit_order(self, account: str, order: OrderSpec, *, dry_run: bool) -> OrderResult:
        raise AssertionError("the staging tool must never place an order")

    async def cancel_order(self, account: str, order_id: str) -> None:
        raise AssertionError("the staging tool must never cancel an order")

    async def stream_quotes(self, symbols: Sequence[str]) -> AsyncIterator[Quote]:
        return
        yield  # pragma: no cover

    async def stream_account(self, account: str) -> AsyncIterator[AccountEvent]:
        return
        yield  # pragma: no cover


def test_chain_mode_selects_strikes_by_moneyness_and_prices_at_mid(tmp_path: Path) -> None:
    mod = _load()
    gateway = ChainGateway()
    adapter = AlpacaAdapter("paper", gateway=gateway, activity_root=tmp_path)

    rc = mod.main(
        _argv(
            tmp_path,
            "--otm-pct",
            "0.07",
            "--width",
            "5",
            "--spot",
            "600",
        ),
        adapter=adapter,
    )

    assert rc == 0
    assert gateway.chain_calls == [("SPY", "2026-08-21")]
    spec = _staged(tmp_path)[0]
    # Put target 600 * 0.93 = 558 -> near = 560; far target 555 -> far = 555.
    assert [leg.occ_symbol for leg in spec.legs] == [
        "SPY   260821P00560000",
        "SPY   260821P00555000",
    ]
    assert [leg.action for leg in spec.legs] == ["BUY_TO_OPEN", "SELL_TO_OPEN"]
    # Net debit = mid(0.06) - mid(0.03) = 0.03 -> limit -0.03.
    assert spec.limit_price == Decimal("-0.03")


def test_chain_mode_requires_all_three_parameters(tmp_path: Path) -> None:
    mod = _load()
    gateway = ChainGateway()
    adapter = AlpacaAdapter("paper", gateway=gateway, activity_root=tmp_path)
    assert mod.main(_argv(tmp_path, "--otm-pct", "0.07"), adapter=adapter) == 1
