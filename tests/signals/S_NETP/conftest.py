"""S-NETP test fixtures + vcrpy config.

UW auth lives in the ``Authorization: Bearer ...`` header, so the vcrpy
filter here uses ``filter_headers=[("authorization", "REDACTED"),
("uw-client-api-id", "REDACTED")]`` — not ``filter_query_parameters``
(that was the ORATS-specific shape).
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
def uw_vcr() -> vcr.VCR:
    """Return a vcr.VCR configured to redact UW auth headers."""
    return vcr.VCR(
        cassette_library_dir=str(CASSETTES_DIR),
        record_mode="none",
        match_on=["method", "scheme", "host", "port", "path", "query"],
        filter_headers=[
            ("authorization", "REDACTED"),
            ("uw-client-api-id", "REDACTED"),
        ],
    )


def _load_fixture(name: str) -> dict[str, Any]:
    path = FIXTURES_DIR / name
    return dict(json.loads(path.read_text()))


@pytest.fixture(scope="session")
def netp_ticks_spy() -> dict[str, Any]:
    """Today's tick payload for SPY."""
    return _load_fixture("net_prem_ticks_SPY.json")


@pytest.fixture(scope="session")
def netp_ticks_spy_prior() -> dict[str, Any]:
    """Prior session's tick payload for SPY."""
    return _load_fixture("net_prem_ticks_SPY_prior.json")
