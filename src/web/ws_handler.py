"""
WebSocket处理器
提供实时通信功能
"""

import asyncio
import json
import weakref
from typing import Dict, List, Any, Optional
from datetime import datetime

from aiohttp import web, WSMsgType
from aiohttp.web_ws import WebSocketResponse

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

class WebSocketManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        self.connections: weakref.WeakSet[WebSocketResponse] = weakref.WeakSet()
        self.subscriptions: Dict[str, List[WebSocketResponse]] = {}
        self.user_sessions: Dict[str, WebSocketResponse] = {}
        
    async def handle_websocket(self, request: web.Request) -> WebSocketResponse:
        """处理WebSocket连接"""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        
        # 获取客户端信息
        client_ip = request.remote
        user_agent = request.headers.get('User-Agent', 'unknown')
        
        logger.info(f"WebSocket连接建立: {client_ip}")
        
        # 添加到连接集合
        self.connections.add(ws)
        
        try:
            # 发送欢迎消息
            await self.send_to_ws(ws, {
                "type": "welcome",
                "data": {
                    "message": "WebSocket连接已建立",
                    "timestamp": datetime.now().isoformat(),
                    "server_info": {
                        "version": "1.0.0",
                        "model_mode": settings.model_type.value
                    }
                }
            })
            
            # 处理消息
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    await self.handle_message(ws, msg.data, client_ip)
                elif msg.type == WSMsgType.ERROR:
                    logger.error(f"WebSocket错误: {ws.exception()}")
                    
        except asyncio.CancelledError:
            logger.info(f"WebSocket连接取消: {client_ip}")
        except Exception as e:
            logger.error(f"WebSocket处理异常: {e}")
        finally:
            # 清理连接
            self.connections.discard(ws)
            
            # 从订阅中移除
            for channel, connections in self.subscriptions.items():
                if ws in connections:
                    connections.remove(ws)
            
            # 从用户会话中移除
            user_id_to_remove = None
            for user_id, connection in self.user_sessions.items():
                if connection == ws:
                    user_id_to_remove = user_id
                    break
            
            if user_id_to_remove:
                del self.user_sessions[user_id_to_remove]
            
            logger.info(f"WebSocket连接关闭: {client_ip}")
        
        return ws
    
    async def handle_message(self, ws: WebSocketResponse, message: str, client_ip: str):
        """处理WebSocket消息"""
        try:
            data = json.loads(message)
            msg_type = data.get('type')
            payload = data.get('data', {})
            
            logger.debug(f"收到WebSocket消息: {msg_type} from {client_ip}")
            
            if msg_type == 'auth':
                # 身份验证
                user_id = payload.get('user_id')
                if user_id:
                    self.user_sessions[user_id] = ws
                    await self.send_to_ws(ws, {
                        "type": "auth_success",
                        "data": {
                            "user_id": user_id,
                            "message": "身份验证成功"
                        }
                    })
            
            elif msg_type == 'subscribe':
                # 订阅频道
                channel = payload.get('channel')
                if channel:
                    await self.subscribe(ws, channel)
            
            elif msg_type == 'unsubscribe':
                # 取消订阅
                channel = payload.get('channel')
                if channel:
                    await self.unsubscribe(ws, channel)
            
            elif msg_type == 'chat_message':
                # 聊天消息
                user_id = payload.get('user_id', 'anonymous')
                message_text = payload.get('message', '')
                
                if message_text:
                    # 广播消息给所有连接
                    await self.broadcast({
                        "type": "chat_message",
                        "data": {
                            "user_id": user_id,
                            "message": message_text,
                            "timestamp": datetime.now().isoformat(),
                            "client_ip": client_ip
                        }
                    })
            
            elif msg_type == 'ping':
                # 心跳包
                await self.send_to_ws(ws, {
                    "type": "pong",
                    "data": {
                        "timestamp": datetime.now().isoformat()
                    }
                })
            
            else:
                logger.warning(f"未知的WebSocket消息类型: {msg_type}")
                
        except json.JSONDecodeError:
            logger.error(f"无效的JSON消息: {message}")
            await self.send_to_ws(ws, {
                "type": "error",
                "data": {
                    "message": "无效的JSON格式",
                    "timestamp": datetime.now().isoformat()
                }
            })
        except Exception as e:
            logger.error(f"处理WebSocket消息失败: {e}")
            await self.send_to_ws(ws, {
                "type": "error",
                "data": {
                    "message": f"处理消息失败: {str(e)}",
                    "timestamp": datetime.now().isoformat()
                }
            })
    
    async def subscribe(self, ws: WebSocketResponse, channel: str):
        """订阅频道"""
        if channel not in self.subscriptions:
            self.subscriptions[channel] = []
        
        if ws not in self.subscriptions[channel]:
            self.subscriptions[channel].append(ws)
            
            await self.send_to_ws(ws, {
                "type": "subscribe_success",
                "data": {
                    "channel": channel,
                    "message": f"已订阅频道: {channel}",
                    "subscriber_count": len(self.subscriptions[channel])
                }
            })
            
            logger.info(f"客户端订阅频道: {channel}")
    
    async def unsubscribe(self, ws: WebSocketResponse, channel: str):
        """取消订阅频道"""
        if channel in self.subscriptions and ws in self.subscriptions[channel]:
            self.subscriptions[channel].remove(ws)
            
            await self.send_to_ws(ws, {
                "type": "unsubscribe_success",
                "data": {
                    "channel": channel,
                    "message": f"已取消订阅频道: {channel}"
                }
            })
            
            logger.info(f"客户端取消订阅频道: {channel}")
    
    async def broadcast(self, message: Dict[str, Any], channel: Optional[str] = None):
        """广播消息"""
        message_json = json.dumps(message, ensure_ascii=False)
        
        if channel:
            # 广播到特定频道
            if channel in self.subscriptions:
                for ws in self.subscriptions[channel]:
                    if not ws.closed:
                        await ws.send_str(message_json)
        else:
            # 广播到所有连接
            for ws in self.connections:
                if not ws.closed:
                    await ws.send_str(message_json)
    
    async def send_to_user(self, user_id: str, message: Dict[str, Any]):
        """发送消息给特定用户"""
        if user_id in self.user_sessions:
            ws = self.user_sessions[user_id]
            if not ws.closed:
                await self.send_to_ws(ws, message)
    
    async def send_to_ws(self, ws: WebSocketResponse, message: Dict[str, Any]):
        """发送消息到WebSocket"""
        if not ws.closed:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.error(f"发送WebSocket消息失败: {e}")
    
    async def broadcast_system_status(self, status_data: Dict[str, Any]):
        """广播系统状态"""
        await self.broadcast({
            "type": "system_status",
            "data": {
                **status_data,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    async def broadcast_model_update(self, model_data: Dict[str, Any]):
        """广播模型更新"""
        await self.broadcast({
            "type": "model_update",
            "data": {
                **model_data,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    async def broadcast_chat_message(self, message_data: Dict[str, Any]):
        """广播聊天消息"""
        await self.broadcast({
            "type": "chat_message",
            "data": {
                **message_data,
                "timestamp": datetime.now().isoformat()
            }
        })
    
    def get_connection_count(self) -> int:
        """获取连接数"""
        return len(self.connections)
    
    def get_subscription_stats(self) -> Dict[str, Any]:
        """获取订阅统计"""
        stats = {
            "total_connections": len(self.connections),
            "channels": {}
        }
        
        for channel, connections in self.subscriptions.items():
            stats["channels"][channel] = len(connections)
        
        return stats
    
    async def close_all(self):
        """关闭所有连接"""
        for ws in self.connections:
            if not ws.closed:
                await ws.close()
        
        self.connections.clear()
        self.subscriptions.clear()
        self.user_sessions.clear()

# 全局WebSocket管理器实例
websocket_manager = WebSocketManager()