"""
响应缓存
缓存AI响应以提高性能和减少API调用
"""

import asyncio
import json
import hashlib
import time
from typing import Optional, Any, Dict
from collections import OrderedDict
import pickle

from ..utils.logger import get_logger

logger = get_logger(__name__)

class ResponseCache:
    """响应缓存"""
    
    def __init__(self, max_size: int = 1000, ttl: int = 3600):
        """
        初始化响应缓存
        
        Args:
            max_size: 最大缓存条目数
            ttl: 缓存存活时间（秒）
        """
        self.max_size = max_size
        self.ttl = ttl
        
        # 使用OrderedDict实现LRU缓存
        self.cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        
        # 统计信息
        self.stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "evictions": 0,
            "expired": 0,
            "total_size": 0,
        }
    
    def _generate_key(self, data: Any) -> str:
        """
        生成缓存键
        
        Args:
            data: 要缓存的数据
        
        Returns:
            缓存键
        """
        # 将数据转换为JSON字符串
        try:
            json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        except:
            # 如果不能序列化为JSON，使用pickle
            json_str = pickle.dumps(data)
        
        # 生成MD5哈希
        return hashlib.md5(json_str.encode()).hexdigest()
    
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
        
        Returns:
            缓存的值，如果不存在或已过期则返回None
        """
        # 清理过期条目
        self._clean_expired()
        
        if key in self.cache:
            entry = self.cache[key]
            
            # 检查是否过期
            if time.time() - entry["timestamp"] <= self.ttl:
                # 更新访问时间（LRU）
                self.cache.move_to_end(key)
                
                # 更新统计
                self.stats["hits"] += 1
                
                logger.debug(f"缓存命中: {key}")
                return entry["value"]
            else:
                # 已过期，删除
                del self.cache[key]
                self.stats["expired"] += 1
                self.stats["total_size"] -= 1
        
        self.stats["misses"] += 1
        return None
    
    async def set(self, key: str, value: Any):
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 要缓存的值
        """
        # 清理过期条目
        self._clean_expired()
        
        # 检查缓存大小
        if len(self.cache) >= self.max_size:
            # 移除最旧的条目（LRU）
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
            self.stats["evictions"] += 1
            self.stats["total_size"] -= 1
        
        # 添加新条目
        self.cache[key] = {
            "value": value,
            "timestamp": time.time(),
            "size": len(str(value))
        }
        
        # 更新统计
        self.stats["sets"] += 1
        self.stats["total_size"] += 1
        
        logger.debug(f"缓存设置: {key}, 大小: {len(str(value))}")
    
    async def delete(self, key: str) -> bool:
        """
        删除缓存条目
        
        Args:
            key: 缓存键
        
        Returns:
            是否成功删除
        """
        if key in self.cache:
            entry_size = self.cache[key].get("size", 0)
            del self.cache[key]
            self.stats["total_size"] -= entry_size
            return True
        return False
    
    async def clear(self):
        """清空缓存"""
        self.cache.clear()
        self.stats["total_size"] = 0
        logger.info("缓存已清空")
    
    async def get_or_set(self, key: str, value_func, *args, **kwargs) -> Any:
        """
        获取缓存值，如果不存在则设置
        
        Args:
            key: 缓存键
            value_func: 用于生成值的函数
            *args, **kwargs: 传递给value_func的参数
        
        Returns:
            缓存的值
        """
        # 尝试获取缓存值
        cached = await self.get(key)
        if cached is not None:
            return cached
        
        # 生成新值
        if asyncio.iscoroutinefunction(value_func):
            value = await value_func(*args, **kwargs)
        else:
            value = value_func(*args, **kwargs)
        
        # 缓存新值
        await self.set(key, value)
        
        return value
    
    def _clean_expired(self):
        """清理过期条目"""
        current_time = time.time()
        keys_to_remove = []
        
        for key, entry in self.cache.items():
            if current_time - entry["timestamp"] > self.ttl:
                keys_to_remove.append(key)
        
        for key in keys_to_remove:
            entry_size = self.cache[key].get("size", 0)
            del self.cache[key]
            self.stats["expired"] += 1
            self.stats["total_size"] -= entry_size
        
        if keys_to_remove:
            logger.debug(f"清理了 {len(keys_to_remove)} 个过期缓存条目")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        
        # 计算命中率
        total_requests = stats["hits"] + stats["misses"]
        if total_requests > 0:
            stats["hit_rate"] = stats["hits"] / total_requests
        else:
            stats["hit_rate"] = 0
        
        # 添加缓存信息
        stats["current_size"] = len(self.cache)
        stats["max_size"] = self.max_size
        stats["ttl"] = self.ttl
        
        # 计算平均条目大小
        if stats["current_size"] > 0:
            total_size = sum(entry.get("size", 0) for entry in self.cache.values())
            stats["avg_entry_size"] = total_size / stats["current_size"]
        else:
            stats["avg_entry_size"] = 0
        
        return stats
    
    def save_to_file(self, filepath: str):
        """
        保存缓存到文件
        
        Args:
            filepath: 文件路径
        """
        try:
            # 清理过期条目
            self._clean_expired()
            
            # 准备数据
            data = {
                "max_size": self.max_size,
                "ttl": self.ttl,
                "stats": self.stats,
                "cache": dict(self.cache)
            }
            
            # 保存到文件
            with open(filepath, 'wb') as f:
                pickle.dump(data, f)
            
            logger.info(f"缓存已保存到: {filepath}")
            
        except Exception as e:
            logger.error(f"保存缓存失败: {e}")
    
    def load_from_file(self, filepath: str):
        """
        从文件加载缓存
        
        Args:
            filepath: 文件路径
        """
        try:
            with open(filepath, 'rb') as f:
                data = pickle.load(f)
            
            # 恢复配置
            self.max_size = data.get("max_size", self.max_size)
            self.ttl = data.get("ttl", self.ttl)
            self.stats = data.get("stats", self.stats.copy())
            
            # 恢复缓存数据
            cache_data = data.get("cache", {})
            self.cache = OrderedDict(cache_data)
            
            # 清理可能已过期的条目
            self._clean_expired()
            
            logger.info(f"缓存已从文件加载: {filepath}")
            
        except FileNotFoundError:
            logger.warning(f"缓存文件不存在: {filepath}")
        except Exception as e:
            logger.error(f"加载缓存失败: {e}")