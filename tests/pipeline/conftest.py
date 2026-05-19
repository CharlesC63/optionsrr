"""Shared fixtures for ``tests/pipeline/``.

Adds a tiny 2-ticker ``universe.yaml`` fixture and two fake clients
(replay-mode and live-mode) used by ``test_backfill.py`` and reused by
PR-I..PR-L.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml


@pytest.fixture
def universe_yaml(tmp_path: Path) -> Path:
    """Tiny 2-ticker universe.yaml fixture (AAPL + MSFT)."""
    p = tmp_path / "universe.yaml"
    p.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0",
                "version": "test",
                "count": 2,
                "tickers": ["AAPL", "MSFT"],
            }
        )
    )
    return p


class FakeReplayClient:
    """Fixture client; ``replay_mode`` True, ``fetch_inputs`` is bound."""

    replay_mode = True

    def __init__(
        self,
        payload_fn: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self._payload_fn = payload_fn or (lambda *, as_of, ticker: {"x": as_of.timestamp()})

    def fetch_inputs(self, *, as_of: dt.datetime, ticker: str) -> dict[str, Any]:
        return self._payload_fn(as_of=as_of, ticker=ticker)


class FakeLiveClient:
    """``replay_mode`` False — backfill must reject this."""

    replay_mode = False

    def fetch_inputs(self, *, as_of: dt.datetime, ticker: str) -> dict[str, Any]:
        raise AssertionError("fetch_inputs should never be called on a live client")


@pytest.fixture
def replay_client() -> FakeReplayClient:
    return FakeReplayClient()


@pytest.fixture
def live_client() -> FakeLiveClient:
    return FakeLiveClient()
