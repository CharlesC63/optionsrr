"""Hermetic tests for scripts/broker/preflight_paper_account.py (gap G4/G9).

No network, no SDK: a GET-only fake gateway is injected (the same seam pattern
as tests/agents/broker/test_alpaca_adapter.py and test_run_paper_cycle.py).
Load-bearing properties: (1) auth failure -- missing credentials or a
venue-rejected key -- exits non-zero with a clear message that never echoes
credential material; (2) a healthy account body parses and prints the
whitelisted fields; (3) the paper boundary holds: non-paper credentials and a
non-paper REST base are refused before any transport is built; (4) the script
is read-only by construction -- no writing HTTP verb, no order surface, and no
base-URL argument exist in its source.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from optionsr.agents.broker.config import AlpacaCredentials
from optionsr.agents.broker.errors import BrokerAuthError, BrokerError, LiveTradingNotEnabled

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "broker" / "preflight_paper_account.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("preflight_paper_account_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _isolated_activity_ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Route every durable-ledger write in this module to tmp_path."""
    monkeypatch.setenv("OPTIONSRR_ACTIVITY_ROOT", str(tmp_path / "_activity_guard"))


_ACCOUNT_BODY: dict[str, Any] = {
    "account_number": "PA123FAKE",
    "status": "ACTIVE",
    "currency": "USD",
    "options_trading_level": 3,
    "options_approved_level": 3,
    "buying_power": "20000.00",
    "cash": "10000.00",
    "equity": "10000.00",
    "trading_blocked": False,
    "account_blocked": False,
    "trade_suspended_by_user": False,
    "pattern_day_trader": False,
}

_CLOCK_BODY: dict[str, Any] = {
    "timestamp": "2026-07-31T09:00:00.000000000-04:00",
    "is_open": False,
    "next_open": "2026-07-31T09:30:00-04:00",
    "next_close": "2026-07-31T16:00:00-04:00",
}


class FakeReadOnlyGateway:
    """Serves canned GET bodies; records call counts. No network, no writes."""

    def __init__(
        self,
        account: dict[str, Any] | None = None,
        clock: dict[str, Any] | None = None,
        account_error: Exception | None = None,
        clock_error: Exception | None = None,
    ) -> None:
        self.account_calls = 0
        self.clock_calls = 0
        self._account = dict(_ACCOUNT_BODY if account is None else account)
        self._clock = dict(_CLOCK_BODY if clock is None else clock)
        self._account_error = account_error
        self._clock_error = clock_error

    async def get_account(self) -> dict[str, Any]:
        self.account_calls += 1
        if self._account_error is not None:
            raise self._account_error
        return self._account

    async def get_clock(self) -> dict[str, Any]:
        self.clock_calls += 1
        if self._clock_error is not None:
            raise self._clock_error
        return self._clock


# --- success parse -----------------------------------------------------------


def test_success_parses_and_prints_whitelisted_fields(capsys: pytest.CaptureFixture[str]) -> None:
    mod = _load()
    gateway = FakeReadOnlyGateway()

    rc = mod.main([], gateway=gateway)

    assert rc == 0
    assert gateway.account_calls == 1
    assert gateway.clock_calls == 1
    out = capsys.readouterr().out
    assert "account_number=PA123FAKE" in out
    assert "ACTIVE" in out
    assert "trading=3 approved=3" in out
    assert "buying_power=20000.00" in out
    assert "is_open=False" in out
    assert "=== preflight PASS ===" in out
    # No credential material and no auth-header names anywhere in the output.
    assert "APCA-API" not in out


def test_skip_clock_flag_skips_the_clock_read(capsys: pytest.CaptureFixture[str]) -> None:
    mod = _load()
    gateway = FakeReadOnlyGateway()

    rc = mod.main(["--skip-clock"], gateway=gateway)

    assert rc == 0
    assert gateway.clock_calls == 0
    assert "is_open" not in capsys.readouterr().out


def test_unhealthy_account_bodies_fail_the_preflight() -> None:
    mod = _load()
    for degraded in (
        {**_ACCOUNT_BODY, "status": "SUBMITTED"},
        {**_ACCOUNT_BODY, "trading_blocked": True},
        {**_ACCOUNT_BODY, "options_trading_level": 1, "options_approved_level": 1},
        {**_ACCOUNT_BODY, "options_trading_level": None, "options_approved_level": None},
        {**_ACCOUNT_BODY, "buying_power": None},
    ):
        assert mod.main([], gateway=FakeReadOnlyGateway(account=degraded)) == 1


