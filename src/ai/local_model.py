import torch
import asyncio
from typing import List, Dict, Optional
from transformers import AutoModelForCausalLM, AutoTokenizer
import threading
from concurrent.futures import ThreadPoolExecutor

class LocalModel:
    """本地小模型封装"""
    
    def __init__(
        self,
        model_name: str = "Qwen/Qwen2.5-0.5B-Instruct",
        max_tokens: int = 512,
        device: Optional[str] = None
    ):
        self.model_name = model_name
        self.max_tokens = max_tokens
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        
        self.model = None
        self.tokenizer = None
        self.is_loading = False
        self.is_loaded = False
        
        # 线程池用于异步处理
        self.executor = ThreadPoolExecutor(max_workers=1)
        
        # 预加载模型
        asyncio.create_task(self._preload_model())
    
    async def is_available(self) -> bool:
        """检查模型是否可用"""
        if not self.is_loaded and not self.is_loading:
            await self._load_model()
        return self.is_loaded
    
    async def generate(self, prompt: str) -> str:
        """生成回复"""
        if not await self.is_available():
            return "本地模型暂不可用"
        
        try:
            # 在线程池中运行，避免阻塞事件循环
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                self.executor,
                self._generate_sync,
                prompt
            )
            return response
        except Exception as e:
            print(f"本地模型生成失败: {e}")
            return "抱歉，本地模型处理时出错"
    
    def _generate_sync(self, prompt: str) -> str:
        """同步生成回复"""
        try:
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=512
            )
            
            if self.device == "cuda":
                inputs = {k: v.cuda() for k, v in inputs.items()}
            
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=self.max_tokens,
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.9,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id
                )
            
            response = self.tokenizer.decode(
                outputs[0][len(inputs["input_ids"][0]):],
                skip_special_tokens=True
            )
            
            return response.strip()
            
        except Exception as e:
            print(f"同步生成失败: {e}")
            raise
    
    async def _preload_model(self):
        """预加载模型"""
        if not self.is_loaded and not self.is_loading:
            await self._load_model()
    
    async def _load_model(self):
        """加载模型"""
        if self.is_loading or self.is_loaded:
            return
        
        self.is_loading = True
        
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                self._load_model_sync
            )
            self.is_loaded = True
            print(f"本地模型加载完成: {self.model_name}")
        except Exception as e:
            print(f"加载本地模型失败: {e}")
            self.is_loaded = False
        finally:
            self.is_loading = False
    
    def _load_model_sync(self):
        """同步加载模型"""
        print(f"开始加载本地模型: {self.model_name}")
        
        try:
            # 加载tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                trust_remote_code=True
            )
            
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # 加载模型
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map="auto" if self.device == "cuda" else None,
                trust_remote_code=True
            )
            
            if self.device == "cpu":
                self.model = self.model.to(self.device)
            
            self.model.eval()
            
        except Exception as e:
            print(f"同步加载模型失败: {e}")
            raise
    
    def unload(self):
        """卸载模型释放内存"""
        if self.model:
            del self.model
            del self.tokenizer
            self.model = None
            self.tokenizer = None
            self.is_loaded = False
            
            if self.device == "cuda":
                torch.cuda.empty_cache()
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            "name": self.model_name,
            "loaded": self.is_loaded,
            "device": self.device,
            "parameters": "0.5B" if "0.5B" in self.model_name else "unknown",
        }