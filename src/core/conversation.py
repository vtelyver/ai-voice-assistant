"""
对话管理器
管理对话历史和上下文
"""

import json
import time
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict
from collections import deque

@dataclass
class Message:
    """消息类"""
    role: str  # user, assistant, system
    content: str
    timestamp: float
    model_used: Optional[str] = None
    confidence: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
            "model_used": self.model_used,
            "confidence": self.confidence
        }

class ConversationManager:
    """对话管理器"""
    
    def __init__(self, max_history: int = 10):
        self.max_history = max_history
        self.messages: deque[Message] = deque(maxlen=max_history * 2)  # user + assistant
        
        # 对话元数据
        self.start_time = time.time()
        self.topic = None
        self.context_tags = set()
    
    def add_user_message(self, content: str):
        """添加用户消息"""
        message = Message(
            role="user",
            content=content,
            timestamp=time.time()
        )
        self.messages.append(message)
        self._update_topic_and_tags(content)
    
    def add_assistant_message(self, content: str, model_used: str = None, confidence: float = None):
        """添加助手消息"""
        message = Message(
            role="assistant",
            content=content,
            timestamp=time.time(),
            model_used=model_used,
            confidence=confidence
        )
        self.messages.append(message)
        self._update_topic_and_tags(content)
    
    def add_system_message(self, content: str):
        """添加系统消息"""
        message = Message(
            role="system",
            content=content,
            timestamp=time.time()
        )
        self.messages.append(message)
    
    def get_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """获取对话历史"""
        messages = list(self.messages)
        if limit:
            messages = messages[-limit:]
        
        return [msg.to_dict() for msg in messages]
    
    def get_formatted_messages(
        self,
        system_prompt: str = "",
        context: Optional[Dict[str, Any]] = None,
        include_system: bool = True
    ) -> List[Dict[str, str]]:
        """获取格式化后的消息列表"""
        messages = []
        
        # 添加系统提示
        if include_system and system_prompt:
            # 添加上下文信息
            if context:
                context_str = json.dumps(context, ensure_ascii=False, indent=2)
                enhanced_prompt = f"{system_prompt}\n\n上下文信息:\n{context_str}"
            else:
                enhanced_prompt = system_prompt
            
            messages.append({"role": "system", "content": enhanced_prompt})
        
        # 添加对话历史
        for msg in self.messages:
            messages.append({"role": msg.role, "content": msg.content})
        
        return messages
    
    def clear_history(self):
        """清空对话历史"""
        self.messages.clear()
        self.topic = None
        self.context_tags.clear()
    
    def get_recent_messages(self, count: int = 3) -> List[Message]:
        """获取最近的消息"""
        return list(self.messages)[-count:]
    
    def get_message_count(self) -> int:
        """获取消息数量"""
        return len(self.messages)
    
    def _update_topic_and_tags(self, content: str):
        """更新对话主题和标签"""
        # 简单的关键词提取（可以替换为更复杂的方法）
        keywords = self._extract_keywords(content)
        self.context_tags.update(keywords)
        
        # 更新主题（基于最近的消息）
        if len(self.messages) > 0:
            recent_content = " ".join([msg.content for msg in list(self.messages)[-3:]])
            self.topic = self._extract_topic(recent_content)
    
    def _extract_keywords(self, text: str) -> List[str]:
        """提取关键词"""
        # 简单的实现，可以根据需要替换为NLP方法
        common_words = {"的", "了", "和", "是", "在", "有", "我", "你", "他", "她", "它"}
        
        words = text.split()
        keywords = []
        
        for word in words:
            if (len(word) > 1 and 
                word not in common_words and
                not word.isdigit()):
                keywords.append(word)
        
        return keywords[:5]  # 最多返回5个关键词
    
    def _extract_topic(self, text: str) -> Optional[str]:
        """提取主题"""
        # 简单的实现，返回最长的句子作为主题
        sentences = text.split('。')
        if sentences:
            # 返回最长的句子
            return max(sentences, key=len)
        return None
    
    def get_summary(self) -> Dict[str, Any]:
        """获取对话摘要"""
        return {
            "topic": self.topic,
            "tags": list(self.context_tags),
            "message_count": len(self.messages),
            "duration": time.time() - self.start_time,
            "user_messages": len([m for m in self.messages if m.role == "user"]),
            "assistant_messages": len([m for m in self.messages if m.role == "assistant"]),
        }
    
    def save_to_file(self, filepath: str):
        """保存对话到文件"""
        data = {
            "meta": {
                "start_time": self.start_time,
                "topic": self.topic,
                "tags": list(self.context_tags),
                "max_history": self.max_history
            },
            "messages": [msg.to_dict() for msg in self.messages]
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    @classmethod
    def load_from_file(cls, filepath: str) -> "ConversationManager":
        """从文件加载对话"""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        manager = cls(max_history=data["meta"]["max_history"])
        manager.start_time = data["meta"]["start_time"]
        manager.topic = data["meta"]["topic"]
        manager.context_tags = set(data["meta"]["tags"])
        
        for msg_data in data["messages"]:
            message = Message(
                role=msg_data["role"],
                content=msg_data["content"],
                timestamp=msg_data["timestamp"],
                model_used=msg_data.get("model_used"),
                confidence=msg_data.get("confidence")
            )
            manager.messages.append(message)
        
        return manager