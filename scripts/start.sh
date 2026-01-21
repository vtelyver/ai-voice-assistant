#!/bin/bash
# 启动脚本

set -e  # 遇到错误退出

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 显示帮助
show_help() {
    echo "AI语音助手 - 启动脚本"
    echo ""
    echo "用法: ./scripts/start.sh [选项]"
    echo ""
    echo "选项:"
    echo "  -h, --help          显示帮助信息"
    echo "  -c, --config FILE   指定配置文件 (默认: configs/default.yaml)"
    echo "  -d, --debug         启用调试模式"
    echo "  -w, --web-only      只启动Web界面"
    echo "  -n, --no-wake-word  禁用唤醒词"
    echo "  -m, --model TYPE    强制模型类型 (local/cloud/hybrid)"
    echo "  -l, --log FILE      指定日志文件"
    echo "  --device TYPE       设备类型 (pc/rpi/jetson/auto)"
    echo "  --port PORT         Web API端口 (默认: 8000)"
    echo ""
    echo "示例:"
    echo "  ./scripts/start.sh                     # 默认启动"
    echo "  ./scripts/start.sh -c configs/rpi.yaml # 使用树莓派配置"
    echo "  ./scripts/start.sh --debug             # 调试模式"
    echo "  ./scripts/start.sh --web-only          # 只启动Web界面"
}

# 检查虚拟环境
check_venv() {
    if [ ! -d "venv" ]; then
        log_error "虚拟环境不存在"
        echo "请先运行: ./scripts/setup_pc.sh 或 ./scripts/setup_rpi.sh"
        exit 1
    fi
    
    # 激活虚拟环境
    if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" ]]; then
        # Windows (Git Bash)
        source venv/Scripts/activate
    else
        # Linux/Mac
        source venv/bin/activate
    fi
    
    # 检查Python包
    if ! python -c "import src" 2>/dev/null; then
        log_error "项目包未安装"
        echo "请安装依赖: pip install -e ."
        exit 1
    fi
}

# 检查配置文件
check_config() {
    local config_file="$1"
    
    if [ ! -f "$config_file" ]; then
        log_warning "配置文件不存在: $config_file"
        
        # 尝试使用默认配置
        if [ -f "configs/default.yaml" ]; then
            log_info "使用默认配置: configs/default.yaml"
            echo "configs/default.yaml"
        else
            log_error "没有可用的配置文件"
            echo "请创建配置文件或运行设置脚本"
            exit 1
        fi
    else
        echo "$config_file"
    fi
}

# 检查模型文件
check_models() {
    log_info "检查模型文件..."
    
    local missing_models=()
    
    # 检查Vosk模型
    if [ ! -d "models/vosk/zh-cn-small" ]; then
        missing_models+=("Vosk中文小模型")
    fi
    
    # 检查Piper模型
    if [ ! -f "models/piper/zh-cn/zh_CN-nannan-medium.onnx" ]; then
        missing_models+=("Piper中文语音模型")
    fi
    
    # 检查Qwen模型
    if [ ! -d "models/qwen/0.5b" ]; then
        missing_models+=("Qwen本地对话模型")
    fi
    
    if [ ${#missing_models[@]} -gt 0 ]; then
        log_warning "缺少以下模型文件:"
        for model in "${missing_models[@]}"; do
            echo "  - $model"
        done
        
        read -p "是否现在下载? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            log_info "开始下载模型..."
            python models/download_models.py
        else
            log_warning "缺少模型文件，某些功能可能无法使用"
            read -p "是否继续启动? (y/N): " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Yy]$ ]]; then
                exit 0
            fi
        fi
    else
        log_success "模型文件完整"
    fi
}

# 检查音频设备
check_audio() {
    log_info "检查音频设备..."
    
    if python -c "
import sounddevice as sd
try:
    devices = sd.query_devices()
    input_devices = [d for d in devices if d['max_input_channels'] > 0]
    output_devices = [d for d in devices if d['max_output_channels'] > 0]
    
    print('输入设备:')
    for dev in input_devices[:3]:  # 只显示前3个
        print(f'  {dev[\"name\"]}')
    
    print('输出设备:')
    for dev in output_devices[:3]:  # 只显示前3个
        print(f'  {dev[\"name\"]}')
    
    if not input_devices:
        print('警告: 未找到输入设备')
    if not output_devices:
        print('警告: 未找到输出设备')
        
except Exception as e:
    print(f'音频设备检查失败: {e}')
" 2>/dev/null; then
        log_success "音频设备检查完成"
    else
        log_warning "音频设备检查失败"
    fi
}

