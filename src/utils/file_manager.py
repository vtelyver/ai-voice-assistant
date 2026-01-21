"""
文件管理工具
提供文件操作和数据处理功能
"""

import json
import pickle
import csv
import yaml
import os
import shutil
import tempfile
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, BinaryIO, TextIO
from datetime import datetime
import aiofiles
import asyncio
import zipfile

class FileManager:
    """文件管理器"""
    
    def __init__(self, base_dir: str = "."):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
    
    def resolve_path(self, *paths: str) -> Path:
        """解析路径"""
        return self.base_dir.joinpath(*paths)
    
    # =============== 同步文件操作 ===============
    
    def read_text(self, *paths: str, encoding: str = "utf-8") -> str:
        """读取文本文件"""
        file_path = self.resolve_path(*paths)
        with open(file_path, 'r', encoding=encoding) as f:
            return f.read()
    
    def write_text(self, content: str, *paths: str, encoding: str = "utf-8"):
        """写入文本文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding=encoding) as f:
            f.write(content)
    
    def read_json(self, *paths: str, encoding: str = "utf-8") -> Any:
        """读取JSON文件"""
        file_path = self.resolve_path(*paths)
        with open(file_path, 'r', encoding=encoding) as f:
            return json.load(f)
    
    def write_json(self, data: Any, *paths: str, indent: int = 2, encoding: str = "utf-8"):
        """写入JSON文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding=encoding) as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
    
    def read_yaml(self, *paths: str, encoding: str = "utf-8") -> Any:
        """读取YAML文件"""
        file_path = self.resolve_path(*paths)
        with open(file_path, 'r', encoding=encoding) as f:
            return yaml.safe_load(f)
    
    def write_yaml(self, data: Any, *paths: str, encoding: str = "utf-8"):
        """写入YAML文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding=encoding) as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
    
    def read_csv(self, *paths: str, encoding: str = "utf-8") -> List[Dict[str, Any]]:
        """读取CSV文件"""
        file_path = self.resolve_path(*paths)
        with open(file_path, 'r', encoding=encoding) as f:
            reader = csv.DictReader(f)
            return list(reader)
    
    def write_csv(self, data: List[Dict[str, Any]], *paths: str, fieldnames: Optional[List[str]] = None, 
                  encoding: str = "utf-8"):
        """写入CSV文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        if fieldnames is None and data:
            fieldnames = list(data[0].keys())
        
        with open(file_path, 'w', encoding=encoding, newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)
    
    def read_binary(self, *paths: str) -> bytes:
        """读取二进制文件"""
        file_path = self.resolve_path(*paths)
        with open(file_path, 'rb') as f:
            return f.read()
    
    def write_binary(self, data: bytes, *paths: str):
        """写入二进制文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'wb') as f:
            f.write(data)
    
    def read_pickle(self, *paths: str) -> Any:
        """读取Pickle文件"""
        file_path = self.resolve_path(*paths)
        with open(file_path, 'rb') as f:
            return pickle.load(f)
    
    def write_pickle(self, data: Any, *paths: str):
        """写入Pickle文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'wb') as f:
            pickle.dump(data, f)
    
    # =============== 异步文件操作 ===============
    
    async def async_read_text(self, *paths: str, encoding: str = "utf-8") -> str:
        """异步读取文本文件"""
        file_path = self.resolve_path(*paths)
        async with aiofiles.open(file_path, 'r', encoding=encoding) as f:
            return await f.read()
    
    async def async_write_text(self, content: str, *paths: str, encoding: str = "utf-8"):
        """异步写入文本文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        async with aiofiles.open(file_path, 'w', encoding=encoding) as f:
            await f.write(content)
    
    async def async_read_json(self, *paths: str, encoding: str = "utf-8") -> Any:
        """异步读取JSON文件"""
        content = await self.async_read_text(*paths, encoding=encoding)
        return json.loads(content)
    
    async def async_write_json(self, data: Any, *paths: str, indent: int = 2, encoding: str = "utf-8"):
        """异步写入JSON文件"""
        content = json.dumps(data, ensure_ascii=False, indent=indent)
        await self.async_write_text(content, *paths, encoding=encoding)
    
    async def async_read_binary(self, *paths: str) -> bytes:
        """异步读取二进制文件"""
        file_path = self.resolve_path(*paths)
        async with aiofiles.open(file_path, 'rb') as f:
            return await f.read()
    
    async def async_write_binary(self, data: bytes, *paths: str):
        """异步写入二进制文件"""
        file_path = self.resolve_path(*paths)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(data)
    
    # =============== 文件管理 ===============
    
    def exists(self, *paths: str) -> bool:
        """检查文件或目录是否存在"""
        return self.resolve_path(*paths).exists()
    
    def is_file(self, *paths: str) -> bool:
        """检查是否为文件"""
        return self.resolve_path(*paths).is_file()
    
    def is_dir(self, *paths: str) -> bool:
        """检查是否为目录"""
        return self.resolve_path(*paths).is_dir()
    
    def list_files(self, *paths: str, pattern: str = "*") -> List[Path]:
        """列出文件"""
        dir_path = self.resolve_path(*paths)
        if dir_path.is_dir():
            return sorted(dir_path.glob(pattern))
        return []
    
    def list_dirs(self, *paths: str) -> List[Path]:
        """列出目录"""
        dir_path = self.resolve_path(*paths)
        if dir_path.is_dir():
            return sorted([p for p in dir_path.iterdir() if p.is_dir()])
        return []
    
    def create_dir(self, *paths: str):
        """创建目录"""
        dir_path = self.resolve_path(*paths)
        dir_path.mkdir(parents=True, exist_ok=True)
    
    def delete(self, *paths: str):
        """删除文件或目录"""
        path = self.resolve_path(*paths)
        if path.exists():
            if path.is_file():
                path.unlink()
            else:
                shutil.rmtree(path)
    
    def copy(self, source: str, destination: str):
        """复制文件或目录"""
        src_path = self.resolve_path(source)
        dst_path = self.resolve_path(destination)
        
        if src_path.is_file():
            shutil.copy2(src_path, dst_path)
        else:
            shutil.copytree(src_path, dst_path, dirs_exist_ok=True)
    
    def move(self, source: str, destination: str):
        """移动文件或目录"""
        src_path = self.resolve_path(source)
        dst_path = self.resolve_path(destination)
        shutil.move(src_path, dst_path)
    
    def get_size(self, *paths: str) -> int:
        """获取文件大小（字节）"""
        path = self.resolve_path(*paths)
        if path.is_file():
            return path.stat().st_size
        elif path.is_dir():
            total = 0
            for file_path in path.rglob("*"):
                if file_path.is_file():
                    total += file_path.stat().st_size
            return total
        return 0
    
    def get_hash(self, *paths: str, algorithm: str = "md5") -> str:
        """计算文件哈希值"""
        path = self.resolve_path(*paths)
        if not path.is_file():
            return ""
        
        hash_func = hashlib.new(algorithm)
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_func.update(chunk)
        
        return hash_func.hexdigest()
    
    def get_file_info(self, *paths: str) -> Dict[str, Any]:
        """获取文件信息"""
        path = self.resolve_path(*paths)
        
        if not path.exists():
            return {}
        
        stat = path.stat()
        
        return {
            "path": str(path),
            "name": path.name,
            "stem": path.stem,
            "suffix": path.suffix,
            "size": stat.st_size,
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "accessed": datetime.fromtimestamp(stat.st_atime).isoformat(),
            "is_file": path.is_file(),
            "is_dir": path.is_dir(),
            "hash_md5": self.get_hash(*paths) if path.is_file() else ""
        }
    
    # =============== 特殊功能 ===============
    
    def create_temp_file(self, suffix: str = "", prefix: str = "tmp") -> Path:
        """创建临时文件"""
        temp_dir = self.base_dir / "temp"
        temp_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}_{os.urandom(4).hex()}{suffix}"
        
        return temp_dir / filename
    
    def compress(self, source: str, destination: str):
        """压缩文件或目录"""
        src_path = self.resolve_path(source)
        dst_path = self.resolve_path(destination)
        
        with zipfile.ZipFile(dst_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            if src_path.is_file():
                zipf.write(src_path, src_path.name)
            else:
                for file_path in src_path.rglob("*"):
                    if file_path.is_file():
                        arcname = file_path.relative_to(src_path)
                        zipf.write(file_path, arcname)
    
    def extract(self, source: str, destination: str):
        """解压文件"""
        src_path = self.resolve_path(source)
        dst_path = self.resolve_path(destination)
        
        with zipfile.ZipFile(src_path, 'r') as zipf:
            zipf.extractall(dst_path)
    
    def find_files(self, pattern: str, *paths: str) -> List[Path]:
        """查找文件"""
        dir_path = self.resolve_path(*paths)
        return sorted(dir_path.rglob(pattern))
    
    def find_files_by_content(self, search_text: str, *paths: str, 
                              case_sensitive: bool = False) -> List[Dict[str, Any]]:
        """根据内容查找文件"""
        results = []
        dir_path = self.resolve_path(*paths)
        
        if not case_sensitive:
            search_text = search_text.lower()
        
        for file_path in dir_path.rglob("*"):
            if file_path.is_file():
                try:
                    content = self.read_text(file_path.relative_to(self.base_dir))
                    
                    if not case_sensitive:
                        content = content.lower()
                    
                    if search_text in content:
                        results.append({
                            "file": str(file_path.relative_to(self.base_dir)),
                            "matches": content.count(search_text)
                        })
                except:
                    continue
        
        return results

# 全局文件管理器
file_manager = FileManager()

# 工具函数
def save_json(data: Any, filepath: str, indent: int = 2):
    """保存JSON数据"""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)

def load_json(filepath: str) -> Any:
    """加载JSON数据"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

async def async_save_json(data: Any, filepath: str, indent: int = 2):
    """异步保存JSON数据"""
    async with aiofiles.open(filepath, 'w', encoding='utf-8') as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=indent))

async def async_load_json(filepath: str) -> Any:
    """异步加载JSON数据"""
    async with aiofiles.open(filepath, 'r', encoding='utf-8') as f:
        content = await f.read()
        return json.loads(content)

def ensure_dir(filepath: str):
    """确保目录存在"""
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)

def get_file_extension(filepath: str) -> str:
    """获取文件扩展名"""
    return Path(filepath).suffix.lower()

def get_file_size_human(filepath: str) -> str:
    """获取人类可读的文件大小"""
    size = Path(filepath).stat().st_size
    
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.1f}{unit}"
        size /= 1024.0
    
    return f"{size:.1f}PB"

def get_unique_filename(filepath: str) -> str:
    """获取唯一的文件名"""
    path = Path(filepath)
    
    if not path.exists():
        return filepath
    
    counter = 1
    while True:
        new_path = path.parent / f"{path.stem}_{counter}{path.suffix}"
        if not new_path.exists():
            return str(new_path)
        counter += 1