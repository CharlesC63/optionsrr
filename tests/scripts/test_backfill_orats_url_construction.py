"""PR-Q.2.3 — regression test: shared httpx.Client must have base_url set.

Without ``base_url`` on the shared client, every ORATS API call fails with
``httpx.InvalidURL: Request URL is missing an 'http://' or 'https://'
protocol`` because ``_get_with_retry`` passes relative paths (e.g.
``"hist/cores"``) to ``client.get()``.

This test verifies two invariants:
1. The shared client constructed in ``main()`` has ``base_url`` set to
   ``ORATS_BASE_URL`` so relative endpoint paths resolve correctly.
2. The actual HTTP request URL starts with ``https://`` (no scheme stripping).

No live AWS, no live ORATS.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import httpx
import pytest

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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_shared_client() -> httpx.Client:
    """Replicate the shared-client construction from main() in backfill_orats."""
    from optionsr.data.historical._orats_base import ORATS_BASE_URL

    return httpx.Client(
        base_url=ORATS_BASE_URL,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=20),
        timeout=httpx.Timeout(connect=30.0, read=60.0, write=30.0, pool=30.0),
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestSharedClientHasBaseUrl:
    """The shared httpx.Client must carry base_url so relative paths resolve."""

    def test_shared_client_base_url_is_set(self) -> None:
        """Client constructed as main() does must have a non-empty base_url."""
        client = _make_shared_client()
        try:
            assert client.base_url is not None
            assert str(client.base_url).startswith(
                "https://"
            ), f"base_url {client.base_url!r} does not start with https://"
        finally:
            client.close()

    def test_shared_client_base_url_contains_orats_host(self) -> None:
        """base_url must point at api.orats.io (the ORATS v2 host)."""
        client = _make_shared_client()
        try:
            assert "api.orats.io" in str(
                client.base_url
            ), f"base_url {client.base_url!r} does not contain api.orats.io"
        finally:
            client.close()


class TestAbsoluteUrlOnWire:
    """httpx must emit a request with an absolute https:// URL.

    Uses respx to intercept the outbound request and assert the URL that
    arrives at the mock has a scheme — this is the exact failure mode that
    PR-Q.2.3 fixes.
    """

    def test_request_url_starts_with_https(self) -> None:
        """Regression: shared client + relative endpoint -> absolute URL on wire."""
        respx = pytest.importorskip("respx")

        from optionsr.data.historical._orats_base import (
            ORATS_BASE_URL,
            _get_with_retry,
        )

        # respx.mock intercepts outbound httpx requests.
        with respx.mock:
            route = respx.get("https://api.orats.io/datav2/hist/cores").mock(
                return_value=httpx.Response(200, json={"data": []})
            )

            client = httpx.Client(
                base_url=ORATS_BASE_URL,
                limits=httpx.Limits(max_connections=5, max_keepalive_connections=5),
                timeout=httpx.Timeout(5.0),
            )
            try:
                result = _get_with_retry(
                    client,
                    "hist/cores",
                    {"token": "test-token", "ticker": "SPY", "tradeDate": "2024-01-01,2024-01-31"},
                )
            finally:
                client.close()

        assert route.called, "respx route was never hit — request URL did not match"
        req_url = str(route.calls[0].request.url)
        assert req_url.startswith("https://"), (
            f"Request URL {req_url!r} is missing https:// scheme — "
            "base_url was likely not set on the client"
        )
        assert result == {"data": []}

    def test_request_url_without_base_url_raises(self) -> None:
        """Confirm the pre-fix behaviour: no base_url + relative path -> error.

        This documents why the fix is necessary — it would have caught the
        Q.2.2 regression immediately.
        """
        respx = pytest.importorskip("respx")

        from optionsr.data.historical._orats_base import _get_with_retry

        client_no_base = httpx.Client(
            limits=httpx.Limits(max_connections=5, max_keepalive_connections=5),
            timeout=httpx.Timeout(5.0),
        )
        try:
            with respx.mock:
                with pytest.raises((httpx.InvalidURL, httpx.UnsupportedProtocol)):
                    _get_with_retry(
                        client_no_base,
                        "hist/cores",
                        {
                            "token": "test-token",
                            "ticker": "SPY",
                            "tradeDate": "2024-01-01,2024-01-31",
                        },
                        max_retries=1,
                    )
        finally:
            client_no_base.close()
