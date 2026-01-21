#!/bin/bash
# 树莓派设置脚本

set -e  # 遇到错误退出

echo "========================================"
echo "AI语音助手 - 树莓派设置"
echo "========================================"

# 检查是否为树莓派
if [[ ! -f /proc/device-tree/model ]] || ! grep -q "Raspberry Pi" /proc/device-tree/model; then
    echo "警告: 这可能不是树莓派系统"
    read -p "是否继续? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# 检查Python版本
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python版本: $PYTHON_VERSION"

if [[ "$PYTHON_VERSION" < "3.8" ]]; then
    echo "错误: 需要Python 3.8或更高版本"
    echo "尝试升级Python..."
    sudo apt update
    sudo apt install -y python3.9 python3.9-venv
    PYTHON_VERSION=$(python3.9 --version 2>&1 | awk '{print $2}')
    echo "新Python版本: $PYTHON_VERSION"
fi

# 更新系统
echo -e "\n1. 更新系统..."
sudo apt update
sudo apt upgrade -y

# 安装系统依赖
echo -e "\n2. 安装系统依赖..."
sudo apt install -y \
    python3-pip \
    python3-venv \
    git \
    wget \
    curl \
    ffmpeg \
    portaudio19-dev \
    libasound2-dev \
    libjack-dev \
    libopus-dev \
    libsndfile1-dev \
    sox \
    libopenblas-dev \
    libatlas-base-dev \
    libhdf5-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    libjpeg-dev \
    libpng-dev \
    libfreetype6-dev

# 安装音频驱动（ReSpeaker 4麦克风阵列）
echo -e "\n3. 安装音频驱动..."
if [[ ! -f "/proc/device-tree/model" ]] || ! grep -q "Raspberry Pi" /proc/device-tree/model; then
    echo "跳过音频驱动安装（非树莓派）"
else
    echo "安装ReSpeaker音频驱动..."
    git clone https://github.com/respeaker/seeed-voicecard.git
    cd seeed-voicecard
    sudo ./install.sh
    cd ..
    rm -rf seeed-voicecard
    echo "音频驱动安装完成，需要重启"
fi

# 创建虚拟环境
echo -e "\n4. 创建虚拟环境..."
if [ ! -d "venv" ]; then
    python3 -m venv venv --system-site-packages
    echo "虚拟环境创建成功"
else
    echo "虚拟环境已存在"
fi

# 激活虚拟环境
source venv/bin/activate

# 升级pip
echo -e "\n5. 升级pip..."
pip install --upgrade pip

# 安装Python依赖（使用国内源加速）
echo -e "\n6. 安装Python依赖..."
pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/

# 安装树莓派特定依赖
echo -e "\n7. 安装树莓派特定依赖..."
pip install RPi.GPIO --index-url https://mirrors.aliyun.com/pypi/simple/

# 创建必要目录
echo -e "\n8. 创建目录结构..."
mkdir -p logs
mkdir -p data/cache
mkdir -p data/conversations
mkdir -p data/uploads
mkdir -p models
mkdir -p sounds
mkdir -p configs

# 复制配置文件
echo -e "\n9. 复制配置文件..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "请编辑 .env 文件配置API密钥"
fi

if [ ! -f "configs/rpi.yaml" ]; then
    if [ -f "configs/rpi.yaml.example" ]; then
        cp configs/rpi.yaml.example configs/rpi.yaml
    else
        cp configs/default.yaml configs/rpi.yaml
        echo "使用默认配置，请根据树莓派硬件调整"
    fi
fi

# 优化系统设置
echo -e "\n10. 优化系统设置..."

# 创建交换文件（如果内存较小）
MEMORY_TOTAL=$(free -m | awk '/^Mem:/{print $2}')
if [ $MEMORY_TOTAL -lt 2000 ]; then
    echo "内存较小 ($MEMORY_TOTAL MB)，创建交换文件..."
    sudo fallocate -l 1G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    echo "交换文件创建完成"
fi

# 禁用不必要的服务
echo "禁用不必要的服务..."
sudo systemctl disable bluetooth.service 2>/dev/null || true
sudo systemctl disable hciuart.service 2>/dev/null || true
sudo systemctl disable avahi-daemon.service 2>/dev/null || true

# 配置性能模式
echo "配置性能模式..."
if [ -f "/sys/devices/system/cpu/cpufreq/policy0/scaling_governor" ]; then
    echo "performance" | sudo tee /sys/devices/system/cpu/cpufreq/policy0/scaling_governor
fi

# 下载模型（可选）
echo -e "\n11. 下载模型（可选）..."
read -p "是否现在下载模型? 这需要较长时间和大量磁盘空间 (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "开始下载模型..."
    python models/download_models.py --types vosk piper qwen
else
    echo "跳过模型下载，稍后可以运行: python models/download_models.py"
fi

# 创建系统服务
echo -e "\n12. 创建系统服务..."
SERVICE_FILE="/etc/systemd/system/ai-assistant.service"

if [ ! -f "$SERVICE_FILE" ]; then
    sudo tee "$SERVICE_FILE" > /dev/null << EOF
[Unit]
Description=AI语音助手
After=network.target sound.target
Requires=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$(pwd)
Environment="PATH=$(pwd)/venv/bin"
ExecStart=$(pwd)/venv/bin/python -m src.main --config configs/rpi.yaml
Restart=always
RestartSec=10
StandardOutput=syslog
StandardError=syslog
SyslogIdentifier=ai-assistant

# 安全限制
ProtectSystem=strict
ReadWritePaths=$(pwd)/data $(pwd)/logs
PrivateTmp=true
NoNewPrivileges=true

# 资源限制
MemoryMax=800M
CPUQuota=80%

[Install]
WantedBy=multi-user.target
EOF

    echo "系统服务创建完成"
    
    # 启用服务
    sudo systemctl daemon-reload
    sudo systemctl enable ai-assistant
    echo "系统服务已启用"
    
    read -p "是否现在启动服务? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        sudo systemctl start ai-assistant
        echo "服务已启动"
        echo "查看日志: sudo journalctl -u ai-assistant -f"
    fi
else
    echo "系统服务已存在"
fi

echo -e "\n========================================"
echo "树莓派设置完成！"
echo ""
echo "重要提示："
echo "1. 如果安装了音频驱动，需要重启系统"
echo "2. 编辑 .env 文件配置API密钥"
echo "3. 编辑 configs/rpi.yaml 调整配置"
echo ""
echo "常用命令："
echo "  sudo systemctl start ai-assistant    # 启动服务"
echo "  sudo systemctl stop ai-assistant     # 停止服务"
echo "  sudo systemctl status ai-assistant   # 查看状态"
echo "  sudo journalctl -u ai-assistant -f   # 查看日志"
echo ""
echo "手动启动："
echo "  source venv/bin/activate"
echo "  python -m src.main --config configs/rpi.yaml"
echo "========================================"

# 询问是否重启
if [[ -f "/proc/device-tree/model" ]] && grep -q "Raspberry Pi" /proc/device-tree/model; then
    read -p "是否现在重启? (建议重启以使音频驱动生效) (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "重启系统..."
        sudo reboot
    fi
fi