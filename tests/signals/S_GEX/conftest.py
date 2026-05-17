"""S-GEX test fixtures + vcrpy config.

UW auth lives in the ``Authorization: Bearer ...`` header, so the vcrpy
filter here uses ``filter_headers=[("authorization", "REDACTED"),
("uw-client-api-id", "REDACTED")]`` - matching the S-NETP / S-DP
pattern.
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
def spot_exposures_spy() -> dict[str, Any]:
    """Per-strike spot GEX payload for SPY.

    Constructed so cumulative net GEX crosses zero between strikes
    582.5 and 583.0 (linear interpolation puts the flip near 582.96).
    Total net GEX across all strikes is positive (so f6 -> +1).
    """
    return _load_fixture("spot_exposures_SPY.json")


@pytest.fixture(scope="session")
def orats_summaries_spy() -> dict[str, Any]:
    """ORATS /summaries payload for SPY carrying iv30d."""
    return _load_fixture("orats_summaries_SPY.json")
