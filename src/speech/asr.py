"""
语音识别
将语音转换为文本
"""

import asyncio
import numpy as np
from typing import Optional, Dict, Any
from dataclasses import dataclass
import json

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class RecognitionResult:
    """语音识别结果"""
    text: str
    confidence: float
    language: str
    processing_time: float
    alternatives: list = None

class SpeechRecognizer:
    """语音识别器"""
    
    def __init__(self, engine: str = "vosk", language: str = "zh-CN"):
        """
        初始化语音识别器
        
        Args:
            engine: 识别引擎 (vosk, whisper, cloud)
            language: 语言代码
        """
        self.engine = engine.lower()
        self.language = language
        
        # 初始化引擎
        self.recognizer = None
        self._init_engine()
        
        # 统计信息
        self.stats = {
            "total_recognitions": 0,
            "successful_recognitions": 0,
            "failed_recognitions": 0,
            "avg_confidence": 0.0,
            "avg_processing_time": 0.0,
        }
    
    def _init_engine(self):
        """初始化识别引擎"""
        try:
            if self.engine == "vosk":
                self._init_vosk()
            elif self.engine == "whisper":
                self._init_whisper()
            elif self.engine == "cloud":
                self._init_cloud()
            else:
                logger.warning(f"未知的识别引擎: {self.engine}，使用Vosk")
                self._init_vosk()
                
        except Exception as e:
            logger.error(f"初始化识别引擎失败: {e}")
            self.engine = "fallback"  # 使用回退方案
    
    def _init_vosk(self):
        """初始化Vosk引擎"""
        try:
            import vosk
            
            # 加载模型
            model_path = f"models/vosk-model-small-{self.language}"
            self.recognizer = vosk.KaldiRecognizer(
                vosk.Model(model_path),
                16000  # Vosk固定采样率
            )
            
            logger.info(f"Vosk引擎初始化成功，语言: {self.language}")
            
        except ImportError:
            logger.warning("Vosk未安装，尝试其他引擎")
            self.engine = "whisper"
            self._init_whisper()
        except Exception as e:
            logger.error(f"Vosk初始化失败: {e}")
            self.engine = "whisper"
            self._init_whisper()
    
    def _init_whisper(self):
        """初始化Whisper引擎"""
        try:
            import whisper
            
            # 加载模型（根据性能选择）
            model_size = "tiny"  # tiny, base, small, medium, large
            self.recognizer = whisper.load_model(model_size)
            
            logger.info(f"Whisper引擎初始化成功，模型: {model_size}")
            
        except ImportError:
            logger.warning("Whisper未安装，使用云端引擎")
            self.engine = "cloud"
            self._init_cloud()
        except Exception as e:
            logger.error(f"Whisper初始化失败: {e}")
            self.engine = "cloud"
            self._init_cloud()
    
    def _init_cloud(self):
        """初始化云端引擎"""
        # 云端引擎需要API密钥，这里只是占位符
        logger.info("使用云端语音识别引擎")
        self.recognizer = None  # 实际使用时需要配置API
    
    async def transcribe(self, audio_data: np.ndarray) -> Optional[str]:
        """
        转录音频数据
        
        Args:
            audio_data: 音频数据
        
        Returns:
            转录的文本
        """
        self.stats["total_recognitions"] += 1
        
        if len(audio_data) == 0:
            logger.warning("音频数据为空")
            self.stats["failed_recognitions"] += 1
            return None
        
        import time
        start_time = time.time()
        
        try:
            result = await self._transcribe_audio(audio_data)
            
            processing_time = time.time() - start_time
            
            if result and result.text.strip():
                # 更新统计
                self.stats["successful_recognitions"] += 1
                self.stats["avg_confidence"] = (
                    self.stats["avg_confidence"] * 0.9 + result.confidence * 0.1
                )
                self.stats["avg_processing_time"] = (
                    self.stats["avg_processing_time"] * 0.9 + processing_time * 0.1
                )
                
                logger.info(
                    f"语音识别成功: '{result.text}' "
                    f"(置信度: {result.confidence:.2f}, 耗时: {processing_time:.2f}s)"
                )
                
                return result.text
            else:
                self.stats["failed_recognitions"] += 1
                logger.warning("语音识别返回空结果")
                return None
                
        except Exception as e:
            self.stats["failed_recognitions"] += 1
            logger.error(f"语音识别失败: {e}")
            return None
    
    async def _transcribe_audio(self, audio_data: np.ndarray) -> Optional[RecognitionResult]:
        """根据引擎转录音频"""
        if self.engine == "vosk":
            return await self._transcribe_with_vosk(audio_data)
        elif self.engine == "whisper":
            return await self._transcribe_with_whisper(audio_data)
        elif self.engine == "cloud":
            return await self._transcribe_with_cloud(audio_data)
        else:
            # 回退方案：简单的占位符
            return RecognitionResult(
                text="语音识别服务暂不可用",
                confidence=0.0,
                language=self.language,
                processing_time=0.0
            )
    
    async def _transcribe_with_vosk(self, audio_data: np.ndarray) -> Optional[RecognitionResult]:
        """使用Vosk转录"""
        try:
            # 确保音频格式正确
            if audio_data.dtype != np.int16:
                audio_data = audio_data.astype(np.int16)
            
            # 重置识别器状态
            self.recognizer.Reset()
            
            # 分块处理音频
            chunk_size = 4000
            for i in range(0, len(audio_data), chunk_size):
                chunk = audio_data[i:i + chunk_size]
                if len(chunk) < chunk_size:
                    # 填充最后一个块
                    padding = np.zeros(chunk_size - len(chunk), dtype=np.int16)
                    chunk = np.concatenate([chunk, padding])
                
                if self.recognizer.AcceptWaveform(chunk.tobytes()):
                    result = json.loads(self.recognizer.Result())
                    if "text" in result and result["text"]:
                        return RecognitionResult(
                            text=result["text"],
                            confidence=result.get("confidence", 0.5),
                            language=self.language,
                            processing_time=0.0
                        )
            
            # 获取最终结果
            final_result = json.loads(self.recognizer.FinalResult())
            if "text" in final_result and final_result["text"]:
                return RecognitionResult(
                    text=final_result["text"],
                    confidence=final_result.get("confidence", 0.5),
                    language=self.language,
                    processing_time=0.0
                )
        
        except Exception as e:
            logger.error(f"Vosk转录失败: {e}")
        
        return None
    
    async def _transcribe_with_whisper(self, audio_data: np.ndarray) -> Optional[RecognitionResult]:
        """使用Whisper转录"""
        try:
            # 确保音频格式正确
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32) / 32768.0
            
            # 转录音频
            result = self.recognizer.transcribe(
                audio_data,
                language=self.language if self.language != "zh-CN" else "zh",
                fp16=False  # 使用FP32确保兼容性
            )
            
            if result and "text" in result:
                text = result["text"].strip()
                confidence = 0.8  # Whisper不直接提供置信度
                
                return RecognitionResult(
                    text=text,
                    confidence=confidence,
                    language=self.language,
                    processing_time=0.0
                )
        
        except Exception as e:
            logger.error(f"Whisper转录失败: {e}")
        
        return None
    
    async def _transcribe_with_cloud(self, audio_data: np.ndarray) -> Optional[RecognitionResult]:
        """使用云端API转录"""
        # 这里需要实现具体的云端API调用
        # 例如：百度语音识别、阿里云语音识别、Google Speech-to-Text等
        
        logger.warning("云端语音识别未实现，使用回退方案")
        
        # 回退方案：返回占位符文本
        return RecognitionResult(
            text="云端语音识别服务未配置",
            confidence=0.0,
            language=self.language,
            processing_time=0.0
        )
    
    async def transcribe_stream(self, audio_stream):
        """
        流式转录音频
        
        Args:
            audio_stream: 音频流生成器
        
        Returns:
            转录文本生成器
        """
        buffer = []
        buffer_duration = 1.0  # 缓冲1秒音频
        buffer_samples = int(16000 * buffer_duration)
        
        async for chunk in audio_stream:
            buffer.append(chunk)
            
            # 检查缓冲区是否足够
            total_samples = sum(len(c) for c in buffer)
            if total_samples >= buffer_samples:
                # 合并缓冲区
                audio_data = np.concatenate(buffer, axis=0)
                
                # 转录
                text = await self.transcribe(audio_data)
                if text:
                    yield text
                
                # 清空缓冲区（保留最后0.5秒用于连续性）
                keep_samples = int(16000 * 0.5)
                if total_samples > keep_samples:
                    # 计算需要保留的样本
                    samples_to_keep = 0
                    for i in range(len(buffer) - 1, -1, -1):
                        samples_to_keep += len(buffer[i])
                        if samples_to_keep >= keep_samples:
                            buffer = buffer[i:]
                            break
    
    def set_language(self, language: str):
        """设置识别语言"""
        self.language = language
        
        # 重新初始化引擎
        self._init_engine()
        
        logger.info(f"语音识别语言已设置为: {language}")
    
    def set_engine(self, engine: str):
        """设置识别引擎"""
        self.engine = engine.lower()
        
        # 重新初始化引擎
        self._init_engine()
        
        logger.info(f"语音识别引擎已设置为: {engine}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算成功率
        if stats["total_recognitions"] > 0:
            stats["success_rate"] = stats["successful_recognitions"] / stats["total_recognitions"]
        else:
            stats["success_rate"] = 0
        
        # 添加引擎信息
        stats["engine"] = self.engine
        stats["language"] = self.language
        
        return stats
    
    def cleanup(self):
        """清理资源"""
        self.recognizer = None
        logger.info("语音识别器已清理")