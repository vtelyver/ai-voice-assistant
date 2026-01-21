#!/usr/bin/env python3
"""
模型下载脚本
自动下载项目所需的所有模型文件
"""

import os
import sys
import json
import shutil
import tarfile
import zipfile
import hashlib
from pathlib import Path
from typing import Dict, Optional
import requests
import tqdm
import platform

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
MODELS_DIR = PROJECT_ROOT / "models"

# 模型配置
MODEL_CONFIGS = {
    "vosk": {
        "chinese_small": {
            "url": "https://alphacephei.com/vosk/models/vosk-model-small-zh-cn-0.22.zip",
            "md5": "1a6a6d5b4e5e5f5d5c5b5a5958575655",
            "size_mb": 50,
            "files": ["am/final.mdl", "graph/words.txt", "conf/mfcc.conf"],
            "extract_to": "vosk/zh-cn-small",
            "required": True,
        },
        "chinese_big": {
            "url": "https://alphacephei.com/vosk/models/vosk-model-cn-0.22.zip",
            "md5": "2a2b2c2d2e2f2g2h2i2j2k2l2m2n2o2p",
            "size_mb": 300,
            "extract_to": "vosk/zh-cn",
            "required": False,
        }
    },
    "whisper": {
        "tiny": {
            "type": "huggingface",
            "repo": "openai/whisper-tiny",
            "files": ["pytorch_model.bin", "config.json", "vocab.json"],
            "required": True,
        },
        "base": {
            "type": "huggingface",
            "repo": "openai/whisper-base",
            "files": ["pytorch_model.bin", "config.json", "vocab.json"],
            "required": False,
        }
    },
    "piper": {
        "zh_nannan": {
            "url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN-nannan-medium.onnx",
            "md5": "3a3b3c3d3e3f3g3h3i3j3k3l3m3n3o3p",
            "size_mb": 85,
            "files": ["zh_CN-nannan-medium.onnx", "zh_CN-nannan-medium.onnx.json"],
            "config_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN-nannan-medium.onnx.json",
            "required": True,
            "extract_to": "piper/zh-cn",
        }
    },
    "qwen": {
        "0.5b": {
            "type": "huggingface",
            "repo": "Qwen/Qwen2.5-0.5B-Instruct",
            "files": [
                "pytorch_model.bin",
                "config.json",
                "tokenizer.json",
                "tokenizer_config.json",
                "generation_config.json"
            ],
            "size_mb": 1100,
            "required": True,
            "extract_to": "qwen/0.5b",
        }
    },
    "porcupine": {
        "wake_word": {
            "type": "ppn",
            "keywords": ["hey assistant", "智能助手", "小爱同学"],
            "required": True,
            "files": ["hey-assistant_linux.ppn", "hey-assistant_windows.ppn", "hey-assistant_mac.ppn"],
        }
    }
}

