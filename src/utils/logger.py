"""
日志系统
提供统一的日志记录功能
"""

import logging
import sys
import os
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
import colorlog

from ..config.settings import DeviceType

# 日志格式
CONSOLE_FORMAT = '%(log_color)s%(asctime)s - %(name)s - %(levelname)s - %(message)s'
FILE_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

# 日志颜色配置
LOG_COLORS = {
    'DEBUG': 'cyan',
    'INFO': 'green',
    'WARNING': 'yellow',
    'ERROR': 'red',
    'CRITICAL': 'red,bg_white',
}

class Logger:
    """自定义日志记录器"""
    
    def __init__(self, name: str, level: str = "INFO"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level.upper()))
        
        # 避免重复添加处理器
        if not self.logger.handlers:
            self._setup_handlers()
    
    def _setup_handlers(self):
        """设置日志处理器"""
        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.logger.level)
        
        console_formatter = colorlog.ColoredFormatter(
            CONSOLE_FORMAT,
            log_colors=LOG_COLORS
        )
        console_handler.setFormatter(console_formatter)
        
        self.logger.addHandler(console_handler)
    
    def add_file_handler(self, log_file: str, level: str = "INFO"):
        """添加文件处理器"""
        # 创建日志目录
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(getattr(logging, level.upper()))
        
        file_formatter = logging.Formatter(FILE_FORMAT)
        file_handler.setFormatter(file_formatter)
        
        self.logger.addHandler(file_handler)
    
    def debug(self, msg: str, *args, **kwargs):
        """记录调试信息"""
        self.logger.debug(msg, *args, **kwargs)
    
    def info(self, msg: str, *args, **kwargs):
        """记录一般信息"""
        self.logger.info(msg, *args, **kwargs)
    
    def warning(self, msg: str, *args, **kwargs):
        """记录警告信息"""
        self.logger.warning(msg, *args, **kwargs)
    
    def error(self, msg: str, *args, **kwargs):
        """记录错误信息"""
        self.logger.error(msg, *args, **kwargs)
    
    def critical(self, msg: str, *args, **kwargs):
        """记录严重错误"""
        self.logger.critical(msg, *args, **kwargs)
    
    def exception(self, msg: str, *args, exc_info=True, **kwargs):
        """记录异常信息"""
        self.logger.exception(msg, *args, exc_info=exc_info, **kwargs)

def setup_logger(
    level: str = "INFO",
    log_file: Optional[str] = None,
    device_type: DeviceType = DeviceType.PC
) -> None:
    """
    设置全局日志配置
    
    Args:
        level: 日志级别
        log_file: 日志文件路径
        device_type: 设备类型，影响日志配置
    """
    # 设置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))
    
    # 移除所有现有的处理器
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper()))
    
    # 根据设备类型调整格式
    if device_type == DeviceType.RPI:
        # 树莓派上使用简单格式
        console_format = '%(levelname)s: %(message)s'
        file_format = '%(asctime)s - %(levelname)s - %(message)s'
    else:
        console_format = CONSOLE_FORMAT
        file_format = FILE_FORMAT
    
    console_formatter = colorlog.ColoredFormatter(
        console_format,
        log_colors=LOG_COLORS
    )
    console_handler.setFormatter(console_formatter)
    
    root_logger.addHandler(console_handler)
    
    # 文件处理器（如果指定了日志文件）
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(getattr(logging, level.upper()))
        
        file_formatter = logging.Formatter(file_format)
        file_handler.setFormatter(file_formatter)
        
        root_logger.addHandler(file_handler)
    
    # 设置第三方库的日志级别
    logging.getLogger("asyncio").setLevel(logging.WARNING)
    logging.getLogger("aiohttp").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    
    # 记录日志配置信息
    logger = logging.getLogger(__name__)
    logger.info(f"日志系统已初始化，级别: {level}")
    if log_file:
        logger.info(f"日志文件: {log_file}")
    logger.info(f"设备类型: {device_type.value}")

def get_logger(name: str) -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称
    
    Returns:
        logging.Logger: 日志记录器实例
    """
    return logging.getLogger(name)

# 全局日志记录器
logger = get_logger(__name__)

class LogManager:
    """日志管理器"""
    
    def __init__(self, base_dir: str = "logs"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        # 日志文件
        self.current_log = self.base_dir / "assistant.log"
        self.error_log = self.base_dir / "error.log"
        self.debug_log = self.base_dir / "debug.log"
        
        # 设置轮转
        self.max_size = 10 * 1024 * 1024  # 10MB
        self.backup_count = 5
        
    def rotate_logs(self):
        """轮转日志文件"""
        for log_file in [self.current_log, self.error_log, self.debug_log]:
            if log_file.exists() and log_file.stat().st_size > self.max_size:
                self._rotate_file(log_file)
    
    def _rotate_file(self, file_path: Path):
        """轮转单个文件"""
        for i in range(self.backup_count - 1, 0, -1):
            old_file = file_path.with_suffix(f".{i}.log")
            new_file = file_path.with_suffix(f".{i+1}.log")
            
            if old_file.exists():
                old_file.rename(new_file)
        
        # 备份当前文件
        backup_file = file_path.with_suffix(".1.log")
        if file_path.exists():
            file_path.rename(backup_file)
    
    def get_log_stats(self) -> Dict[str, Any]:
        """获取日志统计"""
        stats = {}
        
        for log_file in [self.current_log, self.error_log, self.debug_log]:
            if log_file.exists():
                size = log_file.stat().st_size
                stats[log_file.name] = {
                    "size": size,
                    "size_human": self._humanize_size(size),
                    "exists": True
                }
            else:
                stats[log_file.name] = {
                    "size": 0,
                    "size_human": "0B",
                    "exists": False
                }
        
        return stats
    
    def _humanize_size(self, size_bytes: int) -> str:
        """将字节数转换为可读格式"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f}{unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f}TB"
    
    def clear_logs(self, days: int = 30):
        """清除旧日志"""
        import time
        cutoff_time = time.time() - (days * 24 * 3600)
        
        for log_file in self.base_dir.glob("*.log*"):
            if log_file.stat().st_mtime < cutoff_time:
                try:
                    log_file.unlink()
                except Exception as e:
                    logger.warning(f"删除日志文件失败 {log_file}: {e}")
    
    def get_recent_errors(self, limit: int = 10) -> list:
        """获取最近的错误日志"""
        errors = []
        
        if self.error_log.exists():
            with open(self.error_log, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            # 提取错误行
            for line in reversed(lines[-limit*10:]):  # 读取更多行以确保获取足够的错误
                if 'ERROR' in line or 'CRITICAL' in line:
                    errors.append(line.strip())
                    if len(errors) >= limit:
                        break
        
        return errors

# 全局日志管理器
log_manager = LogManager()