"""
AI语音助手 - 混合模型语音对话系统
支持本地小模型与云端大模型的智能切换
"""

__version__ = "1.0.0"
__author__ = "AI Assistant Team"
__description__ = "基于混合模型的智能语音助手，支持PC开发和树莓派部署"

from .main import main, run_assistant
from .config.settings import Settings, settings
from .core.assistant import VoiceAssistant

__all__ = [
    "main",
    "run_assistant",
    "Settings",
    "settings",
    "VoiceAssistant",
]