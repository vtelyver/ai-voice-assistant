"""
LED控制器
控制硬件LED状态指示
"""

import asyncio
from typing import Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass

from ..config.settings import settings, DeviceType
from ..utils.logger import get_logger

logger = get_logger(__name__)

class LEDState(Enum):
    """LED状态"""
    OFF = "off"
    ON = "on"
    BLINKING = "blinking"
    BREATHING = "breathing"
    PULSING = "pulsing"

@dataclass
class LEDConfig:
    """LED配置"""
    red_pin: int = 17
    green_pin: int = 27
    blue_pin: int = 22
    brightness: float = 0.5
    blink_interval: float = 0.5  # 闪烁间隔（秒）
    breathing_speed: float = 2.0  # 呼吸速度

class LEDController:
    """LED控制器"""
    
    def __init__(self, config: Optional[LEDConfig] = None):
        """
        初始化LED控制器
        
        Args:
            config: LED配置
        """
        self.config = config or LEDConfig()
        
        # 根据设备类型调整配置
        if settings.device_type == DeviceType.RPI:
            # 树莓派的默认GPIO引脚
            self.config.red_pin = 17
            self.config.green_pin = 27
            self.config.blue_pin = 22
        elif settings.device_type == DeviceType.PC:
            # PC上没有物理GPIO，使用虚拟LED
            self.config.red_pin = None
            self.config.green_pin = None
            self.config.blue_pin = None
        
        # GPIO库（仅树莓派需要）
        self.gpio = None
        self.pwm_leds = {}
        
        # 状态
        self.current_state = LEDState.OFF
        self.current_color = "off"
        self.animation_task: Optional[asyncio.Task] = None
        
        # 初始化GPIO
        self._init_gpio()
        
        # 统计信息
        self.stats = {
            "state_changes": 0,
            "animations_started": 0,
            "animations_stopped": 0,
            "errors": 0,
        }
    
    def _init_gpio(self):
        """初始化GPIO"""
        if settings.device_type != DeviceType.RPI:
            logger.info("非树莓派设备，使用虚拟LED")
            return
        
        try:
            import RPi.GPIO as GPIO
            
            self.gpio = GPIO
            self.gpio.setmode(GPIO.BCM)
            
            # 设置引脚模式
            for pin in [self.config.red_pin, self.config.green_pin, self.config.blue_pin]:
                if pin is not None:
                    self.gpio.setup(pin, GPIO.OUT)
                    self.gpio.output(pin, GPIO.LOW)
            
            logger.info("GPIO初始化成功")
            
        except ImportError:
            logger.warning("RPi.GPIO未安装，使用虚拟LED")
            self.gpio = None
        except Exception as e:
            logger.error(f"GPIO初始化失败: {e}")
            self.gpio = None
    
    async def set_state(self, state: LEDState, color: str = "white", 
                       intensity: float = 1.0):
        """
        设置LED状态
        
        Args:
            state: LED状态
            color: 颜色（red, green, blue, yellow, cyan, magenta, white）
            intensity: 强度（0.0-1.0）
        """
        self.stats["state_changes"] += 1
        
        # 停止当前动画
        await self._stop_animation()
        
        # 设置新状态
        self.current_state = state
        self.current_color = color
        
        if self.gpio:
            # 物理LED控制
            await self._set_physical_state(state, color, intensity)
        else:
            # 虚拟LED控制
            await self._set_virtual_state(state, color, intensity)
        
        logger.debug(f"LED状态设置: {state.value}, 颜色: {color}")
    
    async def _set_physical_state(self, state: LEDState, color: str, intensity: float):
        """设置物理LED状态"""
        try:
            # 解析颜色
            red_on, green_on, blue_on = self._parse_color(color)
            
            if state == LEDState.OFF:
                # 关闭所有LED
                self._set_leds(0, 0, 0)
                
            elif state == LEDState.ON:
                # 打开指定颜色的LED
                self._set_leds(
                    red_on * intensity,
                    green_on * intensity,
                    blue_on * intensity
                )
                
            elif state == LEDState.BLINKING:
                # 开始闪烁
                self.animation_task = asyncio.create_task(
                    self._blink_animation(color, intensity)
                )
                self.stats["animations_started"] += 1
                
            elif state == LEDState.BREATHING:
                # 开始呼吸效果
                self.animation_task = asyncio.create_task(
                    self._breathing_animation(color, intensity)
                )
                self.stats["animations_started"] += 1
                
            elif state == LEDState.PULSING:
                # 开始脉冲效果
                self.animation_task = asyncio.create_task(
                    self._pulse_animation(color, intensity)
                )
                self.stats["animations_started"] += 1
                
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"设置物理LED状态失败: {e}")
    
    async def _set_virtual_state(self, state: LEDState, color: str, intensity: float):
        """设置虚拟LED状态"""
        # 在日志中记录虚拟LED状态
        logger.info(f"虚拟LED: 状态={state.value}, 颜色={color}, 强度={intensity:.2f}")
    
    def _parse_color(self, color: str):
        """解析颜色字符串为RGB值"""
        color = color.lower()
        
        if color == "red":
            return 1, 0, 0
        elif color == "green":
            return 0, 1, 0
        elif color == "blue":
            return 0, 0, 1
        elif color == "yellow":
            return 1, 1, 0
        elif color == "cyan":
            return 0, 1, 1
        elif color == "magenta":
            return 1, 0, 1
        elif color == "white":
            return 1, 1, 1
        else:
            return 0, 0, 0  # 默认关闭
    
    def _set_leds(self, red: float, green: float, blue: float):
        """设置LED亮度"""
        if not self.gpio:
            return
        
        try:
            # 设置红色LED
            if self.config.red_pin is not None:
                if red > 0 and red < 1:
                    # 使用PWM
                    if "red" not in self.pwm_leds:
                        self.pwm_leds["red"] = self.gpio.PWM(self.config.red_pin, 100)
                        self.pwm_leds["red"].start(0)
                    self.pwm_leds["red"].ChangeDutyCycle(red * 100)
                else:
                    # 停止PWM并直接设置
                    if "red" in self.pwm_leds:
                        self.pwm_leds["red"].stop()
                        del self.pwm_leds["red"]
                    self.gpio.output(self.config.red_pin, GPIO.HIGH if red > 0 else GPIO.LOW)
            
            # 设置绿色LED
            if self.config.green_pin is not None:
                if green > 0 and green < 1:
                    if "green" not in self.pwm_leds:
                        self.pwm_leds["green"] = self.gpio.PWM(self.config.green_pin, 100)
                        self.pwm_leds["green"].start(0)
                    self.pwm_leds["green"].ChangeDutyCycle(green * 100)
                else:
                    if "green" in self.pwm_leds:
                        self.pwm_leds["green"].stop()
                        del self.pwm_leds["green"]
                    self.gpio.output(self.config.green_pin, GPIO.HIGH if green > 0 else GPIO.LOW)
            
            # 设置蓝色LED
            if self.config.blue_pin is not None:
                if blue > 0 and blue < 1:
                    if "blue" not in self.pwm_leds:
                        self.pwm_leds["blue"] = self.gpio.PWM(self.config.blue_pin, 100)
                        self.pwm_leds["blue"].start(0)
                    self.pwm_leds["blue"].ChangeDutyCycle(blue * 100)
                else:
                    if "blue" in self.pwm_leds:
                        self.pwm_leds["blue"].stop()
                        del self.pwm_leds["blue"]
                    self.gpio.output(self.config.blue_pin, GPIO.HIGH if blue > 0 else GPIO.LOW)
                    
        except Exception as e:
            logger.error(f"设置LED失败: {e}")
    
    async def _blink_animation(self, color: str, intensity: float):
        """闪烁动画"""
        try:
            red, green, blue = self._parse_color(color)
            
            while True:
                # 打开
                self._set_leds(red * intensity, green * intensity, blue * intensity)
                await asyncio.sleep(self.config.blink_interval)
                
                # 关闭
                self._set_leds(0, 0, 0)
                await asyncio.sleep(self.config.blink_interval)
                
        except asyncio.CancelledError:
            # 动画被取消
            self._set_leds(0, 0, 0)
            raise
    
    async def _breathing_animation(self, color: str, intensity: float):
        """呼吸动画"""
        try:
            import math
            
            red, green, blue = self._parse_color(color)
            
            while True:
                # 呼吸效果：正弦波变化
                for i in range(0, 101, 5):
                    brightness = (math.sin(i * math.pi / 100) + 1) / 2
                    self._set_leds(
                        red * intensity * brightness,
                        green * intensity * brightness,
                        blue * intensity * brightness
                    )
                    await asyncio.sleep(0.05 / self.config.breathing_speed)
                
        except asyncio.CancelledError:
            self._set_leds(0, 0, 0)
            raise
    
    async def _pulse_animation(self, color: str, intensity: float):
        """脉冲动画"""
        try:
            red, green, blue = self._parse_color(color)
            
            while True:
                # 快速脉冲
                for i in range(0, 101, 20):
                    brightness = i / 100
                    self._set_leds(
                        red * intensity * brightness,
                        green * intensity * brightness,
                        blue * intensity * brightness
                    )
                    await asyncio.sleep(0.02)
                
                # 保持一段时间
                await asyncio.sleep(0.1)
                
                # 快速淡出
                for i in range(100, -1, -20):
                    brightness = i / 100
                    self._set_leds(
                        red * intensity * brightness,
                        green * intensity * brightness,
                        blue * intensity * brightness
                    )
                    await asyncio.sleep(0.02)
                
                # 间隔
                await asyncio.sleep(0.5)
                
        except asyncio.CancelledError:
            self._set_leds(0, 0, 0)
            raise
    
    async def _stop_animation(self):
        """停止动画"""
        if self.animation_task and not self.animation_task.done():
            self.animation_task.cancel()
            try:
                await self.animation_task
            except asyncio.CancelledError:
                pass
            
            self.animation_task = None
            self.stats["animations_stopped"] += 1
    
    async def set_assistant_state(self, state: str):
        """
        设置助手状态对应的LED模式
        
        Args:
            state: 助手状态
        """
        state_led_map = {
            "idle": (LEDState.BREATHING, "green", 0.3),
            "listening": (LEDState.BLINKING, "blue", 0.8),
            "processing": (LEDState.BREATHING, "yellow", 0.6),
            "speaking": (LEDState.BREATHING, "cyan", 0.7),
            "error": (LEDState.BLINKING, "red", 1.0),
        }
        
        if state in state_led_map:
            led_state, color, intensity = state_led_map[state]
            await self.set_state(led_state, color, intensity)
        else:
            await self.set_state(LEDState.OFF)
    
    async def test_all_colors(self, duration: float = 1.0):
        """测试所有颜色"""
        colors = ["red", "green", "blue", "yellow", "cyan", "magenta", "white"]
        
        for color in colors:
            logger.info(f"测试颜色: {color}")
            await self.set_state(LEDState.ON, color, 0.5)
            await asyncio.sleep(duration)
        
        await self.set_state(LEDState.OFF)
        logger.info("颜色测试完成")
    
    async def test_all_animations(self, duration: float = 2.0):
        """测试所有动画"""
        animations = [
            (LEDState.BLINKING, "red"),
            (LEDState.BREATHING, "green"),
            (LEDState.PULSING, "blue"),
        ]
        
        for state, color in animations:
            logger.info(f"测试动画: {state.value} - {color}")
            await self.set_state(state, color, 0.7)
            await asyncio.sleep(duration)
        
        await self.set_state(LEDState.OFF)
        logger.info("动画测试完成")
    
    def get_current_state(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            "state": self.current_state.value,
            "color": self.current_color,
            "has_animation": self.animation_task is not None,
            "is_physical": self.gpio is not None,
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 添加配置信息
        stats["config"] = {
            "red_pin": self.config.red_pin,
            "green_pin": self.config.green_pin,
            "blue_pin": self.config.blue_pin,
            "brightness": self.config.brightness,
            "blink_interval": self.config.blink_interval,
            "breathing_speed": self.config.breathing_speed,
        }
        
        # 添加当前状态
        stats["current_state"] = self.get_current_state()
        
        return stats
    
    async def cleanup(self):
        """清理资源"""
        await self._stop_animation()
        await self.set_state(LEDState.OFF)
        
        # 清理PWM
        for pwm in self.pwm_leds.values():
            try:
                pwm.stop()
            except:
                pass
        
        self.pwm_leds.clear()
        
        # 清理GPIO
        if self.gpio:
            try:
                self.gpio.cleanup()
            except:
                pass
        
        logger.info("LED控制器已清理")