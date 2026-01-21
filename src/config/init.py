"""
配置管理模块
处理设备检测、配置文件加载和设置管理
"""

from .settings import Settings, settings, DeviceType, ModelType
from .device_profiles import DeviceProfiles, get_device_profile

__all__ = [
    "Settings",
    "settings",
    "DeviceType",
    "ModelType",
    "DeviceProfiles",
    "get_device_profile",
]