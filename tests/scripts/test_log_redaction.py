"""PR-Q.2.2 — Log redaction filter tests.

Verifies that RedactSecretsFilter replaces secret values with
``<redacted>`` and that none of the original secret values survive
in the formatted log record.

Test cases:
- token= URL query-param pattern (the ORATS leak vector)
- apiKey= pattern
- aws_secret_access_key= pattern
- Multiple secrets in a single message
- Secret in record.args (%-formatted log call)
- Non-secret fields are left unchanged
- filter() always returns True (record is not dropped)

No live AWS, no live ORATS.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "backfill_orats.py"


def _load_mod() -> object:
    spec = importlib.util.spec_from_file_location("backfill_orats", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("backfill_orats", mod)
    spec.loader.exec_module(mod)
    return mod


_mod = _load_mod()

RedactSecretsFilter = _mod.RedactSecretsFilter  # type: ignore[attr-defined]
_install_redaction_filter = _mod._install_redaction_filter  # type: ignore[attr-defined]

# ---------------------------------------------------------------------------
# Sample secrets (never real values)
# ---------------------------------------------------------------------------

_SAMPLE_TOKEN = "de6d77b7-b354-45b3-9ad7-5bdb8a32047f"
_SAMPLE_API_KEY = "ABC123XYZ"
_SAMPLE_AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"


def _make_record(msg: str, args: tuple = ()) -> logging.LogRecord:
    record = logging.LogRecord(
        name="test",
        level=logging.DEBUG,
        pathname="",
        lineno=0,
        msg=msg,
        args=args,
        exc_info=None,
    )
    return record


# ---------------------------------------------------------------------------
# Unit tests on RedactSecretsFilter directly
# ---------------------------------------------------------------------------


class TestRedactSecretsFilterUnit:
    def setup_method(self) -> None:
        self.filt = RedactSecretsFilter()

    def test_token_query_param_redacted(self) -> None:
        record = _make_record(
            f"GET https://api.orats.io/datav2/hist/cores?token={_SAMPLE_TOKEN}&ticker=SPY"
        )
        result = self.filt.filter(record)
        assert result is True
        assert _SAMPLE_TOKEN not in record.msg
        assert "token=<redacted>" in record.msg

    def test_api_key_redacted(self) -> None:
        record = _make_record(f"request headers: apiKey={_SAMPLE_API_KEY}")
        self.filt.filter(record)
        assert _SAMPLE_API_KEY not in record.msg
        assert "apiKey=<redacted>" in record.msg

    def test_aws_secret_access_key_redacted(self) -> None:
        record = _make_record(f"aws_secret_access_key={_SAMPLE_AWS_SECRET}")
        self.filt.filter(record)
        assert _SAMPLE_AWS_SECRET not in record.msg
        assert "aws_secret_access_key=<redacted>" in record.msg

    def test_multiple_secrets_in_one_message(self) -> None:
        record = _make_record(
            f"token={_SAMPLE_TOKEN} apiKey={_SAMPLE_API_KEY} aws_secret_access_key={_SAMPLE_AWS_SECRET}"
        )
        self.filt.filter(record)
        assert _SAMPLE_TOKEN not in record.msg
        assert _SAMPLE_API_KEY not in record.msg
        assert _SAMPLE_AWS_SECRET not in record.msg
        assert record.msg.count("<redacted>") == 3

    def test_non_secret_fields_unchanged(self) -> None:
        record = _make_record("ok SPY/cores/2024-01 — 22 rows")
        self.filt.filter(record)
        assert record.msg == "ok SPY/cores/2024-01 — 22 rows"

    def test_filter_always_returns_true(self) -> None:
        """Records are never suppressed — only mutated."""
        for msg in [
            f"token={_SAMPLE_TOKEN}",
            "harmless log line",
            "",
        ]:
            record = _make_record(msg)
            assert self.filt.filter(record) is True

    def test_secret_in_args_tuple_redacted(self) -> None:
        """%-style log calls: when an arg string contains key=value the filter
        redacts it.  Bare positional values (no key= prefix) are out of scope
        for the regex approach.

        Real leak vector: full URL in record.msg or in a string arg:
            GET https://api.orats.io/...?token=<uuid>&ticker=SPY
        """
        # String arg that itself contains key=value — must be redacted
        record = _make_record(
            "request details: %s",
            args=(f"token={_SAMPLE_TOKEN}",),
        )
        self.filt.filter(record)
        assert _SAMPLE_TOKEN not in str(record.args)
        assert "<redacted>" in str(record.args)

    def test_non_string_arg_preserved(self) -> None:
        """Non-string args (e.g. int row counts) must pass through intact."""
        record = _make_record("wrote %d rows", args=(42,))
        self.filt.filter(record)
        assert record.args == (42,)

    def test_access_key_variant_redacted(self) -> None:
        record = _make_record("access_key=AKIAIOSFODNN7EXAMPLE")
        self.filt.filter(record)
        assert "AKIAIOSFODNN7EXAMPLE" not in record.msg
        assert "access_key=<redacted>" in record.msg

    def test_secret_key_variant_redacted(self) -> None:
        record = _make_record(f"secret_key={_SAMPLE_AWS_SECRET}")
        self.filt.filter(record)
        assert _SAMPLE_AWS_SECRET not in record.msg
        assert "secret_key=<redacted>" in record.msg


# ---------------------------------------------------------------------------
# Integration: _install_redaction_filter wires up the named loggers
# ---------------------------------------------------------------------------


class TestInstallRedactionFilter:
    def test_filter_installed_on_named_loggers(self) -> None:
        """After _install_redaction_filter(), every target logger has a
        RedactSecretsFilter instance attached."""
        # Use a fresh call — idempotent (adds another filter instance if
        # called again, but the check is whether at least one is present).
        _install_redaction_filter()
        for name in ("", "httpx", "httpcore", "botocore", "backfill_orats", "backfill_massive"):
            lg = logging.getLogger(name)
            has_filter = any(isinstance(f, RedactSecretsFilter) for f in lg.filters)
            assert has_filter, f"RedactSecretsFilter not found on logger {name!r}"

    def test_end_to_end_via_logger(self) -> None:
        """Emit a log record through a named logger with the filter attached;
        capture via a ListHandler and assert redaction occurred."""

        class ListHandler(logging.Handler):
            def __init__(self) -> None:
                super().__init__()
                self.records: list[logging.LogRecord] = []

            def emit(self, record: logging.LogRecord) -> None:
                self.records.append(record)

        _install_redaction_filter()

        handler = ListHandler()
        lg = logging.getLogger("backfill_orats")
        lg.setLevel(logging.DEBUG)
        lg.addHandler(handler)
        try:
            # Embed the full key=value pattern in the message string — this is
            # the real httpx debug-line leak vector (URL with token= in msg).
            lg.debug(
                "GET https://api.orats.io/datav2/hist/cores"
                "?token=" + _SAMPLE_TOKEN + "&ticker=SPY"
            )
        finally:
            lg.removeHandler(handler)

        assert handler.records, "no records captured"
        record = handler.records[-1]
        # record.msg was mutated by the filter before the handler received it
        assert _SAMPLE_TOKEN not in record.msg, f"Token leaked in record.msg: {record.msg!r}"
        assert "token=<redacted>" in record.msg
