"""
语音助手核心类
管理整个语音助手的生命周期和状态
"""

import asyncio
import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import time

from ..config.settings import settings
from ..audio.recorder import AudioRecorder
from ..audio.player import AudioPlayer
from ..audio.vad import VoiceActivityDetector
from ..speech.wake_word import WakeWordDetector
from ..speech.asr import SpeechRecognizer
from ..speech.tts import SpeechSynthesizer
from ..ai.model_manager import HybridModelManager, ModelDecision
from .conversation import ConversationManager
from .context_manager import ContextManager
from .skill_manager import SkillManager
from ..utils.logger import get_logger
from ..hardware.audio_interface import AudioInterface
from ..hardware.led_controller import LEDController

logger = get_logger(__name__)

class AssistantState(Enum):
    """助手状态枚举"""
    IDLE = "idle"           # 空闲状态，等待唤醒
    LISTENING = "listening" # 正在录音
    PROCESSING = "processing" # 处理用户输入
    SPEAKING = "speaking"   # 正在说话
    ERROR = "error"         # 错误状态

@dataclass
class AssistantConfig:
    """助手配置"""
    wake_word_enabled: bool = True
    vad_enabled: bool = True
    auto_listen_timeout: int = 10
    max_record_duration: int = 30
    enable_echo_cancellation: bool = True
    enable_noise_reduction: bool = True
    response_timeout: int = 30

