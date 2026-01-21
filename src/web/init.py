"""
Web接口模块
提供REST API和Web控制台
"""

from .api import WebAPI, app
from .dashboard import Dashboard
from .ws_handler import WebSocketHandler, websocket_manager

__all__ = [
    "WebAPI",
    "app",
    "Dashboard",
    "WebSocketHandler",
    "websocket_manager",
]