def test_clock_failure_fails_the_preflight(capsys: pytest.CaptureFixture[str]) -> None:
    mod = _load()
    gateway = FakeReadOnlyGateway(clock_error=BrokerError("GET /clock returned non-object JSON"))

    rc = mod.main([], gateway=gateway)

    assert rc == 1
    out = capsys.readouterr().out
    assert "[FAIL] clock" in out
    assert "=== preflight FAIL ===" in out


# --- auth failure ------------------------------------------------------------


def test_venue_auth_rejection_exits_nonzero_with_clear_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    mod = _load()
    gateway = FakeReadOnlyGateway(
        account_error=BrokerAuthError("Alpaca paper rejected the credentials (HTTP 401)")
    )

    rc = mod.main([], gateway=gateway)

    assert rc == 1
    err = capsys.readouterr().err
    assert "Alpaca paper authentication failed" in err
    assert "HTTP 401" in err


def test_missing_credentials_exit_nonzero_without_leaking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Isolate BOTH dotfile fallbacks: the operator's real repo-root .env exists
    # with live paper credentials, so without isolation this test would resolve
    # them AND THEN TOUCH THE NETWORK -- a test must never do either.
    from optionsr.agents.broker import config as broker_config

    monkeypatch.setattr(broker_config, "_REPO_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ALPACA_PAPER_API_KEY", raising=False)
    monkeypatch.delenv("ALPACA_PAPER_API_SECRET", raising=False)
    mod = _load()

    rc = mod.main([])  # no injected gateway: exercises the resolution path

    assert rc == 1
    err = capsys.readouterr().err
    assert "Alpaca paper authentication failed" in err
    assert "ALPACA_PAPER_API_KEY" in err  # variable NAMES only, never values


# --- the paper boundary ------------------------------------------------------


def test_assert_paper_rejects_non_paper_credentials() -> None:
    mod = _load()
    bad = AlpacaCredentials(env="prod", api_key="k", api_secret="s")  # type: ignore[arg-type]
    with pytest.raises(LiveTradingNotEnabled):
        mod._assert_paper(bad)
    # The production gateway constructor enforces the same boundary before any
    # transport object exists.
    with pytest.raises(LiveTradingNotEnabled):
        mod._PreflightHttpxGateway(bad)


def test_non_paper_rest_base_refuses_to_run(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    mod = _load()
    gateway = FakeReadOnlyGateway()
    monkeypatch.setattr(mod, "_REST_BASE", "https://example.invalid/v2")

    rc = mod.main([], gateway=gateway)

    assert rc == 1
    assert gateway.account_calls == 0  # blocked before any gateway read
    assert "paper" in capsys.readouterr().err


def test_rest_base_is_the_adapters_hardcoded_paper_constant() -> None:
    from optionsr.agents.broker import alpaca_adapter

    mod = _load()
    assert mod._REST_BASE is alpaca_adapter._REST_BASE
    assert mod._REST_BASE.startswith("https://paper-api.alpaca.markets/")


# --- read-only by construction ----------------------------------------------


def test_read_only_by_construction_source_scan() -> None:
    """No writing HTTP verb, no order surface, no live host in the source."""
    src = _SCRIPT.read_text(encoding="utf-8")
    for token in (
        ".post(",
        ".put(",
        ".patch(",
        ".delete(",
        "submit_order",
        "cancel_order",
        "place_order",
        "/orders",
        "OrderSpec",
    ):
        assert token not in src, f"forbidden token {token!r} in preflight source"
    # The ONLY permitted occurrence of the trading host is the `paper-` prefix
    # (mirrors test_no_live_endpoint_or_alpaca_py_in_adapter_source).
    assert "api.alpaca.markets" not in src.replace("paper-api.alpaca.markets", "")


def test_no_base_url_argument_exists() -> None:
    mod = _load()
    parser = mod._build_parser()
    option_strings = [s for action in parser._actions for s in action.option_strings]
    assert not any("url" in opt or "base" in opt for opt in option_strings)
