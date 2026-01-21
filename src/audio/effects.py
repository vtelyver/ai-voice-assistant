"""
音频效果处理
提供各种音频效果和增强功能
"""

import numpy as np
from typing import Optional, Tuple
import librosa

from ..utils.logger import get_logger

logger = get_logger(__name__)

class AudioEffects:
    """音频效果处理器"""
    
    def __init__(self, sample_rate: int = 16000):
        """
        初始化音频效果处理器
        
        Args:
            sample_rate: 采样率
        """
        self.sample_rate = sample_rate
    
    def normalize(self, audio: np.ndarray, target_level: float = 0.1) -> np.ndarray:
        """
        音频归一化
        
        Args:
            audio: 输入音频
            target_level: 目标音量级别
        
        Returns:
            归一化后的音频
        """
        if len(audio) == 0:
            return audio
        
        # 计算当前最大幅度
        max_amplitude = np.max(np.abs(audio))
        
        if max_amplitude == 0:
            return audio
        
        # 计算缩放因子
        scale_factor = target_level / max_amplitude
        
        # 应用归一化
        normalized = audio * scale_factor
        
        # 防止削波
        if np.max(np.abs(normalized)) > 1.0:
            normalized = normalized / np.max(np.abs(normalized)) * 0.99
        
        return normalized
    
    def denoise(self, audio: np.ndarray, noise_level: float = 0.01) -> np.ndarray:
        """
        降噪处理
        
        Args:
            audio: 输入音频
            noise_level: 噪音级别
        
        Returns:
            降噪后的音频
        """
        if len(audio) == 0:
            return audio
        
        # 简单的阈值降噪
        denoised = audio.copy()
        
        # 应用噪音门
        mask = np.abs(denoised) > noise_level
        denoised = denoised * mask
        
        return denoised
    
    def high_pass_filter(self, audio: np.ndarray, cutoff_freq: float = 80.0) -> np.ndarray:
        """
        高通滤波器
        
        Args:
            audio: 输入音频
            cutoff_freq: 截止频率
        
        Returns:
            滤波后的音频
        """
        if len(audio) == 0:
            return audio
        
        try:
            # 使用librosa进行高通滤波
            filtered = librosa.effects.preemphasis(
                audio.astype(np.float32),
                coef=0.97  # 预加重系数
            )
            
            return filtered
            
        except Exception as e:
            logger.error(f"高通滤波失败: {e}")
            return audio
    
    def low_pass_filter(self, audio: np.ndarray, cutoff_freq: float = 8000.0) -> np.ndarray:
        """
        低通滤波器
        
        Args:
            audio: 输入音频
            cutoff_freq: 截止频率
        
        Returns:
            滤波后的音频
        """
        if len(audio) == 0:
            return audio
        
        # 简单的移动平均滤波器
        window_size = int(self.sample_rate / cutoff_freq)
        if window_size < 3:
            window_size = 3
        
        # 应用移动平均
        filtered = np.convolve(audio, np.ones(window_size)/window_size, mode='same')
        
        return filtered
    
    def band_pass_filter(self, audio: np.ndarray, 
                        low_cutoff: float = 80.0, 
                        high_cutoff: float = 8000.0) -> np.ndarray:
        """
        带通滤波器
        
        Args:
            audio: 输入音频
            low_cutoff: 低截止频率
            high_cutoff: 高截止频率
        
        Returns:
            滤波后的音频
        """
        if len(audio) == 0:
            return audio
        
        # 先高通再低通
        audio_hp = self.high_pass_filter(audio, low_cutoff)
        audio_bp = self.low_pass_filter(audio_hp, high_cutoff)
        
        return audio_bp
    
    def compress(self, audio: np.ndarray, threshold: float = 0.5, 
                ratio: float = 4.0) -> np.ndarray:
        """
        音频压缩
        
        Args:
            audio: 输入音频
            threshold: 压缩阈值
            ratio: 压缩比
        
        Returns:
            压缩后的音频
        """
        if len(audio) == 0:
            return audio
        
        compressed = audio.copy()
        
        # 应用压缩
        above_threshold = np.abs(compressed) > threshold
        compressed[above_threshold] = (
            threshold + (compressed[above_threshold] - threshold) / ratio
        ) * np.sign(compressed[above_threshold])
        
        return compressed
    
    def add_reverb(self, audio: np.ndarray, decay: float = 0.5, 
                  delay_samples: int = 1000) -> np.ndarray:
        """
        添加混响效果
        
        Args:
            audio: 输入音频
            decay: 衰减系数
            delay_samples: 延迟样本数
        
        Returns:
            添加混响后的音频
        """
        if len(audio) == 0:
            return audio
        
        # 创建延迟线
        reverbed = audio.copy()
        
        # 添加多个延迟回声
        for i in range(1, 4):
            delay = delay_samples * i
            if delay < len(audio):
                decay_factor = decay ** i
                reverbed[delay:] += audio[:-delay] * decay_factor
        
        # 归一化防止削波
        if np.max(np.abs(reverbed)) > 1.0:
            reverbed = reverbed / np.max(np.abs(reverbed)) * 0.99
        
        return reverbed
    
    def time_stretch(self, audio: np.ndarray, rate: float = 1.0) -> np.ndarray:
        """
        时间拉伸
        
        Args:
            audio: 输入音频
            rate: 拉伸比率（>1加速，<1减速）
        
        Returns:
            时间拉伸后的音频
        """
        if len(audio) == 0 or rate == 1.0:
            return audio
        
        try:
            # 使用librosa进行时间拉伸
            stretched = librosa.effects.time_stretch(
                y=audio.astype(np.float32),
                rate=rate
            )
            
            return stretched
            
        except Exception as e:
            logger.error(f"时间拉伸失败: {e}")
            return audio
    
    def pitch_shift(self, audio: np.ndarray, n_steps: float = 0.0) -> np.ndarray:
        """
        音高变换
        
        Args:
            audio: 输入音频
            n_steps: 音高变化（半音数）
        
        Returns:
            音高变换后的音频
        """
        if len(audio) == 0 or n_steps == 0.0:
            return audio
        
        try:
            # 使用librosa进行音高变换
            shifted = librosa.effects.pitch_shift(
                y=audio.astype(np.float32),
                sr=self.sample_rate,
                n_steps=n_steps
            )
            
            return shifted
            
        except Exception as e:
            logger.error(f"音高变换失败: {e}")
            return audio
    
    def enhance_speech(self, audio: np.ndarray) -> np.ndarray:
        """
        语音增强
        
        Args:
            audio: 输入音频
        
        Returns:
            增强后的音频
        """
        if len(audio) == 0:
            return audio
        
        enhanced = audio.copy()
        
        # 1. 归一化
        enhanced = self.normalize(enhanced)
        
        # 2. 降噪
        enhanced = self.denoise(enhanced)
        
        # 3. 带通滤波（保留语音频段）
        enhanced = self.band_pass_filter(enhanced, 80.0, 8000.0)
        
        # 4. 压缩
        enhanced = self.compress(enhanced, threshold=0.3, ratio=3.0)
        
        # 5. 再次归一化
        enhanced = self.normalize(enhanced)
        
        return enhanced
    
    def apply_effects_chain(self, audio: np.ndarray, 
                           effects_chain: list) -> np.ndarray:
        """
        应用效果链
        
        Args:
            audio: 输入音频
            effects_chain: 效果链配置
        
        Returns:
            处理后的音频
        """
        processed = audio.copy()
        
        for effect_config in effects_chain:
            effect_name = effect_config.get("name")
            params = effect_config.get("params", {})
            
            if effect_name == "normalize":
                processed = self.normalize(processed, **params)
            elif effect_name == "denoise":
                processed = self.denoise(processed, **params)
            elif effect_name == "high_pass":
                processed = self.high_pass_filter(processed, **params)
            elif effect_name == "low_pass":
                processed = self.low_pass_filter(processed, **params)
            elif effect_name == "band_pass":
                processed = self.band_pass_filter(processed, **params)
            elif effect_name == "compress":
                processed = self.compress(processed, **params)
            elif effect_name == "enhance_speech":
                processed = self.enhance_speech(processed)
            elif effect_name == "reverb":
                processed = self.add_reverb(processed, **params)
            elif effect_name == "time_stretch":
                processed = self.time_stretch(processed, **params)
            elif effect_name == "pitch_shift":
                processed = self.pitch_shift(processed, **params)
        
        return processed