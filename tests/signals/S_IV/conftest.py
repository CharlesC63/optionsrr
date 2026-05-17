"""Shared fixtures for S-IV tests.

vcrpy configuration: the ORATS token travels as a query parameter, NOT a
header.  ``filter_query_parameters=["token"]`` redacts it from recorded
cassettes so secrets never land in git.  This is the corrected pitfall
from the first draft of PR-A2 — header-only filtering would have leaked.

Manual: §10 Phase 7 step 7.1 ("recorded vcrpy cassettes; no live API
calls in CI").
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import vcr

FIXTURES_DIR = Path(__file__).parent / "fixtures"
CASSETTES_DIR = Path(__file__).parent / "cassettes"


@pytest.fixture(scope="session")
def orats_vcr() -> vcr.VCR:
    """A configured vcr.VCR instance that redacts ORATS auth.

    ``filter_query_parameters=["token"]`` strips the token from both the
    request URL and the cassette on read/write.  ``record_mode="none"``
    means CI replays only — no live API calls.
    """
    return vcr.VCR(
        cassette_library_dir=str(CASSETTES_DIR),
        filter_query_parameters=["token"],
        record_mode="none",
        match_on=("method", "scheme", "host", "path", "query"),
    )


def _load_fixture(name: str) -> dict[str, Any]:
    path = FIXTURES_DIR / name
    if not path.exists():
        raise FileNotFoundError(
            f"S-IV test fixture missing: {path}. "
            f"Re-record via tests/signals/S_IV/record_fixtures.py."
        )
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def cores_payload() -> dict[str, Any]:
    """ORATS /cores response for SPY — minimal valid shape."""
    return _load_fixture("cores_SPY.json")


@pytest.fixture
def summaries_payload() -> dict[str, Any]:
    """ORATS /summaries response for SPY — minimal valid shape."""
    return _load_fixture("summaries_SPY.json")


@pytest.fixture
def strikes_payload() -> dict[str, Any]:
    """ORATS /strikes response for SPY — 30-DTE expiry only."""
    return _load_fixture("strikes_SPY_30dte.json")


@pytest.fixture
def hist_hv_payload() -> dict[str, Any]:
    """ORATS /hist/hv response for SPY."""
    return _load_fixture("hist_hv_SPY.json")


@pytest.fixture
def ivrank_payload() -> dict[str, Any]:
    """ORATS /ivrank response for SPY."""
    return _load_fixture("ivrank_SPY.json")
