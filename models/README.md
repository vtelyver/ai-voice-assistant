# 模型目录

此目录包含AI语音助手所需的所有模型文件。

## 必需模型

### 1. 语音识别模型
- **Vosk中文小模型**: `vosk-model-small-zh-cn-0.22`
  - 大小: ~50MB
  - 用途: 离线语音识别
  - 下载: 自动下载或从 [官网](https://alphacephei.com/vosk/models) 下载

### 2. 语音合成模型
- **Piper中文语音**: `zh_CN-nannan-medium`
  - 大小: ~85MB
  - 用途: 离线语音合成
  - 下载: 自动下载

### 3. 对话模型
- **Qwen2.5-0.5B-Instruct**
  - 大小: ~1.1GB
  - 用途: 本地对话生成
  - 下载: 自动从HuggingFace下载

### 4. 唤醒词检测
- **Porcupine**
  - 大小: 较小
  - 用途: 离线唤醒词检测
  - 安装: `pip install pvporcupine`

## 可选模型

### 1. 大语音识别模型
- **Vosk中文大模型**: `vosk-model-cn-0.22`
  - 大小: ~300MB
  - 用途: 更准确的语音识别

### 2. Whisper模型
- **Whisper-tiny/base**
  - 大小: ~150-500MB
  - 用途: 备用语音识别引擎

## 目录结构


models/
├── vosk/
│ ├── zh-cn-small/ # Vosk中文小模型
│ └── zh-cn/ # Vosk中文大模型（可选）
├── piper/
│ └── zh-cn/ # Piper中文语音模型
├── qwen/
│ └── 0.5b/ # Qwen2.5-0.5B模型
├── whisper/ # Whisper模型（可选）
├── porcupine/ # Porcupine模型文件
├── download_models.py # 模型下载脚本
└── index.json # 模型索引文件


## 下载方式

### 自动下载（推荐）
```bash
# 下载所有必需模型
python models/download_models.py

# 下载特定类型的模型
python models/download_models.py --types vosk piper qwen

# 跳过空间检查
python models/download_models.py --skip-space-check
```

## 手动下载
如果自动下载失败，可以手动下载模型：

- Vosk模型:
```bash
wget https://alphacephei.com/vosk/models/vosk-model-small-zh-cn-0.22.zip
unzip vosk-model-small-zh-cn-0.22.zip -d models/vosk/zh-cn-small/
```
- Piper模型:
```bash
wget https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN-nannan-medium.onnx
wget https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN-nannan-medium.onnx.json
mkdir -p models/piper/zh-cn/
mv zh_CN-nannan-medium.* models/piper/zh-cn/
```

- Qwen模型:
```bash
git lfs install
git clone https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct models/qwen/0.5b
```

## 模型配置
模型路径在 configs/default.yaml 中配置：
```bash
asr:
  model: "models/vosk/zh-cn-small"
  
tts:
  model: "models/piper/zh-cn/zh_CN-nannan-medium.onnx"
  
local_model:
  path: "models/qwen/0.5b"
```
## 磁盘空间要求
最小配置: ~1.2GB

完整配置: ~2.0GB

建议预留: 3.0GB


## 更新模型
要更新模型，删除旧模型文件后重新运行下载脚本：
```bash
# 删除特定模型
rm -rf models/vosk/zh-cn-small/

# 重新下载
python models/download_models.py --types vosk
```
## 故障排除
1. 下载失败
检查网络连接

使用代理（如果需要）

尝试手动下载

2. 模型加载失败
检查文件完整性

验证文件权限

重新下载模型

3. 内存不足
使用较小的模型

增加交换空间

关闭其他应用程序

许可证
不同模型使用不同的许可证，请参考各自来源：

Vosk: Apache 2.0

Piper: MIT

Qwen: Tongyi Qianwen LICENSE

Whisper: MIT

Porcupine: Apache 2.0

## 二、配置文件

**configs/default.yaml**
```yaml
# AI语音助手 - 默认配置
# 适用于PC开发和测试

version: "1.0.0"
description: "默认配置 - PC开发环境"

# 系统设置
system:
  name: "AI语音助手"
  version: "1.0.0"
  log_level: "INFO"
  log_file: "logs/assistant.log"
  data_dir: "data"
  max_log_files: 10
  log_rotate_size: "10MB"

# 设备配置
device:
  type: "pc"  # pc, rpi, jetson, auto
  id: "default_pc"
  performance_mode: "balanced"  # balanced, performance, power_saving

# 音频配置
audio:
  sample_rate: 16000
  channels: 1
  chunk_size: 1024
  input_device: null  # 自动检测
  output_device: null # 自动检测
  vad_threshold: 0.5
  vad_silence_duration: 1.0
  noise_reduction: true
  echo_cancellation: true
  gain: 1.0

# 唤醒词配置
wake_word:
  enabled: true
  engine: "porcupine"  # porcupine, energy
  sensitivity: 0.7
  keywords:
    - "你好助手"
    - "智能助手"
    - "hey assistant"
  detection_timeout: 30
  cooldown_time: 2.0

# 语音识别配置
asr:
  engine: "vosk"  # vosk, whisper, cloud
  language: "zh-CN"
  model_path: "models/vosk/zh-cn-small"
  fallback_engine: "whisper"
  confidence_threshold: 0.5
  max_alternatives: 3
  enable_punctuation: true
  enable_diarization: false

# 语音合成配置
tts:
  engine: "piper"  # piper, system, cloud
  language: "zh-CN"
  speaker: "nannan"
  model_path: "models/piper/zh-cn/zh_CN-nannan-medium.onnx"
  speed: 1.0
  pitch: 1.0
  volume: 1.0
  fallback_engine: "system"

# AI模型配置
ai:
  mode: "hybrid"  # local, cloud, hybrid
  confidence_threshold: 0.7  # 低于此阈值使用云端模型
  
  # 本地模型配置
  local_model:
    name: "Qwen/Qwen2.5-0.5B-Instruct"
    path: "models/qwen/0.5b"
    max_tokens: 512
    temperature: 0.7
    top_p: 0.9
    enable_cache: true
    cache_size: 1000
  
  # 云端模型配置
  cloud_model:
    provider: "deepseek"  # deepseek, openai, anthropic, google
    model: "deepseek-chat"
    api_key: ""  # 在此填写API密钥
    base_url: "https://api.deepseek.com"
    timeout: 30
    max_retries: 3
    enable_fallback: true
  
  # 混合策略
  hybrid_strategy:
    enable_auto_switch: true
    min_local_confidence: 0.6
    force_cloud_keywords:
      - "详细回答"
      - "准确回答"
      - "重新回答"
      - "用大模型"

# 对话管理
conversation:
  max_history: 10
  system_prompt: |
    你是一个有帮助的AI助手。请用中文回答，回答要简洁明了。
    如果用户的问题需要详细解释，请提供清晰的步骤或说明。
    对于不确定的信息，请明确说明。
  context_window: 5
  enable_summarization: false
  enable_sentiment: false

# 技能系统
skills:
  enabled: true
  builtin_skills:
    - "time"
    - "calculator"
    - "system"
    - "help"
  custom_skills_dir: "skills"
  skill_timeout: 5

# Web接口
web:
  enabled: true
  api_port: 8000
  dashboard_port: 8001
  host: "0.0.0.0"
  enable_cors: true
  enable_authentication: false
  api_rate_limit: 100  # 每分钟请求数
  static_dir: "web/static"
  template_dir: "web/templates"

# 硬件配置（树莓派专用）
hardware:
  # LED配置
  led:
    enabled: false  # PC上默认禁用
    red_pin: 17
    green_pin: 27
    blue_pin: 22
    brightness: 0.5
  
  # 按钮配置
  buttons:
    enabled: false
    button1_pin: 5
    button2_pin: 6
    button3_pin: 13
    button4_pin: 19
  
  # 温度监控
  temperature:
    enabled: false
    warning_threshold: 70.0
    critical_threshold: 85.0
    check_interval: 30

# 性能优化
performance:
  max_workers: 4
  max_concurrent_tasks: 10
  enable_profiling: false
  profiling_output: "logs/profiler.json"
  memory_limit_mb: 1024
  cpu_limit: 0.8

# 隐私和安全
privacy:
  enable_audio_recording: false
  max_audio_storage_days: 7
  enable_data_encryption: false
  enable_anonymous_mode: false
  log_sensitive_data: false

# 更新和监控
update:
  check_for_updates: true
  check_interval_hours: 24
  auto_update: false
  backup_before_update: true

monitoring:
  enable_metrics: true
  metrics_port: 9090
  enable_health_checks: true
  health_check_interval: 60