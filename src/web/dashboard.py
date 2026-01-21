"""
Web控制台仪表板
提供可视化的管理和监控界面
"""

import asyncio
from typing import Dict, Any
from pathlib import Path

from aiohttp import web
from aiohttp_jinja2 import template, setup as setup_jinja2
import jinja2

from ..config.settings import settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

class Dashboard:
    """Web控制台仪表板"""
    
    def __init__(self):
        self.app = web.Application()
        self.runner: web.AppRunner = None
        self.site: web.TCPSite = None
        
        # 设置Jinja2模板
        self.setup_templates()
        
        # 设置路由
        self.setup_routes()
        
        # 设置静态文件
        self.setup_static()
    
    def setup_templates(self):
        """设置模板引擎"""
        # 创建模板目录
        template_dir = Path(__file__).parent / "templates"
        template_dir.mkdir(exist_ok=True)
        
        # 创建基础模板
        self._create_base_templates(template_dir)
        
        # 设置Jinja2
        setup_jinja2(self.app, loader=jinja2.FileSystemLoader(str(template_dir)))
    
    def _create_base_templates(self, template_dir: Path):
        """创建基础模板文件"""
        
        # 基础布局模板
        base_html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}AI语音助手控制台{% endblock %}</title>
    
    <!-- Bootstrap 5 CSS -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    
    <!-- Font Awesome -->
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    
    <!-- Custom CSS -->
    <style>
        :root {
            --primary-color: #3498db;
            --secondary-color: #2ecc71;
            --danger-color: #e74c3c;
            --warning-color: #f39c12;
            --dark-color: #2c3e50;
            --light-color: #ecf0f1;
        }
        
        body {
            background-color: #f8f9fa;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        
        .sidebar {
            background-color: var(--dark-color);
            color: white;
            min-height: 100vh;
            padding: 0;
        }
        
        .sidebar .nav-link {
            color: #bdc3c7;
            padding: 12px 20px;
            border-left: 3px solid transparent;
        }
        
        .sidebar .nav-link:hover {
            color: white;
            background-color: rgba(255, 255, 255, 0.1);
        }
        
        .sidebar .nav-link.active {
            color: white;
            background-color: rgba(255, 255, 255, 0.2);
            border-left-color: var(--primary-color);
        }
        
        .main-content {
            padding: 20px;
        }
        
        .stat-card {
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            color: white;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            transition: transform 0.2s;
        }
        
        .stat-card:hover {
            transform: translateY(-5px);
        }
        
        .stat-card.primary {
            background: linear-gradient(135deg, #3498db, #2980b9);
        }
        
        .stat-card.success {
            background: linear-gradient(135deg, #2ecc71, #27ae60);
        }
        
        .stat-card.warning {
            background: linear-gradient(135deg, #f39c12, #e67e22);
        }
        
        .stat-card.danger {
            background: linear-gradient(135deg, #e74c3c, #c0392b);
        }
        
        .stat-icon {
            font-size: 2.5rem;
            opacity: 0.8;
        }
        
        .chat-message {
            padding: 10px;
            margin: 10px 0;
            border-radius: 10px;
            max-width: 80%;
        }
        
        .chat-message.user {
            background-color: #e3f2fd;
            margin-left: auto;
        }
        
        .chat-message.assistant {
            background-color: #f5f5f5;
        }
        
        .message-timestamp {
            font-size: 0.8rem;
            color: #777;
            margin-top: 5px;
        }
        
        .model-badge {
            font-size: 0.7rem;
            padding: 2px 8px;
            border-radius: 10px;
        }
        
        .model-badge.local {
            background-color: #d4edda;
            color: #155724;
        }
        
        .model-badge.cloud {
            background-color: #cce5ff;
            color: #004085;
        }
        
        .system-status {
            padding: 15px;
            border-radius: 10px;
            background-color: white;
            box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
            margin-bottom: 20px;
        }
        
        .status-indicator {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            display: inline-block;
            margin-right: 5px;
        }
        
        .status-indicator.online {
            background-color: var(--secondary-color);
            animation: pulse 2s infinite;
        }
        
        .status-indicator.offline {
            background-color: var(--danger-color);
        }
        
        @keyframes pulse {
            0% { opacity: 1; }
            50% { opacity: 0.5; }
            100% { opacity: 1; }
        }
        
        #chat-container {
            height: 400px;
            overflow-y: auto;
            padding: 15px;
            background-color: white;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
        }
        
        #message-input {
            border-radius: 20px;
            padding: 10px 20px;
            border: 2px solid #ddd;
            resize: none;
        }
        
        #message-input:focus {
            border-color: var(--primary-color);
            box-shadow: none;
        }
    </style>
    
    {% block extra_css %}{% endblock %}
</head>
<body>
    <div class="container-fluid">
        <div class="row">
            <!-- 侧边栏 -->
            <div class="col-md-2 col-lg-2 d-md-block sidebar collapse">
                <div class="position-sticky pt-3">
                    <h4 class="text-center mb-4">
                        <i class="fas fa-robot"></i> AI助手
                    </h4>
                    
                    <ul class="nav flex-column">
                        <li class="nav-item">
                            <a class="nav-link active" href="/dashboard">
                                <i class="fas fa-tachometer-alt"></i> 仪表板
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/dashboard/chat">
                                <i class="fas fa-comments"></i> 对话
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/dashboard/models">
                                <i class="fas fa-brain"></i> 模型管理
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/dashboard/skills">
                                <i class="fas fa-magic"></i> 技能管理
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/dashboard/settings">
                                <i class="fas fa-cog"></i> 系统设置
                            </a>
                        </li>
                        <li class="nav-item">
                            <a class="nav-link" href="/dashboard/logs">
                                <i class="fas fa-clipboard-list"></i> 日志查看
                            </a>
                        </li>
                    </ul>
                    
                    <hr class="text-white-50">
                    
                    <div class="px-3">
                        <h6 class="text-white-50">系统状态</h6>
                        <div class="d-flex align-items-center mb-2">
                            <span class="status-indicator online"></span>
                            <small>语音服务</small>
                        </div>
                        <div class="d-flex align-items-center mb-2">
                            <span class="status-indicator online"></span>
                            <small>AI模型</small>
                        </div>
                        <div class="d-flex align-items-center mb-2">
                            <span class="status-indicator online"></span>
                            <small>音频设备</small>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- 主内容区 -->
            <div class="col-md-10 col-lg-10 ms-sm-auto main-content">
                {% block content %}{% endblock %}
            </div>
        </div>
    </div>
    
    <!-- Bootstrap JS Bundle -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    
    <!-- Chart.js -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    
    <!-- Custom JavaScript -->
    <script>
        // WebSocket连接
        let ws = null;
        
        function connectWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/ws`;
            
            ws = new WebSocket(wsUrl);
            
            ws.onopen = function() {
                console.log('WebSocket连接已建立');
            };
            
            ws.onmessage = function(event) {
                const data = JSON.parse(event.data);
                handleWebSocketMessage(data);
            };
            
            ws.onclose = function() {
                console.log('WebSocket连接已关闭，5秒后重连...');
                setTimeout(connectWebSocket, 5000);
            };
            
            ws.onerror = function(error) {
                console.error('WebSocket错误:', error);
            };
        }
        
        function handleWebSocketMessage(data) {
            // 根据消息类型处理
            switch(data.type) {
                case 'system_status':
                    updateSystemStatus(data.data);
                    break;
                case 'new_message':
                    addChatMessage(data.data);
                    break;
                case 'model_update':
                    updateModelStatus(data.data);
                    break;
                default:
                    console.log('未知消息类型:', data.type);
            }
        }
        
        function updateSystemStatus(status) {
            // 更新系统状态显示
            console.log('系统状态更新:', status);
        }
        
        function addChatMessage(messageData) {
            // 添加聊天消息到界面
            console.log('新消息:', messageData);
        }
        
        function updateModelStatus(modelData) {
            // 更新模型状态
            console.log('模型更新:', modelData);
        }
        
        // 页面加载完成后连接WebSocket
        document.addEventListener('DOMContentLoaded', function() {
            connectWebSocket();
        });
    </script>
    
    {% block extra_js %}{% endblock %}
</body>
</html>"""
        
        (template_dir / "base.html").write_text(base_html, encoding='utf-8')
        
        # 仪表板页面
        dashboard_html = """{% extends "base.html" %}

{% block title %}仪表板 - AI语音助手{% endblock %}

{% block content %}
<div class="d-flex justify-content-between flex-wrap flex-md-nowrap align-items-center pb-3 mb-3 border-bottom">
    <h1 class="h2">
        <i class="fas fa-tachometer-alt"></i> 仪表板
    </h1>
    <div class="btn-toolbar mb-2 mb-md-0">
        <div class="btn-group me-2">
            <button type="button" class="btn btn-sm btn-outline-secondary" onclick="refreshStats()">
                <i class="fas fa-sync-alt"></i> 刷新
            </button>
        </div>
    </div>
</div>

<!-- 系统状态卡片 -->
<div class="row mb-4">
    <div class="col-md-3">
        <div class="stat-card primary">
            <div class="row">
                <div class="col-8">
                    <h5>总请求数</h5>
                    <h2 id="total-requests">0</h2>
                    <small>今日: <span id="today-requests">0</span></small>
                </div>
                <div class="col-4 text-end">
                    <i class="fas fa-comments stat-icon"></i>
                </div>
            </div>
        </div>
    </div>
    
    <div class="col-md-3">
        <div class="stat-card success">
            <div class="row">
                <div class="col-8">
                    <h5>本地模型</h5>
                    <h2 id="local-responses">0</h2>
                    <small>使用率: <span id="local-usage">0%</span></small>
                </div>
                <div class="col-4 text-end">
                    <i class="fas fa-microchip stat-icon"></i>
                </div>
            </div>
        </div>
    </div>
    
    <div class="col-md-3">
        <div class="stat-card warning">
            <div class="row">
                <div class="col-8">
                    <h5>云端模型</h5>
                    <h2 id="cloud-responses">0</h2>
                    <small>使用率: <span id="cloud-usage">0%</span></small>
                </div>
                <div class="col-4 text-end">
                    <i class="fas fa-cloud stat-icon"></i>
                </div>
            </div>
        </div>
    </div>
    
    <div class="col-md-3">
        <div class="stat-card danger">
            <div class="row">
                <div class="col-8">
                    <h5>响应时间</h5>
                    <h2 id="avg-response-time">0.00s</h2>
                    <small>平均值</small>
                </div>
                <div class="col-4 text-end">
                    <i class="fas fa-clock stat-icon"></i>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- 图表区 -->
<div class="row mb-4">
    <div class="col-md-6">
        <div class="system-status">
            <h5><i class="fas fa-chart-line"></i> 请求统计</h5>
            <canvas id="requestsChart" height="200"></canvas>
        </div>
    </div>
    
    <div class="col-md-6">
        <div class="system-status">
            <h5><i class="fas fa-chart-pie"></i> 模型使用分布</h5>
            <canvas id="modelChart" height="200"></canvas>
        </div>
    </div>
</div>

<!-- 最近对话 -->
<div class="row">
    <div class="col-12">
        <div class="system-status">
            <h5><i class="fas fa-history"></i> 最近对话</h5>
            <div id="recent-conversations">
                <div class="text-center py-5 text-muted">
                    <i class="fas fa-spinner fa-spin fa-2x"></i>
                    <p class="mt-2">加载中...</p>
                </div>
            </div>
        </div>
    </div>
</div>

{% endblock %}

{% block extra_js %}
<script>
    // 初始化图表
    let requestsChart = null;
    let modelChart = null;
    
    function initCharts() {
        // 请求统计图表
        const requestsCtx = document.getElementById('requestsChart').getContext('2d');
        requestsChart = new Chart(requestsCtx, {
            type: 'line',
            data: {
                labels: ['1小时前', '45分前', '30分前', '15分前', '现在'],
                datasets: [{
                    label: '请求数',
                    data: [12, 19, 8, 15, 10],
                    borderColor: '#3498db',
                    backgroundColor: 'rgba(52, 152, 219, 0.1)',
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: '请求数'
                        }
                    }
                }
            }
        });
        
        // 模型使用图表
        const modelCtx = document.getElementById('modelChart').getContext('2d');
        modelChart = new Chart(modelCtx, {
            type: 'doughnut',
            data: {
                labels: ['本地模型', '云端模型', '缓存命中'],
                datasets: [{
                    data: [60, 30, 10],
                    backgroundColor: [
                        '#2ecc71',
                        '#f39c12',
                        '#3498db'
                    ]
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }
    
    // 刷新统计数据
    async function refreshStats() {
        try {
            const response = await fetch('/api/system/stats');
            const data = await response.json();
            
            if (data.status === 'success') {
                // 更新统计数据
                document.getElementById('total-requests').textContent = 
                    data.data.requests?.total || 0;
                document.getElementById('local-responses').textContent = 
                    data.data.models?.local_used || 0;
                document.getElementById('cloud-responses').textContent = 
                    data.data.models?.cloud_used || 0;
                document.getElementById('avg-response-time').textContent = 
                    (data.data.performance?.avg_response_time || 0).toFixed(2) + 's';
                
                // 计算使用率
                const total = data.data.models?.local_used + data.data.models?.cloud_used;
                if (total > 0) {
                    const localPercent = Math.round((data.data.models.local_used / total) * 100);
                    const cloudPercent = 100 - localPercent;
                    
                    document.getElementById('local-usage').textContent = localPercent + '%';
                    document.getElementById('cloud-usage').textContent = cloudPercent + '%';
                    
                    // 更新图表
                    if (modelChart) {
                        modelChart.data.datasets[0].data = [
                            data.data.models.local_used,
                            data.data.models.cloud_used,
                            data.data.models.cache_hits || 0
                        ];
                        modelChart.update();
                    }
                }
                
                // 加载最近对话
                loadRecentConversations();
            }
        } catch (error) {
            console.error('刷新统计数据失败:', error);
        }
    }
    
    // 加载最近对话
    async function loadRecentConversations() {
        try {
            const response = await fetch('/api/chat/history?limit=5');
            const data = await response.json();
            
            if (data.status === 'success') {
                const container = document.getElementById('recent-conversations');
                if (data.data.history && data.data.history.length > 0) {
                    let html = '';
                    
                    data.data.history.slice(-5).reverse().forEach(msg => {
                        const time = new Date(msg.timestamp).toLocaleTimeString();
                        const isUser = msg.role === 'user';
                        
                        html += `
                        <div class="chat-message ${isUser ? 'user' : 'assistant'}">
                            <div class="d-flex justify-content-between align-items-start">
                                <strong>${isUser ? '用户' : '助手'}</strong>
                                <small class="message-timestamp">${time}</small>
                            </div>
                            <p class="mb-1">${msg.content}</p>
                            ${msg.model_used ? 
                                `<span class="model-badge ${msg.model_used}">${msg.model_used}</span>` : ''}
                        </div>`;
                    });
                    
                    container.innerHTML = html;
                } else {
                    container.innerHTML = '<p class="text-center text-muted py-3">暂无对话记录</p>';
                }
            }
        } catch (error) {
            console.error('加载对话记录失败:', error);
        }
    }
    
    // 页面加载完成后初始化
    document.addEventListener('DOMContentLoaded', function() {
        initCharts();
        refreshStats();
        
        // 每30秒自动刷新一次
        setInterval(refreshStats, 30000);
    });
</script>
{% endblock %}"""
        
        (template_dir / "dashboard.html").write_text(dashboard_html, encoding='utf-8')
        
        # 聊天页面
        chat_html = """{% extends "base.html" %}

{% block title %}对话 - AI语音助手{% endblock %}

{% block content %}
<div class="d-flex justify-content-between flex-wrap flex-md-nowrap align-items-center pb-3 mb-3 border-bottom">
    <h1 class="h2">
        <i class="fas fa-comments"></i> 对话
    </h1>
    <div class="btn-toolbar mb-2 mb-md-0">
        <div class="btn-group me-2">
            <button type="button" class="btn btn-sm btn-outline-secondary" onclick="clearChat()">
                <i class="fas fa-trash"></i> 清空
            </button>
            <button type="button" class="btn btn-sm btn-outline-secondary" onclick="loadChatHistory()">
                <i class="fas fa-sync-alt"></i> 刷新
            </button>
        </div>
        <div class="btn-group me-2">
            <div class="dropdown">
                <button class="btn btn-sm btn-outline-secondary dropdown-toggle" type="button" 
                        data-bs-toggle="dropdown">
                    <i class="fas fa-cog"></i> 设置
                </button>
                <ul class="dropdown-menu">
                    <li>
                        <a class="dropdown-item" href="#" onclick="toggleAutoScroll()">
                            <i class="fas fa-arrows-alt-v"></i> 自动滚动
                            <span id="auto-scroll-status" class="badge bg-success float-end">开启</span>
                        </a>
                    </li>
                    <li>
                        <a class="dropdown-item" href="#" onclick="toggleModelMode()">
                            <i class="fas fa-brain"></i> 切换模型
                        </a>
                    </li>
                </ul>
            </div>
        </div>
    </div>
</div>

<!-- 聊天容器 -->
<div class="row mb-4">
    <div class="col-12">
        <div id="chat-container">
            <div class="text-center py-5 text-muted" id="chat-loading">
                <i class="fas fa-spinner fa-spin fa-2x"></i>
                <p class="mt-2">加载对话中...</p>
            </div>
            <!-- 聊天消息将在这里动态添加 -->
        </div>
    </div>
</div>

<!-- 输入区域 -->
<div class="row">
    <div class="col-12">
        <div class="input-group">
            <textarea class="form-control" id="message-input" 
                     placeholder="输入消息..." rows="2"></textarea>
            <button class="btn btn-primary" type="button" onclick="sendMessage()" id="send-button">
                <i class="fas fa-paper-plane"></i> 发送
            </button>
        </div>
        
        <div class="mt-2 d-flex justify-content-between">
            <div>
                <button class="btn btn-sm btn-outline-secondary" onclick="startVoiceInput()">
                    <i class="fas fa-microphone"></i> 语音输入
                </button>
                <button class="btn btn-sm btn-outline-secondary" onclick="toggleVoiceOutput()">
                    <i class="fas fa-volume-up"></i> 语音输出
                </button>
            </div>
            <div>
                <div class="form-check form-check-inline">
                    <input class="form-check-input" type="checkbox" id="force-cloud" 
                           onchange="updateForceCloud()">
                    <label class="form-check-label" for="force-cloud">
                        强制使用云端模型
                    </label>
                </div>
            </div>
        </div>
    </div>
</div>

{% endblock %}

{% block extra_js %}
<script>
    let autoScroll = true;
    let voiceOutput = true;
    let forceCloud = false;
    
    // 初始化聊天
    function initChat() {
        loadChatHistory();
        
        // 监听Enter键发送消息
        const input = document.getElementById('message-input');
        input.addEventListener('keydown', function(event) {
            if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                sendMessage();
            }
        });
        
        // 聚焦输入框
        input.focus();
    }
    
    // 加载聊天历史
    async function loadChatHistory() {
        const container = document.getElementById('chat-container');
        const loading = document.getElementById('chat-loading');
        
        try {
            const response = await fetch('/api/chat/history');
            const data = await response.json();
            
            if (data.status === 'success') {
                loading.style.display = 'none';
                
                // 清空容器
                container.innerHTML = '';
                
                // 添加消息
                if (data.data.history && data.data.history.length > 0) {
                    data.data.history.forEach(message => {
                        addMessageToChat(message, false);
                    });
                    
                    // 滚动到底部
                    if (autoScroll) {
                        container.scrollTop = container.scrollHeight;
                    }
                } else {
                    // 没有历史消息
                    container.innerHTML = `
                    <div class="text-center py-5 text-muted">
                        <i class="fas fa-comments fa-2x"></i>
                        <p class="mt-2">开始新的对话吧！</p>
                    </div>`;
                }
            }
        } catch (error) {
            console.error('加载聊天历史失败:', error);
            loading.innerHTML = `
            <div class="text-center py-5 text-danger">
                <i class="fas fa-exclamation-triangle fa-2x"></i>
                <p class="mt-2">加载失败，请刷新重试</p>
            </div>`;
        }
    }
    
    // 添加消息到聊天界面
    function addMessageToChat(message, isNew = true) {
        const container = document.getElementById('chat-container');
        
        // 移除加载提示（如果有）
        const loading = document.getElementById('chat-loading');
        if (loading) {
            loading.style.display = 'none';
        }
        
        // 创建消息元素
        const messageDiv = document.createElement('div');
        messageDiv.className = `chat-message ${message.role === 'user' ? 'user' : 'assistant'}`;
        
        const time = isNew ? new Date().toLocaleTimeString() : 
            new Date(message.timestamp).toLocaleTimeString();
        
        let modelBadge = '';
        if (message.model_used) {
            modelBadge = `<span class="model-badge ${message.model_used}">${message.model_used}</span>`;
        }
        
        messageDiv.innerHTML = `
            <div class="d-flex justify-content-between align-items-start">
                <strong>${message.role === 'user' ? '用户' : '助手'}</strong>
                <small class="message-timestamp">${time}</small>
            </div>
            <p class="mb-1">${message.content}</p>
            ${modelBadge}
        `;
        
        container.appendChild(messageDiv);
        
        // 自动滚动到底部
        if (autoScroll && isNew) {
            container.scrollTop = container.scrollHeight;
        }
    }
    
    // 发送消息
    async function sendMessage() {
        const input = document.getElementById('message-input');
        const message = input.value.trim();
        const button = document.getElementById('send-button');
        
        if (!message) {
            return;
        }
        
        // 禁用发送按钮
        button.disabled = true;
        button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 发送中...';
        
        // 清空输入框
        input.value = '';
        
        try {
            // 显示用户消息
            addMessageToChat({
                role: 'user',
                content: message,
                timestamp: new Date().toISOString()
            });
            
            // 发送到服务器
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    message: message,
                    force_cloud: forceCloud,
                    user_id: 'web_user'
                })
            });
            
            const data = await response.json();
            
            if (data.status === 'success') {
                // 显示助手回复
                addMessageToChat({
                    role: 'assistant',
                    content: data.data.response,
                    model_used: data.data.model_used,
                    timestamp: new Date().toISOString()
                });
                
                // 语音输出（如果启用）
                if (voiceOutput) {
                    speakText(data.data.response);
                }
            } else {
                // 显示错误消息
                addMessageToChat({
                    role: 'assistant',
                    content: `错误: ${data.message}`,
                    timestamp: new Date().toISOString()
                });
            }
            
        } catch (error) {
            console.error('发送消息失败:', error);
            
            addMessageToChat({
                role: 'assistant',
                content: '发送消息失败，请检查网络连接',
                timestamp: new Date().toISOString()
            });
            
        } finally {
            // 恢复发送按钮
            button.disabled = false;
            button.innerHTML = '<i class="fas fa-paper-plane"></i> 发送';
            
            // 重新聚焦输入框
            input.focus();
        }
    }
    
    // 清空聊天
    async function clearChat() {
        if (!confirm('确定要清空聊天记录吗？')) {
            return;
        }
        
        try {
            const response = await fetch('/api/chat/history', {
                method: 'DELETE'
            });
            
            const data = await response.json();
            
            if (data.status === 'success') {
                // 重新加载聊天（会显示空状态）
                loadChatHistory();
            } else {
                alert('清空聊天记录失败: ' + data.message);
            }
        } catch (error) {
            console.error('清空聊天失败:', error);
            alert('清空聊天记录失败');
        }
    }
    
    // 切换自动滚动
    function toggleAutoScroll() {
        autoScroll = !autoScroll;
        const badge = document.getElementById('auto-scroll-status');
        
        if (autoScroll) {
            badge.textContent = '开启';
            badge.className = 'badge bg-success float-end';
        } else {
            badge.textContent = '关闭';
            badge.className = 'badge bg-danger float-end';
        }
    }
    
    // 切换模型模式
    async function toggleModelMode() {
        const currentMode = forceCloud ? 'cloud' : 'hybrid';
        const newMode = forceCloud ? 'hybrid' : 'cloud';
        
        try {
            const response = await fetch('/api/models/switch', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    mode: newMode
                })
            });
            
            const data = await response.json();
            
            if (data.status === 'success') {
                forceCloud = (newMode === 'cloud');
                document.getElementById('force-cloud').checked = forceCloud;
                alert(`已切换到${newMode === 'cloud' ? '云端' : '混合'}模式`);
            } else {
                alert('切换模式失败: ' + data.message);
            }
        } catch (error) {
            console.error('切换模式失败:', error);
            alert('切换模式失败');
        }
    }
    
    // 更新强制云端模型设置
    function updateForceCloud() {
        forceCloud = document.getElementById('force-cloud').checked;
    }
    
    // 语音输入（需要浏览器支持）
    function startVoiceInput() {
        if (!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) {
            alert('您的浏览器不支持语音输入');
            return;
        }
        
        const input = document.getElementById('message-input');
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const recognition = new SpeechRecognition();
        
        recognition.lang = 'zh-CN';
        recognition.interimResults = false;
        recognition.maxAlternatives = 1;
        
        recognition.onstart = function() {
            input.placeholder = '正在聆听...';
        };
        
        recognition.onresult = function(event) {
            const transcript = event.results[0][0].transcript;
            input.value = transcript;
            input.placeholder = '输入消息...';
        };
        
        recognition.onerror = function(event) {
            console.error('语音识别错误:', event.error);
            input.placeholder = '输入消息...';
            alert('语音识别失败: ' + event.error);
        };
        
        recognition.onend = function() {
            input.placeholder = '输入消息...';
        };
        
        recognition.start();
    }
    
    // 语音输出
    function speakText(text) {
        if (!('speechSynthesis' in window)) {
            console.log('您的浏览器不支持语音合成');
            return;
        }
        
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = 'zh-CN';
        utterance.rate = 1.0;
        utterance.pitch = 1.0;
        
        speechSynthesis.speak(utterance);
    }
    
    // 切换语音输出
    function toggleVoiceOutput() {
        voiceOutput = !voiceOutput;
        const button = event.target.closest('button');
        
        if (voiceOutput) {
            button.innerHTML = '<i class="fas fa-volume-up"></i> 语音输出';
            button.classList.remove('btn-outline-secondary');
            button.classList.add('btn-outline-primary');
        } else {
            button.innerHTML = '<i class="fas fa-volume-mute"></i> 语音输出';
            button.classList.remove('btn-outline-primary');
            button.classList.add('btn-outline-secondary');
        }
    }
    
    // WebSocket消息处理
    function handleWebSocketMessage(data) {
        if (data.type === 'new_message') {
            const messageData = data.data;
            
            // 只显示其他用户的消息
            if (messageData.user !== 'web_user') {
                addMessageToChat({
                    role: messageData.user === 'assistant' ? 'assistant' : 'user',
                    content: messageData.response || messageData.message,
                    timestamp: messageData.timestamp
                });
            }
        }
    }
    
    // 页面加载完成后初始化
    document.addEventListener('DOMContentLoaded', function() {
        initChat();
    });
</script>
{% endblock %}"""
        
        (template_dir / "chat.html").write_text(chat_html, encoding='utf-8')
        
        # 创建其他必要的模板文件
        other_templates = {
            "models.html": "{% extends 'base.html' %}\n{% block title %}模型管理 - AI语音助手{% endblock %}\n{% block content %}<h2>模型管理页面</h2>{% endblock %}",
            "skills.html": "{% extends 'base.html' %}\n{% block title %}技能管理 - AI语音助手{% endblock %}\n{% block content %}<h2>技能管理页面</h2>{% endblock %}",
            "settings.html": "{% extends 'base.html' %}\n{% block title %}系统设置 - AI语音助手{% endblock %}\n{% block content %}<h2>系统设置页面</h2>{% endblock %}",
            "logs.html": "{% extends 'base.html' %}\n{% block title %}日志查看 - AI语音助手{% endblock %}\n{% block content %}<h2>日志查看页面</h2>{% endblock %}",
        }
        
        for filename, content in other_templates.items():
            (template_dir / filename).write_text(content, encoding='utf-8')
    
    def setup_routes(self):
        """设置路由"""
        
        @template('dashboard.html')
        async def handle_dashboard(request):
            return {}
        
        @template('chat.html')
        async def handle_chat(request):
            return {}
        
        @template('models.html')
        async def handle_models(request):
            return {}
        
        @template('skills.html')
        async def handle_skills(request):
            return {}
        
        @template('settings.html')
        async def handle_settings(request):
            return {}
        
        @template('logs.html')
        async def handle_logs(request):
            return {}
        
        # 注册路由
        self.app.router.add_get('/dashboard', handle_dashboard)
        self.app.router.add_get('/dashboard/chat', handle_chat)
        self.app.router.add_get('/dashboard/models', handle_models)
        self.app.router.add_get('/dashboard/skills', handle_skills)
        self.app.router.add_get('/dashboard/settings', handle_settings)
        self.app.router.add_get('/dashboard/logs', handle_logs)
    
    def setup_static(self):
        """设置静态文件服务"""
        # 创建静态文件目录
        static_dir = Path(__file__).parent / "static"
        static_dir.mkdir(exist_ok=True)
        
        # 创建CSS文件
        css_dir = static_dir / "css"
        css_dir.mkdir(exist_ok=True)
        
        custom_css = """/* 自定义CSS */
:root {
    --primary-color: #3498db;
    --secondary-color: #2ecc71;
    --danger-color: #e74c3c;
    --warning-color: #f39c12;
}

/* 响应式调整 */
@media (max-width: 768px) {
    .sidebar {
        min-height: auto;
    }
    
    .main-content {
        padding: 10px;
    }
}

/* 动画效果 */
.fade-in {
    animation: fadeIn 0.3s ease-in;
}

@keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
}

/* 滚动条样式 */
::-webkit-scrollbar {
    width: 8px;
}

::-webkit-scrollbar-track {
    background: #f1f1f1;
    border-radius: 4px;
}

::-webkit-scrollbar-thumb {
    background: #888;
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: #555;
}

/* 工具类 */
.text-ellipsis {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.clickable {
    cursor: pointer;
    transition: transform 0.2s;
}

.clickable:hover {
    transform: scale(1.05);
}"""
        
        (css_dir / "custom.css").write_text(custom_css, encoding='utf-8')
        
        # 创建JS文件
        js_dir = static_dir / "js"
        js_dir.mkdir(exist_ok=True)
        
        custom_js = """// 自定义JavaScript工具函数

// 防抖函数
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// 节流函数
function throttle(func, limit) {
    let inThrottle;
    return function() {
        const args = arguments;
        const context = this;
        if (!inThrottle) {
            func.apply(context, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

// 显示通知
function showNotification(message, type = 'info') {
    const types = {
        'info': 'primary',
        'success': 'success',
        'warning': 'warning',
        'error': 'danger'
    };
    
    const alertClass = `alert alert-${types[type] || 'info'} alert-dismissible fade show`;
    
    const alertDiv = document.createElement('div');
    alertDiv.className = alertClass;
    alertDiv.role = 'alert';
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // 添加到页面顶部
    document.body.insertBefore(alertDiv, document.body.firstChild);
    
    // 5秒后自动移除
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 5000);
}

// 加载指示器
function showLoading(selector) {
    const element = document.querySelector(selector);
    if (element) {
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'text-center py-3';
        loadingDiv.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 加载中...';
        element.innerHTML = '';
        element.appendChild(loadingDiv);
    }
}

// 格式化时间
function formatTime(timestamp) {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('zh-CN', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
}

// 格式化日期
function formatDate(timestamp) {
    const date = new Date(timestamp);
    return date.toLocaleDateString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit'
    });
}

// 复制到剪贴板
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        showNotification('已复制到剪贴板', 'success');
    }).catch(err => {
        console.error('复制失败:', err);
        showNotification('复制失败', 'error');
    });
}

// 导出函数
window.utils = {
    debounce,
    throttle,
    showNotification,
    showLoading,
    formatTime,
    formatDate,
    copyToClipboard
};"""
        
        (js_dir / "utils.js").write_text(custom_js, encoding='utf-8')
        
        # 注册静态文件路由
        self.app.router.add_static('/static/', str(static_dir))
    
    async def run(self):
        """运行Dashboard服务器"""
        if not settings.enable_web_dashboard:
            logger.info("Web控制台未启用")
            return
        
        # 创建AppRunner
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        
        # 创建TCPSite
        self.site = web.TCPSite(
            self.runner,
            '0.0.0.0',
            settings.web_api_port + 1  # 使用API端口+1
        )
        
        # 启动服务器
        await self.site.start()
        
        logger.info(f"Web控制台已启动: http://localhost:{settings.web_api_port + 1}")
        
        # 等待停止信号
        try:
            while True:
                await asyncio.sleep(3600)
        except asyncio.CancelledError:
            pass
        finally:
            await self.stop()
    
    async def stop(self):
        """停止Dashboard服务器"""
        if self.site:
            await self.site.stop()
        
        if self.runner:
            await self.runner.cleanup()
        
        logger.info("Web控制台已停止")