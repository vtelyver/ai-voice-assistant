"""
语音活动检测
检测音频中的语音活动
"""

import numpy as np
from typing import Optional, Tuple
import webrtcvad
from dataclasses import dataclass

from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class VADConfig:
    """VAD配置"""
    sample_rate: int = 16000
    frame_duration_ms: int = 30  # 10, 20, or 30 ms
    aggressiveness: int = 3  # 0-3, 3最激进
    silence_duration_ms: int = 500  # 静音持续多长时间认为是语音结束
    speech_duration_ms: int = 250  # 语音持续多长时间认为是语音开始

class VoiceActivityDetector:
    """语音活动检测器"""
    
    def __init__(self, config: Optional[VADConfig] = None):
        """
        初始化VAD
        
        Args:
            config: VAD配置
        """
        self.config = config or VADConfig()
        
        # 初始化WebRTC VAD
        self.vad = webrtcvad.Vad(self.config.aggressiveness)
        
        # 计算帧大小
        self.frame_size = int(self.config.sample_rate * self.config.frame_duration_ms / 1000)
        
        # 状态跟踪
        self.speech_buffer = []
        self.silence_frames = 0
        self.speech_frames = 0
        self.is_speaking = False
        
        # 统计信息
        self.stats = {
            "total_frames": 0,
            "speech_frames": 0,
            "silence_frames": 0,
            "speech_ratio": 0.0,
        }
    
    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """
        检测音频块是否包含语音
        
        Args:
            audio_chunk: 音频数据块
        
        Returns:
            是否检测到语音
        """
        if len(audio_chunk) < self.frame_size:
            # 如果数据块太小，填充零
            padding = np.zeros(self.frame_size - len(audio_chunk), dtype=audio_chunk.dtype)
            audio_chunk = np.concatenate([audio_chunk, padding])
        
        # 转换为16位PCM
        if audio_chunk.dtype != np.int16:
            if audio_chunk.dtype == np.float32 or audio_chunk.dtype == np.float64:
                audio_chunk = (audio_chunk * 32767).astype(np.int16)
            else:
                audio_chunk = audio_chunk.astype(np.int16)
        
        # 检查是否为语音
        try:
            is_speech = self.vad.is_speech(audio_chunk.tobytes(), self.config.sample_rate)
            
            # 更新统计
            self.stats["total_frames"] += 1
            if is_speech:
                self.stats["speech_frames"] += 1
                self.speech_frames += 1
                self.silence_frames = 0
            else:
                self.stats["silence_frames"] += 1
                self.silence_frames += 1
                self.speech_frames = 0
            
            # 更新语音比率
            if self.stats["total_frames"] > 0:
                self.stats["speech_ratio"] = self.stats["speech_frames"] / self.stats["total_frames"]
            
            # 状态机：检测语音开始和结束
            if not self.is_speaking:
                # 检查是否开始说话
                speech_duration_frames = self.config.speech_duration_ms / self.config.frame_duration_ms
                if self.speech_frames >= speech_duration_frames:
                    self.is_speaking = True
                    logger.debug("检测到语音开始")
            else:
                # 检查是否停止说话
                silence_duration_frames = self.config.silence_duration_ms / self.config.frame_duration_ms
                if self.silence_frames >= silence_duration_frames:
                    self.is_speaking = False
                    logger.debug("检测到语音结束")
            
            return is_speech
            
        except Exception as e:
            logger.error(f"VAD检测失败: {e}")
            return False
    
    def detect_voice_activity(self, audio_data: np.ndarray) -> Tuple[bool, float]:
        """
        检测音频数据中的语音活动
        
        Args:
            audio_data: 完整的音频数据
        
        Returns:
            (是否检测到语音, 语音置信度)
        """
        if len(audio_data) == 0:
            return False, 0.0
        
        # 将音频数据分割成帧
        frames = []
        for i in range(0, len(audio_data), self.frame_size):
            frame = audio_data[i:i + self.frame_size]
            if len(frame) == self.frame_size:
                frames.append(frame)
        
        if not frames:
            return False, 0.0
        
        # 检测每帧
        speech_frames = 0
        for frame in frames:
            if self.is_speech(frame):
                speech_frames += 1
        
        # 计算语音比例
        speech_ratio = speech_frames / len(frames)
        
        # 如果语音比例超过阈值，认为是语音
        has_speech = speech_ratio > 0.3
        
        return has_speech, speech_ratio
    
    def find_speech_segments(self, audio_data: np.ndarray) -> list:
        """
        在音频数据中查找语音段
        
        Args:
            audio_data: 音频数据
        
        Returns:
            语音段列表 [(start_sample, end_sample), ...]
        """
        segments = []
        current_start = None
        
        # 将音频数据分割成帧
        for i in range(0, len(audio_data), self.frame_size):
            frame = audio_data[i:i + self.frame_size]
            if len(frame) < self.frame_size:
                break
            
            is_speech = self.is_speech(frame)
            
            if is_speech and current_start is None:
                # 语音开始
                current_start = i
            elif not is_speech and current_start is not None:
                # 语音结束
                segments.append((current_start, i))
                current_start = None
        
        # 处理最后一段
        if current_start is not None:
            segments.append((current_start, len(audio_data)))
        
        return segments
    
    def remove_silence(self, audio_data: np.ndarray, padding_ms: int = 100) -> np.ndarray:
        """
        移除音频中的静音部分
        
        Args:
            audio_data: 音频数据
            padding_ms: 在语音段前后保留的填充时间（毫秒）
        
        Returns:
            去除静音后的音频数据
        """
        segments = self.find_speech_segments(audio_data)
        
        if not segments:
            return np.array([])
        
        # 计算填充样本数
        padding_samples = int(self.config.sample_rate * padding_ms / 1000)
        
        # 合并相邻的段（考虑填充）
        merged_segments = []
        current_start, current_end = segments[0]
        
        for start, end in segments[1:]:
            if start - current_end <= padding_samples * 2:
                # 合并段
                current_end = end
            else:
                # 保存当前段并开始新段
                merged_segments.append((current_start, current_end))
                current_start, current_end = start, end
        
        # 添加最后一段
        merged_segments.append((current_start, current_end))
        
        # 应用填充
        padded_segments = []
        for start, end in merged_segments:
            padded_start = max(0, start - padding_samples)
            padded_end = min(len(audio_data), end + padding_samples)
            padded_segments.append((padded_start, padded_end))
        
        # 提取语音段
        speech_parts = []
        for start, end in padded_segments:
            speech_parts.append(audio_data[start:end])
        
        if speech_parts:
            return np.concatenate(speech_parts, axis=0)
        else:
            return np.array([])
    
    def reset(self):
        """重置检测器状态"""
        self.speech_buffer = []
        self.silence_frames = 0
        self.speech_frames = 0
        self.is_speaking = False
    
    def get_statistics(self) -> dict:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算实时语音活动状态
        stats["is_speaking"] = self.is_speaking
        stats["speech_frames_count"] = self.speech_frames
        stats["silence_frames_count"] = self.silence_frames
        
        return stats
    
    def calibrate(self, background_noise: np.ndarray) -> float:
        """
        根据背景噪音校准VAD
        
        Args:
            background_noise: 背景噪音样本
        
        Returns:
            校准后的阈值
        """
        if len(background_noise) == 0:
            logger.warning("背景噪音样本为空")
            return 0.01
        
        # 计算背景噪音的能量
        noise_energy = np.mean(np.abs(background_noise.astype(np.float32)))
        
        # 设置阈值（噪音能量的倍数）
        threshold = noise_energy * 3.0
        
        logger.info(f"VAD校准完成: 噪音能量={noise_energy:.4f}, 阈值={threshold:.4f}")
        
        return threshold