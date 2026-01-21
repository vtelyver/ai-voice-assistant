#!/usr/bin/env python3
"""
AI语音助手主程序入口
支持命令行参数和配置文件
"""

import asyncio
import sys
import argparse
import signal
from pathlib import Path
from typing import Optional

from .config.settings import settings, DeviceType
from .core.assistant import VoiceAssistant
from .utils.logger import setup_logger, get_logger
from .web.api import WebAPI
from .web.dashboard import Dashboard

logger = get_logger(__name__)

def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="AI语音助手 - 混合模型语音对话系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  %(prog)s                          # 使用默认配置运行
  %(prog)s --config configs/pc.yaml # 使用指定配置文件
  %(prog)s --no-wake-word           # 禁用唤醒词
  %(prog)s --web-only               # 只启动Web界面
  %(prog)s --debug                  # 调试模式
        """
    )
    
    parser.add_argument(
        "--config",
        type=str,
        default="configs/default.yaml",
        help="配置文件路径 (默认: configs/default.yaml)"
    )
    
    parser.add_argument(
        "--device",
        type=str,
        choices=["pc", "rpi", "jetson", "auto"],
        default="auto",
        help="设备类型 (默认: auto检测)"
    )
    
    parser.add_argument(
        "--no-wake-word",
        action="store_true",
        help="禁用唤醒词检测，持续监听"
    )
    
    parser.add_argument(
        "--web-only",
        action="store_true",
        help="只启动Web界面，不启动语音助手"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="启用调试模式，更详细的日志"
    )
    
    parser.add_argument(
        "--log-file",
        type=str,
        help="日志文件路径"
    )
    
    parser.add_argument(
        "--model",
        type=str,
        choices=["local", "cloud", "hybrid"],
        help="强制使用指定模型模式"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version=f"AI语音助手 v{__version__}"
    )
    
    return parser.parse_args()

def setup_environment(args):
    """设置运行环境"""
    # 创建必要的目录
    directories = [
        "logs",
        "data/cache",
        "data/users",
        "models",
        "sounds",
        "configs"
    ]
    
    for dir_name in directories:
        Path(dir_name).mkdir(parents=True, exist_ok=True)
    
    # 加载配置文件
    if Path(args.config).exists():
        settings.load_from_yaml(args.config)
        logger.info(f"已加载配置文件: {args.config}")
    else:
        logger.warning(f"配置文件不存在: {args.config}，使用默认配置")
    
    # 覆盖设备类型
    if args.device != "auto":
        device_map = {
            "pc": DeviceType.PC,
            "rpi": DeviceType.RPI,
            "jetson": DeviceType.JETSON
        }
        settings.device_type = device_map.get(args.device, DeviceType.UNKNOWN)
    else:
        settings.device_type = settings.detect_device()
    
    # 覆盖唤醒词设置
    if args.no_wake_word:
        settings.wake_word_enabled = False
    
    # 覆盖模型模式
    if args.model:
        from .config.settings import ModelType
        model_map = {
            "local": ModelType.LOCAL,
            "cloud": ModelType.CLOUD,
            "hybrid": ModelType.HYBRID
        }
        settings.model_type = model_map[args.model]
    
    # 设置日志级别
    if args.debug:
        settings.log_level = "DEBUG"
    
    if args.log_file:
        settings.log_file = args.log_file
    
    # 重新配置日志
    setup_logger(
        level=settings.log_level,
        log_file=settings.log_file,
        device_type=settings.device_type
    )
    
    # 打印配置信息
    logger.info(f"设备类型: {settings.device_type.value}")
    logger.info(f"模型模式: {settings.model_type.value}")
    logger.info(f"唤醒词: {'启用' if settings.wake_word_enabled else '禁用'}")
    logger.info(f"本地模型: {settings.local_model_name}")
    logger.info(f"云端模型: {settings.cloud_model_provider}/{settings.cloud_model_name}")

async def run_web_server():
    """启动Web服务器"""
    try:
        web_api = WebAPI()
        dashboard = Dashboard()
        
        # 启动API服务器
        api_task = asyncio.create_task(web_api.run())
        
        # 启动Web控制台
        dashboard_task = asyncio.create_task(dashboard.run())
        
        logger.info(f"Web API 已启动: http://localhost:{settings.web_api_port}")
        logger.info(f"Web控制台已启动: http://localhost:{settings.web_api_port + 1}")
        
        return api_task, dashboard_task
        
    except Exception as e:
        logger.error(f"启动Web服务器失败: {e}")
        return None, None

async def run_assistant():
    """运行语音助手"""
    assistant = None
    api_task = None
    dashboard_task = None
    
    try:
        # 启动Web服务器（如果启用）
        if settings.enable_web_api:
            api_task, dashboard_task = await run_web_server()
        
        # 如果只启动Web界面
        if getattr(sys.modules['__main__'], '__file__', '').endswith('main.py'):
            args = parse_args()
            if args.web_only:
                logger.info("Web-only模式，等待用户连接...")
                await asyncio.sleep(3600 * 24)  # 等待一天
                return
        
        # 创建语音助手实例
        assistant = VoiceAssistant()
        
        # 设置信号处理
        def signal_handler(signum, frame):
            logger.info(f"收到终止信号: {signum}")
            if assistant:
                asyncio.create_task(assistant.cleanup())
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # 运行助手
        logger.info("启动语音助手...")
        logger.info("说'你好助手'或按下回车键开始对话")
        
        await assistant.run()
        
    except KeyboardInterrupt:
        logger.info("用户中断")
    except Exception as e:
        logger.error(f"运行助手时发生错误: {e}", exc_info=True)
    finally:
        # 清理资源
        if assistant:
            await assistant.cleanup()
        
        # 取消Web任务
        if api_task:
            api_task.cancel()
        if dashboard_task:
            dashboard_task.cancel()
        
        logger.info("语音助手已停止")

def main():
    """主函数"""
    args = parse_args()
    
    # 设置环境
    setup_environment(args)
    
    # 运行助手
    try:
        asyncio.run(run_assistant())
    except KeyboardInterrupt:
        logger.info("程序已终止")
    except Exception as e:
        logger.error(f"程序运行失败: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    # 检查Python版本
    if sys.version_info < (3, 8):
        print("需要Python 3.8或更高版本")
        sys.exit(1)
    
    main()