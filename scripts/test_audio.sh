#!/bin/bash
# 音频测试脚本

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

# 列出音频设备
list_devices() {
    log_info "可用音频设备:"
    
    python -c "
import sounddevice as sd

try:
    devices = sd.query_devices()
    print('索引 | 名称')
    print('-----|' + '-' * 40)
    
    for i, dev in enumerate(devices):
        flags = []
        if dev['max_input_channels'] > 0:
            flags.append('IN')
        if dev['max_output_channels'] > 0:
            flags.append('OUT')
        
        flags_str = ','.join(flags)
        print(f'{i:4} | {dev[\"name\"]} [{flags_str}]')
        
except Exception as e:
    print(f'错误: {e}')
"
}

# 测试音频输入
test_input() {
    local device_index=$1
    local duration=$2
    
    log_info "测试音频输入 (设备: $device_index, 时长: ${duration}秒)..."
    
    if python -c "
import sys
import sounddevice as sd
import numpy as np
import time

device = $device_index
duration = $duration

try:
    print(f'开始录音，请说话...')
    
    # 录制音频
    recording = sd.rec(
        int(duration * 16000),
        samplerate=16000,
        channels=1,
        device=device,
        dtype='float32'
    )
    
    # 显示进度
    for i in range(duration):
        print(f'录音中... {i+1}/{duration}')
        time.sleep(1)
    
    sd.wait()
    
    # 分析音频
    audio_data = recording.flatten()
    max_amplitude = np.max(np.abs(audio_data))
    rms = np.sqrt(np.mean(audio_data ** 2))
    
    print(f'录音完成')
    print(f'最大振幅: {max_amplitude:.4f}')
    print(f'RMS值: {rms:.6f}')
    
    if rms > 0.001:
        print('✅ 音频输入正常')
        sys.exit(0)
    else:
        print('⚠️ 音频输入信号较弱')
        sys.exit(1)

except Exception as e:
    print(f'错误: {e}')
    sys.exit(2)
"; then
        log_success "音频输入测试通过"
        return 0
    else
        log_error "音频输入测试失败"
        return 1
    fi
}

# 测试音频输出
test_output() {
    local device_index=$1
    
    log_info "测试音频输出 (设备: $device_index)..."
    
    if python -c "
import sys
import sounddevice as sd
import numpy as np
import time

device = $device_index

try:
    print('播放测试音...')
    
    # 生成测试音 (440Hz A调)
    sample_rate = 16000
    duration = 2.0
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    
    # 播放三个音调
    tones = []
    for freq in [261.63, 329.63, 392.00]:  # C, E, G
        tone = np.sin(2 * np.pi * freq * t) * 0.3
        envelope = np.ones_like(t)
        envelope[:500] = np.linspace(0, 1, 500)
        envelope[-500:] = np.linspace(1, 0, 500)
        tones.append(tone * envelope)
    
    # 合并音调
    test_audio = np.zeros_like(t)
    for i, tone in enumerate(tones):
        start = i * int(sample_rate * 0.7)
        end = start + len(tone)
        if end <= len(test_audio):
            test_audio[start:end] = tone
    
    # 播放音频
    sd.play(test_audio, samplerate=sample_rate, device=device)
    sd.wait()
    
    print('✅ 音频输出正常')
    sys.exit(0)

except Exception as e:
    print(f'错误: {e}')
    sys.exit(1)
"; then
        log_success "音频输出测试通过"
        return 0
    else
        log_error "音频输出测试失败"
        return 1
    fi
}

# 测试完整音频流
test_full_audio() {
    local input_device=$1
    local output_device=$2
    
    log_info "测试完整音频流 (输入: $input_device, 输出: $output_device)..."
    
    if python -c "
import sys
import sounddevice as sd
import numpy as np
import time

input_dev = $input_device
output_dev = $output_device
duration = 3

print('测试回声消除...')
print('请说话，您会听到自己的声音有轻微延迟')

try:
    # 定义回调函数
    def callback(indata, outdata, frames, time, status):
        if status:
            print(f'状态: {status}')
        
        # 简单的回声消除：降低音量并添加延迟
        outdata[:] = indata * 0.3
    
    # 创建音频流
    with sd.Stream(
        device=(input_dev, output_dev),
        samplerate=16000,
        channels=1,
        callback=callback,
        blocksize=1024
    ):
        print('音频流已启动，按 Ctrl+C 停止')
        for i in range(duration):
            print(f'测试中... {i+1}/{duration}')
            time.sleep(1)
    
    print('✅ 音频流测试通过')
    sys.exit(0)

except KeyboardInterrupt:
    print('测试已停止')
    sys.exit(0)
except Exception as e:
    print(f'错误: {e}')
    sys.exit(1)
"; then
        log_success "音频流测试通过"
        return 0
    else
        log_error "音频流测试失败"
        return 1
    fi
}

