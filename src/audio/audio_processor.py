"""
音频处理器
音频处理的综合管理
"""

import numpy as np
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict

from .effects import AudioEffects
from .vad import VoiceActivityDetector
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class AudioProcessingConfig:
    """音频处理配置"""
    sample_rate: int = 16000
    enable_noise_reduction: bool = True
    enable_audio_enhancement: bool = True
    enable_vad: bool = True
    vad_aggressiveness: int = 3
    noise_reduction_level: float = 0.01
    target_volume_level: float = 0.1

class AudioProcessor:
    """音频处理器"""
    
    def __init__(self, config: Optional[AudioProcessingConfig] = None):
        """
        初始化音频处理器
        
        Args:
            config: 音频处理配置
        """
        self.config = config or AudioProcessingConfig()
        
        # 初始化子组件
        self.effects = AudioEffects(sample_rate=self.config.sample_rate)
        self.vad = VoiceActivityDetector() if self.config.enable_vad else None
        
        # 状态信息
        self.background_noise_level = 0.01
        self.is_calibrated = False
        
        # 统计信息
        self.stats = {
            "total_processed": 0,
            "avg_processing_time": 0.0,
            "vad_detections": 0,
        }
    
    async def calibrate(self, background_noise: np.ndarray):
        """
        校准音频处理器
        
        Args:
            background_noise: 背景噪音样本
        """
        if len(background_noise) == 0:
            logger.warning("背景噪音样本为空")
            return
        
        # 计算背景噪音级别
        self.background_noise_level = np.mean(np.abs(background_noise.astype(np.float32)))
        
        # 校准VAD
        if self.vad:
            self.vad.calibrate(background_noise)
        
        self.is_calibrated = True
        logger.info(f"音频处理器校准完成，噪音级别: {self.background_noise_level:.4f}")
    
    def process(self, audio_data: np.ndarray, 
                processing_mode: str = "speech") -> np.ndarray:
        """
        处理音频数据
        
        Args:
            audio_data: 输入音频数据
            processing_mode: 处理模式（speech, music, raw）
        
        Returns:
            处理后的音频数据
        """
        if len(audio_data) == 0:
            return audio_data
        
        import time
        start_time = time.time()
        
        processed = audio_data.copy()
        
        try:
            # 根据模式应用不同的处理链
            if processing_mode == "speech":
                # 语音处理模式
                processed = self._process_speech(processed)
            elif processing_mode == "music":
                # 音乐处理模式
                processed = self._process_music(processed)
            elif processing_mode == "raw":
                # 原始模式，只进行基本处理
                processed = self._process_raw(processed)
            else:
                logger.warning(f"未知的处理模式: {processing_mode}，使用默认语音模式")
                processed = self._process_speech(processed)
            
            # 更新统计
            processing_time = time.time() - start_time
            self.stats["total_processed"] += len(processed)
            self.stats["avg_processing_time"] = (
                self.stats["avg_processing_time"] * 0.9 + processing_time * 0.1
            )
            
            logger.debug(f"音频处理完成: {len(processed)}样本, 耗时: {processing_time:.3f}秒")
            
            return processed
            
        except Exception as e:
            logger.error(f"音频处理失败: {e}")
            return audio_data
    
    def _process_speech(self, audio: np.ndarray) -> np.ndarray:
        """语音处理流水线"""
        processed = audio.copy()
        
        # 1. 降噪
        if self.config.enable_noise_reduction:
            noise_level = max(self.background_noise_level, self.config.noise_reduction_level)
            processed = self.effects.denoise(processed, noise_level)
        
        # 2. 语音增强
        if self.config.enable_audio_enhancement:
            processed = self.effects.enhance_speech(processed)
        
        # 3. 归一化
        processed = self.effects.normalize(processed, self.config.target_volume_level)
        
        return processed
    
    def _process_music(self, audio: np.ndarray) -> np.ndarray:
        """音乐处理流水线"""
        processed = audio.copy()
        
        # 1. 降噪
        if self.config.enable_noise_reduction:
            processed = self.effects.denoise(processed, self.config.noise_reduction_level * 0.5)
        
        # 2. 均衡器（简单的带通滤波）
        processed = self.effects.band_pass_filter(processed, 50.0, 15000.0)
        
        # 3. 压缩
        processed = self.effects.compress(processed, threshold=0.4, ratio=2.0)
        
        # 4. 归一化
        processed = self.effects.normalize(processed, self.config.target_volume_level)
        
        return processed
    
    def _process_raw(self, audio: np.ndarray) -> np.ndarray:
        """原始处理流水线（最小处理）"""
        processed = audio.copy()
        
        # 仅进行归一化防止削波
        processed = self.effects.normalize(processed, 0.8)
        
        return processed
    
    def detect_voice_activity(self, audio_data: np.ndarray) -> Dict[str, Any]:
        """
        检测语音活动
        
        Args:
            audio_data: 音频数据
        
        Returns:
            语音活动检测结果
        """
        if self.vad is None or len(audio_data) == 0:
            return {
                "has_speech": False,
                "confidence": 0.0,
                "segments": []
            }
        
        # 检测语音
        has_speech, confidence = self.vad.detect_voice_activity(audio_data)
        
        # 查找语音段
        segments = self.vad.find_speech_segments(audio_data) if has_speech else []
        
        # 更新统计
        if has_speech:
            self.stats["vad_detections"] += 1
        
        return {
            "has_speech": has_speech,
            "confidence": float(confidence),
            "segments": segments,
            "segment_count": len(segments)
        }
    
    def remove_silence(self, audio_data: np.ndarray) -> np.ndarray:
        """
        移除静音部分
        
        Args:
            audio_data: 音频数据
        
        Returns:
            移除静音后的音频数据
        """
        if self.vad is None or len(audio_data) == 0:
            return audio_data
        
        return self.vad.remove_silence(audio_data)
    
    def extract_features(self, audio_data: np.ndarray) -> Dict[str, Any]:
        """
        提取音频特征
        
        Args:
            audio_data: 音频数据
        
        Returns:
            音频特征字典
        """
        if len(audio_data) == 0:
            return {}
        
        try:
            import librosa
            
            # 转换为float32
            audio_float = audio_data.astype(np.float32)
            
            # 提取特征
            features = {}
            
            # 1. 基础统计
            features["duration"] = len(audio_float) / self.config.sample_rate
            features["max_amplitude"] = float(np.max(np.abs(audio_float)))
            features["mean_amplitude"] = float(np.mean(np.abs(audio_float)))
            features["rms"] = float(np.sqrt(np.mean(audio_float ** 2)))
            
            # 2. 频谱特征
            if len(audio_float) > 0:
                # 梅尔频率倒谱系数
                mfcc = librosa.feature.mfcc(
                    y=audio_float,
                    sr=self.config.sample_rate,
                    n_mfcc=13
                )
                features["mfcc_mean"] = np.mean(mfcc, axis=1).tolist()
                features["mfcc_std"] = np.std(mfcc, axis=1).tolist()
                
                # 频谱质心
                spectral_centroid = librosa.feature.spectral_centroid(
                    y=audio_float,
                    sr=self.config.sample_rate
                )
                features["spectral_centroid_mean"] = float(np.mean(spectral_centroid))
                
                # 频谱带宽
                spectral_bandwidth = librosa.feature.spectral_bandwidth(
                    y=audio_float,
                    sr=self.config.sample_rate
                )
                features["spectral_bandwidth_mean"] = float(np.mean(spectral_bandwidth))
            
            # 3. 过零率
            zero_crossing_rate = librosa.feature.zero_crossing_rate(audio_float)
            features["zero_crossing_rate"] = float(np.mean(zero_crossing_rate))
            
            return features
            
        except Exception as e:
            logger.error(f"提取音频特征失败: {e}")
            return {}
    
    def get_processing_config(self) -> Dict[str, Any]:
        """获取处理配置"""
        return asdict(self.config)
    
    def update_config(self, new_config: Dict[str, Any]):
        """更新配置"""
        for key, value in new_config.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        
        logger.info("音频处理器配置已更新")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 添加VAD统计
        if self.vad:
            stats["vad"] = self.vad.get_statistics()
        
        # 添加校准状态
        stats["is_calibrated"] = self.is_calibrated
        stats["background_noise_level"] = self.background_noise_level
        
        return stats
    
    def reset_statistics(self):
        """重置统计信息"""
        self.stats = {
            "total_processed": 0,
            "avg_processing_time": 0.0,
            "vad_detections": 0,
        }
        
        if self.vad:
            self.vad.reset()