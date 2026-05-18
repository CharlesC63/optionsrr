"""S-FLOW test fixtures + vcrpy config.

UW auth lives in the ``Authorization: Bearer ...`` header, so the vcrpy
filter here uses ``filter_headers=[("authorization", "REDACTED"),
("uw-client-api-id", "REDACTED")]`` - matching the S-NETP / S-DP /
S-GEX / S-SM pattern.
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
def flow_alerts_payload() -> dict[str, Any]:
    """Synthetic flow-alerts payload (11 rows, 7 retained at as_of=14:30Z)."""
    return _load_fixture("flow_alerts.json")


@pytest.fixture(scope="session")
def spot_series_payload() -> dict[str, Any]:
    """Synthetic spot-exposures payload (13 minute-aligned SPY rows)."""
    return _load_fixture("spot_series.json")
