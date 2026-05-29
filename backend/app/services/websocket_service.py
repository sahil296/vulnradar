import json
from uuid import UUID
from fastapi import WebSocket
from typing import Dict, List

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, scan_id: UUID, websocket: WebSocket):
        await websocket.accept()
        key = str(scan_id)
        if key not in self.active_connections:
            self.active_connections[key] = []
        self.active_connections[key].append(websocket)

    def disconnect(self, scan_id: UUID, websocket: WebSocket):
        key = str(scan_id)
        if key in self.active_connections:
            self.active_connections[key].remove(websocket)

    async def broadcast(self, scan_id: UUID, message: dict):
        key = str(scan_id)
        if key in self.active_connections:
            for connection in self.active_connections[key]:
                try:
                    await connection.send_text(json.dumps(message))
                except Exception:
                    pass

manager = ConnectionManager()