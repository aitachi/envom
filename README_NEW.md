# Enterprise Operations Management System (ENVOM)

## 项目简介 / Project Overview

企业微信智能运维助手系统 - 基于 WebSocket 的 MCP 协议自动化巡检平台

Enterprise WeChat Intelligent Operations Assistant - WebSocket-based MCP Protocol Automated Inspection Platform

## 作者信息 / Author Information

- **作者 / Author**: Aitachi
- **联系方式 / Contact**: 44158892@qq.com
- **角色 / Role**: 全栈开发工程师 / Full-stack Developer

## 核心特性 / Key Features

### 🌐 WebSocket MCP 协议
- 基于 WebSocket 的模块化控制协议 (MCP)
- 高并发、低延迟的实时通信
- 支持多客户端并发连接
- 更好的防火墙兼容性

### 🔧 15+ 运维服务模块
- 系统巡检服务
- 内存监控与分析
- 硬盘监控与分析
- 智能日志分析
- 自动化报告生成
- 企业微信通知集成

### 🧠 DeepAnalysis-32B 分析引擎
- 智能意图识别
- 自然语言任务编排
- 自动化决策支持
- 风险评估与建议

### 📱 企业微信集成
- 消息加解密 (AES-CBC)
- 审批流程自动化
- 实时通知推送
- 聊天监控与响应

## 技术栈 / Technology Stack

- **后端框架**: Python 3.8+
- **异步通信**: Asyncio + WebSocket
- **协议**: MCP (Modular Control Protocol)
- **数据库**: MySQL
- **消息队列**: Enterprise WeChat API
- **分析引擎**: DeepAnalysis-32B
- **安全**: AES-CBC 加解密

## 快速开始 / Quick Start

### 安装依赖 / Install Dependencies

```bash
pip install -r requirements.txt
```

### 配置 / Configuration

编辑 `config/config.py` 文件，配置数据库和分析引擎：

```python
DATABASE_CONFIG = {
    'host': 'your_host',
    'port': 3306,
    'user': 'your_user',
    'password': 'your_password',
    'database': 'envom'
}

ANALYSIS_CONFIG = {
    'base_url': 'http://your_analysis_server:6007',
    'model_name': 'DeepAnalysis-32B'
}
```

### 启动服务 / Start Server

```bash
# 启动 MCP WebSocket 服务器
python mcp/mcp_server.py

# 或使用主服务器 (包含完整功能)
python run_server.py
```

## 系统架构 / System Architecture

```
┌─────────────────────────────────────────────────────┐
│           Enterprise WeChat Client                   │
└──────────────────┬──────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────┐
│         WebSocket MCP Server (Port 8003)            │
├─────────────────────────────────────────────────────┤
│  • Service Registry & Discovery                     │
│  • Request Routing & Load Balancing                │
│  • WebSocket Connection Management                  │
└──────────────────┬──────────────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
┌──────────────┐    ┌──────────────────┐
│  15+ Service │    │ DeepAnalysis-32B │
│   Modules    │◄───┤ Analysis Engine  │
└──────────────┘    └──────────────────┘
        │
        ▼
┌──────────────────────┐
│   MySQL Database     │
└──────────────────────┘
```

## 可用服务 / Available Services

| 服务ID | 服务名称 | 描述 |
|--------|---------|------|
| 001 | system_inspection | 全系统状态巡检 |
| 002 | memory_inspection | 内存详细巡检 |
| 003 | disk_inspection | 硬盘详细巡检 |
| 004 | hardware_summary | 硬件分析报告 |
| 005 | full_inspection | 完整巡检流程 |
| 006 | log_analysis | 智能日志分析 |
| 007 | daily_report | 日报生成 |
| 008 | weekly_report | 周报生成 |
| 009 | service_monitoring | 服务监控 |
| 010 | platform_monitoring | 平台性能监控 |
| 011 | apply_purchases | 内存升级建议 |
| 012 | wechat_notification | 企业微信通知 |
| 013 | memory_apply_notice | 内存申请通知 |
| 014 | memory_price_inquiry | 价格询问 |
| 015 | memory_resolved_notice | 问题解决通知 |

## WebSocket 客户端示例 / WebSocket Client Example

```python
import asyncio
import websockets
import json

async def call_mcp_service():
    uri = "ws://localhost:8003"
    async with websockets.connect(uri) as websocket:
        # 列出所有服务
        request = {
            "method": "list_tools",
            "id": "1"
        }
        await websocket.send(json.dumps(request))
        response = await websocket.recv()
        print(f"Services: {response}")

        # 调用服务
        request = {
            "method": "call_tool",
            "params": {
                "name": "service_001_system_inspection",
                "arguments": {"hours": 6}
            },
            "id": "2"
        }
        await websocket.send(json.dumps(request))
        response = await websocket.recv()
        print(f"Result: {response}")

asyncio.run(call_mcp_service())
```

## 项目亮点 / Highlights

1. **WebSocket 协议升级** - 从 TCP Socket 升级到 WebSocket，提升实时性
2. **模块化服务架构** - 15+ 可插拔运维服务模块
3. **智能分析引擎** - 集成 DeepAnalysis-32B 进行智能决策
4. **企业微信闭环** - 申请→审批→执行→通知全流程自动化
5. **安全通信** - AES-CBC 加解密，保障消息安全

## 版本历史 / Version History

详见 [CHANGELOG.md](CHANGELOG.md)

## 许可证 / License

本项目由 Aitachi 开发并维护

## 联系方式 / Contact

- Email: 44158892@qq.com
- GitHub: https://github.com/aitachi/envom

---

**开发者**: Aitachi
**最后更新**: 2025-01-02
