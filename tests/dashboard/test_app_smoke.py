"""WS smoke: app boots, snapshot endpoint serves a fixture payload.

The scan runner is injected (no lake, no indicators) and the orchestrator
loop is disabled — cycles are driven through POST /api/refresh.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from optionsr.dashboard.backend.config import ScanConfig
from optionsr.dashboard.backend.main import create_app
from optionsr.dashboard.backend.scan import ScanResult
from optionsr.dashboard.models.cards import IvCard, RadarRow, TechnicalCard, TickerDetail


def _fixture_result() -> ScanResult:
    row = RadarRow(
        ticker="AAA",
        close=101.5,
        source="massive:adjusted",
        squeeze_type=2,
        squeeze_label="mid",
        ideal_squeeze=True,
        tm_score=80.0,
        tm_label="Bull",
        regime="bull",
    )
    nodata = RadarRow(ticker="ZZZ", no_data=True)
    details = {
        "AAA": TickerDetail(
            ticker="AAA",
            row=row,
            technical=TechnicalCard(squeeze_type=2, squeeze_label="mid"),
            iv=IvCard(iv30d=20.0, iv_pctile_1y=55.0),
        ),
        "ZZZ": TickerDetail(ticker="ZZZ", row=nodata),
    }
    return ScanResult(rows=[row, nodata], details=details)


def _make_client() -> TestClient:
    config = ScanConfig(universe=("AAA", "ZZZ"), cadence_seconds=60)
    app = create_app(config, scan_runner=lambda _cfg: _fixture_result(), run_loop=False)
    return TestClient(app)


def test_boot_and_snapshot_lifecycle() -> None:
    with _make_client() as client:
        warming = client.get("/api/snapshot").json()
        assert warming["status"] == "warming" and warming["cycle"] == 0
        assert warming["universe"] == ["AAA", "ZZZ"]

        refreshed = client.post("/api/refresh").json()
        assert refreshed["status"] == "ok" and refreshed["cycle"] == 1
        tickers = {row["ticker"]: row for row in refreshed["rows"]}
        assert tickers["AAA"]["close"] == 101.5
        assert tickers["ZZZ"]["no_data"] is True

        snap = client.get("/api/snapshot").json()
        assert snap == refreshed

        health = client.get("/healthz").json()
        assert health["ok"] is True and health["cycle"] == 1


def test_ticker_detail_endpoint() -> None:
    with _make_client() as client:
        client.post("/api/refresh")
        detail = client.get("/api/ticker/aaa").json()  # case-insensitive
        assert detail["ticker"] == "AAA"
        assert detail["technical"]["squeeze_type"] == 2
        assert detail["iv"]["iv30d"] == 20.0
        assert client.get("/api/ticker/NOPE").status_code == 404


def test_websocket_snapshot_then_diff() -> None:
    with _make_client() as client:
        with client.websocket_connect("/ws") as ws:
            first = ws.receive_json()
            assert first["type"] == "snapshot"
            assert first["data"]["status"] == "warming"

            client.post("/api/refresh")
            diff = ws.receive_json()
            assert diff["type"] == "diff"
            assert diff["cycle"] == 1
            changed = {row["ticker"] for row in diff["changed"]}
            assert changed == {"AAA", "ZZZ"}

            # An identical second cycle must NOT push a diff; force a third
            # cycle and confirm ordering by cycle counter instead of timing.
            client.post("/api/refresh")  # no row changes -> no message
            client.app.state.details = {}
            client.post("/api/refresh")  # still no row changes
            snap = client.get("/api/snapshot").json()
            assert snap["cycle"] == 3


def test_status_transition_is_broadcast_without_row_changes() -> None:
    fail = {"on": False}

    def runner(_cfg) -> ScanResult:
        if fail["on"]:
            raise RuntimeError("lake exploded")
        return _fixture_result()

    config = ScanConfig(universe=("AAA", "ZZZ"), cadence_seconds=60)
    app = create_app(config, scan_runner=runner, run_loop=False)
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.receive_json()  # warming snapshot on connect
            client.post("/api/refresh")
            assert ws.receive_json()["status"] == "ok"

            # A failing cycle keeps the previous rows (no row diff) but the
            # ok -> error transition must still reach WS clients.
            fail["on"] = True
            refreshed = client.post("/api/refresh").json()
            assert refreshed["status"] == "error" and refreshed["errors"]
            msg = ws.receive_json()
            assert msg["status"] == "error" and msg["changed"] == []

            # And the recovery (error -> ok) as well.
            fail["on"] = False
            client.post("/api/refresh")
            assert ws.receive_json()["status"] == "ok"


def test_index_serves_frontend() -> None:
    with _make_client() as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "OptionsRR" in response.text
        assert "radar" in response.text.lower()
