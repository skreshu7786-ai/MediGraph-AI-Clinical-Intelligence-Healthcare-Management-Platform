"""In-memory WebSocket connection manager for real-time patient vital streaming."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class MonitoringConnectionManager:
    """Manage active WebSocket subscribers per patient_id."""

    def __init__(self) -> None:
        self._rooms: dict[int, set[WebSocket]] = defaultdict(set)

    async def connect(self, patient_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms[patient_id].add(websocket)

    def disconnect(self, patient_id: int, websocket: WebSocket) -> None:
        room = self._rooms.get(patient_id)
        if room:
            room.discard(websocket)
            if not room:
                self._rooms.pop(patient_id, None)

    async def broadcast(self, patient_id: int, payload: dict[str, Any]) -> None:
        room = list(self._rooms.get(patient_id, set()))
        stale: list[WebSocket] = []
        for ws in room:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(patient_id, ws)


monitoring_ws_manager = MonitoringConnectionManager()
