"""
技能管理器
管理各种技能和命令
"""

import re
import asyncio
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import Enum

class SkillType(Enum):
    """技能类型"""
    COMMAND = "command"      # 命令式技能
    QUERY = "query"          # 查询式技能
    ACTION = "action"        # 动作式技能
    AUTOMATION = "automation"  # 自动化技能

class SkillPriority(Enum):
    """技能优先级"""
    HIGH = 3      # 高优先级，立即执行
    NORMAL = 2    # 正常优先级
    LOW = 1       # 低优先级，后台执行

@dataclass
class SkillResult:
    """技能执行结果"""
    success: bool
    message: str
    data: Optional[Any] = None
    requires_response: bool = True
    priority: SkillPriority = SkillPriority.NORMAL
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "message": self.message,
            "data": self.data,
            "requires_response": self.requires_response,
            "priority": self.priority.value
        }

class BaseSkill(ABC):
    """技能基类"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.priority = SkillPriority.NORMAL
        self.triggers: Set[str] = set()
        self.enabled = True
        
    @abstractmethod
    async def can_handle(self, text: str, context: Any) -> bool:
        """检查是否能处理该文本"""
        pass
    
    @abstractmethod
    async def execute(self, text: str, context: Any) -> SkillResult:
        """执行技能"""
        pass
    
    def add_trigger(self, trigger: str):
        """添加触发词"""
        self.triggers.add(trigger)
    
    def add_triggers(self, triggers: List[str]):
        """添加多个触发词"""
        self.triggers.update(triggers)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "description": self.description,
            "priority": self.priority.value,
            "triggers": list(self.triggers),
            "enabled": self.enabled
        }

class RegexSkill(BaseSkill):
    """基于正则表达式的技能"""
    
    def __init__(self, name: str, description: str, pattern: str):
        super().__init__(name, description)
        self.pattern = re.compile(pattern, re.IGNORECASE)
    
    async def can_handle(self, text: str, context: Any) -> bool:
        """检查是否能处理"""
        return bool(self.pattern.search(text))
    
    async def execute(self, text: str, context: Any) -> SkillResult:
        """执行技能"""
        match = self.pattern.search(text)
        if match:
            return await self._process_match(text, match, context)
        return SkillResult(success=False, message="未匹配到模式")

    @abstractmethod
    async def _process_match(self, text: str, match: re.Match, context: Any) -> SkillResult:
        """处理匹配"""
        pass

class KeywordSkill(BaseSkill):
    """基于关键词的技能"""
    
    def __init__(self, name: str, description: str, keywords: List[str]):
        super().__init__(name, description)
        self.keywords = [k.lower() for k in keywords]
        self.add_triggers(keywords)
    
    async def can_handle(self, text: str, context: Any) -> bool:
        """检查是否能处理"""
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in self.keywords)
    
    async def execute(self, text: str, context: Any) -> SkillResult:
        """执行技能"""
        return await self._process_text(text, context)

    @abstractmethod
    async def _process_text(self, text: str, context: Any) -> SkillResult:
        """处理文本"""
        pass

class SkillManager:
    """技能管理器"""
    
    def __init__(self):
        self.skills: Dict[str, BaseSkill] = {}
        self._register_builtin_skills()
    
    def _register_builtin_skills(self):
        """注册内置技能"""
        # 时间技能
        self.register(TimeSkill())
        
        # 计算技能
        self.register(CalculatorSkill())
        
        # 系统技能
        self.register(SystemSkill())
        
        # 帮助技能
        self.register(HelpSkill(self))
    
    def register(self, skill: BaseSkill):
        """注册技能"""
        self.skills[skill.name] = skill
        return skill
    
    def unregister(self, skill_name: str):
        """注销技能"""
        if skill_name in self.skills:
            del self.skills[skill_name]
    
    def get_skill(self, skill_name: str) -> Optional[BaseSkill]:
        """获取技能"""
        return self.skills.get(skill_name)
    
    def list_skills(self) -> List[Dict[str, Any]]:
        """列出所有技能"""
        return [skill.to_dict() for skill in self.skills.values()]
    
    def list_enabled_skills(self) -> List[Dict[str, Any]]:
        """列出启用的技能"""
        return [skill.to_dict() for skill in self.skills.values() if skill.enabled]
    
    async def process(self, text: str, context: Any) -> Optional[SkillResult]:
        """处理文本，尝试匹配技能"""
        if not text or not text.strip():
            return None
        
        # 按优先级排序技能
        skills_by_priority = sorted(
            self.skills.values(),
            key=lambda s: s.priority.value,
            reverse=True
        )
        
        # 尝试匹配技能
        for skill in skills_by_priority:
            if not skill.enabled:
                continue
            
            try:
                if await skill.can_handle(text, context):
                    result = await skill.execute(text, context)
                    if result.success:
                        return result
            except Exception as e:
                print(f"技能 {skill.name} 执行失败: {e}")
                continue
        
        return None
    
    def enable_skill(self, skill_name: str):
        """启用技能"""
        skill = self.get_skill(skill_name)
        if skill:
            skill.enabled = True
    
    def disable_skill(self, skill_name: str):
        """禁用技能"""
        skill = self.get_skill(skill_name)
        if skill:
            skill.enabled = False

# =============== 内置技能实现 ===============

class TimeSkill(KeywordSkill):
    """时间技能"""
    
    def __init__(self):
        super().__init__(
            name="time",
            description="查询时间",
            keywords=["现在几点", "什么时间", "时间", "几点钟", "日期", "今天几号"]
        )
        self.priority = SkillPriority.HIGH
    
    async def _process_text(self, text: str, context: Any) -> SkillResult:
        import time
        from datetime import datetime
        
        text_lower = text.lower()
        
        if any(word in text_lower for word in ["几点", "时间", "钟"]):
            # 返回时间
            current_time = time.strftime("%H:%M:%S")
            return SkillResult(
                success=True,
                message=f"现在时间是 {current_time}",
                data={"time": current_time}
            )
        elif any(word in text_lower for word in ["日期", "几号", "今天"]):
            # 返回日期
            current_date = time.strftime("%Y年%m月%d日")
            day_of_week = time.strftime("%A")
            return SkillResult(
                success=True,
                message=f"今天是 {current_date}，{day_of_week}",
                data={"date": current_date, "day_of_week": day_of_week}
            )
        
        return SkillResult(
            success=True,
            message="我可以告诉你时间和日期，请具体说明你想知道什么",
            requires_response=True
        )

class CalculatorSkill(RegexSkill):
    """计算器技能"""
    
    def __init__(self):
        super().__init__(
            name="calculator",
            description="简单计算",
            pattern=r"计算|算一下|(\d+[\+\-\*/]\d+)"
        )
        self.add_trigger("计算")
        self.add_trigger("算一下")
    
    async def _process_match(self, text: str, match: re.Match, context: Any) -> SkillResult:
        try:
            # 提取计算表达式
            if match.group(1):  # 数字运算
                expression = match.group(1)
                # 安全计算
                result = self._safe_eval(expression)
                return SkillResult(
                    success=True,
                    message=f"{expression} = {result}",
                    data={"expression": expression, "result": result}
                )
            else:
                # 用户只说"计算"，需要进一步询问
                return SkillResult(
                    success=True,
                    message="请告诉我你要计算什么，比如：3+5",
                    requires_response=True,
                    priority=SkillPriority.NORMAL
                )
                
        except Exception as e:
            return SkillResult(
                success=False,
                message=f"计算失败：{str(e)}",
                data={"error": str(e)}
            )
    
    def _safe_eval(self, expression: str) -> float:
        """安全计算表达式"""
        # 只允许基本的算术运算
        allowed_chars = set("0123456789+-*/.() ")
        if not all(c in allowed_chars for c in expression):
            raise ValueError("表达式包含非法字符")
        
        # 使用eval，但限制在安全范围内
        result = eval(expression, {"__builtins__": {}}, {})
        
        if not isinstance(result, (int, float)):
            raise ValueError("计算结果不是数字")
        
        return float(result)

class SystemSkill(KeywordSkill):
    """系统技能"""
    
    def __init__(self):
        super().__init__(
            name="system",
            description="系统控制",
            keywords=["退出", "停止", "重启", "状态", "帮助", "静音", "取消静音"]
        )
        self.priority = SkillPriority.HIGH
    
    async def _process_text(self, text: str, context: Any) -> SkillResult:
        text_lower = text.lower()
        
        if "退出" in text_lower or "停止" in text_lower:
            return SkillResult(
                success=True,
                message="正在退出...",
                data={"action": "exit"},
                requires_response=False,
                priority=SkillPriority.HIGH
            )
        
        elif "重启" in text_lower:
            return SkillResult(
                success=True,
                message="正在重启...",
                data={"action": "restart"},
                requires_response=False,
                priority=SkillPriority.HIGH
            )
        
        elif "状态" in text_lower:
            # 这里可以返回系统状态信息
            import psutil
            cpu_percent = psutil.cpu_percent()
            memory = psutil.virtual_memory()
            
            status_msg = (
                f"系统状态：\n"
                f"CPU使用率：{cpu_percent}%\n"
                f"内存使用：{memory.percent}%\n"
                f"可用内存：{memory.available // (1024**2)}MB"
            )
            
            return SkillResult(
                success=True,
                message=status_msg,
                data={
                    "cpu_percent": cpu_percent,
                    "memory_percent": memory.percent,
                    "memory_available": memory.available
                }
            )
        
        elif "静音" in text_lower:
            return SkillResult(
                success=True,
                message="已静音",
                data={"action": "mute"},
                requires_response=False
            )
        
        elif "取消静音" in text_lower or "打开声音" in text_lower:
            return SkillResult(
                success=True,
                message="已取消静音",
                data={"action": "unmute"},
                requires_response=False
            )
        
        return SkillResult(
            success=False,
            message="未识别的系统命令"
        )

class HelpSkill(KeywordSkill):
    """帮助技能"""
    
    def __init__(self, skill_manager: SkillManager):
        super().__init__(
            name="help",
            description="显示帮助信息",
            keywords=["帮助", "支持", "怎么用", "功能", "技能"]
        )
        self.skill_manager = skill_manager
    
    async def _process_text(self, text: str, context: Any) -> SkillResult:
        # 获取所有启用的技能
        enabled_skills = self.skill_manager.list_enabled_skills()
        
        if not enabled_skills:
            return SkillResult(
                success=True,
                message="当前没有可用的技能",
                data={"skills": []}
            )
        
        # 构建帮助信息
        help_lines = ["我可以帮你做这些事情："]
        
        for skill in enabled_skills:
            triggers = skill.get("triggers", [])
            if triggers:
                trigger_examples = "、".join(triggers[:3])  # 最多显示3个触发词
                help_lines.append(f"• {skill['description']}（例如：{trigger_examples}）")
            else:
                help_lines.append(f"• {skill['description']}")
        
        help_lines.extend([
            "",
            "你也可以直接和我对话，我会尽力回答你的问题。",
            "如果本地模型回答不够好，你可以说'详细回答'来使用云端大模型。"
        ])
        
        help_message = "\n".join(help_lines)
        
        return SkillResult(
            success=True,
            message=help_message,
            data={"skills": enabled_skills}
        )