"""
语音处理模块
提供语音识别、合成、唤醒词检测功能
"""

from .wake_word import WakeWordDetector
from .asr import SpeechRecognizer
from .tts import SpeechSynthesizer
from .stt_engine import STTEngine

__all__ = [
    "WakeWordDetector",
    "SpeechRecognizer",
    "SpeechSynthesizer",
    "STTEngine",
]