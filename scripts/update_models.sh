#!/bin/bash
# 模型更新脚本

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

# 检查虚拟环境
check_venv() {
    if [ ! -d "venv" ]; then
        log_error "虚拟环境不存在"
        exit 1
    fi
    
    # 激活虚拟环境
    if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" ]]; then
        source venv/Scripts/activate
    else
        source venv/bin/activate
    fi
}

# 备份现有模型
backup_models() {
    local backup_dir="models_backup_$(date +%Y%m%d_%H%M%S)"
    
    log_info "备份现有模型到: $backup_dir"
    
    if [ -d "models" ] && [ "$(ls -A models 2>/dev/null)" ]; then
        mkdir -p "$backup_dir"
        cp -r models/* "$backup_dir/" 2>/dev/null || true
        log_success "模型备份完成"
    else
        log_warning "没有现有模型需要备份"
    fi
}

# 检查磁盘空间
check_disk_space() {
    local required_gb=2  # 需要2GB空间
    
    log_info "检查磁盘空间..."
    
    if command -v df >/dev/null 2>&1; then
        local available_gb=$(df -BG . | awk 'NR==2 {print $4}' | sed 's/G//')
        
        if [ "$available_gb" -lt "$required_gb" ]; then
            log_warning "可用空间不足: ${available_gb}GB < ${required_gb}GB"
            read -p "是否继续? (y/N): " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Yy]$ ]]; then
                exit 1
            fi
        else
            log_success "磁盘空间充足: ${available_gb}GB"
        fi
    else
        log_warning "无法检查磁盘空间"
    fi
}

# 更新特定模型
update_model_type() {
    local model_type=$1
    
    log_info "更新 $model_type 模型..."
    
    case $model_type in
        vosk)
            python models/download_models.py --types vosk
            ;;
        piper)
            python models/download_models.py --types piper
            ;;
        qwen)
            python models/download_models.py --types qwen
            ;;
        whisper)
            python models/download_models.py --types whisper
            ;;
        porcupine)
            python models/download_models.py --types porcupine
            ;;
        all)
            python models/download_models.py
            ;;
        *)
            log_error "未知的模型类型: $model_type"
            return 1
            ;;
    esac
}

# 验证模型完整性
verify_models() {
    log_info "验证模型完整性..."
    
    local missing_files=()
    
    # 检查必需模型文件
    if [ ! -d "models/vosk/zh-cn-small" ]; then
        missing_files+=("models/vosk/zh-cn-small")
    fi
    
    if [ ! -f "models/piper/zh-cn/zh_CN-nannan-medium.onnx" ]; then
        missing_files+=("models/piper/zh-cn/zh_CN-nannan-medium.onnx")
    fi
    
    if [ ! -f "models/piper/zh-cn/zh_CN-nannan-medium.onnx.json" ]; then
        missing_files+=("models/piper/zh-cn/zh_CN-nannan-medium.onnx.json")
    fi
    
    if [ ! -d "models/qwen/0.5b" ]; then
        missing_files+=("models/qwen/0.5b")
    fi
    
    if [ ${#missing_files[@]} -eq 0 ]; then
        log_success "所有必需模型文件完整"
        return 0
    else
        log_error "缺少以下模型文件:"
        for file in "${missing_files[@]}"; do
            echo "  - $file"
        done
        return 1
    fi
}

# 清理旧备份
cleanup_backups() {
    local keep_days=7
    
    log_info "清理旧备份（保留${keep_days}天）..."
    
    if [ -d "models_backup_"* ]; then
        find models_backup_* -maxdepth 0 -type d -mtime +$keep_days 2>/dev/null | while read -r backup; do
            log_info "删除旧备份: $backup"
            rm -rf "$backup"
        done
    fi
}

# 显示帮助
show_help() {
    echo "模型更新脚本"
    echo ""
    echo "用法: ./scripts/update_models.sh [选项]"
    echo ""
    echo "选项:"
    echo "  -h, --help          显示帮助信息"
    echo "  -t, --type TYPE     更新特定模型类型"
    echo "                      可选: vosk, piper, qwen, whisper, porcupine, all"
    echo "  -f, --force         强制更新（不询问确认）"
    echo "  -n, --no-backup     不创建备份"
    echo "  -c, --clean         更新后清理旧备份"
    echo "  --skip-space-check  跳过磁盘空间检查"
    echo ""
    echo "示例:"
    echo "  ./scripts/update_models.sh                 # 交互式更新所有模型"
    echo "  ./scripts/update_models.sh -t vosk         # 只更新Vosk模型"
    echo "  ./scripts/update_models.sh -t all -f       # 强制更新所有模型"
    echo "  ./scripts/update_models.sh --clean         # 更新并清理旧备份"
}

# 主函数
main() {
    # 默认参数
    MODEL_TYPE=""
    FORCE_UPDATE=false
    CREATE_BACKUP=true
    CLEANUP_BACKUPS=false
    SKIP_SPACE_CHECK=false
    
    # 解析参数
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_help
                exit 0
                ;;
            -t|--type)
                MODEL_TYPE="$2"
                shift 2
                ;;
            -f|--force)
                FORCE_UPDATE=true
                shift
                ;;
            -n|--no-backup)
                CREATE_BACKUP=false
                shift
                ;;
            -c|--clean)
                CLEANUP_BACKUPS=true
                shift
                ;;
            --skip-space-check)
                SKIP_SPACE_CHECK=true
                shift
                ;;
            *)
                log_error "未知选项: $1"
                show_help
                exit 1
                ;;
        esac
    done
    
    # 显示标题
    echo "========================================"
    echo "AI语音助手 - 模型更新"
    echo "========================================"
    
    # 检查虚拟环境
    check_venv
    
    # 检查磁盘空间
    if [ "$SKIP_SPACE_CHECK" = false ]; then
        check_disk_space
    fi
    
    # 如果没有指定模型类型，显示菜单
    if [ -z "$MODEL_TYPE" ]; then
        echo ""
        echo "选择要更新的模型类型:"
        echo "1. Vosk语音识别模型"
        echo "2. Piper语音合成模型"
        echo "3. Qwen对话模型"
        echo "4. Whisper语音识别模型"
        echo "5. Porcupine唤醒词模型"
        echo "6. 所有模型"
        echo "0. 退出"
        echo ""
        
        read -p "请选择 [0-6]: " choice
        
        case $choice in
            1) MODEL_TYPE="vosk" ;;
            2) MODEL_TYPE="piper" ;;
            3) MODEL_TYPE="qwen" ;;
            4) MODEL_TYPE="whisper" ;;
            5) MODEL_TYPE="porcupine" ;;
            6) MODEL_TYPE="all" ;;
            0) exit 0 ;;
            *)
                log_error "无效选择"
                exit 1
                ;;
        esac
    fi
    
    # 确认更新
    if [ "$FORCE_UPDATE" = false ]; then
        echo ""
        log_warning "即将更新 $MODEL_TYPE 模型"
        read -p "是否继续? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            log_info "更新已取消"
            exit 0
        fi
    fi
    
    # 创建备份
    if [ "$CREATE_BACKUP" = true ]; then
        backup_models
    fi
    
    # 更新模型
    update_model_type "$MODEL_TYPE"
    
    # 验证模型
    if verify_models; then
        log_success "模型更新完成"
    else
        log_error "模型更新失败，某些文件可能缺失"
        
        if [ "$CREATE_BACKUP" = true ]; then
            log_info "可以从备份恢复模型"
        fi
        
        exit 1
    fi
    
    # 清理旧备份
    if [ "$CLEANUP_BACKUPS" = true ]; then
        cleanup_backups
    fi
    
    echo ""
    log_success "✅ 模型更新完成！"
    echo ""
    echo "下一步:"
    echo "1. 重启AI语音助手以使新模型生效"
    echo "2. 运行测试确保一切正常"
    echo ""
    echo "注意: 如果遇到问题，可以从备份恢复模型"
}

# 运行主函数
main "$@"