"""FastAPI app: REST snapshot + WebSocket diff push + orchestrator loop.

Serving posture (PR-DASH-01 hard rules): localhost only — the run script
binds 127.0.0.1:8765 — no auth surface, no external exposure. The app holds
the latest :class:`RadarSnapshot` in memory; the orchestrator loop re-scans
on a configurable cadence (default 60s; EOD data makes faster polling
pointless until intraday data lands) and pushes per-ticker diffs to
connected WebSocket clients.

Endpoints:
- ``GET  /``                  -> the vanilla-JS radar frontend
- ``GET  /api/snapshot``      -> full RadarSnapshot
- ``GET  /api/ticker/{sym}``  -> TickerDetail (technical + IV cards)
- ``POST /api/refresh``       -> run one scan cycle now
- ``GET  /healthz``           -> liveness + cycle counter
- ``WS   /ws``                -> snapshot on connect, then DiffMessages
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from optionsr.dashboard.backend.config import ScanConfig, load_config
from optionsr.dashboard.backend.scan import ScanResult, run_scan
from optionsr.dashboard.models.cards import (
    DiffMessage,
    RadarRow,
    RadarSnapshot,
    SnapshotMessage,
)

logger = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class _WsHub:
    """Tracks connected WebSocket clients and fans out JSON payloads."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, payload: str) -> None:
        async with self._lock:
            clients = list(self._clients)
        for ws in clients:
            try:
                await ws.send_text(payload)
            except Exception:
                await self.disconnect(ws)


def _diff_rows(
    previous: dict[str, RadarRow], current: list[RadarRow]
) -> tuple[list[RadarRow], list[str]]:
    changed = [row for row in current if previous.get(row.ticker) != row]
    seen = {row.ticker for row in current}
    removed = [ticker for ticker in previous if ticker not in seen]
    return changed, removed


def create_app(
    config: ScanConfig | None = None,
    *,
    scan_runner: Callable[[ScanConfig], ScanResult] | None = None,
    run_loop: bool = True,
) -> FastAPI:
    """App factory. Tests inject ``scan_runner`` and set ``run_loop=False``."""
    cfg = config or load_config()
    runner = scan_runner or run_scan

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task: asyncio.Task | None = None
        if run_loop:
            task = asyncio.create_task(_orchestrator(app))
        yield
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    app = FastAPI(title="OptionsRR discretionary radar", lifespan=lifespan)
    app.state.config = cfg
    app.state.hub = _WsHub()
    app.state.snapshot = RadarSnapshot(
        status="warming", cadence_seconds=cfg.cadence_seconds, universe=list(cfg.universe)
    )
    app.state.details = {}
    app.state.scan_lock = asyncio.Lock()

    async def _cycle_once(app: FastAPI) -> RadarSnapshot:
        """Run one scan in a worker thread, store + broadcast the result."""
        async with app.state.scan_lock:
            loop = asyncio.get_running_loop()
            previous: RadarSnapshot = app.state.snapshot
            prev_rows = {row.ticker: row for row in previous.rows}
            try:
                result: ScanResult = await loop.run_in_executor(None, runner, cfg)
                status = "ok" if not result.errors else "error"
            except Exception as exc:
                logger.exception("scan cycle failed")
                result = ScanResult(rows=previous.rows, details=app.state.details)
                status = "error"
                result.errors.append(str(exc))
            snapshot = RadarSnapshot(
                status=status,
                cycle=previous.cycle + 1,
                generated_at=dt.datetime.now(dt.UTC),
                cadence_seconds=cfg.cadence_seconds,
                universe=list(cfg.universe),
                rows=result.rows,
                errors=result.errors,
            )
            app.state.snapshot = snapshot
            app.state.details = result.details
            changed, removed = _diff_rows(prev_rows, snapshot.rows)
            # Status-only transitions (ok -> error and back) must reach WS
            # clients even when no row changed.
            if changed or removed or previous.status != status:
                message = DiffMessage(
                    cycle=snapshot.cycle,
                    generated_at=snapshot.generated_at,
                    status="ok" if status == "ok" else "error",
                    changed=changed,
                    removed=removed,
                )
                await app.state.hub.broadcast(message.model_dump_json())
            return snapshot

    async def _orchestrator(app: FastAPI) -> None:
        while True:
            try:
                await _cycle_once(app)
            except Exception:
                logger.exception("orchestrator cycle error")
            await asyncio.sleep(cfg.cadence_seconds)

    app.state.cycle_once = _cycle_once

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    @app.get("/api/snapshot")
    async def snapshot() -> RadarSnapshot:
        return app.state.snapshot

    @app.get("/api/ticker/{symbol}")
    async def ticker_detail(symbol: str):
        detail = app.state.details.get(symbol.upper())
        if detail is None:
            raise HTTPException(status_code=404, detail=f"no detail for {symbol.upper()}")
        return detail

    @app.post("/api/refresh")
    async def refresh() -> RadarSnapshot:
        return await _cycle_once(app)

    @app.get("/healthz")
    async def healthz() -> dict:
        snap: RadarSnapshot = app.state.snapshot
        return {"ok": True, "status": snap.status, "cycle": snap.cycle}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        hub: _WsHub = app.state.hub
        await hub.connect(ws)
        try:
            await ws.send_text(SnapshotMessage(data=app.state.snapshot).model_dump_json())
            while True:
                # Clients don't send data; this keeps the connection open and
                # detects disconnects.
                await ws.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            await hub.disconnect(ws)

    return app
