"""
输入验证工具
提供数据验证和清理功能
"""

import re
import json
from typing import Any, Dict, List, Optional, Union, Tuple
from datetime import datetime
from email_validator import validate_email, EmailNotValidError
import phonenumbers

class ValidationError(Exception):
    """验证错误"""
    def __init__(self, message: str, field: str = None):
        self.message = message
        self.field = field
        super().__init__(self.message)

class Validator:
    """验证器"""
    
    @staticmethod
    def is_not_empty(value: Any) -> bool:
        """检查值是否非空"""
        if value is None:
            return False
        if isinstance(value, str):
            return len(value.strip()) > 0
        if isinstance(value, (list, dict, set, tuple)):
            return len(value) > 0
        return True
    
    @staticmethod
    def is_email(value: str) -> bool:
        """检查是否为有效的电子邮件地址"""
        if not isinstance(value, str):
            return False
        
        try:
            validate_email(value)
            return True
        except EmailNotValidError:
            return False
    
    @staticmethod
    def is_phone(value: str, country: str = "CN") -> bool:
        """检查是否为有效的电话号码"""
        if not isinstance(value, str):
            return False
        
        try:
            phone_number = phonenumbers.parse(value, country)
            return phonenumbers.is_valid_number(phone_number)
        except:
            return False
    
    @staticmethod
    def is_url(value: str) -> bool:
        """检查是否为有效的URL"""
        if not isinstance(value, str):
            return False
        
        url_pattern = re.compile(
            r'^(https?|ftp)://'  # 协议
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # 域名
            r'localhost|'  # localhost
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IP地址
            r'(?::\d+)?'  # 端口
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)
        
        return bool(url_pattern.match(value))
    
    @staticmethod
    def is_date(value: str, fmt: str = "%Y-%m-%d") -> bool:
        """检查是否为有效的日期"""
        if not isinstance(value, str):
            return False
        
        try:
            datetime.strptime(value, fmt)
            return True
        except ValueError:
            return False
    
    @staticmethod
    def is_datetime(value: str, fmt: str = "%Y-%m-%d %H:%M:%S") -> bool:
        """检查是否为有效的日期时间"""
        if not isinstance(value, str):
            return False
        
        try:
            datetime.strptime(value, fmt)
            return True
        except ValueError:
            return False
    
    @staticmethod
    def is_int(value: Any) -> bool:
        """检查是否为整数"""
        if isinstance(value, int):
            return True
        if isinstance(value, str):
            try:
                int(value)
                return True
            except ValueError:
                return False
        return False
    
    @staticmethod
    def is_float(value: Any) -> bool:
        """检查是否为浮点数"""
        if isinstance(value, (int, float)):
            return True
        if isinstance(value, str):
            try:
                float(value)
                return True
            except ValueError:
                return False
        return False
    
    @staticmethod
    def is_numeric(value: Any) -> bool:
        """检查是否为数字"""
        return Validator.is_int(value) or Validator.is_float(value)
    
    @staticmethod
    def is_alphanumeric(value: str) -> bool:
        """检查是否为字母数字"""
        if not isinstance(value, str):
            return False
        return value.isalnum()
    
    @staticmethod
    def is_alpha(value: str) -> bool:
        """检查是否为字母"""
        if not isinstance(value, str):
            return False
        return value.isalpha()
    
    @staticmethod
    def matches_pattern(value: str, pattern: str) -> bool:
        """检查是否匹配正则表达式"""
        if not isinstance(value, str):
            return False
        return bool(re.match(pattern, value))
    
    @staticmethod
    def length_between(value: Any, min_len: int, max_len: int) -> bool:
        """检查长度是否在指定范围内"""
        if value is None:
            return False
        
        if isinstance(value, str):
            length = len(value)
        elif isinstance(value, (list, dict, set, tuple)):
            length = len(value)
        else:
            length = len(str(value))
        
        return min_len <= length <= max_len
    
    @staticmethod
    def value_between(value: Any, min_val: Union[int, float], max_val: Union[int, float]) -> bool:
        """检查值是否在指定范围内"""
        if not Validator.is_numeric(value):
            return False
        
        num_value = float(value) if isinstance(value, str) else value
        return min_val <= num_value <= max_val
    
    @staticmethod
    def is_in_list(value: Any, allowed_values: List[Any]) -> bool:
        """检查值是否在允许的列表中"""
        return value in allowed_values
    
    @staticmethod
    def validate_dict(data: Dict[str, Any], rules: Dict[str, List[Tuple]]) -> Dict[str, List[str]]:
        """
        验证字典数据
        
        Args:
            data: 要验证的数据
            rules: 验证规则 {字段名: [(验证函数, 错误消息, 参数...), ...]}
        
        Returns:
            错误信息字典 {字段名: [错误消息, ...]}
        """
        errors = {}
        
        for field, field_rules in rules.items():
            value = data.get(field)
            field_errors = []
            
            for rule in field_rules:
                if len(rule) == 2:
                    validator_func, error_msg = rule
                    args = ()
                else:
                    validator_func, error_msg, *args = rule
                
                try:
                    if not validator_func(value, *args):
                        field_errors.append(error_msg)
                except Exception as e:
                    field_errors.append(f"验证错误: {str(e)}")
            
            if field_errors:
                errors[field] = field_errors
        
        return errors
    
    @staticmethod
    def sanitize_string(value: str) -> str:
        """清理字符串"""
        if not isinstance(value, str):
            return ""
        
        # 移除前后空白
        value = value.strip()
        
        # 移除控制字符（除了换行和制表符）
        value = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', value)
        
        # 移除不可打印字符
        value = ''.join(char for char in value if char.isprintable() or char in '\n\t\r')
        
        return value
    
    @staticmethod
    def sanitize_html(value: str) -> str:
        """清理HTML字符串"""
        if not isinstance(value, str):
            return ""
        
        # 移除脚本标签
        value = re.sub(r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>', '', value, flags=re.IGNORECASE)
        
        # 移除事件处理器
        value = re.sub(r'on\w+\s*=\s*["\'][^"\']*["\']', '', value, flags=re.IGNORECASE)
        
        # 移除危险属性
        value = re.sub(r'\s*(?:href|src)\s*=\s*["\']javascript:', '', value, flags=re.IGNORECASE)
        
        return value
    
    @staticmethod
    def sanitize_sql(value: str) -> str:
        """清理SQL字符串"""
        if not isinstance(value, str):
            return ""
        
        # 移除SQL注释
        value = re.sub(r'--.*$', '', value, flags=re.MULTILINE)
        value = re.sub(r'/\*.*?\*/', '', value, flags=re.DOTALL)
        
        # 移除分号（防止多语句执行）
        value = value.replace(';', '')
        
        # 移除常见的SQL关键字（简单防护）
        sql_keywords = ['DROP', 'DELETE', 'INSERT', 'UPDATE', 'SELECT', 'UNION', 'OR', 'AND']
        for keyword in sql_keywords:
            value = re.sub(rf'\b{keyword}\b', '', value, flags=re.IGNORECASE)
        
        return value
    
    @staticmethod
    def validate_json(value: str) -> bool:
        """验证是否为有效的JSON字符串"""
        if not isinstance(value, str):
            return False
        
        try:
            json.loads(value)
            return True
        except json.JSONDecodeError:
            return False
    
    @staticmethod
    def validate_audio_file(value: bytes, max_size: int = 10 * 1024 * 1024) -> bool:
        """验证音频文件"""
        if not isinstance(value, bytes):
            return False
        
        # 检查大小
        if len(value) > max_size:
            return False
        
        # 检查文件头（WAV格式）
        if len(value) >= 12:
            # WAV文件头：RIFF + 文件大小 + WAVE
            if value[0:4] == b'RIFF' and value[8:12] == b'WAVE':
                return True
        
        # 可以添加其他格式检查
        
        return False

def validate_input(data: Dict[str, Any], schema: Dict[str, List[Tuple]]) -> Dict[str, Any]:
    """
    验证输入数据
    
    Args:
        data: 输入数据
        schema: 验证模式
    
    Returns:
        验证结果 {
            "valid": bool,
            "errors": Dict[str, List[str]],
            "sanitized_data": Dict[str, Any]
        }
    """
    validator = Validator()
    
    # 验证数据
    errors = validator.validate_dict(data, schema)
    
    # 清理数据
    sanitized_data = {}
    for key, value in data.items():
        if isinstance(value, str):
            sanitized_data[key] = validator.sanitize_string(value)
        else:
            sanitized_data[key] = value
    
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "sanitized_data": sanitized_data
    }

