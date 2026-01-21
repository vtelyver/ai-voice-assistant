"""
语音合成
将文本转换为语音
"""

import asyncio
import numpy as np
from typing import Optional, Dict, Any, Union
from pathlib import Path
import io

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

class SpeechSynthesizer:
    """语音合成器"""
    
    def __init__(self, engine: str = "piper", language: str = "zh-CN", 
                 speaker: str = "nannan", speed: float = 1.0):
        """
        初始化语音合成器
        
        Args:
            engine: 合成引擎 (piper, system, cloud)
            language: 语言代码
            speaker: 说话人/语音
            speed: 语速
        """
        self.engine = engine.lower()
        self.language = language
        self.speaker = speaker
        self.speed = speed
        
        # 初始化引擎
        self.synthesizer = None
        self._init_engine()
        
        # 统计信息
        self.stats = {
            "total_synthesized": 0,
            "total_characters": 0,
            "successful_synthesis": 0,
            "failed_synthesis": 0,
            "avg_processing_time": 0.0,
        }
    
    def _init_engine(self):
        """初始化合成引擎"""
        try:
            if self.engine == "piper":
                self._init_piper()
            elif self.engine == "system":
                self._init_system_tts()
            elif self.engine == "cloud":
                self._init_cloud_tts()
            else:
                logger.warning(f"未知的合成引擎: {self.engine}，使用Piper")
                self._init_piper()
                
        except Exception as e:
            logger.error(f"初始化合成引擎失败: {e}")
            self.engine = "fallback"  # 使用回退方案
    
    def _init_piper(self):
        """初始化Piper TTS"""
        try:
            # 尝试导入Piper
            # 注意：Piper需要单独安装和配置
            self.synthesizer = None  # 实际使用时需要配置
            
            logger.info("Piper TTS引擎初始化")
            
            # 检查模型文件
            model_path = Path(f"models/piper/{self.language}/{self.speaker}.onnx")
            if model_path.exists():
                logger.info(f"找到Piper模型: {model_path}")
            else:
                logger.warning(f"Piper模型不存在: {model_path}")
                
        except Exception as e:
            logger.error(f"Piper初始化失败: {e}")
            self.engine = "system"
            self._init_system_tts()
    
    def _init_system_tts(self):
        """初始化系统TTS"""
        try:
            # 尝试导入pyttsx3（跨平台系统TTS）
            import pyttsx3
            
            self.synthesizer = pyttsx3.init()
            
            # 设置属性
            self.synthesizer.setProperty('rate', 150)  # 语速
            self.synthesizer.setProperty('volume', 0.9)  # 音量
            
            # 尝试设置中文语音
            voices = self.synthesizer.getProperty('voices')
            for voice in voices:
                if 'chinese' in voice.name.lower() or 'zh' in voice.id.lower():
                    self.synthesizer.setProperty('voice', voice.id)
                    logger.info(f"找到中文语音: {voice.name}")
                    break
            
            logger.info("系统TTS引擎初始化成功")
            
        except ImportError:
            logger.warning("pyttsx3未安装，使用云端TTS")
            self.engine = "cloud"
            self._init_cloud_tts()
        except Exception as e:
            logger.error(f"系统TTS初始化失败: {e}")
            self.engine = "cloud"
            self._init_cloud_tts()
    
    def _init_cloud_tts(self):
        """初始化云端TTS"""
        # 云端TTS需要API密钥，这里只是占位符
        logger.info("使用云端TTS引擎")
        self.synthesizer = None  # 实际使用时需要配置API
    
    async def synthesize(self, text: str) -> np.ndarray:
        """
        合成语音
        
        Args:
            text: 要合成的文本
        
        Returns:
            合成的音频数据
        """
        self.stats["total_synthesized"] += 1
        self.stats["total_characters"] += len(text)
        
        if not text or not text.strip():
            logger.warning("合成文本为空")
            self.stats["failed_synthesis"] += 1
            return np.array([])
        
        import time
        start_time = time.time()
        
        try:
            audio_data = await self._synthesize_text(text)
            
            processing_time = time.time() - start_time
            
            if audio_data is not None and len(audio_data) > 0:
                # 更新统计
                self.stats["successful_synthesis"] += 1
                self.stats["avg_processing_time"] = (
                    self.stats["avg_processing_time"] * 0.9 + processing_time * 0.1
                )
                
                logger.info(
                    f"语音合成成功: {len(text)}字符 -> {len(audio_data)}样本 "
                    f"(耗时: {processing_time:.2f}s)"
                )
                
                return audio_data
            else:
                self.stats["failed_synthesis"] += 1
                logger.warning("语音合成返回空结果")
                return np.array([])
                
        except Exception as e:
            self.stats["failed_synthesis"] += 1
            logger.error(f"语音合成失败: {e}")
            return np.array([])
    
    async def _synthesize_text(self, text: str) -> Optional[np.ndarray]:
        """根据引擎合成语音"""
        if self.engine == "piper":
            return await self._synthesize_with_piper(text)
        elif self.engine == "system":
            return await self._synthesize_with_system(text)
        elif self.engine == "cloud":
            return await self._synthesize_with_cloud(text)
        else:
            # 回退方案：生成简单的蜂鸣声
            return self._generate_fallback_audio(text)
    
    async def _synthesize_with_piper(self, text: str) -> Optional[np.ndarray]:
        """使用Piper合成"""
        try:
            # 这里需要实际的Piper调用
            # 示例代码：
            # import subprocess
            # process = subprocess.Popen(
            #     ['piper', '--model', 'model.onnx', '--output-raw'],
            #     stdin=subprocess.PIPE,
            #     stdout=subprocess.PIPE,
            #     stderr=subprocess.PIPE
            # )
            # stdout, stderr = process.communicate(input=text.encode())
            # audio_data = np.frombuffer(stdout, dtype=np.int16)
            
            logger.warning("Piper TTS未完全实现，使用回退方案")
            return self._generate_fallback_audio(text)
            
        except Exception as e:
            logger.error(f"Piper合成失败: {e}")
            return None
    
    async def _synthesize_with_system(self, text: str) -> Optional[np.ndarray]:
        """使用系统TTS合成"""
        try:
            import pyttsx3
            import tempfile
            import soundfile as sf
            
            # 创建临时文件
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_file:
                temp_path = tmp_file.name
            
            # 保存语音到文件
            self.synthesizer.save_to_file(text, temp_path)
            self.synthesizer.runAndWait()
            
            # 读取音频文件
            data, sample_rate = sf.read(temp_path, dtype='float32')
            
            # 转换为int16
            audio_data = (data * 32767).astype(np.int16)
            
            # 删除临时文件
            Path(temp_path).unlink()
            
            return audio_data
            
        except Exception as e:
            logger.error(f"系统TTS合成失败: {e}")
            return None
    
    async def _synthesize_with_cloud(self, text: str) -> Optional[np.ndarray]:
        """使用云端TTS合成"""
        # 这里需要实现具体的云端API调用
        # 例如：百度语音合成、阿里云语音合成、Google Text-to-Speech等
        
        logger.warning("云端TTS未实现，使用回退方案")
        return self._generate_fallback_audio(text)
    
    def _generate_fallback_audio(self, text: str) -> np.ndarray:
        """生成回退音频（简单的蜂鸣声）"""
        # 生成一个简单的蜂鸣声表示语音
        duration = min(len(text) * 0.1, 3.0)  # 根据文本长度计算时长
        sample_rate = 16000
        t = np.linspace(0, duration, int(sample_rate * duration), False)
        
        # 生成两个频率的混合音
        tone1 = np.sin(2 * np.pi * 440 * t) * 0.3
        tone2 = np.sin(2 * np.pi * 880 * t) * 0.2
        
        # 合并并添加包络
        tone = tone1 + tone2
        envelope = np.ones_like(t)
        envelope[:1000] = np.linspace(0, 1, 1000)
        envelope[-1000:] = np.linspace(1, 0, 1000)
        
        audio_data = (tone * envelope * 32767).astype(np.int16)
        
        return audio_data
    
    async def synthesize_to_file(self, text: str, filepath: Union[str, Path]):
        """
        合成语音并保存到文件
        
        Args:
            text: 要合成的文本
            filepath: 输出文件路径
        """
        audio_data = await self.synthesize(text)
        
        if audio_data is not None and len(audio_data) > 0:
            filepath = Path(filepath)
            filepath.parent.mkdir(parents=True, exist_ok=True)
            
            import soundfile as sf
            sf.write(filepath, audio_data.astype(np.float32) / 32768.0, 16000)
            
            logger.info(f"语音已保存到: {filepath}")
    
    def set_speaker(self, speaker: str):
        """设置说话人"""
        self.speaker = speaker
        
        # 重新初始化引擎（如果需要）
        if self.engine == "piper":
            self._init_engine()
        
        logger.info(f"语音合成说话人已设置为: {speaker}")
    
    def set_speed(self, speed: float):
        """设置语速"""
        self.speed = max(0.5, min(2.0, speed))  # 限制范围
        
        # 更新系统TTS语速
        if self.engine == "system" and self.synthesizer:
            try:
                # pyttsx3的rate范围通常是50-300
                rate = int(150 * speed)
                self.synthesizer.setProperty('rate', rate)
            except:
                pass
        
        logger.info(f"语速已设置为: {speed:.1f}")
    
    def set_language(self, language: str):
        """设置语言"""
        self.language = language
        
        # 重新初始化引擎
        self._init_engine()
        
        logger.info(f"语音合成语言已设置为: {language}")
    
    def get_available_voices(self) -> list:
        """获取可用的语音列表"""
        voices = []
        
        if self.engine == "system" and self.synthesizer:
            try:
                import pyttsx3
                for voice in self.synthesizer.getProperty('voices'):
                    voices.append({
                        'id': voice.id,
                        'name': voice.name,
                        'languages': voice.languages if hasattr(voice, 'languages') else []
                    })
            except:
                pass
        
        return voices
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算成功率
        if stats["total_synthesized"] > 0:
            stats["success_rate"] = stats["successful_synthesis"] / stats["total_synthesized"]
        else:
            stats["success_rate"] = 0
        
        # 计算平均文本长度
        if stats["successful_synthesis"] > 0:
            stats["avg_text_length"] = stats["total_characters"] / stats["successful_synthesis"]
        else:
            stats["avg_text_length"] = 0
        
        # 添加引擎信息
        stats["engine"] = self.engine
        stats["language"] = self.language
        stats["speaker"] = self.speaker
        stats["speed"] = self.speed
        
        return stats
    
    def cleanup(self):
        """清理资源"""
        if self.synthesizer:
            if self.engine == "system":
                try:
                    self.synthesizer.stop()
                except:
                    pass
            
            self.synthesizer = None
        
        logger.info("语音合成器已清理")