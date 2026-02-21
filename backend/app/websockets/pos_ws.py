"""WebSocket for real-time POS and inventory updates."""
import json
from typing import Dict, Set

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

logger = structlog.get_logger()
router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections organized by branch."""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, branch_id: str):
        await websocket.accept()
        if branch_id not in self.active_connections:
            self.active_connections[branch_id] = set()
        self.active_connections[branch_id].add(websocket)
        logger.info("WebSocket connected", branch_id=branch_id)

    def disconnect(self, websocket: WebSocket, branch_id: str):
        if branch_id in self.active_connections:
            self.active_connections[branch_id].discard(websocket)
            if not self.active_connections[branch_id]:
                del self.active_connections[branch_id]
        logger.info("WebSocket disconnected", branch_id=branch_id)

    async def broadcast_to_branch(self, branch_id: str, message: dict):
        """Send message to all connections in a branch."""
        if branch_id not in self.active_connections:
            return
        disconnected = []
        for connection in self.active_connections[branch_id]:
            try:
                if connection.client_state == WebSocketState.CONNECTED:
                    await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.active_connections[branch_id].discard(conn)

    async def broadcast_all(self, message: dict):
        """Send message to all connections across all branches."""
        for branch_id in list(self.active_connections.keys()):
            await self.broadcast_to_branch(branch_id, message)


manager = ConnectionManager()


@router.websocket("/ws/{branch_id}")
async def websocket_endpoint(websocket: WebSocket, branch_id: str):
    """WebSocket endpoint for real-time updates per branch."""
    await manager.connect(websocket, branch_id)
    try:
        while True:
            data = await websocket.receive_text()
            # Echo back for heartbeat
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket, branch_id)


# Utility functions for broadcasting from services
async def notify_sale(branch_id: str, sale_data: dict):
    """Broadcast new sale event."""
    await manager.broadcast_to_branch(branch_id, {
        "type": "sale_completed",
        "data": sale_data,
    })


async def notify_stock_update(branch_id: str, product_id: str, new_quantity: float):
    """Broadcast stock level change."""
    await manager.broadcast_to_branch(branch_id, {
        "type": "stock_update",
        "data": {"product_id": product_id, "quantity": new_quantity},
    })


async def notify_low_stock(branch_id: str, product_name: str, quantity: float, reorder_level: float):
    """Broadcast low stock alert."""
    await manager.broadcast_to_branch(branch_id, {
        "type": "low_stock_alert",
        "data": {
            "product_name": product_name,
            "quantity": quantity,
            "reorder_level": reorder_level,
        },
    })
