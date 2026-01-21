"""
云端大模型接口
支持多种云服务提供商：DeepSeek、OpenAI、Anthropic等
"""

import aiohttp
import asyncio
import json
import time
from typing import List, Dict, Optional, Any
from enum import Enum
from dataclasses import dataclass
from urllib.parse import urljoin

from ..utils.logger import get_logger
from ..utils.profiler import profiler

logger = get_logger(__name__)

class CloudProvider(Enum):
    """云服务提供商枚举"""
    DEEPSEEK = "deepseek"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    ALIYUN = "aliyun"
    TENCENT = "tencent"
    BAIDU = "baidu"

@dataclass
class CloudModelConfig:
    """云端模型配置"""
    provider: CloudProvider
    model_name: str
    api_key: str
    base_url: str
    api_version: Optional[str] = None
    timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0

class CloudModel:
    """云端大模型接口封装"""
    
    # 各提供商的默认配置
    PROVIDER_CONFIGS = {
        CloudProvider.DEEPSEEK: {
            "default_model": "deepseek-chat",
            "api_path": "/chat/completions",
            "headers": {
                "Content-Type": "application/json"
            }
        },
        CloudProvider.OPENAI: {
            "default_model": "gpt-3.5-turbo",
            "api_path": "/v1/chat/completions",
            "headers": {
                "Content-Type": "application/json"
            }
        },
        CloudProvider.ANTHROPIC: {
            "default_model": "claude-3-haiku-20240307",
            "api_path": "/v1/messages",
            "headers": {
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01"
            }
        },
        CloudProvider.GOOGLE: {
            "default_model": "gemini-pro",
            "api_path": "/v1/models/{model}:generateContent",
            "headers": {
                "Content-Type": "application/json"
            }
        },
        CloudProvider.ALIYUN: {
            "default_model": "qwen-max",
            "api_path": "/api/v1/services/aigc/text-generation/generation",
            "headers": {
                "Content-Type": "application/json"
            }
        },
        CloudProvider.TENCENT: {
            "default_model": "hunyuan-lite",
            "api_path": "/hunyuan/chat/completions",
            "headers": {
                "Content-Type": "application/json"
            }
        },
        CloudProvider.BAIDU: {
            "default_model": "ERNIE-Bot",
            "api_path": "/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/completions",
            "headers": {
                "Content-Type": "application/json"
            }
        }
    }
    
    def __init__(
        self,
        provider: str = "deepseek",
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        api_version: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 3
    ):
        """
        初始化云端模型
        
        Args:
            provider: 提供商名称
            model_name: 模型名称
            api_key: API密钥
            base_url: API基础URL
            api_version: API版本
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
        """
        try:
            self.provider = CloudProvider(provider.lower())
        except ValueError:
            logger.warning(f"未知的云提供商: {provider}，使用默认的DeepSeek")
            self.provider = CloudProvider.DEEPSEEK
        
        self.config = self.PROVIDER_CONFIGS[self.provider].copy()
        
        # 设置模型名称
        self.model_name = model_name or self.config.get("default_model", "deepseek-chat")
        
        # 设置API密钥
        self.api_key = api_key
        
        # 设置基础URL
        if base_url:
            self.base_url = base_url
        else:
            self.base_url = self._get_default_base_url()
        
        # 设置API路径
        self.api_path = self.config.get("api_path", "/chat/completions")
        
        # 设置API版本
        self.api_version = api_version
        
        # 设置超时和重试
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_retries = max_retries
        self.retry_delay = 1.0
        
        # 初始化会话
        self.session: Optional[aiohttp.ClientSession] = None
        
        # 统计信息
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "total_tokens": 0,
            "total_cost": 0.0,
            "avg_response_time": 0.0,
            "last_request_time": None,
        }
        
        # 错误统计
        self.error_stats = {
            "timeout": 0,
            "network_error": 0,
            "api_error": 0,
            "rate_limit": 0,
            "authentication_error": 0,
        }
        
        logger.info(f"初始化云端模型: {self.provider.value}/{self.model_name}")
    
    def _get_default_base_url(self) -> str:
        """获取默认的基础URL"""
        defaults = {
            CloudProvider.DEEPSEEK: "https://api.deepseek.com",
            CloudProvider.OPENAI: "https://api.openai.com",
            CloudProvider.ANTHROPIC: "https://api.anthropic.com",
            CloudProvider.GOOGLE: "https://generativelanguage.googleapis.com",
            CloudProvider.ALIYUN: "https://dashscope.aliyuncs.com",
            CloudProvider.TENCENT: "https://hunyuan.tencentcloudapi.com",
            CloudProvider.BAIDU: "https://aip.baidubce.com",
        }
        return defaults.get(self.provider, "https://api.deepseek.com")
    
    def _get_auth_header(self) -> str:
        """获取认证头"""
        if self.provider == CloudProvider.DEEPSEEK:
            return f"Bearer {self.api_key}"
        elif self.provider == CloudProvider.OPENAI:
            return f"Bearer {self.api_key}"
        elif self.provider == CloudProvider.ANTHROPIC:
            return f"x-api-key: {self.api_key}"
        elif self.provider == CloudProvider.GOOGLE:
            return f"Bearer {self.api_key}"
        elif self.provider == CloudProvider.ALIYUN:
            return f"Bearer {self.api_key}"
        elif self.provider == CloudProvider.TENCENT:
            return f"Bearer {self.api_key}"
        elif self.provider == CloudProvider.BAIDU:
            return f"Bearer {self.api_key}"
        else:
            return f"Bearer {self.api_key}"
    
    def _format_messages_for_provider(self, messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """根据提供商格式化消息"""
        formatted_messages = []
        
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            
            if self.provider == CloudProvider.ANTHROPIC:
                # Anthropic的特殊格式
                if role == "system":
                    # Anthropic将系统消息放在单独的字段中
                    continue  # 在请求体中单独处理
                formatted_messages.append({"role": role, "content": content})
            elif self.provider == CloudProvider.GOOGLE:
                # Google的特殊格式
                formatted_messages.append({
                    "role": "user" if role == "user" else "model",
                    "parts": [{"text": content}]
                })
            else:
                # 标准OpenAI格式
                formatted_messages.append({"role": role, "content": content})
        
        return formatted_messages
    
    def _build_request_payload(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """构建请求载荷"""
        # 基础参数
        base_params = {
            "max_tokens": kwargs.get("max_tokens", 500),
            "temperature": kwargs.get("temperature", 0.7),
            "top_p": kwargs.get("top_p", 0.9),
            "stream": kwargs.get("stream", False),
        }
        
        # 根据提供商构建不同的载荷
        if self.provider == CloudProvider.DEEPSEEK:
            payload = {
                "model": self.model_name,
                "messages": self._format_messages_for_provider(messages),
                **base_params
            }
            
        elif self.provider == CloudProvider.OPENAI:
            payload = {
                "model": self.model_name,
                "messages": self._format_messages_for_provider(messages),
                **base_params
            }
            
        elif self.provider == CloudProvider.ANTHROPIC:
            # 提取系统消息
            system_messages = [msg["content"] for msg in messages if msg["role"] == "system"]
            system_prompt = "\n".join(system_messages) if system_messages else ""
            
            # 过滤掉系统消息
            user_messages = [msg for msg in messages if msg["role"] != "system"]
            
            payload = {
                "model": self.model_name,
                "messages": self._format_messages_for_provider(user_messages),
                "max_tokens": base_params["max_tokens"],
                "temperature": base_params["temperature"],
                "top_p": base_params["top_p"],
                "stream": base_params["stream"],
            }
            
            if system_prompt:
                payload["system"] = system_prompt
                
        elif self.provider == CloudProvider.GOOGLE:
            payload = {
                "contents": self._format_messages_for_provider(messages),
                "generationConfig": {
                    "maxOutputTokens": base_params["max_tokens"],
                    "temperature": base_params["temperature"],
                    "topP": base_params["top_p"],
                }
            }
            
        elif self.provider == CloudProvider.ALIYUN:
            # 提取系统消息
            system_messages = [msg["content"] for msg in messages if msg["role"] == "system"]
            system_prompt = "\n".join(system_messages) if system_messages else ""
            
            payload = {
                "model": self.model_name,
                "input": {
                    "messages": self._format_messages_for_provider(messages)
                },
                "parameters": {
                    "max_tokens": base_params["max_tokens"],
                    "temperature": base_params["temperature"],
                    "top_p": base_params["top_p"],
                    "stream": base_params["stream"],
                }
            }
            
            if system_prompt:
                payload["input"]["system"] = system_prompt
                
        else:
            # 默认使用OpenAI兼容格式
            payload = {
                "model": self.model_name,
                "messages": self._format_messages_for_provider(messages),
                **base_params
            }
        
        # 添加额外参数
        for key, value in kwargs.items():
            if key not in payload and key not in ["max_tokens", "temperature", "top_p", "stream"]:
                payload[key] = value
        
        return payload
    
    def _build_request_headers(self) -> Dict[str, str]:
        """构建请求头"""
        headers = self.config.get("headers", {}).copy()
        
        # 添加认证头
        if self.api_key:
            if self.provider == CloudProvider.ANTHROPIC:
                headers["x-api-key"] = self.api_key
            elif self.provider == CloudProvider.ALIYUN:
                headers["Authorization"] = self._get_auth_header()
            elif self.provider == CloudProvider.BAIDU:
                headers["Authorization"] = self._get_auth_header()
            else:
                headers["Authorization"] = self._get_auth_header()
        
        # 添加API版本（如果需要）
        if self.api_version and self.provider in [CloudProvider.OPENAI, CloudProvider.ANTHROPIC]:
            headers["OpenAI-Organization"] = self.api_version
        
        return headers
    
    def _build_request_url(self) -> str:
        """构建请求URL"""
        if self.provider == CloudProvider.GOOGLE:
            # Google的特殊URL格式
            api_path = self.api_path.format(model=self.model_name)
        else:
            api_path = self.api_path
        
        return urljoin(self.base_url, api_path)
    
    def _parse_response(self, response_data: Dict[str, Any]) -> str:
        """解析响应数据"""
        try:
            if self.provider == CloudProvider.DEEPSEEK:
                return response_data["choices"][0]["message"]["content"]
            
            elif self.provider == CloudProvider.OPENAI:
                return response_data["choices"][0]["message"]["content"]
            
            elif self.provider == CloudProvider.ANTHROPIC:
                return response_data["content"][0]["text"]
            
            elif self.provider == CloudProvider.GOOGLE:
                return response_data["candidates"][0]["content"]["parts"][0]["text"]
            
            elif self.provider == CloudProvider.ALIYUN:
                return response_data["output"]["text"]
            
            elif self.provider == CloudProvider.TENCENT:
                return response_data["choices"][0]["message"]["content"]
            
            elif self.provider == CloudProvider.BAIDU:
                return response_data["result"]
            
            else:
                # 默认解析OpenAI兼容格式
                if "choices" in response_data:
                    return response_data["choices"][0]["message"]["content"]
                elif "output" in response_data and "text" in response_data["output"]:
                    return response_data["output"]["text"]
                elif "text" in response_data:
                    return response_data["text"]
                else:
                    logger.error(f"无法解析响应格式: {response_data}")
                    return "抱歉，无法解析API响应"
                    
        except (KeyError, IndexError) as e:
            logger.error(f"解析响应数据失败: {e}, 响应数据: {response_data}")
            return "抱歉，API响应格式异常"
    
    def _extract_usage_info(self, response_data: Dict[str, Any]) -> Dict[str, Any]:
        """提取使用量信息"""
        usage_info = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "estimated_cost": 0.0,
        }
        
        try:
            if "usage" in response_data:
                usage = response_data["usage"]
                usage_info.update({
                    "prompt_tokens": usage.get("prompt_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0),
                    "total_tokens": usage.get("total_tokens", 0),
                })
            
            # 估算成本（根据提供商和模型）
            usage_info["estimated_cost"] = self._estimate_cost(
                usage_info["prompt_tokens"],
                usage_info["completion_tokens"]
            )
            
        except Exception as e:
            logger.warning(f"提取使用量信息失败: {e}")
        
        return usage_info
    
    def _estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """估算API调用成本"""
        # 各提供商的每1000个token的价格（美元）
        pricing = {
            CloudProvider.DEEPSEEK: {
                "deepseek-chat": {"input": 0.00014, "output": 0.00028},  # $0.14/M input, $0.28/M output
                "deepseek-coder": {"input": 0.00014, "output": 0.00028},
            },
            CloudProvider.OPENAI: {
                "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},  # $0.5/M input, $1.5/M output
                "gpt-4": {"input": 0.03, "output": 0.06},  # $30/M input, $60/M output
            },
            CloudProvider.ANTHROPIC: {
                "claude-3-haiku": {"input": 0.00025, "output": 0.00125},  # $0.25/M input, $1.25/M output
                "claude-3-sonnet": {"input": 0.003, "output": 0.015},  # $3/M input, $15/M output
            },
            CloudProvider.GOOGLE: {
                "gemini-pro": {"input": 0.000125, "output": 0.000375},  # $0.125/M input, $0.375/M output
            },
        }
        
        provider_pricing = pricing.get(self.provider, {})
        model_pricing = provider_pricing.get(self.model_name, {"input": 0.001, "output": 0.002})
        
        input_cost = (prompt_tokens / 1000) * model_pricing.get("input", 0.001)
        output_cost = (completion_tokens / 1000) * model_pricing.get("output", 0.002)
        
        return input_cost + output_cost
    
    async def check_connection(self) -> bool:
        """检查网络连接和API可用性"""
        try:
            async with aiohttp.ClientSession() as session:
                # 尝试访问API健康检查端点（如果有）
                health_urls = {
                    CloudProvider.DEEPSEEK: f"{self.base_url}/health",
                    CloudProvider.OPENAI: "https://status.openai.com/api/v2/status.json",
                    CloudProvider.ANTHROPIC: f"{self.base_url}/v1/models",
                }
                
                health_url = health_urls.get(self.provider)
                if health_url:
                    async with session.get(health_url, timeout=5) as response:
                        return response.status == 200
                
                # 如果没有特定的健康检查端点，尝试一个简单的HTTP请求
                test_url = "https://httpbin.org/get"
                async with session.get(test_url, timeout=5) as response:
                    return response.status == 200
                    
        except Exception as e:
            logger.debug(f"网络连接检查失败: {e}")
            return False
    
    async def _ensure_session(self):
        """确保会话存在"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=self.timeout)
    
    async def generate(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """
        使用云端模型生成回复
        
        Args:
            messages: 对话消息列表
            **kwargs: 额外参数（max_tokens, temperature, top_p等）
        
        Returns:
            生成的回复文本
        """
        self.stats["total_requests"] += 1
        start_time = time.time()
        
        try:
            await self._ensure_session()
            
            # 构建请求
            url = self._build_request_url()
            headers = self._build_request_headers()
            payload = self._build_request_payload(messages, **kwargs)
            
            # 重试机制
            for attempt in range(self.max_retries):
                try:
                    with profiler.measure("cloud_api_call", provider=self.provider.value):
                        async with self.session.post(
                            url,
                            headers=headers,
                            json=payload,
                            timeout=self.timeout
                        ) as response:
                            
                            if response.status == 200:
                                response_data = await response.json()
                                
                                # 解析响应
                                result = self._parse_response(response_data)
                                
                                # 提取使用量信息
                                usage_info = self._extract_usage_info(response_data)
                                
                                # 更新统计
                                self.stats["successful_requests"] += 1
                                self.stats["total_tokens"] += usage_info["total_tokens"]
                                self.stats["total_cost"] += usage_info["estimated_cost"]
                                
                                response_time = time.time() - start_time
                                self.stats["avg_response_time"] = (
                                    self.stats["avg_response_time"] * 0.9 + response_time * 0.1
                                )
                                self.stats["last_request_time"] = time.time()
                                
                                logger.info(
                                    f"云端API调用成功: {self.provider.value}/{self.model_name}, "
                                    f"耗时: {response_time:.2f}s, "
                                    f"Tokens: {usage_info['total_tokens']}, "
                                    f"估计成本: ${usage_info['estimated_cost']:.6f}"
                                )
                                
                                return result
                                
                            elif response.status == 429:
                                # 速率限制
                                self.error_stats["rate_limit"] += 1
                                retry_after = response.headers.get("Retry-After", "1")
                                
                                try:
                                    wait_time = float(retry_after)
                                except ValueError:
                                    wait_time = min(2 ** attempt, 60)  # 指数退避，最大60秒
                                
                                logger.warning(
                                    f"API速率限制，第{attempt + 1}次重试，等待{wait_time}秒"
                                )
                                
                                await asyncio.sleep(wait_time)
                                continue
                                
                            elif response.status == 401 or response.status == 403:
                                # 认证错误
                                self.error_stats["authentication_error"] += 1
                                error_text = await response.text()
                                logger.error(f"API认证失败: {response.status} - {error_text}")
                                raise Exception(f"API认证失败: {error_text}")
                                
                            elif response.status >= 500:
                                # 服务器错误
                                self.error_stats["api_error"] += 1
                                error_text = await response.text()
                                logger.warning(
                                    f"API服务器错误 ({response.status})，第{attempt + 1}次重试: {error_text}"
                                )
                                
                                if attempt < self.max_retries - 1:
                                    await asyncio.sleep(self.retry_delay * (attempt + 1))
                                    continue
                                else:
                                    raise Exception(f"API服务器错误: {error_text}")
                                    
                            else:
                                # 其他错误
                                self.error_stats["api_error"] += 1
                                error_text = await response.text()
                                logger.error(f"API请求失败: {response.status} - {error_text}")
                                raise Exception(f"API请求失败 ({response.status}): {error_text}")
                
                except asyncio.TimeoutError:
                    self.error_stats["timeout"] += 1
                    logger.warning(f"API请求超时，第{attempt + 1}次重试")
                    
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.retry_delay * (attempt + 1))
                        continue
                    else:
                        raise Exception("API请求超时")
                
                except aiohttp.ClientError as e:
                    self.error_stats["network_error"] += 1
                    logger.warning(f"网络错误，第{attempt + 1}次重试: {e}")
                    
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.retry_delay * (attempt + 1))
                        continue
                    else:
                        raise Exception(f"网络错误: {e}")
        
        except Exception as e:
            self.stats["failed_requests"] += 1
            logger.error(f"云端模型生成失败: {e}")
            
            # 尝试使用备用提供商
            fallback_result = await self._fallback_generate(messages, **kwargs)
            if fallback_result:
                return fallback_result
            
            # 如果备用提供商也失败，返回错误消息
            error_msg = f"云端模型请求失败: {str(e)}"
            if "认证" in str(e) or "401" in str(e) or "403" in str(e):
                error_msg = "API密钥无效或已过期，请检查配置"
            elif "超时" in str(e):
                error_msg = "网络连接超时，请检查网络连接"
            
            return error_msg
    
    async def _fallback_generate(self, messages: List[Dict[str, str]], **kwargs) -> Optional[str]:
        """备用生成方法：尝试其他可用的提供商"""
        # 定义备用提供商顺序
        fallback_providers = [
            CloudProvider.DEEPSEEK,  # DeepSeek（最便宜）
            CloudProvider.GOOGLE,     # Google Gemini
            CloudProvider.OPENAI,     # OpenAI
        ]
        
        # 移除当前提供商
        fallback_providers = [p for p in fallback_providers if p != self.provider]
        
        for provider in fallback_providers:
            try:
                logger.info(f"尝试备用提供商: {provider.value}")
                
                # 创建备用模型实例
                fallback_model = CloudModel(
                    provider=provider.value,
                    model_name=self.model_name,  # 使用相同模型名称或默认
                    api_key=self.api_key,  # 可能需要不同的API密钥
                    base_url=None,  # 使用默认URL
                    timeout=self.timeout,
                    max_retries=2  # 备用提供商重试次数更少
                )
                
                # 尝试生成
                result = await fallback_model.generate(messages, **kwargs)
                
                if result and len(result.strip()) > 0:
                    logger.info(f"备用提供商 {provider.value} 生成成功")
                    return result
                    
            except Exception as e:
                logger.debug(f"备用提供商 {provider.value} 失败: {e}")
                continue
        
        return None
    
    async def generate_stream(self, messages: List[Dict[str, str]], **kwargs):
        """
        流式生成回复（用于实时显示）
        
        Args:
            messages: 对话消息列表
            **kwargs: 额外参数
        
        Yields:
            生成的文本片段
        """
        try:
            await self._ensure_session()
            
            # 设置流式传输
            kwargs["stream"] = True
            
            # 构建请求
            url = self._build_request_url()
            headers = self._build_request_headers()
            payload = self._build_request_payload(messages, **kwargs)
            
            async with self.session.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"流式API请求失败: {response.status} - {error_text}")
                    yield f"API请求失败: {error_text}"
                    return
                
                # 处理流式响应
                buffer = ""
                async for line in response.content:
                    if line:
                        line_text = line.decode('utf-8').strip()
                        
                        if line_text.startswith('data: '):
                            data_str = line_text[6:]
                            
                            if data_str == '[DONE]':
                                break
                            
                            try:
                                data = json.loads(data_str)
                                
                                # 根据提供商提取文本片段
                                if self.provider == CloudProvider.DEEPSEEK:
                                    if "choices" in data and len(data["choices"]) > 0:
                                        delta = data["choices"][0].get("delta", {})
                                        if "content" in delta:
                                            chunk = delta["content"]
                                            buffer += chunk
                                            yield chunk
                                
                                elif self.provider == CloudProvider.OPENAI:
                                    if "choices" in data and len(data["choices"]) > 0:
                                        delta = data["choices"][0].get("delta", {})
                                        if "content" in delta:
                                            chunk = delta["content"]
                                            buffer += chunk
                                            yield chunk
                                
                                elif self.provider == CloudProvider.ANTHROPIC:
                                    if "type" in data and data["type"] == "content_block_delta":
                                        if "delta" in data and "text" in data["delta"]:
                                            chunk = data["delta"]["text"]
                                            buffer += chunk
                                            yield chunk
                                
                                else:
                                    # 默认处理
                                    if "choices" in data:
                                        for choice in data["choices"]:
                                            if "delta" in choice and "content" in choice["delta"]:
                                                chunk = choice["delta"]["content"]
                                                buffer += chunk
                                                yield chunk
                            
                            except json.JSONDecodeError:
                                continue
                
                # 记录完整的响应
                logger.debug(f"流式响应完成，总长度: {len(buffer)} 字符")
                
        except Exception as e:
            logger.error(f"流式生成失败: {e}")
            yield f"流式生成失败: {str(e)}"
    
    async def test_connection(self) -> Dict[str, Any]:
        """测试API连接"""
        test_messages = [
            {"role": "user", "content": "你好，请回复'测试成功'"}
        ]
        
        start_time = time.time()
        
        try:
            result = await self.generate(test_messages, max_tokens=10)
            
            response_time = time.time() - start_time
            
            success = "测试成功" in result or len(result.strip()) > 0
            
            return {
                "success": success,
                "response_time": response_time,
                "response": result,
                "provider": self.provider.value,
                "model": self.model_name
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "provider": self.provider.value,
                "model": self.model_name
            }
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算成功率
        if stats["total_requests"] > 0:
            stats["success_rate"] = stats["successful_requests"] / stats["total_requests"]
        else:
            stats["success_rate"] = 0
        
        # 添加错误统计
        stats["errors"] = self.error_stats.copy()
        
        # 添加提供商信息
        stats["provider"] = self.provider.value
        stats["model"] = self.model_name
        
        return stats
    
    def reset_statistics(self):
        """重置统计信息"""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "total_tokens": 0,
            "total_cost": 0.0,
            "avg_response_time": 0.0,
            "last_request_time": None,
        }
        
        self.error_stats = {
            "timeout": 0,
            "network_error": 0,
            "api_error": 0,
            "rate_limit": 0,
            "authentication_error": 0,
        }
    
    async def close(self):
        """关闭会话"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def __del__(self):
        """析构函数，确保会话被关闭"""
        if self.session and not self.session.closed:
            asyncio.create_task(self.close())

# 工厂函数，用于创建云端模型实例
def create_cloud_model(config: Dict[str, Any]) -> CloudModel:
    """
    创建云端模型实例
    
    Args:
        config: 配置字典，包含provider, model_name, api_key等
    
    Returns:
        CloudModel实例
    """
    return CloudModel(
        provider=config.get("provider", "deepseek"),
        model_name=config.get("model_name"),
        api_key=config.get("api_key"),
        base_url=config.get("base_url"),
        api_version=config.get("api_version"),
        timeout=config.get("timeout", 30),
        max_retries=config.get("max_retries", 3)
    )

# 多提供商管理器
class MultiCloudManager:
    """多云端模型管理器"""
    
    def __init__(self, configs: List[Dict[str, Any]]):
        self.models: Dict[str, CloudModel] = {}
        self.active_model: Optional[str] = None
        
        # 创建模型实例
        for config in configs:
            try:
                model = create_cloud_model(config)
                model_id = f"{model.provider.value}_{model.model_name}"
                self.models[model_id] = model
                
                if self.active_model is None:
                    self.active_model = model_id
                    
            except Exception as e:
                logger.error(f"创建云端模型失败: {config.get('provider')} - {e}")
    
    async def generate(self, messages: List[Dict[str, str]], model_id: Optional[str] = None, **kwargs) -> str:
        """使用指定模型生成回复"""
        if not self.models:
            return "没有可用的云端模型"
        
        model_id = model_id or self.active_model
        
        if model_id not in self.models:
            # 使用第一个可用模型
            model_id = next(iter(self.models.keys()))
        
        model = self.models[model_id]
        
        try:
            return await model.generate(messages, **kwargs)
        except Exception as e:
            logger.error(f"模型 {model_id} 生成失败: {e}")
            
            # 尝试其他模型
            for alt_model_id, alt_model in self.models.items():
                if alt_model_id != model_id:
                    try:
                        logger.info(f"尝试备用模型: {alt_model_id}")
                        return await alt_model.generate(messages, **kwargs)
                    except Exception:
                        continue
            
            return "所有云端模型都失败了"
    
    def get_available_models(self) -> List[Dict[str, Any]]:
        """获取可用模型列表"""
        models_info = []
        
        for model_id, model in self.models.items():
            models_info.append({
                "id": model_id,
                "provider": model.provider.value,
                "model": model.model_name,
                "active": model_id == self.active_model,
                "stats": model.get_statistics()
            })
        
        return models_info
    
    def set_active_model(self, model_id: str) -> bool:
        """设置活动模型"""
        if model_id in self.models:
            self.active_model = model_id
            return True
        return False
    
    async def test_all_models(self) -> List[Dict[str, Any]]:
        """测试所有模型"""
        results = []
        
        for model_id, model in self.models.items():
            try:
                result = await model.test_connection()
                results.append({
                    "model_id": model_id,
                    **result
                })
            except Exception as e:
                results.append({
                    "model_id": model_id,
                    "success": False,
                    "error": str(e),
                    "provider": model.provider.value,
                    "model": model.model_name
                })
        
        return results
    
    async def close_all(self):
        """关闭所有模型"""
        for model in self.models.values():
            await model.close()
        
        self.models.clear()
        self.active_model = None