# 检查端口占用
check_ports() {
    local api_port=$1
    local dashboard_port=$((api_port + 1))
    
    log_info "检查端口占用..."
    
    local api_in_use=0
    local dashboard_in_use=0
    
    # 检查API端口
    if command -v lsof >/dev/null 2>&1; then
        if lsof -i:"$api_port" >/dev/null 2>&1; then
            api_in_use=1
            log_warning "API端口 $api_port 已被占用"
        fi
        
        if lsof -i:"$dashboard_port" >/dev/null 2>&1; then
            dashboard_in_use=1
            log_warning "Dashboard端口 $dashboard_port 已被占用"
        fi
    elif command -v netstat >/dev/null 2>&1; then
        if netstat -tuln 2>/dev/null | grep -q ":$api_port "; then
            api_in_use=1
            log_warning "API端口 $api_port 已被占用"
        fi
        
        if netstat -tuln 2>/dev/null | grep -q ":$dashboard_port "; then
            dashboard_in_use=1
            log_warning "Dashboard端口 $dashboard_port 已被占用"
        fi
    fi
    
    if [ $api_in_use -eq 1 ] || [ $dashboard_in_use -eq 1 ]; then
        read -p "是否尝试使用其他端口? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            # 寻找可用端口
            for port in {8002..8100}; do
                if ! lsof -i:"$port" >/dev/null 2>&1; then
                    api_port=$port
                    dashboard_port=$((port + 1))
                    if ! lsof -i:"$dashboard_port" >/dev/null 2>&1; then
                        log_info "使用端口: API=$api_port, Dashboard=$dashboard_port"
                        break
                    fi
                fi
            done
        fi
    fi
    
    echo "$api_port"
}

# 主函数
main() {
    # 默认参数
    CONFIG_FILE="configs/default.yaml"
    DEBUG_MODE=false
    WEB_ONLY=false
    NO_WAKE_WORD=false
    MODEL_TYPE=""
    LOG_FILE=""
    DEVICE_TYPE="auto"
    API_PORT=8000
    
    # 解析参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_help
                exit 0
                ;;
            -c|--config)
                CONFIG_FILE="$2"
                shift 2
                ;;
            -d|--debug)
                DEBUG_MODE=true
                shift
                ;;
            -w|--web-only)
                WEB_ONLY=true
                shift
                ;;
            -n|--no-wake-word)
                NO_WAKE_WORD=true
                shift
                ;;
            -m|--model)
                MODEL_TYPE="$2"
                shift 2
                ;;
            -l|--log)
                LOG_FILE="$2"
                shift 2
                ;;
            --device)
                DEVICE_TYPE="$2"
                shift 2
                ;;
            --port)
                API_PORT="$2"
                shift 2
                ;;
            *)
                log_error "未知选项: $1"
                show_help
                exit 1
                ;;
        esac
    done
    
    # 显示启动信息
    echo "========================================"
    echo "AI语音助手 - 启动"
    echo "========================================"
    
    # 检查虚拟环境
    check_venv
    
    # 检查配置文件
    CONFIG_FILE=$(check_config "$CONFIG_FILE")
    log_info "使用配置文件: $CONFIG_FILE"
    
    # 检查模型文件
    check_models
    
    # 检查音频设备
    check_audio
    
    # 检查端口占用
    API_PORT=$(check_ports "$API_PORT")
    
    # 构建启动命令
    CMD="python -m src.main"
    CMD="$CMD --config \"$CONFIG_FILE\""
    
    if [ "$DEBUG_MODE" = true ]; then
        CMD="$CMD --debug"
    fi
    
    if [ "$WEB_ONLY" = true ]; then
        CMD="$CMD --web-only"
    fi
    
    if [ "$NO_WAKE_WORD" = true ]; then
        CMD="$CMD --no-wake-word"
    fi
    
    if [ -n "$MODEL_TYPE" ]; then
        CMD="$CMD --model \"$MODEL_TYPE\""
    fi
    
    if [ -n "$LOG_FILE" ]; then
        CMD="$CMD --log-file \"$LOG_FILE\""
    fi
    
    if [ "$DEVICE_TYPE" != "auto" ]; then
        CMD="$CMD --device \"$DEVICE_TYPE\""
    fi
    
    # 设置环境变量
    export AI_ASSISTANT_API_PORT="$API_PORT"
    
    # 显示启动信息
    log_info "启动命令: $CMD"
    echo ""
    log_info "Web接口: http://localhost:$API_PORT"
    log_info "控制台: http://localhost:$((API_PORT + 1))"
    echo ""
    log_info "按 Ctrl+C 停止"
    echo "========================================"
    
    # 执行命令
    eval "$CMD"
}

# 运行主函数
main "$@"