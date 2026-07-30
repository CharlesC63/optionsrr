"""Anthropic credit-exhaustion guard (Phase-0 item 3): the 415-CRASHED class.

The vendor's 400 "Your credit balance is too low..." matched neither branch of
``_is_safeguard_error`` and re-raised bare through three parallel quants into a
CRASHED tick every scheduler fire (415 rows, 2026-07). Covers the classifier
truth table (fabricated exceptions with a ``status_code`` attr — no SDK import)
and the wrapper contract: credit-4xx raises the typed
:class:`AnthropicCreditExhaustedError` with NO fallback retry (the fallback
model bills the same dead account); safeguard-4xx keeps the fallback path;
generic 4xx stays a bare re-raise.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from optionsr.agents.research.auth import (
    AnthropicCreditExhaustedError,
    _is_credit_exhausted_error,
    messages_create_with_fallback,
)

# The SDK's BadRequestError str() shape for the billing-death response.
_CREDIT_MSG = (
    "Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', "
    "'message': 'Your credit balance is too low to access the Anthropic API. "
    "Please go to Plans & Billing to upgrade or purchase credits.'}}"
)
_SAFEGUARD_MSG = "request blocked by safeguard classifier (cybersecurity)"


class _FabricatedError(Exception):
    """Duck-typed SDK error: message + optional ``status_code`` attribute."""

    def __init__(self, status_code: int | None, message: str) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code


class TestClassifierTruthTable:
    def test_credit_400_is_credit_exhausted(self) -> None:
        assert _is_credit_exhausted_error(_FabricatedError(400, _CREDIT_MSG)) is True

    def test_safeguard_400_is_not_credit_exhausted(self) -> None:
        assert _is_credit_exhausted_error(_FabricatedError(400, _SAFEGUARD_MSG)) is False

    def test_generic_400_is_not_credit_exhausted(self) -> None:
        exc = _FabricatedError(400, "max_tokens: must be at most 8192")
        assert _is_credit_exhausted_error(exc) is False

    def test_credit_text_at_5xx_is_not_credit_exhausted(self) -> None:
        assert _is_credit_exhausted_error(_FabricatedError(500, _CREDIT_MSG)) is False

    def test_missing_status_code_is_not_credit_exhausted(self) -> None:
        assert _is_credit_exhausted_error(_FabricatedError(None, _CREDIT_MSG)) is False


# -- wrapper contract (mock SDK surface, no network) ---------------------------


class _Messages:
    def __init__(self, errors: list[BaseException]) -> None:
        self._errors = list(errors)
        self.calls: list[dict] = []

    def create(self, **kwargs) -> object:
        self.calls.append(kwargs)
        if self._errors:
            raise self._errors.pop(0)
        raise AssertionError("unexpected successful create in this suite")


class _Client:
    def __init__(self, errors: list[BaseException]) -> None:
        self.messages = _Messages(errors)


def _call(client: _Client, tmp_path: Path) -> None:
    messages_create_with_fallback(
        client,
        role="hypothesis_agent",
        primary="claude-fable-5",
        fallback="claude-opus-4-8",
        correlation_id="CAMP-test",
        activity_root=tmp_path / "activity",
        spend_ledger_path=tmp_path / "llm_spend_ledger.jsonl",
        messages=[{"role": "user", "content": "hi"}],
    )


class TestWrapperContract:
    def test_credit_400_raises_typed_error_no_fallback_retry(self, tmp_path: Path) -> None:
        client = _Client(errors=[_FabricatedError(400, _CREDIT_MSG)])
        with pytest.raises(AnthropicCreditExhaustedError) as exc_info:
            _call(client, tmp_path)
        # ONE call only: no fallback retry against the same dead account.
        assert len(client.messages.calls) == 1
        assert isinstance(exc_info.value.__cause__, _FabricatedError)

    def test_safeguard_then_credit_on_fallback_raises_typed_error(self, tmp_path: Path) -> None:
        client = _Client(
            errors=[
                _FabricatedError(403, _SAFEGUARD_MSG),
                _FabricatedError(400, _CREDIT_MSG),
            ]
        )
        with pytest.raises(AnthropicCreditExhaustedError):
            _call(client, tmp_path)
        assert len(client.messages.calls) == 2  # safeguard fallback fired, then halted

    def test_generic_400_re_raised_unmodified(self, tmp_path: Path) -> None:
        client = _Client(errors=[_FabricatedError(400, "max_tokens: must be at most 8192")])
        with pytest.raises(_FabricatedError):
            _call(client, tmp_path)
        assert len(client.messages.calls) == 1

    def test_double_safeguard_still_surfaces_bare(self, tmp_path: Path) -> None:
        """The pre-existing safeguard contract is unchanged by the credit guard."""
        client = _Client(
            errors=[_FabricatedError(403, _SAFEGUARD_MSG), _FabricatedError(403, _SAFEGUARD_MSG)]
        )
        with pytest.raises(_FabricatedError):
            _call(client, tmp_path)
        assert len(client.messages.calls) == 2