class ModelDownloader:
    """模型下载器"""
    
    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = models_dir
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建模型子目录
        for model_type in ["vosk", "whisper", "piper", "qwen", "porcupine"]:
            (self.models_dir / model_type).mkdir(parents=True, exist_ok=True)
    
    def calculate_md5(self, filepath: Path) -> str:
        """计算文件的MD5哈希值"""
        hash_md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def download_file(self, url: str, output_path: Path) -> bool:
        """
        下载文件
        
        Args:
            url: 下载URL
            output_path: 输出路径
        
        Returns:
            是否成功
        """
        try:
            # 发起请求
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            
            # 获取文件大小
            total_size = int(response.headers.get('content-length', 0))
            
            # 创建进度条
            progress_bar = tqdm.tqdm(
                total=total_size,
                unit='iB',
                unit_scale=True,
                desc=f"下载 {output_path.name}"
            )
            
            # 下载文件
            with open(output_path, 'wb') as f:
                for data in response.iter_content(chunk_size=8192):
                    size = f.write(data)
                    progress_bar.update(size)
            
            progress_bar.close()
            
            if total_size != 0 and progress_bar.n != total_size:
                print(f"下载不完整: {output_path.name}")
                return False
            
            return True
            
        except Exception as e:
            print(f"下载失败 {url}: {e}")
            if output_path.exists():
                output_path.unlink()
            return False
    
    def download_with_resume(self, url: str, output_path: Path) -> bool:
        """
        支持断点续传的下载
        
        Args:
            url: 下载URL
            output_path: 输出路径
        
        Returns:
            是否成功
        """
        try:
            # 检查是否已部分下载
            headers = {}
            if output_path.exists():
                downloaded_size = output_path.stat().st_size
                headers['Range'] = f'bytes={downloaded_size}-'
            
            response = requests.get(url, headers=headers, stream=True, timeout=30)
            
            # 处理不同的响应状态
            if response.status_code == 206:  # 部分内容
                mode = 'ab'
                total_size = int(response.headers.get('content-length', 0)) + downloaded_size
                initial = downloaded_size
            elif response.status_code == 200:  # 完整内容
                mode = 'wb'
                total_size = int(response.headers.get('content-length', 0))
                initial = 0
            else:
                response.raise_for_status()
                return False
            
            # 创建进度条
            progress_bar = tqdm.tqdm(
                total=total_size,
                initial=initial,
                unit='iB',
                unit_scale=True,
                desc=f"下载 {output_path.name}"
            )
            
            # 下载文件
            with open(output_path, mode) as f:
                for data in response.iter_content(chunk_size=8192):
                    size = f.write(data)
                    progress_bar.update(size)
            
            progress_bar.close()
            return True
            
        except Exception as e:
            print(f"断点续传下载失败 {url}: {e}")
            return False
    
    def extract_archive(self, archive_path: Path, extract_to: Path) -> bool:
        """
        解压文件
        
        Args:
            archive_path: 压缩文件路径
            extract_to: 解压目标目录
        
        Returns:
            是否成功
        """
        try:
            extract_to.mkdir(parents=True, exist_ok=True)
            
            if archive_path.suffix == '.zip':
                with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_to)
            elif archive_path.suffix in ['.tar', '.gz', '.bz2', '.xz']:
                mode = 'r'
                if archive_path.suffix == '.gz':
                    mode = 'r:gz'
                elif archive_path.suffix == '.bz2':
                    mode = 'r:bz2'
                elif archive_path.suffix == '.xz':
                    mode = 'r:xz'
                
                with tarfile.open(archive_path, mode) as tar_ref:
                    tar_ref.extractall(extract_to)
            else:
                print(f"不支持的压缩格式: {archive_path.suffix}")
                return False
            
            print(f"解压完成: {archive_path.name} -> {extract_to}")
            return True
            
        except Exception as e:
            print(f"解压失败 {archive_path}: {e}")
            return False
    
    def download_vosk_model(self, model_config: Dict) -> bool:
        """下载Vosk模型"""
        model_name = model_config.get("name", "unknown")
        url = model_config["url"]
        extract_to = self.models_dir / model_config["extract_to"]
        
        # 检查是否已存在
        if extract_to.exists() and any(extract_to.iterdir()):
            print(f"Vosk模型已存在: {model_name}")
            return True
        
        # 下载文件
        archive_path = self.models_dir / "temp" / f"vosk_{model_name}.zip"
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        
        print(f"开始下载Vosk模型: {model_name}")
        if not self.download_file(url, archive_path):
            return False
        
        # 解压文件
        print(f"解压Vosk模型: {model_name}")
        if not self.extract_archive(archive_path, extract_to):
            return False
        
        # 清理临时文件
        archive_path.unlink()
        
        # 验证文件
        required_files = model_config.get("files", [])
        if required_files:
            for file in required_files:
                if not (extract_to / file).exists():
                    print(f"缺少必需文件: {file}")
                    return False
        
        print(f"Vosk模型下载完成: {model_name}")
        return True
    
    def download_piper_model(self, model_config: Dict) -> bool:
        """下载Piper TTS模型"""
        model_name = model_config.get("name", "unknown")
        url = model_config["url"]
        extract_to = self.models_dir / model_config["extract_to"]
        
        # 检查是否已存在
        model_file = extract_to / "zh_CN-nannan-medium.onnx"
        config_file = extract_to / "zh_CN-nannan-medium.onnx.json"
        
        if model_file.exists() and config_file.exists():
            print(f"Piper模型已存在: {model_name}")
            return True
        
        # 下载模型文件
        print(f"开始下载Piper模型: {model_name}")
        if not self.download_file(url, model_file):
            return False
        
        # 下载配置文件
        config_url = model_config["config_url"]
        print(f"下载Piper配置文件")
        if not self.download_file(config_url, config_file):
            return False
        
        print(f"Piper模型下载完成: {model_name}")
        return True
    
    def download_huggingface_model(self, model_config: Dict) -> bool:
        """下载HuggingFace模型"""
        try:
            from huggingface_hub import snapshot_download
            
            repo_id = model_config["repo"]
            extract_to = self.models_dir / model_config.get("extract_to", repo_id.replace("/", "_"))
            
            # 检查是否已存在
            if extract_to.exists() and any(extract_to.iterdir()):
                print(f"HuggingFace模型已存在: {repo_id}")
                return True
            
            print(f"开始下载HuggingFace模型: {repo_id}")
            
            # 下载模型
            snapshot_download(
                repo_id=repo_id,
                local_dir=extract_to,
                local_dir_use_syms=False,
                ignore_patterns=["*.msgpack", "*.h5", "*.ot", "*.safetensors"],  # 忽略大文件
            )
            
            print(f"HuggingFace模型下载完成: {repo_id}")
            return True
            
        except ImportError:
            print("请安装 huggingface-hub: pip install huggingface-hub")
            return False
        except Exception as e:
            print(f"HuggingFace模型下载失败: {e}")
            return False
    
    def setup_porcupine(self, model_config: Dict) -> bool:
        """设置Porcupine唤醒词"""
        try:
            import pvporcupine
            
            # 检查Porcupine是否可用
            keywords = model_config.get("keywords", ["hey assistant"])
            
            print("测试Porcupine唤醒词检测...")
            
            # 尝试创建Porcupine实例
            porcupine = pvporcupine.create(
                keywords=keywords,
                sensitivities=[0.5] * len(keywords)
            )
            
            # 测试通过
            porcupine.delete()
            print("Porcupine设置完成")
            return True
            
        except ImportError:
            print("Porcupine未安装，跳过唤醒词设置")
            print("安装命令: pip install pvporcupine")
            return False
        except Exception as e:
            print(f"Porcupine设置失败: {e}")
            return False
    
    def download_all(self, model_types: Optional[list] = None) -> bool:
        """
        下载所有模型
        
        Args:
            model_types: 要下载的模型类型列表，None表示下载所有
        
        Returns:
            是否全部成功
        """
        all_success = True
        
        print("=" * 60)
        print("AI语音助手 - 模型下载工具")
        print("=" * 60)
        
        # 检查磁盘空间
        total_size_mb = sum(
            config.get("size_mb", 0)
            for model_type_configs in MODEL_CONFIGS.values()
            for config in model_type_configs.values()
            if config.get("required", False)
        )
        
        print(f"预计需要空间: {total_size_mb} MB")
        print()
        
        # 下载Vosk模型
        if model_types is None or "vosk" in model_types:
            print(">>> 下载Vosk语音识别模型")
            for model_name, config in MODEL_CONFIGS["vosk"].items():
                if config.get("required", False):
                    if not self.download_vosk_model({**config, "name": model_name}):
                        all_success = False
                        print(f"Vosk模型下载失败: {model_name}")
            print()
        
        # 下载Piper模型
        if model_types is None or "piper" in model_types:
            print(">>> 下载Piper语音合成模型")
            for model_name, config in MODEL_CONFIGS["piper"].items():
                if config.get("required", False):
                    if not self.download_piper_model({**config, "name": model_name}):
                        all_success = False
                        print(f"Piper模型下载失败: {model_name}")
            print()
        
        # 下载Qwen模型
        if model_types is None or "qwen" in model_types:
            print(">>> 下载Qwen本地对话模型")
            for model_name, config in MODEL_CONFIGS["qwen"].items():
                if config.get("required", False):
                    if not self.download_huggingface_model({**config, "name": model_name}):
                        all_success = False
                        print(f"Qwen模型下载失败: {model_name}")
            print()
        
        # 设置Porcupine
        if model_types is None or "porcupine" in model_types:
            print(">>> 设置Porcupine唤醒词")
            for model_name, config in MODEL_CONFIGS["porcupine"].items():
                if config.get("required", False):
                    if not self.setup_porcupine(config):
                        all_success = False
                        print(f"Porcupine设置失败: {model_name}")
            print()
        
        # 创建模型索引文件
        self.create_model_index()
        
        if all_success:
            print("✓ 所有模型下载完成!")
        else:
            print("⚠ 部分模型下载失败，请检查网络连接后重试")
        
        return all_success
    
    def create_model_index(self):
        """创建模型索引文件"""
        index_file = self.models_dir / "index.json"
        
        index_data = {
            "version": "1.0.0",
            "last_updated": datetime.now().isoformat(),
            "models": {}
        }
        
        # 遍历模型目录，记录存在的模型
        for model_type in MODEL_CONFIGS.keys():
            model_type_dir = self.models_dir / model_type
            if model_type_dir.exists():
                index_data["models"][model_type] = {
                    "path": str(model_type_dir.relative_to(self.models_dir)),
                    "exists": True,
                    "files": []
                }
                
                # 记录文件
                for file_path in model_type_dir.rglob("*"):
                    if file_path.is_file():
                        rel_path = file_path.relative_to(model_type_dir)
                        index_data["models"][model_type]["files"].append(str(rel_path))
        
        # 保存索引
        with open(index_file, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, indent=2, ensure_ascii=False)
        
        print(f"模型索引已创建: {index_file}")
    
    def check_disk_space(self, required_mb: int) -> bool:
        """检查磁盘空间"""
        try:
            import shutil
            
            # 获取磁盘使用情况
            total, used, free = shutil.disk_usage(self.models_dir)
            free_mb = free / (1024 * 1024)
            
            print(f"磁盘空间: 总共 {total/(1024**3):.1f}GB, "
                  f"已用 {used/(1024**3):.1f}GB, "
                  f"可用 {free_mb:.0f}MB")
            
            if free_mb < required_mb * 1.2:  # 留出20%缓冲空间
                print(f"⚠ 警告: 可用空间不足，需要 {required_mb}MB，只有 {free_mb:.0f}MB")
                return False
            
            return True
            
        except:
            return True  # 如果无法检查，假设空间足够
    
    def cleanup_temp_files(self):
        """清理临时文件"""
        temp_dir = self.models_dir / "temp"
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
            print("临时文件已清理")