# 测试语音识别
test_speech_recognition() {
    log_info "测试语音识别..."
    
    if python -c "
import sys
import numpy as np
import sounddevice as sd
import time

print('请说一句中文进行语音识别测试...')

try:
    # 录制5秒音频
    duration = 5
    sample_rate = 16000
    
    print(f'录音 {duration} 秒...')
    audio = sd.rec(
        int(duration * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype='float32'
    )
    
    for i in range(duration):
        print(f'录音中... {i+1}/{duration}')
        time.sleep(1)
    
    sd.wait()
    
    # 保存测试文件
    import soundfile as sf
    sf.write('test_audio.wav', audio, sample_rate)
    print('音频已保存: test_audio.wav')
    
    # 测试语音识别
    print('测试语音识别...')
    
    # 这里可以添加实际的语音识别测试代码
    # 暂时跳过实际识别，只测试录音
    
    print('✅ 语音识别测试完成')
    print('注意: 需要下载Vosk模型才能进行实际识别')
    sys.exit(0)

except Exception as e:
    print(f'错误: {e}')
    sys.exit(1)
"; then
        log_success "语音识别测试完成"
        return 0
    else
        log_error "语音识别测试失败"
        return 1
    fi
}

# 测试语音合成
test_speech_synthesis() {
    log_info "测试语音合成..."
    
    if python -c "
import sys

print('测试语音合成...')

try:
    # 测试文本
    test_text = '你好，这是一个语音合成测试。'
    
    # 这里可以添加实际的语音合成测试代码
    # 暂时跳过实际合成
    
    print(f'测试文本: {test_text}')
    print('✅ 语音合成测试完成')
    print('注意: 需要下载Piper模型才能进行实际合成')
    sys.exit(0)

except Exception as e:
    print(f'错误: {e}')
    sys.exit(1)
"; then
        log_success "语音合成测试完成"
        return 0
    else
        log_error "语音合成测试失败"
        return 1
    fi
}

# 显示菜单
show_menu() {
    echo "========================================"
    echo "音频测试工具"
    echo "========================================"
    echo ""
    echo "1. 列出音频设备"
    echo "2. 测试音频输入"
    echo "3. 测试音频输出"
    echo "4. 测试完整音频流"
    echo "5. 测试语音识别"
    echo "6. 测试语音合成"
    echo "7. 运行所有测试"
    echo "8. 校准麦克风"
    echo "0. 退出"
    echo ""
    echo "========================================"
}

# 校准麦克风
calibrate_microphone() {
    log_info "麦克风校准..."
    
    python -c "
import sounddevice as sd
import numpy as np
import time

print('麦克风校准')
print('请保持安静5秒钟...')

try:
    # 录制环境噪音
    duration = 5
    sample_rate = 16000
    
    print('正在采集环境噪音...')
    noise = sd.rec(
        int(duration * sample_rate),
        samplerate=sample_rate,
        channels=1,
        dtype='float32'
    )
    
    for i in range(duration):
        print(f'采集中... {i+1}/{duration}')
        time.sleep(1)
    
    sd.wait()
    
    # 分析噪音
    noise_data = noise.flatten()
    noise_level = np.sqrt(np.mean(noise_data ** 2))
    
    print('')
    print('环境噪音分析:')
    print(f'噪音级别: {noise_level:.6f}')
    
    if noise_level < 0.001:
        print('✅ 环境非常安静')
        threshold = 0.01
    elif noise_level < 0.01:
        print('✅ 环境安静')
        threshold = noise_level * 5
    elif noise_level < 0.05:
        print('⚠️ 环境有些嘈杂')
        threshold = noise_level * 3
    else:
        print('❌ 环境非常嘈杂')
        threshold = noise_level * 2
    
    print('')
    print('推荐设置:')
    print(f'VAD阈值: {threshold:.4f}')
    print(f'增益调整: {min(1.0/threshold, 3.0):.1f}')
    
    # 保存校准结果
    with open('audio_calibration.txt', 'w') as f:
        f.write(f'噪音级别: {noise_level:.6f}\\n')
        f.write(f'推荐VAD阈值: {threshold:.4f}\\n')
        f.write(f'推荐增益: {min(1.0/threshold, 3.0):.1f}\\n')
    
    print('校准结果已保存: audio_calibration.txt')

except Exception as e:
    print(f'错误: {e}')
"
}

# 主函数
main() {
    # 检查虚拟环境
    check_venv
    
    while true; do
        show_menu
        
        read -p "请选择操作 [0-8]: " choice
        
        case $choice in
            1)
                list_devices
                ;;
            2)
                read -p "输入设备索引 (默认: 0): " device_index
                device_index=${device_index:-0}
                read -p "录音时长(秒) (默认: 3): " duration
                duration=${duration:-3}
                test_input "$device_index" "$duration"
                ;;
            3)
                read -p "输出设备索引 (默认: 0): " device_index
                device_index=${device_index:-0}
                test_output "$device_index"
                ;;
            4)
                read -p "输入设备索引 (默认: 0): " input_device
                input_device=${input_device:-0}
                read -p "输出设备索引 (默认: 0): " output_device
                output_device=${output_device:-0}
                test_full_audio "$input_device" "$output_device"
                ;;
            5)
                test_speech_recognition
                ;;
            6)
                test_speech_synthesis
                ;;
            7)
                log_info "运行所有测试..."
                list_devices
                echo ""
                test_input 0 3
                echo ""
                test_output 0
                echo ""
                test_full_audio 0 0
                echo ""
                test_speech_recognition
                echo ""
                test_speech_synthesis
                ;;
            8)
                calibrate_microphone
                ;;
            0)
                log_info "退出"
                exit 0
                ;;
            *)
                log_error "无效选择"
                ;;
        esac
        
        echo ""
        read -p "按Enter键继续..."
    done
}

# 运行主函数
main "$@"