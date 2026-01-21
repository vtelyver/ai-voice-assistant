"""
REST API接口
提供HTTP API用于控制和监控
"""

import json
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime
from enum import Enum

from aiohttp import web
import aiohttp_cors

from ..config.settings import settings
from ..utils.logger import get_logger
from .ws_handler import websocket_manager

logger = get_logger(__name__)

class APIStatus(Enum):
    """API状态"""
    SUCCESS = "success"
    ERROR = "error"

class WebAPI:
    """Web API服务器"""
    
    def __init__(self):
        self.app = web.Application()
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        
        # 设置路由
        self.setup_routes()
        
        # 设置CORS
        self.setup_cors()
        
        # 设置中间件
        self.setup_middleware()
    
    def setup_routes(self):
        """设置API路由"""
        
        # 健康检查
        self.app.router.add_get('/', self.handle_root)
        self.app.router.add_get('/health', self.handle_health)
        self.app.router.add_get('/api/health', self.handle_health)
        
        # 系统信息
        self.app.router.add_get('/api/system/info', self.handle_system_info)
        self.app.router.add_get('/api/system/stats', self.handle_system_stats)
        
        # 语音控制
        self.app.router.add_post('/api/voice/recognize', self.handle_voice_recognize)
        self.app.router.add_post('/api/voice/synthesize', self.handle_voice_synthesize)
        
        # 对话API
        self.app.router.add_post('/api/chat', self.handle_chat)
        self.app.router.add_get('/api/chat/history', self.handle_chat_history)
        self.app.router.add_delete('/api/chat/history', self.handle_chat_clear)
        
        # 模型控制
        self.app.router.add_get('/api/models', self.handle_models_list)
        self.app.router.add_post('/api/models/switch', self.handle_model_switch)
        
        # 技能管理
        self.app.router.add_get('/api/skills', self.handle_skills_list)
        
        # 文件上传
        self.app.router.add_post('/api/upload/audio', self.handle_audio_upload)
        
        # WebSocket
        self.app.router.add_get('/ws', websocket_manager.handle_websocket)
        
        # 静态文件服务（用于Web控制台）
        self.app.router.add_static('/static/', 'web/static')
    
    def setup_cors(self):
        """设置CORS"""
        cors = aiohttp_cors.setup(self.app, defaults={
            "*": aiohttp_cors.ResourceOptions(
                allow_credentials=True,
                expose_headers="*",
                allow_headers="*",
            )
        })
        
        # 为所有路由配置CORS
        for route in list(self.app.router.routes()):
            cors.add(route)
    
    def setup_middleware(self):
        """设置中间件"""
        
        @web.middleware
        async def error_middleware(request, handler):
            try:
                response = await handler(request)
                return response
            except web.HTTPException as ex:
                return self.json_response(
                    status=APIStatus.ERROR,
                    message=str(ex),
                    data={"status": ex.status},
                    http_status=ex.status
                )
            except Exception as ex:
                logger.error(f"处理请求时出错: {ex}", exc_info=True)
                return self.json_response(
                    status=APIStatus.ERROR,
                    message="内部服务器错误",
                    data={"error": str(ex)},
                    http_status=500
                )
        
        self.app.middlewares.append(error_middleware)
        
        @web.middleware
        async def logging_middleware(request, handler):
            start_time = asyncio.get_event_loop().time()
            response = await handler(request)
            elapsed = asyncio.get_event_loop().time() - start_time
            
            logger.info(
                f"{request.method} {request.path} "
                f"{response.status} {elapsed:.3f}s"
            )
            
            return response
        
        self.app.middlewares.append(logging_middleware)
    
    async def handle_root(self, request):
        """根路径"""
        return web.Response(
            text="AI语音助手 API\n\n"
                 "访问 /dashboard 查看Web控制台\n"
                 "访问 /api/health 检查服务状态",
            content_type="text/plain"
        )
    
    async def handle_health(self, request):
        """健康检查"""
        health_data = {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "version": "1.0.0",
            "services": {
                "api": True,
                "models": True,  # 这里可以添加实际的检查逻辑
                "audio": True,
            }
        }
        
        return self.json_response(
            status=APIStatus.SUCCESS,
            message="服务运行正常",
            data=health_data
        )
    
    async def handle_system_info(self, request):
        """获取系统信息"""
        import platform
        import psutil
        
        info = {
            "system": {
                "platform": platform.platform(),
                "python_version": platform.python_version(),
                "hostname": platform.node(),
            },
            "hardware": {
                "cpu_cores": psutil.cpu_count(),
                "cpu_usage": psutil.cpu_percent(),
                "memory_total": psutil.virtual_memory().total,
                "memory_used": psutil.virtual_memory().used,
                "memory_percent": psutil.virtual_memory().percent,
            },
            "assistant": {
                "device_type": settings.device_type.value,
                "model_type": settings.model_type.value,
                "wake_word_enabled": settings.wake_word_enabled,
                "local_model": settings.local_model_name,
                "cloud_model": f"{settings.cloud_model_provider}/{settings.cloud_model_name}",
            }
        }
        
        return self.json_response(
            status=APIStatus.SUCCESS,
            data=info
        )
    
    async def handle_system_stats(self, request):
        """获取系统统计"""
        # 这里可以从全局助手实例获取统计信息
        stats = {
            "requests": {
                "total": 0,
                "successful": 0,
                "failed": 0,
            },
            "models": {
                "local_used": 0,
                "cloud_used": 0,
                "cache_hits": 0,
            },
            "performance": {
                "avg_response_time": 0,
                "uptime": 0,
            }
        }
        
        # TODO: 从全局助手实例获取实际统计
        
        return self.json_response(
            status=APIStatus.SUCCESS,
            data=stats
        )
    
    async def handle_voice_recognize(self, request):
        """语音识别API"""
        try:
            # 检查是否有文件上传
            data = await request.post()
            audio_file = data.get('audio')
            
            if not audio_file:
                return self.json_response(
                    status=APIStatus.ERROR,
                    message="未提供音频文件",
                    http_status=400
                )
            
            # TODO: 调用语音识别服务
            # 这里需要实际的语音识别实现
            
            result = {
                "text": "示例识别结果",
                "confidence": 0.95,
                "language": "zh-CN",
                "processing_time": 0.5
            }
            
            return self.json_response(
                status=APIStatus.SUCCESS,
                data=result
            )
            
        except Exception as e:
            logger.error(f"语音识别失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"语音识别失败: {str(e)}",
                http_status=500
            )
    
    async def handle_voice_synthesize(self, request):
        """语音合成API"""
        try:
            data = await request.json()
            text = data.get('text', '')
            
            if not text:
                return self.json_response(
                    status=APIStatus.ERROR,
                    message="未提供文本",
                    http_status=400
                )
            
            # TODO: 调用语音合成服务
            # 这里需要实际的语音合成实现
            
            result = {
                "audio_url": f"/api/audio/generated_{hash(text)}.wav",
                "text": text,
                "language": "zh-CN",
                "processing_time": 1.2
            }
            
            return self.json_response(
                status=APIStatus.SUCCESS,
                data=result
            )
            
        except json.JSONDecodeError:
            return self.json_response(
                status=APIStatus.ERROR,
                message="无效的JSON数据",
                http_status=400
            )
        except Exception as e:
            logger.error(f"语音合成失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"语音合成失败: {str(e)}",
                http_status=500
            )
    
    async def handle_chat(self, request):
        """聊天API"""
        try:
            data = await request.json()
            message = data.get('message', '')
            user_id = data.get('user_id', 'web_user')
            force_cloud = data.get('force_cloud', False)
            
            if not message:
                return self.json_response(
                    status=APIStatus.ERROR,
                    message="未提供消息内容",
                    http_status=400
                )
            
            # TODO: 调用聊天服务
            # 这里需要实际的聊天实现
            
            # 模拟响应
            response_data = {
                "response": "这是一个示例回复",
                "model_used": "local",
                "confidence": 0.8,
                "processing_time": 0.3,
                "message_id": f"msg_{int(asyncio.get_event_loop().time())}"
            }
            
            # 通过WebSocket广播新消息
            await websocket_manager.broadcast({
                "type": "new_message",
                "data": {
                    "user": user_id,
                    "message": message,
                    "response": response_data["response"],
                    "timestamp": datetime.now().isoformat()
                }
            })
            
            return self.json_response(
                status=APIStatus.SUCCESS,
                data=response_data
            )
            
        except json.JSONDecodeError:
            return self.json_response(
                status=APIStatus.ERROR,
                message="无效的JSON数据",
                http_status=400
            )
        except Exception as e:
            logger.error(f"聊天处理失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"聊天处理失败: {str(e)}",
                http_status=500
            )
    
    async def handle_chat_history(self, request):
        """获取聊天历史"""
        try:
            # TODO: 从数据库或文件中获取聊天历史
            history = [
                {
                    "id": "1",
                    "role": "user",
                    "content": "你好",
                    "timestamp": "2024-01-01T10:00:00",
                    "model_used": "local"
                },
                {
                    "id": "2",
                    "role": "assistant",
                    "content": "你好！有什么可以帮你的吗？",
                    "timestamp": "2024-01-01T10:00:01",
                    "model_used": "local"
                }
            ]
            
            return self.json_response(
                status=APIStatus.SUCCESS,
                data={
                    "history": history,
                    "total": len(history),
                    "page": 1,
                    "page_size": 20
                }
            )
            
        except Exception as e:
            logger.error(f"获取聊天历史失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"获取聊天历史失败: {str(e)}",
                http_status=500
            )
    
    async def handle_chat_clear(self, request):
        """清空聊天历史"""
        try:
            # TODO: 实际清空聊天历史
            return self.json_response(
                status=APIStatus.SUCCESS,
                message="聊天历史已清空"
            )
        except Exception as e:
            logger.error(f"清空聊天历史失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"清空聊天历史失败: {str(e)}",
                http_status=500
            )
    
    async def handle_models_list(self, request):
        """获取模型列表"""
        models = {
            "local_models": [
                {
                    "name": settings.local_model_name,
                    "type": "local",
                    "status": "loaded",
                    "parameters": "0.5B"
                }
            ],
            "cloud_models": [
                {
                    "name": settings.cloud_model_name,
                    "provider": settings.cloud_model_provider,
                    "type": "cloud",
                    "status": "available"
                }
            ],
            "current_mode": settings.model_type.value
        }
        
        return self.json_response(
            status=APIStatus.SUCCESS,
            data=models
        )
    
    async def handle_model_switch(self, request):
        """切换模型模式"""
        try:
            data = await request.json()
            mode = data.get('mode')
            
            if mode not in ['local', 'cloud', 'hybrid']:
                return self.json_response(
                    status=APIStatus.ERROR,
                    message="无效的模式，必须是 local, cloud 或 hybrid",
                    http_status=400
                )
            
            # TODO: 实际切换模型模式
            from ..config.settings import ModelType
            model_map = {
                "local": ModelType.LOCAL,
                "cloud": ModelType.CLOUD,
                "hybrid": ModelType.HYBRID
            }
            
            # 这里应该更新全局设置
            # settings.model_type = model_map[mode]
            
            return self.json_response(
                status=APIStatus.SUCCESS,
                message=f"已切换到 {mode} 模式"
            )
            
        except json.JSONDecodeError:
            return self.json_response(
                status=APIStatus.ERROR,
                message="无效的JSON数据",
                http_status=400
            )
        except Exception as e:
            logger.error(f"切换模型失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"切换模型失败: {str(e)}",
                http_status=500
            )
    
    async def handle_skills_list(self, request):
        """获取技能列表"""
        # TODO: 从技能管理器获取技能列表
        skills = [
            {
                "name": "time",
                "description": "查询时间",
                "triggers": ["现在几点", "时间", "日期"],
                "enabled": True
            },
            {
                "name": "calculator",
                "description": "简单计算",
                "triggers": ["计算", "算一下"],
                "enabled": True
            },
            {
                "name": "system",
                "description": "系统控制",
                "triggers": ["退出", "重启", "状态"],
                "enabled": True
            }
        ]
        
        return self.json_response(
            status=APIStatus.SUCCESS,
            data={
                "skills": skills,
                "total": len(skills)
            }
        )
    
    async def handle_audio_upload(self, request):
        """音频文件上传"""
        try:
            data = await request.post()
            audio_file = data.get('audio')
            
            if not audio_file:
                return self.json_response(
                    status=APIStatus.ERROR,
                    message="未提供音频文件",
                    http_status=400
                )
            
            # 保存文件
            import os
            from pathlib import Path
            
            upload_dir = Path("data/uploads")
            upload_dir.mkdir(exist_ok=True)
            
            filename = f"audio_{int(asyncio.get_event_loop().time())}.wav"
            filepath = upload_dir / filename
            
            # 读取文件内容
            content = audio_file.file.read()
            filepath.write_bytes(content)
            
            return self.json_response(
                status=APIStatus.SUCCESS,
                message="音频文件上传成功",
                data={
                    "filename": filename,
                    "size": len(content),
                    "url": f"/api/uploads/{filename}"
                }
            )
            
        except Exception as e:
            logger.error(f"音频上传失败: {e}")
            return self.json_response(
                status=APIStatus.ERROR,
                message=f"音频上传失败: {str(e)}",
                http_status=500
            )
    
    def json_response(self, 
                     status: APIStatus,
                     message: str = "",
                     data: Any = None,
                     http_status: int = 200) -> web.Response:
        """构建JSON响应"""
        response_data = {
            "status": status.value,
            "timestamp": datetime.now().isoformat()
        }
        
        if message:
            response_data["message"] = message
        
        if data is not None:
            response_data["data"] = data
        
        return web.json_response(
            response_data,
            status=http_status
        )
    
    async def run(self):
        """运行API服务器"""
        if not settings.enable_web_api:
            logger.info("Web API 未启用")
            return
        
        # 创建AppRunner
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        
        # 创建TCPSite
        self.site = web.TCPSite(
            self.runner,
            '0.0.0.0',
            settings.web_api_port
        )
        
        # 启动服务器
        await self.site.start()
        
        # 等待停止信号
        try:
            while True:
                await asyncio.sleep(3600)  # 每小时检查一次
        except asyncio.CancelledError:
            pass
        finally:
            await self.stop()
    
    async def stop(self):
        """停止API服务器"""
        if self.site:
            await self.site.stop()
        
        if self.runner:
            await self.runner.cleanup()
        
        logger.info("Web API 服务器已停止")

# 全局应用实例
app = WebAPI().app