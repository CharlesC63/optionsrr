"""PR-Q.2.4 — Full-format secret redaction tests.

Verifies that RedactingFormatter catches httpx-internal log lines where
the token appears ONLY in the final formatted string (not in record.msg
or record.args as a plain string), which the earlier RedactSecretsFilter
cannot intercept.

The httpx._client logger emits lines like:

    HTTP Request: GET https://api.orats.io/datav2/hist/cores?token=de6d77b7-... "HTTP/1.1 200 OK"

where the URL is passed as an httpx.URL object in record.args — its
__str__ is called inside the formatter, *after* any logging filters have
run.  RedactingFormatter wraps the handler's existing formatter and runs
the regex against the already-formatted string, closing this gap.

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
RedactingFormatter = _mod.RedactingFormatter  # type: ignore[attr-defined]
_install_redaction_filter = _mod._install_redaction_filter  # type: ignore[attr-defined]

# ---------------------------------------------------------------------------
# Fake token (never a real value)
# ---------------------------------------------------------------------------

_TOKEN = "de6d77b7-b354-45b3-9ad7-5bdb8a32047f"


# ---------------------------------------------------------------------------
# Helper: a non-string object whose __str__ contains a secret —
# simulates how httpx.URL appears in record.args
# ---------------------------------------------------------------------------


class _FakeHttpxURL:
    """Mimics httpx.URL: a non-string whose str() contains token=..."""

    def __init__(self, raw: str) -> None:
        self._raw = raw

    def __str__(self) -> str:
        return self._raw

    def __repr__(self) -> str:
        return f"URL({self._raw!r})"


# ---------------------------------------------------------------------------
# Unit tests on RedactingFormatter in isolation
# ---------------------------------------------------------------------------


class TestRedactingFormatterUnit:
    """RedactingFormatter wraps an inner formatter and redacts the result."""

    def _make_formatter(self) -> RedactingFormatter:
        inner = logging.Formatter("%(message)s")
        return RedactingFormatter(inner)

    def test_redacts_token_in_final_string(self) -> None:
        fmt = self._make_formatter()
        record = logging.LogRecord(
            name="httpx",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg='HTTP Request: GET %s "HTTP/1.1 200 OK"',
            args=(
                _FakeHttpxURL(f"https://api.orats.io/datav2/hist/cores?token={_TOKEN}&ticker=SPY"),
            ),
            exc_info=None,
        )
        result = fmt.format(record)
        assert _TOKEN not in result, f"Token leaked in formatted output: {result!r}"
        assert "token=<redacted>" in result

    def test_plain_string_token_also_redacted(self) -> None:
        """Plain-string tokens in msg are also caught by the formatter layer."""
        fmt = self._make_formatter()
        record = logging.LogRecord(
            name="backfill_orats",
            level=logging.DEBUG,
            pathname="",
            lineno=0,
            msg=f"fetching token={_TOKEN}",
            args=(),
            exc_info=None,
        )
        result = fmt.format(record)
        assert _TOKEN not in result
        assert "token=<redacted>" in result

    def test_non_secret_fields_pass_through(self) -> None:
        fmt = self._make_formatter()
        record = logging.LogRecord(
            name="backfill_orats",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="ok SPY/cores/2024-01 — 22 rows",
            args=(),
            exc_info=None,
        )
        result = fmt.format(record)
        assert "ok SPY/cores/2024-01 — 22 rows" in result
        assert "<redacted>" not in result

    def test_redacts_api_key_variant(self) -> None:
        fmt = self._make_formatter()
        record = logging.LogRecord(
            name="httpx",
            level=logging.DEBUG,
            pathname="",
            lineno=0,
            msg="request: apiKey=ABC123SECRET",
            args=(),
            exc_info=None,
        )
        result = fmt.format(record)
        assert "ABC123SECRET" not in result
        assert "apiKey=<redacted>" in result


# ---------------------------------------------------------------------------
# Integration: _install_redaction_filter wires RedactingFormatter on root handlers
# ---------------------------------------------------------------------------


class TestInstallRedactionFilterWrapsHandlers:
    """After _install_redaction_filter(), root handlers have RedactingFormatter."""

    def test_root_handlers_wrapped(self) -> None:
        # Ensure there is at least one root handler to wrap
        root = logging.getLogger()
        if not root.handlers:
            h = logging.StreamHandler()
            h.setFormatter(logging.Formatter("%(message)s"))
            root.addHandler(h)

        _install_redaction_filter()

        for handler in root.handlers:
            assert isinstance(handler.formatter, RedactingFormatter), (
                f"Handler {handler!r} formatter is {type(handler.formatter)!r}, "
                f"expected RedactingFormatter"
            )

    def test_redacting_formatter_wraps_existing_fmt(self) -> None:
        """The inner formatter is preserved — RedactingFormatter delegates to it."""
        inner = logging.Formatter("%(levelname)s %(message)s")
        fmt = RedactingFormatter(inner)
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="hello world",
            args=(),
            exc_info=None,
        )
        result = fmt.format(record)
        # Inner formatter's template is applied (levelname present)
        assert "INFO" in result
        assert "hello world" in result


# ---------------------------------------------------------------------------
# End-to-end: httpx-style log line through the full installed handler chain
# ---------------------------------------------------------------------------


class TestHttpxStyleLineEndToEnd:
    """Feed an httpx-style log line through the actual installed handler chain
    (the handler that _install_redaction_filter wraps) and assert the token
    does NOT appear in the formatted output."""

    def test_httpx_url_object_token_not_emitted(self) -> None:
        """Core acceptance test for PR-Q.2.4 fix.

        Simulates the exact scenario that leaked tokens during the 18-hour
        backfill: httpx._client emits an INFO record where the URL is passed
        as a non-string args item containing token=<uuid>.

        The existing RedactSecretsFilter cannot catch this because the URL
        object's __str__() is called only inside handler.format(), after
        the filter chain has already run.  RedactingFormatter fixes it by
        redacting the final formatted string.
        """

        class CapturingHandler(logging.Handler):
            """Records the final formatted strings emitted by the handler."""

            def __init__(self) -> None:
                super().__init__()
                self.emitted: list[str] = []

            def emit(self, record: logging.LogRecord) -> None:
                # self.format() is where RedactingFormatter applies
                self.emitted.append(self.format(record))

        # Set up root with a capturing handler, then install redaction
        root = logging.getLogger()
        capturing = CapturingHandler()
        capturing.setFormatter(logging.Formatter("%(asctime)s %(name)s — %(message)s"))
        root.addHandler(capturing)
        try:
            _install_redaction_filter()

            # Emit exactly the pattern httpx._client uses:
            # log.info("HTTP Request: GET %s %r", url, status_line)
            httpx_logger = logging.getLogger("httpx")
            httpx_logger.setLevel(logging.INFO)
            httpx_logger.info(
                'HTTP Request: GET %s "HTTP/1.1 404 Not Found"',
                _FakeHttpxURL(
                    f"https://api.orats.io/datav2/hist/cores"
                    f"?token={_TOKEN}&ticker=AFRM&tradeDate=2016-05-01,2016-05-31"
                ),
            )
        finally:
            root.removeHandler(capturing)

        assert capturing.emitted, "No log lines captured — check handler wiring"
        combined = "\n".join(capturing.emitted)

        # The 36-char UUID must not appear anywhere in the formatted output
        assert _TOKEN not in combined, f"Token leaked in formatted output:\n{combined}"
        # Redaction placeholder must be present
        assert "token=<redacted>" in combined, f"Expected 'token=<redacted>' in output:\n{combined}"
        # The rest of the URL structure is preserved (ticker still visible)
        assert "AFRM" in combined
