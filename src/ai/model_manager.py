import asyncio
import json
import hashlib
from typing import Dict, List, Optional, Tuple
import numpy as np
from dataclasses import dataclass
from enum import Enum

from ..config.settings import settings
from .local_model import LocalModel
from .cloud_model import CloudModel
from .cache import ResponseCache
from .quality_checker import QualityChecker

class ModelDecision(Enum):
    LOCAL = "local"
    CLOUD = "cloud"
    CACHED = "cached"

@dataclass
class ModelResponse:
    text: str
    model_used: ModelDecision
    confidence: float
    processing_time: float
    tokens_used: int

class HybridModelManager:
    """混合模型管理器：智能选择本地或云端模型"""
    
    def __init__(self):
        self.local_model = LocalModel(
            model_name=settings.local_model_name,
            max_tokens=settings.max_local_token
        )
        
        self.cloud_model = CloudModel(
            provider=settings.cloud_model_provider,
            model_name=settings.cloud_model_name,
            api_key=settings.cloud_api_key,
            base_url=settings.cloud_base_url
        )
        
        self.cache = ResponseCache(ttl=settings.cache_ttl) if settings.enable_cache else None
        self.quality_checker = QualityChecker()
        
        # 性能统计
        self.stats = {
            "local_requests": 0,
            "cloud_requests": 0,
            "cache_hits": 0,
            "avg_local_time": 0,
            "avg_cloud_time": 0,
        }
        
        # 用户偏好记录
        self.user_preferences: Dict[str, float] = {}  # user_id -> cloud_usage_ratio
    
    async def generate_response(
        self,
        messages: List[Dict[str, str]],
        user_id: str = "default",
        force_cloud: bool = False
    ) -> ModelResponse:
        """
        生成回复，智能选择模型
        
        Args:
            messages: 对话历史
            user_id: 用户ID，用于个性化
            force_cloud: 强制使用云端模型
        """
        start_time = asyncio.get_event_loop().time()
        
        # 1. 检查缓存
        cache_key = self._generate_cache_key(messages, user_id)
        if self.cache:
            cached_response = await self.cache.get(cache_key)
            if cached_response:
                self.stats["cache_hits"] += 1
                return ModelResponse(
                    text=cached_response,
                    model_used=ModelDecision.CACHED,
                    confidence=1.0,
                    processing_time=0.001,
                    tokens_used=0
                )
        
        # 2. 决定使用哪个模型
        model_decision = await self._decide_model(messages, user_id, force_cloud)
        
        # 3. 生成回复
        if model_decision == ModelDecision.LOCAL:
            self.stats["local_requests"] += 1
            response_text = await self._generate_local(messages)
        else:
            self.stats["cloud_requests"] += 1
            response_text = await self._generate_cloud(messages)
        
        # 4. 评估回答质量
        confidence = await self._evaluate_response(messages, response_text)
        
        # 5. 如果本地模型回答质量低，回退到云端
        if (model_decision == ModelDecision.LOCAL and 
            confidence < settings.confidence_threshold and
            not force_cloud):
            
            # 记录这个用户更喜欢云端
            self._update_user_preference(user_id, use_cloud=True)
            
            # 使用云端模型重新生成
            response_text = await self._generate_cloud(messages)
            model_decision = ModelDecision.CLOUD
            confidence = 1.0  # 云端模型默认高置信度
        
        # 6. 更新用户偏好
        if model_decision == ModelDecision.CLOUD and not force_cloud:
            self._update_user_preference(user_id, use_cloud=True)
        
        # 7. 缓存结果
        if self.cache and confidence > 0.8:
            await self.cache.set(cache_key, response_text)
        
        processing_time = asyncio.get_event_loop().time() - start_time
        
        # 更新统计信息
        if model_decision == ModelDecision.LOCAL:
            self.stats["avg_local_time"] = (
                self.stats["avg_local_time"] * 0.9 + processing_time * 0.1
            )
        elif model_decision == ModelDecision.CLOUD:
            self.stats["avg_cloud_time"] = (
                self.stats["avg_cloud_time"] * 0.9 + processing_time * 0.1
            )
        
        return ModelResponse(
            text=response_text,
            model_used=model_decision,
            confidence=confidence,
            processing_time=processing_time,
            tokens_used=len(response_text)
        )
    
    async def _decide_model(
        self,
        messages: List[Dict[str, str]],
        user_id: str,
        force_cloud: bool
    ) -> ModelDecision:
        """智能决定使用哪个模型"""
        
        if force_cloud:
            return ModelDecision.CLOUD
        
        # 检查用户偏好
        user_pref = self.user_preferences.get(user_id, 0.0)
        if user_pref > 0.7:  # 用户经常使用云端
            return ModelDecision.CLOUD
        
        last_message = messages[-1]["content"] if messages else ""
        
        # 检查是否需要云端模型的情况
        need_cloud_conditions = [
            # 1. 复杂问题
            self._is_complex_question(last_message),
            # 2. 需要最新信息
            self._needs_recent_info(last_message),
            # 3. 专业领域问题
            self._is_specialized_topic(last_message),
            # 4. 用户明确要求
            self._user_requested_cloud(last_message),
            # 5. 长文本处理
            len(last_message) > 200,
        ]
        
        if any(need_cloud_conditions):
            return ModelDecision.CLOUD
        
        # 默认使用本地模型
        return ModelDecision.LOCAL
    
    async def _generate_local(self, messages: List[Dict[str, str]]) -> str:
        """使用本地模型生成回复"""
        try:
            # 检查本地模型是否可用
            if not await self.local_model.is_available():
                return await self._fallback_to_cloud(messages)
            
            # 格式化消息
            formatted_messages = self._format_for_local_model(messages)
            
            # 生成回复
            response = await self.local_model.generate(formatted_messages)
            
            # 后处理
            response = self._postprocess_response(response)
            
            return response
            
        except Exception as e:
            print(f"本地模型生成失败: {e}")
            return await self._fallback_to_cloud(messages)
    
    async def _generate_cloud(self, messages: List[Dict[str, str]]) -> str:
        """使用云端模型生成回复"""
        try:
            # 检查网络连接
            if not await self.cloud_model.check_connection():
                return await self._fallback_to_local(messages)
            
            # 生成回复
            response = await self.cloud_model.generate(messages)
            
            # 后处理
            response = self._postprocess_response(response)
            
            return response
            
        except Exception as e:
            print(f"云端模型生成失败: {e}")
            return await self._fallback_to_local(messages)
    
    async def _fallback_to_cloud(self, messages: List[Dict[str, str]]) -> str:
        """回退到云端模型"""
        try:
            return await self.cloud_model.generate(messages)
        except:
            return "抱歉，我现在无法回答这个问题。请稍后再试。"
    
    async def _fallback_to_local(self, messages: List[Dict[str, str]]) -> str:
        """回退到本地模型"""
        try:
            formatted_messages = self._format_for_local_model(messages)
            return await self.local_model.generate(formatted_messages)
        except:
            return "抱歉，我现在无法回答这个问题。请检查网络连接或稍后再试。"
    
    async def _evaluate_response(
        self,
        messages: List[Dict[str, str]],
        response: str
    ) -> float:
        """评估回答质量"""
        last_message = messages[-1]["content"] if messages else ""
        
        # 使用质量检查器
        quality_score = await self.quality_checker.evaluate(
            question=last_message,
            answer=response
        )
        
        # 添加其他检查
        additional_checks = [
            self._check_response_length(response),
            self._check_response_relevance(last_message, response),
            self._check_confidence_indicators(response),
        ]
        
        final_score = quality_score * 0.6 + np.mean(additional_checks) * 0.4
        return min(max(final_score, 0.0), 1.0)
    
    def _is_complex_question(self, text: str) -> bool:
        """判断是否为复杂问题"""
        complex_keywords = [
            "解释", "分析", "比较", "为什么", "如何", "原理",
            "详细", "复杂", "专业", "学术", "研究", "论文"
        ]
        return any(keyword in text for keyword in complex_keywords)
    
    def _needs_recent_info(self, text: str) -> bool:
        """判断是否需要最新信息"""
        recent_keywords = [
            "今天", "最近", "最新", "2024", "2025", "新闻",
            "更新", "实时", "当前", "现在", "刚刚"
        ]
        return any(keyword in text for keyword in recent_keywords)
    
    def _is_specialized_topic(self, text: str) -> bool:
        """判断是否为专业领域问题"""
        specialized_keywords = [
            "法律", "医学", "金融", "编程", "代码", "算法",
            "科学", "技术", "工程", "数学", "物理", "化学"
        ]
        return any(keyword in text for keyword in specialized_keywords)
    
    def _user_requested_cloud(self, text: str) -> bool:
        """用户是否明确要求使用更好的回答"""
        request_keywords = [
            "详细回答", "准确回答", "请认真", "仔细回答",
            "不确定", "不清楚", "不明白", "不对", "错了"
        ]
        return any(keyword in text for keyword in request_keywords)
    
    def _format_for_local_model(self, messages: List[Dict[str, str]]) -> str:
        """格式化消息供本地模型使用"""
        formatted = []
        for msg in messages[-4:]:  # 本地模型只保留最近4条
            role = "用户" if msg["role"] == "user" else "助手"
            formatted.append(f"{role}: {msg['content']}")
        
        formatted.append("助手:")
        return "\n".join(formatted)
    
    def _postprocess_response(self, text: str) -> str:
        """后处理回复文本"""
        # 移除多余的空白
        text = " ".join(text.split())
        
        # 确保以标点结尾
        if text and text[-1] not in "。！？.!?":
            text += "。"
        
        # 限制长度
        if len(text) > 500:
            text = text[:497] + "..."
        
        return text
    
    def _generate_cache_key(
        self,
        messages: List[Dict[str, str]],
        user_id: str
    ) -> str:
        """生成缓存键"""
        data = {
            "messages": messages,
            "user_id": user_id,
            "model": settings.local_model_name
        }
        json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        return hashlib.md5(json_str.encode()).hexdigest()
    
    def _update_user_preference(self, user_id: str, use_cloud: bool):
        """更新用户偏好"""
        if user_id not in self.user_preferences:
            self.user_preferences[user_id] = 0.0
        
        # 平滑更新
        if use_cloud:
            self.user_preferences[user_id] = (
                self.user_preferences[user_id] * 0.8 + 0.2
            )
        else:
            self.user_preferences[user_id] = (
                self.user_preferences[user_id] * 0.8
            )
    
    def _check_response_length(self, response: str) -> float:
        """检查回复长度是否合适"""
        length = len(response)
        if length < 10:
            return 0.3
        elif length < 50:
            return 0.7
        elif length < 500:
            return 1.0
        else:
            return 0.8
    
    def _check_response_relevance(self, question: str, response: str) -> float:
        """检查回复相关性"""
        # 简单的关键词匹配
        question_words = set(question.lower().split())
        response_words = set(response.lower().split())
        
        if not question_words:
            return 0.5
        
        overlap = len(question_words & response_words)
        return min(overlap / len(question_words), 1.0)
    
    def _check_confidence_indicators(self, response: str) -> float:
        """检查回答中的置信度指示词"""
        low_confidence_phrases = [
            "我不确定", "我不知道", "我不清楚", "可能",
            "大概", "也许", "或许", "应该是"
        ]
        
        if any(phrase in response for phrase in low_confidence_phrases):
            return 0.6
        return 0.9
    
    def get_statistics(self) -> Dict[str, any]:
        """获取统计信息"""
        total_requests = (
            self.stats["local_requests"] + 
            self.stats["cloud_requests"] + 
            self.stats["cache_hits"]
        )
        
        if total_requests > 0:
            cloud_ratio = self.stats["cloud_requests"] / total_requests
        else:
            cloud_ratio = 0
        
        return {
            **self.stats,
            "total_requests": total_requests,
            "cloud_usage_ratio": cloud_ratio,
            "cache_hit_rate": (
                self.stats["cache_hits"] / total_requests 
                if total_requests > 0 else 0
            ),
            "user_preferences": self.user_preferences,
        }