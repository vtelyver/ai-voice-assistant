"""
设备配置文件
提供不同设备的优化配置
"""

import os
import platform
from typing import Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass

from .settings import DeviceType

@dataclass
class DeviceProfile:
    """设备配置档案"""
    name: str
    type: DeviceType
    audio_input: Optional[str]
    audio_output: Optional[str]
    cpu_cores: int
    memory_mb: int
    has_gpu: bool
    performance_factor: float
    optimizations: Dict[str, Any]

class DeviceProfiles:
    """设备配置管理器"""
    
    # 预定义设备配置
    PROFILES = {
        DeviceType.PC: DeviceProfile(
            name="个人电脑",
            type=DeviceType.PC,
            audio_input=None,  # 自动检测
            audio_output=None,
            cpu_cores=os.cpu_count() or 4,
            memory_mb=os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') // (1024**2) 
                if hasattr(os, 'sysconf') else 4096,
            has_gpu=True,
            performance_factor=1.0,
            optimizations={
                "max_concurrent_tasks": 10,
                "enable_parallel_processing": True,
                "use_gpu_for_models": True,
                "audio_buffer_size": 4096,
                "enable_advanced_features": True,
            }
        ),
        
        DeviceType.RPI: DeviceProfile(
            name="树莓派",
            type=DeviceType.RPI,
            audio_input="seeed-4mic-voicecard",
            audio_output="seeed-4mic-voicecard",
            cpu_cores=4,
            memory_mb=1024,
            has_gpu=False,
            performance_factor=0.3,
            optimizations={
                "max_concurrent_tasks": 2,
                "enable_parallel_processing": False,
                "use_gpu_for_models": False,
                "audio_buffer_size": 1024,
                "enable_advanced_features": False,
                "model_quantization": True,
                "disable_unused_services": True,
                "cpu_governor": "ondemand",
            }
        ),
        
        DeviceType.JETSON: DeviceProfile(
            name="NVIDIA Jetson",
            type=DeviceType.JETSON,
            audio_input=None,
            audio_output=None,
            cpu_cores=6,
            memory_mb=4096,
            has_gpu=True,
            performance_factor=0.8,
            optimizations={
                "max_concurrent_tasks": 5,
                "enable_parallel_processing": True,
                "use_gpu_for_models": True,
                "audio_buffer_size": 2048,
                "enable_advanced_features": True,
                "gpu_memory_fraction": 0.5,
            }
        ),
    }
    
    @classmethod
    def detect_device(cls) -> DeviceType:
        """自动检测设备类型"""
        system = platform.system().lower()
        
        # 检查树莓派
        if os.path.exists("/proc/device-tree/model"):
            try:
                with open("/proc/device-tree/model", "r") as f:
                    model = f.read().lower()
                    if "raspberry pi" in model:
                        return DeviceType.RPI
                    elif "jetson" in model:
                        return DeviceType.JETSON
            except:
                pass
        
        # 检查ARM架构（可能是树莓派变种）
        if platform.machine().lower() in ["arm", "arm64", "aarch64"]:
            # 进一步检查是否是树莓派
            if os.path.exists("/sys/firmware/devicetree/base/model"):
                try:
                    with open("/sys/firmware/devicetree/base/model", "r") as f:
                        if "raspberry" in f.read().lower():
                            return DeviceType.RPI
                except:
                    pass
        
        # 默认PC
        return DeviceType.PC
    
    @classmethod
    def get_profile(cls, device_type: DeviceType = None) -> DeviceProfile:
        """获取设备配置"""
        if device_type is None:
            device_type = cls.detect_device()
        
        profile = cls.PROFILES.get(device_type)
        if profile is None:
            # 返回默认PC配置
            profile = cls.PROFILES[DeviceType.PC]
        
        # 动态更新CPU核心数
        profile.cpu_cores = os.cpu_count() or profile.cpu_cores
        
        return profile
    
    @classmethod
    def get_optimized_settings(cls, device_type: DeviceType = None) -> Dict[str, Any]:
        """获取优化后的设置"""
        profile = cls.get_profile(device_type)
        
        base_settings = {
            "audio": {
                "sample_rate": 16000,
                "channels": 1,
                "input_device": profile.audio_input,
                "output_device": profile.audio_output,
                "chunk_size": profile.optimizations.get("audio_buffer_size", 1024),
            },
            "performance": {
                "max_concurrent_tasks": profile.optimizations.get("max_concurrent_tasks", 5),
                "enable_parallel_processing": profile.optimizations.get("enable_parallel_processing", True),
                "cpu_limit": 0.8 if profile.type == DeviceType.RPI else 1.0,
            },
            "models": {
                "use_gpu": profile.optimizations.get("use_gpu_for_models", False),
                "quantization": profile.optimizations.get("model_quantization", False),
                "max_batch_size": 1 if profile.type == DeviceType.RPI else 4,
            },
            "features": {
                "enable_advanced_tts": profile.optimizations.get("enable_advanced_features", True),
                "enable_noise_cancellation": profile.optimizations.get("enable_advanced_features", True),
                "enable_voice_identification": profile.type == DeviceType.PC,
            }
        }
        
        return base_settings

def get_device_profile(device_type: DeviceType = None) -> Dict[str, Any]:
    """获取设备配置（兼容函数）"""
    return DeviceProfiles.get_optimized_settings(device_type)