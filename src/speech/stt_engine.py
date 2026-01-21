"""
语音识别引擎管理器
管理多个STT引擎的切换和回退
"""

import asyncio
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from .asr import SpeechRecognizer
from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class STTEngineConfig:
    """STT引擎配置"""
    engine: str
    priority: int  # 优先级，数字越小优先级越高
    enabled: bool
    config: Dict[str, Any]

class STTEngine:
    """语音识别引擎管理器"""
    
    def __init__(self, configs: Optional[List[STTEngineConfig]] = None):
        """
        初始化STT引擎管理器
        
        Args:
            configs: 引擎配置列表
        """
        self.engines: Dict[str, SpeechRecognizer] = {}
        self.engine_configs: Dict[str, STTEngineConfig] = {}
        self.active_engine: Optional[str] = None
        
        # 默认配置
        if configs is None:
            configs = [
                STTEngineConfig(
                    engine="vosk",
                    priority=1,
                    enabled=True,
                    config={"language": settings.asr_language}
                ),
                STTEngineConfig(
                    engine="whisper",
                    priority=2,
                    enabled=True,
                    config={"language": settings.asr_language}
                ),
                STTEngineConfig(
                    engine="cloud",
                    priority=3,
                    enabled=False,  # 默认禁用，需要API密钥
                    config={"language": settings.asr_language}
                ),
            ]
        
        # 初始化引擎
        for config in configs:
            self.add_engine(config)
        
        # 设置活动引擎
        self._update_active_engine()
    
    def add_engine(self, config: STTEngineConfig):
        """
        添加引擎
        
        Args:
            config: 引擎配置
        """
        try:
            recognizer = SpeechRecognizer(
                engine=config.engine,
                language=config.config.get("language", settings.asr_language)
            )
            
            self.engines[config.engine] = recognizer
            self.engine_configs[config.engine] = config
            
            logger.info(f"添加STT引擎: {config.engine} (优先级: {config.priority})")
            
        except Exception as e:
            logger.error(f"添加引擎失败 {config.engine}: {e}")
    
    def remove_engine(self, engine_name: str):
        """
        移除引擎
        
        Args:
            engine_name: 引擎名称
        """
        if engine_name in self.engines:
            self.engines[engine_name].cleanup()
            del self.engines[engine_name]
            del self.engine_configs[engine_name]
            
            logger.info(f"移除STT引擎: {engine_name}")
            
            # 更新活动引擎
            self._update_active_engine()
    
    def enable_engine(self, engine_name: str):
        """启用引擎"""
        if engine_name in self.engine_configs:
            self.engine_configs[engine_name].enabled = True
            logger.info(f"启用STT引擎: {engine_name}")
            self._update_active_engine()
    
    def disable_engine(self, engine_name: str):
        """禁用引擎"""
        if engine_name in self.engine_configs:
            self.engine_configs[engine_name].enabled = False
            logger.info(f"禁用STT引擎: {engine_name}")
            self._update_active_engine()
    
    def set_engine_priority(self, engine_name: str, priority: int):
        """设置引擎优先级"""
        if engine_name in self.engine_configs:
            self.engine_configs[engine_name].priority = priority
            logger.info(f"设置引擎优先级: {engine_name} -> {priority}")
            self._update_active_engine()
    
    def _update_active_engine(self):
        """更新活动引擎"""
        # 获取所有启用的引擎并按优先级排序
        enabled_engines = [
            (config.priority, engine_name)
            for engine_name, config in self.engine_configs.items()
            if config.enabled and engine_name in self.engines
        ]
        
        if enabled_engines:
            # 按优先级排序
            enabled_engines.sort()
            
            # 选择优先级最高的引擎
            new_active = enabled_engines[0][1]
            
            if new_active != self.active_engine:
                self.active_engine = new_active
                logger.info(f"活动STT引擎已切换到: {self.active_engine}")
        else:
            self.active_engine = None
            logger.warning("没有可用的STT引擎")
    
    async def transcribe(self, audio_data, engine_name: Optional[str] = None) -> Optional[str]:
        """
        转录音频
        
        Args:
            audio_data: 音频数据
            engine_name: 指定使用的引擎（None表示使用活动引擎）
        
        Returns:
            转录的文本
        """
        if not engine_name:
            engine_name = self.active_engine
        
        if not engine_name or engine_name not in self.engines:
            logger.error(f"引擎不存在或未启用: {engine_name}")
            return None
        
        try:
            # 使用指定引擎转录
            return await self.engines[engine_name].transcribe(audio_data)
            
        except Exception as e:
            logger.error(f"引擎 {engine_name} 转录失败: {e}")
            
            # 尝试其他引擎
            return await self._fallback_transcribe(audio_data, engine_name)
    
    async def _fallback_transcribe(self, audio_data, failed_engine: str) -> Optional[str]:
        """回退转录：尝试其他可用的引擎"""
        # 获取所有启用的引擎（排除失败的引擎）
        fallback_engines = [
            (config.priority, engine_name)
            for engine_name, config in self.engine_configs.items()
            if config.enabled and 
               engine_name in self.engines and 
               engine_name != failed_engine
        ]
        
        # 按优先级排序
        fallback_engines.sort()
        
        for priority, engine_name in fallback_engines:
            try:
                logger.info(f"尝试回退引擎: {engine_name}")
                result = await self.engines[engine_name].transcribe(audio_data)
                if result:
                    return result
            except Exception as e:
                logger.debug(f"回退引擎 {engine_name} 也失败: {e}")
                continue
        
        logger.error("所有STT引擎都失败了")
        return None
    
    async def transcribe_with_best(self, audio_data) -> Dict[str, Any]:
        """
        使用所有可用引擎转录，返回最佳结果
        
        Args:
            audio_data: 音频数据
        
        Returns:
            包含所有引擎结果和最佳结果的字典
        """
        results = {}
        
        # 并行调用所有启用的引擎
        tasks = []
        engine_names = []
        
        for engine_name, config in self.engine_configs.items():
            if config.enabled and engine_name in self.engines:
                tasks.append(self.engines[engine_name].transcribe(audio_data))
                engine_names.append(engine_name)
        
        # 等待所有结果
        if tasks:
            completed = await asyncio.gather(*tasks, return_exceptions=True)
            
            for engine_name, result in zip(engine_names, completed):
                if isinstance(result, Exception):
                    logger.error(f"引擎 {engine_name} 转录异常: {result}")
                    results[engine_name] = {
                        "text": None,
                        "error": str(result)
                    }
                elif result:
                    results[engine_name] = {
                        "text": result,
                        "confidence": 0.8  # 这里需要从引擎获取实际置信度
                    }
        
        # 选择最佳结果（这里使用简单的策略：选择最长的文本）
        best_result = None
        best_engine = None
        
        for engine_name, result in results.items():
            if result.get("text") and len(result["text"]) > 0:
                if best_result is None or len(result["text"]) > len(best_result):
                    best_result = result["text"]
                    best_engine = engine_name
        
        return {
            "all_results": results,
            "best_result": best_result,
            "best_engine": best_engine,
            "success": best_result is not None
        }
    
    def get_engine_info(self, engine_name: str) -> Optional[Dict[str, Any]]:
        """获取引擎信息"""
        if engine_name not in self.engines:
            return None
        
        config = self.engine_configs.get(engine_name, {})
        stats = self.engines[engine_name].get_statistics()
        
        return {
            "name": engine_name,
            "config": config.__dict__ if hasattr(config, '__dict__') else config,
            "stats": stats,
            "is_active": engine_name == self.active_engine
        }
    
    def get_all_engines_info(self) -> List[Dict[str, Any]]:
        """获取所有引擎信息"""
        engines_info = []
        
        for engine_name in self.engines.keys():
            info = self.get_engine_info(engine_name)
            if info:
                engines_info.append(info)
        
        return engines_info
    
    def get_active_engine(self) -> Optional[str]:
        """获取活动引擎名称"""
        return self.active_engine
    
    def set_active_engine(self, engine_name: str) -> bool:
        """
        设置活动引擎
        
        Args:
            engine_name: 引擎名称
        
        Returns:
            是否成功设置
        """
        if (engine_name in self.engines and 
            engine_name in self.engine_configs and
            self.engine_configs[engine_name].enabled):
            
            self.active_engine = engine_name
            logger.info(f"手动设置活动引擎: {engine_name}")
            return True
        
        return False
    
    async def test_all_engines(self, test_audio) -> List[Dict[str, Any]]:
        """
        测试所有引擎
        
        Args:
            test_audio: 测试音频数据
        
        Returns:
            测试结果列表
        """
        results = []
        
        for engine_name, recognizer in self.engines.items():
            config = self.engine_configs.get(engine_name)
            
            if not config or not config.enabled:
                continue
            
            try:
                start_time = asyncio.get_event_loop().time()
                text = await recognizer.transcribe(test_audio)
                processing_time = asyncio.get_event_loop().time() - start_time
                
                success = text is not None and len(text.strip()) > 0
                
                results.append({
                    "engine": engine_name,
                    "success": success,
                    "text": text if success else None,
                    "processing_time": processing_time,
                    "priority": config.priority,
                    "enabled": config.enabled,
                    "is_active": engine_name == self.active_engine
                })
                
            except Exception as e:
                results.append({
                    "engine": engine_name,
                    "success": False,
                    "error": str(e),
                    "priority": config.priority,
                    "enabled": config.enabled,
                    "is_active": engine_name == self.active_engine
                })
        
        return results
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取管理器统计信息"""
        total_stats = {
            "total_recognitions": 0,
            "successful_recognitions": 0,
            "failed_recognitions": 0,
            "active_engine": self.active_engine,
            "engine_count": len(self.engines),
            "enabled_engine_count": sum(1 for c in self.engine_configs.values() if c.enabled),
        }
        
        # 聚合所有引擎的统计
        for engine_name, recognizer in self.engines.items():
            engine_stats = recognizer.get_statistics()
            
            total_stats["total_recognitions"] += engine_stats.get("total_recognitions", 0)
            total_stats["successful_recognitions"] += engine_stats.get("successful_recognitions", 0)
            total_stats["failed_recognitions"] += engine_stats.get("failed_recognitions", 0)
        
        # 计算总成功率
        if total_stats["total_recognitions"] > 0:
            total_stats["success_rate"] = (
                total_stats["successful_recognitions"] / total_stats["total_recognitions"]
            )
        else:
            total_stats["success_rate"] = 0
        
        return total_stats
    
    def cleanup(self):
        """清理所有引擎"""
        for engine_name, recognizer in self.engines.items():
            recognizer.cleanup()
        
        self.engines.clear()
        self.engine_configs.clear()
        self.active_engine = None
        
        logger.info("STT引擎管理器已清理")