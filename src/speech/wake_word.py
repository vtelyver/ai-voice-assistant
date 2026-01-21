"""
唤醒词检测
检测特定的唤醒词
"""

import numpy as np
import asyncio
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import threading

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class WakeWordResult:
    """唤醒词检测结果"""
    keyword: str
    confidence: float
    timestamp: float
    audio_data: Optional[np.ndarray] = None

class WakeWordDetector:
    """唤醒词检测器"""
    
    def __init__(self, enabled: bool = True, sensitivity: float = 0.7, 
                 keywords: Optional[List[str]] = None):
        """
        初始化唤醒词检测器
        
        Args:
            enabled: 是否启用唤醒词检测
            sensitivity: 检测灵敏度
            keywords: 唤醒词列表
        """
        self.enabled = enabled
        self.sensitivity = sensitivity
        self.keywords = keywords or ["你好助手", "小爱同学", "hey assistant"]
        
        # 尝试加载Porcupine（离线唤醒词检测）
        self.porcupine = None
        self._init_porcupine()
        
        # 如果Porcupine不可用，使用简单的能量检测
        self.use_energy_detection = self.porcupine is None
        
        # 能量检测配置
        self.energy_threshold = 500
        self.energy_window_size = 10
        self.energy_history = []
        
        # 状态管理
        self.is_detecting = False
        self.last_detection_time = 0
        self.detection_cooldown = 2.0  # 检测冷却时间
        
        # 统计信息
        self.stats = {
            "total_detections": 0,
            "porcupine_detections": 0,
            "energy_detections": 0,
            "false_positives": 0,
        }
    
    def _init_porcupine(self):
        """初始化Porcupine唤醒词检测"""
        try:
            import pvporcupine
            
            # 尝试创建Porcupine实例
            self.porcupine = pvporcupine.create(
                keywords=self.keywords,
                sensitivities=[self.sensitivity] * len(self.keywords)
            )
            
            logger.info(f"Porcupine初始化成功，关键词: {self.keywords}")
            
        except ImportError:
            logger.warning("Porcupine未安装，使用能量检测")
            self.porcupine = None
        except Exception as e:
            logger.error(f"Porcupine初始化失败: {e}")
            self.porcupine = None
    
    async def detect_stream(self, audio_stream):
        """
        从音频流中检测唤醒词
        
        Args:
            audio_stream: 音频流生成器
        
        Returns:
            WakeWordResult or None
        """
        if not self.enabled:
            return None
        
        self.is_detecting = True
        
        try:
            async for audio_chunk in audio_stream:
                result = await self.detect(audio_chunk)
                if result:
                    return result
                
                # 检查是否应该停止检测
                if not self.is_detecting:
                    break
                    
        finally:
            self.is_detecting = False
        
        return None
    
    async def detect(self, audio_chunk: np.ndarray) -> Optional[WakeWordResult]:
        """
        检测音频块中的唤醒词
        
        Args:
            audio_chunk: 音频数据块
        
        Returns:
            唤醒词检测结果
        """
        if not self.enabled or len(audio_chunk) == 0:
            return None
        
        # 检查冷却时间
        import time
        current_time = time.time()
        if current_time - self.last_detection_time < self.detection_cooldown:
            return None
        
        # 使用Porcupine检测
        if self.porcupine and not self.use_energy_detection:
            result = await self._detect_with_porcupine(audio_chunk)
            if result:
                self.last_detection_time = current_time
                return result
        
        # 使用能量检测
        result = await self._detect_with_energy(audio_chunk)
        if result:
            self.last_detection_time = current_time
            return result
        
        return None
    
    async def _detect_with_porcupine(self, audio_chunk: np.ndarray) -> Optional[WakeWordResult]:
        """使用Porcupine检测唤醒词"""
        try:
            # 确保音频格式正确
            if len(audio_chunk) != self.porcupine.frame_length:
                # 调整音频长度
                if len(audio_chunk) > self.porcupine.frame_length:
                    audio_chunk = audio_chunk[:self.porcupine.frame_length]
                else:
                    padding = np.zeros(self.porcupine.frame_length - len(audio_chunk))
                    audio_chunk = np.concatenate([audio_chunk, padding])
            
            # 转换为int16
            if audio_chunk.dtype != np.int16:
                audio_chunk = audio_chunk.astype(np.int16)
            
            # 检测唤醒词
            keyword_index = self.porcupine.process(audio_chunk)
            
            if keyword_index >= 0:
                keyword = self.porcupine.keywords[keyword_index]
                confidence = self.sensitivity
                
                # 更新统计
                self.stats["total_detections"] += 1
                self.stats["porcupine_detections"] += 1
                
                logger.info(f"Porcupine检测到唤醒词: {keyword} (置信度: {confidence:.2f})")
                
                return WakeWordResult(
                    keyword=keyword,
                    confidence=confidence,
                    timestamp=time.time(),
                    audio_data=audio_chunk.copy()
                )
                
        except Exception as e:
            logger.error(f"Porcupine检测失败: {e}")
        
        return None
    
    async def _detect_with_energy(self, audio_chunk: np.ndarray) -> Optional[WakeWordResult]:
        """使用能量检测唤醒词"""
        try:
            # 计算能量
            energy = np.sum(audio_chunk.astype(np.float32) ** 2) / len(audio_chunk)
            
            # 更新能量历史
            self.energy_history.append(energy)
            if len(self.energy_history) > self.energy_window_size:
                self.energy_history.pop(0)
            
            # 计算平均能量
            if len(self.energy_history) >= self.energy_window_size:
                avg_energy = np.mean(self.energy_history)
                
                # 检测能量突变
                if energy > avg_energy * 3.0 and energy > self.energy_threshold:
                    # 更新统计
                    self.stats["total_detections"] += 1
                    self.stats["energy_detections"] += 1
                    
                    logger.info(f"能量检测到唤醒词 (能量: {energy:.1f}, 平均: {avg_energy:.1f})")
                    
                    return WakeWordResult(
                        keyword="voice_activity",
                        confidence=min(energy / (avg_energy * 10), 1.0),
                        timestamp=time.time(),
                        audio_data=audio_chunk.copy()
                    )
        
        except Exception as e:
            logger.error(f"能量检测失败: {e}")
        
        return None
    
    def calibrate(self, background_noise: np.ndarray):
        """
        根据背景噪音校准能量阈值
        
        Args:
            background_noise: 背景噪音样本
        """
        if len(background_noise) == 0:
            return
        
        # 计算背景噪音能量
        background_energy = np.sum(background_noise.astype(np.float32) ** 2) / len(background_noise)
        
        # 设置阈值（背景能量的倍数）
        self.energy_threshold = background_energy * 5.0
        
        logger.info(f"唤醒词检测器校准完成，背景能量: {background_energy:.1f}, 阈值: {self.energy_threshold:.1f}")
    
    def enable(self):
        """启用唤醒词检测"""
        self.enabled = True
        logger.info("唤醒词检测已启用")
    
    def disable(self):
        """禁用唤醒词检测"""
        self.enabled = False
        logger.info("唤醒词检测已禁用")
    
    def update_keywords(self, keywords: List[str]):
        """更新唤醒词列表"""
        self.keywords = keywords
        
        # 重新初始化Porcupine
        if self.porcupine:
            self._init_porcupine()
        
        logger.info(f"唤醒词已更新: {keywords}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算检测率
        if stats["total_detections"] > 0:
            stats["porcupine_ratio"] = stats["porcupine_detections"] / stats["total_detections"]
            stats["energy_ratio"] = stats["energy_detections"] / stats["total_detections"]
        else:
            stats["porcupine_ratio"] = 0.0
            stats["energy_ratio"] = 0.0
        
        # 添加配置信息
        stats["enabled"] = self.enabled
        stats["sensitivity"] = self.sensitivity
        stats["keywords"] = self.keywords
        stats["use_energy_detection"] = self.use_energy_detection
        
        return stats
    
    def cleanup(self):
        """清理资源"""
        if self.porcupine:
            self.porcupine.delete()
            self.porcupine = None
        
        self.is_detecting = False
        logger.info("唤醒词检测器已清理")