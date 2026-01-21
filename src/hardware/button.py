"""
物理按钮控制
处理物理按钮输入
"""

import asyncio
from typing import Optional, Callable, Dict, Any, List
from enum import Enum
from dataclasses import dataclass

from ..config.settings import settings, DeviceType
from ..utils.logger import get_logger

logger = get_logger(__name__)

class ButtonEvent(Enum):
    """按钮事件"""
    PRESS = "press"
    RELEASE = "release"
    LONG_PRESS = "long_press"
    DOUBLE_CLICK = "double_click"

@dataclass
class ButtonConfig:
    """按钮配置"""
    pin: int
    name: str = "button"
    pull_up: bool = True  # 是否使用上拉电阻
    debounce_ms: int = 50  # 防抖时间（毫秒）
    long_press_ms: int = 1000  # 长按时间（毫秒）
    double_click_ms: int = 300  # 双击间隔（毫秒）

class Button:
    """物理按钮"""
    
    def __init__(self, config: ButtonConfig):
        """
        初始化按钮
        
        Args:
            config: 按钮配置
        """
        self.config = config
        
        # GPIO库
        self.gpio = None
        self._init_gpio()
        
        # 状态
        self.is_pressed = False
        self.last_state = False
        self.last_press_time = 0
        self.last_release_time = 0
        self.press_count = 0
        
        # 事件回调
        self.callbacks: Dict[ButtonEvent, List[Callable]] = {
            ButtonEvent.PRESS: [],
            ButtonEvent.RELEASE: [],
            ButtonEvent.LONG_PRESS: [],
            ButtonEvent.DOUBLE_CLICK: [],
        }
        
        # 监控任务
        self.monitor_task: Optional[asyncio.Task] = None
        self.is_monitoring = False
        
        # 统计信息
        self.stats = {
            "presses": 0,
            "releases": 0,
            "long_presses": 0,
            "double_clicks": 0,
            "errors": 0,
        }
    
    def _init_gpio(self):
        """初始化GPIO"""
        if settings.device_type != DeviceType.RPI:
            logger.info(f"非树莓派设备，使用虚拟按钮: {self.config.name}")
            return
        
        try:
            import RPi.GPIO as GPIO
            
            self.gpio = GPIO
            
            # 设置引脚模式
            if self.config.pull_up:
                self.gpio.setup(self.config.pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            else:
                self.gpio.setup(self.config.pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
            
            logger.info(f"按钮初始化成功: {self.config.name} (GPIO{self.config.pin})")
            
        except ImportError:
            logger.warning("RPi.GPIO未安装，使用虚拟按钮")
            self.gpio = None
        except Exception as e:
            logger.error(f"按钮初始化失败: {e}")
            self.gpio = None
    
    def register_callback(self, event: ButtonEvent, callback: Callable):
        """
        注册事件回调
        
        Args:
            event: 按钮事件
            callback: 回调函数
        """
        if event in self.callbacks:
            self.callbacks[event].append(callback)
            logger.debug(f"注册回调: {self.config.name} - {event.value}")
    
    def unregister_callback(self, event: ButtonEvent, callback: Callable):
        """
        注销事件回调
        
        Args:
            event: 按钮事件
            callback: 回调函数
        """
        if event in self.callbacks and callback in self.callbacks[event]:
            self.callbacks[event].remove(callback)
    
    async def start_monitoring(self):
        """开始监控按钮"""
        if self.is_monitoring:
            logger.warning(f"按钮已在监控中: {self.config.name}")
            return
        
        self.is_monitoring = True
        self.monitor_task = asyncio.create_task(self._monitor_loop())
        
        logger.info(f"开始监控按钮: {self.config.name}")
    
    async def stop_monitoring(self):
        """停止监控按钮"""
        self.is_monitoring = False
        
        if self.monitor_task and not self.monitor_task.done():
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        self.monitor_task = None
        logger.info(f"停止监控按钮: {self.config.name}")
    
    async def _monitor_loop(self):
        """按钮监控循环"""
        import time
        
        try:
            while self.is_monitoring:
                # 读取按钮状态
                current_state = self._read_state()
                
                # 检测状态变化
                if current_state != self.last_state:
                    await asyncio.sleep(self.config.debounce_ms / 1000)
                    
                    # 再次读取以确认
                    confirmed_state = self._read_state()
                    
                    if confirmed_state == current_state:
                        # 状态确实改变了
                        self.last_state = current_state
                        
                        if current_state:
                            # 按钮按下
                            await self._handle_press()
                        else:
                            # 按钮释放
                            await self._handle_release()
                
                await asyncio.sleep(0.01)  # 10ms轮询间隔
                
        except asyncio.CancelledError:
            # 监控被取消
            pass
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"按钮监控错误: {e}")
    
    def _read_state(self) -> bool:
        """读取按钮状态"""
        if self.gpio:
            # 物理按钮
            state = self.gpio.input(self.config.pin)
            
            # 根据上拉/下拉配置调整
            if self.config.pull_up:
                # 上拉：按下为低电平
                return state == self.gpio.LOW
            else:
                # 下拉：按下为高电平
                return state == self.gpio.HIGH
        else:
            # 虚拟按钮：始终返回False
            return False
    
    async def _handle_press(self):
        """处理按钮按下事件"""
        import time
        
        self.is_pressed = True
        press_time = time.time()
        self.last_press_time = press_time
        
        # 更新统计
        self.stats["presses"] += 1
        
        # 检查是否双击
        time_since_last_release = press_time - self.last_release_time
        if time_since_last_release < self.config.double_click_ms / 1000:
            self.press_count += 1
            if self.press_count >= 2:
                # 双击事件
                await self._trigger_event(ButtonEvent.DOUBLE_CLICK)
                self.press_count = 0
        else:
            self.press_count = 1
        
        # 触发按下事件
        await self._trigger_event(ButtonEvent.PRESS)
        
        logger.debug(f"按钮按下: {self.config.name}")
    
    async def _handle_release(self):
        """处理按钮释放事件"""
        import time
        
        self.is_pressed = False
        release_time = time.time()
        self.last_release_time = release_time
        
        # 更新统计
        self.stats["releases"] += 1
        
        # 检查是否长按
        press_duration = release_time - self.last_press_time
        if press_duration >= self.config.long_press_ms / 1000:
            # 长按事件
            await self._trigger_event(ButtonEvent.LONG_PRESS)
        
        # 触发释放事件
        await self._trigger_event(ButtonEvent.RELEASE)
        
        logger.debug(f"按钮释放: {self.config.name} (时长: {press_duration:.3f}s)")
    
    async def _trigger_event(self, event: ButtonEvent):
        """触发事件"""
        if event in self.callbacks:
            for callback in self.callbacks[event]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(self.config.name, event)
                    else:
                        callback(self.config.name, event)
                except Exception as e:
                    logger.error(f"按钮回调执行失败: {e}")
    
    def simulate_press(self):
        """模拟按钮按下（用于测试）"""
        asyncio.create_task(self._handle_press())
    
    def simulate_release(self):
        """模拟按钮释放（用于测试）"""
        asyncio.create_task(self._handle_release())
    
    def get_state(self) -> Dict[str, Any]:
        """获取按钮状态"""
        return {
            "name": self.config.name,
            "pin": self.config.pin,
            "is_pressed": self.is_pressed,
            "is_physical": self.gpio is not None,
            "press_count": self.press_count,
            "last_press_time": self.last_press_time,
            "last_release_time": self.last_release_time,
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 添加配置信息
        stats["config"] = {
            "name": self.config.name,
            "pin": self.config.pin,
            "pull_up": self.config.pull_up,
            "debounce_ms": self.config.debounce_ms,
            "long_press_ms": self.config.long_press_ms,
            "double_click_ms": self.config.double_click_ms,
        }
        
        # 添加状态信息
        stats["current_state"] = self.get_state()
        stats["is_monitoring"] = self.is_monitoring
        
        return stats
    
    async def cleanup(self):
        """清理资源"""
        await self.stop_monitoring()
        
        # 清理GPIO
        if self.gpio:
            try:
                # 注意：不要在这里调用gpio.cleanup()，因为其他组件可能还在使用GPIO
                pass
            except:
                pass
        
        logger.info(f"按钮已清理: {self.config.name}")

class ButtonManager:
    """按钮管理器"""
    
    def __init__(self):
        """初始化按钮管理器"""
        self.buttons: Dict[str, Button] = {}
        
        # 默认按钮配置（树莓派）
        default_configs = []
        
        if settings.device_type == DeviceType.RPI:
            default_configs = [
                ButtonConfig(pin=5, name="button1", pull_up=True),
                ButtonConfig(pin=6, name="button2", pull_up=True),
                ButtonConfig(pin=13, name="button3", pull_up=True),
                ButtonConfig(pin=19, name="button4", pull_up=True),
            ]
        
        # 初始化按钮
        for config in default_configs:
            self.add_button(config)
    
    def add_button(self, config: ButtonConfig):
        """
        添加按钮
        
        Args:
            config: 按钮配置
        """
        button = Button(config)
        self.buttons[config.name] = button
        
        logger.info(f"添加按钮: {config.name} (GPIO{config.pin})")
    
    def remove_button(self, name: str):
        """
        移除按钮
        
        Args:
            name: 按钮名称
        """
        if name in self.buttons:
            asyncio.create_task(self.buttons[name].cleanup())
            del self.buttons[name]
            logger.info(f"移除按钮: {name}")
    
    def get_button(self, name: str) -> Optional[Button]:
        """
        获取按钮
        
        Args:
            name: 按钮名称
        
        Returns:
            按钮实例
        """
        return self.buttons.get(name)
    
    async def start_all(self):
        """启动所有按钮监控"""
        for button in self.buttons.values():
            await button.start_monitoring()
        
        logger.info("所有按钮监控已启动")
    
    async def stop_all(self):
        """停止所有按钮监控"""
        for button in self.buttons.values():
            await button.stop_monitoring()
        
        logger.info("所有按钮监控已停止")
    
    def register_callback(self, button_name: str, event: ButtonEvent, callback: Callable):
        """
        注册按钮回调
        
        Args:
            button_name: 按钮名称
            event: 按钮事件
            callback: 回调函数
        """
        if button_name in self.buttons:
            self.buttons[button_name].register_callback(event, callback)
    
    def get_all_buttons_info(self) -> List[Dict[str, Any]]:
        """获取所有按钮信息"""
        buttons_info = []
        
        for name, button in self.buttons.items():
            info = button.get_state()
            info["stats"] = button.get_statistics()
            buttons_info.append(info)
        
        return buttons_info
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取管理器统计信息"""
        total_stats = {
            "total_buttons": len(self.buttons),
            "total_presses": 0,
            "total_releases": 0,
            "total_long_presses": 0,
            "total_double_clicks": 0,
            "total_errors": 0,
        }
        
        # 聚合所有按钮的统计
        for button in self.buttons.values():
            stats = button.get_statistics()["stats"]
            
            total_stats["total_presses"] += stats.get("presses", 0)
            total_stats["total_releases"] += stats.get("releases", 0)
            total_stats["total_long_presses"] += stats.get("long_presses", 0)
            total_stats["total_double_clicks"] += stats.get("double_clicks", 0)
            total_stats["total_errors"] += stats.get("errors", 0)
        
        return total_stats
    
    async def cleanup(self):
        """清理所有按钮"""
        await self.stop_all()
        
        for button in self.buttons.values():
            await button.cleanup()
        
        self.buttons.clear()
        logger.info("按钮管理器已清理")