"""Shared fixtures for the data-layer suites."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _fresh_corpactions_cache():
    """Isolate the per-lake corp-actions maps cache between tests.

    The cache keys on ``(kind, lake_uri)`` for process lifetime; today every
    ``load_adjusted_bars`` test uses a unique per-test ``file://{tmp_path}``
    lake so collisions cannot occur, but a future test using a constant
    lake_uri (e.g. ``cfg.lake_uri`` under moto) would silently read another
    test's cached maps (review finding, 2026-08-07). Clearing on both sides
    closes the coupling permanently.
    """
    from optionsr.data.massive_bars_lake import clear_corpactions_cache

    clear_corpactions_cache()
    yield
    clear_corpactions_cache()
