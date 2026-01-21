#!/bin/bash
# PC开发环境设置脚本

set -e  # 遇到错误退出

echo "========================================"
echo "AI语音助手 - PC开发环境设置"
echo "========================================"

# 检查Python版本
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python版本: $PYTHON_VERSION"

if [[ "$PYTHON_VERSION" < "3.8" ]]; then
    echo "错误: 需要Python 3.8或更高版本"
    exit 1
fi

# 创建虚拟环境
echo -e "\n1. 创建虚拟环境..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "虚拟环境创建成功"
else
    echo "虚拟环境已存在"
fi

# 激活虚拟环境
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" ]]; then
    # Windows (Git Bash)
    source venv/Scripts/activate
else
    # Linux/Mac
    source venv/bin/activate
fi

# 升级pip
echo -e "\n2. 升级pip..."
pip install --upgrade pip

# 安装开发依赖
echo -e "\n3. 安装开发依赖..."
pip install -r requirements-dev.txt

# 创建必要目录
echo -e "\n4. 创建目录结构..."
mkdir -p logs
mkdir -p data/cache
mkdir -p data/conversations
mkdir -p data/uploads
mkdir -p models
mkdir -p sounds
mkdir -p configs

# 复制配置文件
echo -e "\n5. 复制配置文件..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "请编辑 .env 文件配置API密钥"
else
    echo ".env 文件已存在"
fi

if [ ! -f "configs/default.yaml" ]; then
    cp configs/default.yaml.example configs/default.yaml
else
    echo "默认配置文件已存在"
fi

# 下载测试音效
echo -e "\n6. 下载测试音效..."
if [ ! -f "sounds/wake.wav" ]; then
    echo "生成测试音效..."
    python -c "
import numpy as np
import soundfile as sf
import os

# 创建音效目录
os.makedirs('sounds', exist_ok=True)

# 生成唤醒音效（440Hz正弦波）
sample_rate = 16000
t = np.linspace(0, 0.5, int(0.5 * sample_rate), False)
tone = np.sin(2 * np.pi * 440 * t)
envelope = np.ones_like(t)
envelope[:1000] = np.linspace(0, 1, 1000)
envelope[-1000:] = np.linspace(1, 0, 1000)
wake_sound = tone * envelope * 0.5
sf.write('sounds/wake.wav', wake_sound, sample_rate)

# 生成错误音效（220Hz + 440Hz）
t = np.linspace(0, 0.3, int(0.3 * sample_rate), False)
tone1 = np.sin(2 * np.pi * 220 * t) * 0.3
tone2 = np.sin(2 * np.pi * 440 * t) * 0.2
envelope = np.ones_like(t)
envelope[:500] = np.linspace(0, 1, 500)
envelope[-500:] = np.linspace(1, 0, 500)
error_sound = (tone1 + tone2) * envelope * 0.5
sf.write('sounds/error.wav', error_sound, sample_rate)

# 生成启动音效
t = np.linspace(0, 1.0, int(1.0 * sample_rate), False)
frequencies = [261.63, 329.63, 392.00]  # C, E, G
startup_sound = np.zeros_like(t)
for i, freq in enumerate(frequencies):
    start_idx = i * 2000
    end_idx = start_idx + 2000
    if end_idx < len(t):
        segment = np.sin(2 * np.pi * freq * t[start_idx:end_idx]) * 0.3
        envelope = np.ones_like(segment)
        envelope[:500] = np.linspace(0, 1, 500)
        envelope[-500:] = np.linspace(1, 0, 500)
        startup_sound[start_idx:end_idx] = segment * envelope
sf.write('sounds/startup.wav', startup_sound, sample_rate)

print('测试音效生成完成')
"
else
    echo "测试音效已存在"
fi

# 检查音频设备
echo -e "\n7. 检查音频设备..."
python -c "
import sounddevice as sd
print('可用音频设备:')
devices = sd.query_devices()
for i, dev in enumerate(devices):
    print(f'  [{i}] {dev[\"name\"]}')
    if dev['max_input_channels'] > 0:
        print(f'     输入: {dev[\"max_input_channels\"]}通道, {dev[\"default_samplerate\"]}Hz')
    if dev['max_output_channels'] > 0:
        print(f'     输出: {dev[\"max_output_channels\"]}通道, {dev[\"default_samplerate\"]}Hz')
"

# 测试基本功能
echo -e "\n8. 测试基本功能..."
python -c "
import sys
print('测试Python环境...')

# 测试关键库
try:
    import numpy
    print('✓ numpy:', numpy.__version__)
except ImportError:
    print('✗ numpy 未安装')

try:
    import sounddevice
    print('✓ sounddevice:', sounddevice.__version__)
except ImportError:
    print('✗ sounddevice 未安装')

try:
    import aiohttp
    print('✓ aiohttp:', aiohttp.__version__)
except ImportError:
    print('✗ aiohttp 未安装')

try:
    import transformers
    print('✓ transformers:', transformers.__version__)
except ImportError:
    print('✗ transformers 未安装')

print('测试完成')
"

echo -e "\n========================================"
echo "设置完成！"
echo ""
echo "下一步操作："
echo "1. 编辑 .env 文件配置API密钥"
echo "2. 运行模型下载: python models/download_models.py"
echo "3. 启动助手: python -m src.main"
echo "4. 访问Web界面: http://localhost:8001"
echo ""
echo "常用命令："
echo "  ./scripts/start.sh           # 启动助手"
echo "  ./scripts/test_audio.sh      # 测试音频"
echo "  ./scripts/update_models.sh   # 更新模型"
echo "========================================"