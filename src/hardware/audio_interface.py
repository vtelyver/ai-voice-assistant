"""
音频硬件接口
抽象音频硬件操作
"""

import asyncio
from typing import Optional, Dict, Any
from dataclasses import dataclass

from ..config.settings import settings, DeviceType
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class AudioDeviceInfo:
    """音频设备信息"""
    name: str
    index: int
    channels: int
    sample_rate: float
    is_input: bool
    is_output: bool

class AudioInterface:
    """音频硬件接口"""
    
    def __init__(self, sample_rate: int = 16000, channels: int = 1, 
                 chunk_size: int = 1024):
        """
        初始化音频接口
        
        Args:
            sample_rate: 采样率
            channels: 通道数
            chunk_size: 块大小
        """
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        
        # 设备信息
        self.input_device: Optional[int] = None
        self.output_device: Optional[int] = None
        
        # 根据设备类型设置默认设备
        self._setup_for_device()
        
        # 状态
        self.is_initialized = False
        
        # 统计信息
        self.stats = {
            "initializations": 0,
            "errors": 0,
            "last_error": None,
        }
    
    def _setup_for_device(self):
        """根据设备类型设置音频配置"""
        device_type = settings.device_type
        
        if device_type == DeviceType.RPI:
            # 树莓派通常使用特定音频设备
            self.input_device = "seeed-4mic-voicecard"
            self.output_device = "seeed-4mic-voicecard"
            self.sample_rate = 16000  # 树莓派上推荐使用16kHz
            self.chunk_size = 1024  # 较小的块大小以减少延迟
        else:
            # PC或其他设备使用默认设备
            self.input_device = settings.audio_input_device
            self.output_device = settings.audio_output_device
    
    async def initialize(self):
        """初始化音频硬件"""
        try:
            import sounddevice as sd
            
            # 测试音频系统
            devices = sd.query_devices()
            
            # 查找输入设备
            if self.input_device:
                if isinstance(self.input_device, str):
                    # 按名称查找设备
                    for i, device in enumerate(devices):
                        if self.input_device in device['name'] and device['max_input_channels'] > 0:
                            self.input_device = i
                            break
                    else:
                        logger.warning(f"未找到输入设备: {self.input_device}，使用默认设备")
                        self.input_device = sd.default.device[0]
            
            # 查找输出设备
            if self.output_device:
                if isinstance(self.output_device, str):
                    # 按名称查找设备
                    for i, device in enumerate(devices):
                        if self.output_device in device['name'] and device['max_output_channels'] > 0:
                            self.output_device = i
                            break
                    else:
                        logger.warning(f"未找到输出设备: {self.output_device}，使用默认设备")
                        self.output_device = sd.default.device[1]
            
            # 验证设备
            if self.input_device is not None:
                input_info = sd.query_devices(self.input_device, 'input')
                logger.info(f"输入设备: {input_info['name']} (通道: {input_info['max_input_channels']})")
            
            if self.output_device is not None:
                output_info = sd.query_devices(self.output_device, 'output')
                logger.info(f"输出设备: {output_info['name']} (通道: {output_info['max_output_channels']})")
            
            self.is_initialized = True
            self.stats["initializations"] += 1
            
            logger.info("音频硬件接口初始化成功")
            
        except Exception as e:
            self.is_initialized = False
            self.stats["errors"] += 1
            self.stats["last_error"] = str(e)
            
            logger.error(f"音频硬件接口初始化失败: {e}")
            raise
    
    async def test_input(self, duration: float = 1.0) -> bool:
        """
        测试音频输入
        
        Args:
            duration: 测试时长
        
        Returns:
            测试是否成功
        """
        try:
            import sounddevice as sd
            import numpy as np
            
            logger.info("测试音频输入...")
            
            # 录制测试音频
            test_audio = sd.rec(
                int(duration * self.sample_rate),
                samplerate=self.sample_rate,
                channels=self.channels,
                device=self.input_device,
                dtype='float32'
            )
            
            sd.wait()  # 等待录制完成
            
            # 检查音频数据
            audio_rms = np.sqrt(np.mean(test_audio ** 2))
            
            if audio_rms > 0.001:  # 有信号
                logger.info(f"音频输入测试成功 (RMS: {audio_rms:.4f})")
                return True
            else:
                logger.warning("音频输入测试失败：无信号")
                return False
                
        except Exception as e:
            logger.error(f"音频输入测试失败: {e}")
            return False
    
    async def test_output(self, frequency: float = 440.0, duration: float = 1.0) -> bool:
        """
        测试音频输出
        
        Args:
            frequency: 测试频率
            duration: 测试时长
        
        Returns:
            测试是否成功
        """
        try:
            import sounddevice as sd
            import numpy as np
            
            logger.info(f"测试音频输出: {frequency}Hz")
            
            # 生成测试音
            t = np.linspace(0, duration, int(self.sample_rate * duration), False)
            tone = np.sin(2 * np.pi * frequency * t) * 0.5
            
            # 播放测试音
            sd.play(
                tone,
                samplerate=self.sample_rate,
                device=self.output_device
            )
            
            sd.wait()  # 等待播放完成
            
            logger.info("音频输出测试成功")
            return True
            
        except Exception as e:
            logger.error(f"音频输出测试失败: {e}")
            return False
    
    def get_device_info(self) -> Dict[str, Any]:
        """获取设备信息"""
        try:
            import sounddevice as sd
            
            devices = sd.query_devices()
            input_devices = []
            output_devices = []
            
            for i, device in enumerate(devices):
                info = AudioDeviceInfo(
                    name=device['name'],
                    index=i,
                    channels=max(device['max_input_channels'], device['max_output_channels']),
                    sample_rate=device['default_samplerate'],
                    is_input=device['max_input_channels'] > 0,
                    is_output=device['max_output_channels'] > 0
                )
                
                if info.is_input:
                    input_devices.append(info.__dict__)
                if info.is_output:
                    output_devices.append(info.__dict__)
            
            return {
                "input_devices": input_devices,
                "output_devices": output_devices,
                "current_input": self.input_device,
                "current_output": self.output_device,
                "sample_rate": self.sample_rate,
                "channels": self.channels,
                "chunk_size": self.chunk_size,
            }
            
        except Exception as e:
            logger.error(f"获取设备信息失败: {e}")
            return {}
    
    def set_input_device(self, device: Any):
        """
        设置输入设备
        
        Args:
            device: 设备索引或名称
        """
        self.input_device = device
        logger.info(f"设置输入设备: {device}")
    
    def set_output_device(self, device: Any):
        """
        设置输出设备
        
        Args:
            device: 设备索引或名称
        """
        self.output_device = device
        logger.info(f"设置输出设备: {device}")
    
    def set_sample_rate(self, sample_rate: int):
        """设置采样率"""
        self.sample_rate = sample_rate
        logger.info(f"设置采样率: {sample_rate}Hz")
    
    async def calibrate_levels(self):
        """校准音频电平"""
        logger.info("开始音频电平校准...")
        
        try:
            import sounddevice as sd
            import numpy as np
            
            # 测试输入电平
            test_duration = 2.0
            test_audio = sd.rec(
                int(test_duration * self.sample_rate),
                samplerate=self.sample_rate,
                channels=self.channels,
                device=self.input_device,
                dtype='float32'
            )
            
            sd.wait()
            
            # 计算电平
            rms_level = np.sqrt(np.mean(test_audio ** 2))
            peak_level = np.max(np.abs(test_audio))
            
            logger.info(f"音频电平校准完成: RMS={rms_level:.4f}, Peak={peak_level:.4f}")
            
            return {
                "rms_level": float(rms_level),
                "peak_level": float(peak_level),
                "recommended_gain": min(0.5 / max(rms_level, 0.001), 10.0)
            }
            
        except Exception as e:
            logger.error(f"音频电平校准失败: {e}")
            return {"error": str(e)}
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 添加状态信息
        stats["is_initialized"] = self.is_initialized
        stats["sample_rate"] = self.sample_rate
        stats["channels"] = self.channels
        stats["chunk_size"] = self.chunk_size
        
        return stats
    
    async def cleanup(self):
        """清理资源"""
        self.is_initialized = False
        logger.info("音频硬件接口已清理")