"""Clients connected to the live feed."""

from typing import List

from fastapi import WebSocket

# Active WebSocket client connections
active_websockets: List[WebSocket] = []