# 常用验证规则
VALIDATION_RULES = {
    "required": [(Validator.is_not_empty, "此字段为必填项")],
    
    "email": [
        (Validator.is_not_empty, "电子邮件地址不能为空"),
        (Validator.is_email, "请输入有效的电子邮件地址")
    ],
    
    "phone_cn": [
        (Validator.is_not_empty, "电话号码不能为空"),
        (Validator.is_phone, "请输入有效的中国电话号码")
    ],
    
    "url": [
        (Validator.is_not_empty, "URL不能为空"),
        (Validator.is_url, "请输入有效的URL")
    ],
    
    "date": [
        (Validator.is_not_empty, "日期不能为空"),
        (Validator.is_date, "请输入有效的日期（格式：YYYY-MM-DD）")
    ],
    
    "username": [
        (Validator.is_not_empty, "用户名不能为空"),
        (Validator.length_between, "用户名长度必须在3-20个字符之间", 3, 20),
        (Validator.matches_pattern, "用户名只能包含字母、数字和下划线", r'^[a-zA-Z0-9_]+$')
    ],
    
    "password": [
        (Validator.is_not_empty, "密码不能为空"),
        (Validator.length_between, "密码长度必须在8-32个字符之间", 8, 32)
    ],
    
    "int_positive": [
        (Validator.is_not_empty, "此字段不能为空"),
        (Validator.is_int, "请输入有效的整数"),
        (Validator.value_between, "请输入大于0的整数", 1, float('inf'))
    ],
    
    "float_positive": [
        (Validator.is_not_empty, "此字段不能为空"),
        (Validator.is_float, "请输入有效的数字"),
        (Validator.value_between, "请输入大于0的数字", 0.01, float('inf'))
    ]
}