def main():
    """主函数"""
    import argparse
    from datetime import datetime
    
    parser = argparse.ArgumentParser(description="下载AI语音助手所需模型")
    parser.add_argument(
        "--types",
        nargs="+",
        choices=["vosk", "whisper", "piper", "qwen", "porcupine", "all"],
        default=["all"],
        help="要下载的模型类型"
    )
    parser.add_argument(
        "--skip-space-check",
        action="store_true",
        help="跳过磁盘空间检查"
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="下载后清理临时文件"
    )
    
    args = parser.parse_args()
    
    # 处理模型类型参数
    if "all" in args.types:
        model_types = None
    else:
        model_types = args.types
    
    # 创建下载器
    downloader = ModelDownloader()
    
    # 检查磁盘空间
    if not args.skip_space_check:
        total_size_mb = 1500  # 预估总大小
        if not downloader.check_disk_space(total_size_mb):
            response = input("磁盘空间可能不足，是否继续？(y/N): ")
            if response.lower() != 'y':
                print("下载已取消")
                return
    
    # 开始下载
    start_time = datetime.now()
    success = downloader.download_all(model_types)
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # 清理临时文件
    if args.cleanup:
        downloader.cleanup_temp_files()
    
    # 显示结果
    print("\n" + "=" * 60)
    print(f"总耗时: {elapsed:.1f}秒")
    
    if success:
        print("✅ 模型下载完成!")
        print("\n下一步:")
        print("1. 配置API密钥: 编辑 .env 文件")
        print("2. 启动助手: python -m src.main")
        print("3. 访问Web界面: http://localhost:8001")
    else:
        print("❌ 模型下载失败")
        print("\n故障排除:")
        print("1. 检查网络连接")
        print("2. 确保有足够的磁盘空间")
        print("3. 手动下载模型文件到 models/ 目录")
        sys.exit(1)

if __name__ == "__main__":
    main()