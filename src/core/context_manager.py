"""
上下文管理器
管理对话上下文和环境信息
"""

import time
import json
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from enum import Enum

class ContextType(Enum):
    """上下文类型"""
    TEMPORAL = "temporal"      # 时间相关
    SPATIAL = "spatial"        # 空间相关
    TOPICAL = "topical"        # 主题相关
    PERSONAL = "personal"      # 个人相关
    ENVIRONMENTAL = "environmental"  # 环境相关

@dataclass
class ContextItem:
    """上下文项"""
    type: ContextType
    key: str
    value: Any
    timestamp: float
    confidence: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "type": self.type.value,
            "key": self.key,
            "value": self.value,
            "timestamp": self.timestamp,
            "confidence": self.confidence,
            "metadata": self.metadata
        }

class ContextManager:
    """上下文管理器"""
    
    def __init__(self, ttl: int = 3600):
        self.ttl = ttl  # 上下文有效期（秒）
        self.contexts: Dict[str, ContextItem] = {}
        self.conversation_topics: Set[str] = set()
        self.active_topic: Optional[str] = None
        
        # 初始化基础上下文
        self._init_base_context()
    
    def _init_base_context(self):
        """初始化基础上下文"""
        # 时间上下文
        self.update(ContextType.TEMPORAL, "current_time", time.strftime("%H:%M"))
        self.update(ContextType.TEMPORAL, "current_date", time.strftime("%Y-%m-%d"))
        self.update(ContextType.TEMPORAL, "day_of_week", time.strftime("%A"))
        
        # 环境上下文（占位符）
        self.update(ContextType.ENVIRONMENTAL, "device_type", "unknown")
        self.update(ContextType.ENVIRONMENTAL, "location", "unknown")
    
    def update(
        self,
        context_type: ContextType,
        key: str,
        value: Any,
        confidence: float = 1.0,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """更新上下文"""
        item = ContextItem(
            type=context_type,
            key=key,
            value=value,
            timestamp=time.time(),
            confidence=confidence,
            metadata=metadata or {}
        )
        
        self.contexts[key] = item
        
        # 如果是主题相关，更新活动主题
        if context_type == ContextType.TOPICAL:
            self.active_topic = key
            self.conversation_topics.add(key)
    
    def get(self, key: str, default: Any = None) -> Optional[Any]:
        """获取上下文值"""
        item = self.contexts.get(key)
        if item:
            # 检查是否过期
            if time.time() - item.timestamp > self.ttl:
                del self.contexts[key]
                return default
            return item.value
        return default
    
    def get_item(self, key: str) -> Optional[ContextItem]:
        """获取完整的上下文项"""
        item = self.contexts.get(key)
        if item and time.time() - item.timestamp > self.ttl:
            del self.contexts[key]
            return None
        return item
    
    def get_by_type(self, context_type: ContextType) -> Dict[str, Any]:
        """按类型获取上下文"""
        result = {}
        current_time = time.time()
        
        for key, item in list(self.contexts.items()):
            # 清理过期项
            if current_time - item.timestamp > self.ttl:
                del self.contexts[key]
                continue
            
            if item.type == context_type:
                result[key] = item.value
        
        return result
    
    def get_current_context(self) -> Dict[str, Any]:
        """获取当前所有上下文"""
        self._clean_expired()
        
        context_dict = {}
        for key, item in self.contexts.items():
            context_dict[key] = {
                "value": item.value,
                "type": item.type.value,
                "confidence": item.confidence,
                "age": time.time() - item.timestamp
            }
        
        # 添加对话主题信息
        if self.conversation_topics:
            context_dict["conversation_topics"] = list(self.conversation_topics)
        
        if self.active_topic:
            context_dict["active_topic"] = self.active_topic
        
        return context_dict
    
    def update_from_conversation(self, conversation: Any):
        """从对话中提取上下文"""
        # 这里可以添加从对话中提取上下文的逻辑
        # 例如：提取提及的时间、地点、人物等
        
        # 临时实现：简单记录对话长度
        if hasattr(conversation, 'get_message_count'):
            count = conversation.get_message_count()
            self.update(
                ContextType.TOPICAL,
                "conversation_length",
                count,
                confidence=0.8
            )
    
    def extract_from_text(self, text: str) -> Dict[str, Any]:
        """从文本中提取上下文"""
        extracted = {}
        
        # 简单的时间提取
        time_keywords = ["现在", "今天", "明天", "昨天", "刚才", "现在几点"]
        for keyword in time_keywords:
            if keyword in text:
                if keyword == "现在几点":
                    extracted["time_query"] = True
                else:
                    extracted["time_reference"] = keyword
        
        # 地点提取
        location_keywords = ["这里", "那里", "家里", "公司", "学校"]
        for keyword in location_keywords:
            if keyword in text:
                extracted["location_reference"] = keyword
        
        # 人物提取
        person_keywords = ["我", "你", "他", "她", "我们", "你们", "他们"]
        for keyword in person_keywords:
            if keyword in text:
                extracted["person_reference"] = keyword
        
        # 更新上下文
        for key, value in extracted.items():
            if key == "time_query":
                self.update(
                    ContextType.TEMPORAL,
                    "last_time_query",
                    time.time(),
                    confidence=0.9
                )
            elif "time" in key:
                self.update(
                    ContextType.TEMPORAL,
                    key,
                    value,
                    confidence=0.7
                )
            elif "location" in key:
                self.update(
                    ContextType.SPATIAL,
                    key,
                    value,
                    confidence=0.7
                )
            elif "person" in key:
                self.update(
                    ContextType.PERSONAL,
                    key,
                    value,
                    confidence=0.8
                )
        
        return extracted
    
    def clear(self, context_type: Optional[ContextType] = None):
        """清理上下文"""
        if context_type:
            # 清理指定类型的上下文
            keys_to_remove = [
                key for key, item in self.contexts.items()
                if item.type == context_type
            ]
            for key in keys_to_remove:
                del self.contexts[key]
        else:
            # 清理所有上下文（除了基础上下文）
            keys_to_keep = ["current_time", "current_date", "day_of_week", 
                           "device_type", "location"]
            
            keys_to_remove = [
                key for key in self.contexts.keys()
                if key not in keys_to_keep
            ]
            
            for key in keys_to_remove:
                del self.contexts[key]
            
            # 清理主题
            self.conversation_topics.clear()
            self.active_topic = None
    
    def _clean_expired(self):
        """清理过期上下文"""
        current_time = time.time()
        keys_to_remove = []
        
        for key, item in self.contexts.items():
            # 基础上下文不过期
            if key in ["current_time", "current_date", "day_of_week"]:
                # 更新时间
                if key == "current_time":
                    item.value = time.strftime("%H:%M")
                elif key == "current_date":
                    item.value = time.strftime("%Y-%m-%d")
                elif key == "day_of_week":
                    item.value = time.strftime("%A")
                item.timestamp = current_time
                continue
            
            # 检查其他上下文是否过期
            if current_time - item.timestamp > self.ttl:
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            del self.contexts[key]
    
    def save_to_file(self, filepath: str):
        """保存上下文到文件"""
        self._clean_expired()
        
        data = {
            "ttl": self.ttl,
            "contexts": {
                key: item.to_dict() for key, item in self.contexts.items()
            },
            "conversation_topics": list(self.conversation_topics),
            "active_topic": self.active_topic
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> "ContextManager":
        """从文件加载上下文"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        manager = cls(ttl=data["ttl"])
        
        # 加载上下文项
        for key, item_data in data["contexts"].items():
            item = ContextItem(
                type=ContextType(item_data["type"]),
                key=item_data["key"],
                value=item_data["value"],
                timestamp=item_data["timestamp"],
                confidence=item_data["confidence"],
                metadata=item_data["metadata"]
            )
            manager.contexts[key] = item
        
        # 加载主题信息
        manager.conversation_topics = set(data.get("conversation_topics", []))
        manager.active_topic = data.get("active_topic")
        
        return manager