class VoiceAssistant:
    """语音助手核心类"""
    
    def __init__(self, config: Optional[AssistantConfig] = None):
        self.config = config or AssistantConfig()
        
        # 状态管理
        self.state = AssistantState.IDLE
        self.user_id = "default"
        self.session_id = f"session_{int(time.time())}"
        
        # 初始化组件
        self._init_components()
        
        # 对话管理
        self.conversation = ConversationManager(max_history=settings.max_history)
        self.context = ContextManager()
        
        # 技能系统
        self.skills = SkillManager()
        
        # 统计数据
        self.stats = {
            "total_requests": 0,
            "local_responses": 0,
            "cloud_responses": 0,
            "avg_response_time": 0,
            "errors": 0,
        }
        
        # 控制标志
        self._running = False
        self._stop_event = asyncio.Event()
        
        logger.info(f"语音助手初始化完成，会话ID: {self.session_id}")
    
    def _init_components(self):
        """初始化所有组件"""
        try:
            # 音频硬件接口
            self.audio_interface = AudioInterface(
                sample_rate=settings.audio_sample_rate,
                channels=settings.audio_channels,
                chunk_size=settings.audio_chunk_size
            )
            
            # 音频处理
            self.recorder = AudioRecorder(self.audio_interface)
            self.player = AudioPlayer(self.audio_interface)
            self.vad = VoiceActivityDetector(threshold=settings.vad_threshold)
            
            # 语音处理
            self.wake_word = WakeWordDetector(
                enabled=settings.wake_word_enabled,
                sensitivity=settings.wake_word_sensitivity,
                keywords=settings.wake_word_keywords
            )
            self.asr = SpeechRecognizer(
                engine=settings.asr_engine,
                language=settings.asr_language
            )
            self.tts = SpeechSynthesizer(
                engine=settings.tts_engine,
                language=settings.tts_language,
                speaker=settings.tts_speaker,
                speed=settings.tts_speed
            )
            
            # AI模型
            self.model_manager = HybridModelManager()
            
            # 硬件控制（可选）
            if settings.device_type != DeviceType.PC:
                try:
                    self.led_controller = LEDController()
                except ImportError:
                    logger.warning("LED控制器不可用，跳过硬件初始化")
                    self.led_controller = None
            else:
                self.led_controller = None
            
            logger.info("所有组件初始化成功")
            
        except Exception as e:
            logger.error(f"初始化组件失败: {e}")
            raise
    
    async def run(self):
        """运行语音助手主循环"""
        self._running = True
        self._stop_event.clear()
        
        # 播放启动音效
        await self._play_startup_sound()
        
        # 更新状态
        await self._update_state(AssistantState.IDLE)
        
        try:
            while self._running and not self._stop_event.is_set():
                try:
                    if self.config.wake_word_enabled:
                        # 唤醒词模式
                        await self._wake_word_mode()
                    else:
                        # 持续监听模式
                        await self._continuous_listen_mode()
                        
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error(f"主循环错误: {e}")
                    await self._handle_error(e)
                    await asyncio.sleep(1)
                    
        finally:
            await self.cleanup()
            logger.info("语音助手主循环结束")
    
    async def _wake_word_mode(self):
        """唤醒词模式"""
        logger.debug("等待唤醒词...")
        
        try:
            # 持续监听唤醒词
            wake_result = await self.wake_word.detect_stream(
                self.recorder.create_stream()
            )
            
            if wake_result and self._running:
                logger.info(f"检测到唤醒词: {wake_result.keyword}")
                await self._on_wake_word_detected()
                
        except asyncio.TimeoutError:
            pass
        except Exception as e:
            logger.error(f"唤醒词检测错误: {e}")
    
    async def _continuous_listen_mode(self):
        """持续监听模式"""
        logger.debug("持续监听模式...")
        
        # 开始录音
        audio_data = await self.recorder.record_with_vad(
            vad=self.vad,
            max_duration=self.config.max_record_duration,
            silence_timeout=self.config.auto_listen_timeout
        )
        
        if audio_data and len(audio_data) > 0:
            await self._process_audio_input(audio_data)
    
    async def _on_wake_word_detected(self):
        """唤醒词检测回调"""
        # 播放唤醒音效
        await self.player.play_file("sounds/wake.wav")
        
        # 更新状态为监听
        await self._update_state(AssistantState.LISTENING)
        
        # 开始录音
        audio_data = await self.recorder.record_with_vad(
            vad=self.vad,
            max_duration=self.config.max_record_duration,
            silence_timeout=3.0  # 唤醒后3秒静音自动结束
        )
        
        if audio_data and len(audio_data) > 0:
            await self._process_audio_input(audio_data)
        else:
            logger.info("未检测到语音输入")
            await self._update_state(AssistantState.IDLE)
    
    async def _process_audio_input(self, audio_data: bytes):
        """处理音频输入"""
        self.stats["total_requests"] += 1
        
        try:
            # 更新状态为处理中
            await self._update_state(AssistantState.PROCESSING)
            
            # 语音识别
            start_time = time.time()
            text = await self.asr.transcribe(audio_data)
            asr_time = time.time() - start_time
            
            if not text or len(text.strip()) < 1:
                logger.warning("语音识别结果为空")
                await self.player.play_file("sounds/error.wav")
                await self._update_state(AssistantState.IDLE)
                return
            
            logger.info(f"语音识别: '{text}' (耗时: {asr_time:.2f}s)")
            
            # 检查是否需要强制使用云端模型
            force_cloud = self._should_force_cloud_model(text)
            
            # 处理用户输入
            await self._process_text_input(text, force_cloud)
            
        except Exception as e:
            logger.error(f"处理音频输入失败: {e}")
            self.stats["errors"] += 1
            await self._handle_error(e)
    
    async def _process_text_input(self, text: str, force_cloud: bool = False):
        """处理文本输入"""
        try:
            # 检查是否是技能命令
            skill_response = await self.skills.process(text, self.context)
            if skill_response:
                # 技能处理成功
                await self._respond(skill_response, ModelDecision.LOCAL)
                return
            
            # 添加到对话历史
            self.conversation.add_user_message(text)
            
            # 获取上下文信息
            context_info = self.context.get_current_context()
            
            # 准备消息
            messages = self.conversation.get_formatted_messages(
                system_prompt=settings.system_prompt,
                context=context_info
            )
            
            # 生成回复
            start_time = time.time()
            response = await self.model_manager.generate_response(
                messages=messages,
                user_id=self.user_id,
                force_cloud=force_cloud
            )
            processing_time = time.time() - start_time
            
            # 更新统计数据
            if response.model_used == ModelDecision.LOCAL:
                self.stats["local_responses"] += 1
            elif response.model_used == ModelDecision.CLOUD:
                self.stats["cloud_responses"] += 1
            
            # 更新平均响应时间
            self.stats["avg_response_time"] = (
                self.stats["avg_response_time"] * 0.9 + processing_time * 0.1
            )
            
            # 添加到对话历史
            self.conversation.add_assistant_message(response.text)
            
            # 更新上下文
            self.context.update_from_conversation(self.conversation)
            
            # 响应
            await self._respond(response.text, response.model_used)
            
            logger.info(f"回复生成完成 (模型: {response.model_used.value}, "
                       f"置信度: {response.confidence:.2f}, "
                       f"耗时: {processing_time:.2f}s)")
            
        except asyncio.TimeoutError:
            logger.error("生成回复超时")
            await self._respond("抱歉，处理超时，请稍后重试。", ModelDecision.CLOUD)
        except Exception as e:
            logger.error(f"处理文本输入失败: {e}")
            self.stats["errors"] += 1
            await self._respond("抱歉，处理过程中出现错误。", ModelDecision.CLOUD)
    
    async def _respond(self, text: str, model_used: ModelDecision):
        """响应处理"""
        try:
            # 更新状态为说话中
            await self._update_state(AssistantState.SPEAKING)
            
            # 语音合成
            audio_data = await self.tts.synthesize(text)
            
            # 播放回复
            await self.player.play(audio_data)
            
            # 恢复空闲状态
            await self._update_state(AssistantState.IDLE)
            
        except Exception as e:
            logger.error(f"响应失败: {e}")
            await self._update_state(AssistantState.ERROR)
            await asyncio.sleep(1)
            await self._update_state(AssistantState.IDLE)
    
    def _should_force_cloud_model(self, text: str) -> bool:
        """判断是否需要强制使用云端模型"""
        force_keywords = [
            "详细回答", "准确回答", "请认真", "仔细回答",
            "不确定", "不清楚", "不明白", "不对", "错了",
            "重新回答", "更好的回答", "用大模型"
        ]
        
        return any(keyword in text for keyword in force_keywords)
    
    async def _update_state(self, new_state: AssistantState):
        """更新助手状态"""
        old_state = self.state
        self.state = new_state
        
        logger.debug(f"状态更新: {old_state.value} -> {new_state.value}")
        
        # 更新硬件状态指示
        if self.led_controller:
            try:
                await self.led_controller.set_state(new_state)
            except Exception as e:
                logger.warning(f"更新LED状态失败: {e}")
        
        # 触发状态变化事件
        await self._on_state_changed(old_state, new_state)
    
    async def _on_state_changed(self, old_state: AssistantState, new_state: AssistantState):
        """状态变化回调"""
        # 可以在这里添加状态变化的处理逻辑
        pass
    
    async def _play_startup_sound(self):
        """播放启动音效"""
        try:
            await self.player.play_file("sounds/startup.wav")
        except FileNotFoundError:
            logger.warning("启动音效文件不存在")
        except Exception as e:
            logger.warning(f"播放启动音效失败: {e}")
    
    async def _handle_error(self, error: Exception):
        """错误处理"""
        logger.error(f"处理错误: {error}")
        
        try:
            await self.player.play_file("sounds/error.wav")
        except:
            pass
        
        await self._update_state(AssistantState.ERROR)
        await asyncio.sleep(2)
        await self._update_state(AssistantState.IDLE)
    
    async def stop(self):
        """停止助手"""
        logger.info("停止语音助手...")
        self._running = False
        self._stop_event.set()
    
    async def cleanup(self):
        """清理资源"""
        logger.info("清理资源...")
        
        try:
            # 清理音频资源
            await self.recorder.cleanup()
            await self.player.cleanup()
            
            # 清理模型资源
            if hasattr(self, 'model_manager'):
                if hasattr(self.model_manager, 'local_model'):
                    self.model_manager.local_model.unload()
            
            # 清理硬件资源
            if self.led_controller:
                await self.led_controller.cleanup()
            
            # 保存对话历史
            if hasattr(self, 'conversation'):
                history = self.conversation.get_history()
                if history:
                    await self._save_conversation(history)
            
            logger.info("资源清理完成")
            
        except Exception as e:
            logger.error(f"清理资源时出错: {e}")
    
    async def _save_conversation(self, history: List[Dict[str, str]]):
        """保存对话历史"""
        try:
            from ..utils.file_manager import save_json
            import json
            import time
            
            filename = f"data/conversations/{self.session_id}_{int(time.time())}.json"
            data = {
                "session_id": self.session_id,
                "user_id": self.user_id,
                "timestamp": time.time(),
                "history": history,
                "stats": self.stats
            }
            
            await save_json(filename, data)
            logger.debug(f"对话历史已保存: {filename}")
            
        except Exception as e:
            logger.warning(f"保存对话历史失败: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """获取助手状态"""
        return {
            "state": self.state.value,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "stats": self.stats.copy(),
            "model_stats": self.model_manager.get_statistics(),
            "conversation_length": len(self.conversation.get_history()),
            "config": asdict(self.config),
        }