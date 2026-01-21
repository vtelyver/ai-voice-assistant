"""
性能分析工具
提供性能监控和调优功能
"""

import time
import asyncio
from typing import Dict, List, Any, Optional, Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import wraps
import statistics

@dataclass
class TimingRecord:
    """计时记录"""
    name: str
    start_time: float
    end_time: Optional[float] = None
    success: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def duration(self) -> float:
        """获取持续时间"""
        if self.end_time:
            return self.end_time - self.start_time
        return 0.0

class Timer:
    """计时器类"""
    
    def __init__(self, name: str = ""):
        self.name = name
        self.start_time = None
        self.end_time = None
        self.metadata = {}
    
    def __enter__(self):
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        if exc_type:
            self.metadata["error"] = str(exc_val)
            return False
        return True
    
    def start(self):
        """开始计时"""
        self.start_time = time.time()
        return self
    
    def stop(self):
        """停止计时"""
        self.end_time = time.time()
        return self
    
    @property
    def elapsed(self) -> float:
        """获取经过的时间"""
        if self.start_time is None:
            return 0.0
        if self.end_time is None:
            return time.time() - self.start_time
        return self.end_time - self.start_time
    
    def reset(self):
        """重置计时器"""
        self.start_time = None
        self.end_time = None
        self.metadata = {}
        return self

class Profiler:
    """性能分析器"""
    
    def __init__(self, name: str = "default"):
        self.name = name
        self.records: List[TimingRecord] = []
        self.current_records: Dict[str, TimingRecord] = {}
    
    @contextmanager
    def measure(self, name: str, **metadata):
        """测量代码块执行时间"""
        record = TimingRecord(
            name=name,
            start_time=time.time(),
            metadata=metadata
        )
        
        self.current_records[name] = record
        
        try:
            yield record
            record.success = True
        except Exception as e:
            record.success = False
            record.metadata["error"] = str(e)
            raise
        finally:
            record.end_time = time.time()
            self.records.append(record)
            del self.current_records[name]
    
    def start(self, name: str, **metadata) -> str:
        """开始测量"""
        record_id = f"{name}_{len(self.records)}"
        record = TimingRecord(
            name=name,
            start_time=time.time(),
            metadata=metadata
        )
        self.current_records[record_id] = record
        return record_id
    
    def stop(self, record_id: str, success: bool = True):
        """停止测量"""
        if record_id in self.current_records:
            record = self.current_records[record_id]
            record.end_time = time.time()
            record.success = success
            self.records.append(record)
            del self.current_records[record_id]
    
    def get_statistics(self, name: Optional[str] = None) -> Dict[str, Any]:
        """获取统计信息"""
        if name:
            filtered = [r for r in self.records if r.name == name]
        else:
            filtered = self.records
        
        if not filtered:
            return {
                "count": 0,
                "total_time": 0,
                "avg_time": 0,
                "min_time": 0,
                "max_time": 0,
                "success_rate": 0
            }
        
        durations = [r.duration for r in filtered]
        success_count = sum(1 for r in filtered if r.success)
        
        return {
            "count": len(filtered),
            "total_time": sum(durations),
            "avg_time": statistics.mean(durations) if durations else 0,
            "min_time": min(durations) if durations else 0,
            "max_time": max(durations) if durations else 0,
            "std_dev": statistics.stdev(durations) if len(durations) > 1 else 0,
            "success_rate": success_count / len(filtered),
            "success_count": success_count,
            "fail_count": len(filtered) - success_count
        }
    
    def get_recent_records(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取最近的记录"""
        recent = self.records[-limit:] if self.records else []
        return [
            {
                "name": r.name,
                "duration": r.duration,
                "success": r.success,
                "start_time": r.start_time,
                "end_time": r.end_time,
                "metadata": r.metadata
            }
            for r in recent
        ]
    
    def clear(self):
        """清除所有记录"""
        self.records.clear()
        self.current_records.clear()
    
    def export(self) -> Dict[str, Any]:
        """导出数据"""
        return {
            "name": self.name,
            "total_records": len(self.records),
            "statistics": self.get_statistics(),
            "recent_records": self.get_recent_records(20)
        }

class AsyncTimer:
    """异步计时器"""
    
    def __init__(self, name: str = ""):
        self.name = name
        self.start_time = None
        self.end_time = None
    
    async def __aenter__(self):
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()
        return False
    
    async def start(self):
        """开始计时"""
        self.start_time = asyncio.get_event_loop().time()
        return self
    
    async def stop(self):
        """停止计时"""
        self.end_time = asyncio.get_event_loop().time()
        return self
    
    @property
    def elapsed(self) -> float:
        """获取经过的时间"""
        if self.start_time is None:
            return 0.0
        if self.end_time is None:
            return asyncio.get_event_loop().time() - self.start_time
        return self.end_time - self.start_time

def timeit(func):
    """函数执行时间装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        
        print(f"{func.__name__} 执行时间: {end_time - start_time:.4f}秒")
        return result
    return wrapper

def async_timeit(func):
    """异步函数执行时间装饰器"""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start_time = asyncio.get_event_loop().time()
        result = await func(*args, **kwargs)
        end_time = asyncio.get_event_loop().time()
        
        print(f"{func.__name__} 执行时间: {end_time - start_time:.4f}秒")
        return result
    return wrapper

class ResourceMonitor:
    """资源监控器"""
    
    def __init__(self):
        import psutil
        self.psutil = psutil
    
    def get_cpu_usage(self) -> float:
        """获取CPU使用率"""
        return self.psutil.cpu_percent(interval=0.1)
    
    def get_memory_usage(self) -> Dict[str, Any]:
        """获取内存使用情况"""
        memory = self.psutil.virtual_memory()
        return {
            "total": memory.total,
            "available": memory.available,
            "used": memory.used,
            "percent": memory.percent,
            "free": memory.free
        }
    
    def get_disk_usage(self, path: str = "/") -> Dict[str, Any]:
        """获取磁盘使用情况"""
        disk = self.psutil.disk_usage(path)
        return {
            "total": disk.total,
            "used": disk.used,
            "free": disk.free,
            "percent": disk.percent
        }
    
    def get_process_info(self) -> Dict[str, Any]:
        """获取当前进程信息"""
        process = self.psutil.Process()
        
        with process.oneshot():
            return {
                "pid": process.pid,
                "name": process.name(),
                "status": process.status(),
                "cpu_percent": process.cpu_percent(),
                "memory_percent": process.memory_percent(),
                "memory_info": process.memory_info()._asdict(),
                "num_threads": process.num_threads(),
                "create_time": process.create_time()
            }
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """获取所有指标"""
        return {
            "cpu": self.get_cpu_usage(),
            "memory": self.get_memory_usage(),
            "disk": self.get_disk_usage(),
            "process": self.get_process_info(),
            "timestamp": time.time()
        }

# 全局性能分析器
profiler = Profiler("global")
resource_monitor = ResourceMonitor()