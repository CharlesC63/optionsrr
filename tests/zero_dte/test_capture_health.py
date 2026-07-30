"""zero_dte capture health (Phase-0 item 3): auth-death handling + log hygiene.

Covers ``capture_spx.py``'s 401/403 handler (one concise stderr line, a daily
rate-limited ``notify(topic="uw-auth")``, exit 1, no traceback — the launchd
job fires ~13x/day and each fire was dumping a full stack into capture.log),
the ``RedactQueryStringFilter`` that keeps vendor tokens (ORATS ``?token=``)
out of capture.log, and ``verify_capture_fired.py``'s real exit codes +
auth-death diagnosis. Scripts live under ``scripts/`` (not an installed
package) so they are loaded from file paths; every vendor call is
monkeypatched — no token or network is needed.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import io
import json
import logging
import sys
from pathlib import Path

import httpx
import pytest

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "zero_dte"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def cap(monkeypatch):
    mod = _load("capture_spx_health_under_test", "capture_spx.py")
    monkeypatch.setattr(sys, "argv", ["capture_spx.py"])
    return mod


def _http_error(status: int) -> httpx.HTTPStatusError:
    req = httpx.Request("GET", "https://api.unusualwhales.com/api/stock/SPX/stock-state")
    resp = httpx.Response(status, request=req)
    return httpx.HTTPStatusError(f"status {status}", request=req, response=resp)


def _raiser(exc: BaseException):
    def _raise(**kwargs):
        raise exc

    return _raise


class TestAuthDeathHandler:
    @pytest.mark.parametrize("status", [401, 403])
    def test_auth_failure_one_line_notify_exit_1(self, cap, monkeypatch, capsys, status) -> None:
        sent: list[tuple[str, str]] = []
        monkeypatch.setattr(cap, "capture_once", _raiser(_http_error(status)))
        monkeypatch.setattr(cap, "notify", lambda topic, message: sent.append((topic, message)))

        assert cap.main() == 1

        err = capsys.readouterr().err
        assert str(status) in err
        assert "api.unusualwhales.com" in err
        assert "Traceback" not in err
        assert len(err.strip().splitlines()) == 1  # ONE concise line, 13x/day
        assert sent and sent[0][0] == "uw-auth"
        # Token hygiene: never a URL query string in the operator message.
        assert "?" not in sent[0][1]
        assert "token=" not in sent[0][1]

    def test_non_auth_http_error_re_raised(self, cap, monkeypatch) -> None:
        monkeypatch.setattr(cap, "capture_once", _raiser(_http_error(500)))
        with pytest.raises(httpx.HTTPStatusError):
            cap.main()


class TestRedactQueryStringFilter:
    def test_redacts_args_carried_url_query(self, cap) -> None:
        # httpx's actual record shape: URL in record.args, formatted lazily.
        rec = logging.LogRecord(
            name="httpx",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg='HTTP Request: %s %s "%s"',
            args=(
                "GET",
                "https://api.orats.io/datav2/hist/strikes?token=SECRET123&ticker=SPX",
                "HTTP/1.1 200 OK",
            ),
            exc_info=None,
        )
        assert cap.RedactQueryStringFilter().filter(rec) is True
        out = rec.getMessage()
        assert "SECRET123" not in out
        assert "token=" not in out
        assert "https://api.orats.io/datav2/hist/strikes?<redacted>" in out
        assert '"HTTP/1.1 200 OK"' in out

    def test_message_without_query_untouched(self, cap) -> None:
        rec = logging.LogRecord(
            name="httpx",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="captured eod snapshot @ 2026-07-30",
            args=None,
            exc_info=None,
        )
        cap.RedactQueryStringFilter().filter(rec)
        assert rec.getMessage() == "captured eod snapshot @ 2026-07-30"

    def test_end_to_end_through_a_handler(self, cap) -> None:
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.addFilter(cap.RedactQueryStringFilter())
        logger = logging.getLogger("test_capture_health.httpx")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        try:
            logger.info(
                'HTTP Request: %s %s "%s"',
                "GET",
                "https://api.orats.io/datav2/hist/dailies?token=TOPSECRET&ticker=SPX",
                "HTTP/1.1 401 Unauthorized",
            )
        finally:
            logger.removeHandler(handler)
        out = stream.getvalue()
        assert "TOPSECRET" not in out
        assert "?<redacted>" in out


class TestVerifyCaptureFired:
    @pytest.fixture
    def ver(self, monkeypatch, tmp_path):
        mod = _load("verify_capture_fired_under_test", "verify_capture_fired.py")
        monkeypatch.setattr(mod, "MANIFEST", tmp_path / "capture_manifest.json")
        monkeypatch.setattr(mod, "CAPTURE_LOG", tmp_path / "capture.log")
        monkeypatch.setattr(sys, "argv", ["verify_capture_fired.py"])
        return mod

    def _write_manifest(self, mod, runs: list[dict], last: str) -> None:
        mod.MANIFEST.write_text(json.dumps({"runs": runs, "last_run": last}))

    def test_missing_manifest_exits_1(self, ver, capsys) -> None:
        assert ver.main() == 1
        assert "FAIL" in capsys.readouterr().out

    def test_fresh_manifest_exits_0(self, ver, capsys) -> None:
        today = dt.datetime.now(dt.UTC).date().isoformat()
        stamp = f"{today}T23:59:00+00:00"  # lexically >= the 13:25Z cutoff
        self._write_manifest(ver, [{"snapshot_ts": stamp}] * 6, stamp)
        assert ver.main() == 0
        assert "SUCCESS" in capsys.readouterr().out

    def test_stale_manifest_with_401_log_diagnoses_auth_death(self, ver, capsys) -> None:
        stale = "2026-06-09T20:00:00+00:00"
        self._write_manifest(ver, [{"snapshot_ts": stale}] * 6, stale)
        ver.CAPTURE_LOG.write_text(
            'HTTP Request: GET https://x?<redacted> "HTTP/1.1 401 Unauthorized"\n' * 5
        )
        assert ver.main() == 1
        out = capsys.readouterr().out
        assert "401" in out
        assert "dead/expired" in out
        assert "last_run=2026-06-09" in out
        assert "Full Disk Access" not in out  # auth evidence beats the TCC story

    def test_stale_manifest_without_log_falls_back_to_scheduler_checklist(
        self, ver, capsys
    ) -> None:
        stale = "2026-06-09T20:00:00+00:00"
        self._write_manifest(ver, [{"snapshot_ts": stale}] * 6, stale)
        assert ver.main() == 1
        out = capsys.readouterr().out
        assert "Full Disk Access" in out
