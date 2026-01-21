"""
温度监控
监控设备温度
"""

import asyncio
from typing import Optional, Dict, Any
from dataclasses import dataclass

from ..config.settings import settings, DeviceType
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class TemperatureReading:
    """温度读数"""
    temperature: float  # 摄氏度
    timestamp: float
    source: str
    warning: bool = False
    critical: bool = False

class TemperatureMonitor:
    """温度监控器"""
    
    def __init__(self, warning_threshold: float = 70.0, 
                 critical_threshold: float = 85.0):
        """
        初始化温度监控器
        
        Args:
            warning_threshold: 警告阈值（摄氏度）
            critical_threshold: 临界阈值（摄氏度）
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        
        # 监控任务
        self.monitor_task: Optional[asyncio.Task] = None
        self.is_monitoring = False
        
        # 温度历史
        self.temperature_history = []
        self.max_history_size = 100
        
        # 统计信息
        self.stats = {
            "total_readings": 0,
            "warning_count": 0,
            "critical_count": 0,
            "max_temperature": 0.0,
            "min_temperature": 1000.0,
            "avg_temperature": 0.0,
        }
    
    async def start_monitoring(self, interval: float = 30.0):
        """
        开始温度监控
        
        Args:
            interval: 监控间隔（秒）
        """
        if self.is_monitoring:
            logger.warning("温度监控已在运行")
            return
        
        self.is_monitoring = True
        self.monitor_task = asyncio.create_task(self._monitor_loop(interval))
        
        logger.info(f"开始温度监控，间隔: {interval}秒")
    
    async def stop_monitoring(self):
        """停止温度监控"""
        self.is_monitoring = False
        
        if self.monitor_task and not self.monitor_task.done():
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        self.monitor_task = None
        logger.info("温度监控已停止")
    
    async def _monitor_loop(self, interval: float):
        """温度监控循环"""
        import time
        
        try:
            while self.is_monitoring:
                # 读取温度
                reading = await self.read_temperature()
                
                if reading:
                    # 处理温度读数
                    await self._process_reading(reading)
                
                # 等待下一次读取
                await asyncio.sleep(interval)
                
        except asyncio.CancelledError:
            # 监控被取消
            pass
        except Exception as e:
            logger.error(f"温度监控错误: {e}")
    
    async def read_temperature(self) -> Optional[TemperatureReading]:
        """
        读取温度
        
        Returns:
            温度读数
        """
        import time
        
        try:
            if settings.device_type == DeviceType.RPI:
                # 树莓派：从系统文件读取
                temperature = await self._read_rpi_temperature()
                source = "rpi_cpu"
            else:
                # 其他设备：使用模拟温度
                temperature = await self._read_simulated_temperature()
                source = "simulated"
            
            if temperature is not None:
                # 检查是否超过阈值
                warning = temperature >= self.warning_threshold
                critical = temperature >= self.critical_threshold
                
                reading = TemperatureReading(
                    temperature=temperature,
                    timestamp=time.time(),
                    source=source,
                    warning=warning,
                    critical=critical
                )
                
                return reading
            
        except Exception as e:
            logger.error(f"读取温度失败: {e}")
        
        return None
    
    async def _read_rpi_temperature(self) -> Optional[float]:
        """读取树莓派温度"""
        try:
            # 读取树莓派CPU温度
            with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
                temp_str = f.read().strip()
            
            # 转换为摄氏度
            temperature = float(temp_str) / 1000.0
            return temperature
            
        except FileNotFoundError:
            logger.warning("树莓派温度文件不存在")
            return None
        except Exception as e:
            logger.error(f"读取树莓派温度失败: {e}")
            return None
    
    async def _read_simulated_temperature(self) -> float:
        """读取模拟温度（用于非树莓派设备）"""
        import random
        
        # 生成模拟温度：基础温度 + 随机波动
        base_temp = 40.0  # 基础温度
        fluctuation = random.uniform(-2.0, 5.0)  # 随机波动
        
        # 随时间缓慢变化
        import time
        time_factor = time.time() % 3600 / 3600  # 每小时循环
        time_variation = 5.0 * (0.5 - abs(time_factor - 0.5))  # 正弦变化
        
        temperature = base_temp + fluctuation + time_variation
        
        return round(temperature, 1)
    
    async def _process_reading(self, reading: TemperatureReading):
        """处理温度读数"""
        # 更新历史
        self.temperature_history.append(reading)
        
        # 限制历史大小
        if len(self.temperature_history) > self.max_history_size:
            self.temperature_history.pop(0)
        
        # 更新统计
        self.stats["total_readings"] += 1
        
        if reading.warning:
            self.stats["warning_count"] += 1
        
        if reading.critical:
            self.stats["critical_count"] += 1
        
        # 更新最大/最小温度
        self.stats["max_temperature"] = max(self.stats["max_temperature"], reading.temperature)
        self.stats["min_temperature"] = min(self.stats["min_temperature"], reading.temperature)
        
        # 更新平均温度
        if self.stats["total_readings"] == 1:
            self.stats["avg_temperature"] = reading.temperature
        else:
            self.stats["avg_temperature"] = (
                self.stats["avg_temperature"] * 0.9 + reading.temperature * 0.1
            )
        
        # 记录警告或临界温度
        if reading.critical:
            logger.critical(f"温度临界: {reading.temperature}°C")
        elif reading.warning:
            logger.warning(f"温度警告: {reading.temperature}°C")
        else:
            logger.debug(f"温度正常: {reading.temperature}°C")
    
    def get_current_temperature(self) -> Optional[TemperatureReading]:
        """获取当前温度"""
        if self.temperature_history:
            return self.temperature_history[-1]
        return None
    
    def get_temperature_history(self, limit: int = 10) -> list:
        """
        获取温度历史
        
        Args:
            limit: 返回的历史记录数量
        
        Returns:
            温度历史列表
        """
        return self.temperature_history[-limit:] if self.temperature_history else []
    
    def get_temperature_stats(self) -> Dict[str, Any]:
        """获取温度统计"""
        import time
        
        stats = self.stats.copy()
        
        # 添加当前温度
        current = self.get_current_temperature()
        if current:
            stats["current_temperature"] = current.temperature
            stats["current_warning"] = current.warning
            stats["current_critical"] = current.critical
        else:
            stats["current_temperature"] = None
            stats["current_warning"] = False
            stats["current_critical"] = False
        
        # 计算温度趋势
        if len(self.temperature_history) >= 2:
            recent_temps = [r.temperature for r in self.temperature_history[-5:]]
            if len(recent_temps) >= 2:
                stats["trend"] = "rising" if recent_temps[-1] > recent_temps[0] else "falling"
            else:
                stats["trend"] = "stable"
        else:
            stats["trend"] = "unknown"
        
        # 添加时间信息
        stats["last_reading_time"] = current.timestamp if current else None
        stats["is_monitoring"] = self.is_monitoring
        
        return stats
    
    async def check_temperature(self) -> Dict[str, Any]:
        """
        检查温度状态
        
        Returns:
            温度状态信息
        """
        reading = await self.read_temperature()
        
        if reading:
            status = "normal"
            if reading.critical:
                status = "critical"
            elif reading.warning:
                status = "warning"
            
            return {
                "status": status,
                "temperature": reading.temperature,
                "warning_threshold": self.warning_threshold,
                "critical_threshold": self.critical_threshold,
                "source": reading.source,
                "timestamp": reading.timestamp,
            }
        else:
            return {
                "status": "error",
                "temperature": None,
                "error": "无法读取温度",
            }
    
    def set_thresholds(self, warning: float, critical: float):
        """
        设置温度阈值
        
        Args:
            warning: 警告阈值
            critical: 临界阈值
        """
        self.warning_threshold = warning
        self.critical_threshold = critical
        
        logger.info(f"温度阈值已更新: 警告={warning}°C, 临界={critical}°C")
    
    async def cleanup(self):
        """清理资源"""
        await self.stop_monitoring()
        
        # 清空历史
        self.temperature_history.clear()
        
        logger.info("温度监控器已清理")