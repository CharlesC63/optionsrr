"""PR-CORPACTIONS-FIX-001 — fail-loud pagination contract for corp-actions pulls.

Locks in the 2026-07-06 fix: fetch_corporate_actions must NEVER return a
silently-truncated set — neither via the max_pages ceiling (the defect that
capped dividends at exactly 1,000,000 rows in M1.1/D50 and again on the
2026-07-06 re-pull) nor via partial-return on terminal HTTP errors.
"""

from __future__ import annotations

import urllib.error

import pytest

from optionsr.ingest.massive_bars import source


def _page(rows: int, next_url: str | None) -> dict:
    return {"results": [{"ticker": f"T{i}"} for i in range(rows)], "next_url": next_url}


def test_cap_hit_with_pending_next_url_raises(monkeypatch):
    """Ceiling reached while the cursor says more data exists -> hard error."""

    def fake_get(url, api_key, **kwargs):
        return _page(2, "https://api.massive.com/next")  # never exhausts

    monkeypatch.setattr(source, "_http_get_json", fake_get)
    with pytest.raises(source.CorpActionsPullError, match="max_pages"):
        source.fetch_corporate_actions("k", "dividends", rest_base="https://rest.invalid", max_pages=5)


def test_http_failure_after_retries_raises_not_partial(monkeypatch):
    """Terminal HTTP failure mid-pull -> hard error, never a partial set."""
    calls = {"n": 0}

    def fake_get(url, api_key, **kwargs):
        calls["n"] += 1
        if calls["n"] <= 2:
            return _page(3, "https://api.massive.com/next")
        raise urllib.error.URLError("remote end closed connection")

    monkeypatch.setattr(source, "_http_get_json", fake_get)
    monkeypatch.setattr(source.time, "sleep", lambda _s: None)
    with pytest.raises(source.CorpActionsPullError, match="refusing to write a partial table"):
        source.fetch_corporate_actions("k", "dividends", rest_base="https://rest.invalid", retries=3)
    # 2 good pages + 1 initial failure + 3 retries = 6 calls total
    assert calls["n"] == 6


def test_transient_failure_recovers_via_retry(monkeypatch):
    """A single flaky page recovers on retry and the pull completes."""
    calls = {"n": 0}

    def fake_get(url, api_key, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise TimeoutError("blip")
        next_url = "https://api.massive.com/next" if calls["n"] < 3 else None
        return _page(4, next_url)

    monkeypatch.setattr(source, "_http_get_json", fake_get)
    monkeypatch.setattr(source.time, "sleep", lambda _s: None)
    rows = source.fetch_corporate_actions("k", "splits", rest_base="https://rest.invalid", retries=3)
    assert len(rows) == 8  # two successful pages of 4


def test_exhausted_cursor_returns_complete_set(monkeypatch):
    """Regression: normal exhaustion (next_url=None) still returns everything."""

    pages = iter([_page(5, "https://api.massive.com/2"), _page(3, None)])

    def fake_get(url, api_key, **kwargs):
        return next(pages)

    monkeypatch.setattr(source, "_http_get_json", fake_get)
    rows = source.fetch_corporate_actions("k", "splits", rest_base="https://rest.invalid")
    assert len(rows) == 8
