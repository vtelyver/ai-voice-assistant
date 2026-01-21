import os
from pathlib import Path
from typing import Dict, Any, Optional
import yaml
from pydantic import BaseSettings, Field
from enum import Enum

class DeviceType(Enum):
    PC = "pc"
    RPI = "rpi"
    JETSON = "jetson"
    UNKNOWN = "unknown"

class ModelType(Enum):
    LOCAL = "local"
    CLOUD = "cloud"
    HYBRID = "hybrid"

class Settings(BaseSettings):
    """全局配置设置"""
    
    # 设备配置
    device_type: DeviceType = Field(default=DeviceType.PC)
    device_id: str = Field(default="default_device")
    
    # 音频配置
    audio_sample_rate: int = 16000
    audio_channels: int = 1
    audio_chunk_size: int = 1024
    audio_input_device: Optional[int] = None
    audio_output_device: Optional[int] = None
    vad_threshold: float = 0.5
    vad_silence_duration: float = 1.0
    
    # 唤醒词配置
    wake_word_enabled: bool = True
    wake_word_sensitivity: float = 0.7
    wake_word_keywords: list = Field(default=["hey assistant", "智能助手"])
    
    # 语音识别配置
    asr_engine: str = "vosk"  # vosk, whisper, cloud
    asr_language: str = "zh-CN"
    asr_fallback_engine: str = "whisper"
    
    # 语音合成配置
    tts_engine: str = "piper"  # piper, cloud, system
    tts_language: str = "zh-CN"
    tts_speaker: str = "nannan"
    tts_speed: float = 1.0
    
    # AI模型配置
    model_type: ModelType = ModelType.HYBRID
    local_model_name: str = "Qwen/Qwen2.5-0.5B-Instruct"
    cloud_model_provider: str = "deepseek"  # deepseek, openai, anthropic
    cloud_model_name: str = "deepseek-chat"
    cloud_api_key: Optional[str] = None
    cloud_base_url: Optional[str] = None
    
    # 混合模型策略
    confidence_threshold: float = 0.7  # 低于此阈值使用大模型
    max_local_token: int = 512
    enable_cache: bool = True
    cache_ttl: int = 3600  # 缓存时间(秒)
    
    # 对话配置
    max_history: int = 10
    system_prompt: str = "你是一个有帮助的AI助手。请用中文回答。"
    timeout_seconds: int = 30
    
    # 网络配置
    enable_web_api: bool = False
    web_api_port: int = 8000
    enable_web_dashboard: bool = True
    
    # 日志配置
    log_level: str = "INFO"
    log_file: str = "logs/assistant.log"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
    
    @classmethod
    def load_from_yaml(cls, config_path: str) -> "Settings":
        """从YAML文件加载配置"""
        config_path = Path(config_path)
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            return cls(**config_data)
        return cls()
    
    def detect_device(self) -> DeviceType:
        """自动检测设备类型"""
        if os.path.exists("/proc/device-tree/model"):
            with open("/proc/device-tree/model", "r") as f:
                model = f.read().lower()
                if "raspberry pi" in model:
                    return DeviceType.RPI
                elif "jetson" in model:
                    return DeviceType.JETSON
        
        # 检测是否为PC
        import platform
        if platform.system() in ["Windows", "Darwin", "Linux"]:
            return DeviceType.PC
        
        return DeviceType.UNKNOWN
    
    def get_device_profile(self) -> Dict[str, Any]:
        """获取设备特定的配置"""
        profiles = {
            DeviceType.PC: {
                "audio_input_device": None,  # 自动选择
                "audio_output_device": None,
                "enable_hardware_led": False,
                "enable_performance_monitor": True,
                "max_concurrent_requests": 10,
            },
            DeviceType.RPI: {
                "audio_input_device": "seeed-4mic-voicecard",
                "audio_output_device": "seeed-4mic-voicecard",
                "enable_hardware_led": True,
                "enable_performance_monitor": False,
                "max_concurrent_requests": 2,
                "cpu_limit": 0.8,  # CPU使用限制
            },
            DeviceType.JETSON: {
                "audio_input_device": None,
                "audio_output_device": None,
                "enable_hardware_led": True,
                "enable_performance_monitor": True,
                "max_concurrent_requests": 5,
                "gpu_enabled": True,
            }
        }
        
        base = profiles.get(self.device_type, {})
        # 更新当前配置
        for key, value in base.items():
            if hasattr(self, key):
                setattr(self, key, value)
        
        return base

# 全局配置实例
settings = Settings()