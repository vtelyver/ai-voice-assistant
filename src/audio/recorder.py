"""
音频录制器
负责音频输入和录制
"""

import asyncio
import numpy as np
import sounddevice as sd
import soundfile as sf
from typing import Optional, Callable, Any
from dataclasses import dataclass
from queue import Queue
import threading

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class AudioConfig:
    """音频配置"""
    sample_rate: int = 16000
    channels: int = 1
    dtype: str = "int16"
    chunk_size: int = 1024
    input_device: Optional[int] = None

class AudioRecorder:
    """音频录制器"""
    
    def __init__(self, audio_interface: Any = None, config: Optional[AudioConfig] = None):
        """
        初始化音频录制器
        
        Args:
            audio_interface: 音频硬件接口（可选）
            config: 音频配置
        """
        self.config = config or AudioConfig(
            sample_rate=settings.audio_sample_rate,
            channels=settings.audio_channels,
            dtype="int16",
            chunk_size=settings.audio_chunk_size,
            input_device=settings.audio_input_device
        )
        
        self.audio_interface = audio_interface
        self.stream: Optional[sd.InputStream] = None
        self.is_recording = False
        self.audio_queue = Queue()
        self.callback_lock = threading.Lock()
        
        # 音频数据缓存
        self.audio_buffer = []
        self.max_buffer_size = 10 * self.config.sample_rate  # 10秒音频
        
        # 统计信息
        self.stats = {
            "total_recorded": 0,
            "recording_sessions": 0,
            "avg_duration": 0.0,
        }
    
    def _audio_callback(self, indata: np.ndarray, frames: int, time: Any, status: Any):
        """音频输入回调函数"""
        if status:
            logger.warning(f"音频输入状态: {status}")
        
        if self.is_recording:
            with self.callback_lock:
                self.audio_queue.put(indata.copy())
    
    async def start(self):
        """启动音频录制"""
        if self.stream is not None and self.stream.active:
            logger.warning("音频流已在运行")
            return
        
        try:
            # 创建音频输入流
            self.stream = sd.InputStream(
                samplerate=self.config.sample_rate,
                channels=self.config.channels,
                dtype=self.config.dtype,
                device=self.config.input_device,
                callback=self._audio_callback,
                blocksize=self.config.chunk_size
            )
            
            self.stream.start()
            logger.info("音频录制器已启动")
            
        except Exception as e:
            logger.error(f"启动音频录制失败: {e}")
            raise
    
    async def stop(self):
        """停止音频录制"""
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
            logger.info("音频录制器已停止")
    
    async def record(self, duration: float = 5.0) -> np.ndarray:
        """
        录制指定时长的音频
        
        Args:
            duration: 录制时长（秒）
        
        Returns:
            录制的音频数据
        """
        self.stats["recording_sessions"] += 1
        
        await self.start()
        self.is_recording = True
        
        try:
            # 计算需要录制的帧数
            total_frames = int(duration * self.config.sample_rate)
            frames_collected = 0
            audio_data = []
            
            start_time = asyncio.get_event_loop().time()
            
            while frames_collected < total_frames:
                try:
                    # 从队列获取音频数据
                    chunk = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: self.audio_queue.get(timeout=1.0)
                    )
                    
                    audio_data.append(chunk)
                    frames_collected += len(chunk)
                    
                except Exception as e:
                    logger.warning(f"获取音频数据超时: {e}")
                    break
            
            if audio_data:
                # 合并所有音频块
                result = np.concatenate(audio_data, axis=0)
                
                # 更新统计
                actual_duration = len(result) / self.config.sample_rate
                self.stats["total_recorded"] += len(result)
                self.stats["avg_duration"] = (
                    self.stats["avg_duration"] * 0.9 + actual_duration * 0.1
                )
                
                logger.info(f"录制完成: {actual_duration:.2f}秒, {len(result)}个样本")
                return result
            else:
                return np.array([])
                
        finally:
            self.is_recording = False
            await self.stop()
    
    async def record_with_vad(self, vad: Any, max_duration: float = 10.0, 
                             silence_timeout: float = 2.0) -> np.ndarray:
        """
        使用语音活动检测录制音频
        
        Args:
            vad: 语音活动检测器
            max_duration: 最大录制时长
            silence_timeout: 静音超时时间
        
        Returns:
            录制的音频数据
        """
        self.stats["recording_sessions"] += 1
        
        await self.start()
        self.is_recording = True
        
        try:
            audio_chunks = []
            voice_detected = False
            silence_frames = 0
            total_frames = 0
            max_frames = int(max_duration * self.config.sample_rate)
            silence_threshold = int(silence_timeout * self.config.sample_rate / self.config.chunk_size)
            
            start_time = asyncio.get_event_loop().time()
            
            while total_frames < max_frames:
                try:
                    # 获取音频数据
                    chunk = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: self.audio_queue.get(timeout=0.1)
                    )
                    
                    # 检查语音活动
                    if vad.is_speech(chunk):
                        voice_detected = True
                        silence_frames = 0
                    else:
                        if voice_detected:
                            silence_frames += 1
                    
                    audio_chunks.append(chunk)
                    total_frames += len(chunk)
                    
                    # 如果已经检测到语音并且静音超时，停止录制
                    if voice_detected and silence_frames > silence_threshold:
                        logger.info("检测到静音，停止录音")
                        break
                    
                except Exception:
                    # 队列超时，继续检查
                    if voice_detected:
                        silence_frames += 1
                        if silence_frames > silence_threshold * 2:
                            break
                    continue
            
            if audio_chunks:
                # 合并音频
                audio_data = np.concatenate(audio_chunks, axis=0)
                
                # 更新统计
                actual_duration = len(audio_data) / self.config.sample_rate
                self.stats["total_recorded"] += len(audio_data)
                
                logger.info(f"VAD录制完成: {actual_duration:.2f}秒, 检测到语音: {voice_detected}")
                return audio_data
            else:
                return np.array([])
                
        finally:
            self.is_recording = False
            await self.stop()
    
    def create_stream(self):
        """创建音频流生成器"""
        async def audio_generator():
            self.is_recording = True
            try:
                while self.is_recording:
                    try:
                        chunk = await asyncio.get_event_loop().run_in_executor(
                            None,
                            lambda: self.audio_queue.get(timeout=0.1)
                        )
                        yield chunk
                    except Exception:
                        continue
            finally:
                self.is_recording = False
        
        return audio_generator()
    
    def get_available_devices(self) -> list:
        """获取可用的音频输入设备"""
        try:
            devices = sd.query_devices()
            input_devices = []
            
            for i, device in enumerate(devices):
                if device['max_input_channels'] > 0:
                    input_devices.append({
                        'index': i,
                        'name': device['name'],
                        'channels': device['max_input_channels'],
                        'sample_rate': device['default_samplerate']
                    })
            
            return input_devices
            
        except Exception as e:
            logger.error(f"获取音频设备失败: {e}")
            return []
    
    async def calibrate(self, duration: float = 3.0) -> float:
        """
        校准音频输入，获取环境噪音级别
        
        Args:
            duration: 校准时长
        
        Returns:
            噪音级别
        """
        logger.info("开始音频校准...")
        
        await self.start()
        self.is_recording = True
        
        try:
            # 收集环境噪音样本
            noise_samples = []
            start_time = asyncio.get_event_loop().time()
            
            while (asyncio.get_event_loop().time() - start_time) < duration:
                try:
                    chunk = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: self.audio_queue.get(timeout=0.1)
                    )
                    noise_samples.append(chunk)
                except Exception:
                    continue
            
            if noise_samples:
                noise_data = np.concatenate(noise_samples, axis=0)
                noise_level = np.sqrt(np.mean(noise_data.astype(np.float32) ** 2))
                
                logger.info(f"音频校准完成，噪音级别: {noise_level:.4f}")
                return float(noise_level)
            else:
                logger.warning("无法获取噪音样本")
                return 0.01  # 默认值
                
        finally:
            self.is_recording = False
            await self.stop()
    
    async def cleanup(self):
        """清理资源"""
        await self.stop()
        
        # 清空队列
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except:
                break
    
    def get_statistics(self) -> dict:
        """获取统计信息"""
        return self.stats.copy()