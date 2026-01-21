"""
音频播放器
负责音频输出和播放
"""

import asyncio
import numpy as np
import sounddevice as sd
import soundfile as sf
from typing import Optional, Union
from pathlib import Path
import io

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

class AudioPlayer:
    """音频播放器"""
    
    def __init__(self, audio_interface: Any = None):
        """
        初始化音频播放器
        
        Args:
            audio_interface: 音频硬件接口（可选）
        """
        self.audio_interface = audio_interface
        self.stream: Optional[sd.OutputStream] = None
        self.is_playing = False
        
        # 音频配置
        self.sample_rate = settings.audio_sample_rate
        self.channels = settings.audio_channels
        self.dtype = "int16"
        self.output_device = settings.audio_output_device
        
        # 统计信息
        self.stats = {
            "total_played": 0,
            "playback_sessions": 0,
            "avg_duration": 0.0,
        }
    
    async def start(self):
        """启动音频播放"""
        if self.stream is not None and self.stream.active:
            logger.warning("音频输出流已在运行")
            return
        
        try:
            # 创建音频输出流
            self.stream = sd.OutputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype=self.dtype,
                device=self.output_device
            )
            
            self.stream.start()
            logger.info("音频播放器已启动")
            
        except Exception as e:
            logger.error(f"启动音频播放失败: {e}")
            raise
    
    async def stop(self):
        """停止音频播放"""
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
            logger.info("音频播放器已停止")
    
    async def play(self, audio_data: Union[np.ndarray, bytes]):
        """
        播放音频数据
        
        Args:
            audio_data: 音频数据（numpy数组或字节）
        """
        self.stats["playback_sessions"] += 1
        
        if isinstance(audio_data, bytes):
            # 将字节转换为numpy数组
            audio_data = np.frombuffer(audio_data, dtype=np.int16)
        
        if len(audio_data) == 0:
            logger.warning("音频数据为空")
            return
        
        await self.start()
        self.is_playing = True
        
        try:
            # 确保音频数据格式正确
            if audio_data.dtype != np.int16:
                audio_data = audio_data.astype(np.int16)
            
            # 确保正确的形状
            if len(audio_data.shape) == 1:
                audio_data = audio_data.reshape(-1, 1)
            
            # 播放音频
            start_time = asyncio.get_event_loop().time()
            self.stream.write(audio_data)
            actual_duration = len(audio_data) / self.sample_rate
            
            # 等待播放完成
            await asyncio.sleep(actual_duration + 0.1)  # 额外缓冲时间
            
            # 更新统计
            self.stats["total_played"] += len(audio_data)
            self.stats["avg_duration"] = (
                self.stats["avg_duration"] * 0.9 + actual_duration * 0.1
            )
            
            logger.debug(f"播放完成: {actual_duration:.2f}秒, {len(audio_data)}个样本")
            
        except Exception as e:
            logger.error(f"播放音频失败: {e}")
            raise
        
        finally:
            self.is_playing = False
            await self.stop()
    
    async def play_file(self, filepath: Union[str, Path]):
        """
        播放音频文件
        
        Args:
            filepath: 音频文件路径
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            logger.error(f"音频文件不存在: {filepath}")
            raise FileNotFoundError(f"音频文件不存在: {filepath}")
        
        try:
            # 读取音频文件
            data, fs = sf.read(filepath, dtype='float32')
            
            # 转换采样率（如果需要）
            if fs != self.sample_rate:
                logger.warning(f"采样率不匹配: {fs} -> {self.sample_rate}")
                # 这里可以添加重采样逻辑
            
            # 转换数据类型
            data = (data * 32767).astype(np.int16)
            
            # 播放音频
            await self.play(data)
            
        except Exception as e:
            logger.error(f"播放音频文件失败: {filepath} - {e}")
            raise
    
    async def play_async(self, audio_generator):
        """
        异步播放音频流
        
        Args:
            audio_generator: 音频生成器
        """
        await self.start()
        self.is_playing = True
        
        try:
            async for chunk in audio_generator:
                if self.stream and not self.stream.closed:
                    self.stream.write(chunk)
                else:
                    break
            
        finally:
            self.is_playing = False
            await self.stop()
    
    def get_available_devices(self) -> list:
        """获取可用的音频输出设备"""
        try:
            devices = sd.query_devices()
            output_devices = []
            
            for i, device in enumerate(devices):
                if device['max_output_channels'] > 0:
                    output_devices.append({
                        'index': i,
                        'name': device['name'],
                        'channels': device['max_output_channels'],
                        'sample_rate': device['default_samplerate']
                    })
            
            return output_devices
            
        except Exception as e:
            logger.error(f"获取音频设备失败: {e}")
            return []
    
    async def test_playback(self, frequency: float = 440.0, duration: float = 1.0):
        """
        测试音频播放
        
        Args:
            frequency: 测试频率（Hz）
            duration: 测试时长（秒）
        """
        logger.info(f"测试音频播放: {frequency}Hz, {duration}秒")
        
        # 生成测试音
        t = np.linspace(0, duration, int(self.sample_rate * duration), False)
        tone = np.sin(2 * np.pi * frequency * t) * 0.5
        
        # 转换为int16
        audio_data = (tone * 32767).astype(np.int16).reshape(-1, 1)
        
        try:
            await self.play(audio_data)
            logger.info("音频播放测试成功")
            return True
        except Exception as e:
            logger.error(f"音频播放测试失败: {e}")
            return False
    
    async def set_volume(self, volume: float):
        """
        设置播放音量
        
        Args:
            volume: 音量（0.0-1.0）
        """
        # 注意：sounddevice不直接支持音量控制
        # 这个函数是占位符，实际音量控制需要在播放前处理音频数据
        logger.info(f"设置音量: {volume}")
    
    async def cleanup(self):
        """清理资源"""
        await self.stop()
    
    def get_statistics(self) -> dict:
        """获取统计信息"""
        return self.stats.copy()